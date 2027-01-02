"""C++03 host check for the Loop Memory cache hooks and update order."""
from pathlib import Path
import os
import subprocess
import tempfile

DLL = Path(__file__).resolve().parents[1] / 'CvGameCoreDLL'


def between(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


game = (DLL / 'CvGame.cpp').read_text()
setup = between(game, 'void CvGame::setFinalInitialized(', '\n}\n')
after = between(game, 'void CvGame::onAllGameDataRead()', '\n}\n')
assert after.index('gameStart(true)') < after.index('m_bAllGameDataRead = true;')
assert after.index('m_bAllGameDataRead = true;') < after.index('refreshLoopAttitudes();') < after.index('validateDiplomacy();')
assert after.index('validateDiplomacy();') < after.index('traceLoopMemory("load");')
assert 'pStream->Read(MAX_PLAYERS, &m_aiAttitude[0]);' in (DLL / 'CvPlayerAI.cpp').read_text()
code = r'''
#include <cassert>
#include <string>
#include "CvLoopRecall.h"
enum { MAJOR_CIV, OTHER_KNOWN_TO };
struct CvDatabaseManager {
    static bool supported;
    static bool isLoopMemoryMode() { return supported; }
};
bool CvDatabaseManager::supported = true;
static Seed::Stage history;
static int updates, worst, all;
struct Team {
    int id, attitude, before;
    int getID() const { return id; }
    void AI_updateAttitude(int other, bool updateEnemy) {
        assert(!updateEnemy && other == 1 - id);
        ++updates;
        attitude = before + LoopRecall::attitude(history, 1, 2,
            id ? "B":"A", "P", other ? "B":"A", "P", 100, -1, -4, -5, 0);
    }
    void AI_updateWorstEnemy(bool updateTradeMemory) {
        assert(!updateTradeMemory && updates > worst);
        ++worst;
    }
};
static Team teams[2];
template<int> struct TeamAIIter {
    int i;
    TeamAIIter() : i(0) {}
    bool hasNext() { return i < 2; }
    Team* operator->() { return &teams[i]; }
    void operator++() { ++i; }
};
template<int,int> struct TeamIter {
    int i;
    TeamIter(int self) : i(1 - self) {}
    bool hasNext() { return i >= 0; }
    Team* operator->() { return &teams[i]; }
    void operator++() { i = -1; }
};
struct CvPlayerAI { static void AI_updateAttitudes() { ++all; } };
struct CvGame {
    unsigned m_uiSaveFlag;
    int m_iAIAutoPlay;
    std::string m_szLoopHistoryState;
    Seed::Stage& m_kLoopHistory;
    CvGame() : m_uiSaveFlag(29), m_iAIAutoPlay(0),
        m_szLoopHistoryState("SEEDED"), m_kLoopHistory(history), network(false) {}
    Seed::Stage const& getLoopHistory() const { return history; }
    bool network;
    bool isNetworkMultiPlayer() const { return network; }
    void registerInDatabase() {
        Seed::Leader a;
        a.szLeaderKey = "A"; a.szPersonalityKey = "P";
        history.leaders.push_back(a);
        a.szLeaderKey = "B";
        history.leaders.push_back(a);
        Seed::Pair p;
        p.iLeader = 1; p.iOther = 0;
        p.aiValue[Seed::PAIR_CONQUESTS] = 1;
        history.pairs.push_back(p);
    }
    void refreshLoopAttitudes();
    void setup() {
        @@SETUP@@
    }
    void loaded() {
        bool bAttitudeUpdated = false;
        @@LOAD@@
    }
};
@@REFRESH@@
int main() {
    CvGame g;
    teams[0].id = 0; teams[1].id = 1;
    teams[0].before = 2;
    g.setup();
    assert(updates == 2 && worst == 2 && teams[0].attitude == 1 && teams[1].attitude == 0);
    for (unsigned flag = 29; flag <= 30; ++flag) {
        teams[0].attitude = 2; // A save from before the first recall build.
        g.m_uiSaveFlag = flag;
        g.loaded();
        assert(teams[0].attitude == 1);
    }
    g.m_iAIAutoPlay = 1;
    g.loaded();
    assert(all == 1 && updates == 6 && g.m_iAIAutoPlay == 0);
    history.pairs.clear();
    g.m_szLoopHistoryState = "REFUSED";
    g.loaded();
    assert(teams[0].attitude == 2 && updates == 8);
    teams[0].attitude = 1;
    g.m_szLoopHistoryState.clear();
    g.loaded();
    assert(teams[0].attitude == 2 && updates == 10);
    g.m_szLoopHistoryState = "OFF";
    g.loaded();
    g.m_szLoopHistoryState = "REFUSED";
    CvDatabaseManager::supported = false;
    g.loaded();
    assert(updates == 10 && worst == updates && all == 1);
    // XANA: 01-02-2027 (Claude) A savegame of a network game keeps the totals that it
    // has, whatever it says of the history: the other PCs may not be loading one.
    CvDatabaseManager::supported = true;
    g.network = true;
    teams[0].attitude = 7;
    for (unsigned flag = 29; flag <= 30; ++flag) for (int state = 0; state < 3; ++state) {
        history.pairs.assign(state == 0 ? 1 : 0, Seed::Pair());
        g.m_uiSaveFlag = flag;
        g.m_szLoopHistoryState = (state == 0 ? "SEEDED" : (state == 1 ? "REFUSED" : ""));
        g.loaded();
        assert(teams[0].attitude == 7 && updates == 10 && worst == updates && all == 1);
    }
    g.network = false;
    g.m_szLoopHistoryState.clear();
    history.pairs.clear();
    g.loaded();
    assert(teams[0].attitude == 2 && updates == 12);
}
'''
code = code.replace('@@SETUP@@', between(setup, 'registerInDatabase();', 'traceLoopMemory("setup");'))
code = code.replace('@@LOAD@@', between(after, 'if (m_uiSaveFlag < 27 ||', '// <advc.500c>'))
code = code.replace('@@REFRESH@@', between(game, 'void CvGame::refreshLoopAttitudes()', '\n}\n') + '\n}')
with tempfile.TemporaryDirectory(prefix='loop-refresh-') as folder:
    source = Path(folder) / 'test.cpp'
    source.write_text(code)
    exe = Path(folder) / 'test'
    subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++03', '-pedantic-errors', '-fno-exceptions',
                    '-Wall', '-Wextra', '-Werror', '-I', str(DLL), str(source), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
print('Loop Memory setup, save upgrades, refusal, omitted history, Auto Play, network games and mode gating passed')
