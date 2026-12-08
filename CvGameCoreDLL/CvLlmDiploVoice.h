#ifndef CV_LLM_DIPLO_VOICE_H
#define CV_LLM_DIPLO_VOICE_H

#include <cstring>

// Small main-thread helpers. Info and Localizer read already-loaded dialogue;
// the only part of this selection that reaches WinINet is the finished UTF-8.
namespace LlmDiploVoice
{
	struct Context
	{
		int iCivilization, iLeader, iAttitude, iPower;
		int iCivilizations, iLeaders, iAttitudes, iPowers;
	};

	class Examples
	{
	public:
		enum { MAX_EXAMPLES = 6, MAX_EXAMPLE_BYTES = 512 };

		Examples(char* szPrompt, int iCapacity, char const* szAuthoredUtf8)
		: m_szPrompt(szPrompt), m_iCapacity(iCapacity), m_iLength(0), m_iCount(0), m_bAuthoredMatch(false)
		{
			while (m_iLength < m_iCapacity && m_szPrompt[m_iLength] != '\0')
				++m_iLength;
			normalize(szAuthoredUtf8, m_szAuthored);
		}

		int count() const { return m_iCount; }
		bool hasVoice() const { return m_iCount > 0 || m_bAuthoredMatch; }

		void add(char const* szUtf8)
		{
			if (m_iCount >= MAX_EXAMPLES)
				return;
			char szLine[MAX_EXAMPLE_BYTES + 1];
			int const iBytes = normalize(szUtf8, szLine);
			if (iBytes == 0)
				return;
			if (std::strcmp(szLine, m_szAuthored) == 0)
			{
				m_bAuthoredMatch = true;
				return;
			}
			for (int i = 0; i < m_iCount; ++i)
			{
				if (m_aiBytes[i] == iBytes && std::memcmp(m_szPrompt + m_aiOffset[i], szLine, iBytes) == 0)
					return;
			}
			char const* const szPrefix = (m_iCount == 0 ? "\nVoice examples (style only):\n- " : "\n- ");
			int const iPrefix = static_cast<int>(std::strlen(szPrefix));
			if (iPrefix + iBytes >= m_iCapacity - m_iLength)
				return; // Omit the whole example rather than cut a UTF-8 character or line.
			std::memcpy(m_szPrompt + m_iLength, szPrefix, iPrefix);
			m_iLength += iPrefix;
			m_aiOffset[m_iCount] = m_iLength;
			m_aiBytes[m_iCount++] = iBytes;
			std::memcpy(m_szPrompt + m_iLength, szLine, iBytes + 1);
			m_iLength += iBytes;
		}

	private:
		static int normalize(char const* szIn, char* szOut)
		{
			int iBytes = 0;
			bool bSpace = false;
			for (; szIn != NULL && *szIn != '\0'; ++szIn)
			{
				unsigned char const c = static_cast<unsigned char>(*szIn);
				if (c <= ' ' || c == 0x7f)
				{
					bSpace = (iBytes > 0);
					continue;
				}
				if (iBytes + (bSpace ? 2 : 1) > MAX_EXAMPLE_BYTES)
				{
					szOut[0] = '\0';
					return 0;
				}
				if (bSpace)
					szOut[iBytes++] = ' ';
				bSpace = false;
				szOut[iBytes++] = *szIn;
			}
			szOut[iBytes] = '\0';
			return iBytes;
		}

		char* m_szPrompt;
		int m_iCapacity, m_iLength, m_iCount;
		bool m_bAuthoredMatch;
		char m_szAuthored[MAX_EXAMPLE_BYTES + 1];
		int m_aiOffset[MAX_EXAMPLES], m_aiBytes[MAX_EXAMPLES];
	};

	// As in CvDiplomacy.py: no true entry means wildcard, otherwise the
	// current value must be enabled. Each dimension must match independently.
	template<class Response>
	int matchAxis(Response const& kResponse, bool (Response::*getEnabled)(int) const,
		int iValue, int iCount)
	{
		if (iValue >= 0 && iValue < iCount && (kResponse.*getEnabled)(iValue))
			return 1;
		for (int i = 0; i < iCount; ++i)
		{
			if (i != iValue && (kResponse.*getEnabled)(i))
				return -1;
		}
		return 0;
	}

	template<class Response>
	int rankResponse(Response const& kResponse, Context const& kContext)
	{
		int const iLeader = matchAxis(kResponse, &Response::getLeaderHeadTypes,
			kContext.iLeader, kContext.iLeaders);
		if (iLeader < 0)
			return -1;
		int const iCiv = matchAxis(kResponse, &Response::getCivilizationTypes,
			kContext.iCivilization, kContext.iCivilizations);
		if (iCiv < 0 || matchAxis(kResponse, &Response::getAttitudeTypes,
			kContext.iAttitude, kContext.iAttitudes) < 0 ||
			matchAxis(kResponse, &Response::getDiplomacyPowerTypes, kContext.iPower, kContext.iPowers) < 0)
			return -1;
		return (iLeader > 0 ? 2 : iCiv);
	}

	template<class Response, class Localizer>
	void appendResponse(Response const& kResponse, Localizer const& kLocalize, Examples& kExamples)
	{
		for (int j = 0; j < kResponse.getNumDiplomacyText() && kExamples.count() < Examples::MAX_EXAMPLES; ++j)
		{
			char szLine[Examples::MAX_EXAMPLE_BYTES + 1];
			if (kLocalize(kResponse.getDiplomacyText(j), szLine, sizeof(szLine)))
				kExamples.add(szLine);
		}
	}

	template<class Info, class Localizer>
	void appendExamples(Info const& kInfo, Context const& kContext, Localizer const& kLocalize,
		Examples& kExamples, bool bSpecificOnly)
	{
		// XML order breaks ties. Generic entries often appear first in the file.
		for (int iRank = 2; iRank >= (bSpecificOnly ? 1 : 0) && kExamples.count() < Examples::MAX_EXAMPLES; --iRank)
		{
			for (int i = 0; i < kInfo.getNumResponses() && kExamples.count() < Examples::MAX_EXAMPLES; ++i)
			{
				if (rankResponse(kInfo.getResponse(i), kContext) == iRank)
					appendResponse(kInfo.getResponse(i), kLocalize, kExamples);
			}
		}
	}

	template<class Info, class Localizer>
	void appendVoiceExamples(Info const& kCue, Info const* pGreeting, Context const& kContext,
		Localizer const& kLocalize, Examples& kExamples)
	{
		appendExamples(kCue, kContext, kLocalize, kExamples, true);
		// Stock WELL/SOMETHING_ELSE have no speaker-specific prose. Use only
		// matching, specific greetings for voice, never a different leader's.
		if (!kExamples.hasVoice() && pGreeting != NULL)
			appendExamples(*pGreeting, kContext, kLocalize, kExamples, true);
		// The authored line already acts as a sample if it is speaker-specific.
		if (!kExamples.hasVoice())
			appendExamples(kCue, kContext, kLocalize, kExamples, false);
	}
}

#endif
