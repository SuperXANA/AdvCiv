// Run with python3 tests/summon-eligibility/check.py.
#include "summon_fixture.h"

int main()
{
    std::vector<LeaderHeadTypes> pool;
    pool.push_back(L1);
    pool.push_back(L2);
    // L0 is compatible but already in use and absent from the supplied pool.
    GC.civs[0].leaders[0] = GC.civs[0].leaders[1] = true;
    resetRolls();
    assert(selectCompatibleLeaderForSummonCiv(C0, NULL, pool) == L1);
    assert(calls == 1 && bounds[0] == 1);

    CvEventInfo event;
    event.hasLeaders = true;
    event.lw[0] = 100;
    event.lw[1] = 0;
    event.lw[2] = 10;
    resetRolls();
    assert(selectCompatibleLeaderForSummonCiv(C0, &event, pool) == NO_LEADER);
    assert(calls == 0);
    GC.game.any = true;
    assert(selectCompatibleLeaderForSummonCiv(C0, &event, pool) == L2);
    assert(calls == 1 && bounds[0] == 10);
    event.lw[1] = 2;
    event.lw[2] = 3;
    for (int i = 0; i < 5; ++i)
    {
        resetRolls(i);
        assert(selectCompatibleLeaderForSummonCiv(C0, &event, pool) == (i < 2 ? L1 : L2));
        assert(calls == 1 && bounds[0] == 5);
    }
    event.hasLeaders = false;
    resetRolls(1);
    assert(selectCompatibleLeaderForSummonCiv(C0, &event, pool) == L2);
    assert(calls == 1 && bounds[0] == 2);

    resetRolls();
    assert(selectCompatibleLeaderForSummonCiv(NO_CIVILIZATION, NULL, pool) == NO_LEADER);
    assert(selectCompatibleLeaderForSummonCiv(static_cast<CivilizationTypes>(99), NULL, pool)
           == NO_LEADER);
    pool.clear();
    assert(selectCompatibleLeaderForSummonCiv(C0, NULL, pool) == NO_LEADER);
    pool.push_back(NO_LEADER);
    pool.push_back(static_cast<LeaderHeadTypes>(99));
    assert(selectCompatibleLeaderForSummonCiv(C0, NULL, pool) == NO_LEADER);
    assert(calls == 0);
    std::cout << "Leader selector availability, compatibility, weights and IDs passed\n";
}
