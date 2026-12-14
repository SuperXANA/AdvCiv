// XANA: 05-02-2026 Realism System for Civ4 Game Artificial Intelligence
#include "CvGameCoreDLL.h"
#include "CvAIVectorMemory.h"


GameStateMemory::GameStateMemory() : eSubject(NO_PLAYER), eWitness(NO_PLAYER),
	eContext(NO_AI_MEMORY_CONTEXT), iTurn(-1), iOutcome(0), iHalfLife(1),
	iRefCount(0), bObsolete(false)
{
	// (arFeatures gets set to 0 by the scaled constructor)
}


scaled GameStateMemory::vividness(int iCurrentTurn) const
{
	/*	Hyperbolic decay: full strength when new, half strength after
		iHalfLife turns, a third after twice that time etc.
		Fades fast at first and then lingers. */
	int const iAge = std::max(0, iCurrentTurn - iTurn);
	int const iSafeHalfLife = std::max(1, iHalfLife);
	return scaled(iSafeHalfLife, iSafeHalfLife + iAge);
}


void GameStateMemory::write(FDataStreamBase* pStream) const
{
	pStream->Write((int)eSubject);
	pStream->Write((int)eWitness);
	pStream->Write((int)eContext);
	pStream->Write(iTurn);
	pStream->Write(iOutcome);
	pStream->Write(iHalfLife);
	pStream->Write(iRefCount);
	pStream->Write(bObsolete);
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		arFeatures[i].write(pStream);
	}
}


void GameStateMemory::read(FDataStreamBase* pStream)
{
	{
		int iTempValue;
		pStream->Read(&iTempValue);
		eSubject = static_cast<PlayerTypes>(iTempValue);
	}
	{
		int iTempValue;
		pStream->Read(&iTempValue);
		eWitness = static_cast<PlayerTypes>(iTempValue);
	}
	{
		int iTempValue;
		pStream->Read(&iTempValue);
		eContext = static_cast<AIMemoryContextTypes>(iTempValue);
	}
	pStream->Read(&iTurn);
	pStream->Read(&iOutcome);
	pStream->Read(&iHalfLife);
	pStream->Read(&iRefCount);
	pStream->Read(&bObsolete);
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		arFeatures[i].read(pStream);
	}
}


int CvGameMemoryPool::add(GameStateMemory const& kMemory)
{
	int iIndex;
	if (!m_aiFreeSlots.empty())
	{
		iIndex = m_aiFreeSlots.back();
		m_aiFreeSlots.pop_back();
		m_aMemories[iIndex] = kMemory;
	}
	else
	{
		iIndex = size();
		m_aMemories.push_back(kMemory);
	}
	m_aMemories[iIndex].iRefCount = 0;
	m_aMemories[iIndex].bObsolete = false;
	return iIndex;
}


GameStateMemory const* CvGameMemoryPool::get(int iIndex) const
{
	if (iIndex < 0 || iIndex >= size() || m_aMemories[iIndex].bObsolete)
	{
		return NULL;
	}
	return &m_aMemories[iIndex];
}


void CvGameMemoryPool::addRef(int iIndex)
{
	if (get(iIndex) == NULL)
	{
		FErrorMsg("Reference to a memory that isn't in the pool");
		return;
	}
	m_aMemories[iIndex].iRefCount++;
}


void CvGameMemoryPool::release(int iIndex)
{
	if (get(iIndex) == NULL)
	{
		return;
	}
	GameStateMemory& kMemory = m_aMemories[iIndex];
	kMemory.iRefCount--;
	if (kMemory.iRefCount <= 0)
	{
		kMemory.iRefCount = 0;
		kMemory.bObsolete = true;
		m_aiFreeSlots.push_back(iIndex);
	}
}


void CvGameMemoryPool::clear()
{
	m_aMemories.clear();
	m_aiFreeSlots.clear();
	// So that players notice that their pool indices have become meaningless
	m_iGeneration++;
}


void CvGameMemoryPool::write(FDataStreamBase* pStream) const
{
	int const iSize = size();
	pStream->Write(iSize);
	for (int i = 0; i < iSize; i++)
	{
		m_aMemories[i].write(pStream);
	}
}


void CvGameMemoryPool::read(FDataStreamBase* pStream)
{
	clear();
	int iSize;
	pStream->Read(&iSize);
	iSize = std::max(0, iSize);
	m_aMemories.resize(iSize);
	for (int i = 0; i < iSize; i++)
	{
		m_aMemories[i].read(pStream);
		if (m_aMemories[i].bObsolete)
		{
			m_aiFreeSlots.push_back(i);
		}
	}
}


void DiplomacyProfile::reset()
{
	rAmity = 0;
	rTrust = 0;
	rTrackRecord = 0;
	iTrustTarget = 0;
	iFeeling = 0;
	iDisposition = 0;
	iAttitudeShift = 0;
	eEmotion = EMOTION_CALM;
	iEmotionIntensity = 0;
	iEmotionTimer = 0;
	uiStateFlags = 0;
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		arSnapshot[i] = 0;
	}
}


void DiplomacyProfile::write(FDataStreamBase* pStream) const
{
	rAmity.write(pStream);
	rTrust.write(pStream);
	rTrackRecord.write(pStream);
	pStream->Write(iTrustTarget);
	pStream->Write(iFeeling);
	pStream->Write(iDisposition);
	pStream->Write(iAttitudeShift);
	pStream->Write((int)eEmotion);
	pStream->Write(iEmotionIntensity);
	pStream->Write(iEmotionTimer);
	pStream->Write(uiStateFlags);
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		arSnapshot[i].write(pStream);
	}
}


void DiplomacyProfile::read(FDataStreamBase* pStream)
{
	rAmity.read(pStream);
	rTrust.read(pStream);
	rTrackRecord.read(pStream);
	pStream->Read(&iTrustTarget);
	pStream->Read(&iFeeling);
	pStream->Read(&iDisposition);
	pStream->Read(&iAttitudeShift);
	{
		int iTempValue;
		pStream->Read(&iTempValue);
		eEmotion = static_cast<EmotionTypes>(iTempValue);
	}
	pStream->Read(&iEmotionIntensity);
	pStream->Read(&iEmotionTimer);
	pStream->Read(&uiStateFlags);
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		arSnapshot[i].read(pStream);
	}
}


CvAIVectorMemory::CvAIVectorMemory() : m_bInitialized(false), m_bIndexDirty(false),
	m_eOwner(NO_PLAYER), m_iSeed(0), m_iPoolGeneration(-1)
{}


void CvAIVectorMemory::init(PlayerTypes eOwner, int iSeed)
{
	if (!isInitialized())
	{
		m_eOwner = eOwner;
		m_iSeed = iSeed;
		initHyperplanes();
		{
			CvGameMemoryPool const* pPool = GC.getGameMemoryPool();
			if (pPool != NULL)
			{
				m_iPoolGeneration = pPool->getGeneration();
			}
		}
		m_bInitialized = true;
	}
}


void CvAIVectorMemory::initHyperplanes()
{
	/*	A local random number generator, so that the result depends only on
		the seed and never on how many numbers the game has drawn so far. */
	CvRandom kRandomHyperplane;
	kRandomHyperplane.init(static_cast<unsigned long>(m_iSeed));
	int const iFlatElementsTotal = (NUM_MEMORY_HYPERPLANE_TYPES * NUM_MEMORY_FEATURE_TYPES);
	for (int iIndex = 0; iIndex < iFlatElementsTotal; iIndex++)
	{
		// Randomly generate values between -1.0 and 1.0
		m_rHyperplanes[iIndex] = scaled(kRandomHyperplane.get(2001, NULL) - 1000, 1000);
	}
}


void CvAIVectorMemory::uninit()
{
	if (isInitialized())
	{
		/*	Let go of our memories so that the pool can reuse the slots -
			unless the pool has been emptied or reloaded in the meantime,
			in which case our indices no longer mean anything. */
		CvGameMemoryPool* pPool = GC.getGameMemoryPool();
		if (pPool != NULL && !m_bIndexDirty &&
			m_iPoolGeneration == pPool->getGeneration())
		{
			for (size_t i = 0; i < m_aiKnown.size(); i++)
			{
				pPool->release(m_aiKnown[i]);
			}
		}
	}
	m_aiKnown.clear();
	m_knowledge.clear();
	{
		int const iFlatElementsTotal = (NUM_MEMORY_HYPERPLANE_TYPES * NUM_MEMORY_FEATURE_TYPES);
		for (int iIndex = 0; iIndex < iFlatElementsTotal; iIndex++)
		{
			m_rHyperplanes[iIndex] = 0;
		}
	}
	for (int i = 0; i < MAX_CIV_PLAYERS; i++)
	{
		m_aProfiles[i].reset();
	}
	m_eOwner = NO_PLAYER;
	m_iSeed = 0;
	m_iPoolGeneration = -1;
	m_bIndexDirty = false;
	m_bInitialized = false;
}


int CvAIVectorMemory::getSignature(scaled const* arFeatures) const
{
	int iMemoryKey = 0;
	for (int iHyperplane = 0; iHyperplane < NUM_MEMORY_HYPERPLANE_TYPES; iHyperplane++)
	{
		scaled rDotValue = 0;
		for (int iFeature = 0; iFeature < NUM_MEMORY_FEATURE_TYPES; iFeature++)
		{
			rDotValue += (arFeatures[iFeature] *
					m_rHyperplanes[iHyperplane * NUM_MEMORY_FEATURE_TYPES + iFeature]);
		}
		if (!rDotValue.isNegative())
		{
			iMemoryKey |= (1 << iHyperplane);
		}
	}
	return iMemoryKey;
}


void CvAIVectorMemory::addToIndex(int iPoolIndex, GameStateMemory const& kMemory)
{
	int const iSignature = getSignature(kMemory.arFeatures);
	m_knowledge[getLSHHash(kMemory.eContext, iSignature)].push_back(iPoolIndex);
	// Every memory also counts as general knowledge
	if (kMemory.eContext != AI_MEMORY_CONTEXT_GENERAL_KNOWLEDGE)
	{
		m_knowledge[getLSHHash(AI_MEMORY_CONTEXT_GENERAL_KNOWLEDGE, iSignature)].
				push_back(iPoolIndex);
	}
}


void CvAIVectorMemory::rebuildIndex()
{
	m_knowledge.clear();
	m_bIndexDirty = false;
	CvGameMemoryPool const* pPool = GC.getGameMemoryPool();
	if (pPool == NULL)
	{
		m_aiKnown.clear();
		return;
	}
	std::vector<int> aiValid;
	aiValid.reserve(m_aiKnown.size());
	for (size_t i = 0; i < m_aiKnown.size(); i++)
	{
		GameStateMemory const* pMemory = pPool->get(m_aiKnown[i]);
		if (pMemory == NULL)
		{
			FErrorMsg("Known memory is missing from the pool");
			continue;
		}
		aiValid.push_back(m_aiKnown[i]);
		addToIndex(m_aiKnown[i], *pMemory);
	}
	m_aiKnown.swap(aiValid);
	m_iPoolGeneration = pPool->getGeneration();
}


void CvAIVectorMemory::ensureIndex() const
{
	if (m_bIndexDirty)
	{
		/*	Only happens once after loading a savegame. The index is fully
			determined by the saved data, so it doesn't matter whether it is
			a synchronized or a UI call that triggers the rebuild. */
		const_cast<CvAIVectorMemory*>(this)->rebuildIndex();
	}
}


bool CvAIVectorMemory::isPoolInSync() const
{
	CvGameMemoryPool const* pPool = GC.getGameMemoryPool();
	return (pPool != NULL && m_iPoolGeneration == pPool->getGeneration());
}


int CvAIVectorMemory::recordMemory(PlayerTypes eSubject, AIMemoryContextTypes eContext,
	std::vector<scaled> const& rObservations, int iOutcome, int iTurn, int iHalfLife)
{
	CvGameMemoryPool* pPool = GC.getGameMemoryPool();
	if (!isInitialized() || pPool == NULL)
	{
		FErrorMsg("Vector memory needs to be initialized before recording");
		return -1;
	}
	FAssert((int)rObservations.size() == NUM_MEMORY_FEATURE_TYPES);
	ensureIndex();
	if (!isPoolInSync())
	{
		// The pool has been emptied since we last used it. Start over.
		m_aiKnown.clear();
		m_knowledge.clear();
		m_iPoolGeneration = pPool->getGeneration();
	}
	GameStateMemory kMemory;
	kMemory.eSubject = eSubject;
	kMemory.eWitness = m_eOwner;
	kMemory.eContext = eContext;
	kMemory.iTurn = iTurn;
	kMemory.iOutcome = range(iOutcome, -REALISM_SCALE, REALISM_SCALE);
	kMemory.iHalfLife = std::max(1, iHalfLife);
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES && i < (int)rObservations.size(); i++)
	{
		kMemory.arFeatures[i] = rObservations[i];
	}
	int const iPoolIndex = pPool->add(kMemory);
	pPool->addRef(iPoolIndex);
	m_aiKnown.push_back(iPoolIndex);
	addToIndex(iPoolIndex, kMemory);
	return iPoolIndex;
}


void CvAIVectorMemory::accumulate(int iHash, PlayerTypes eSubject, int iTurn,
	scaled rBucketWeight, scaled& rWeightedSum, scaled& rTotalWeight) const
{
	KnowledgeMap::const_iterator itBucket = m_knowledge.find(iHash);
	if (itBucket == m_knowledge.end())
	{
		return;
	}
	CvGameMemoryPool const* pPool = GC.getGameMemoryPool();
	std::vector<int> const& kBucket = itBucket->second;
	for (size_t i = 0; i < kBucket.size(); i++)
	{
		GameStateMemory const* pMemory = pPool->get(kBucket[i]);
		if (pMemory == NULL)
		{
			continue;
		}
		scaled rWeight = rBucketWeight * pMemory->vividness(iTurn);
		/*	What others did when things stood like this also shapes our
			expectations ("once bitten, twice shy"), just not as much. */
		if (pMemory->eSubject != eSubject)
		{
			rWeight /= 4;
		}
		rWeightedSum += rWeight * pMemory->iOutcome;
		rTotalWeight += rWeight;
	}
}


int CvAIVectorMemory::predictOutcome(PlayerTypes eSubject, AIMemoryContextTypes eContext,
	std::vector<scaled> const& rObservations, int iTurn) const
{
	if (!isInitialized() || m_aiKnown.empty() ||
		(int)rObservations.size() < NUM_MEMORY_FEATURE_TYPES)
	{
		return 0;
	}
	ensureIndex();
	if (!isPoolInSync())
	{
		return 0;
	}
	scaled arFeatures[NUM_MEMORY_FEATURE_TYPES];
	for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++)
	{
		arFeatures[i] = rObservations[i];
	}
	int const iSignature = getSignature(arFeatures);
	scaled rWeightedSum = 0;
	scaled rTotalWeight = 0;
	// Situations that we regard as the same as the current one
	accumulate(getLSHHash(eContext, iSignature), eSubject, iTurn, 1,
			rWeightedSum, rTotalWeight);
	// Situations that differ in one respect count half
	for (int iHyperplane = 0; iHyperplane < NUM_MEMORY_HYPERPLANE_TYPES; iHyperplane++)
	{
		accumulate(getLSHHash(eContext, iSignature ^ (1 << iHyperplane)),
				eSubject, iTurn, scaled(1, 2), rWeightedSum, rTotalWeight);
	}
	/*	Weighted mean of the outcomes. Dividing by at least 1 (the weight of
		one fresh memory about eSubject in the same situation) means that
		scant or faded evidence results in a faint expectation. */
	rTotalWeight.increaseTo(1);
	return range((rWeightedSum / rTotalWeight).round(), -REALISM_SCALE, REALISM_SCALE);
}


void CvAIVectorMemory::spreadGossip(PlayerTypes eTarget)
{
	/*	[TODO] Next draft. Idea: for each memory of ours that eTarget doesn't
		know, let eTarget add the pool index to its own index
		(CvGameMemoryPool::addRef) with a probability based on how vivid the
		memory is and how much eTarget trusts us. */
}


void CvAIVectorMemory::forgetOldMemories(int iTurn, int iMinStrength, int iMaxMemories)
{
	if (!isInitialized() || m_aiKnown.empty())
	{
		return;
	}
	ensureIndex();
	CvGameMemoryPool* pPool = GC.getGameMemoryPool();
	if (pPool == NULL || !isPoolInSync())
	{
		return;
	}
	/*	Strength of a memory: how much it mattered times how vivid it still is.
		Stored times 100 for precision, paired with the position in m_aiKnown. */
	std::vector<std::pair<int,int> > aStrengthPerPos;
	aStrengthPerPos.reserve(m_aiKnown.size());
	for (size_t i = 0; i < m_aiKnown.size(); i++)
	{
		GameStateMemory const* pMemory = pPool->get(m_aiKnown[i]);
		int iStrength = -1;
		if (pMemory != NULL)
		{
			iStrength = (pMemory->vividness(iTurn) * (abs(pMemory->iOutcome) * 100)).round();
		}
		aStrengthPerPos.push_back(std::make_pair(iStrength, (int)i));
	}
	// Weakest first; ties are broken by position, so the result is deterministic.
	std::sort(aStrengthPerPos.begin(), aStrengthPerPos.end());
	std::vector<bool> abForget(m_aiKnown.size(), false);
	int iRemaining = (int)m_aiKnown.size();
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
	std::vector<int> aiKeep;
	aiKeep.reserve(iRemaining);
	for (size_t i = 0; i < m_aiKnown.size(); i++)
	{
		if (abForget[i])
		{
			pPool->release(m_aiKnown[i]);
		}
		else
		{
			aiKeep.push_back(m_aiKnown[i]);
		}
	}
	m_aiKnown.swap(aiKeep);
	rebuildIndex();
}


void CvAIVectorMemory::forgetPlayer(PlayerTypes eSubject)
{
	FAssertBounds(0, MAX_CIV_PLAYERS, eSubject);
	m_aProfiles[eSubject].reset();
	if (!isInitialized() || m_aiKnown.empty())
	{
		return;
	}
	ensureIndex();
	CvGameMemoryPool* pPool = GC.getGameMemoryPool();
	if (pPool == NULL || !isPoolInSync())
	{
		return;
	}
	std::vector<int> aiKeep;
	aiKeep.reserve(m_aiKnown.size());
	for (size_t i = 0; i < m_aiKnown.size(); i++)
	{
		GameStateMemory const* pMemory = pPool->get(m_aiKnown[i]);
		if (pMemory != NULL && pMemory->eSubject == eSubject)
		{
			pPool->release(m_aiKnown[i]);
		}
		else
		{
			aiKeep.push_back(m_aiKnown[i]);
		}
	}
	if (aiKeep.size() != m_aiKnown.size())
	{
		m_aiKnown.swap(aiKeep);
		rebuildIndex();
	}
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
	{
		/*	If our indices have become meaningless (see uninit), then
			don't save them. */
		bool const bSaveKnown = (m_bIndexDirty || isPoolInSync());
		int const iKnown = (bSaveKnown ? (int)m_aiKnown.size() : 0);
		pStream->Write(iKnown);
		for (int i = 0; i < iKnown; i++)
		{
			pStream->Write(m_aiKnown[i]);
		}
	}
	// (The hyperplanes follow from the seed and the index from the pool.)
	for (int i = 0; i < MAX_CIV_PLAYERS; i++)
	{
		m_aProfiles[i].write(pStream);
	}
}


void CvAIVectorMemory::read(FDataStreamBase* pStream)
{
	/*	Whatever we knew belongs to a different game. Mustn't release it
		to the pool b/c the pool may already hold the loaded game's data. */
	m_aiKnown.clear();
	m_knowledge.clear();
	m_bIndexDirty = false;
	m_bInitialized = false;
	bool bInitialized;
	pStream->Read(&bInitialized);
	if (!bInitialized)
	{
		uninit();
		return;
	}
	{
		int iTempValue;
		pStream->Read(&iTempValue);
		m_eOwner = static_cast<PlayerTypes>(iTempValue);
	}
	pStream->Read(&m_iSeed);
	initHyperplanes();
	{
		int iKnown;
		pStream->Read(&iKnown);
		iKnown = std::max(0, iKnown);
		m_aiKnown.resize(iKnown);
		for (int i = 0; i < iKnown; i++)
		{
			pStream->Read(&m_aiKnown[i]);
		}
	}
	for (int i = 0; i < MAX_CIV_PLAYERS; i++)
	{
		m_aProfiles[i].read(pStream);
	}
	m_bInitialized = true;
	// The pool may not have been loaded yet; see ensureIndex.
	m_bIndexDirty = true;
}
// XANA: 05-02-2026 Realism System for Civ4 Game Artificial Intelligence
