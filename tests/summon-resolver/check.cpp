// Run with python3 tests/summon-resolver/check.py.
// Every case exercises the same resolver in eligibility and execution modes.
// The alive-player iterator also sees the barbarian leader.
enum { ALIVE, CIV_ALIVE };
#define TEST_PLAYER_ITER
#include "summon_fixture.h"

typedef std::vector<LeaderHeadTypes> Leaders;
typedef std::vector<CivilizationTypes> Civs;

void check(const CvEventInfo& event, const Leaders& leaders, const Civs& civs,
           bool expected, int expectedLeader = -1, int expectedCiv = -1,
           int firstRoll = 0, int secondRoll = 0)
{
    resetRolls(firstRoll, secondRoll);
    LeaderHeadTypes leader = L2;
    CivilizationTypes civ = C2;
    for (int query = 0; query < 3; ++query)
    {
        assert(resolveSummonLeaderAndCiv(event, leaders, civs, leader, civ, false) == expected);
        assert(calls == 0);
        assert(leader == NO_LEADER && civ == NO_CIVILIZATION);
    }
    leader = L2;
    civ = C2;
    assert(resolveSummonLeaderAndCiv(event, leaders, civs, leader, civ, true) == expected);
    if (!expected)
    {
        assert(calls == 0);
        assert(leader == NO_LEADER && civ == NO_CIVILIZATION);
        return;
    }
    assert(std::find(leaders.begin(), leaders.end(), leader) != leaders.end());
    assert(std::find(civs.begin(), civs.end(), civ) != civs.end());
    assert(GC.game.any || GC.getInfo(civ).isLeaders(leader));
    if (expectedLeader >= 0)
        assert(leader == expectedLeader);
    if (expectedCiv >= 0)
        assert(civ == expectedCiv);
    if (event.leader != NO_LEADER)
        assert(leader == event.leader);
    if (event.civ != NO_CIVILIZATION)
        assert(civ == event.civ);
    if (event.leader != NO_LEADER && event.civ != NO_CIVILIZATION)
        assert(calls == 0);
    else
        assert(calls <= 2);
}

void checkCandidatePool()
{
    Leaders leaders(1, L0);
    Civs civs(1, C0);
    GC.civs[0].playable = GC.civs[0].aiPlayable = true; // occupied
    GC.civs[1].playable = true; // humans only
    GC.civs[2].aiPlayable = true; // nonplayable
    buildEligibleSummonCandidates(leaders, civs);
    assert(leaders.size() == 1 && leaders[0] == L1);
    assert(civs.empty());
    GC.civs[1].aiPlayable = true;
    buildEligibleSummonCandidates(leaders, civs);
    assert(leaders.size() == 1 && leaders[0] == L1);
    assert(civs.size() == 1 && civs[0] == C1);
}

void exhaustive()
{
    for (int c = 0; c < 3; ++c)
        for (int l = 0; l < 3; ++l)
            GC.civs[c].leaders[l] = true;
    const int ids[] = {-1, 0, 1, 2, 99};
    int count = 0, explicitPairs = 0, rejected = 0;
    for (int lm = 0; lm < 8; ++lm)
    for (int cm = 0; cm < 8; ++cm)
    {
        Leaders leaders;
        Civs civs;
        for (int i = 0; i < 3; ++i)
        {
            if (lm & (1 << i))
                leaders.push_back(static_cast<LeaderHeadTypes>(i));
            if (cm & (1 << i))
                civs.push_back(static_cast<CivilizationTypes>(i));
        }
        for (int li = 0; li < 5; ++li)
        for (int ci = 0; ci < 5; ++ci)
        for (int flags = 0; flags < 4; ++flags)
        {
            CvEventInfo event;
            event.leader = ids[li];
            event.civ = ids[ci];
            event.hasLeaders = (flags & 1) != 0;
            event.hasCivs = (flags & 2) != 0;
            bool hasL = event.leader != NO_LEADER, hasC = event.civ != NO_CIVILIZATION;
            bool unavailable = (hasL && std::find(leaders.begin(), leaders.end(), event.leader) == leaders.end())
                || (hasC && std::find(civs.begin(), civs.end(), event.civ) == civs.end());
            bool expected = !unavailable && (hasL || hasC || flags != 0)
                    && !leaders.empty() && !civs.empty();
            check(event, leaders, civs, expected);
            if (unavailable)
                ++rejected;
            if (expected && hasL && hasC)
                ++explicitPairs;
            ++count;
        }
    }
    assert(count == 6400 && rejected == 4800 && explicitPairs == 576);
    std::cout << count << " configurations, " << explicitPairs << " explicit pairs, "
              << rejected << " unavailable ID rejections passed\n";
}

void focused()
{
    Leaders leaders;
    Civs civs;
    for (int i = 0; i < 3; ++i)
    {
        leaders.push_back(static_cast<LeaderHeadTypes>(i));
        civs.push_back(static_cast<CivilizationTypes>(i));
        for (int j = 0; j < 3; ++j)
            GC.civs[i].leaders[j] = (i == j && i != 2);
    }

    // Explicit pairs override arrays but still require compatibility and availability.
    CvEventInfo e;
    e.leader = L1;
    e.civ = C0;
    e.hasLeaders = e.hasCivs = true;
    e.lw[0] = e.cw[0] = INT_MAX;
    check(e, leaders, civs, false);
    GC.game.any = true;
    check(e, leaders, civs, true, L1, C0);
    check(e, Leaders(1, L0), civs, false);
    GC.game.any = false;

    // Ignore a primary candidate with no compatible counterpart, even at high weight.
    e = CvEventInfo();
    e.hasLeaders = true;
    e.lw[0] = 2;
    e.lw[1] = 3;
    e.lw[2] = 500;
    for (int r = 0; r < 5; ++r)
    {
        check(e, leaders, civs, true, r < 2 ? L0 : L1, r < 2 ? C0 : C1, r);
        assert(bounds[0] == 5);
    }
    check(e, leaders, Civs(1, C2), false);
    e.hasCivs = true;
    e.cw[0] = 0;
    e.cw[1] = 3;
    // A successful leader choice may fall back to a compatible unweighted civilization.
    check(e, leaders, civs, true, L0, C0);
    // No viable positively weighted leader. The civilization side can still resolve.
    e.lw[0] = e.lw[1] = 0;
    check(e, leaders, civs, true, L1, C1);

    // Positive opposite-side filters take precedence over uniform fallback.
    GC.game.any = true;
    e = CvEventInfo();
    e.leader = L1;
    e.hasCivs = true;
    e.cw[0] = -2;
    e.cw[1] = 0;
    e.cw[2] = 3;
    check(e, leaders, civs, true, L1, C2);
    e.cw[2] = 0;
    check(e, leaders, civs, true, L1, C1, 1);
    e = CvEventInfo();
    e.civ = C1;
    e.hasLeaders = true;
    e.lw[0] = 0;
    e.lw[1] = 0;
    e.lw[2] = 3;
    check(e, leaders, civs, true, L2, C1);
    e.lw[2] = 0;
    check(e, leaders, civs, true, L1, C1, 1);

    // An unsupported sum cannot silently turn into a uniform choice or side switch.
    e.lw[0] = 65535;
    e.lw[1] = 1;
    check(e, leaders, civs, false);
    e.civ = NO_CIVILIZATION;
    e.hasCivs = true;
    check(e, leaders, civs, false);
    e.leader = L0;
    e.cw[0] = 1;
    e.cw[1] = INT_MAX;
    check(e, leaders, civs, false);
    e.leader = NO_LEADER;
    e.hasLeaders = false;
    check(e, leaders, civs, false);
    std::cout << "Compatibility, preference, fallback, overflow and zero-RNG eligibility passed\n";
}

int main()
{
    checkCandidatePool();
    exhaustive();
    focused();
}
