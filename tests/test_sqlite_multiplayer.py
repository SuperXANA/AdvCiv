#!/usr/bin/env python3
"""C++03 host test of Loop Memory in network games: two PCs in one process.

XANA: 01-02-2027 (Claude)

Compiles CvGameCoreDLL/CvGameNetwork.cpp as it is and
CvInitCore::noteLocalHost, cut out of CvInitCore.cpp, against the Civ stubs of
tests/test_sqlite_net_command.py. Each simulated PC ("Machine") has a game, an
init core, an EXE and a log of its own, and the code under test runs on one of
them at a time.

What it covers:
- who the host is: every answer of the EXE, what an earlier game has left, a
  PC whose IDs are known late, never, or contradict each other, and the trap
  that player 0 has the network ID 0 on every PC;
- the lines "net probe" in sqlite.log;
- the text of the calls in CvGame.cpp and CvInitCore.cpp, which no host test
  compiles.

What it cannot cover: the real EXE (its network IDs, when it delivers a
message and on which thread) and everything that only a game shows.

Run from the repository root: python3 tests/test_sqlite_multiplayer.py
SQLITE_TEST_LIBRARY may name a prebuilt SQLite 3.55.0 static library.
SQLITE_TEST_SANITIZE=1 adds ASan and UBSan.
"""
import os, pathlib, re, shutil, subprocess, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
DLL=ROOT/'CvGameCoreDLL'
TEST=r'''
#include "CvGameCoreDLL.h"
#define private public
#include "CvDatabaseManager.h"
#undef private
#include "CvGame.h"
#include <cassert>
#include <iostream>
#undef DB
// --- The PCs ---------------------------------------------------------------
TestGlobals GC;CvString testDatabasePath(":memory:");unsigned long g_ulTestThread=1;int g_iFailedAsserts=0;
std::vector<CvPlayer> g_testPlayers;CvTeam g_testTeams[MAX_TEAMS];
void GetSystemTimeAsFileTime(FILETIME* pTime) { pTime->dwLowDateTime=1;pTime->dwHighDateTime=2; }
struct Machine { CvGame game;CvInitCore init;FakeDLL dll;CvDatabaseManager db;
 Machine() { game.resetNetworkGame(); } private: Machine(Machine const&);void operator=(Machine const&); };
CvDatabaseManager* g_pDatabase=NULL;CvInitCore* g_pInitCore=NULL;FakeDLL* gDLL=NULL;static CvGame* g_pGame=NULL;
CvGame& TestGlobals::getGame()const { return *g_pGame; }
// The code under test runs on this PC from here on
static void on(Machine& m) { g_pDatabase=&m.db;g_pInitCore=&m.init;gDLL=&m.dll;g_pGame=&m.game; }
static PlayerTypes P(int i) { return static_cast<PlayerTypes>(i); }
typedef std::vector<std::string> Lines;
// The events that a PC has logged, each without what every line of the log says after it
static Lines said(Machine const& m,char const* szStart="")
{ Lines r;for(size_t i=0;i<m.dll.m_log.size();i++) { std::string const& s=m.dll.m_log[i];assert(s.find("sqlite.log: ")==0);
   size_t const end=s.find(": thread ");assert(end!=std::string::npos);std::string const event=s.substr(12,end-12);if(event.find(szStart)==0) r.push_back(event); } return r; }
static std::string num(int n) { std::ostringstream o;o<<n;return o.str(); }

// --- Who is the host -------------------------------------------------------
// A PC in a network game: its own ID, its player, and that player's ID as the EXE gives it and as the init core has it
static void seat(Machine& m,GameType eType,int iLocal,int iActive,int iAssigned,int iStored)
{ m.init.m_eType=eType;m.dll.m_iLocalID=iLocal;m.init.m_eActive=P(iActive);m.game.m_eActive=P(iActive);m.dll.m_assigned.clear();m.init.m_netIDs.clear();
  if(iActive>=0) { m.dll.m_assigned[iActive]=iAssigned;m.init.m_netIDs[iActive]=iStored; } }
static void hostNotes()
{
 typedef CvInitCore IC;Machine m;on(m);IC& ic=m.init;
 struct Case { int iLocal,iActive,iAssigned,iStored;IC::LocalHostStatus eStatus; };
 const Case cases[]={
  // The host: its own ID and that of its player are 0, whatever the player's slot is
  {0,0,0,0,IC::LOCAL_HOST_YES},{0,5,0,0,IC::LOCAL_HOST_YES},
  // The EXE has no answer for the player: what the init core has is taken
  {0,0,-1,0,IC::LOCAL_HOST_YES},{0,0,-1,1,IC::LOCAL_HOST_CONFLICT},{0,0,-1,-1,IC::LOCAL_HOST_UNCLEAR},
  // The EXE's answer counts, also against what a single-player savegame has left in the init core
  {0,0,0,-1,IC::LOCAL_HOST_YES},{0,0,0,7,IC::LOCAL_HOST_YES},{0,1,1,0,IC::LOCAL_HOST_CONFLICT},{0,1,1,1,IC::LOCAL_HOST_CONFLICT},
  // Another PC, whatever is known about its player. (Its player can be player 0, and on every PC player 0 can have the ID 0.)
  {1,1,1,1,IC::LOCAL_HOST_NO},{1,0,0,0,IC::LOCAL_HOST_NO},{2,-1,-1,-1,IC::LOCAL_HOST_NO},{256,0,0,0,IC::LOCAL_HOST_NO},
  // Not known yet
  {-1,0,0,0,IC::LOCAL_HOST_UNCLEAR},{0,-1,-1,-1,IC::LOCAL_HOST_UNCLEAR},{-1,-1,-1,-1,IC::LOCAL_HOST_UNCLEAR}};
 const GameType net[]={GAME_MP_NEW,GAME_MP_SCENARIO,GAME_MP_LOAD};
 for(size_t t=0;t<3;t++) for(size_t i=0;i<sizeof(cases)/sizeof(cases[0]);i++) for(int old=0;old<2;old++)
 { Case const& c=cases[i];seat(m,net[t],c.iLocal,c.iActive,c.iAssigned,c.iStored);
   ic.m_bLocalHost=(old==1);   // what an earlier game has left must not stay
   assert(ic.noteLocalHost()==c.eStatus);assert(ic.isLocalHost()==(c.eStatus==IC::LOCAL_HOST_YES));assert(ic.noteLocalHost()==c.eStatus); }
 // The type comes before everything: no function of the network is asked outside of network games, where the ID 0 means
 // "the player at this PC"; nor in a Pitboss game, whichever way it shows.
 for(int type=GAME_NONE;type<NUM_GAMETYPES;type++)
 { bool const bNet=(type==GAME_MP_NEW||type==GAME_MP_SCENARIO||type==GAME_MP_LOAD);
   seat(m,static_cast<GameType>(type),0,0,0,0);m.dll.m_iAsked=0;ic.m_bLocalHost=true;
   assert((ic.noteLocalHost()==IC::LOCAL_HOST_YES)==bNet&&ic.isLocalHost()==bNet&&(m.dll.m_iAsked>0)==bNet); }
 seat(m,GAME_MP_NEW,0,0,0,0);ic.m_bPitboss=true;m.dll.m_iAsked=0;assert(ic.noteLocalHost()==IC::LOCAL_HOST_NO&&!ic.isLocalHost()&&m.dll.m_iAsked==0);
 ic.m_bPitboss=false;m.dll.m_bPitbossHost=true;assert(ic.noteLocalHost()==IC::LOCAL_HOST_NO&&!ic.isLocalHost()&&m.dll.m_iAsked==0);
 std::cout<<"who the host is: every answer of the EXE in the three network types, what an earlier game left, other types and Pitboss: passed\n";
}

// --- The updates -----------------------------------------------------------
static void update(Machine& m) { on(m);m.game.updateNetworkGame();m.game.m_iSlice++; }
static char const* const IS_HOST="network game: this PC is the host";
static char const* const IS_OTHER="network game: another PC is the host";
static void hostUpdates()
{
 { // Two PCs of a new game: each of them says once who it is, and one says that it is the host.
   Machine a,b;seat(a,GAME_MP_NEW,0,0,0,0);seat(b,GAME_MP_NEW,1,1,1,1);
   on(a);a.init.noteLocalHost();on(b);b.init.noteLocalHost();   // (CvGame::init)
   for(int i=0;i<300;i++) { update(a);update(b); }
   assert(said(a,"network game: ")==Lines(1,IS_HOST)&&said(b,"network game: ")==Lines(1,IS_OTHER));
   assert(a.init.isLocalHost()&&!b.init.isLocalHost()&&!a.db.isStatusPending()&&!b.db.isStatusPending());
   // Settled for the rest of the game: numbers that change later, as XANA has seen some do, change nothing
   seat(a,GAME_MP_NEW,1,0,1,1);seat(b,GAME_MP_NEW,0,1,0,0);for(int i=0;i<50;i++) { update(a);update(b); }
   assert(a.init.isLocalHost()&&!b.init.isLocalHost()&&said(a,"network game: ").size()==1&&said(b,"network game: ").size()==1); }
 { // The EXE knows the player only after CvGame::init, and the IDs later still
   Machine a;seat(a,GAME_MP_NEW,0,-1,-1,-1);on(a);a.init.noteLocalHost();assert(!a.init.isLocalHost());
   for(int i=0;i<3;i++) update(a);assert(said(a,"network game: ").empty());
   seat(a,GAME_MP_NEW,0,0,-1,-1);for(int i=0;i<3;i++) update(a);assert(said(a,"network game: ").empty()&&!a.init.isLocalHost());
   a.dll.m_assigned[0]=0;update(a);assert(a.init.isLocalHost());update(a);
   assert(said(a,"network game: ")==Lines(1,"network game: this PC is the host (not known in CvGame::init)")); }
 { // CvGame::init took the other PC for the host: corrected, and said as a problem
   Machine b;seat(b,GAME_MP_NEW,0,1,-1,0);on(b);b.init.noteLocalHost();assert(b.init.isLocalHost());seat(b,GAME_MP_NEW,1,1,1,1);update(b);
   assert(!b.init.isLocalHost()&&b.db.isStatusPending()&&said(b,"network game: ")==Lines(1,"network game: another PC is the host (not so in CvGame::init)")); }
 { // No clear answer, ever: asked 100 times, then nobody is the host and that is a problem. An answer that comes later is not taken.
   int const unclear[][4]={{0,-1,-1,-1},{-1,0,0,0},{0,1,1,1}};
   for(size_t k=0;k<3;k++)
   { Machine a;seat(a,GAME_MP_NEW,unclear[k][0],unclear[k][1],unclear[k][2],unclear[k][3]);
     for(int i=0;i<99;i++) update(a);assert(said(a,"network game: ").empty()&&!a.db.isStatusPending());update(a);
     assert(said(a,"network game: ")==Lines(1,k==2?"network game: this PC has the host's ID, but not its player":"network game: unclear whether this PC is the host"));
     assert(a.db.isStatusPending()&&!a.init.isLocalHost());seat(a,GAME_MP_NEW,0,0,0,0);for(int i=0;i<9;i++) update(a);
     assert(!a.init.isLocalHost()&&said(a,"network game: ").size()==1);
     // A reset (the next game, or a savegame that is loaded) asks anew
     a.game.resetNetworkGame();update(a);assert(a.init.isLocalHost()&&said(a,"network game: ").size()==2); } }
 { // A loaded game does not pass through CvGame::init: the first update finds the host
   Machine a;seat(a,GAME_MP_LOAD,0,0,0,0);update(a);assert(a.init.isLocalHost()); }
 // Nothing is asked or said before the game is set up, in another kind of game, or in a Pitboss game
 for(int type=GAME_NONE;type<NUM_GAMETYPES;type++)
 { bool const bNet=(type==GAME_MP_NEW||type==GAME_MP_SCENARIO||type==GAME_MP_LOAD);
   for(int k=0;k<3;k++)
   { Machine a;seat(a,static_cast<GameType>(type),0,0,0,0);if(k==1) a.init.m_bPitboss=true;if(k==2) a.game.m_bFinalInitialized=false;
     for(int i=0;i<5;i++) update(a);
     if(bNet&&k==0) assert(a.init.isLocalHost()&&a.dll.m_log.size()==2);
     else assert(!a.init.isLocalHost()&&a.dll.m_log.empty()&&a.dll.m_iAsked==0); } }
 std::cout<<"the updates: two PCs, one host; late, contradictory and missing answers; settled once; a loaded game; other kinds of game: passed\n";
}
static void probes()
{
 Machine a;seat(a,GAME_MP_NEW,0,0,0,0);on(a);
 a.game.probeNetwork("init");
 assert(said(a)==Lines(1,"net probe: init, turn 1, slice 0, local ID 0, active 0, its ID 0, assigned 0, lobby host 0, pitboss 0, host 0"));
 a.dll.m_bLobbyHost=true;a.init.noteLocalHost();seat(a,GAME_MP_NEW,3,4,5,6);a.game.m_iTurn=12;a.game.m_iSlice=345;a.init.m_bPitboss=true;a.dll.m_log.clear();a.game.probeNetwork("setInitialItems");
 assert(said(a)==Lines(1,"net probe: setInitialItems, turn 12, slice 345, local ID 3, active 4, its ID 6, assigned 5, lobby host 1, pitboss 1, host 1"));
 // Nobody active: the EXE is not asked for a player that does not exist. No name; a name that is too long.
 seat(a,GAME_MP_NEW,0,-1,-1,-1);a.init.m_bPitboss=false;a.dll.m_log.clear();a.game.probeNetwork(NULL);a.game.probeNetwork("0123456789012345678901234567890");
 assert(said(a)[0]=="net probe: ?, turn 12, slice 345, local ID 0, active -1, its ID -1, assigned -1, lobby host 1, pitboss 0, host 1"&&said(a)[1].find("net probe: 01234567890123456789, turn ")==0);
 // The longest numbers: the buffer holds the line, the log keeps 160 characters of it
 seat(a,GAME_MP_NEW,INT_MIN,TEST_PLAYER_MIN,INT_MIN,INT_MIN);a.dll.m_assigned[INT_MIN]=INT_MIN;a.init.m_netIDs[INT_MIN]=INT_MIN;a.game.m_iTurn=INT_MIN;a.game.m_iSlice=INT_MIN;
 a.dll.m_log.clear();a.game.probeNetwork("01234567890123456789");assert(said(a)[0].size()==160);
 // Other kinds of game: no line, and nothing is asked
 a.dll.m_log.clear();a.dll.m_iAsked=0;for(int type=GAME_NONE;type<NUM_GAMETYPES;type++) if(type!=GAME_MP_NEW&&type!=GAME_MP_SCENARIO&&type!=GAME_MP_LOAD)
 { a.init.m_eType=static_cast<GameType>(type);a.game.probeNetwork("init"); }
 assert(a.dll.m_log.empty()&&a.dll.m_iAsked==0);
 // The updates: the first one, the first of each of the next four turns, and no more
 { Machine b;seat(b,GAME_MP_NEW,1,1,1,1);b.game.m_iTurn=0;
   for(int turn=0;turn<9;turn++) { b.game.m_iTurn=turn;for(int i=0;i<7;i++) update(b); }
   Lines const p=said(b,"net probe: ");assert(p.size()==5);
   for(int turn=0;turn<5;turn++) assert(p[static_cast<size_t>(turn)]=="net probe: update, turn "+num(turn)+", slice "+num(7*turn)+", local ID 1, active 1, its ID 1, assigned 1, lobby host 0, pitboss 0, host 0");
   // A number that changes: a line at once, also later in the game; the same numbers again: another one; then silence
   b.init.m_netIDs[1]=3;update(b);update(b);assert(said(b,"net probe: changed, turn 8, slice 63, local ID 1, active 1, its ID 3, assigned 1, ").size()==1&&said(b,"net probe: ").size()==6);
   b.init.m_netIDs[1]=1;update(b);update(b);assert(said(b,"net probe: changed, ").size()==2);
   b.dll.m_iLocalID=2;update(b);b.dll.m_assigned[1]=4;update(b);b.dll.m_assigned[2]=4;b.init.m_eActive=P(2);update(b);update(b);assert(said(b,"net probe: changed, ").size()==5);
   // Never more than 40 lines in a game, however often they change
   for(int i=0;i<200;i++) { b.dll.m_iLocalID=3+i;update(b); }
   assert(said(b,"net probe: ").size()==40); }
 { // A change on the first update of a turn is one line, and the turn has had its line
   Machine b;seat(b,GAME_MP_NEW,1,1,1,1);b.game.m_iTurn=0;update(b);b.game.m_iTurn=1;b.init.m_netIDs[1]=0;update(b);update(b);
   assert(said(b,"net probe: ").size()==2&&said(b,"net probe: changed, turn 1, ").size()==1); }
 std::cout<<"the lines \"net probe\": the exact text, nobody active, the longest numbers, one for each of five turns and for each change, 40 at most: passed\n";
}
int main() { hostNotes();hostUpdates();probes();std::cout<<"network game tests passed\n";return 0; }
'''
def nocomment(text): return re.sub(r'//[^\n]*','',re.sub(r'/\*.*?\*/','',text,flags=re.S))
def rep(text,old,new):
 assert text.count(old)==1,(text.count(old),old);return text.replace(old,new)
def function(text,head):
 """A function of a .cpp file, from its head to the brace that closes it."""
 i=text.index(head);return text[i:text.index('\n}\n',i)+3]
def tagged(text,tag,marker):
 """The lines between two tags, of the pair that holds the marker."""
 j=text.index(marker);i=text.rindex(tag,0,j);return text[i+len(tag):text.index(tag,j)]
HOST_TAG='	// XANA: 01-02-2027 The host of a network game (Claude)\n'
def stubs():
 """The stubs of the net command driver, for a process with more than one PC."""
 net=(ROOT/'tests/test_sqlite_net_command.py').read_text()
 part=lambda name: re.search(r"^%s=r'''(.*?)^'''"%name,net,re.S|re.M).group(1)
 stub=part('STUB').replace('TestInitCore','CvInitCore');game=part('GAME_H')
 init_h=(DLL/'CvInitCore.h').read_text();game_h=(DLL/'CvGame.h').read_text()
 # One database, init core and EXE per PC
 stub=rep(stub,'extern CvDatabaseManager g_database;\n#define DB g_database\n','extern CvDatabaseManager* g_pDatabase;\n#define DB (*g_pDatabase)\n')
 stub=rep(stub,'CvInitCore& getInitCore()const { static CvInitCore kInitCore; return kInitCore; }','CvInitCore& getInitCore()const { return *g_pInitCore; }')
 stub=rep(stub,'struct TestGlobals {','extern CvInitCore* g_pInitCore;\nstruct TestGlobals {')
 # The init core's part is the DLL's own text: the block of CvInitCore.h and the flag
 stub=rep(stub,'struct CvInitCore { GameType m_eType; CvInitCore():m_eType(GAME_SP_NEW) {} GameType getType()const{return m_eType;}\n',
  'struct CvInitCore { GameType m_eType; bool m_bPitboss,m_bLocalHost; PlayerTypes m_eActive; std::map<int,int> m_netIDs;\n'
  ' CvInitCore():m_eType(GAME_SP_NEW),m_bPitboss(false),m_bLocalHost(false),m_eActive(NO_PLAYER) {} GameType getType()const{return m_eType;}\n'
  ' bool getMultiplayer()const{return m_eType==GAME_MP_NEW||m_eType==GAME_MP_LOAD||m_eType==GAME_MP_SCENARIO;} bool getPitboss()const{return m_bPitboss;}\n'
  ' PlayerTypes getActivePlayer()const{return m_eActive;} int getNetID(PlayerTypes e)const{std::map<int,int>::const_iterator it=m_netIDs.find(e);return it==m_netIDs.end()?-1:it->second;}\n'
  +tagged(init_h,HOST_TAG,'\tLocalHostStatus noteLocalHost();\n'))
 stub=rep(stub,'struct FakeDLL { void sendMessageData(CvMessageData* pData);\n',
  'struct FakeDLL { void sendMessageData(CvMessageData* pData);\n'
  ' int m_iLocalID,m_iAsked;bool m_bPitbossHost,m_bLobbyHost;std::map<int,int> m_assigned;FakeDLL():m_iLocalID(-1),m_iAsked(0),m_bPitbossHost(false),m_bLobbyHost(false) {}\n'
  ' int GetLocalNetworkID() { m_iAsked++;return m_iLocalID; } bool IsPitbossHost()const{return m_bPitbossHost;} bool isFMPMgrHost() { m_iAsked++;return m_bLobbyHost; }\n'
  ' int getAssignedNetworkID(int iPlayer) { m_iAsked++;if(m_assigned.count(iPlayer)==0) std::abort();return m_assigned[iPlayer]; }\n')   # (asked for a player that is not there: the EXE would read past its list)
 # The game's part likewise
 game=rep(game,' void showDatabaseStatus();\n',' void showDatabaseStatus();\n'+tagged(game_h,HOST_TAG,'\tvoid updateNetworkGame();\n')+tagged(game_h,HOST_TAG,'\tvoid resetNetworkGame();\n')+
  ' int m_iSlice; int getTurnSlice()const{return m_iSlice;} bool isNetworkMultiPlayer()const{return GC.getInitCore().getMultiplayer();} bool isPitboss()const{return GC.getInitCore().getPitboss();}\n')
 game=rep(game,'m_bRiseFall(false) {}\n','m_bRiseFall(false) { m_iSlice=0; }\n')
 return stub,game,part('CONTROL_H')
def static_checks():
 init_h=(DLL/'CvInitCore.h').read_text();init=(DLL/'CvInitCore.cpp').read_text();game=(DLL/'CvGame.cpp').read_text();network=(DLL/'CvGameNetwork.cpp').read_text()
 # The flag is directly behind a bool and before a pointer, so that the class keeps its size, which an assertion of the
 # DLL pins (the EXE reads the members before m_eMode).
 assert re.search(r'\tbool m_bCivLeaderSetupKnown; // </advc\.190c>\n\t/\*.*?\*/\n\tbool m_bLocalHost;\n\n\t// Slot data\n\tSlotStatus\* m_aeSlotStatus;\n',init_h,re.S),'the place of CvInitCore::m_bLocalHost'
 assert init_h.index('\tGameMode m_eMode;\n')<init_h.index('\tbool m_bLocalHost;\n') and '(sizeof(ArrayEnumMap<PlayerTypes,bool>) > 4 ? 448 : 424));' in init_h
 # It is cleared with the game's data, also before a savegame is read (above the early return), and is neither saved nor
 # copied to another init core; noteLocalHost alone sets it.
 code=nocomment(init);reset=function(init,'void CvInitCore::resetGame(/* advc.enum: */ bool bBeforeRead)\n')
 assert reset.index('\tm_eType = GAME_NONE;\n')<reset.index('\tm_bLocalHost = false;\n')<reset.index('\tif (bBeforeRead)\n\t\treturn;')
 assert re.findall(r'm_bLocalHost[^;]*;',code)==['m_bLocalHost = false;']*2+['m_bLocalHost = true;']
 note=nocomment(function(init,'CvInitCore::LocalHostStatus CvInitCore::noteLocalHost()\n'))
 assert note.index('m_bLocalHost = false;')<note.index('getMultiplayer()')<note.index('getPitboss()')<note.index('GetLocalNetworkID()')<note.index('getActivePlayer()')<note.index('getAssignedNetworkID(eActive)')<note.index('m_bLocalHost = true;')
 # Which PC is the host is a fact about one PC. Only CvGameNetwork.cpp and the init core may ask, and in the former only
 # the code of the updates and the probe, none of which a net message calls.
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  other=nocomment(path.read_text(errors='replace'))
  if path.name not in ('CvInitCore.h','CvInitCore.cpp','CvGameNetwork.cpp'): assert 'isLocalHost' not in other and other.count('noteLocalHost')==(1 if path.name=='CvGame.cpp' else 0),path.name
  if path.name not in ('CvInitCore.cpp','CvGameNetwork.cpp','CvDLLUtilityIFaceBase.h'): assert 'GetLocalNetworkID' not in other and 'isFMPMgrHost' not in other,path.name
 asks=[name for name in re.findall(r'\nvoid CvGame::(\w+)\(|\nbool CvGame::(\w+)\(',network)];asks=[a or b for a,b in asks]
 for name in asks:
  body=nocomment(function(network,re.search(r'\n((?:void|bool) CvGame::%s\()'%name,network).group(1)))
  assert ('isLocalHost' in body)==(name in ('updateHostNote','probeNetwork')),name
 # Where CvGame.cpp calls them (no host test compiles these functions): the host is noted before anything else in init,
 # which is before the reset, and the updates start behind the player's options, which the DLL has always sent there.
 first=nocomment(function(game,'void CvGame::init(HandicapTypes eHandicap)\n'))
 assert first.index('\tic.noteLocalHost();\n')<first.index('\treset(eHandicap);')<first.index('\tprobeNetwork("init");')<first.index('\tgetMapRand().init(') and re.search(r'\{\s*if \(GC\.isCachingDone\(\)\)\s*traceSetup\("CvGame::init", eHandicap\);\s*CvInitCore& ic = GC\.getInitCore\(\);\s*ic\.noteLocalHost\(\);',first)
 assert re.search(r'void CvGame::updateUnprofiled\(\)\n\{\n\tshowDatabaseStatus\(\);[^\n]*\n\tsendPlayerOptions\(\);\n\tupdateNetworkGame\(\);',game)
 assert '\tresetNetworkGame();' in function(game,'void CvGame::reset(HandicapTypes eHandicap, bool bConstructorCall)\n')
 assert re.search(r'\tPROFILE_FUNC\(\);\n\tprobeNetwork\("setInitialItems"\);',function(game,'void CvGame::setInitialItems()\n'))
 assert re.search(r'\ttraceLoopMemory\("setup"\);\n\tprobeNetwork\("setFinalInitialized"\);[^\n]*\n\}\n$',function(game,'void CvGame::setFinalInitialized(bool bNewValue)\n'))
 assert nocomment(function(init,'void CvInitCore::closeInactiveSlots()\n')).split('{',1)[1].strip().startswith('GC.getGame().probeNetwork("closeInactiveSlots");')
 for name,count in (('updateNetworkGame',1),('resetNetworkGame',1)): assert len(re.findall(r'\b%s\('%name,nocomment(game)))==count
 # The EXE's functions are declared as they are used
 interface=(DLL/'CvDLLUtilityIFaceBase.h').read_text()
 for decl in ('virtual int getAssignedNetworkID(int iPlayerID) = 0;','virtual int GetLocalNetworkID() = 0;','virtual bool IsPitbossHost() const = 0;','virtual bool isFMPMgrHost() = 0;'): assert decl in interface
 assert '	DllExport int getNetID(PlayerTypes eID) const { return m_aiNetID.get(eID); }' in init_h and '	PlayerTypes getActivePlayer() const { return m_eActivePlayer; }' in init_h
 print('static rules for the host flag, its place, who may ask for it and where it is noted: passed')
def library(d):
 lib=os.environ.get('SQLITE_TEST_LIBRARY')
 if lib: return lib
 # Use exactly the same upstream core source manifest as the Windows build.
 manifest=(DLL/'BuildSQLite/Makefile.sqlite').read_text()
 sources=list(dict.fromkeys(re.findall(r'\$\(SQLITE_OBJ_DIR\)\\([a-zA-Z0-9_]+)\.obj',manifest.split('sqlite_dll:',1)[0])));assert len(sources)==87
 objects=[]
 for name in sources:
  obj=d/(name+'.o');objects.append(str(obj))
  subprocess.run(['gcc','-std=c89','-w','-DSQLITE_CORE','-DSQLITE_THREADSAFE=0','-DSQLITE_ENABLE_DESERIALIZE','-DSQLITE_OMIT_LOAD_EXTENSION',
                  '-DSQLITE_DISABLE_INTRINSIC=1','-DSQLITE_HAVE_C99_MATH_FUNCS=0','-I',str(DLL/'sqlite'),'-c',str(DLL/'sqlite'/(name+'.c')),'-o',str(obj)],check=True)
 lib=str(d/'libsqlite3_3550.a');subprocess.run(['ar','rcs',lib]+objects,check=True);return lib
def main():
 static_checks()
 with tempfile.TemporaryDirectory(prefix='advciv-sqlmulti-') as td:
  d=pathlib.Path(td)
  names=['SQLiteConnection','SQLiteStatement','SQLiteTransaction','CvDatabaseManager','CvSQLCommand','CvSQLStructs']
  for n in names:
   for ext in ['h','cpp']: shutil.copy(DLL/(n+'.'+ext),d)
  for n in ['CvDatabaseFwd.h','CvDatabaseSchema.h','CvGameDatabaseSchema.h','CvArchiveDatabaseSchema.h','SQLiteValue.h','CvDatabaseQuery.h','CvSeedData.h','CvSeedSnapshot.h','CvGameNetwork.cpp']: shutil.copy(DLL/n,d)
  (d/'sqlite').mkdir();shutil.copy(DLL/'sqlite/sqlite3.h',d/'sqlite')
  # As in the other drivers: only the Windows path discovery is replaced
  manager=d/'CvDatabaseManager.cpp';s=manager.read_text();s=s[:s.index('static CvString toUTF8(CvWString const& szWide)')]+'''extern CvString testDatabasePath; CvString CvDatabaseManager::getLocationForFile(CvString& szFailure, bool) { szFailure = (testDatabasePath.empty() ? "test: no path" : ""); return testDatabasePath; }\n''';manager.write_text(s)
  stub,game,control=stubs()
  (d/'CvGameCoreDLL.h').write_text(stub);(d/'CvGame.h').write_text(game);(d/'CvMessageControl.h').write_text(control);(d/'test.cpp').write_text(TEST)
  (d/'init_core.cpp').write_text('#include "CvGameCoreDLL.h"\n#line 1 "CvInitCore.cpp (cut)"\n'+function((DLL/'CvInitCore.cpp').read_text(),'CvInitCore::LocalHostStatus CvInitCore::noteLocalHost()\n'))
  cpp=['g++','-std=c++03','-pedantic-errors','-Wall','-Wextra','-Wno-unknown-pragmas','-Wno-long-long','-g','-I',str(d)]
  if os.environ.get('SQLITE_TEST_SANITIZE'): cpp[1:1]=['-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer']
  # The new file of the DLL without any warning: the Windows build treats warnings as errors
  subprocess.run(cpp+['-Werror','-c',str(d/'CvGameNetwork.cpp'),'-o',str(d/'network.o')],check=True)
  subprocess.run(cpp+['-Wno-misleading-indentation']+[str(d/(n+'.cpp')) for n in names]+[str(d/'network.o'),str(d/'init_core.cpp'),str(d/'test.cpp'),library(d),'-ldl','-lpthread','-o',str(d/'test')],check=True)
  subprocess.run([str(d/'test')],check=True,cwd=d)
main()
