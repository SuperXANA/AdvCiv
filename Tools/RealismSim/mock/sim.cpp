// Runs the real realism code (extracted from CvPlayerAI.cpp) in the mock world
// through a few diplomatic stories and prints how bond and trust develop.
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

// Read-only probe in the extracted event handler, after any immediate
// shock and before convergence. A tick can deliver several derived deeds.
struct EventTrace
{
	PlayerTypes subject;
	scaled base, surprise, stakes, outcome, trustAfterShock;
	EventTrace(PlayerTypes e = NO_PLAYER, scaled trust = 0)
		: subject(e), trustAfterShock(trust) {}
	void observe(PlayerTypes e, scaled weight, scaled factor, scaled cost,
			scaled result, scaled trust)
	{
		if (e != subject) return;
		base = weight;
		surprise = factor;
		stakes = cost;
		outcome = result;
		trustAfterShock = trust;
	}
};
static EventTrace trace;

#include "RealismImpl.gen.h" // the code under test

static int iFail = 0;
#define CHECK(cond) do { if (!(cond)) { printf("  CHECK FAILED line %d: %s\n", __LINE__, #cond); iFail++; } } while(0)

static char const* aszTrust[] = { "AbsDistrust", "Paranoid", "Distrustful", "Suspicious", "Wary",
		"Guarded", "Unwary", "Reliable", "Confident", "Credible", "AbsTrust" };
static char const* aszBond[] = { "Hated", "Resented", "Fractured", "Cold", "Distant", "Neutral",
		"Liked", "Warm", "Befriended", "Loved", "Devoted" };
static char const* aszAttitude[] = { "Furious", "Annoyed", "Cautious", "Pleased", "Friendly" };
static char const* aszMemory[NUM_MEMORY_TYPES];

static PlayerTypes const eAI = (PlayerTypes)0;	// the leader whose mind we watch
static PlayerTypes const eYou = (PlayerTypes)1;	// "the human" (not flagged human, so both sides think)
static PlayerTypes const eThird = (PlayerTypes)2;

static int g_iForcedMode = -1; // REALISM_DIPLO_MODE as if set in XML; -1: not set
static void resetWorld()
{
	for (int i = 0; i < MOCK_PLAYERS; i++) { delete g_apPlayers[i]; g_apPlayers[i] = NULL; }
	memset(&g_world, 0, sizeof(g_world));
	g_world.uiMapSeed = 123456u;
	g_world.bFinalInitialized = true;
	g_world.iKnownPlayers = 4;
	g_globals.m_vars.defines.clear();
	if (g_iForcedMode >= 0)
		g_globals.m_vars.defines["REALISM_DIPLO_MODE"] = g_iForcedMode;
	for (int i = 0; i < NUM_MEMORY_TYPES; i++) aszMemory[i] = "?";
	aszMemory[MEMORY_DECLARED_WAR] = "You declared war on us"; aszMemory[MEMORY_GIVE_HELP] = "You gave us help";
	aszMemory[MEMORY_TRADED_TECH_TO_US] = "You traded us tech"; aszMemory[MEMORY_ACCEPT_DEMAND] = "You gave us tribute";
	aszMemory[MEMORY_VOTED_FOR_US] = "You voted for us"; aszMemory[MEMORY_DECLARED_WAR_ON_FRIEND] = "You declared war on our friend";
	for (int i = 0; i < MOCK_PLAYERS; i++)
	{
		g_world.aiPower[i] = 100;
		g_world.aeWorstEnemy[i] = NO_TEAM;
		g_world.aeReligion[i] = NO_RELIGION;
		g_world.aePersonality[i] = (i % 2 == 0 ? MOCK_LEADER_A : MOCK_LEADER_B);
		g_aTeams[i].m_eID = (TeamTypes)i;
		g_apPlayers[i] = new CvPlayerAI();
		g_apPlayers[i]->m_eID = (PlayerTypes)i;
		g_apPlayers[i]->m_aiAttitude = g_world.aaiAttitude[i];
		memset(g_apPlayers[i]->m_aaiMemoryCount, 0, sizeof(g_apPlayers[i]->m_aaiMemoryCount));
	}
	// Leader A: roughly BtS-like numbers. Leader B: holds grudges (slow decay), cares more.
	for (int l = 0; l < MOCK_NUM_LEADERS; l++)
	{
		CvLeaderHeadInfo& k = g_globals.m_aLeaders[l];
		k.iWarmongerRespect = 1; k.iBaseAttitude = 0; k.iBasePeaceWeight = 4;
		for (int m = 0; m < NUM_MEMORY_TYPES; m++) { k.aiDecayRand[m] = (l == 0 ? 40 : 90); k.aiAttitudePercent[m] = 0; }
		int const iMult = (l == 0 ? 100 : 130);
		k.aiAttitudePercent[MEMORY_DECLARED_WAR] = -300 * iMult / 100;
		k.aiDecayRand[MEMORY_DECLARED_WAR] = (l == 0 ? 100 : 0);
		k.aiAttitudePercent[MEMORY_DECLARED_WAR_ON_FRIEND] = -100 * iMult / 100;
		k.aiAttitudePercent[MEMORY_GIVE_HELP] = 100;
		k.aiAttitudePercent[MEMORY_ACCEPT_DEMAND] = 100;
		k.aiAttitudePercent[MEMORY_TRADED_TECH_TO_US] = 10;
		k.aiAttitudePercent[MEMORY_VOTED_FOR_US] = 100;
	}
}

static void setWar(PlayerTypes e1, PlayerTypes e2, bool bWar)
{
	g_world.aabWar[e1][e2] = g_world.aabWar[e2][e1] = bWar;
	g_world.aiNumWars[e1] += (bWar ? 1 : -1); g_world.aiNumWars[e2] += (bWar ? 1 : -1);
	if (bWar) { g_world.aabOpenBorders[e1][e2] = g_world.aabOpenBorders[e2][e1] = false; g_world.aaiBonusTrade[e1][e2] = g_world.aaiBonusTrade[e2][e1] = 0; }
	else g_world.aaiWarSuccess[e1][e2] = g_world.aaiWarSuccess[e2][e1] = 0;
}
static void setTies(PlayerTypes e1, PlayerTypes e2, bool b)
{
	g_world.aabOpenBorders[e1][e2] = g_world.aabOpenBorders[e2][e1] = b;
	g_world.aaiBonusTrade[e1][e2] = g_world.aaiBonusTrade[e2][e1] = (b ? 5 : 0);
}

static char const* reason(PlayerTypes eOf, PlayerTypes eAbout)
{
	AIMemoryContextTypes eContext; MemoryTypes eMemory; bool bGood;
	if (!mockPlayer(eOf).AI_getTrustReason(eAbout, eContext, eMemory, bGood)) return "-";
	if (eMemory != NO_MEMORY) return aszMemory[eMemory];
	switch (eContext)
	{
	case AI_MEMORY_CONTEXT_KEPT_AGREEMENTS: return "You have honored our agreements";
	case AI_MEMORY_CONTEXT_RELIGION_CHANGE: return bGood ? "You embraced our faith" : "You abandoned our faith";
	case AI_MEMORY_CONTEXT_TRADED_WITH_ENEMY: return bGood ? "You stopped dealing with our worst enemy" : "You deal with our worst enemy";
	case AI_MEMORY_CONTEXT_WAR_ON_ENEMY: return bGood ? "You went to war against our enemy" : "You left us alone in our war";
	default: return "(other)";
	}
}
static void printRow(PlayerTypes eOf, PlayerTypes eAbout, char const* szNote = "")
{
	CvPlayerAI const& k = mockPlayer(eOf);
	printf("  t%3d | shows %-8s (%3d) | bond %4d %-10s | trust %4d (->%4d) %-11s | acts as %-8s | why: %-34s %s\n",
			g_world.iTurn, aszAttitude[k.AI_getAttitude(eAbout)], k.AI_getAttitudeVal(eAbout, false),
			k.AI_getBondValue(eAbout), aszBond[k.AI_getBond(eAbout)],
			k.AI_getTrustValue(eAbout), k.AI_getTrustTarget(eAbout), aszTrust[k.AI_getTrustLevel(eAbout)],
			aszAttitude[k.AI_getEffectiveAttitude(eAbout)], reason(eOf, eAbout), szNote);
}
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
		if (i % iPrintEvery == 0) printRow(eOf, eAbout);
	}
}
// A memory count goes up - the same call that AI_setMemoryCount makes
static void event(PlayerTypes eWitness, PlayerTypes eDoer, MemoryTypes eMemory, int iCount, char const* szNote)
{
	mockPlayer(eWitness).AI_perceiveMemoryChange(eDoer, eMemory, iCount);
	printRow(eWitness, eDoer, szNote);
}

// Drive the real turn hook. A negative argument omits that XML define.
static void testMemoryBudget(int iContacts, int iFloor, int iRate, int iLimit,
		int iExpectedBudget, int iExpectedWars)
{
	resetWorld();
	g_world.iKnownPlayers = iContacts + 1; // Includes the observer
	std::map<std::string, int>& xml = g_globals.m_vars.defines;
	if (iFloor >= 0) xml["REALISM_MIN_MEMORIES_PER_PLAYER"] = iFloor;
	if (iRate >= 0) xml["REALISM_MEMORIES_PER_CONTACT"] = iRate;
	if (iLimit >= 0) xml["REALISM_MAX_ADAPTIVE_MEMORIES"] = iLimit;

	// Aqasha (slot 1) remembers Nerath, a quiet friend and a very active donor.
	CvPlayerAI& k = mockPlayer((PlayerTypes)1);
	PlayerTypes const eRival = (PlayerTypes)0, eFriend = (PlayerTypes)2, eDonor = (PlayerTypes)3;
	k.AI_initMemory();
	CvAIVectorMemory& mem = k.memory();
	std::vector<scaled> obs;
	k.AI_observe(eRival, obs); // All three relationships have identical snapshots
	mem.recordMemory(eFriend, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, MEMORY_GIVE_HELP, obs, 50, 9, 60);
	for (int t = 9; t <= 49; t += 10)
		mem.recordMemory(eRival, AI_MEMORY_CONTEXT_WAR_DECLARATION, MEMORY_DECLARED_WAR, obs, -50, t, 60);
	for (int i = 0; i < 400; ++i)
		mem.recordMemory(eDonor, AI_MEMORY_CONTEXT_REQUEST_TO_HELP, MEMORY_GIVE_HELP, obs, 20, 308, 60);
	g_world.iTurn = 308;
	k.AI_updateDiploProfiles();
	CHECK(mem.getNumMemories() == 406);
	CHECK(k.AI_getTrustTarget(eRival) < 0 && k.AI_getTrustTarget(eFriend) == 8);
	g_world.iTurn = 309; // (turn + owner) % 10 == 0
	k.AI_updateDiploProfiles();
	int iWars = 0;
	for (int j = 0; j < mem.getNumMemories(); ++j)
		if (mem.getMemory(j).eSubject == eRival) ++iWars;
	CHECK(mem.getNumMemories() == iExpectedBudget);
	CHECK(iWars == iExpectedWars);
	CHECK(k.AI_getTrustTarget(eFriend) == (iExpectedWars > 0 ? 8 : 0));
	CHECK(iExpectedWars > 0 ? k.AI_getTrustTarget(eRival) < 0 : k.AI_getTrustTarget(eRival) == 0);
	printf("  %2d contacts, floor/rate/limit %d/%d/%d: %d deeds, %d wars, targets %d/%d\n",
			iContacts, iFloor, iRate, iLimit, mem.getNumMemories(), iWars,
			k.AI_getTrustTarget(eRival), k.AI_getTrustTarget(eFriend));
}

// Modes 0 and 1: the betrayal story must leave decisions untouched
static int testMode(int iMode)
{
	g_iForcedMode = iMode;
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = 9; setTies(eAI, eYou, true);
	run(30, eAI, eYou, 100);
	mockPlayer(eAI).AI_rememberEvent(eYou, MEMORY_DECLARED_WAR);
	int const iAfterFirst = mockPlayer(eAI).AI_getTrustValue(eYou);
	mockPlayer(eAI).AI_rememberEvent(eYou, MEMORY_DECLARED_WAR);
	CHECK(mockPlayer(eAI).AI_getTrustValue(eYou) == iAfterFirst);
	CHECK(mockPlayer(eAI).AI_getMemoryCount(eYou, MEMORY_DECLARED_WAR) == 6);
	run(10, eAI, eYou, 100);
	CvPlayerAI const& k = mockPlayer(eAI);
	CHECK(CvPlayerAI::AI_getRealismMode() == iMode);
	CHECK(k.AI_getEffectiveAttitude(eYou) == k.AI_getAttitude(eYou));
	CHECK(k.AI_getAttitudeShift(eYou) == 0);
	if (iMode == 0)
		CHECK(k.AI_getTrustValue(eYou) == 0 && k.AI_getBondValue(eYou) == 0 && !k.memory().isInitialized());
	else CHECK(k.AI_getTrustValue(eYou) < -30 && k.memory().getNumMemories() >= 1);
	printf("Mode %d: %s (%d check failures, %d asserts)\n", iMode, (iFail == 0 && g_iMockAsserts == 0 ? "OK" : "PROBLEMS FOUND"), iFail, g_iMockAsserts);
	return iFail + g_iMockAsserts;
}

#include "timing.h"

void CvGame::replaceMap(uint seed, bool bAutomated)
{
	g_world.uiMapSeed = seed;
	MockWorld* gDLL = &g_world;
	(void)gDLL; // The pre-fix code has no regeneration hook.
#include "Regeneration.gen.h"
}

static void testRegeneration()
{
	resetWorld();
	CvPlayerAI& ai = mockPlayer(eAI);
	CvPlayerAI& other = mockPlayer(eYou);
	ai.AI_initMemory();
	other.AI_initMemory();
	int const original = ai.memory().getSeed();
	scaled const oldWeight = ai.memory().getAttention(MEMORY_FEATURE_RAPPORT);
	GC.getGame().replaceMap(234567u, true);
	CHECK(!ai.memory().isInitialized() && !other.memory().isInitialized());
	ai.AI_initMemory();
	CHECK(ai.memory().getSeed() != original);
	// Manual regeneration can start above game turn zero with no elapsed turns.
	g_world.iTurn = 42;
	GC.getGame().replaceMap(345678u, false);
	CHECK(!ai.memory().isInitialized());
	g_world.aePersonality[eAI] = MOCK_LEADER_B;
	ai.AI_initMemory();
	FDataStreamBase regenerated;
	ai.memory().write(&regenerated);
	int const accepted = ai.memory().getSeed();
	scaled const newWeight = ai.memory().getAttention(MEMORY_FEATURE_RAPPORT);
	// Compare the stored seed, every attention weight and all profiles.
	ai.memory().uninit();
	ai.AI_initMemory();
	FDataStreamBase direct;
	ai.memory().write(&direct);
	CHECK(regenerated.m_aiData == direct.m_aiData);
	CHECK(oldWeight.getDouble() != newWeight.getDouble());
	printf("Map seeds (derived): original %d, rerolled %d, direct %d\n",
			original, accepted, ai.memory().getSeed());
	printf("Rapport attention: original %.6f, rerolled %.6f, direct %.6f\n",
			oldWeight.getDouble(), newWeight.getDouble(),
			ai.memory().getAttention(MEMORY_FEATURE_RAPPORT).getDouble());

	// Repeated initialization, reload and editor calls must retain existing deeds.
	ai.AI_perceiveMemoryChange(eYou, MEMORY_GIVE_HELP, 2);
	CHECK(ai.memory().getNumMemories() == 1);
	reload(ai);
	int const saved = ai.memory().getSeed();
	g_world.bEditor = true;
	GC.getGame().replaceMap(456789u, false);
	g_world.bEditor = false;
	g_world.iElapsedTurns = 2;
	GC.getGame().replaceMap(567890u, false);
	ai.AI_initMemory();
	CHECK(ai.memory().getSeed() == saved && ai.memory().getNumMemories() == 1);
}

int main(int argc, char** argv)
{
	if (argc > 1 && strcmp(argv[1], "--timing") == 0)
		return timingTests();
	if (argc > 1)
		return testMode(atoi(argv[1]));

	testRegeneration();
	printf("\n=== Story 1: The long con. 55 good turns with open borders, trade and favors, then you declare war.\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = 4; setTies(eAI, eYou, true);
	nextTurn(); printRow(eAI, eYou, "<- first contact");
	for (int i = 0; i < 6; i++)
	{
		run(9, eAI, eYou, 100, 12);
		event(eAI, eYou, (i % 2 == 0 ? MEMORY_TRADED_TECH_TO_US : MEMORY_GIVE_HELP), (i % 2 == 0 ? 1 : 2),
				(i % 2 == 0 ? "<- you traded a tech" : "<- you gave help"));
	}
	int const iTrustBefore = mockPlayer(eAI).AI_getTrustValue(eYou);
	CHECK(iTrustBefore > 15); CHECK(mockPlayer(eAI).AI_getBondValue(eYou) > 20);
	CHECK(mockPlayer(eAI).AI_getAttitude(eYou) == ATTITUDE_FRIENDLY);
	nextTurn();
	setWar(eAI, eYou, true); g_world.aaiAttitude[eAI][eYou] -= 9;
	event(eAI, eYou, MEMORY_DECLARED_WAR, 3, "<- YOU DECLARE WAR");
	int const iLongConTrustHit = iTrustBefore - mockPlayer(eAI).AI_getTrustValue(eYou);
	CHECK(iLongConTrustHit > 40);
	CHECK(strcmp(reason(eAI, eYou), "You declared war on us") == 0);
	g_world.aaiWarSuccess[eYou][eAI] = 30; g_world.aaiWarSuccess[eAI][eYou] = 10;
	run(20, eAI, eYou, 10, -6);
	setWar(eAI, eYou, false);
	printf("  ... peace; open borders and trade resume; attitude recovers to Pleased through ordinary modifiers.\n");
	setTies(eAI, eYou, true);
	run(100, eAI, eYou, 20, 5);
	CHECK(mockPlayer(eAI).AI_getAttitude(eYou) == ATTITUDE_PLEASED);
	CHECK(mockPlayer(eAI).AI_getTrustValue(eYou) < -20);
	CHECK(mockPlayer(eAI).AI_getEffectiveAttitude(eYou) == ATTITUDE_CAUTIOUS);

	printf("\n=== Story 2: The same war declaration on a leader who already disliked you and had no ties with you.\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = -7;
	run(60, eAI, eYou, 60);
	int const iTrustBefore2 = mockPlayer(eAI).AI_getTrustValue(eYou);
	nextTurn();
	setWar(eAI, eYou, true); g_world.aaiAttitude[eAI][eYou] -= 6;
	event(eAI, eYou, MEMORY_DECLARED_WAR, 3, "<- YOU DECLARE WAR");
	int const iEnemyTrustHit = iTrustBefore2 - mockPlayer(eAI).AI_getTrustValue(eYou);
	printf("  => immediate trust loss: %d here vs. %d for the betrayed friend\n", iEnemyTrustHit, iLongConTrustHit);
	CHECK(iLongConTrustHit > iEnemyTrustHit + 20);
	run(10, eAI, eYou, 10);

	printf("\n=== Story 3: The reliable partner. Open borders and trade for 300 turns, a favor now and then, attitude Pleased.\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = 5; setTies(eAI, eYou, true);
	int iFlips = 0, iLast = 0;
	for (int i = 1; i <= 300; i++)
	{
		if (i % 20 == 0 && g_world.aaiAttitude[eAI][eYou] < 7) g_world.aaiAttitude[eAI][eYou]++;
		nextTurn();
		if (i % 10 == 0) mockPlayer(eAI).AI_perceiveMemoryChange(eYou, (i % 30 == 0 ? MEMORY_GIVE_HELP : MEMORY_TRADED_TECH_TO_US), (i % 30 == 0 ? 2 : 1));
		int const iNow = mockPlayer(eAI).AI_getAttitudeShift(eYou);
		if (iNow != iLast) { iFlips++; iLast = iNow; }
		if (i % 50 == 0) printRow(eAI, eYou);
	}
	printf("  => acted-upon attitude changed %d time(s) in 300 turns; memories held: %d\n", iFlips, mockPlayer(eAI).memory().getNumMemories());
	CHECK(iFlips <= 2); CHECK(mockPlayer(eAI).AI_getTrustValue(eYou) >= 28);
	CHECK(mockPlayer(eAI).memory().getNumMemories() <= 60);

	printf("\n=== Story 4: Respected enemy. Annoyed with you over borders and religion, but you've always kept your word.\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = -4;
	for (int i = 0; i < 8; i++)
	{
		run(10, eAI, eYou, 100);
		mockPlayer(eAI).AI_perceiveMemoryChange(eYou, (i % 2 ? MEMORY_ACCEPT_DEMAND : MEMORY_VOTED_FOR_US), 2);
	}
	nextTurn(); printRow(eAI, eYou);
	CHECK(mockPlayer(eAI).AI_getAttitude(eYou) == ATTITUDE_ANNOYED);
	CHECK(mockPlayer(eAI).AI_getTrustValue(eYou) > 15); CHECK(mockPlayer(eAI).AI_getBondValue(eYou) < 0);

	printf("\n=== Story 5: Deeds derived from the AI's own evaluations (no MemoryTypes behind them).\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = 1; g_world.aeReligion[eAI] = MOCK_RELIGION_A; g_world.aeReligion[eYou] = MOCK_RELIGION_B;
	run(4, eAI, eYou, 100);
	g_world.aeReligion[eYou] = MOCK_RELIGION_A; g_world.aiConversionTimer[eYou] = 5;
	nextTurn(); printRow(eAI, eYou, "<- you converted to their religion");
	CHECK(mockPlayer(eAI).memory().getNumMemories() == 1);
	int const iTrustConverted = mockPlayer(eAI).AI_getTrustTarget(eYou);
	run(8, eAI, eYou, 100);
	g_world.aeWorstEnemy[eAI] = (TeamTypes)eThird; g_world.aaiRivalTradeAttitude[eAI][eYou] = -2;
	nextTurn(); printRow(eAI, eYou, "<- you trade with their worst enemy");
	CHECK(mockPlayer(eAI).memory().getNumMemories() == 2);
	// Smoothness: an unrelated change in the situation must not swing the expectation wildly
	CHECK(mockPlayer(eAI).AI_getTrustTarget(eYou) < iTrustConverted);
	int const iBeforeWar = mockPlayer(eAI).AI_getTrustTarget(eYou);
	run(8, eAI, eYou, 100);
	setWar(eAI, eThird, true); setWar(eYou, eThird, true); g_world.aabShareWar[eAI][eYou] = g_world.aabShareWar[eYou][eAI] = true;
	g_world.aaiRivalTradeAttitude[eAI][eYou] = 0;
	nextTurn(); printRow(eAI, eYou, "<- you both fight their worst enemy now");
	CHECK(mockPlayer(eAI).memory().getNumMemories() == 4);
	CHECK(mockPlayer(eAI).AI_getTrustTarget(eYou) > iBeforeWar);
	int const iBefore = mockPlayer(eAI).memory().getNumMemories();
	g_world.aeReligion[eAI] = MOCK_RELIGION_B; g_world.aiConversionTimer[eAI] = 5;
	nextTurn(); CHECK(mockPlayer(eAI).memory().getNumMemories() == iBefore); // their own conversion isn't your deed

	printf("\n=== Story 6: Personality. The same betrayal as seen by leader A and by leader B (grudge holder).\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = 6; g_world.aaiAttitude[eThird][eYou] = 6;
	g_world.aePersonality[eThird] = MOCK_LEADER_B;
	run(20, eAI, eYou, 100);
	nextTurn();
	mockPlayer(eAI).AI_perceiveMemoryChange(eYou, MEMORY_DECLARED_WAR, 3);
	mockPlayer(eThird).AI_perceiveMemoryChange(eYou, MEMORY_DECLARED_WAR, 3);
	printRow(eAI, eYou, "<- leader A"); printRow(eThird, eYou, "<- leader B");
	for (int i = 0; i < 4; i++) { run(50, eAI, eYou, 50); printRow(eThird, eYou, "<- leader B"); }
	CHECK(mockPlayer(eThird).AI_getTrustValue(eYou) < mockPlayer(eAI).AI_getTrustValue(eYou) - 10);
	CHECK(mockPlayer(eAI).AI_getTrustValue(eYou) > -45); // A is getting over it

	printf("\n=== Story 7: An old friend after one quarrel, an old rival after one favor (the bond at work).\n");
	resetWorld();
	g_world.aaiAttitude[eAI][eYou] = 12; g_world.aaiAttitude[eAI][eThird] = -9;
	run(80, eAI, eYou, 80);
	g_world.aaiAttitude[eAI][eYou] = 1; g_world.aaiAttitude[eAI][eThird] = 4; // a border spat; a big gift
	nextTurn();
	printRow(eAI, eYou, "<- old friend, attitude just fell to Cautious");
	printRow(eAI, eThird, "<- old rival, attitude just rose to Pleased");
	CHECK(mockPlayer(eAI).AI_getEffectiveAttitude(eYou) == ATTITUDE_PLEASED);
	CHECK(mockPlayer(eAI).AI_getEffectiveAttitude(eThird) == ATTITUDE_CAUTIOUS);
	run(60, eAI, eYou, 60); printRow(eAI, eThird, "<- 60 turns later the bond has caught up");
	CHECK(mockPlayer(eAI).AI_getAttitudeShift(eYou) == 0 && mockPlayer(eAI).AI_getAttitudeShift(eThird) == 0);

	printf("\n=== Save/load\n");
	{
		CvPlayerAI& k = mockPlayer(eAI);
		k.AI_perceiveMemoryChange(eYou, MEMORY_GIVE_HELP, 2);
		FDataStreamBase kStream; k.memory().write(&kStream);
		int const iTrust = k.AI_getTrustValue(eYou), iBond = k.AI_getBondValue(eYou), iMem = k.memory().getNumMemories();
		k.memory().uninit(); CHECK(k.AI_getBondValue(eYou) == 0);
		k.memory().read(&kStream);
		CHECK(k.AI_getTrustValue(eYou) == iTrust && k.AI_getBondValue(eYou) == iBond && k.memory().getNumMemories() == iMem);
		int const iTarget = k.AI_getTrustTarget(eYou); nextTurn();
		CHECK(abs(k.AI_getTrustTarget(eYou) - iTarget) <= 2);
		printf("  trust %d, bond %d, memories %d restored\n", iTrust, iBond, iMem);
	}
	printf("\n=== Memory budgets (-1 means omitted)\n");
	testMemoryBudget( 3, -1, -1,  -1, 256, 4);
	testMemoryBudget(11, -1, -1,  -1, 264, 4);
	testMemoryBudget(17, -1, -1,  -1, 384, 4);
	testMemoryBudget(11,  2, 25, 300, 275, 2);
	testMemoryBudget(17,  2, 25, 300, 300, 2);
	testMemoryBudget(17,  0, -1,  -1, 384, 0);
	testMemoryBudget(17, -1,  0,  -1, 256, 4);
	testMemoryBudget(17,  0,  0,  -1, 256, 0);
	testMemoryBudget(17, -1, -1, 100, 256, 4);
	testMemoryBudget(17, MAX_INT, MAX_INT, 384, 384, 5);
	testMemoryBudget(17, 4, 24, MAX_INT, 406, 5);
	printf("\n%s (%d check failures, %d asserts)\n", (iFail == 0 && g_iMockAsserts == 0 ? "ALL SCENARIO CHECKS PASSED" : "PROBLEMS FOUND"), iFail, g_iMockAsserts);
	return iFail + g_iMockAsserts;
}
