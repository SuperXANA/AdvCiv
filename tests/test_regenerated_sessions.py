#!/usr/bin/env python3
"""Build A gap 24. Compile CvGame::regenerateMap and session I/O as C++03.

XANA: 12-22-2026 (ChatGPT)
Run with python3 tests/test_regenerated_sessions.py [--equus path/to/Equus.py].
The EXE, map generator, Python dispatcher and database are spies. For actual
GameEnd and archive writes run tests/test_sqlite_savegame.py as well.
"""
import argparse
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import ModuleType
from unittest.mock import patch

DLL = Path(__file__).resolve().parents[1] / 'CvGameCoreDLL'


def between(text, start, stop):
    i = text.index(start)
    return text[i:text.index(stop, i)]


def source():
    cpp = (DLL / 'CvGame.cpp').read_text()
    header = (DLL / 'CvGame.h').read_text()
    reset = between(cpp, 'void CvGame::reset(', '\n}\n')
    read = between(cpp, 'void CvGame::read(', '\n}\n')
    write = between(cpp, 'void CvGame::write(', '\n}\n')
    setup = between(cpp, 'void CvGame::setInitialItems()', '\n}\n')
    regen = between(cpp, 'void CvGame::regenerateMap(', '\n}\n') + '\n}\n'
    assert 'reset(NO_HANDICAP);' in read and '\tuiFlag = 30;' in write
    assert 'm_bCallBeforeInitOnRegen' not in write
    assert 'getText("TXT_KEY_MISC_RELOAD", m_iNumSessions)' in read
    assert 'isOption(GAMEOPTION_RISE_FALL), m_iNumSessions);' in between(
        cpp, 'void CvGame::setGameState(', '\n}\n')
    flag = 'bool m_bCallBeforeInitOnRegen;'
    return (STUBS.replace('/* FLAG */', flag if flag in header else '')
            .replace('/* RESET */', between(reset, 'm_iNumSessions = ', 'm_iNumCultureVictoryCities = '))
            .replace('/* READ */', between(read, 'pStream->Read(&m_iNumSessions);', '/*\t<advc.enum>'))
            .replace('/* WRITE */', between(write, 'pStream->Write(m_iNumSessions);', 'REPRO_TEST_BEGIN_WRITE'))
            .replace('/* AUTO */', setup[setup.index('if (m_iMapRegens <'):])
            + regen + TESTS)


STUBS = r'''
#include <cassert>
#include <iostream>
#include <string>
#include <vector>

enum { GAMESTATE_ON, GAMESTATE_OVER, GAMESTATE_EXTENDED, NO_PLAYER,
    GAMEOPTION_RISE_FALL, GAMEOPTION_TRUE_STARTS, GAMEOPTION_ADVANCED_START,
    GAMEOPTION_SPAH, BUTTONPOPUP_CHOOSETECH, UPDATE_REBUILD_PLOTS,
    UPDATE_LOOK_AT_STARTING_PLOT, GlobeTexture_DIRTY_BIT, MinimapTexture_DIRTY_BIT,
    ColoredPlots_DIRTY_BIT };
typedef int FeatureTypes;
#define FOR_EACH_ENUM(T) for (int eLoop##T = 0; eLoop##T < 0; ++eLoop##T)

struct CvPlot {
    void setScriptData(const char*) {} void setStartingPlot(bool) {}
    bool isRiver() { return false; } int getFeatureType() { return 0; }
    void updateRiverSymbol(bool, bool) {}
};
struct Agent {
    void killUnits() {} void killCities() {} void killAllDeals() {}
    void setFoundedFirstCity(bool) {} void setStartingPlot(CvPlot*) {}
    bool isHuman() { return false; } void killAll(int) {} int getID() { return 0; }
    void setHasTech(int, bool, int, bool, bool) {}
    CvPlot* getStartingPlot() { return NULL; }
};
Agent GET_TEAM(int) { return Agent(); }
Agent GET_PLAYER(int) { return Agent(); }
template<int N=0> struct PlayerIter {
    Agent a;
    bool hasNext() { return false; } void operator++() {}
    Agent* operator->() { return &a; }
};
template<int N=0> struct TeamIter : PlayerIter<N> {};

struct Database {
    bool valid;
    int resets;
    bool isValid() { return valid; }
    void reset() { ++resets; }
} DB;
struct Engine {
    bool wb, hook, rise;
    int autoMaps, calls;
    std::string events;
    CvPlot plot;
    Engine() : wb(false), hook(true), rise(false), autoMaps(0), calls(0) {}
    Engine& getInitCore() { return *this; } bool getWBMapScript() { return wb; }
    Engine& getMap() { return *this; } CvPlot& getPlotByIndex(int) { return plot; }
    void setRevealedPlots(int, bool) {} void clearSigns() {} void setupGraphical() {}
    void erasePlots() { events += 'E'; }
    Engine* getPythonCaller() { return this; }
    bool callMapFunction(std::string name) {
        assert(name == "beforeInit"); events += 'B'; if (hook) ++calls; return hook;
    }
    static Engine& GetInstance(); static Engine& getInstance();
    void generateRandomMap() { events += 'G'; } void addGameElements() {}
    int getDefineINT(std::string name) { assert(name == "AUTO_REGEN_MAP"); return autoMaps; }
    bool getDefineBOOL(const char*) { return false; } int getInfoTypeForString(const char*) { return 0; }
    int getSeed() { return 42; } Engine* getEngineIFace() { return this; }
    void RebuildAllPlots() {} void SetDirty(int, bool) {} Engine& UI() { return *this; }
    void setDirty(int, bool) {} void resetStatistics() {} void reset() {} void init() {}
} GC, *gDLL = &GC;
Engine& Engine::GetInstance() { return GC; }
Engine& Engine::getInstance() { return GC; }
typedef Engine CvMap;
typedef Engine CvMapGenerator;
typedef Engine CvEventReporter;

struct Stream {
    std::vector<int> words;
    unsigned pos;
    Stream() : pos(0) {}
    void Write(int n) { words.push_back(n); }
    void Read(int* out) { *out = words.at(pos++); }
};
struct CvGame {
    /* FLAG */
    int m_iNumSessions, m_iMapRegens, m_iElapsedGameTurns, m_eInitialActivePlayer;
    int state, finalized, saved;
    int historyClears, networkResets; // XANA: 01-02-2027 (Claude) networkResets: the network's part of a record starts over with it
    void clearLoopHistory() { ++historyClears; }
    void resetNetworkSetup() { ++networkResets; }
    bool network, otherMP;
    struct { int uiMap, uiSync; } m_initialRandSeed;
    Engine* m_pRiseFall;
    CvGame() { reset(); }
    void reset() {
        historyClears = networkResets = 0;
        GC = Engine(); DB.valid = true; DB.resets = 0; m_pRiseFall = &GC;
        network = otherMP = false; state = GAMESTATE_ON; saved = finalized = 0;
        m_initialRandSeed.uiMap = m_initialRandSeed.uiSync = 77;
        /* RESET */
    }
    bool isNetworkMultiPlayer() { return network; }
    bool isGameMultiPlayer() { return network || otherMP; }
    int getGameState() { return state; }
    void load(Stream data, unsigned uiFlag = 30) {
        Stream* pStream = &data;
        /* READ */
        assert(data.pos == data.words.size());
    }
    Stream save() {
        Stream data; Stream* pStream = &data;
        /* WRITE */
        assert(data.words.size() == 2 && data.words[0] == m_iNumSessions && data.words[1] == m_iMapRegens);
        return data;
    }
    void setFinalInitialized(bool final) { if (final) { finalized = m_iNumSessions; GC.events += 'F'; } }
    void autoSave(bool initial) { assert(initial); saved = save().words[0]; GC.events += 'S'; }
    void setInitialItems() {
        if (!isGameMultiPlayer() && state == GAMESTATE_ON) assert(m_iNumSessions == 1);
        /* AUTO */
    }
    void regenerateMap(bool bAutomated = false);
    void setScriptData(const char*) {} void setDawnOfManShown(bool) {}
    Engine& getMapRand() { return GC; } void setUpdateTimer(int, int) {}
    void setGameTurn(int) {} void setStartTurn(int) {} void setStartTurnYear() {}
    void setTurnSlice(int) {} void initScoreCalculation() {}
    bool isOption(int opt) { return opt == GAMEOPTION_RISE_FALL && GC.rise; }
    void cycleSelectionGroups_delayed(int, bool) {} void showDawnOfMan() {}
    int getActivePlayer() { return NO_PLAYER; }
};
'''

TESTS = r'''
int main() {
    CvGame g;
    Stream start = g.save();
    assert(g.m_iNumSessions == 1 && g.m_iMapRegens == 0);
    g.regenerateMap();
    assert(GC.events == "EGFS" && g.saved == 1 && DB.resets == 1 && g.historyClears == 1);
    g.regenerateMap();
    assert(GC.events == "EGFSEGFS" && g.m_iMapRegens == 2 && g.saved == 1);
    assert(g.networkResets == 2 && g.historyClears == 2);

    g.reset(); g.load(start, 29); assert(g.m_iNumSessions == 2);
    g.regenerateMap();
    assert(GC.events == "EBGFS" && g.finalized == 1 && g.saved == 1);
    Stream regenerated = g.save();
    g.regenerateMap();
    assert(GC.events == "EBGFSEBGFS" && GC.calls == 2 && g.saved == 1);
    assert(g.m_initialRandSeed.uiSync == 77 && g.m_initialRandSeed.uiMap == 42);

    g.reset(); g.load(regenerated); assert(g.m_iNumSessions == 2 && g.m_iMapRegens == 1);
    Stream next = g.save();
    g.reset(); g.load(next); assert(g.m_iNumSessions == 3);
    g.regenerateMap(); assert(g.saved == 1 && g.m_iMapRegens == 2 && GC.calls == 1);
    g.reset(); g.load(regenerated); assert(g.m_iNumSessions == 2);

    // The EXE finalizes an automated setup. Nested calls must not finalize or save.
    g.reset(); GC.autoMaps = 3; g.setInitialItems();
    assert(GC.events == "EGEGEG" && DB.resets == 3 && g.m_iMapRegens == 3);
    assert(!g.finalized && !g.saved); g.setFinalInitialized(true); assert(g.finalized == 1);
    // Exercise the automated entry point directly with a nontrivial saved count.
    g.reset(); g.load(next); GC.autoMaps = 3; g.regenerateMap(true);
    assert(GC.events == "EBGEBG" && g.m_iNumSessions == 1 && g.m_iMapRegens == 3);
    assert(!g.finalized && !g.saved && DB.resets == 2);
    g.reset(); g.load(start); GC.autoMaps = 3; g.regenerateMap();
    assert(GC.events == "EBGEBGEBGFS" && g.saved == 1 && GC.calls == 3);
    assert(g.m_iMapRegens == 3 && DB.resets == 3);
    g.regenerateMap(); assert(GC.calls == 4 && g.m_iMapRegens == 4);

    g.reset(); g.load(next); GC.wb = true;
    g.regenerateMap(); g.regenerateMap(true);
    assert(GC.events.empty() && !DB.resets && g.m_iNumSessions == 3 && g.m_iMapRegens == 1);
    GC.wb = false; GC.rise = true; g.regenerateMap();
    assert(GC.events == "EBGF" && !g.saved && g.finalized == 1);

    g.reset(); g.load(start); GC.hook = false; DB.valid = false;
    g.regenerateMap(); g.regenerateMap();
    assert(GC.events == "EBGFSEBGFS" && !GC.calls && !DB.resets && g.saved == 1);
    assert(g.networkResets == 2); // (also on a PC without a database)
    std::cout << "Optional hook trace " << GC.events << "\n";
    for (int state = GAMESTATE_OVER; state <= GAMESTATE_EXTENDED; state++) {
        g.reset(); g.load(start); g.state = state; g.regenerateMap();
        assert(g.m_iNumSessions == 2 && g.state == state && GC.calls == 1);
    }
    g.reset(); g.network = true; g.load(start); g.regenerateMap();
    assert(g.saved == 1 && !GC.calls);
    g.reset(); g.network = true; g.load(next); g.regenerateMap();
    assert(g.saved == 2 && GC.calls == 1);
    g.reset(); g.load(start); g.otherMP = true; g.regenerateMap();
    assert(g.saved == 2 && GC.calls == 1);
    Stream legacy; legacy.Write(4);
    g.reset(); g.load(legacy, 15); assert(g.m_iNumSessions == 5 && g.m_iMapRegens == 0);
    g.regenerateMap(); assert(g.saved == 1 && GC.calls == 1);
    g.reset(); g.regenerateMap(); assert(GC.calls == 0 && g.saved == 1);
    std::cout << "Regeneration, callbacks, restrictions and session I/O passed\n";
}
'''


def check_equus(path, trace):
    """Replay the optional hook and grid requests with actual Equus callbacks."""
    options = []
    ext = ModuleType('CvPythonExtensions')
    ext.CyGlobalContext = ext.CyTranslator = object
    ext.CyMap = lambda: ext
    ext.getNumCustomMapOptions = lambda: len(options)
    ext.getCustomMapOption = options.__getitem__
    util = ModuleType('CvMapGeneratorUtil')
    util.FeatureGenerator = util.HintedWorld = object
    with patch.dict(sys.modules, CvPythonExtensions=ext, CvMapGeneratorUtil=util):
        script = runpy.run_path(str(path))
        assert script['getGridSize']([-1]) == []
        for values, size, engine in [
                ([0, 1, 0, 0, 0], (24, 26), 0), ([0, 1, 1, 1, 1], (30, 21), 1),
                ([0, 1, 0], (24, 26), 1), ([0, 1, 1, 2, 0], (30, 21), 0)]:
            options[:] = values
            for event in trace:
                if event == 'B' and 'beforeInit' in script:
                    script['beforeInit']()
                if event == 'G':
                    assert script['getGridSize']([5]) == size and script['_engine']() == engine
    print('Equus grids and engine options passed, beforeInit defined =', 'beforeInit' in script)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with Python assertions enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--equus', type=Path, help='Trusted Equus.py to run with Civ stubs')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        d = Path(temp)
        (d / 'regen.cpp').write_text(source())
        flags = ['-std=c++03', '-pedantic-errors', '-Wall', '-Wextra', '-Werror']
        if os.getenv('SQLITE_TEST_SANITIZE') == '1':
            flags += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-no-pie']
        subprocess.run([os.getenv('CXX', 'g++'), *flags, 'regen.cpp', '-o', 'regen'], cwd=d, check=True)
        out = subprocess.check_output([str(d / 'regen')], cwd=d, text=True)
        print(out, end='')
        if args.equus:
            check_equus(args.equus, out.splitlines()[0].split()[-1])
