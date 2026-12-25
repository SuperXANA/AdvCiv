// A standalone console test. Include no game precompiled header or engine.
#include "LoopIdentity.h"
#include "../CvSeedSnapshot.h"
#include <cstdio>
#include <cstdlib>
#include <climits>

#define CHECK(expr) do { if (!(expr)) { \
	std::fprintf(stderr, "Loop identity failure at line %d: %s\n", __LINE__, #expr); \
	std::exit(1); } } while (0)

namespace
{
	using LoopIdentity::Actor;
	using LoopIdentity::Scores;
	using LoopIdentity::compare;

	Actor const luna("LEADER_LUNA", "LEADER_MOON");
	Actor const first("LEADER_SOMBRA", "LEADER_FIRST");
	Actor const second("LEADER_SOMBRA", "LEADER_SECOND");
	Actor const third("LEADER_SOMBRA", "LEADER_THIRD");

	void append(Seed::Stage& h, Actor const& actor, int control = Seed::PLAYED_AI)
	{
		Seed::Leader row;
		row.szLeaderKey = actor.leader;
		row.szPersonalityKey = actor.personality;
		row.iPlayed = control;
		h.leaders.push_back(row);
	}

	void credit(Seed::Stage& h, int winner, int victim, int conquests, int capitulations)
	{
		Seed::Pair row;
		row.iLeader = winner;
		row.iOther = victim;
		row.aiValue[Seed::PAIR_CONQUESTS] = conquests;
		row.aiValue[Seed::PAIR_CAPITULATIONS] = capitulations;
		h.pairs.push_back(row);
	}

	void expect(Seed::Stage const& h, Actor const& us, Actor const& them,
		int exact, int leader, int halves, int whole)
	{
		Scores const s = compare(h, us, them, 1, 2, 100);
		CHECK(s.exact == exact);
		CHECK(s.leader == leader);
		CHECK(s.hybridHalves == halves);
		CHECK(s.hybrid() == whole);
	}

	Seed::Stage splitHistory()
	{
		Seed::Stage h;
		append(h, luna);
		append(h, first, Seed::PLAYED_PLAYER);
		append(h, second, Seed::PLAYED_MIXED);
		credit(h, 1, 0, 0, 1);
		credit(h, 2, 0, 1, 0);
		return h;
	}

	void changes()
	{
		Seed::Stage h = splitHistory();
		expect(h, luna, first,  -1, -2, -3, -1);
		expect(h, luna, second, -1, -2, -3, -1);
		expect(h, luna, third,   0, -2, -2, -1);
		expect(h, first, luna,   0,  0,  0,  0);
		Actor const changed("LEADER_LUNA", "LEADER_OTHER");
		expect(h, changed, first, 0, -2, -2, -1);
		expect(h, changed, third, 0, -2, -2, -1);
		expect(h, luna, first, -1, -2, -3, -1); // Restoration.
		h.pairs.pop_back();
		expect(h, luna, first, -1, -1, -2, -1);
		expect(h, luna, second, 0, -1, -1, 0);
		h.leaders[1].szPersonalityKey.clear(); // Missing historical key.
		expect(h, luna, first, 0, -1, -1, 0);
		expect(h, luna, Actor("LEADER_SOMBRA", ""), 0, 0, 0, 0);
		expect(Seed::Stage(), luna, first, 0, 0, 0, 0);
	}

	void counterparts()
	{
		// Hypothetical common personality key. No True Name lookup.
		Actor const prime("LEADER_TWILIGHT", "LEADER_TWILIGHT");
		Actor const dread("LEADER_PIMEDASUS", "LEADER_TWILIGHT");
		Seed::Stage h;
		append(h, luna);
		append(h, dread);
		append(h, prime);
		credit(h, 0, 1, 0, 1);
		credit(h, 1, 0, 1, 0);
		credit(h, 1, 2, 1, 0);
		credit(h, 2, 2, 1, 0); // Duplicate head cannot blame itself.
		expect(h, luna, dread, -1, -1, -2, -1);
		expect(h, luna, prime,  0,  0,  0,  0);
		expect(h, prime, luna,  0,  0,  0,  0);
		expect(h, prime, dread, -1, -1, -2, -1);
		expect(h, dread, prime, 0,  0,  0,  0);
		expect(h, prime, prime, 0,  0,  0,  0);
	}

	void randomized()
	{
		// An eleven-way derangement, independent of the gameplay report's roster.
		static char const* const ids[] = { "A","B","C","D","E","F","G","H","I","J","K" };
		Seed::Stage h;
		for (int i = 0; i < 11; ++i)
			append(h, Actor(ids[i], ids[(i+1)%11]));
		for (int j = 0; j < 11; ++j)
			credit(h, j, (j+1)%11, 1, 0);
		for (int k = 0; k < 11; ++k)
		{
			Actor const us(ids[(k+1)%11], ids[(k+2)%11]);
			Actor const them(ids[k], ids[(k+1)%11]);
			expect(h, us, them, -1, -1, -2, -1);
			expect(h, Actor(ids[(k+1)%11], ids[(k+1)%11]),
					Actor(ids[k], ids[k]), 0, -1, -1, 0);
			expect(h, us, Actor(ids[(k+3)%11], ids[(k+1)%11]), 0, 0, 0, 0);
		}
	}

	void limitsAndControl()
	{
		Seed::Stage h;
		for (int a = 0; a < Seed::NUM_PLAYED_TYPES; ++a)
			append(h, luna, a);
		for (int b = 0; b < Seed::NUM_PLAYED_TYPES; ++b)
			append(h, first, b);
		for (int winner = 3; winner < 6; ++winner)
			for (int victim = 0; victim < 3; ++victim)
			{
				credit(h, winner, victim, 1, 0);
				expect(h, luna, first, -1, -1, -2, -1);
				h.pairs.clear();
			}
		credit(h, 3, 0, 1, 0);
		credit(h, 4, 1, 0, 1);
		credit(h, 5, 2, 1, 0);
		expect(h, luna, first, -3, -3, -6, -3);
		append(h, second);
		credit(h, 6, 0, INT_MAX, INT_MAX);
		// Three exact attempts, two remaining conquests and three capitulations.
		expect(h, luna, first, -3, -8, -11, -5);
		expect(h, luna, second, -8, -8, -16, -8);
		expect(h, luna, third, 0, -8, -8, -4);
	}

	// Proposal only. These facts are synthetic. The archive has neither a
	// profile key nor an event-time control boundary today.
	enum Control { UNKNOWN, HUMAN, AUTOPLAY, AI };
	struct Encounter
	{
		Actor victim, winner;
		Control victimControl, winnerControl;
		std::string profile;
	};

	// One eligible defeat at first contact, -1 per hit. An opted-in head
	// takes one route even when both faces would also match exactly.
	int firstContact(Encounter const& past, Encounter const& now, bool humanOnly,
		unsigned int mapSeed, int percent)
	{
		if (now.victimControl != AI || now.victim.leader != past.victim.leader)
			return 0;
		if (!humanOnly)
		{
			Seed::Stage h;
			append(h, past.winner);
			append(h, past.victim);
			credit(h, 0, 1, 1, 0);
			return compare(h, now.victim, now.winner, mapSeed, 29, percent).exact;
		}
		if (past.victimControl != AI || past.winnerControl != HUMAN ||
			now.winnerControl != HUMAN || past.profile.empty() || now.profile != past.profile)
			return 0;
		unsigned int h = LoopRecall::mix(LoopRecall::mix(2166136261u, mapSeed), 29);
		h = LoopRecall::key(LoopRecall::key(LoopRecall::key(h, "HUMAN_V1"),
				now.victim.leader), now.profile);
		return (LoopRecall::roll(h, 0, 0) < percent ? -1 : 0);
	}

	void dreamRecognition()
	{
		Actor const dreams("LEADER_SWEETDREAMS", "LEADER_FIRST");
		Encounter const past = { dreams, first, AI, HUMAN, "profile-A" };
		Encounter now = past;
		CHECK(firstContact(past, now, false, 7, 100) == -1);
		CHECK(firstContact(past, now, true, 7, 100) == -1);
		now.winner = luna;
		now.victim = Actor("LEADER_SWEETDREAMS", "LEADER_OTHER");
		CHECK(firstContact(past, now, false, 7, 100) == 0);
		CHECK(firstContact(past, now, true, 7, 100) == -1);
		for (unsigned int i = 0; i < 1024; ++i)
			CHECK(firstContact(past, now, true, i, 47) ==
					firstContact(past, past, true, i, 47));
		now.profile = "profile-B";
		CHECK(firstContact(past, now, true, 7, 100) == 0);
		now = past;
		now.profile.clear();
		CHECK(firstContact(now, now, true, 7, 100) == 0);
		now = past;
		Control const excluded[] = { AI, AUTOPLAY, UNKNOWN };
		for (int j = 0; j < 3; ++j)
		{
			now.winnerControl = excluded[j];
			CHECK(firstContact(past, now, true, 7, 100) == 0);
			CHECK(firstContact(now, past, true, 7, 100) == 0);
		}
		now = past;
		now.victimControl = HUMAN;
		CHECK(firstContact(past, now, true, 7, 100) == 0);
		CHECK(firstContact(now, past, true, 7, 100) == 0);
		now = past;
		now.victim = Actor("LEADER_OTHER", "LEADER_FIRST");
		CHECK(firstContact(past, now, true, 7, 100) == 0);
	}

	void reload(bool compact)
	{
		Seed::Stage h = splitHistory();
		h.bWinsOnly = compact;
		std::string const state = compact ? "WINS_ONLY" : "SEEDED";
		std::vector<unsigned char> bytes;
		CHECK(Seed::encodeSnapshot(h, state, bytes));
		CHECK(!bytes.empty());
		Seed::Stage copy;
		std::string restored;
		CHECK(Seed::decodeSnapshot(&bytes[0], static_cast<int>(bytes.size()), copy, restored));
		CHECK(state == restored);
		std::vector<unsigned char> savedAgain;
		CHECK(Seed::encodeSnapshot(copy, restored, savedAgain));
		CHECK(bytes == savedAgain);
		Actor const unfamiliar("LEADER_SOMBRA", "LEADER_FOURTH");
		int hits = 0;
		for (unsigned int seed = 0; seed < 1024; ++seed)
		{
			Scores const a = compare(h, luna, first, seed, 29, 47);
			Scores const b = compare(copy, luna, first, seed, 29, 47);
			CHECK(a.exact == b.exact && a.leader == b.leader &&
					a.hybridHalves == b.hybridHalves);
			Scores const c = compare(copy, luna, third, seed, 29, 47);
			Scores const d = compare(copy, luna, unfamiliar, seed, 29, 47);
			CHECK(a.leader == c.leader && c.leader == d.leader);
			CHECK(c.hybridHalves == c.leader && c.hybridHalves == d.hybridHalves);
			CHECK(2 * a.leader <= a.hybridHalves && a.hybridHalves <= c.hybridHalves);
			hits -= a.exact;
		}
		CHECK(hits > 0 && hits < 1024);

		// A regression for switching hash streams on transformation. At
		// this seed the exact roll misses but both leader rolls succeed.
		Scores const before = compare(copy, luna, first, 0, 29, 47);
		Scores const after = compare(copy, luna, third, 0, 29, 47);
		CHECK(before.exact == 0 && before.hybridHalves == -3);
		CHECK(after.exact == 0 && after.hybridHalves == -2);

		// With only exact history, even a missed roll consumes its slot.
		copy.pairs.pop_back();
		for (int chance = 0; chance <= 100; ++chance)
		{
			Scores const s = compare(copy, luna, first, 27, 29, chance);
			CHECK(s.hybridHalves == 2 * s.leader);
		}
	}
}

int main()
{
	changes();
	counterparts();
	randomized();
	limitsAndControl();
	dreamRecognition();
	std::puts("Human-only proposal PASS (synthetic profiles, handoff, autoplay, 1024 seeds)");
	reload(false);
	reload(true);
	std::puts("Loop identity PASS (exact, leader, hybrid, 11 randomized, control, counterparts, reload)");
	return 0;
}
