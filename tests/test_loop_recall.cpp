// g++ -std=c++03 -Wall -Wextra -pedantic tests/test_loop_recall.cpp -o /tmp/recall
#include "../CvGameCoreDLL/CvLoopRecall.h"
#include "../CvGameCoreDLL/CvSeedSnapshot.h"
#include <cassert>
#include <climits>

static int score(Seed::Stage const& h, int chance = 100, int weight = -1,
		int peace = 0, int divisor = 40, int limit = 2, unsigned int seed = 1)
{
	return LoopRecall::attitude(h, seed, 2, "A", "P", "B", "Q",
			chance, weight, limit, divisor, peace);
}

static void testSignedSettings(Seed::Stage h)
{
	// One conquest by a human player. The AI victim remembers it at contact.
	assert(score(h, 100, -1, 0, -5, -4) == -1);
	assert(score(h, 100, -1, 4, -5, -4) == -1);
	assert(score(h, 100, -1, 5, -5, -4) == 0);
	assert(score(h, 100, -1, 0, -5, 0) == 0);
	assert(score(h, 100, -1, INT_MAX, 0, -4) == -1);
	assert(score(h, 100, -1, INT_MAX, INT_MIN, INT_MIN) == -1);
	assert(score(h, 100, -1, INT_MAX, 1, INT_MIN) == 0);

	// Six points before capping. Only the change determines the direction.
	h.pairs[0].aiValue[Seed::PAIR_CONQUESTS] = 3;
	for (int sign = -1; sign <= 1; sign += 2)
	{
		for (int peace = 0; peace <= 25; ++peace)
		{
			int const expected = sign * (peace < 20 ? 4 - peace / 5 : 0);
			for (int limit = -4; limit <= 4; limit += 8)
			{
				assert(score(h, 100, sign * 2, peace, -5, limit) == expected);
				assert(score(h, 100, sign * 2, peace, 5, limit) == expected);
			}
		}
	}
}

int main()
{
	Seed::Stage h;
	assert(score(h) == 0);
	Seed::Leader a, b;
	a.szLeaderKey = "A";
	a.szPersonalityKey = "P";
	b.szLeaderKey = "B";
	b.szPersonalityKey = "Q";
	h.leaders.push_back(a);
	a.iPlayed = Seed::PLAYED_MIXED;
	h.leaders.push_back(a);
	b.iPlayed = Seed::PLAYED_PLAYER;
	h.leaders.push_back(b);
	Seed::Pair p;
	p.iLeader = 2;
	p.iOther = 0;
	p.aiValue[Seed::PAIR_CONQUESTS] = 1;
	h.pairs.push_back(p);
	testSignedSettings(h);
	LoopRecall::Defeats d = LoopRecall::findDefeats(h, "A", "P", "B", "Q");
	assert(d.pairs == 1 && d.conquests == 1 && d.capitulations == 0);
	assert(LoopRecall::findDefeats(h, "B", "Q", "A", "P").pairs == 0);
	assert(LoopRecall::findDefeats(h, "A", "Z", "B", "Q").pairs == 0);
	assert(score(h) == -1 && score(h, 0) == 0);
	assert(LoopRecall::attitude(h, 1, 2, "B", "Q", "A", "P", 100, -1, 2, 40, 0) == 0);
	assert(LoopRecall::attitude(h, 1, 2, "A", "Z", "B", "Q", 100, -1, 2, 40, 0) == 0);
	std::vector<unsigned char> bytes;
	assert(Seed::encodeSnapshot(h, "SEEDED", bytes));
	Seed::Stage copy;
	std::string state;
	assert(Seed::decodeSnapshot(&bytes[0], static_cast<int>(bytes.size()), copy, state));
	assert(state == "SEEDED");
	int hits = 0;
	for (unsigned int i = 0; i < 10000; ++i)
	{
		int const result = score(h, 50, 1, 0, 40, 2, i);
		assert(score(copy, 50, 1, 0, 40, 2, i) == result);
		hits += result;
	}
	assert(hits > 4750 && hits < 5250);
	p.iOther = 1;
	p.aiValue[Seed::PAIR_CONQUESTS] = 0;
	p.aiValue[Seed::PAIR_CAPITULATIONS] = 1;
	h.pairs.push_back(p);
	h.bWinsOnly = true;
	d = LoopRecall::findDefeats(h, "A", "P", "B", "Q");
	assert(d.pairs == 2 && d.conquests == 1 && d.capitulations == 1);
	assert(score(h, 100, 1, 39) == 2);
	assert(score(h, 100, -1, 40) == -1);
	assert(score(h, 100, -1, 80) == 0);
	assert(score(h, 100, -1, 80, 0) == -2);
	h.pairs[0].aiValue[Seed::PAIR_CONQUESTS] = INT_MAX;
	assert(score(h, 100, INT_MIN, 40) == -1);
	assert(score(h, 100, INT_MAX, 0) == 2);
	h.pairs[1].aiValue[Seed::PAIR_CONQUESTS] = 1;
	d = LoopRecall::findDefeats(h, "A", "P", "B", "Q");
	assert(d.conquests == INT_MAX && d.capitulations == 1);
	assert(score(h, 100, -1, 0, -5, -10) == -5); // Four rolls and one capitulation
	return 0;
}
