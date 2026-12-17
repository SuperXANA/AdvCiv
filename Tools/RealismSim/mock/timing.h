// Included by sim.cpp. Keep the same inputs runnable on the unmodified DLL
// sources. The external regression checks compare the emitted measurements.
#include "MLPLeaders.h"

static CvPlayerAI& beginCase(MLPLeader leader, int attitude = 16, bool snapshot = true, bool thirdPartyWar = false)
{
	resetWorld();
	CvPlayerAI& ai = mockPlayer(eAI);
	loadMLPLeader(GC.getInfo(ai.getPersonalityType()), leader);
	g_world.iTurn = 41; // no periodic agreement or pruning
	g_world.aaiAttitude[eAI][eYou] = attitude;
	g_world.aaiAttitude[eAI][eThird] = attitude;
	if (thirdPartyWar) setWar(eAI, eThird, true);
	if (snapshot) ai.AI_updateDiploProfiles();
	else ai.AI_initMemory();
	// A controlled starting trust, independent of the empty deed history.
	ai.memory().profile(eYou).rTrust = 60;
	ai.memory().profile(eThird).rTrust = 60;
	CHECK(ai.AI_trustInertia() == 7);
	return ai;
}

static void reload(CvPlayerAI& ai)
{
	FDataStreamBase stream;
	ai.memory().write(&stream);
	ai.memory().uninit();
	ai.memory().read(&stream);
	FDataStreamBase copy;
	ai.memory().write(&copy);
	CHECK(copy.m_aiData == stream.m_aiData);
}

// A tick is the observer's update. Its trust delta includes convergence.
// The other rows measure only the immediate effect of the named action.
static void step(MLPLeader leader, char const* scenario, char const* action,
		MemoryTypes memory = NO_MEMORY, PlayerTypes subject = eYou)
{
	CvPlayerAI& ai = mockPlayer(eAI);
	CvAIVectorMemory& store = ai.memory();
	DiplomacyProfile const& profile = store.profile(subject);
	int const before = store.getNumMemories();
	scaled const trust = profile.rTrust;
	trace = EventTrace(subject, trust);
	int const attitude = ai.AI_getAttitudeVal(subject, false);
	if (memory != NO_MEMORY)
		ai.AI_rememberEvent(subject, memory);
	else if (!strcmp(action, "tick"))
		ai.AI_updateDiploProfiles();
	else if (!strcmp(action, "direct"))
		ai.AI_perceiveEvent(subject, AI_MEMORY_CONTEXT_EVENT_BAD_TO_US, -25, 50);
	else if (!strcmp(action, "cancel"))
		ai.AI_setMemoryCount(subject, MEMORY_CANCELLED_OPEN_BORDERS, 2);
	else if (!strcmp(action, "raze"))
		ai.AI_changeMemoryCount(subject, MEMORY_RAZED_CITY, 2);
	else if (!strcmp(action, "holy"))
		ai.AI_changeMemoryCount(subject, MEMORY_RAZED_HOLY_CITY, 2);
	else if (!strcmp(action, "secondary"))
		ai.AI_changeMemoryCount(subject, MEMORY_DECLARED_WAR, 2);
	else CHECK(false);

	int const n = store.getNumMemories();
	GameStateMemory const* deed = (n > before ? &store.getMemory(n-1) : NULL);
	printf("%s,%s,%s,%d,%d,%d,%d,%d,%d,%d,%d,%.5f,%.5f,%.5f,%.5f,%.5f,%d,%d,%d,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f\n",
			mlpLeaderName(leader), scenario, action, g_world.iTurn, (int)subject,
			attitude, ai.AI_getAttitudeVal(subject, false), n-before, n,
			deed ? deed->iOutcome : 0, deed ? deed->iHalfLife : 0,
			deed ? deed->arFeatures[MEMORY_FEATURE_RAPPORT].getDouble() : 0.,
			deed ? deed->arFeatures[MEMORY_FEATURE_ENTANGLEMENT].getDouble() : 0.,
			trust.getDouble(), (profile.rTrust - trust).getDouble(), profile.rTrust.getDouble(),
			profile.iTrustTarget, profile.rBond.round(), profile.iAttitudeShift,
			trace.base.getDouble(), trace.surprise.getDouble(), trace.stakes.getDouble(),
			trace.outcome.getDouble(), (trace.trustAfterShock - trust).getDouble(),
			(profile.rTrust - trace.trustAfterShock).getDouble());
	trace = EventTrace();
}

static void timingCases(MLPLeader l)
{
	// Fixed base weight control. The other cases enter through count changes.
	beginCase(l);
	step(l, "control", "direct");
	g_world.aaiAttitude[eAI][eYou] = -4;
	step(l, "control", "direct");
	++g_world.iTurn;
	step(l, "control", "tick");

	beginCase(l);
	step(l, "war", "declare", MEMORY_DECLARED_WAR);
	setWar(eAI, eYou, true);
	// The native queue refreshes attitudes after war. Supply a controlled
	// nonpositive result, since the mock cannot calculate a whole empire.
	g_world.aaiAttitude[eAI][eYou] = -4;
	++g_world.iTurn;
	step(l, "war", "tick");

	beginCase(l, -4);
	step(l, "enemy", "declare", MEMORY_DECLARED_WAR);
	beginCase(l);
	step(l, "secondary", "secondary");

	beginCase(l);
	step(l, "war_raze", "declare", MEMORY_DECLARED_WAR);
	setWar(eAI, eYou, true);
	g_world.aaiAttitude[eAI][eYou] = -4;
	step(l, "war_raze", "raze");
	step(l, "war_raze", "holy");
	++g_world.iTurn;
	step(l, "war_raze", "tick");
	for (int i = 0; i < 29; ++i)
	{
		++g_world.iTurn;
		mockPlayer(eAI).AI_updateDiploProfiles();
	}
	step(l, "war_raze", "tick");

	// Isolate the two counts without a preceding war shock. Stress input:
	// a refreshed wartime attitude would ordinarily be nonpositive.
	beginCase(l);
	step(l, "holy_pair", "raze");
	step(l, "holy_pair", "holy");
	// CvPlayer::applyEvent can loop twice for one -2 modifier.
	beginCase(l);
	step(l, "one_event", "bad", MEMORY_EVENT_BAD_TO_US);
	step(l, "one_event", "bad", MEMORY_EVENT_BAD_TO_US);
	++g_world.iTurn;
	step(l, "one_event", "tick");

	beginCase(l, 16, true, true);
	step(l, "independent", "spy", MEMORY_SPY_CAUGHT);
	step(l, "independent", "refuse", MEMORY_DENIED_JOIN_WAR);
	++g_world.iTurn;
	step(l, "independent", "tick");
	beginCase(l, 16, true, true);
	step(l, "reverse", "refuse", MEMORY_DENIED_JOIN_WAR);
	step(l, "reverse", "spy", MEMORY_SPY_CAUGHT);

	// The following pair uses genuine XML values. Cancellation is neutral.
	beginCase(l, 6, false);
	setTies(eAI, eYou, true);
	g_world.aabDefensivePact[eAI][eYou] = true;
	mockPlayer(eAI).AI_updateDiploProfiles();
	mockPlayer(eAI).memory().profile(eYou).rTrust = 60;
	g_world.aabOpenBorders[eAI][eYou] = false;
	g_world.aabDefensivePact[eAI][eYou] = false;
	step(l, "ties", "cancel");
	step(l, "ties", "declare", MEMORY_DECLARED_WAR);
	// Stress a custom nonzero cancellation to expose first-notice gating.
	beginCase(l);
	GC.getInfo(MOCK_LEADER_A).aiAttitudePercent[MEMORY_CANCELLED_OPEN_BORDERS] = -100;
	step(l, "custom", "cancel");
	step(l, "custom", "declare", MEMORY_DECLARED_WAR);

	// Met, but no relationship update yet. Cache change crosses zero.
	beginCase(l, 2, false).memory().profile(eYou).rTrust = 0;
	step(l, "first", "declare", MEMORY_DECLARED_WAR);
	reload(mockPlayer(eAI));
	setWar(eAI, eYou, true);
	step(l, "first", "raze");
	++g_world.iTurn;
	step(l, "first", "tick");
	beginCase(l, 0, false).memory().profile(eYou).rTrust = 0;
	step(l, "neutral", "declare", MEMORY_DECLARED_WAR);
	beginCase(l, 2).memory().profile(eYou).rTrust = 0;
	step(l, "known", "declare", MEMORY_DECLARED_WAR);
	beginCase(l, 2, false).memory().profile(eYou).rTrust = 0;
	g_world.iKnownPlayers = 1;
	step(l, "unmet_guard", "declare", MEMORY_DECLARED_WAR);

	beginCase(l, 0, false).memory().profile(eYou).rTrust = 0;
	step(l, "first_help", "help", MEMORY_GIVE_HELP);
	beginCase(l, 21, false).memory().profile(eYou).rTrust = 0;
	step(l, "saturated", "declare", MEMORY_DECLARED_WAR);
	reload(mockPlayer(eAI));
	step(l, "saturated", "declare", MEMORY_DECLARED_WAR);

	// A global turn increment alone does not start a new interval.
	beginCase(l);
	++g_world.iTurn;
	step(l, "boundary", "spy", MEMORY_SPY_CAUGHT);
	step(l, "boundary", "tick");
	step(l, "boundary", "spy", MEMORY_SPY_CAUGHT);
	beginCase(l);
	step(l, "no_update", "spy", MEMORY_SPY_CAUGHT);
	reload(mockPlayer(eAI));
	++g_world.iTurn;
	step(l, "no_update", "spy", MEMORY_SPY_CAUGHT);
	beginCase(l);
	++g_world.iTurn;
	step(l, "fallen", "spy", MEMORY_SPY_CAUGHT);
	g_world.aaiAttitude[eAI][eYou] = -4;
	step(l, "fallen", "tick");
	step(l, "fallen", "spy", MEMORY_SPY_CAUGHT);

	// The observer detects two changes at the end of the old interval.
	beginCase(l, 16, false);
	g_world.aeReligion[eAI] = g_world.aeReligion[eYou] = MOCK_RELIGION_A;
	mockPlayer(eAI).AI_updateDiploProfiles();
	mockPlayer(eAI).memory().profile(eYou).rTrust = 60;
	step(l, "derived", "spy", MEMORY_SPY_CAUGHT);
	g_world.aeReligion[eYou] = MOCK_RELIGION_B;
	g_world.aiConversionTimer[eYou] = 3;
	g_world.aaiRivalTradeAttitude[eAI][eYou] = -2;
	++g_world.iTurn;
	step(l, "derived", "tick");

	beginCase(l);
	step(l, "subjects", "spy", MEMORY_SPY_CAUGHT);
	step(l, "subjects", "spy", MEMORY_SPY_CAUGHT, eThird);
	step(l, "subjects", "help", MEMORY_GIVE_HELP);
	step(l, "subjects", "spy", MEMORY_SPY_CAUGHT);

	// A zero-weight timer and a downward correction are not new deeds.
	CvPlayerAI& ai = beginCase(l);
	ai.AI_setMemoryCount(eYou, MEMORY_DECLARED_WAR_RECENT, 2);
	ai.AI_setMemoryCount(eYou, MEMORY_DECLARED_WAR_RECENT, 0);
	CHECK(ai.memory().getNumMemories() == 0);
	step(l, "reset", "spy", MEMORY_SPY_CAUGHT);
	ai.AI_setMemoryCount(eYou, MEMORY_SPY_CAUGHT, 2);
	ai.AI_setMemoryCount(eYou, MEMORY_SPY_CAUGHT, 0);
	CHECK(ai.memory().getNumMemories() == 1);
	ai.memory().forgetPlayer(eYou);
	CHECK(ai.memory().profile(eYou).uiStateFlags == 0);
	step(l, "reset", "spy", MEMORY_SPY_CAUGHT);

	// An observer with no profile or initialized memory must also work.
	resetWorld();
	loadMLPLeader(GC.getInfo(MOCK_LEADER_A), l);
	g_world.aaiAttitude[eAI][eYou] = 2;
	step(l, "cold", "declare", MEMORY_DECLARED_WAR);
	CHECK(mockPlayer(eAI).memory().isInitialized());
}

static int timingTests()
{
	printf("observer,scenario,action,turn,subject,attitude_before,attitude_after,added,records,"
			"outcome,half_life,deed_rapport,deed_ties,trust_before,delta,trust_after,target,bond,shift,"
			"base,surprise,stakes,raw_outcome,immediate,convergence\n");
	for (int i = 0; i < NUM_MLP_LEADERS; ++i)
		timingCases(static_cast<MLPLeader>(i));
	return iFail + g_iMockAsserts;
}
