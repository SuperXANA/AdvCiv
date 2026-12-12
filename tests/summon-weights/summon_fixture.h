// Minimal Civ4 interfaces. The test driver extracts all selection logic from CvPlayer.cpp.
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstddef>
#include <iostream>
#include <vector>

// 99 is representable but outside the fixture's metadata bounds.
enum LeaderHeadTypes { NO_LEADER = -1, L0, L1, L2, LEADER_BOUND = 127 };
enum CivilizationTypes { NO_CIVILIZATION = -1, C0, C1, C2, CIV_BOUND = 127 };
enum { GAMEOPTION_LEAD_ANY_CIV };

struct CvCivilizationInfo
{
    bool leaders[3], playable, aiPlayable;
    bool isPlayable() const { return playable; }
    bool isAIPlayable() const { return aiPlayable; }
    bool isLeaders(int i) const
    {
        assert(i >= 0 && i < 3);
        return leaders[i];
    }
};
struct Game
{
    bool any;
    bool isOption(int i) const { assert(i == GAMEOPTION_LEAD_ANY_CIV); return any; }
};
struct Globals
{
    Game game;
    CvCivilizationInfo civs[3];
    int getNumLeaderHeadInfos() const { return 3; }
    int getNumCivilizationInfos() const { return 3; }
    CvCivilizationInfo const& getInfo(CivilizationTypes c) const
    {
        assert(c >= 0 && c < 3);
        return civs[c];
    }
    Game const& getGame() const { return game; }
} GC;

struct CvEventInfo
{
    int leader, civ;
    bool hasLeaders, hasCivs;
    int lw[3], cw[3];
    CvEventInfo() : leader(NO_LEADER), civ(NO_CIVILIZATION), hasLeaders(false), hasCivs(false)
    {
        for (int i = 0; i < 3; ++i)
            lw[i] = cw[i] = 1;
    }
    int getSummonLeader() const { return leader; }
    int getSummonCivilization() const { return civ; }
    int* getSummonLeaderWeightArray() const { return hasLeaders ? const_cast<int*>(lw) : NULL; }
    int* getSummonCivilizationWeightArray() const { return hasCivs ? const_cast<int*>(cw) : NULL; }
    int getSummonLeaderWeight(int i) const
    {
        assert(i >= 0 && i < 3);
        return hasLeaders ? lw[i] : 0;
    }
    int getSummonCivilizationWeight(int i) const
    {
        assert(i >= 0 && i < 3);
        return hasCivs ? cw[i] : 0;
    }
};

// Record each bound, and reject unexpected calls and out-of-range draws.
int rolls[4], bounds[4], calls;
void resetRolls(int first = 0, int second = 0)
{
    calls = 0;
    rolls[0] = first;
    rolls[1] = second;
    rolls[2] = rolls[3] = 0;
    std::fill(bounds, bounds + 4, 0);
}
int roll(int n)
{
    assert(n > 0 && n <= 65535 && calls < 4);
    assert(rolls[calls] >= 0 && rolls[calls] < n);
    bounds[calls] = n;
    return rolls[calls++];
}
#define SyncRandNum(n) roll(static_cast<int>(n))

#ifdef TEST_PLAYER_ITER
struct Player
{
    LeaderHeadTypes leader;
    CivilizationTypes civ;
    LeaderHeadTypes getLeaderType() const { return leader; }
    CivilizationTypes getCivilizationType() const { return civ; }
};
const Player players[] = {{L0, C0}, {L2, C2}};
template<int status>
struct PlayerIter
{
    int index;
    PlayerIter() : index(0) {}
    bool hasNext() const { return index < (status == ALIVE ? 2 : 1); }
    Player const* operator->() const { assert(hasNext()); return &players[index]; }
    void operator++() { ++index; }
};
#endif

#include "summon_impl.h"
