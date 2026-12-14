// XANA: 05-02-2026 Realism System for Civ4 Game Artificial Intelligence
#include "CvGameCoreDLL.h"
#include "CvAIVectorMemory.h"


GameStateMemory::GameStateMemory() : eSubject(NO_PLAYER),
	eContext(NO_AI_MEMORY_CONTEXT), eMemory(NO_MEMORY), iTurn(-1), iOutcome(0),
	iHalfLife(1)
{
	// (arFeatures gets set to 0 by the scaled constructor)
}


scaled GameStateMemory::vividness(int iCurrentTurn) const
{
	/*	Full strength when new, half strength after iHalfLife turns, a third
		after twice that time etc. Fades fast at first and then lingers. */
	int const iAge = std::max(0, iCurrentTurn - iTurn);
	int const iSafeHalfLife = std::max(1, iHalfLife);
	return scaled(iSafeHalfLife, iSafeHalfLife + iAge);
}


void GameStateMemory::write(FDataStreamBase* pStream) const
{
	pStream->Write((int)eSubject);
	pStream->Write((int)eContext);
	pStream->Write((int)eMemory);
	pStream->Write(iTurn);
	pStream->Write(iOutcome);
	pStream->Write(iHalfLife);
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		arFeatures[i].write(pStream);
	}
}


void GameStateMemory::read(FDataStreamBase* pStream)
{
	int iTempValue;
	pStream->Read(&iTempValue);
	eSubject = static_cast<PlayerTypes>(iTempValue);
	pStream->Read(&iTempValue);
	eContext = static_cast<AIMemoryContextTypes>(iTempValue);
	pStream->Read(&iTempValue);
	eMemory = static_cast<MemoryTypes>(iTempValue);
	pStream->Read(&iTurn);
	pStream->Read(&iOutcome);
	pStream->Read(&iHalfLife);
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		arFeatures[i].read(pStream);
	}
}


void DiplomacyProfile::reset()
{
	rBond = 0;
	rTrust = 0;
	iTrustTarget = 0;
	iAttitudeShift = 0;
	eReasonContext = NO_AI_MEMORY_CONTEXT;
	eReasonMemory = NO_MEMORY;
	iReasonOutcome = 0;
	uiStateFlags = 0;
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		arSnapshot[i] = 0;
	}
}


void DiplomacyProfile::write(FDataStreamBase* pStream) const
{
	rBond.write(pStream);
	rTrust.write(pStream);
	pStream->Write(iTrustTarget);
	pStream->Write(iAttitudeShift);
	pStream->Write((int)eReasonContext);
	pStream->Write((int)eReasonMemory);
	pStream->Write(iReasonOutcome);
	pStream->Write(uiStateFlags);
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		arSnapshot[i].write(pStream);
	}
}


void DiplomacyProfile::read(FDataStreamBase* pStream)
{
	rBond.read(pStream);
	rTrust.read(pStream);
	pStream->Read(&iTrustTarget);
	pStream->Read(&iAttitudeShift);
	int iTempValue;
	pStream->Read(&iTempValue);
	eReasonContext = static_cast<AIMemoryContextTypes>(iTempValue);
	pStream->Read(&iTempValue);
	eReasonMemory = static_cast<MemoryTypes>(iTempValue);
	pStream->Read(&iReasonOutcome);
	pStream->Read(&uiStateFlags);
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		arSnapshot[i].read(pStream);
	}
}


CvAIVectorMemory::CvAIVectorMemory() : m_bInitialized(false), m_eOwner(NO_PLAYER),
	m_iSeed(0)
{}


void CvAIVectorMemory::init(PlayerTypes eOwner, int iSeed,
	std::vector<scaled> const& rAttention)
{
	if (isInitialized())
	{
		return;
	}
	FAssert((int)rAttention.size() == NUM_MEMORY_FEATURE_TYPES);
	m_eOwner = eOwner;
	m_iSeed = iSeed;
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		m_arAttention[i] = (i < (int)rAttention.size() ? rAttention[i] : scaled(1));
	}
	m_bInitialized = true;
}


void CvAIVectorMemory::uninit()
{
	m_aMemories.clear();
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		m_arAttention[i] = 0;
	}
	for (int i = 0; i < MAX_CIV_PLAYERS; i++)
	{
		m_aProfiles[i].reset();
	}
	m_eOwner = NO_PLAYER;
	m_iSeed = 0;
	m_bInitialized = false;
}


int CvAIVectorMemory::recordMemory(PlayerTypes eSubject, AIMemoryContextTypes eContext,
	MemoryTypes eMemory, std::vector<scaled> const& rObservations, int iOutcome,
	int iTurn, int iHalfLife)
{
	if (!isInitialized())
	{
		FErrorMsg("Vector memory needs to be initialized before recording");
		return -1;
	}
	FAssert((int)rObservations.size() == NUM_MEMORY_FEATURE_TYPES);
	GameStateMemory kMemory;
	kMemory.eSubject = eSubject;
	kMemory.eContext = eContext;
	kMemory.eMemory = eMemory;
	kMemory.iTurn = iTurn;
	kMemory.iOutcome = range(iOutcome, -REALISM_SCALE, REALISM_SCALE);
	kMemory.iHalfLife = std::max(1, iHalfLife);
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES && i < (int)rObservations.size(); i++)
	{
		kMemory.arFeatures[i] = rObservations[i];
	}
	m_aMemories.push_back(kMemory);
	return getNumMemories() - 1;
}


scaled CvAIVectorMemory::similarity(scaled const* arFeatures1,
	scaled const* arFeatures2) const
{
	/*	Each feature lies between -1 and 1, so two snapshots can differ by at
		most 2 per feature. The attention weights say which differences
		matter to this player. */
	scaled rDifference = 0;
	scaled rMaxDifference = 0;
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		rDifference += (arFeatures1[i] - arFeatures2[i]).abs() * m_arAttention[i];
		rMaxDifference += m_arAttention[i] * 2;
	}
	if (!rMaxDifference.isPositive())
	{
		return 1;
	}
	scaled rSimilarity = 1 - rDifference / rMaxDifference;
	rSimilarity.clamp(0, 1);
	return rSimilarity;
}


int CvAIVectorMemory::predictOutcome(PlayerTypes eSubject,
	std::vector<scaled> const& rObservations, int iTurn,
	GameStateMemory const** ppReason) const
{
	if (ppReason != NULL)
	{
		*ppReason = NULL;
	}
	if (!isInitialized() || (int)rObservations.size() < NUM_MEMORY_FEATURE_TYPES)
	{
		return 0;
	}
	scaled arFeatures[NUM_MEMORY_FEATURE_TYPES];
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		arFeatures[i] = rObservations[i];
	}
	scaled rSum = 0;
	GameStateMemory const* pBest = NULL;
	GameStateMemory const* pWorst = NULL;
	scaled rBest = 0;
	scaled rWorst = 0;
	for (size_t i = 0; i < m_aMemories.size(); i++)
	{
		GameStateMemory const& kMemory = m_aMemories[i];
		if (kMemory.eSubject != eSubject)
		{
			continue;
		}
		/*	What they did when things stood as they do now counts in full,
			what they did in a wholly different situation counts a quarter. */
		scaled const rRelevance = fixp(0.25) + fixp(0.75) *
				similarity(kMemory.arFeatures, arFeatures);
		scaled rContribution = kMemory.vividness(iTurn) * rRelevance * kMemory.iOutcome;
		if (kMemory.iOutcome < 0)
		{
			rContribution *= 2; // Bad is stronger than good
		}
		rSum += rContribution;
		if (rContribution > rBest)
		{
			rBest = rContribution;
			pBest = &kMemory;
		}
		if (rContribution < rWorst)
		{
			rWorst = rContribution;
			pWorst = &kMemory;
		}
	}
	if (ppReason != NULL)
	{
		*ppReason = (rSum.isNegative() ? pWorst : (rSum.isPositive() ? pBest : NULL));
	}
	/*	Diminishing returns: The first good or bad deed makes the biggest
		difference; no number of deeds gets past the end of the scale.
		One fresh deed of weight 50 results in 33 if good and in -50 if bad. */
	scaled const rResult = rSum * REALISM_SCALE / (rSum.abs() + REALISM_SCALE);
	return range(rResult.round(), -REALISM_SCALE, REALISM_SCALE);
}


GameStateMemory* CvAIVectorMemory::findLatest(PlayerTypes eSubject,
	AIMemoryContextTypes eContext)
{
	for (int i = getNumMemories() - 1; i >= 0; i--)
	{
		if (m_aMemories[i].eSubject == eSubject && m_aMemories[i].eContext == eContext)
		{
			return &m_aMemories[i];
		}
	}
	return NULL;
}


void CvAIVectorMemory::forgetOldMemories(int iTurn, int iMinStrength, int iMaxMemories)
{
	if (m_aMemories.empty())
	{
		return;
	}
	/*	Strength of a memory: how much it mattered times how vivid it still is.
		Times 100 for precision, paired with the position in m_aMemories. */
	std::vector<std::pair<int,int> > aStrengthPerPos;
	aStrengthPerPos.reserve(m_aMemories.size());
	for (size_t i = 0; i < m_aMemories.size(); i++)
	{
		GameStateMemory const& kMemory = m_aMemories[i];
		int const iStrength = (kMemory.vividness(iTurn) *
				(abs(kMemory.iOutcome) * 100)).round();
		aStrengthPerPos.push_back(std::make_pair(iStrength, (int)i));
	}
	// Weakest first; ties are broken by position, so the result is deterministic.
	std::sort(aStrengthPerPos.begin(), aStrengthPerPos.end());
	std::vector<bool> abForget(m_aMemories.size(), false);
	int iRemaining = getNumMemories();
	bool bAnyForgotten = false;
	for (size_t i = 0; i < aStrengthPerPos.size(); i++)
	{
		if (aStrengthPerPos[i].first >= iMinStrength * 100 && iRemaining <= iMaxMemories)
		{
			break; // All the others are stronger
		}
		abForget[aStrengthPerPos[i].second] = true;
		iRemaining--;
		bAnyForgotten = true;
	}
	if (!bAnyForgotten)
	{
		return;
	}
	std::vector<GameStateMemory> aKeep;
	aKeep.reserve(iRemaining);
	for (size_t i = 0; i < m_aMemories.size(); i++)
	{
		if (!abForget[i])
		{
			aKeep.push_back(m_aMemories[i]);
		}
	}
	m_aMemories.swap(aKeep);
}


void CvAIVectorMemory::forgetPlayer(PlayerTypes eSubject)
{
	FAssertBounds(0, MAX_CIV_PLAYERS, eSubject);
	m_aProfiles[eSubject].reset();
	std::vector<GameStateMemory> aKeep;
	aKeep.reserve(m_aMemories.size());
	for (size_t i = 0; i < m_aMemories.size(); i++)
	{
		if (m_aMemories[i].eSubject != eSubject)
		{
			aKeep.push_back(m_aMemories[i]);
		}
	}
	m_aMemories.swap(aKeep);
}


void CvAIVectorMemory::write(FDataStreamBase* pStream) const
{
	pStream->Write(m_bInitialized);
	if (!m_bInitialized)
	{
		return;
	}
	pStream->Write((int)m_eOwner);
	pStream->Write(m_iSeed);
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		m_arAttention[i].write(pStream);
	}
	pStream->Write(getNumMemories());
	for (int i = 0; i < getNumMemories(); i++)
	{
		m_aMemories[i].write(pStream);
	}
	for (int i = 0; i < MAX_CIV_PLAYERS; i++)
	{
		m_aProfiles[i].write(pStream);
	}
}


void CvAIVectorMemory::read(FDataStreamBase* pStream)
{
	uninit();
	bool bInitialized;
	pStream->Read(&bInitialized);
	if (!bInitialized)
	{
		return;
	}
	int iTempValue;
	pStream->Read(&iTempValue);
	m_eOwner = static_cast<PlayerTypes>(iTempValue);
	pStream->Read(&m_iSeed);
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		m_arAttention[i].read(pStream);
	}
	int iMemories;
	pStream->Read(&iMemories);
	iMemories = std::max(0, iMemories);
	m_aMemories.resize(iMemories);
	for (int i = 0; i < iMemories; i++)
	{
		m_aMemories[i].read(pStream);
	}
	for (int i = 0; i < MAX_CIV_PLAYERS; i++)
	{
		m_aProfiles[i].read(pStream);
	}
	m_bInitialized = true;
}
// XANA: 05-02-2026 Realism System for Civ4 Game Artificial Intelligence
