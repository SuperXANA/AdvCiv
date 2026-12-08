#include "CvGameCoreDLL.h"
#include "CvLlmDiploProducer.h"
#include "CvLlmDiploTransport.h"
#include "CvLlmDiploVoice.h"
#include "CvDynamicDiploManager.h"
#include "CvGame.h"
#include "CvPlayerAI.h"
#include <process.h>

namespace
{
	char const GREETINGS_CUE[] = "AI_DIPLOCOMMENT_GREETINGS";

	// One flight at a time. The main thread owns the slot before launch and after
	// the thread handle signals. Nothing in this slot uses the game's allocator.
	struct Request
	{
		LlmDiploTransport::Endpoint endpoint;
		char szPrompt[LlmDiploTransport::MAX_PROMPT_BYTES + 1];
		char szText[LlmDiploTransport::MAX_TEXT_BYTES + 1];
		unsigned long ulSession;
		PlayerTypes eSpeaker;
		DiploCommentTypes eComment;
		int iGroup;
		int iTurn;
		int iTextBytes;
	};
	Request g_kRequest;
	HANDLE g_hWorker = NULL;
	unsigned long g_ulFailedSession = 0;
	DWORD g_dwFailureTime = 0;

	unsigned __stdcall generate(void* pRequest)
	{
		Request& kRequest = *static_cast<Request*>(pRequest);
		kRequest.iTextBytes = LlmDiploTransport::request(kRequest.endpoint,
			kRequest.szPrompt, kRequest.szText);
		return 0;
	}

	template<size_t N>
	bool copyDefine(char (&aszValue)[N], char const* szName)
	{
		char const* szValue = GC.getDefineSTRING(szName);
		if (szValue == NULL)
			return false;
		size_t const uiLength = strlen(szValue);
		if (uiLength == 0 || uiLength >= N)
			return false;
		memcpy(aszValue, szValue, uiLength + 1);
		return true;
	}

	bool readEndpoint(LlmDiploTransport::Endpoint& kEndpoint)
	{
		kEndpoint.port = GC.getDefineINT("LLM_DIPLOMACY_PORT");
		// Require the explicit opt-in value. Missing or malformed values fail closed.
		kEndpoint.allowPaid = GC.getDefineINT("LLM_DIPLOMACY_ALLOW_PAID") == 1;
		kEndpoint.useHttps = GC.getDefineINT("LLM_DIPLOMACY_HTTPS") == 1;
		return copyDefine(kEndpoint.host, "LLM_DIPLOMACY_HOST")
			&& copyDefine(kEndpoint.model, "LLM_DIPLOMACY_MODEL")
			&& LlmDiploTransport::isValidEndpoint(kEndpoint);
	}

	bool isReusableComment(char const* szType)
	{
		// The probe rewrites flavor only. Never reuse prose for an offer, a
		// declaration or other event whose arguments or facts may have changed.
		return szType != NULL && (strcmp(szType, GREETINGS_CUE) == 0
			|| strcmp(szType, "AI_DIPLOCOMMENT_WELL") == 0
			|| strcmp(szType, "AI_DIPLOCOMMENT_SOMETHING_ELSE") == 0);
	}

	DiplomacyPowerTypes relativePower(CvPlayer const& kSpeaker, CvPlayer const& kRecipient)
	{
		int const iSpeaker = kSpeaker.getPower();
		int const iRecipient = kRecipient.getPower();
		if (iRecipient < iSpeaker / 2)
			return DIPLOMACYPOWER_STRONGER;
		if (iRecipient > iSpeaker && iRecipient - iSpeaker > iSpeaker)
			return DIPLOMACYPOWER_WEAKER;
		return DIPLOMACYPOWER_EQUAL;
	}

	bool toUtf8(CvWString const& szText, char* szUtf8, int iCapacity)
	{
		szUtf8[0] = '\0';
		return WideCharToMultiByte(CP_UTF8, 0, szText.c_str(), -1, szUtf8,
			iCapacity, NULL, NULL) > 1;
	}

	struct LocalizeDialogue
	{
		static bool lookup(char const* szKey, CvWString& szText)
		{
			if (szKey == NULL || *szKey == '\0')
				return false;
			CvWString const szWideKey(szKey);
			// Samples can contain parameters for which we have no arguments.
			// Read the localized template without running argument substitution.
			szText = gDLL->getObjectText(szWideKey, 0, true);
			return szText.compare(szWideKey.c_str()) != 0 && szText.find_first_not_of(L" \t\r\n") != CvWString::npos;
		}

		bool operator()(char const* szKey, char* szUtf8, int iCapacity) const
		{
			CvWString szText;
			return lookup(szKey, szText) && toUtf8(szText, szUtf8, iCapacity);
		}
	};

	bool canDisplay(Request const& kRequest)
	{
		// Single plain line. Do not pass model-supplied Civ text directives,
		// formatting placeholders, or markup to the executable's renderer.
		if (kRequest.iTextBytes <= 0 || kRequest.iTextBytes > 512)
			return false;
		for (int i = 0; i < kRequest.iTextBytes; ++i)
		{
			unsigned char const c = static_cast<unsigned char>(kRequest.szText[i]);
			if (c < ' ' || c == 0x7f || c == '[' || c == ']' || c == '<' || c == '>' || c == '%')
				return false;
		}
		return true;
	}
}

void LlmDiploProducer::queue(PlayerTypes eSpeaker, PlayerTypes eRecipient, DiploCommentTypes eComment,
	CvDiplomacyInfo const& kCue, char const* szAuthoredKey)
{
	char const* const szCommentType = kCue.getType();
	if (g_hWorker != NULL || !isReusableComment(szCommentType) || szAuthoredKey == NULL
		|| *szAuthoredKey == '\0' || !GC.getDefineBOOL("LLM_DIPLOMACY_ENABLED")
		|| eComment < 0 || eComment >= GC.getNumDiplomacyInfos())
		return;
	CvGame const& kGame = GC.getGame();
	if (kGame.isNetworkMultiPlayer() || kGame.isHotSeat() || kGame.isPbem() || eRecipient != kGame.getActivePlayer()
		|| eSpeaker < 0 || eSpeaker >= MAX_PLAYERS || eRecipient < 0 || eRecipient >= MAX_PLAYERS)
		return;
	CvPlayerAI const& kSpeaker = GET_PLAYER(eSpeaker);
	CvPlayerAI const& kRecipient = GET_PLAYER(eRecipient);
	if (kSpeaker.isHuman() || !kRecipient.isHuman() || !kSpeaker.isAlive() || !kRecipient.isAlive())
		return;
	CvDynamicDiploManager& kManager = CvDynamicDiploManager::getInstance();
	unsigned long const ulSession = kManager.getSessionID();
	if (ulSession == 0 || (ulSession == g_ulFailedSession && GetTickCount() - g_dwFailureTime < 10000)
		|| !readEndpoint(g_kRequest.endpoint))
		return;

	CivilizationTypes const eCiv = kSpeaker.getCivilizationType();
	CivilizationTypes const eRecipientCiv = kRecipient.getCivilizationType();
	LeaderHeadTypes const eLeader = kSpeaker.getLeaderType();
	AttitudeTypes const eAttitude = kSpeaker.AI_getAttitude(eRecipient);
	DiplomacyPowerTypes const ePower = relativePower(kSpeaker, kRecipient);
	LlmDiploVoice::Context const kContext = { eCiv, eLeader, eAttitude, ePower,
		GC.getNumCivilizationInfos(), GC.getNumLeaderHeadInfos(), NUM_ATTITUDE_TYPES, NUM_DIPLOMACYPOWER_TYPES };
	if (eCiv < 0 || eCiv >= kContext.iCivilizations || eRecipientCiv < 0 || eRecipientCiv >= kContext.iCivilizations
		|| eLeader < 0 || eLeader >= kContext.iLeaders || eAttitude < 0 || eAttitude >= kContext.iAttitudes)
		return;
	CvWString szAuthored;
	if (!LocalizeDialogue::lookup(szAuthoredKey, szAuthored))
		return;
	// Use only predefined game identities, never player-entered names or chat.
	CvWString szPrompt;
	szPrompt.Format(L"Speaker: %ls of %ls. Recipient civilization: %ls.\n"
		L"Conversation cue: %ls.\nAuthored line (paraphrase this in the same language): %ls",
		GC.getLeaderHeadInfo(eLeader).getDescription(),
		GC.getCivilizationInfo(eCiv).getDescription(),
		GC.getCivilizationInfo(eRecipientCiv).getDescription(),
		CvWString(szCommentType).c_str(), szAuthored.c_str());
	if (!toUtf8(szPrompt, g_kRequest.szPrompt, sizeof(g_kRequest.szPrompt)))
		return;
	// XANA: 12-08-2026 Add authored diplomacy voice to LLM prompts (ChatGPT)
	// Resolve game XML and localization here. WinINet owns only the bytes.
	CvDiplomacyInfo const* pGreeting = NULL;
	if (strcmp(szCommentType, GREETINGS_CUE) != 0)
	{
		int const iGreeting = GC.getInfoTypeForString(GREETINGS_CUE, true);
		if (iGreeting >= 0 && iGreeting < GC.getNumDiplomacyInfos())
			pGreeting = &GC.getDiplomacyInfo(iGreeting);
	}
	char szAuthoredUtf8[LlmDiploVoice::Examples::MAX_EXAMPLE_BYTES + 1];
	bool const bShortAuthored = toUtf8(szAuthored, szAuthoredUtf8, sizeof(szAuthoredUtf8));
	LlmDiploVoice::Examples kExamples(g_kRequest.szPrompt, sizeof(g_kRequest.szPrompt),
		bShortAuthored ? szAuthoredUtf8 : NULL);
	LlmDiploVoice::appendVoiceExamples(kCue, pGreeting, kContext, LocalizeDialogue(), kExamples);
	// XANA: 12-08-2026 Add authored diplomacy voice to LLM prompts (ChatGPT)

	int const iGroup = kManager.getAvailableResponseGroupID(eSpeaker, eComment);
	if (iGroup < 0)
		return;
	LLMPromptData kPrompt(eSpeaker, eComment, iGroup, ulSession);
	kPrompt.setText(CvString(g_kRequest.szPrompt));
	DynamicResponseFilter& kFilter = kPrompt.createLimits();
	kFilter.eRecipient = eRecipient;
	kFilter.iGameTurn = kGame.getGameTurn();
	kFilter.setCivilizationTypeEnabled(eCiv);
	kFilter.setLeaderHeadTypeEnabled(eLeader);
	kFilter.setAttitudeTypeEnabled(eAttitude);
	kFilter.setDiplomacyPowerTypeEnabled(ePower);
	if (!kManager.registerPrompt(kPrompt))
	{
		kManager.cancelPrompt(ulSession, eSpeaker, eComment, iGroup);
		return;
	}
	g_kRequest.ulSession = ulSession;
	g_kRequest.eSpeaker = eSpeaker;
	g_kRequest.eComment = eComment;
	g_kRequest.iGroup = iGroup;
	g_kRequest.iTurn = kFilter.iGameTurn;
	g_kRequest.iTextBytes = 0;
	g_hWorker = reinterpret_cast<HANDLE>(_beginthreadex(NULL, 0, generate, &g_kRequest, 0, NULL));
	if (g_hWorker == NULL)
		kManager.cancelPrompt(ulSession, eSpeaker, eComment, iGroup);
}

void LlmDiploProducer::poll(int iGameTurn)
{
	if (g_hWorker == NULL || WaitForSingleObject(g_hWorker, 0) != WAIT_OBJECT_0)
		return;
	CloseHandle(g_hWorker);
	g_hWorker = NULL;
	CvDynamicDiploManager& kManager = CvDynamicDiploManager::getInstance();
	Request const& kDone = g_kRequest;
	if (kDone.ulSession != kManager.getSessionID())
		return; // Reset/load already discarded the registered request.
	if (canDisplay(kDone))
	{
		if (iGameTurn == kDone.iTurn && kManager.submitResponse(kDone.ulSession,
			kDone.eSpeaker, kDone.eComment, kDone.iGroup, kDone.szText, kDone.iTextBytes))
			return;
	}
	else
	{
		g_ulFailedSession = kDone.ulSession;
		g_dwFailureTime = GetTickCount();
	}
	kManager.cancelPrompt(kDone.ulSession, kDone.eSpeaker, kDone.eComment, kDone.iGroup);
}

void LlmDiploProducer::shutdown()
{
	// Called by CvGame's destructor, not DllMain. Reset/load invalidates the
	// session without waiting for a network request on the UI thread.
	if (g_hWorker != NULL)
	{
		WaitForSingleObject(g_hWorker, INFINITE);
		CloseHandle(g_hWorker);
		g_hWorker = NULL;
	}
}
