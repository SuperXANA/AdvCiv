"""Run the actual Loop Memory getter with stub players, teams and game state.

This checks direct queries after a change. The engine's cache refresh timing
and control handoff itself are outside this host fixture.
"""
import os
from pathlib import Path
import subprocess
import tempfile

DLL = Path(__file__).resolve().parents[1] / 'CvGameCoreDLL'
player = (DLL / 'CvPlayerAI.cpp').read_text()
start = player.index('int CvPlayerAI::AI_getLoopHistoryAttitude(')
getter = player[start:player.index('\n}', start) + 2]

code = r'''
#include <algorithm>
#include <cassert>
#include <utility>
#include "CvLoopRecall.h"

typedef unsigned int uint;
typedef int PlayerTypes;
typedef int TeamTypes;
enum { NO_LEADER = -1, LUNA, SOMBRA, P, Q };
struct CvLeaderHeadInfo {
    const char* key;
    const char* getType() const { return key; }
    int getLoopMemoryPercent() const { return 100; }
    int getLoopGrudgeAttitudeChange() const { return -1; }
    int getLoopGrudgeAttitudeChangeLimit() const { return -4; }
    int getLoopGrudgeAttitudeDivisor() const { return -40; }
};
static const CvLeaderHeadInfo info[] = { {"Luna"}, {"Sombra"}, {"P"}, {"Q"} };
static struct Globals {
    Seed::Stage history;
    CvLeaderHeadInfo const& getInfo(int id) const {
        assert(id >= LUNA && id <= Q);
        return info[id];
    }
    Globals const& getGame() const { return *this; }
    Seed::Stage const& getLoopHistory() const { return history; }
    std::pair<uint,uint> getInitialRandSeed() const { return std::make_pair(1u, 2u); }
} GC;
struct CvPlayerAI {
    int id, team, head, personality;
    bool human;
    int getID() const { return id; }
    int getTeam() const { return team; }
    int getLeaderType() const { return head; }
    int getPersonalityType() const { return personality; }
    bool isHuman() const { return human; }
    int AI_getLoopHistoryAttitude(PlayerTypes) const;
};
struct CvTeamAI {
    bool met;
    int peace, contact;
    bool isHasMet(int) const { return met; }
    int AI_getAtPeaceCounter(int) const { return peace; }
    int AI_getHasMetCounter(int) const { return contact; }
};
static CvPlayerAI players[] = { {0, 0, LUNA, P, false}, {1, 1, SOMBRA, Q, false} };
static CvTeamAI teams[] = { {false, 100, 0}, {true, 100, 0} };
static CvPlayerAI const& GET_PLAYER(int i) { return players[i]; }
static CvTeamAI const& GET_TEAM(int i) { return teams[i]; }

@@GETTER@@

int main() {
    CvPlayerAI& luna = players[0];
    CvPlayerAI& sombra = players[1];
    // Archived control differs from current control. Both personalities
    // also differ from their leader heads, as with a randomized assignment.
    Seed::Leader row;
    row.szLeaderKey = "Luna"; row.szPersonalityKey = "P";
    row.iPlayed = Seed::PLAYED_PLAYER;
    GC.history.leaders.push_back(row);
    row.szLeaderKey = "Sombra"; row.szPersonalityKey = "Q";
    row.iPlayed = Seed::PLAYED_MIXED;
    GC.history.leaders.push_back(row);
    Seed::Pair win;
    win.iLeader = 1; win.iOther = 0;
    win.aiValue[Seed::PAIR_CONQUESTS] = 1;
    GC.history.pairs.push_back(win);

    assert(luna.AI_getLoopHistoryAttitude(1) == 0); // no contact
    teams[0].met = true;
    assert(luna.AI_getLoopHistoryAttitude(1) == -1);
    assert(sombra.AI_getLoopHistoryAttitude(0) == 0);
    sombra.team = 0;
    assert(luna.AI_getLoopHistoryAttitude(1) == 0);
    sombra.team = 1;
    for (int human = 1; human >= 0; --human) {
        sombra.human = (human != 0);
        luna.human = true;
        assert(luna.AI_getLoopHistoryAttitude(1) == 0);
        luna.human = false;
        assert(luna.AI_getLoopHistoryAttitude(1) == -1);
    }
    for (int i = 0; i < 2; ++i) {
        int const saved = players[i].personality;
        players[i].personality = players[i].head;
        assert(luna.AI_getLoopHistoryAttitude(1) == 0);
        players[i].personality = NO_LEADER;
        assert(luna.AI_getLoopHistoryAttitude(1) == 0);
        players[i].personality = saved;
        assert(luna.AI_getLoopHistoryAttitude(1) == -1);
    }
    teams[0].contact = 40;
    assert(luna.AI_getLoopHistoryAttitude(1) == 0);
    teams[0].peace = 0;
    assert(luna.AI_getLoopHistoryAttitude(1) == -1);
}
'''
with tempfile.TemporaryDirectory(prefix='loop-controller-') as folder:
    source = Path(folder) / 'test.cpp'
    source.write_text(code.replace('@@GETTER@@', getter))
    exe = Path(folder) / 'test'
    subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++03', '-pedantic-errors', '-fno-exceptions',
                    '-Wall', '-Wextra', '-Werror', '-I', str(DLL), str(source), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
print('Loop Memory getter passed control changes, transformations, contact, team and peace gates')
