#pragma once
#ifndef CV_LOOP_RECALL_H
#define CV_LOOP_RECALL_H

#include "CvSeedData.h"
#include <climits>
#include <cstdlib>

namespace LoopRecall
{
	// Independent of the gameplay RNG, player slots and the order of other rows.
	inline unsigned int mix(unsigned int h, unsigned int value)
	{
		return (h ^ value) * 16777619u;
	}

	inline unsigned int key(unsigned int h, std::string const& s)
	{
		for (std::size_t i = 0; i < s.size(); ++i)
			h = mix(h, static_cast<unsigned char>(s[i]));
		return mix(h, 0);
	}

	inline int roll(unsigned int h, int kind, int ordinal)
	{
		h = mix(mix(h, kind), ordinal);
		// Mix the high bits back down before taking a percentage.
		h ^= h >> 16;
		h *= 0x7feb352du;
		h ^= h >> 15;
		h *= 0x846ca68bu;
		return (h ^ (h >> 16)) % 100u;
	}

	inline int attitude(Seed::Stage const& history, unsigned int mapSeed,
		unsigned int syncSeed, std::string const& us, std::string const& ourPersonality,
		std::string const& them, std::string const& theirPersonality,
		int percent, int change, int limit, int divisor, int peace)
	{
		if (percent <= 0 || change == 0 || limit == 0 || us == them ||
			history.pairs.empty())
			return 0;

		// Counts are aggregates, not dated events. Bound work even for very
		// large archives and give each kind at most four chances to be recalled.
		int const trials = 4;
		int counts[2] = { 0, 0 };
		int victims[Seed::NUM_PLAYED_TYPES];
		for (int i = 0; i < Seed::NUM_PLAYED_TYPES; ++i)
			victims[i] = history.findLeader(us, ourPersonality, i);
		for (int j = 0; j < Seed::NUM_PLAYED_TYPES; ++j)
		{
			int const winner = history.findLeader(them, theirPersonality, j);
			if (winner < 0)
				continue;
			for (int k = 0; k < Seed::NUM_PLAYED_TYPES; ++k)
			{
				if (victims[k] < 0)
					continue;
				Seed::Pair const* p = history.findPair(winner, victims[k]);
				if (p == NULL)
					continue;
				for (int kind = 0; kind < 2; ++kind)
				{
					int const n = p->aiValue[kind == 0 ?
							Seed::PAIR_CONQUESTS : Seed::PAIR_CAPITULATIONS];
					counts[kind] += (n > trials - counts[kind] ? trials - counts[kind] : n);
				}
			}
		}
		unsigned int h = mix(mix(2166136261u, mapSeed), syncSeed);
		h = key(key(key(key(h, us), ourPersonality), them), theirPersonality);
		int remembered = 0;
		for (int kind = 0; kind < 2; ++kind)
			for (int n = 0; n < counts[kind]; ++n)
				if (roll(h, kind, n) < percent)
					++remembered;

		// Cap before fading so even a long rivalry can be put to rest.
		int const weight = (change < -100 || change > 100 ? 100 :
				(change < 0 ? -change : change));
		int points = remembered * weight;
		// Never take abs(INT_MIN). Its magnitude exceeds every possible
		// score and peace counter, so it cannot cap or fade the score.
		if (limit != INT_MIN && points > std::abs(limit))
			points = std::abs(limit);
		if (divisor != 0 && divisor != INT_MIN && peace > 0)
			points -= peace / std::abs(divisor);
		return (points <= 0 ? 0 : (change < 0 ? -points : points));
	}
}
#endif
