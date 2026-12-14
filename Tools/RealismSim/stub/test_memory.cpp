// Unit test of CvAIVectorMemory against the stub header. Not part of the mod.
#include "CvGameCoreDLL.h"
#include "CvAIVectorMemory.h"
#include <cstdio>
static int iFail = 0;
#define CHECK(cond) do { if (!(cond)) { printf("FAIL line %d: %s\n", __LINE__, #cond); iFail++; } } while(0)
static std::vector<scaled> obs(int a, int b, int c, int d, int e, int f) // tenths
{ std::vector<scaled> v; v.push_back(scaled(a,10)); v.push_back(scaled(b,10)); v.push_back(scaled(c,10));
  v.push_back(scaled(d,10)); v.push_back(scaled(e,10)); v.push_back(scaled(f,10)); return v; }
int main()
{
	PlayerTypes const eA = (PlayerTypes)0, eB = (PlayerTypes)1, eC = (PlayerTypes)2;
	std::vector<scaled> kEven(NUM_MEMORY_FEATURE_TYPES, scaled(1));
	CvAIVectorMemory kMem; kMem.init(eA, 12345, kEven);
	std::vector<scaled> kFriendly = obs(0, 6, 0, 10, 5, -10);
	std::vector<scaled> kNearly = obs(0, 5, 0, 10, 5, -10);
	std::vector<scaled> kHostile = obs(-6, -8, -5, -10, -5, 10);
	CHECK(kMem.predictOutcome(eB, kFriendly, 10) == 0);
	// One bad deed of weight 50: counts double, 100*100/(100+100) = 50
	kMem.recordMemory(eB, AI_MEMORY_CONTEXT_WAR_DECLARATION, MEMORY_DECLARED_WAR, kFriendly, -50, 10, 60);
	GameStateMemory const* pReason = NULL;
	int const iSame = kMem.predictOutcome(eB, kFriendly, 10, &pReason);
	int const iNear = kMem.predictOutcome(eB, kNearly, 10);
	int const iFar = kMem.predictOutcome(eB, kHostile, 10);
	int const iLater = kMem.predictOutcome(eB, kFriendly, 70);
	printf("bad deed -50: same situation %d, nearly the same %d, very different %d, one half-life later %d, other player %d\n",
			iSame, iNear, iFar, iLater, kMem.predictOutcome(eC, kFriendly, 10));
	CHECK(iSame == -50); CHECK(pReason != NULL && pReason->eMemory == MEMORY_DECLARED_WAR);
	CHECK(iNear <= iSame + 2 && iNear >= iSame);	// smooth: a small change in the situation changes little
	CHECK(iFar > iSame && iFar < 0);				// still counts, but less
	CHECK(iLater > iSame && iLater < 0);
	CHECK(kMem.predictOutcome(eC, kFriendly, 10) == 0); // deeds aren't held against others
	// A good deed of the same weight counts half as much: 50*100/150 = 33
	CvAIVectorMemory kGood; kGood.init(eA, 1, kEven);
	kGood.recordMemory(eB, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, MEMORY_GIVE_HELP, kFriendly, 50, 10, 60);
	CHECK(kGood.predictOutcome(eB, kFriendly, 10) == 33);
	// Good deeds add up with diminishing returns and never pass the end of the scale
	int iPrev = 33;
	for (int i = 0; i < 20; i++)
	{
		kGood.recordMemory(eB, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, MEMORY_GIVE_HELP, kFriendly, 50, 10, 60);
		int const iNow = kGood.predictOutcome(eB, kFriendly, 10);
		CHECK(iNow >= iPrev && iNow < REALISM_SCALE); iPrev = iNow;
	}
	// Mixed record: the reason is the deed that weighs most in the direction of the result
	kMem.recordMemory(eB, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, MEMORY_GIVE_HELP, kFriendly, 30, 12, 60);
	int const iMixed = kMem.predictOutcome(eB, kFriendly, 12, &pReason);
	printf("after a favor of 30: %d\n", iMixed);
	CHECK(iMixed > iSame && iMixed < 0 && pReason->eMemory == MEMORY_DECLARED_WAR);
	// Attention: a leader who only looks at one feature sees two situations alike that another tells apart
	{
		std::vector<scaled> kOnlyPower(NUM_MEMORY_FEATURE_TYPES, scaled(0)); kOnlyPower[MEMORY_FEATURE_POWER_BALANCE] = 1;
		CvAIVectorMemory kNarrow; kNarrow.init(eA, 1, kOnlyPower);
		std::vector<scaled> a = obs(3, 9, 0, 10, 10, -10), b = obs(3, -9, 0, -10, -10, 10);
		scaled arA[NUM_MEMORY_FEATURE_TYPES], arB[NUM_MEMORY_FEATURE_TYPES];
		for (int i = 0; i < NUM_MEMORY_FEATURE_TYPES; i++) { arA[i] = a[i]; arB[i] = b[i]; }
		CHECK(kNarrow.similarity(arA, arB).round() == 1);
		CHECK(kMem.similarity(arA, arB) < scaled(1, 2));
	}
	// findLatest, forgetting, forgetPlayer
	CHECK(kMem.findLatest(eB, AI_MEMORY_CONTEXT_REQUEST_TO_HELP) != NULL);
	CHECK(kMem.findLatest(eB, AI_MEMORY_CONTEXT_SPY_CAUGHT) == NULL);
	kMem.recordMemory(eC, AI_MEMORY_CONTEXT_VOTED_FOR_US, MEMORY_VOTED_FOR_US, kHostile, 5, 13, 10);
	CHECK(kMem.getNumMemories() == 3);
	kMem.forgetOldMemories(200, 3, 256); CHECK(kMem.getNumMemories() == 2);
	kMem.forgetOldMemories(200, 0, 1); CHECK(kMem.getNumMemories() == 1);
	CHECK(kMem.getMemory(0).eMemory == MEMORY_DECLARED_WAR); // the strongest survives
	// Save and load
	kMem.profile(eB).rTrust = -42; kMem.profile(eB).eReasonMemory = MEMORY_DECLARED_WAR;
	FDataStreamBase kStream; kMem.write(&kStream);
	CvAIVectorMemory kLoaded; kLoaded.read(&kStream);
	CHECK(kStream.m_iPos == kStream.m_aiData.size());
	CHECK(kLoaded.isInitialized() && kLoaded.getNumMemories() == 1 && kLoaded.getSeed() == 12345);
	CHECK(kLoaded.predictOutcome(eB, kFriendly, 200) == kMem.predictOutcome(eB, kFriendly, 200));
	CHECK(kLoaded.profile(eB).rTrust.round() == -42 && kLoaded.profile(eB).eReasonMemory == MEMORY_DECLARED_WAR);
	kMem.forgetPlayer(eB);
	CHECK(kMem.getNumMemories() == 0 && kMem.profile(eB).rTrust.round() == 0);
	FDataStreamBase kEmpty; CvAIVectorMemory kUninit; kUninit.write(&kEmpty); kLoaded.read(&kEmpty);
	CHECK(!kLoaded.isInitialized() && kLoaded.getNumMemories() == 0);
	printf(iFail == 0 ? "ALL TESTS PASSED\n" : "%d FAILURES\n", iFail);
	return iFail;
}
