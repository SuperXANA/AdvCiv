// Behavioural test of CvAIVectorMemory against the stub header. Not part of the mod.
#include "CvGameCoreDLL.h"
#include "CvAIVectorMemory.h"
#include <cstdio>
static CvGlobals g; CvGlobals& CvGlobals::getInstance() { return g; }
static int iFail = 0;
#define CHECK(cond) do { if (!(cond)) { printf("FAIL line %d: %s\n", __LINE__, #cond); iFail++; } } while(0)
static std::vector<scaled> obs(int a, int b, int c, int d, int e, int f) // tenths
{ std::vector<scaled> v; v.push_back(scaled(a,10)); v.push_back(scaled(b,10)); v.push_back(scaled(c,10));
  v.push_back(scaled(d,10)); v.push_back(scaled(e,10)); v.push_back(scaled(f,10)); return v; }
int main()
{
	g.m_pGameMemoryPool = new CvGameMemoryPool();
	CvGameMemoryPool& kPool = *g.m_pGameMemoryPool;
	PlayerTypes const eA = (PlayerTypes)0, eB = (PlayerTypes)1, eC = (PlayerTypes)2;
	CvAIVectorMemory kMem; kMem.init(eA, 12345);
	// Friendly, entangled situation: B backstabs us on turn 10
	std::vector<scaled> kFriendly = obs(0, 6, 0, 10, 5, -10);
	std::vector<scaled> kHostile = obs(-6, -8, -5, -10, -5, 10);
	CHECK(kMem.predictOutcome(eB, AI_MEMORY_CONTEXT_GENERAL_KNOWLEDGE, kFriendly, 10) == 0);
	kMem.recordMemory(eB, AI_MEMORY_CONTEXT_WAR_DECLARATION, kFriendly, -90, 10, 60);
	int const iFresh = kMem.predictOutcome(eB, AI_MEMORY_CONTEXT_GENERAL_KNOWLEDGE, kFriendly, 10);
	int const iSpecific = kMem.predictOutcome(eB, AI_MEMORY_CONTEXT_WAR_DECLARATION, kFriendly, 10);
	int const iOtherCtx = kMem.predictOutcome(eB, AI_MEMORY_CONTEXT_SPY_CAUGHT, kFriendly, 10);
	int const iLater = kMem.predictOutcome(eB, AI_MEMORY_CONTEXT_GENERAL_KNOWLEDGE, kFriendly, 70);
	int const iMuchLater = kMem.predictOutcome(eB, AI_MEMORY_CONTEXT_GENERAL_KNOWLEDGE, kFriendly, 250);
	int const iOtherPlayer = kMem.predictOutcome(eC, AI_MEMORY_CONTEXT_GENERAL_KNOWLEDGE, kFriendly, 10);
	int const iOpposite = kMem.predictOutcome(eB, AI_MEMORY_CONTEXT_GENERAL_KNOWLEDGE, kHostile, 10);
	printf("fresh %d, specific ctx %d, other ctx %d, after one half-life %d, after four %d, other player %d, opposite situation %d\n",
			iFresh, iSpecific, iOtherCtx, iLater, iMuchLater, iOtherPlayer, iOpposite);
	CHECK(iFresh == -90); CHECK(iSpecific == -90); CHECK(iOtherCtx == 0);
	CHECK(iLater == -45); CHECK(iMuchLater > iLater && iMuchLater < 0);
	CHECK(iOtherPlayer < 0 && iOtherPlayer > iFresh); // generalizes, weaker
	CHECK(iOpposite == 0); // mirrored snapshot shares no hyperplane side
	// Good deeds in the same situation pull the expectation back up
	kMem.recordMemory(eB, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, kFriendly, 40, 12, 60);
	kMem.recordMemory(eB, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, kFriendly, 40, 13, 60);
	int const iMixed = kMem.predictOutcome(eB, AI_MEMORY_CONTEXT_GENERAL_KNOWLEDGE, kFriendly, 13);
	printf("mixed record %d\n", iMixed); CHECK(iMixed > iFresh && iMixed < 40);
	CHECK(kMem.getNumMemories() == 3 && kPool.size() == 3);
	// Save and load: pool first, then player; and the other way round
	for (int iOrder = 0; iOrder < 2; iOrder++)
	{
		FDataStreamBase kPoolStream, kMemStream;
		kPool.write(&kPoolStream); kMem.write(&kMemStream);
		CvAIVectorMemory kLoaded;
		CvGameMemoryPool* pOld = g.m_pGameMemoryPool;
		g.m_pGameMemoryPool = new CvGameMemoryPool();
		if (iOrder == 0) { g.m_pGameMemoryPool->read(&kPoolStream); kLoaded.read(&kMemStream); }
		else { kLoaded.read(&kMemStream); g.m_pGameMemoryPool->read(&kPoolStream); }
		CHECK(kLoaded.predictOutcome(eB, AI_MEMORY_CONTEXT_GENERAL_KNOWLEDGE, kFriendly, 13) == iMixed);
		CHECK(kLoaded.getNumMemories() == 3);
		kLoaded.uninit();
		CHECK(g.m_pGameMemoryPool->get(0) == NULL); // released on uninit
		delete g.m_pGameMemoryPool; g.m_pGameMemoryPool = pOld;
	}
	// Forgetting: weak memories go, slots get reused
	kMem.recordMemory(eC, AI_MEMORY_CONTEXT_VOTED_FOR_US, kHostile, 5, 13, 10);
	CHECK(kMem.getNumMemories() == 4);
	kMem.forgetOldMemories(200, 3, 256);
	printf("after forgetting at turn 200: %d memories\n", kMem.getNumMemories());
	CHECK(kMem.getNumMemories() == 3); CHECK(kPool.get(3) == NULL);
	kMem.forgetOldMemories(200, 0, 2); CHECK(kMem.getNumMemories() == 2);
	int const iReused = kMem.recordMemory(eC, AI_MEMORY_CONTEXT_SPY_CAUGHT, kHostile, -20, 200, 30);
	CHECK(iReused < 4 && kPool.size() == 4);
	kMem.forgetPlayer(eC);
	CHECK(kMem.predictOutcome(eC, AI_MEMORY_CONTEXT_SPY_CAUGHT, kHostile, 200) == 0);
	// A cleared pool must not be corrupted by stale indices
	kPool.clear();
	CHECK(kMem.predictOutcome(eB, AI_MEMORY_CONTEXT_GENERAL_KNOWLEDGE, kFriendly, 200) == 0);
	CvAIVectorMemory kOther; kOther.init(eB, 777);
	kOther.recordMemory(eA, AI_MEMORY_CONTEXT_MADE_DEMAND, kFriendly, -30, 201, 30);
	kMem.uninit(); // stale indices: must not release kOther's memory
	CHECK(kPool.get(0) != NULL && kPool.get(0)->iRefCount == 1);
	// Different seeds group situations differently (bucket signatures differ somewhere)
	int iDiff = 0;
	for (int i = -10; i <= 10; i += 4) for (int j = -10; j <= 10; j += 4)
	{
		CvAIVectorMemory k1, k2; k1.init(eA, 1); k2.init(eA, 99999);
		std::vector<scaled> q = obs(i, j, 3, -2, 5, 1), r = obs(i + 3, j - 3, 3, -2, 5, 1);
		k1.recordMemory(eB, AI_MEMORY_CONTEXT_MADE_DEMAND, q, -50, 1, 50);
		k2.recordMemory(eB, AI_MEMORY_CONTEXT_MADE_DEMAND, q, -50, 1, 50);
		if (k1.predictOutcome(eB, AI_MEMORY_CONTEXT_MADE_DEMAND, r, 1) != k2.predictOutcome(eB, AI_MEMORY_CONTEXT_MADE_DEMAND, r, 1)) iDiff++;
	}
	printf("seed-dependent recalls: %d of 36 probes differ\n", iDiff); CHECK(iDiff > 0);
	printf(iFail == 0 ? "ALL TESTS PASSED\n" : "%d FAILURES\n", iFail);
	return iFail;
}
