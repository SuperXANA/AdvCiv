// RealismSim only. Selected fields from SuperXANA/MLPCiv at
// 88b5f5873016bded54011abb09ee8744b043d99e (master),
// Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml.
// LEADER_DEFAULTS L185-853, LEADER_AQASHA L2147-2383,
// LEADER_NERATH L19483-19719, LEADER_RUSA L27264-27513.
// AdvCiv 1.14 copies defaults, then replaces the supplied keys.
// Empty MemoryDecays lists preserve the entire inherited array.
#ifndef REALISM_SIM_MLP_LEADERS_H
#define REALISM_SIM_MLP_LEADERS_H

enum MLPLeader { MLP_AQASHA, MLP_NERATH, MLP_RUSA, NUM_MLP_LEADERS };

static char const* mlpLeaderName(MLPLeader e)
{
	static char const* const names[] = { "Aqasha", "Nerath", "Rusa Imperio" };
	return names[e];
}

static void loadMLPLeader(CvLeaderHeadInfo& k, MLPLeader e)
{
	// All three explicitly set tech trade to +10. Rusa also overrides
	// refusal to join war. The other values come from LEADER_DEFAULTS
	// with missing percentages initialized to zero.
	struct Entry { MemoryTypes type; int decay, percent; };
	static Entry const entries[] = {
		{ MEMORY_DECLARED_WAR, 150, -300 },
		{ MEMORY_DECLARED_WAR_ON_FRIEND, 120, -100 },
		{ MEMORY_HIRED_WAR_ALLY, 75, -200 },
		{ MEMORY_NUKED_US, 120, -200 },
		{ MEMORY_NUKED_FRIEND, 80, -100 },
		{ MEMORY_RAZED_CITY, 75, -250 },
		{ MEMORY_RAZED_HOLY_CITY, 150, -200 },
		{ MEMORY_SPY_CAUGHT, 40, -100 },
		{ MEMORY_GIVE_HELP, 150, 100 },
		{ MEMORY_REFUSED_HELP, 100, -100 },
		{ MEMORY_ACCEPT_DEMAND, 30, 100 },
		{ MEMORY_REJECTED_DEMAND, 90, -100 },
		{ MEMORY_ACCEPTED_RELIGION, 100, 100 },
		{ MEMORY_DENIED_RELIGION, 50, -100 },
		{ MEMORY_ACCEPTED_CIVIC, 100, 100 },
		{ MEMORY_DENIED_CIVIC, 50, -100 },
		{ MEMORY_ACCEPTED_JOIN_WAR, 100, 100 },
		{ MEMORY_DENIED_JOIN_WAR, 100, -100 },
		{ MEMORY_ACCEPTED_STOP_TRADING, 50, 50 },
		{ MEMORY_DENIED_STOP_TRADING, 50, -100 },
		{ MEMORY_STOPPED_TRADING, 60, -100 },
		{ MEMORY_STOPPED_TRADING_RECENT, 18, 0 },
		{ MEMORY_HIRED_TRADE_EMBARGO, 60, -100 },
		{ MEMORY_MADE_DEMAND, 30, -100 },
		{ MEMORY_CANCELLED_VASSAL_AGREEMENT, 10, 0 },
		{ MEMORY_MADE_DEMAND_RECENT, 20, 0 },
		{ MEMORY_CANCELLED_OPEN_BORDERS, 10, 0 },
		{ MEMORY_CANCELLED_DEFENSIVE_PACT, 10, 0 },
		{ MEMORY_TRADED_TECH_TO_US, 25, 10 },
		{ MEMORY_RECEIVED_TECH_FROM_ANY, 20, 0 },
		{ MEMORY_VOTED_AGAINST_US, 10, -200 },
		{ MEMORY_VOTED_FOR_US, 10, 200 },
		{ MEMORY_EVENT_GOOD_TO_US, 50, 100 },
		{ MEMORY_EVENT_BAD_TO_US, 50, -100 },
		{ MEMORY_LIBERATED_CITIES, 150, 150 },
		{ MEMORY_INDEPENDENCE, 30, 100 },
		{ MEMORY_DECLARED_WAR_RECENT, 11, 0 },
	};
	FAssert(sizeof(entries) / sizeof(entries[0]) == NUM_MEMORY_TYPES);
	for (unsigned int i = 0; i < sizeof(entries) / sizeof(entries[0]); i++)
	{
		Entry const& entry = entries[i];
		k.aiDecayRand[entry.type] = entry.decay;
		k.aiAttitudePercent[entry.type] = entry.percent;
	}
	if (e == MLP_RUSA)
		k.aiAttitudePercent[MEMORY_DENIED_JOIN_WAR] = -200;

	// Columns in MLPLeader order. These six values are explicit.
	static int const aiWarmongerRespect[] = { 0, -3, 2 };
	static int const aiBaseAttitude[] = { 0, 0, -1 };
	static int const aiBasePeaceWeight[] = { 0, 0, -1 };
	static int const aiSameReligionLimit[] = { 4, 4, 3 };
	static int const aiFavoriteCivicLimit[] = { 3, 3, 4 };
	static int const aiShareWarLimit[] = { 2, 2, 6 };
	k.iWarmongerRespect = aiWarmongerRespect[e];
	k.iBaseAttitude = aiBaseAttitude[e];
	k.iBasePeaceWeight = aiBasePeaceWeight[e];
	k.iSameReligionAttitudeChangeLimit = aiSameReligionLimit[e];
	k.iFavoriteCivicAttitudeChangeLimit = aiFavoriteCivicLimit[e];
	k.iShareWarAttitudeChangeLimit = aiShareWarLimit[e];
	// War and peace limits are inherited. The mock already supplies
	// the correct inherited +2 for open borders, defensive pacts and trade.
	k.iAtWarAttitudeChangeLimit = 5;
	k.iAtPeaceAttitudeChangeLimit = 1;
}
#endif
