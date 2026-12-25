#!/usr/bin/env python3
"""Exercise the actual summon notification loop with a stand-in UI and teams."""
from pathlib import Path
import os
import subprocess
import tempfile

source = (Path(__file__).resolve().parents[2] / 'CvGameCoreDLL' / 'CvPlayer.cpp').read_text()


def function(signature, indent=''):
    start = source.index(signature)
    end = '\n' + indent + '}\n'
    return source[start:source.index(end, start) + len(end)]


stubs = r'''
#include <cassert>
#include <string>
typedef int PlayerTypes;
typedef std::wstring CvWString;
typedef const char* LPCSTR;
enum { NO_PLAYER=-1, FIRST, SECOND, ONLY_FIRST, ONLY_SECOND, SLOT, BOTH,
       SEEN_SECOND, NEITHER, SPECTATOR, COUNT, MAJOR_CIV, REPLAY_MESSAGE_MAJOR_EVENT,
       MESSAGE_TYPE_MAJOR_EVENT, NO_COLOR, NO_TEAM=-1 };
struct SummonPlan { int eSlot, eCiv, eLeader; };
struct CvTeam {
    bool seen[COUNT], met[COUNT];
    bool isHasSeen(int other) const { return seen[other]; }
    bool isHasMet(int other) const { return met[other]; }
} teams[COUNT];
struct CvCity {
    bool isRevealed(int team, bool) const { return team == BOTH; }
    int getX() const { return 3; }
    int getY() const { return 9; }
} capital;
struct CvPlayer {
    int id;
    int getID() const { return id; }
    int getTeam() const { return id; }
    bool isSpectator() const { return id == SPECTATOR; }
    const CvCity* getCapital() const { return &capital; }
    const wchar_t* getNameKey() const { return id == FIRST ? L"Alpha" : L"Beta"; }
} players[COUNT];
CvPlayer& GET_PLAYER(int id) { assert(id >= 0 && id < COUNT); return players[id]; }
int TEAMID(int id) { return GET_PLAYER(id).getTeam(); }
CvTeam& GET_TEAM(int id) { return teams[TEAMID(id)]; }
template<int> struct PlayerIter {
    int i;
    PlayerIter() : i(0) {}
    bool hasNext() const { return i < COUNT; }
    void operator++() { ++i; }
    CvPlayer& operator*() const { return players[i]; }
};
struct Globals {
    bool debug;
    CvWString replay;
    Globals& getGame() { return *this; }
    int getActiveTeam() const { return BOTH; }
    bool isDebugMode() const { return debug; }
    Globals& getInfo(int) { return *this; }
    const wchar_t* getShortDescriptionKey() const { return L"Civ"; }
    const wchar_t* getTextKeyWide() const { return L"Leader"; }
    int getColorType(LPCSTR) const { return 1; }
    void addReplayMessage(int,int,CvWString text,int) { assert(replay.empty()); replay = text; }
    Globals* getInterfaceArtInfo(LPCSTR) { return this; }
    LPCSTR getPath() const { return "capital"; }
} GC;
#define ARTFILEMGR GC
struct DLL {
    bool worldBuilder;
    bool GetWorldBuilderMode() const { return worldBuilder; }
    CvWString notices[COUNT];
    DLL& UI() { return *this; }
    void addMessage(int to,bool,int,CvWString text,LPCSTR,int,LPCSTR icon,int,int x,int y) {
        assert(notices[to].empty());
        notices[to] = text;
        assert(to == BOTH ? (icon && x == 3 && y == 9) : (!icon && x == -1 && y == -1));
    }
    CvWString getText(std::string key, CvWString first, CvWString second,
                      CvWString third, CvWString fourth=L"") const {
        if (key == "TXT_KEY_MISC_MOD_CITY_SPLIT") {
            assert(second == L"Civ" && third == L"Leader" && fourth.empty());
            return first;
        }
        assert(key == "TXT_KEY_MISC_MOD_CITY_SPLIT_TWO" && third == L"Civ" && fourth == L"Leader");
        return first + L"/" + second;
    }
} dll, *gDLL = &dll;
'''
checks = r'''
void meet(int a, int b) {
    teams[a].met[b] = teams[b].met[a] = true;
    teams[a].seen[b] = teams[b].seen[a] = true;
}
int main() {
    for (int i=0; i<COUNT; ++i) { players[i].id=i; meet(i,i); }
    meet(FIRST,SECOND);
    meet(FIRST,ONLY_FIRST); meet(SECOND,ONLY_SECOND);
    meet(FIRST,BOTH); meet(SECOND,BOTH);
    meet(FIRST,SEEN_SECOND); teams[SEEN_SECOND].seen[SECOND]=true;
    const SummonPlan plan = { SLOT, 0, 1 };
    for (int mode=0; mode<4; ++mode) {
        GC.debug = mode == 1;
        dll.worldBuilder = mode == 2;
        assert(concealUnknownCivs() == (mode == 0 || mode == 3));
        GC.replay.clear();
        for (int i=0; i<COUNT; ++i) dll.notices[i].clear();
        doShowCitySplitMessageForSummonedPlayer(plan,FIRST,mode==3 ? NO_PLAYER : SECOND);
        assert(GC.replay == (mode==3 ? L"Alpha" : L"Alpha/Beta"));
        if (mode==0) {
            assert(dll.notices[ONLY_FIRST] == L"Alpha/TXT_KEY_UNKNOWN");
            assert(dll.notices[ONLY_SECOND] == L"TXT_KEY_UNKNOWN/Beta");
            assert(dll.notices[SLOT] == L"TXT_KEY_UNKNOWN/TXT_KEY_UNKNOWN");
        }
        for (int i=0; i<COUNT; ++i) {
            if (mode==0 && (i==ONLY_FIRST || i==ONLY_SECOND || i==SLOT)) continue;
            if (i==NEITHER || (mode==3 && i==ONLY_SECOND)) assert(dll.notices[i].empty());
            else assert(dll.notices[i] == GC.replay);
        }
    }
}
'''
code = (stubs + function('static bool concealUnknownCivs()') +
        function('void doShowCitySplitMessageForSummonedPlayer(', '\t') + checks)
with tempfile.TemporaryDirectory() as directory:
    binary = Path(directory) / 'notices'
    subprocess.run(['g++', '-std=c++03', '-Wall', '-Wextra', '-Werror', '-pedantic',
                    '-fsanitize=address,undefined', '-no-pie', '-x', 'c++', '-', '-o', str(binary)],
                   input=code, text=True, check=True)
    subprocess.run([str(binary)], check=True, env=dict(
        os.environ, ASAN_OPTIONS='detect_leaks=0', UBSAN_OPTIONS='halt_on_error=1'))
print('PASS: summon audiences, donor visibility, coordinates and replay in four modes')
