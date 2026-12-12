// Run with python3 tests/summon-weights/check.py.
#include "summon_fixture.h"

std::vector<LeaderHeadTypes> leaders;
std::vector<CivilizationTypes> civs;
int drawChecks = 0, families = 0;

void checkWeights(int a, int b, int c)
{
    CvEventInfo event;
    event.hasLeaders = event.hasCivs = true;
    int w[] = {a, b, c};
    double total = 0; // Exact sum of three positive 32-bit integers, even beyond INT_MAX.
    for (int i = 0; i < 3; ++i)
    {
        event.lw[i] = event.cw[i] = w[i];
        if (w[i] > 0)
            total += w[i];
    }
    bool supported = (total > 0 && total <= 65535);
    int draws = supported ? static_cast<int>(total) : 1;
    for (int r = 0; r < draws; ++r)
    {
        int expected = -1;
        if (supported)
        {
            int offset = r;
            for (int i = 0; i < 3; ++i)
            {
                if (w[i] <= 0)
                    continue;
                if (offset < w[i])
                {
                    expected = i;
                    break;
                }
                offset -= w[i];
            }
        }
        resetRolls(r, r);
        rolls[2] = rolls[3] = r;
        assert(static_cast<int>(selectWeightedSummonLeader(event, leaders)) == expected);
        assert(static_cast<int>(selectWeightedSummonCiv(event, civs)) == expected);
        assert(static_cast<int>(selectCompatibleCivForSummonLeader(L0, &event, civs)) == expected);
        assert(static_cast<int>(selectCompatibleLeaderForSummonCiv(C0, &event, leaders)) == expected);
        assert(calls == (supported ? 4 : 0));
        for (int i = 0; i < calls; ++i)
            assert(bounds[i] == draws);
        drawChecks += 4;
    }
    ++families;
}

int main()
{
    GC.game.any = true;
    for (int i = 0; i < 3; ++i)
    {
        leaders.push_back(static_cast<LeaderHeadTypes>(i));
        civs.push_back(static_cast<CivilizationTypes>(i));
    }
    const int vals[] = {-2, 0, 1, 2, 4};
    for (int a = 0; a < 5; ++a)
        for (int b = 0; b < 5; ++b)
            for (int c = 0; c < 5; ++c)
                checkWeights(vals[a], vals[b], vals[c]);
    checkWeights(65535, 0, 0);
    checkWeights(65534, 1, 0);
    checkWeights(65535, 1, 0);
    checkWeights(INT_MAX, INT_MAX, INT_MAX);
    checkWeights(INT_MIN, 1, 2);
    checkWeights(-INT_MAX, 2, 3);
    assert(families == 131 && drawChecks == 526452);

    // Regression for the accidental "(weight > 65535) - total" comparison.
    int total = 1;
    assert(!addSummonWeight(total, 65536) && total == 1);
    assert(!addSummonWeight(total, INT_MAX) && total == 1);
    assert(addSummonWeight(total, 65534) && total == 65535);

    CvEventInfo absent;
    resetRolls();
    assert(selectWeightedSummonLeader(absent, leaders) == NO_LEADER);
    assert(selectWeightedSummonCiv(absent, civs) == NO_CIVILIZATION);
    assert(calls == 0);
    for (int r = 0; r < 3; ++r)
    {
        resetRolls(r, r);
        rolls[2] = rolls[3] = r;
        assert(static_cast<int>(selectCompatibleCivForSummonLeader(L0, NULL, civs)) == r);
        assert(static_cast<int>(selectCompatibleLeaderForSummonCiv(C0, NULL, leaders)) == r);
        assert(static_cast<int>(selectCompatibleCivForSummonLeader(L0, &absent, civs)) == r);
        assert(static_cast<int>(selectCompatibleLeaderForSummonCiv(C0, &absent, leaders)) == r);
        assert(calls == 4);
        for (int i = 0; i < calls; ++i)
            assert(bounds[i] == 3);
    }
    leaders.clear();
    civs.clear();
    CvEventInfo empty;
    empty.hasLeaders = empty.hasCivs = true;
    resetRolls();
    assert(selectWeightedSummonLeader(empty, leaders) == NO_LEADER);
    assert(selectWeightedSummonCiv(empty, civs) == NO_CIVILIZATION);
    assert(selectCompatibleCivForSummonLeader(L0, &empty, civs) == NO_CIVILIZATION);
    assert(selectCompatibleLeaderForSummonCiv(C0, &empty, leaders) == NO_LEADER);
    assert(calls == 0);
    std::cout << families << " weight families, " << drawChecks
              << " selector checks plus overflow, absent and uniform cases passed\n";
}
