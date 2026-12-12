// Run with python3 tests/summon-civ/check.py.
#include "summon_fixture.h"

int main()
{
    std::vector<CivilizationTypes> pool;
    pool.push_back(C0);
    pool.push_back(C1);
    // C2 is compatible but already in use and absent from the supplied pool.
    GC.civs[0].leaders[1] = GC.civs[2].leaders[1] = true;
    resetRolls();
    assert(selectCompatibleCivForSummonLeader(L1, NULL, pool) == C0);
    assert(calls == 1 && bounds[0] == 1);

    CvEventInfo event;
    event.hasCivs = true;
    event.cw[0] = 0;
    event.cw[1] = 10;
    event.cw[2] = 100;
    resetRolls();
    assert(selectCompatibleCivForSummonLeader(L1, &event, pool) == NO_CIVILIZATION);
    assert(calls == 0);
    GC.game.any = true;
    assert(selectCompatibleCivForSummonLeader(L1, &event, pool) == C1);
    assert(calls == 1 && bounds[0] == 10);
    event.cw[0] = 2;
    event.cw[1] = 3;
    for (int i = 0; i < 5; ++i)
    {
        resetRolls(i);
        assert(selectCompatibleCivForSummonLeader(L1, &event, pool) == (i < 2 ? C0 : C1));
        assert(calls == 1 && bounds[0] == 5);
    }
    event.hasCivs = false;
    resetRolls(1);
    assert(selectCompatibleCivForSummonLeader(L1, &event, pool) == C1);
    assert(calls == 1 && bounds[0] == 2);

    resetRolls();
    assert(selectCompatibleCivForSummonLeader(NO_LEADER, NULL, pool) == NO_CIVILIZATION);
    assert(selectCompatibleCivForSummonLeader(static_cast<LeaderHeadTypes>(99), NULL, pool)
           == NO_CIVILIZATION);
    pool.clear();
    assert(selectCompatibleCivForSummonLeader(L1, NULL, pool) == NO_CIVILIZATION);
    pool.push_back(NO_CIVILIZATION);
    pool.push_back(static_cast<CivilizationTypes>(99));
    assert(selectCompatibleCivForSummonLeader(L1, NULL, pool) == NO_CIVILIZATION);
    assert(calls == 0);
    GC.game.any = false;
    GC.civs[1].leaders[1] = true;
    pool.push_back(C1);
    assert(selectCompatibleCivForSummonLeader(L1, NULL, pool) == C1);
    assert(calls == 1 && bounds[0] == 1);
    std::cout << "Civilization selector availability, compatibility, weights and IDs passed\n";
}
