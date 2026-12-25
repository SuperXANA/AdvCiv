#ifndef LOOP_IDENTITY_EXPERIMENT_H
#define LOOP_IDENTITY_EXPERIMENT_H

// Test-only comparison on the same validated, frozen Stage as live recall.
// The inputs are credited counts. No event timing can be recovered here.
#include "../CvLoopRecall.h"

namespace LoopIdentity
{
	struct Actor
	{
		Actor(char const* id, char const* face) : leader(id), personality(face) {}
		std::string leader, personality;
	};

	// Keep the example at -1 per hit. Report the hybrid in half-points as
	// well as the whole attitude that would reach the diplomacy screen.
	struct Scores
	{
		Scores() : exact(0), leader(0), hybridHalves(0) {}
		int exact, leader, hybridHalves;

		int hybrid() const { return -((-hybridHalves) / 2); }
	};

	// Hold only the attempts we can use. Saturate before adding large counts.
	inline void add(int& attempts, int n)
	{
		if (n > 0)
			attempts += (n > 4 - attempts ? 4 - attempts : n);
	}

	inline Scores compare(Seed::Stage const& history, Actor const& observer,
		Actor const& opponent, unsigned int mapSeed, unsigned int syncSeed, int percent)
	{
		Scores result;
		if (observer.leader.empty() || opponent.leader.empty() ||
			observer.leader == opponent.leader || observer.personality.empty() ||
			opponent.personality.empty() || percent <= 0)
			return result;

		// Production is the baseline. Eight is the maximum before a lower
		// gameplay cap or peace fade. Neither alternative adds this score.
		result.exact = LoopRecall::attitude(history, mapSeed, syncSeed,
				observer.leader, observer.personality, opponent.leader,
				opponent.personality, percent, -1, 8, 0, 0);

		int same[2] = { 0, 0 };
		int other[2] = { 0, 0 };
		// A reference scan, deliberately outside the DLL's attitude path.
		for (std::size_t i = 0; i < history.pairs.size(); ++i)
		{
			Seed::Pair const& row = history.pairs[i];
			Seed::Leader const& winner = history.leaders[row.iLeader];
			Seed::Leader const& victim = history.leaders[row.iOther];
			if (winner.szLeaderKey != opponent.leader ||
				victim.szLeaderKey != observer.leader)
				continue;
			int* bucket = (winner.szPersonalityKey == opponent.personality &&
					victim.szPersonalityKey == observer.personality ? same : other);
			add(bucket[0], row.aiValue[Seed::PAIR_CONQUESTS]);
			add(bucket[1], row.aiValue[Seed::PAIR_CAPITULATIONS]);
		}

		// Both alternatives recognize the same slots, even across a change
		// of personality or controller. Only the hybrid's strength varies.
		unsigned int h = LoopRecall::mix(LoopRecall::mix(2166136261u, mapSeed), syncSeed);
		h = LoopRecall::key(LoopRecall::key(h, observer.leader), opponent.leader);
		for (int kind = 0; kind < 2; ++kind)
		{
			int const total = same[kind] + other[kind];
			for (int n = 0; n < total && n < 4; ++n)
			{
				if (LoopRecall::roll(h, kind, n) >= percent)
					continue;
				--result.leader;
				// Allocate exact slots first. Never retry a miss at half strength.
				result.hybridHalves -= (n < same[kind] ? 2 : 1);
			}
		}
		return result;
	}
}
#endif
