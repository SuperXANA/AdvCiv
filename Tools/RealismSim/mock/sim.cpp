// Runs the real realism code (extracted from CvPlayerAI.cpp) in the mock world
// through a few diplomatic stories and prints how the feelings develop.
// Not part of the mod.
#include "CvGameCoreDLL.h"
#include "CvAIVectorMemory.h"
#include <cstring>

int g_iMockAsserts = 0;
MockWorld g_world;
static CvGlobals g_globals;
CvGlobals& CvGlobals::getInstance() { return g_globals; }
static CvPlayerAI* g_apPlayers[MOCK_PLAYERS];
static CvTeamAI g_aTeams[MOCK_PLAYERS];
CvPlayerAI& mockPlayer(PlayerTypes e) { return *g_apPlayers[e]; }
CvTeamAI& mockTeam(TeamTypes e) { return g_aTeams[e]; }
CvPlayerAI::CvPlayerAI() : m_eID(NO_PLAYER), m_bWasFinancialTrouble(false) { m_pMemory = new CvAIVectorMemory(); }
CvPlayerAI::~CvPlayerAI() { delete m_pMemory; }

#include "RealismImpl.gen.h" // the code under test

static int iFail = 0;
#define CHECK(cond) do { if (!(cond)) { printf("  CHECK FAILED line %d: %s\n", __LINE__, #cond); iFail++; } } while(0)

static char const* aszTrust[] = { "AbsDistrust", "Paranoid", "Distrustful", "Suspicious", "Wary",
		"Guarded", "Unwary", "Reliable", "Confident", "Credible", "AbsTrust" };
static char const* aszAmity[] = { "Hated", "Resented", "Fractured", "Cold", "Distant", "Neutral",
		"Liked", "Warm", "Befriended", "Loved", "Devoted" };
static char const* aszEmotion[] = { "Calm", "Angry", "Fearful", "Greedy", "Grateful", "Confident", "Suspicious" };
static char const* aszIntensity[] = { "calm", "low", "medium", "high", "intense" };
static char const* aszAttitude[] = { "Furious", "Annoyed", "Cautious", "Pleased", "Friendly" };
static char const* aszScene[] = { "Default", "MilVictory", "MilDefeat", "EcoBoom", "EcoCrisis",
		"Isolated", "Dominant", "Pleading", "Demanding" };

static PlayerTypes const eAI = (PlayerTypes)0;	// the leader whose mind we watch
static PlayerTypes const eYou = (PlayerTypes)1;	// "the human" (not flagged human, so both sides think)
static PlayerTypes const eThird = (PlayerTypes)2;
static PlayerTypes const eFourth = (PlayerTypes)3;

static int g_iForcedMode = -1; // REALISM_DIPLO_MODE as if set in XML; -1: not set
static void resetWorld(int iSeedVariant = 0)
{
	CvGameMemoryPool* pOld = g_globals.m_pGameMemoryPool;
	for (int i = 0; i < MOCK_PLAYERS; i++) { delete g_apPlayers[i]; g_apPlayers[i] = NULL; }
	delete pOld;
	g_globals.m_pGameMemoryPool = new CvGameMemoryPool();
	memset(&g_world, 0, sizeof(g_world));
	g_world.bFinalInitialized = true;
	g_world.iRealismModeXML = g_iForcedMode;
	for (int i = 0; i < MOCK_PLAYERS; i++)
	{
		g_world.aiPower[i] = 100;
		g_world.aeWorstEnemy[i] = NO_TEAM;
		g_world.aeReligion[i] = NO_RELIGION;
		g_world.aePersonality[i] = (i % 2 == 0 ? MOCK_LEADER_A : MOCK_LEADER_B);
		g_aTeams[i].m_eID = (TeamTypes)i;
		g_apPlayers[i] = new CvPlayerAI();
		g_apPlayers[i]->m_eID = (PlayerTypes)i;
	}
	// Leader A: roughly BtS-like numbers. Leader B: holds grudges (slow decay), cares more.
	for (int l = 0; l < MOCK_NUM_LEADERS; l++)
	{
		CvLeaderHeadInfo& k = g_globals.m_aLeaders[l];
		for (int m = 0; m < NUM_MEMORY_TYPES; m++) { k.aiDecayRand[m] = (l == 0 ? 40 : 90); k.aiAttitudePercent[m] = 0; }
		int const iMult = (l == 0 ? 100 : 130);
		k.aiAttitudePercent[MEMORY_DECLARED_WAR] = -300 * iMult / 100;
		k.aiDecayRand[MEMORY_DECLARED_WAR] = (l == 0 ? 100 : 0);
		k.aiAttitudePercent[MEMORY_DECLARED_WAR_ON_FRIEND] = -100 * iMult / 100;
		k.aiAttitudePercent[MEMORY_RAZED_CITY] = -200 * iMult / 100;
		k.aiAttitudePercent[MEMORY_GIVE_HELP] = 100;
		k.aiAttitudePercent[MEMORY_REFUSED_HELP] = -100;
		k.aiAttitudePercent[MEMORY_ACCEPT_DEMAND] = 100;
		k.aiAttitudePercent[MEMORY_REJECTED_DEMAND] = -100;
		k.aiAttitudePercent[MEMORY_TRADED_TECH_TO_US] = 10;
		k.aiAttitudePercent[MEMORY_STOPPED_TRADING] = -100;
		k.aiAttitudePercent[MEMORY_VOTED_FOR_US] = 100;
		k.aiAttitudePercent[MEMORY_LIBERATED_CITIES] = 150;
		k.aiAttitudePercent[MEMORY_ACCEPTED_JOIN_WAR] = 100;
	}
	(void)iSeedVariant;
}

static void setWar(PlayerTypes e1, PlayerTypes e2, bool bWar)
{
	g_world.aabWar[e1][e2] = g_world.aabWar[e2][e1] = bWar;
	g_world.aiNumWars[e1] += (bWar ? 1 : -1); g_world.aiNumWars[e2] += (bWar ? 1 : -1);
	if (bWar) { g_world.aabOpenBorders[e1][e2] = g_world.aabOpenBorders[e2][e1] = false;
		g_world.aabDefensivePact[e1][e2] = g_world.aabDefensivePact[e2][e1] = false; }
	else g_world.aaiWarSuccess[e1][e2] = g_world.aaiWarSuccess[e2][e1] = 0;
}

static void printRow(PlayerTypes eOf, PlayerTypes eAbout, char const* szNote = "")
{
	CvPlayerAI const& k = mockPlayer(eOf);
	printf("  t%3d | att %3d %-8s | amity %4d %-10s | trust %4d (->%4d) %-11s | %-10s %-7s | feel %4d | disp %4d | acts as %-8s | %-10s %s\n",
			g_world.iTurn, k.AI_getAttitudeVal(eAbout, false), aszAttitude[k.AI_getAttitude(eAbout)],
			k.AI_getAmityValue(eAbout), aszAmity[k.AI_getAmity(eAbout)],
			k.AI_getTrustValue(eAbout), k.AI_getTrustTarget(eAbout), aszTrust[k.AI_getTrustLevel(eAbout)],
			aszEmotion[k.AI_getEmotion(eAbout)], aszIntensity[k.AI_getEmotionIntensity(eAbout)],
			k.AI_getFeeling(eAbout), k.AI_getDisposition(eAbout),
			aszAttitude[k.AI_getEffectiveAttitude(eAbout)], aszScene[k.AI_getDiploScene(eAbout)], szNote);
}

// One game turn: every player updates its profiles at the start of its turn
static void nextTurn()
{
	g_world.iTurn++;
	for (int i = 0; i < MOCK_PLAYERS; i++)
	{
		if (g_world.aiConversionTimer[i] > 0) g_world.aiConversionTimer[i]--;
		mockPlayer((PlayerTypes)i).AI_updateDiploProfiles();
	}
}
static void run(int iTurns, PlayerTypes eOf, PlayerTypes eAbout, int iPrintEvery, int iAttitudeDriftTo = MAX_INT)
{
	for (int i = 1; i <= iTurns; i++)
	{
		if (iAttitudeDriftTo != MAX_INT && i % 4 == 0)
		{
			int& iAtt = g_world.aaiAttitude[eOf][eAbout];
			if (iAtt < iAttitudeDriftTo) iAtt++; else if (iAtt > iAttitudeDriftTo) iAtt--;
		}
		nextTurn();
		if (i % iPrintEvery == 0 || i == iTurns) printRow(eOf, eAbout);
	}
}
// A memory count goes up - the same call that AI_setMemoryCount makes
static void event(PlayerTypes eWitness, PlayerTypes eDoer, MemoryTypes eMemory, int iCount, char const* szNote)
{
	mockPlayer(eWitness).AI_perceiveMemoryChange(eDoer, eMemory, iCount);
	printRow(eWitness, eDoer, szNote);
}

static void event(PlayerTypes eWitness, PlayerTypes eDoer, MemoryTypes eMemory, int iCount, char const* szNote);
static void run(int iTurns, PlayerTypes eOf, PlayerTypes eAbout, int iPrintEvery, int iAttitudeDriftTo);
// Modes 0 and 1: the betrayal story must leave decisions untouched
static int testMode(int iMode)
{
	g_iForcedMode = iMode;
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = 9; g_world.aabOpenBorders[eAI][eYou] = g_world.aabOpenBorders[eYou][eAI] = true;
	run(30, eAI, eYou, 100, MAX_INT);
	event(eAI, eYou, MEMORY_DECLARED_WAR, 3, "<- YOU DECLARE WAR");
	run(10, eAI, eYou, 10, MAX_INT);
	CvPlayerAI const& k = mockPlayer(eAI);
	CHECK(CvPlayerAI::AI_getRealismMode() == iMode);
	CHECK(k.AI_getEffectiveAttitude(eYou) == k.AI_getAttitude(eYou));
	CHECK(k.AI_getAttitudeShift(eYou) == 0);
	if (iMode == 0)
	{
		CHECK(k.AI_getTrustValue(eYou) == 0 && k.AI_getAmityValue(eYou) == 0 && k.AI_getDisposition(eYou) == 0);
		CHECK(k.memory().getNumMemories() == 0 && !k.memory().isInitialized() && g_globals.m_pGameMemoryPool->size() == 0);
	}
	else
	{
		CHECK(k.AI_getTrustValue(eYou) < -30 && k.memory().getNumMemories() == 1);
		CHECK(k.AI_getDisposition(eYou) < -25);
	}
	printf("\nMode %d: %s (%d check failures, %d asserts)\n", iMode, (iFail == 0 && g_iMockAsserts == 0 ? "OK" : "PROBLEMS FOUND"), iFail, g_iMockAsserts);
	return iFail + g_iMockAsserts;
}

int main(int argc, char** argv)
{
	if (argc > 1)
		return testMode(atoi(argv[1]));
	printf("\n=== Story 1: The long con. 60 good turns with open borders and favors, then you declare war.\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = 4; g_world.aabOpenBorders[eAI][eYou] = g_world.aabOpenBorders[eYou][eAI] = true;
	g_world.aaiBonusTrade[eAI][eYou] = 5;
	nextTurn(); printRow(eAI, eYou, "<- first contact");
	for (int i = 0; i < 6; i++)
	{
		run(9, eAI, eYou, 100, 12);
		event(eAI, eYou, (i % 2 == 0 ? MEMORY_TRADED_TECH_TO_US : MEMORY_GIVE_HELP), (i % 2 == 0 ? 1 : 2),
				(i % 2 == 0 ? "<- you traded a tech" : "<- you gave help"));
	}
	int const iTrustBefore = mockPlayer(eAI).AI_getTrustValue(eYou);
	int const iAmityBefore = mockPlayer(eAI).AI_getAmityValue(eYou);
	CHECK(iTrustBefore > 10); CHECK(iAmityBefore > 20);
	CHECK(mockPlayer(eAI).AI_getAttitude(eYou) == ATTITUDE_FRIENDLY);
	nextTurn();
	setWar(eAI, eYou, true); g_world.aaiAttitude[eAI][eYou] -= 9; // DoW memory + lost open borders
	event(eAI, eYou, MEMORY_DECLARED_WAR, 3, "<- YOU DECLARE WAR");
	int const iTrustBetrayed = mockPlayer(eAI).AI_getTrustValue(eYou);
	CHECK(iTrustBetrayed < iTrustBefore - 40);
	CHECK(mockPlayer(eAI).AI_getEmotion(eYou) == EMOTION_ANGRY);
	CHECK(mockPlayer(eAI).AI_getEmotionIntensity(eYou) >= EMOTIONINTENSITY_HIGH);
	g_world.aaiWarSuccess[eYou][eAI] = 30; g_world.aaiWarSuccess[eAI][eYou] = 10;
	run(20, eAI, eYou, 5, -6);
	setWar(eAI, eYou, false);
	printf("  ... peace. 80 quiet turns; attitude recovers to Pleased through ordinary modifiers.\n");
	run(80, eAI, eYou, 10, 5);
	CHECK(mockPlayer(eAI).AI_getAttitude(eYou) == ATTITUDE_PLEASED);
	// The headline behaviour: looks Pleased again, but hasn't forgotten
	CHECK(mockPlayer(eAI).AI_getTrustValue(eYou) < -20);
	printf("  => shows %s, trust level %s, acts as %s\n", aszAttitude[mockPlayer(eAI).AI_getAttitude(eYou)],
			aszTrust[mockPlayer(eAI).AI_getTrustLevel(eYou)], aszAttitude[mockPlayer(eAI).AI_getEffectiveAttitude(eYou)]);
	int const iLongConTrustHit = iTrustBefore - iTrustBetrayed;

	printf("\n=== Story 2: Same war declaration, but on a leader who already disliked you and had no ties with you.\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = -7;
	run(60, eAI, eYou, 30);
	int const iTrustBefore2 = mockPlayer(eAI).AI_getTrustValue(eYou);
	nextTurn();
	setWar(eAI, eYou, true); g_world.aaiAttitude[eAI][eYou] -= 6;
	event(eAI, eYou, MEMORY_DECLARED_WAR, 3, "<- YOU DECLARE WAR");
	int const iEnemyTrustHit = iTrustBefore2 - mockPlayer(eAI).AI_getTrustValue(eYou);
	printf("  => immediate trust loss: %d here vs. %d for the betrayed friend\n", iEnemyTrustHit, iLongConTrustHit);
	CHECK(iLongConTrustHit > iEnemyTrustHit + 20);
	run(10, eAI, eYou, 5);

	printf("\n=== Story 3: The reliable partner. 150 turns of steady small favors, attitude Pleased.\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = 5; g_world.aabOpenBorders[eAI][eYou] = g_world.aabOpenBorders[eYou][eAI] = true;
	for (int i = 0; i < 15; i++)
	{
		run(10, eAI, eYou, 100, 7);
		mockPlayer(eAI).AI_perceiveMemoryChange(eYou, (i % 3 == 2 ? MEMORY_GIVE_HELP : MEMORY_TRADED_TECH_TO_US), (i % 3 == 2 ? 2 : 1));
		if (i % 3 == 2) printRow(eAI, eYou, "<- after tech, tech, help");
	}
	CHECK(mockPlayer(eAI).AI_getTrustValue(eYou) >= 20);
	CHECK(mockPlayer(eAI).AI_getAttitudeShift(eYou) >= 0);
	{	// Flip-flop check: count how often the acted-upon attitude changes over 150 more turns of the same
		int iFlips = 0; int iLast = mockPlayer(eAI).AI_getAttitudeShift(eYou);
		for (int i = 0; i < 150; i++)
		{
			nextTurn();
			if (i % 10 == 9) mockPlayer(eAI).AI_perceiveMemoryChange(eYou, (i % 30 == 29 ? MEMORY_GIVE_HELP : MEMORY_TRADED_TECH_TO_US), (i % 30 == 29 ? 2 : 1));
			int const iNow = mockPlayer(eAI).AI_getAttitudeShift(eYou);
			if (iNow != iLast) { iFlips++; iLast = iNow; }
		}
		printRow(eAI, eYou, "<- after 300 turns");
		printf("  => acted-upon attitude changed %d times in the last 150 turns\n", iFlips);
		CHECK(iFlips <= 3);
		CHECK(mockPlayer(eAI).AI_getTrustValue(eYou) >= 28); // Reliable or better
	}
	printf("  => memories held: %d, pool size %d\n", mockPlayer(eAI).memory().getNumMemories(), g_globals.m_pGameMemoryPool->size());

	printf("\n=== Story 4: Respected enemy. Annoyed with you over borders and religion, but you've always kept your word.\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = -4;
	for (int i = 0; i < 8; i++)
	{
		run(10, eAI, eYou, 100);
		mockPlayer(eAI).AI_perceiveMemoryChange(eYou, (i % 2 ? MEMORY_ACCEPT_DEMAND : MEMORY_VOTED_FOR_US), 2);
	}
	printRow(eAI, eYou);
	CHECK(mockPlayer(eAI).AI_getAttitude(eYou) == ATTITUDE_ANNOYED);
	CHECK(mockPlayer(eAI).AI_getTrustValue(eYou) > 15); // trusted though disliked
	CHECK(mockPlayer(eAI).AI_getAmityValue(eYou) < 0);

	printf("\n=== Story 5: Events derived from the AI's own evaluations (no MemoryTypes behind them).\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = 1; g_world.aeReligion[eAI] = MOCK_RELIGION_A; g_world.aeReligion[eYou] = MOCK_RELIGION_B;
	run(5, eAI, eYou, 5);
	g_world.aeReligion[eYou] = MOCK_RELIGION_A; g_world.aiConversionTimer[eYou] = 5;
	nextTurn(); printRow(eAI, eYou, "<- you converted to their religion");
	CHECK(mockPlayer(eAI).memory().getNumMemories() == 1);
	CHECK(mockPlayer(eAI).AI_getEmotion(eYou) == EMOTION_GRATEFUL);
	run(8, eAI, eYou, 8);
	g_world.aeWorstEnemy[eAI] = (TeamTypes)eThird; g_world.aaiRivalTradeAttitude[eAI][eYou] = -2;
	nextTurn(); printRow(eAI, eYou, "<- you trade with their worst enemy");
	CHECK(mockPlayer(eAI).memory().getNumMemories() == 2);
	run(8, eAI, eYou, 8);
	setWar(eAI, eThird, true); setWar(eYou, eThird, true); g_world.aabShareWar[eAI][eYou] = g_world.aabShareWar[eYou][eAI] = true;
	g_world.aaiRivalTradeAttitude[eAI][eYou] = 0;
	nextTurn(); printRow(eAI, eYou, "<- you both fight their worst enemy now");
	CHECK(mockPlayer(eAI).memory().getNumMemories() == 4); // stopped trading with enemy + war on enemy
	// It was the AI who changed religion: not your doing, no event
	int const iBefore = mockPlayer(eAI).memory().getNumMemories();
	g_world.aeReligion[eAI] = MOCK_RELIGION_B; g_world.aiConversionTimer[eAI] = 5;
	nextTurn(); CHECK(mockPlayer(eAI).memory().getNumMemories() == iBefore);

	printf("\n=== Story 6: Once bitten, twice shy. After being backstabbed by a friend, how does the leader feel about ANOTHER friend in the same position?\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = 9; g_world.aabOpenBorders[eAI][eYou] = g_world.aabOpenBorders[eYou][eAI] = true; g_world.aaiBonusTrade[eAI][eYou] = 5;
	g_world.aaiAttitude[eAI][eThird] = 9; g_world.aabOpenBorders[eAI][eThird] = g_world.aabOpenBorders[eThird][eAI] = true; g_world.aaiBonusTrade[eAI][eThird] = 5;
	g_world.aaiAttitude[eAI][eFourth] = -8; g_world.aiPower[eFourth] = 60;
	run(20, eAI, eThird, 20);
	nextTurn(); mockPlayer(eAI).AI_perceiveMemoryChange(eYou, MEMORY_DECLARED_WAR, 3);
	nextTurn();
	printRow(eAI, eYou, "<- the backstabber");
	printRow(eAI, eThird, "<- the innocent friend in the same situation");
	printRow(eAI, eFourth, "<- a disliked, weaker neighbor (different situation)");
	CHECK(mockPlayer(eAI).AI_getFeeling(eThird) < 0);
	CHECK(mockPlayer(eAI).AI_getFeeling(eThird) > mockPlayer(eAI).AI_getFeeling(eYou));
	CHECK(mockPlayer(eAI).AI_getFeeling(eFourth) == 0);

	printf("\n=== Story 7: Personality. The same war declaration on leader A (forgets in 40-100 turns) and leader B (grudge holder).\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = 6; g_world.aaiAttitude[eThird][eYou] = 6; g_world.aaiAttitude[eYou][eAI] = 0;
	// eAI and eThird are leader A; compare with a leader-B player watching the same events
	g_world.aePersonality[eThird] = MOCK_LEADER_B;
	run(20, eAI, eYou, 100);
	nextTurn();
	mockPlayer(eAI).AI_perceiveMemoryChange(eYou, MEMORY_DECLARED_WAR, 3);
	mockPlayer(eThird).AI_perceiveMemoryChange(eYou, MEMORY_DECLARED_WAR, 3);
	printRow(eAI, eYou, "<- leader A"); printRow(eThird, eYou, "<- leader B");
	for (int i = 0; i < 4; i++) { run(40, eAI, eYou, 100); run(0, eThird, eYou, 1); printRow(eThird, eYou, "<- leader B"); }
	CHECK(mockPlayer(eThird).AI_getTrustValue(eYou) < mockPlayer(eAI).AI_getTrustValue(eYou));

	printf("\n=== Mode switch and save/load\n");
	{
		// Mode 1 (shadow): feelings are tracked, decisions untouched
		CvPlayerAI const& k = mockPlayer(eThird);
		CHECK(k.AI_getDisposition(eYou) <= -25);
		CHECK(k.AI_getAttitudeShift(eYou) == -1); // mode 2 is the default
		CHECK(k.AI_getAttitude(eYou) == ATTITUDE_PLEASED && k.AI_getEffectiveAttitude(eYou) == ATTITUDE_CAUTIOUS);
		// Round trip through the save format
		FDataStreamBase kPoolStream, kMemStream;
		g_globals.m_pGameMemoryPool->write(&kPoolStream);
		mockPlayer(eThird).memory().write(&kMemStream);
		int const iTrust = k.AI_getTrustValue(eYou), iDisp = k.AI_getDisposition(eYou), iMem = k.memory().getNumMemories();
		int const iAmity = k.AI_getAmityValue(eYou);
		mockPlayer(eThird).memory().uninit();
		CHECK(k.AI_getTrustValue(eYou) == 0);
		mockPlayer(eThird).memory().read(&kMemStream);
		CvGameMemoryPool* pOld = g_globals.m_pGameMemoryPool; g_globals.m_pGameMemoryPool = new CvGameMemoryPool();
		g_globals.m_pGameMemoryPool->read(&kPoolStream); delete pOld;
		CHECK(k.AI_getTrustValue(eYou) == iTrust); CHECK(k.AI_getDisposition(eYou) == iDisp);
		CHECK(k.AI_getAmityValue(eYou) == iAmity);
		int const iFeeling = k.AI_getFeeling(eYou);
		nextTurn();
		CHECK(k.memory().getNumMemories() == iMem);
		CHECK(abs(k.AI_getFeeling(eYou) - iFeeling) <= 1);
		printf("  save/load: trust %d, disposition %d, memories %d restored\n", iTrust, iDisp, iMem);
	}
	printf("\n%s (%d check failures, %d asserts)\n", (iFail == 0 && g_iMockAsserts == 0 ? "ALL SCENARIO CHECKS PASSED" : "PROBLEMS FOUND"), iFail, g_iMockAsserts);
	return iFail + g_iMockAsserts;
}
