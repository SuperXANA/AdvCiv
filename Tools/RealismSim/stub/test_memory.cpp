// Unit test of CvAIVectorMemory against the stub header. Not part of the mod.
#include "CvGameCoreDLL.h"
#include "CvAIVectorMemory.h"
#include <cstdio>
static int iFail = 0;
#define CHECK(cond) do { if (!(cond)) { printf("FAIL line %d: %s\n", __LINE__, #cond); iFail++; } } while(0)
static std::vector<scaled> obs(int a, int b, int c, int d, int e, int f) // tenths
{ std::vector<scaled> v; v.push_back(scaled(a,10)); v.push_back(scaled(b,10)); v.push_back(scaled(c,10));
  v.push_back(scaled(d,10)); v.push_back(scaled(e,10)); v.push_back(scaled(f,10)); return v; }

// Characterization tests for 4ed3ff8. All targets are fresh predictOutcome
// calls at a fixed turn. Pruning alone doesn't rewrite a cached profile.
static void testSharedCutoff()
{
	PlayerTypes const eAqasha = (PlayerTypes)0, eNerath = (PlayerTypes)1;
	PlayerTypes const eOther = (PlayerTypes)2;
	std::vector<scaled> kEven(NUM_MEMORY_FEATURE_TYPES, scaled(1));
	std::vector<scaled> kSame = obs(0, 6, 0, 10, 5, -10);
	for (int iNoise = 255; iNoise <= 256; ++iNoise)
	{
		CvAIVectorMemory k; k.init(eAqasha, 1, kEven);
		k.recordMemory(eNerath, AI_MEMORY_CONTEXT_WAR_DECLARATION,
				MEMORY_DECLARED_WAR, kSame, -50, 0, 60);
		for (int j = 0; j < iNoise; ++j)
			k.recordMemory(eOther, AI_MEMORY_CONTEXT_REQUEST_TO_HELP,
					MEMORY_GIVE_HELP, kSame, 10, 300, 60);
		CHECK(k.predictOutcome(eNerath, kSame, 300) == -14);
		k.forgetOldMemories(300, 2, 256);
		CHECK(k.getNumMemories() == 256);
		CHECK(k.predictOutcome(eNerath, kSame, 300) == (iNoise == 255 ? -14 : 0));
	}

	// Equal raw strength: remove the earlier insertion, even if negative.
	CvAIVectorMemory kTie; kTie.init(eAqasha, 1, kEven);
	kTie.recordMemory(eNerath, AI_MEMORY_CONTEXT_WAR_DECLARATION,
			MEMORY_DECLARED_WAR, kSame, -10, 20, 60);
	for (int i = 0; i < 256; ++i)
		kTie.recordMemory(eOther, AI_MEMORY_CONTEXT_REQUEST_TO_HELP,
				MEMORY_GIVE_HELP, kSame, 10, 20, 60);
	kTie.forgetOldMemories(20, 2, 256);
	CHECK(kTie.getNumMemories() == 256);
	CHECK(kTie.findLatest(eNerath, AI_MEMORY_CONTEXT_WAR_DECLARATION) == NULL);

	// The floor is inclusive at 2, independent of available space and sign.
	CvAIVectorMemory kFade; kFade.init(eAqasha, 1, kEven);
	kFade.recordMemory(eNerath, AI_MEMORY_CONTEXT_WAR_DECLARATION,
			MEMORY_DECLARED_WAR, kSame, -4, 0, 60);
	kFade.recordMemory(eOther, AI_MEMORY_CONTEXT_REQUEST_TO_HELP,
			MEMORY_GIVE_HELP, kSame, 4, 0, 60);
	kFade.forgetOldMemories(60, 2, 256);
	CHECK(kFade.getNumMemories() == 2);
	kFade.forgetOldMemories(70, 2, 256);
	CHECK(kFade.getNumMemories() == 0);
}

// Same four wars, same quiet friend's favor, six bursts of unrelated help.
// The observing player is slot zero, so its forget turns are multiples of 10.
static void testLongRivalry(int iCivs, int iHelpPerSweep, bool bConcentrated,
		int iExpectedCount, int iExpectedRival, int iExpectedFriend)
{
	PlayerTypes const eAqasha = (PlayerTypes)0, eNerath = (PlayerTypes)1;
	PlayerTypes const eFriend = (PlayerTypes)2;
	std::vector<scaled> kEven(NUM_MEMORY_FEATURE_TYPES, scaled(1));
	std::vector<scaled> kSame = obs(0, 6, 0, 10, 5, -10);
	CvAIVectorMemory k; k.init(eAqasha, 1, kEven);
	for (int t = 0; t <= 600; t += 10)
	{
		if (t <= 300 && t % 100 == 0)
			k.recordMemory(eNerath, AI_MEMORY_CONTEXT_WAR_DECLARATION,
					MEMORY_DECLARED_WAR, kSame, -50, t, 60);
		if (t == 300)
			k.recordMemory(eFriend, AI_MEMORY_CONTEXT_REQUEST_TO_HELP,
					MEMORY_GIVE_HELP, kSame, 50, t, 60);
		if (t >= 550)
		{
			for (int j = 0; j < iHelpPerSweep; ++j)
			{
				int const iSubject = 3 + (bConcentrated ? 0 : j % (iCivs - 3));
				k.recordMemory((PlayerTypes)iSubject, AI_MEMORY_CONTEXT_REQUEST_TO_HELP,
						MEMORY_GIVE_HELP, kSame, 20, t, 60);
			}
		}
		if (t == 600)
		{
			CHECK(k.getNumMemories() == 5 + 6 * iHelpPerSweep);
			CHECK(k.predictOutcome(eNerath, kSame, t) == -33);
			CHECK(k.predictOutcome(eFriend, kSame, t) == 8);
		}
		k.forgetOldMemories(t, 2, 256);
	}
	CHECK(k.getNumMemories() == iExpectedCount);
	CHECK(k.predictOutcome(eNerath, kSame, 600) == iExpectedRival);
	CHECK(k.predictOutcome(eFriend, kSame, 600) == iExpectedFriend);
	int iWars = 0, iFavors = 0;
	for (int n = 0; n < k.getNumMemories(); ++n)
	{
		if (k.getMemory(n).eSubject == eNerath) ++iWars;
		if (k.getMemory(n).eSubject == eFriend) ++iFavors;
		if (n > 0) CHECK(k.getMemory(n-1).iTurn <= k.getMemory(n).iTurn);
	}
	CHECK(iWars == (iExpectedRival == 0 ? 0 : 4));
	CHECK(iFavors == (iExpectedFriend == 0 ? 0 : 1));
}

// Two inactive subjects compete with an old rivalry for the last slots.
// Fading precedes protection, later positions win ties, and the compacted
// vector still supports findLatest and a byte-identical save/load round trip.
static void testReservations()
{
	PlayerTypes const eAqasha = (PlayerTypes)0, eNerath = (PlayerTypes)1;
	PlayerTypes const eFriend = (PlayerTypes)2, eBusy = (PlayerTypes)3;
	bool abActive[MAX_CIV_PLAYERS] = { false };
	abActive[eNerath] = abActive[eFriend] = abActive[eBusy] = true;
	std::vector<scaled> v(NUM_MEMORY_FEATURE_TYPES, scaled(1));
	CvAIVectorMemory k; k.init(eAqasha, 42, v);
	k.recordMemory((PlayerTypes)4, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, MEMORY_GIVE_HELP, v, 9, 0, 60);
	k.recordMemory((PlayerTypes)5, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, MEMORY_GIVE_HELP, v, 9, 0, 60);
	k.recordMemory(eFriend, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, MEMORY_GIVE_HELP, v, 2, 0, 60);
	k.recordMemory(eFriend, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, MEMORY_GIVE_HELP, v, 4, 0, 60);
	for (int t = 0; t <= 40; t += 10)
		k.recordMemory(eNerath, AI_MEMORY_CONTEXT_WAR_DECLARATION, MEMORY_DECLARED_WAR, v, -10, t, 60);
	for (int i = 0; i < 16; i++)
		k.recordMemory(eBusy, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, MEMORY_GIVE_HELP, v, 20+i%2, 60, 60);
	k.forgetOldMemories(60, 2, 12, 4, abActive);
	CHECK(k.getNumMemories() == 12);
	CHECK(k.getMemory(0).eSubject == eFriend && k.getMemory(0).iOutcome == 4);
	for (int j = 1; j <= 4; j++)
		CHECK(k.getMemory(j).eSubject == eNerath && k.getMemory(j).iTurn == 10*j);
	for (int n = 5; n < 12; n++)
		CHECK(k.getMemory(n).eSubject == eBusy && k.getMemory(n).iOutcome == 21);
	CHECK(k.findLatest(eNerath, AI_MEMORY_CONTEXT_WAR_DECLARATION) == &k.getMemory(4));
	FDataStreamBase first, second; k.write(&first);
	CvAIVectorMemory loaded; loaded.read(&first);
	loaded.forgetOldMemories(60, 2, 12, 4, abActive);
	loaded.write(&second);
	CHECK(first.m_aiData == second.m_aiData);
	abActive[eNerath] = false;
	loaded.forgetOldMemories(60, 2, 8, 4, abActive);
	CHECK(loaded.getNumMemories() == 8 && loaded.predictOutcome(eNerath, v, 60) == 0);
	loaded.forgetPlayer(eFriend);
	CHECK(loaded.getNumMemories() == 7 && loaded.predictOutcome(eFriend, v, 60) == 0);
}

static void testLargeSums()
{
	std::vector<scaled> v(NUM_MEMORY_FEATURE_TYPES, scaled(1));
	CvAIVectorMemory k; k.init((PlayerTypes)0, 0, v);
	PlayerTypes const eRival = (PlayerTypes)1, eFriend = (PlayerTypes)2;
	for (int i = 1; i <= 192; i++)
	{
		k.recordMemory(eRival, AI_MEMORY_CONTEXT_WAR_DECLARATION, MEMORY_DECLARED_WAR, v, -100, 0, 60);
		k.recordMemory(eFriend, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, MEMORY_GIVE_HELP, v, 100, 0, 60);
		if (i == 53 || i == 192)
			CHECK(k.predictOutcome(eRival, v, 0) == (i == 53 ? -99 : -100));
	}
	CHECK(k.predictOutcome(eFriend, v, 0) == 99);
}

int main()
{
	testReservations();
	testLargeSums();
	testSharedCutoff();
	testLongRivalry( 4,  3, false,  23, -33, 8);
	testLongRivalry(18,  3, false,  23, -33, 8); // Same total, more slots
	testLongRivalry(18, 45, false, 256,   0, 0);
	testLongRivalry(18, 45, true,  256,   0, 0); // All help from one subject
	testLongRivalry( 4, 45, true,  256,   0, 0);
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
