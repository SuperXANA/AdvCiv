"""C++03 host check for the Loop Memory cache hooks and update order."""
from pathlib import Path
import os
import re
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
# XANA: 01-02-2027 Game labels changed in the running game (Claude)
# CvGame::relabelGame, as CvGame.cpp has it, is compiled below with the real
# refreshLoopAttitudes. Its answers are numbered as CvGame.h numbers them.
relabel = between(game, 'int CvGame::relabelGame(', '\n}\n') + '\n}'
assert re.findall(r'\bGAME_RELABEL_\w+', between((DLL / 'CvGame.h').read_text(), 'enum GameRelabelTypes', '};')) == [
    'GAME_RELABEL_SAME', 'GAME_RELABEL_DONE', 'GAME_RELABEL_CLOSED', 'GAME_RELABEL_REFUSED']
code = r'''
#include <cassert>
#include <string>
#include "CvLoopRecall.h"
enum { MAJOR_CIV, OTHER_KNOWN_TO };
struct CvDatabaseManager {
    static bool supported;
    static bool isGameModeSupported() { return supported; }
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
        m_szLoopHistoryState("SEEDED"), m_kLoopHistory(history) {}
    Seed::Stage const& getLoopHistory() const { return history; }
    bool isNetworkMultiPlayer() const { return !CvDatabaseManager::supported; }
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
    // XANA: 01-02-2027 Game labels changed in the running game (Claude)
    // relabelGame is CvGame.cpp's. The part that is the database's is a
    // stub here: it gives the answer that the test has set, says whether a
    // history with pairs went or came, and puts the next history in place
    // if the change is done. The trace notes how many attitudes had been
    // worked out when it was called.
    enum GameRelabelTypes { GAME_RELABEL_SAME, GAME_RELABEL_DONE, GAME_RELABEL_CLOSED, GAME_RELABEL_REFUSED };
    int relabelAnswer;
    bool relabelPairs;
    Seed::Stage relabelNext;
    mutable int traces, updatesAtTrace;
    int relabelInDatabase(const wchar_t* series, const wchar_t* season, const wchar_t* match,
        int scope, bool& bPairs) {
        assert(series[0] == L's' && season[0] == L'n' && match[0] == L'm' && scope == 7 && !bPairs);
        if (relabelAnswer == GAME_RELABEL_DONE)
            history = relabelNext;
        bPairs = relabelPairs;
        return relabelAnswer;
    }
    void traceLoopMemory(char const* phase) const {
        assert(std::string(phase) == "relabel");
        ++traces;
        updatesAtTrace = updates;
    }
    int relabelGame(const wchar_t* szSeries, const wchar_t* szSeason, const wchar_t* szMatch, int iScope);
    void setup() {
        @@SETUP@@
    }
    void loaded() {
        bool bAttitudeUpdated = false;
        @@LOAD@@
    }
};
@@REFRESH@@
@@RELABEL@@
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
    // XANA: 01-02-2027 Game labels changed in the running game (Claude)
    // A change of the game's labels puts another history in place. Team 0
    // holds an attitude that the old history gave: a change that is done and
    // says that a history with pairs went or came has every attitude worked
    // out anew, from the new history, before the trace is written.
    CvDatabaseManager::supported = true;
    Seed::Stage const none;
    history = none;
    g.registerInDatabase(); // (the two leader rows and their pair, as at the setup)
    Seed::Stage const seeded = history;
    g.refreshLoopAttitudes();
    assert(updates == 12 && teams[0].attitude == 1);
    g.traces = 0;
    g.relabelAnswer = CvGame::GAME_RELABEL_DONE;
    g.relabelPairs = true;
    g.relabelNext = none;
    assert(g.relabelGame(L"s", L"n", L"m", 7) == CvGame::GAME_RELABEL_DONE);
    assert(updates == 14 && worst == updates && teams[0].attitude == 2 && g.traces == 1 && g.updatesAtTrace == 14);
    g.relabelNext = seeded;
    assert(g.relabelGame(L"s", L"n", L"m", 7) == CvGame::GAME_RELABEL_DONE);
    assert(updates == 16 && worst == updates && teams[0].attitude == 1 && g.traces == 2 && g.updatesAtTrace == 16);
    // Neither history has pairs: nothing to work out, and the trace all the same.
    g.relabelPairs = false;
    assert(g.relabelGame(L"s", L"n", L"m", 7) == CvGame::GAME_RELABEL_DONE);
    assert(updates == 16 && g.traces == 3 && g.updatesAtTrace == 16);
    // Any other answer is handed on, and nothing follows it.
    g.relabelPairs = true;
    g.relabelNext = none;
    for (int answer = 0; answer < 4; ++answer) {
        if (answer == CvGame::GAME_RELABEL_DONE)
            continue;
        g.relabelAnswer = answer;
        assert(g.relabelGame(L"s", L"n", L"m", 7) == answer);
    }
    assert(updates == 16 && worst == updates && teams[0].attitude == 1 && g.traces == 3 && all == 1);
}
'''
code = code.replace('@@SETUP@@', between(setup, 'registerInDatabase();', 'traceLoopMemory("setup");'))
code = code.replace('@@LOAD@@', between(after, 'if (m_uiSaveFlag < 27 ||', '// <advc.500c>'))
code = code.replace('@@REFRESH@@', between(game, 'void CvGame::refreshLoopAttitudes()', '\n}\n') + '\n}')
code = code.replace('@@RELABEL@@', relabel)
with tempfile.TemporaryDirectory(prefix='loop-refresh-') as folder:
    source = Path(folder) / 'test.cpp'
    source.write_text(code)
    exe = Path(folder) / 'test'
    subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++03', '-pedantic-errors', '-fno-exceptions',
                    '-Wall', '-Wextra', '-Werror', '-I', str(DLL), str(source), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
print('Loop Memory setup, save upgrades, refusal, omitted history, Auto Play, mode gating and a change of labels passed')
