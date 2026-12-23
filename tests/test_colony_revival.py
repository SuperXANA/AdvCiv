#!/usr/bin/env python3
"""XANA: 12-22-2026 C++03 regression for living players after revival (ChatGPT).

Compile the actual CvAgents cache operations and CvPlayer::setAlive through
the notification to Python. Compare every cache against a separate rebuild
after each transition. Exercise the UWAI player/cache init and teardown
methods with stand-ins for the military branches, units and game services.
This host test does not run BtS, a resurrection spell or an actual DLL save.
Run python3 tests/test_colony_revival.py from the repository root.
"""
import os
from pathlib import Path
import subprocess
import tempfile


DLL = Path(__file__).resolve().parents[1] / 'CvGameCoreDLL'


def cut(file, start, stop):
    text = (DLL / file).read_text()
    i = text.index(start)
    return text[i:text.index(stop, i)]


def source():
    # The six MSVC in-class specializations are unused here. Supply the two
    # dependent 'typename's required by a strict C++03 compiler in the host copy.
    header = (DLL / 'CvAgents.h').read_text()
    header = header[:header.index('\ttemplate<>')] + header[header.index('// For testing'):]
    agents = cut('CvAgents.cpp', 'CvAgents::CvAgents(', '#define NO_GENERIC_IMPLEMENTATION')
    agents = agents.replace('std::vector<AgentType*>::iterator', 'typename std::vector<AgentType*>::iterator')
    alive = cut('CvPlayer.cpp', 'void CvPlayer::setAlive(bool', '\n\t\tif (getNumCities() <= 0)')
    return '\n'.join([
        PREAMBLE, header.replace('#pragma once', ''), STUBS, agents,
        cut('UWAIAgent.cpp', 'void UWAI::Player::init(', 'void UWAI::Player::turnPre('),
        cut('UWAICache.cpp', 'void UWAICache::init(', 'void UWAICache::deleteUWAICities('),
        cut('UWAICache.cpp', 'void UWAICache::clear(', 'void UWAICache::write('),
        cut('UWAICache.cpp', 'void UWAICache::reportUnitCreated(', 'void UWAICache::reportWarEnding('),
        alive, '\t}\n}', CASES,
    ])


PREAMBLE = r'''
#include <algorithm>
#include <cassert>
#include <cstddef>
#include <vector>
using std::size_t;
#define FASSERT_ENABLE
#define FAssert(x) assert(x)
#define FAssertBounds(lo, hi, x) assert((x) >= (lo) && size_t(x) < size_t(hi))
#define SAFE_DELETE(p) delete (p)
enum TeamTypes { NO_TEAM = -1, HOME, ISLAND, ALLY, SMALL, NTEAMS };
enum PlayerTypes { NO_PLAYER = -1, PIMEDASUS, COLONY, PARTNER, MINOR, NPLAYERS };
// XANA: 12-23-2026 A returning player's histories reach the current turn (Claude)
enum PlayerHistoryTypes { HISTORY_SCORE, HISTORY_ECONOMY, NUM_HISTORIES };
#define FOR_EACH_ENUM(T) for (int eLoop##T = 0; eLoop##T < NUM_HISTORIES; ++eLoop##T)
// As PlayerHistory::grow: one value for every turn up to iSize.
struct History { int size; History() : size(0) {} void grow(int iSize) { if (iSize >= size) size = iSize + 1; } };
'''

STUBS = r'''
struct AgentIteratorBase { static void setAgentsCache(CvAgents const*) {} };
int TestAgentIterator(int) { return 0; }

struct CvTeamAI {
    TeamTypes id, master;
    int alive, ever;
    TeamTypes getID() const { return id; }
    bool isAlive() const { return alive > 0; }
    bool isEverAlive() const { return ever > 0; }
    bool isMinorCiv() const { return id == SMALL; }
    bool isBarbarian() const { return false; }
    bool isAVassal() const { return master != id; }
    TeamTypes getMasterTeam() const { return master; }
    int getAliveCount() const { return alive; }
    void changeAliveCount(int n) { alive += n; }
    void changeEverAliveCount(int n) { ever += n; }
    void updateLeaderID();
} teams[NTEAMS];

enum { NUM_BRANCHES = 4, DOMAIN_SEA = 1, UNITAI_EXPLORE = 2 };
typedef int UnitTypes;
typedef int MilitaryBranchTypes;
struct MilitaryBranch {
    int power;
    static MilitaryBranch* create(int, PlayerTypes) { return new MilitaryBranch(); }
    void reportUnit(int type, int n) { power += type * n; }
};
struct CvUnitInfo {
    int getDomainType() const { return 0; }
    bool isMilitaryProduction() const { return true; }
    int getDefaultUnitAIType() const { return 0; }
};
struct Unit { int type; int getUnitType() const { return type; } };
#define FOR_EACH_UNIT(u, owner) for (Unit const* u = (owner).units; u != (owner).units + (owner).count; ++u)
struct Map {
    void clear() {} void reset() {} void set(int, int) {}
};
struct UWAICache {
    PlayerTypes m_eOwner;
    std::vector<MilitaryBranch*> m_militaryPower;
    int m_iNonNavalUnits, m_rTotalAssets, m_rGoldPerProduction;
    bool m_bCanScrub, m_bHaveDeepSeaTransports, m_bHaveAnyTransports, m_bFocusOnPeacefulVictory;
    Map m_cityMap, m_aiReachableCities, m_aiTargetMissions, m_arThreatRating, m_aiVassalTechScore,
        m_aiVassalResourceScore, m_aiAdjLandPlots, m_arRelativeNavyPow, m_arWarAnger, m_aiPlotsLostAtWar,
        m_aiWarUtilityIgnoringDistraction, m_aiPastWarScore, m_aiBounty, m_aeSponsorPerTarget, m_abCanBeHiredAgainst;
    ~UWAICache() { deleteMilitaryBranches(); }
    void init(PlayerTypes); void uninit(); void clear(bool = false);
    void createMilitaryBranches(); void deleteMilitaryBranches();
    void updateTraits() {} void deleteUWAICities() {}
    void reportUnitCreated(int); void reportUnitDestroyed(int); void reportUnit(int, int);
};
struct UWAI {
    struct Player {
        PlayerTypes m_eAgent;
        UWAICache m_cache;
        UWAICache& getCache() { return m_cache; }
        void init(PlayerTypes); void uninit();
    };
    bool enabled;
    int updates;
    bool isEnabled() const { return enabled; }
    void processNewPlayerInGame(PlayerTypes);
} planner;
#define getUWAI() planner

struct CvPlayer {
    PlayerTypes id, parent;
    TeamTypes team;
    bool m_bAlive, m_bEverAlive;
    UWAI::Player ai;
    Unit units[2]; int count;
    History m_playerHistory[NUM_HISTORIES]; // XANA: 12-23-2026 (Claude)
    PlayerTypes getID() const { return id; }
    PlayerTypes getParent() const { return parent; }
    TeamTypes getTeam() const { return team; }
    TeamTypes getMasterTeam() const { return teams[team].master; }
    bool isAVassal() const { return teams[team].isAVassal(); }
    bool isAlive() const { return m_bAlive; }
    bool isEverAlive() const { return m_bEverAlive; }
    bool isMinorCiv() const { return id == MINOR; }
    bool isMajorCiv() const { return !isMinorCiv(); }
    bool isBarbarian() const { return false; }
    void setCapital(void*) {} void killUnits() { count = 0; }
    int getNumCities() const { return 0; }
    CvPlayer& AI() { return *this; }
    UWAI::Player& uwai() { return ai; }
    void setAlive(bool);
};
struct CvPlayerAI : CvPlayer {} players[NPLAYERS];
#define GET_PLAYER(p) players[p]
#define TEAMID(p) (players[p].team)
CvTeamAI& GET_TEAM(PlayerTypes p) { return teams[TEAMID(p)]; }
CvTeamAI& GET_TEAM(TeamTypes t) { return teams[t]; }

struct CvGame {
    int deaths, births;
    int turn; int getGameTurn() const { return turn; } // XANA: 12-23-2026 (Claude)
    void changeCivPlayersEverAlive(int n) { births += n; }
    void recordElimination(CvPlayer const& p) { assert(p.isAlive()); ++deaths; }
};
struct Globals {
    CvGame game;
    CvAgents* agents;
    CvGame& getGame() { return game; }
    CvAgents& getAgents() { return *agents; }
    CvUnitInfo getInfo(int) { return CvUnitInfo(); }
} GC;

int listed(PlayerTypes id) {
    int n = 0;
    CvAgents& a = GC.getAgents();
    for (int i = 0; i < a.playerCacheSize(CvAgents::MAJOR_ALIVE); ++i)
        n += (a.playerCacheAt(CvAgents::MAJOR_ALIVE, i).id == id);
    return n;
}
struct CvEventReporter {
    static CvEventReporter& getInstance() { static CvEventReporter r; return r; }
    void setPlayerAlive(PlayerTypes id, bool alive) {
        // A new slot is still awaiting recordParticipant and colonyCreated.
        assert(listed(id) == int(alive && players[id].isEverAlive() && players[id].isMajorCiv()));
    }
};
void CvTeamAI::updateLeaderID() {
    for (int i = 0; i < NPLAYERS; ++i) {
        CvPlayer& p = players[i];
        if (p.team == id && p.isAlive() && p.isEverAlive() && p.isMajorCiv()) {
            assert(p.ai.m_eAgent == p.id && p.ai.m_cache.m_eOwner == p.id);
            assert(p.ai.m_cache.m_militaryPower.size() == NUM_BRANCHES);
        }
    }
}
void UWAI::processNewPlayerInGame(PlayerTypes id) {
    assert(listed(id) == 1);
    // XANA: 12-23-2026 (Claude) The update that this stands for reads the player's
    // histories up to the turn before the current one (CvTeamAI::AI_estimateDemographic).
    for (int h = 0; h < NUM_HISTORIES; ++h)
        assert(players[id].m_playerHistory[h].size >= GC.game.turn);
    ++updates;
    players[id].ai.m_cache.clear(true);
}
'''

CASES = r'''
// The reference uses the same rebuild as a load. Compare counts and order,
// including both team- and player-level vassal entries and the ever-alive lists.
void check(CvAgents& a) {
    CvAgents ref(NPLAYERS, NTEAMS);
    ref.gameStart(true);
    for (int j = 0; j < CvAgents::NUM_CACHES; ++j) {
        CvAgents::AgentSeqCache c = static_cast<CvAgents::AgentSeqCache>(j);
        if (j < CvAgents::NUM_STATUS_CACHES) {
            assert(a.playerCacheSize(c) == ref.playerCacheSize(c));
            assert(a.teamCacheSize(c) == ref.teamCacheSize(c));
            for (int i = 0; i < a.playerCacheSize(c); ++i)
                assert(&a.playerCacheAt(c, i) == &ref.playerCacheAt(c, i));
            for (int i = 0; i < a.teamCacheSize(c); ++i)
                assert(&a.teamCacheAt(c, i) == &ref.teamCacheAt(c, i));
        }
        else for (int k = 0; k < NTEAMS; ++k) {
            TeamTypes t = static_cast<TeamTypes>(k);
            assert(a.memberCacheSize(c, t) == ref.memberCacheSize(c, t));
            assert(a.teamPerTeamCacheSize(c, t) == ref.teamPerTeamCacheSize(c, t));
            for (int i = 0; i < a.memberCacheSize(c, t); ++i)
                assert(&a.memberCacheAt(c, t, i) == &ref.memberCacheAt(c, t, i));
            for (int i = 0; i < a.teamPerTeamCacheSize(c, t); ++i)
                assert(&a.teamPerTeamCacheAt(c, t, i) == &ref.teamPerTeamCacheAt(c, t, i));
        }
    }
}
void defeat(CvPlayer& p) {
    p.setAlive(false);
    p.setAlive(false);
    // Simulate the later teardown in the part of setAlive outside the excerpt.
    if (p.isMajorCiv()) p.ai.uninit();
    assert(p.ai.m_cache.m_militaryPower.empty());
    check(GC.getAgents());
}
int main() {
    for (int i = 0; i < NPLAYERS; ++i) {
        CvPlayerAI& p = players[i];
        p.id = static_cast<PlayerTypes>(i);
        p.parent = NO_PLAYER;
        p.team = teams[i].master = teams[i].id = static_cast<TeamTypes>(i);
        if (i == COLONY) continue;
        p.m_bEverAlive = p.m_bAlive = true;
        teams[i].ever = teams[i].alive = 1;
        if (p.isMajorCiv()) p.ai.init(p.id);
    }
    CvAgents a(NPLAYERS, NTEAMS);
    GC.agents = &a;
    a.gameStart(false);
    planner.enabled = true;
    CvPlayer& p = players[COLONY];
    GC.game.turn = 40; // XANA: 12-23-2026 (Claude)
    p.setAlive(true);
    assert(listed(COLONY) == 0 && planner.updates == 0);
    // XANA: 12-23-2026 (Claude) A first activation leaves the histories to initContainers.
    assert(p.m_playerHistory[HISTORY_SCORE].size == 0 && p.m_playerHistory[HISTORY_ECONOMY].size == 0);
    a.colonyCreated(COLONY);
    p.ai.init(COLONY);
    p.parent = PIMEDASUS;
    teams[ISLAND].master = HOME;
    a.voluntaryVassalAgreementSigned(ISLAND, HOME);
    check(a);

    // Hypothetical Pimedasus restoration. The old deal has ended.
    defeat(p);
    teams[ISLAND].master = ISLAND;
    a.vassalFreed(ISLAND, HOME);
    p.units[0].type = 3; p.units[1].type = 5; p.count = 2;
    // XANA: 12-23-2026 A returning player's histories reach the current turn (Claude)
    // Dead on turn 40, back on turn 45: a value for each of the turns 0 to 45 before the
    // AI's update reads them (the stand-in of processNewPlayerInGame looks).
    GC.game.turn = 45;
    p.setAlive(true);
    p.setAlive(true);
    assert(p.m_playerHistory[HISTORY_SCORE].size == 46 && p.m_playerHistory[HISTORY_ECONOMY].size == 46);
    assert(planner.updates == 1 && p.parent == PIMEDASUS);
    assert(p.ai.m_cache.m_iNonNavalUnits == 2);
    assert(p.ai.m_cache.m_militaryPower[1]->power == 8);
    check(a);
    defeat(p);
    p.ai.m_eAgent = p.ai.m_cache.m_eOwner = NO_PLAYER; // loaded while dead
    a.gameStart(true);
    planner.enabled = false;
    p.setAlive(true);
    assert(planner.updates == 1 && p.ai.m_cache.m_iNonNavalUnits == 0);
    check(a);

    // A living teammate keeps the current vassal deal and the team entry.
    planner.enabled = true;
    p.team = ALLY;
    teams[ISLAND].alive = teams[ISLAND].ever = 0;
    teams[ALLY].alive = teams[ALLY].ever = 2;
    teams[ALLY].master = HOME;
    a.allianceFormed();
    defeat(p);
    p.setAlive(true);
    check(a);
    defeat(players[PARTNER]);
    players[PARTNER].setAlive(true);
    check(a);
    defeat(players[MINOR]);
    players[MINOR].setAlive(true);
    check(a);
    assert(planner.updates == 3 && GC.game.births == 1 && GC.game.deaths == 5);
}
'''


def test_colony_revival():
    with tempfile.TemporaryDirectory() as directory:
        cpp = Path(directory) / 'colony.cpp'
        exe = cpp.with_suffix('.exe')
        cpp.write_text(source())
        flags = ['-std=c++03', '-pedantic-errors', '-Wall', '-Wextra', '-Werror']
        if os.environ.get('SQLITE_TEST_SANITIZE') == '1':
            flags += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-no-pie']
        subprocess.run([os.environ.get('CXX', 'g++'), *flags, str(cpp), '-o', str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == '__main__':
    test_colony_revival()
    print('Colony creation, repeat revival, UWAI, team, vassal and minor cache checks passed.')
