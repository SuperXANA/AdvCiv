#!/usr/bin/env python3
"""C++03 host test of Loop Memory in network games: two PCs in one process.

XANA: 01-02-2027 (Claude)

Compiles CvGameCoreDLL/CvGameNetwork.cpp as it is, CvInitCore::noteLocalHost,
the net message of a command and its sender, and the block of CvGame.cpp that
registers a game, cut out of their files, against the Civ stubs of
tests/test_sqlite_net_command.py. Each simulated PC ("Machine") has a game, an
init core, an EXE, a database, an XML, a language, a clock and a log of its
own, and the code under test runs on one of them at a time. The stand-in for
the network ("Net") turns a message into bytes, keeps it for as many updates
as the test says and then has every PC execute it, in the same order.

What it covers:
- who the host is: every answer of the EXE, what an earlier game has left, a
  PC whose IDs are known late, never, or contradict each other, and the trap
  that player 0 has the network ID 0 on every PC;
- the lines "net probe" in sqlite.log;
- the record of a network game: one game ID and the host's labels on every PC,
  whoever is the host and however long the messages take; two PCs that take
  themselves for the host; senders, moments and values that are refused; a PC
  without a database; a savegame from in between; a map that is made anew;
- the history of past games: two PCs with archive files of their own end up
  with the host's history, byte for byte and at the same update, and nobody
  else's file is looked for; a host without past games; a history of many
  parts; what is too large; parts that are lost, repeated, out of order,
  damaged, from somebody else or of another game;
- the receipts: one from every PC, what the log says of each, and that a
  history, a seed or a record that differs on one PC shows;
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
#include "SQLiteConnection.h"
#include "SQLiteStatement.h"
#undef private
#include "CvDatabaseFwd.h"
#include "CvGame.h"
#include "CvSQLCommand.h"
#include "CvMessageData.h"
#include "CvMessageControl.h"
#include "CvSeedSnapshot.h"
#include <cassert>
#include <iostream>
#include <fstream>
#include <sys/time.h>
// --- The PCs ---------------------------------------------------------------
TestGlobals GC;CvString testDatabasePath;unsigned long g_ulTestThread=1;int g_iFailedAsserts=0;
// What the game itself is made of is the same on every PC (the EXE and the DLL keep it so): the players and the teams
std::vector<CvPlayer> g_testPlayers;CvTeam g_testTeams[MAX_TEAMS];
// What a PC has to itself: its XML, its language, its clock, its past games, its database
struct Machine { CvGame game;CvInitCore init;FakeDLL dll;CvDatabaseManager db;TestDefines xml;TestUWAI uwai;std::map<std::string,std::string> texts;
 int language,lookups;FILETIME clock;CvString archive;
 // What the AI of this PC did with the history: when it worked its attitudes out anew, and with how many pairs
 std::vector<std::string> attitudes;
 Machine():language(0),lookups(0),archive("no such file.sqlite") { clock.dwLowDateTime=1;clock.dwHighDateTime=2;game.resetNetworkGame(); }
 ~Machine(); private: Machine(Machine const&);void operator=(Machine const&); };
CvDatabaseManager* g_pDatabase=NULL;CvInitCore* g_pInitCore=NULL;FakeDLL* gDLL=NULL;static CvGame* g_pGame=NULL;TestDefines* g_pDefines=NULL;TestUWAI* g_pUWAI=NULL;int* g_pLookups=NULL;
static Machine* g_pMachine=NULL;
CvGame& TestGlobals::getGame()const { return *g_pGame; }
// The code under test runs on this PC from here on
static void on(Machine& m) { g_pMachine=&m;g_pDatabase=&m.db;g_pInitCore=&m.init;gDLL=&m.dll;g_pGame=&m.game;g_pDefines=&m.xml;g_pUWAI=&m.uwai;g_pLookups=&m.lookups;testDatabasePath=m.archive; }
// (A database closes on its own PC: the manager logs, and asks for the type of the game)
Machine::~Machine() { on(*this);bool const bClosed=db.uninit();assert(bClosed);(void)bClosed; }
void GetSystemTimeAsFileTime(FILETIME* pTime) { *pTime=g_pMachine->clock; }
// (What the game does with a history that it has got: in CvGame.cpp, outside of the block that is compiled here)
static std::string num(int n) { std::ostringstream o;o<<n;return o.str(); }
// The one whole line of a PC's log that begins with this event
static std::string line(Machine const& m,std::string const& szStart) { std::string r;int n=0;for(size_t i=0;i<m.dll.m_log.size();i++) if(m.dll.m_log[i].find("sqlite.log: "+szStart)==0) { r=m.dll.m_log[i];n++; } assert(n==1);return r; }
void CvGame::refreshLoopAttitudes() { g_pMachine->attitudes.push_back("slice "+num(m_iSlice)+": "+num(static_cast<int>(getLoopHistory().pairs.size()))+" pairs, "+getLoopHistoryState()); }
void CvGame::traceLoopMemory(char const* szPhase,TeamTypes,TeamTypes) const { g_pMachine->attitudes.push_back(std::string("trace ")+szPhase); }
static void xmlText(Machine& m,char const* szName,char const* szValue) { std::string& s=m.texts[szName];s=szValue;FVariable v;v.m_eType=FVARTYPE_STRING;v.m_iValue=0;v.m_szValue=const_cast<char*>(s.c_str());m.xml.m_variables[szName]=v; }
static void xmlInt(Machine& m,char const* szName,int iValue) { FVariable v;v.m_eType=FVARTYPE_INT;v.m_iValue=iValue;v.m_szValue=NULL;m.xml.m_variables[szName]=v; }
static PlayerTypes P(int i) { return static_cast<PlayerTypes>(i); }
typedef std::vector<std::string> Lines;
// The XML keys of the leaders and civilizations, and what they are called, which is a matter of the PC's language
static char const* const LEADERS[]={"LEADER_A","LEADER_B","LEADER_C","LEADER_D","LEADER_E"};
static char const* const CIVS[]={"CIVILIZATION_A","CIVILIZATION_B","CIVILIZATION_C","CIVILIZATION_D","CIVILIZATION_E"};
static wchar_t const* const NAMES[2][5]={{L"Ann",L"Bob",L"Cid",L"Dee",L"Eve"},{L"Anna",L"Robert",L"Cidre",L"Dora",L"Eva"}};
TestInfo TestGlobals::getInfo(LeaderHeadTypes e)const { assert(e>=0&&e<5);TestInfo i;i.m_szType=LEADERS[e];i.m_szName=NAMES[g_pMachine->language][e];return i; }
TestCivInfo TestGlobals::getInfo(CivilizationTypes e)const { assert(e>=0&&e<5);TestCivInfo i;i.m_szType=CIVS[e];i.m_szName=i.m_szShortName=NAMES[g_pMachine->language][e];return i; }
int TestGlobals::getNumLeaderHeadInfos()const { return 5; }
int TestGlobals::getNumCivilizationInfos()const { return 5; }
static TestInfo key(char const* szType) { TestInfo i;i.m_szType=szType;return i; }
TestInfo TestGlobals::getInfo(HandicapTypes)const { return key("HANDICAP_NOBLE"); } TestInfo TestGlobals::getInfo(WorldSizeTypes)const { return key("WORLDSIZE_DUEL"); }
TestInfo TestGlobals::getInfo(ClimateTypes)const { return key("CLIMATE_ARID"); } TestInfo TestGlobals::getInfo(SeaLevelTypes)const { return key("SEALEVEL_LOW"); }
TestInfo TestGlobals::getInfo(EraTypes)const { return key("ERA_ANCIENT"); } TestInfo TestGlobals::getInfo(GameSpeedTypes)const { return key("GAMESPEED_QUICK"); }
TestInfo TestGlobals::getInfo(CalendarTypes)const { return key("CALENDAR_DEFAULT"); } TestInfo TestGlobals::getInfo(VictoryTypes)const { return key("VICTORY_TIME"); }
TestInfo TestGlobals::getInfo(GameOptionTypes)const { return key("GAMEOPTION_NO_EVENTS"); } int TestGlobals::getNumVictoryInfos()const { return 1; }
// The events that a PC has logged, each without what every line of the log says after it
static Lines said(Machine const& m,char const* szStart="")
{ Lines r;for(size_t i=0;i<m.dll.m_log.size();i++) { std::string const& s=m.dll.m_log[i];assert(s.find("sqlite.log: ")==0);
   size_t const end=s.find(": thread ");assert(end!=std::string::npos);std::string const event=s.substr(12,end-12);if(event.find(szStart)==0) r.push_back(event); } return r; }

// --- The network -----------------------------------------------------------
CvMessageControl& CvMessageControl::getInstance() { static CvMessageControl c;return c; }
// (CvMessageData::createMessage: the DLL's own cases for these messages; see the driver)
struct Packet { GameMessageTypes eType;std::string szBytes;int iWait; };
/* The PCs of a game and the messages between them. update() is one update slice of the game: every PC has its update, and the
   messages that are due are executed on every PC, in the order in which they were sent. The real EXE decides how long a message
   takes and whether it comes before or after the update; here the test does. (A delay below 0: inside of the call that sends it.) */
struct Net { std::vector<Machine*> pcs;std::vector<Packet> wire;int iDelay;bool bExecuteFirst,bLose;int iSent,iReceipts;   // (iSent: without the receipts)
 Net():iDelay(1),bExecuteFirst(false),bLose(false),iSent(0),iReceipts(0) {}
 void execute(Packet const& k)
 { for(size_t i=0;i<pcs.size();i++) { on(*pcs[i]);CvMessageData* p=CvMessageData::createMessage(k.eType);assert(p!=NULL);FDataStreamBase in(k.szBytes);p->SetFromBuffer(&in);
    assert(in.left()==0&&in.m_iOverruns==0);char szDebug[256];p->Debug(szDebug);assert(std::strlen(szDebug)<100);p->Execute();delete p; } }
 void deliver() { size_t n=0;for(;n<wire.size()&&wire[n].iWait<=0;n++) {} std::vector<Packet> const due(wire.begin(),wire.begin()+static_cast<std::ptrdiff_t>(n));
    wire.erase(wire.begin(),wire.begin()+static_cast<std::ptrdiff_t>(n));for(size_t i=0;i<due.size();i++) execute(due[i]);for(size_t i=0;i<wire.size();i++) wire[i].iWait--; }
 void update() { if(bExecuteFirst) deliver();for(size_t i=0;i<pcs.size();i++) { on(*pcs[i]);pcs[i]->game.updateNetworkGame();pcs[i]->game.m_iSlice++; } if(!bExecuteFirst) deliver(); }
 void updates(int n) { while(n-->0) update(); }
 void turn() { for(size_t i=0;i<pcs.size();i++) pcs[i]->game.m_iTurn++; } };
static Net* g_pNet=NULL;
// The sender's PC: bytes out. The object is the EXE's from then on. Nobody, the sender neither, has the message yet.
void FakeDLL::sendMessageData(CvMessageData* pData)
{ assert(g_pNet!=NULL);FDataStreamBase out;pData->PutInBuffer(&out);FDataStreamBase again;pData->PutInBuffer(&again);assert(out.bytes()==again.bytes());
  assert(out.bytes().size()<=4000);Packet k;k.eType=pData->getType();k.szBytes=out.bytes();k.iWait=g_pNet->iDelay;delete pData;(k.eType==GAMEMESSAGE_LOOP_RECEIPT?g_pNet->iReceipts:g_pNet->iSent)++;if(g_pNet->iDelay<0) { Machine& me=*g_pMachine;g_pNet->execute(k);on(me); } else if(!g_pNet->bLose) g_pNet->wire.push_back(k); }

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
// (The games here have their history, and their receipt is out: there is nothing that a PC would have to send)
static void update(Machine& m) { on(m);m.game.m_bReceiptSent=true;m.game.m_szLoopHistoryState="OFF";m.game.updateNetworkGame();m.game.m_iSlice++; }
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
// --- The record of a network game ------------------------------------------
static std::string ask(Machine& m,char const* szSQL)
{ on(m);if(m.db.m_sqlite==NULL) return "no database";sqlite3_stmt* s=NULL;int rc=sqlite3_prepare_v2(m.db.m_sqlite->m_database,szSQL,-1,&s,NULL);if(rc!=SQLITE_OK) std::cerr<<szSQL<<": "<<sqlite3_errmsg(m.db.m_sqlite->m_database)<<"\n";assert(rc==SQLITE_OK);std::string r;
  while((rc=sqlite3_step(s))==SQLITE_ROW) { unsigned char const* t=sqlite3_column_text(s,0);if(!r.empty()) r+=";";r+=(t==NULL?"-":reinterpret_cast<char const*>(t)); } assert(rc==SQLITE_DONE);sqlite3_finalize(s);return r; }
static char const* const GAME="SELECT szGameID || ' ' || szRulesetKey || ' ' || iStartTurn FROM Game;";
static char const* const WHO="SELECT iPlayerID || ':' || szLeaderKey || ':' || szCivKey || ':' || bHumanAtJoin || ':' || iTurnJoined FROM Participant ORDER BY iParticipantID;";
static char const* const LABELS="SELECT ifnull(szSeries, '-') || '|' || ifnull(szSeason, '-') || '|' || bUWAI || '|' || iMajorCivsAtStart FROM GameSettings;";
static char const* const NAMED="SELECT szLeaderName FROM ParticipantName ORDER BY iParticipantID;";
static char const* const MET="SELECT iParticipantID || '-' || iOtherParticipantID || ':' || iTurn || ':' || bInheritedWar FROM Contact ORDER BY 1;";
// Two people on two PCs, and two AI civs: the person at slot 0 plays at the host. Teams 0 and 2 have met during the setup and are at war.
static void players()
{ g_testPlayers.clear();g_testPlayers.push_back(CvPlayer(0,0,0,true,true,false));g_testPlayers.push_back(CvPlayer(1,1,1,true,true,false));
  g_testPlayers.push_back(CvPlayer(2,2,2,true,false,false));g_testPlayers.push_back(CvPlayer(3,3,3,true,false,false));
  for(int i=0;i<MAX_TEAMS;i++) { g_testTeams[i]=CvTeam();if(i<4) { g_testTeams[i].m_bAlive=true;g_testTeams[i].m_eLeader=P(i); } }
  g_testTeams[0].m_aiHasMetTurn[2]=g_testTeams[2].m_aiHasMetTurn[0]=3;g_testTeams[0].m_abAtWar[2]=g_testTeams[2].m_abAtWar[0]=true; }
// A PC as CvGame::init and the setup leave it: its own ID and player, a database, and the end of the setup
static int g_iLater=0;   // (added to the clock of every PC)
static void setUp(Machine& m,int iLocal,int iActive,GameType eType=GAME_MP_NEW)
{ seat(m,eType,iLocal,iActive,iLocal,iLocal);m.clock.dwLowDateTime=static_cast<unsigned>(100+iLocal+g_iLater);m.clock.dwHighDateTime=7;m.game.m_iStartTurn=m.game.m_iTurn=3;on(m);
  m.init.noteLocalHost();bool const ok=m.db.init();assert(ok==(CvDatabaseManager::isGameModeSupported()));(void)ok;m.game.registerInDatabase(); }
struct Two { Net net;Machine a,b;
 explicit Two(GameType eType=GAME_MP_NEW) { players();g_pNet=&net;net.pcs.push_back(&a);net.pcs.push_back(&b);
  xmlText(a,"SQL_ARCHIVE_SERIES","League of A");xmlText(a,"SQL_ARCHIVE_SEASON","Season 3");xmlText(b,"SQL_ARCHIVE_SERIES","Cup of B");xmlText(b,"SQL_ARCHIVE_SEASON","NONE");
  setUp(a,0,0,eType);setUp(b,1,1,eType); } };
static std::string idOf(int iLow) { return SQLGameData::makeGameID(7u,static_cast<unsigned>(iLow),11u,22u); }
static size_t countOf(Machine const& m,char const* szStart) { return said(m,szStart).size(); }
static void sameRecord(Two& t,std::string const& szID)
{ Machine* pcs[]={&t.a,&t.b};
  for(int i=0;i<2;i++) { assert(ask(*pcs[i],GAME)==szID+" " SQL_RULESET_KEY " 3");assert(ask(*pcs[i],WHO)=="0:LEADER_A:CIVILIZATION_A:1:3;1:LEADER_B:CIVILIZATION_B:1:3;2:LEADER_C:CIVILIZATION_C:0:3;3:LEADER_D:CIVILIZATION_D:0:3");
   assert(ask(*pcs[i],MET)=="0-2:3:1"&&ask(*pcs[i],"PRAGMA integrity_check;")=="ok"); } }
static void registration()
{
 { // An EXE that executes a message inside of the call that sends it
   Two t;t.net.iDelay=-1;t.net.updates(30);sameRecord(t,idOf(100));assert(t.net.iSent==3&&t.net.iReceipts==2&&t.a.game.m_iHostWait==-1&&ask(t.b,LABELS)=="League of A|Season 3|1|4"); }
 // Two PCs with different clocks and labels, messages that take 0 to 5 updates, and that come before or after the update
 for(int delay=0;delay<6;delay++) for(int first=0;first<2;first++)
 { Two t;t.net.iDelay=delay;t.net.bExecuteFirst=(first==1);
   // The end of the setup registers nothing: no ID of a PC's own, no labels of its own
   assert(said(t.a).back()=="not registered yet: the host of the network game does that"&&said(t.b).back()==said(t.a).back());
   assert(ask(t.a,GAME).empty()&&ask(t.b,GAME).empty());
   t.net.updates(4);assert(t.net.iSent==0);   // not in the first four updates
   t.net.updates(40);assert(t.net.iSent==3&&t.net.iReceipts==2&&t.net.wire.empty());   // (the registration, the labels, and a history that says that there is no file)
   sameRecord(t,idOf(100));assert(ask(t.a,LABELS)=="League of A|Season 3|1|4"&&ask(t.b,LABELS)=="League of A|Season 3|1|4");
   // The databases are the same, to the byte of a command: the language is the same here
   assert(t.a.db.getNumCommandsExecuted()==t.b.db.getNumCommandsExecuted()&&t.a.db.getCommandDigest()==t.b.db.getCommandDigest());
   assert(countOf(t.a,("game registered: "+idOf(100)+", by the host (player 0)").c_str())==1&&countOf(t.b,("game registered: "+idOf(100)+", by the host (player 0)").c_str())==1);
   assert(countOf(t.a,"labels of the host: series 11 bytes, season 8 bytes")==1&&countOf(t.b,"labels of the host: series 11 bytes, season 8 bytes")==1);
   assert(countOf(t.a,"net message: step 1 of the host goes out, slice 4")==1&&countOf(t.b,"net message: step")==0);
   assert(t.a.game.m_iHostWait==-1&&t.b.game.m_iHostSent==0&&t.a.lookups==1&&t.b.lookups==0&&g_iFailedAsserts==0);
   t.net.updates(300);assert(t.net.iSent==3&&t.net.iReceipts==2); }
 { // Another language on one PC: the names differ, and with them the digest, and nothing else does
   Two t;t.b.language=1;t.net.updates(20);sameRecord(t,idOf(100));assert(ask(t.a,NAMED)=="Ann;Bob;Cid;Dee"&&ask(t.b,NAMED)=="Anna;Robert;Cidre;Dora");
   assert(t.a.db.getNumCommandsExecuted()==t.b.db.getNumCommandsExecuted()&&t.a.db.getCommandDigest()!=t.b.db.getCommandDigest()&&ask(t.b,LABELS)==ask(t.a,LABELS)); }
 { // The host is the PC with the ID 0, whichever player it has; here the person at slot 1 opened the game
   players();Net net;g_pNet=&net;Machine a,b;net.pcs.push_back(&a);net.pcs.push_back(&b);setUp(a,1,0);setUp(b,0,1);xmlText(b,"SQL_ARCHIVE_SERIES","B");net.updates(20);
   assert(ask(a,GAME)==idOf(100)+" " SQL_RULESET_KEY " 3"&&ask(b,GAME)==ask(a,GAME)&&ask(a,LABELS)=="B|-|1|4"&&ask(b,LABELS)=="B|-|1|4");
   assert(a.game.m_eNetHost==P(1)&&countOf(a,"net message: step")==0&&countOf(b,"net message: step")==3); }
 { // Three PCs
   Two t;Machine c;setUp(c,2,2);g_testPlayers[2].m_bHuman=true;t.net.pcs.push_back(&c);t.net.updates(20);assert(t.net.iSent==3&&ask(c,GAME)==ask(t.a,GAME)&&ask(c,LABELS)==ask(t.a,LABELS)&&ask(c,WHO)==ask(t.b,WHO)); }
 { // No labels in the host's XML (NONE, or no entry): none in the game, whatever the other PC's XML says. Letters that are not ASCII.
   Two t;xmlText(t.a,"SQL_ARCHIVE_SERIES","NONE");t.a.xml.m_variables.erase("SQL_ARCHIVE_SEASON");t.net.updates(20);assert(ask(t.a,LABELS)=="-|-|1|4"&&ask(t.b,LABELS)=="-|-|1|4");
   Two u;xmlText(u.a,"SQL_ARCHIVE_SERIES","Caf\xE9");xmlText(u.a,"SQL_ARCHIVE_SEASON",std::string(200,'s').c_str());u.net.updates(20);
   assert(ask(u.a,LABELS)=="Caf?|"+std::string(127,'s')+"|1|4"&&ask(u.b,LABELS)==ask(u.a,LABELS)&&u.a.game.m_iHostWait==-1&&countOf(u.a,"network game: the host sends no more")==0); }
 { // AI Auto Play has the host's seat: it is still a person's
   Two t;g_testPlayers[0].m_bHuman=false;g_testPlayers[0].m_bHumanDisabled=true;t.net.updates(20);assert(ask(t.b,GAME)==idOf(100)+" " SQL_RULESET_KEY " 3"); }
 { // A scenario, and a PC that knows only later that it is the host
   Two t(GAME_MP_SCENARIO);assert(t.net.iSent==0);t.net.updates(20);sameRecord(t,idOf(100));
   Two u;u.a.init.m_bLocalHost=false;seat(u.a,GAME_MP_NEW,0,0,-1,-1);u.net.updates(10);assert(u.net.iSent==0);seat(u.a,GAME_MP_NEW,0,0,0,0);u.net.updates(10);sameRecord(u,idOf(100)); }
 std::cout<<"the record of a network game: one ID, the host's labels, two and three PCs, either one as the host, delays, languages, Auto Play, a scenario: passed\n";
}
static std::string registerBytes(int iSender,char const* szID,char const* szRules,int iStart)
{ CvSQLCommand c(SQLCOMMAND_GAME_REGISTER);c.addText(szID).addText(szRules).addInt(iStart);FDataStreamBase s;s.Write(iSender);c.write(&s);return s.bytes(); }
static std::string labelBytes(int iSender,char const* szSeries,char const* szSeason,int iUWAI)
{ CvSQLCommand c(SQLCOMMAND_SETTINGS_SET_LABELS);c.addText(szSeries).addText(szSeason).addInt(iUWAI);FDataStreamBase s;s.Write(iSender);c.write(&s);return s.bytes(); }
static Packet sql(std::string const& szBytes) { Packet k;k.eType=GAMEMESSAGE_SQL_COMMAND;k.szBytes=szBytes;k.iWait=0;return k; }
static char const* const GOOD_ID="00112233445566ff";
static bool bothSaid(Two& t,char const* sz) { return countOf(t.a,sz)==1&&countOf(t.b,sz)==1; }
static void refusals()
{
 { // Two PCs that take themselves for the host: the first message decides, on both, and the other PC gives up
   for(int delay=0;delay<4;delay++)
   { Two t;t.net.iDelay=delay;setUp(t.b,0,1);t.b.clock.dwLowDateTime=555;assert(t.b.init.isLocalHost());t.net.updates(40);
     sameRecord(t,idOf(100));assert(ask(t.a,LABELS)=="League of A|Season 3|1|4"&&ask(t.b,LABELS)==ask(t.a,LABELS)&&t.a.game.m_eNetHost==P(0)&&t.b.game.m_eNetHost==P(0));
     assert(countOf(t.b,"network game: the host sends no more: another player acts as the host")==1&&t.a.db.getCommandDigest()==t.b.db.getCommandDigest());
     assert(t.net.iSent==4); } }
 { // Senders and moments that do not count. Nothing changes on any PC, and the record comes with the real host's message.
   struct Case { int iSender;char const* szWhy; };
   Case const cases[]={{2,"the sender is not a person"},{18,"the sender is not a person"}};
   for(size_t i=0;i<2;i++)
   { Two t;if(cases[i].iSender==18) g_testPlayers.push_back(CvPlayer(18,0,0,true,true,false));t.net.execute(sql(registerBytes(cases[i].iSender,GOOD_ID,SQL_RULESET_KEY,3)));t.net.execute(sql(labelBytes(cases[i].iSender,"X","Y",1)));
     assert(bothSaid(t,("net message: registration from player "+num(cases[i].iSender)+", slice 0, ignored: "+cases[i].szWhy).c_str())&&bothSaid(t,("net message: labels from player "+num(cases[i].iSender)+", slice 0, ignored: "+cases[i].szWhy).c_str()));
     assert(ask(t.a,GAME).empty()&&ask(t.b,GAME).empty()&&!t.a.game.m_bNetRegistered&&t.a.game.m_eNetHost==NO_PLAYER);if(cases[i].iSender==18) g_testPlayers.pop_back();
     t.net.updates(20);sameRecord(t,idOf(100)); }
   Two t;t.net.updates(20);unsigned const uiDigest=t.b.db.getCommandDigest();int const iCommands=t.b.db.getNumCommandsExecuted();
   // (A second time from the host himself, and from somebody else)
   t.net.execute(sql(registerBytes(0,GOOD_ID,SQL_RULESET_KEY,3)));t.net.execute(sql(labelBytes(0,"X","Y",1)));t.net.execute(sql(registerBytes(1,GOOD_ID,SQL_RULESET_KEY,3)));t.net.execute(sql(labelBytes(1,"X","Y",1)));
   assert(bothSaid(t,"net message: registration from player 0, slice 20, ignored: the game has its history")&&bothSaid(t,"net message: labels from player 0, slice 20, ignored: the game has its history")&&bothSaid(t,"net message: registration from player 1, slice 20, ignored: another player is the host")&&bothSaid(t,"net message: labels from player 1, slice 20, ignored: another player is the host"));
   sameRecord(t,idOf(100));assert(ask(t.b,LABELS)=="League of A|Season 3|1|4"&&t.b.db.getCommandDigest()==uiDigest&&t.b.db.getNumCommandsExecuted()==iCommands);
   { Two u;u.net.updates(6);assert(u.a.game.m_bNetRegistered&&u.a.game.m_szLoopHistoryState.empty());u.net.execute(sql(registerBytes(0,GOOD_ID,SQL_RULESET_KEY,3)));assert(bothSaid(u,"registration ignored: the second one"));
     u.net.updates(2);assert(u.a.game.m_bNetLabelled&&u.a.game.m_szLoopHistoryState.empty());u.net.execute(sql(labelBytes(0,"X","Y",1)));assert(bothSaid(u,"labels ignored: the second ones"));u.net.updates(20);sameRecord(u,idOf(100));assert(ask(u.b,LABELS)=="League of A|Season 3|1|4"); }
   // After the first turn, in a game that has ended, in one that has its history, before the end of the setup, in another kind of game
   for(int k=0;k<5;k++)
   { Two u;Machine* pcs[]={&u.a,&u.b};char const* why[]={"the first turn is over","the game is not running","the game has its history","the game is not set up yet","this is no network game"};
     for(int i=0;i<2;i++) { CvGame& g=pcs[i]->game;if(k==0) g.m_iTurn=4;if(k==1) g.m_eGameState=GAMESTATE_EXTENDED;if(k==2) g.m_szLoopHistoryState="OFF";if(k==3) g.m_bFinalInitialized=false;if(k==4) pcs[i]->init.m_eType=GAME_SP_NEW; }
     u.net.execute(sql(registerBytes(0,GOOD_ID,SQL_RULESET_KEY,3)));u.net.execute(sql(labelBytes(0,"X","Y",1)));
     assert(bothSaid(u,(std::string("net message: registration from player 0, slice 0, ignored: ")+why[k]).c_str())&&bothSaid(u,(std::string("net message: labels from player 0, slice 0, ignored: ")+why[k]).c_str()));
     assert(ask(u.a,GAME).empty()&&ask(u.b,GAME).empty()&&!u.a.game.m_bNetRegistered&&!u.b.game.m_bNetLabelled);
     u.net.updates(k==3?50:20);assert(u.net.iSent==0&&ask(u.a,GAME).empty());
     if(k<2) assert(countOf(u.a,(std::string("network game: the host sends no more: ")+why[k]).c_str())==1);
     else assert(countOf(u.a,"network game: the host sends no more")==0); } }
 { // Labels come before the registration: there is no row to write them to. They are not asked for again.
   Two t;t.net.execute(sql(labelBytes(0,"X","Y",1)));assert(bothSaid(t,"no labels: the game has no settings on record on this PC"));t.net.updates(20);assert(ask(t.a,LABELS)=="-|-|1|4"&&ask(t.b,LABELS)=="-|-|1|4");sameRecord(t,idOf(100)); }
 { // A host with another DLL, a game that is out of step, an ID that is none: every PC gives its database up, and the game goes on
   struct Case { char const* szID;char const* szRules;int iStart;char const* szWhy; };
   Case const cases[]={{GOOD_ID,"AdvCiv.types.0",3,"another ruleset"},{GOOD_ID,SQL_RULESET_KEY,4,"another start turn"},{"00112233445566FF",SQL_RULESET_KEY,3,"no game ID"},{"00112233445566f",SQL_RULESET_KEY,3,"no game ID"},{"00112233445566ffa",SQL_RULESET_KEY,3,"no game ID"},{"",SQL_RULESET_KEY,3,"no game ID"},{"0011223344556 ff",SQL_RULESET_KEY,3,"no game ID"},{"00112233445566fg",SQL_RULESET_KEY,3,"no game ID"},{"/0112233445566ff",SQL_RULESET_KEY,3,"no game ID"},{"00112233:45566ff",SQL_RULESET_KEY,3,"no game ID"},{"`0112233445566ff",SQL_RULESET_KEY,3,"no game ID"}};
   for(size_t i=0;i<sizeof(cases)/sizeof(cases[0]);i++)
   { Two t;t.net.execute(sql(registerBytes(0,cases[i].szID,cases[i].szRules,cases[i].iStart)));
     assert(bothSaid(t,(std::string("no database: the host's registration is refused (")+cases[i].szWhy+")").c_str())&&t.a.db.m_sqlite==NULL&&t.b.db.m_sqlite==NULL&&t.a.db.isStatusPending());
     t.net.updates(20);assert(t.a.game.m_bNetRegistered&&t.b.game.m_bNetLabelled&&t.net.iSent==2&&g_iFailedAsserts==0); } }
 { // One PC has no database: it goes along without a record, and the other PC has its own
   for(int k=0;k<2;k++) { Two t;Machine& without=(k==0?t.b:t.a);Machine& with=(k==0?t.a:t.b);on(without);bool const ok=without.db.uninit();assert(ok);(void)ok;t.net.updates(20);
     assert(ask(with,GAME)==idOf(100)+" " SQL_RULESET_KEY " 3"&&ask(with,LABELS)=="League of A|Season 3|1|4"&&without.db.m_sqlite==NULL);
     assert(countOf(without,"not registered: no database on this PC")==1&&countOf(without,"no labels: the game has no settings on record on this PC")==1&&t.a.game.m_bNetLabelled&&t.b.game.m_bNetLabelled&&t.a.game.m_iHostWait==-1&&g_iFailedAsserts==0); } }
 { // The message comes on another thread than the one that opened the database: SQLite is left alone
   Two t;g_ulTestThread=2;t.net.execute(sql(registerBytes(0,GOOD_ID,SQL_RULESET_KEY,3)));g_ulTestThread=1;assert(bothSaid(t,"not registered: wrong thread")&&ask(t.a,GAME).empty());
   // (and the host, whose game has no row then, does not look for its file: nobody gets a history)
   t.net.updates(20);assert(t.a.game.m_szLoopHistoryState=="REFUSED"&&t.b.game.m_szLoopHistoryState=="REFUSED"&&t.a.lookups==0); }
 { // The row cannot be written on one PC: that one gives up its database
   Two t;on(t.b);bool const ok=t.b.db.exec("CREATE TRIGGER NoGame BEFORE INSERT ON Game BEGIN SELECT RAISE(ABORT, 'refused'); END;");assert(ok);(void)ok;t.net.updates(20);
   assert(countOf(t.b,"no database: the host's registration is refused (the row could not be written)")==1&&t.b.db.m_sqlite==NULL&&ask(t.a,GAME)==idOf(100)+" " SQL_RULESET_KEY " 3");
   // (with SQLite's reason; and on the other PC the registration is news, as in single player)
   assert(line(t.b,"no database: the host's registration is refused").find(", SQLite error 1811\n")!=std::string::npos&&t.a.db.m_bStatusPending&&!t.a.db.m_bStatusProblem&&t.b.db.m_bStatusProblem); }
 { // A participant cannot be recorded on one PC: that one gives up its database, and does not say that the game is registered
   Two t;on(t.b);bool const ok=t.b.db.exec("CREATE TRIGGER NoOne BEFORE INSERT ON Participant WHEN new.iParticipantID = 2 BEGIN SELECT RAISE(ABORT, 'refused'); END;");assert(ok);(void)ok;t.net.updates(20);
   assert(g_iFailedAsserts==1&&t.b.db.m_sqlite==NULL&&countOf(t.b,"given up: a participant's row could not be written")==1&&countOf(t.b,"game registered: ")==0&&countOf(t.a,"game registered: ")==1&&t.b.game.m_szLoopHistoryState=="NO_FILE");g_iFailedAsserts=0; }
 { // The labels cannot be written on one PC, or come on another thread there: said, and nothing else
   Two t;on(t.b);bool const ok=t.b.db.exec("CREATE TRIGGER NoLabel BEFORE UPDATE OF szSeries ON GameSettings WHEN new.szSeries IS NOT NULL BEGIN SELECT RAISE(ABORT, 'refused'); END;");assert(ok);(void)ok;t.net.updates(20);
   assert(countOf(t.b,"no labels: they could not be written")==1&&line(t.b,"no labels: they could not").find(", SQLite error 1811\n")!=std::string::npos&&countOf(t.b,"labels of the host: ")==0&&ask(t.b,LABELS)=="-|-|1|4"&&ask(t.a,LABELS)=="League of A|Season 3|1|4");
   Two u;u.net.updates(6);assert(u.a.game.m_bNetRegistered);g_ulTestThread=2;u.net.execute(sql(labelBytes(0,"X","Y",1)));g_ulTestThread=1;assert(bothSaid(u,"no labels: the game has no settings on record on this PC")&&ask(u.a,LABELS)=="-|-|1|4"); }
 { // The registration comes to PCs whose databases have the game already: their rows stay
   Two t;t.net.execute(sql(registerBytes(0,GOOD_ID,SQL_RULESET_KEY,3)));on(t.a);t.a.game.resetNetworkSetup();on(t.b);t.b.game.resetNetworkSetup();int const iCommands=t.a.db.getNumCommandsExecuted();t.net.execute(sql(registerBytes(0,idOf(1).c_str(),SQL_RULESET_KEY,3)));
   assert(bothSaid(t,"registration ignored: the game has its row")&&ask(t.a,GAME)==std::string(GOOD_ID)+" " SQL_RULESET_KEY " 3"&&t.a.db.getNumCommandsExecuted()==iCommands); }
 { // UWAI plans the wars on one PC and not on the other: said at once, on the PC that differs from the host
   Two t;t.b.uwai.m_bEnabled=false;t.net.updates(20);assert(countOf(t.b,"UWAI is off here and not on the host: the game will go out of sync")==1&&countOf(t.a,"UWAI is")==0);
   Two u;u.a.uwai.m_bEnabled=false;u.net.updates(20);assert(countOf(u.b,"UWAI is on here and not on the host: the game will go out of sync")==1&&countOf(u.a,"UWAI is")==0); }
 { // The network loses what the host sends: said once, after 80 updates, and nothing is sent again
   Two t;t.net.bLose=true;t.net.updates(4+80);assert(countOf(t.a,"net message: step 1 of the host is not back")==0);t.net.update();t.net.updates(300);
   assert(countOf(t.a,"net message: step 1 of the host is not back after 80 updates")==1&&countOf(t.a,"net message: step 1 of the host is not back")==1&&t.net.iSent==1);
   t.net.turn();t.net.updates(5);assert(countOf(t.a,"network game: the host sends no more: the first turn is over")==1&&ask(t.a,GAME).empty()); }
 { // The host has no active player when it would send
   Two t;t.net.updates(4);t.a.game.m_eActive=NO_PLAYER;t.net.update();assert(countOf(t.a,"network game: the host sends no more: a message could not be sent")==1&&t.net.iSent==0); }
 std::cout<<"what does not count: two hosts, other senders, other moments, a second time, another DLL, another start turn, no ID, no database, another thread, a lost message: passed\n";
}
// A PC that loads the savegame that another one has made of its database, as a network game
static void load(Machine& m,Machine& from,int iLocal,int iActive)
{ FDataStreamBase out;on(from);from.db.saveImage(&out);from.game.writeLoopHistory(&out);setUp(m,iLocal,iActive,GAME_MP_LOAD);FDataStreamBase in(out.bytes());on(m);m.db.loadImage(&in);m.game.readLoopHistory(&in,30);assert(in.left()==0&&in.m_iOverruns==0);m.game.m_iSlice=from.game.m_iSlice;m.game.m_iTurn=from.game.m_iTurn; }
static void savegames()
{
 { // The initial autosave, from before the registration: loaded on the first turn, the game gets its record after all
   Two t;t.net.updates(2);Net net;Machine a,b;xmlText(a,"SQL_ARCHIVE_SERIES","Loaded");load(a,t.a,0,0);load(b,t.a,1,1);net.pcs.push_back(&a);net.pcs.push_back(&b);g_pNet=&net;net.updates(20);
   assert(net.iSent==3&&ask(a,GAME)==idOf(100)+" " SQL_RULESET_KEY " 3"&&ask(b,GAME)==ask(a,GAME)&&ask(b,LABELS)=="Loaded|-|1|4"); }
 { // From between the registration and the labels: only the labels and the history are sent
   Two t;t.net.updates(5);assert(t.net.iSent==1);t.net.deliver();std::string const game=ask(t.a,GAME);assert(!game.empty()&&ask(t.a,LABELS)=="-|-|1|4");
   Net net;Machine a,b;xmlText(a,"SQL_ARCHIVE_SERIES","Loaded");load(a,t.a,0,0);load(b,t.a,1,1);net.pcs.push_back(&a);net.pcs.push_back(&b);g_pNet=&net;net.updates(20);
   assert(net.iSent==2&&ask(a,GAME)==game&&ask(b,GAME)==game&&ask(b,LABELS)=="Loaded|-|1|4"&&countOf(a,"registration ignored")==0); }
 { // With its labels, without the history: the same labels go out, whatever the XML says by now
   Two t;t.net.updates(8);assert(t.a.game.m_bNetLabelled&&t.a.game.m_szLoopHistoryState.empty());Net net;Machine a,b;xmlText(a,"SQL_ARCHIVE_SERIES","Loaded");load(a,t.a,0,0);load(b,t.a,1,1);net.pcs.push_back(&a);net.pcs.push_back(&b);g_pNet=&net;net.updates(20);
   assert(net.iSent==2&&ask(b,LABELS)=="League of A|Season 3|1|4"&&ask(a,LABELS)==ask(b,LABELS)&&a.game.m_szLoopHistoryState=="NO_FILE"&&b.game.m_szLoopHistoryState=="NO_FILE"); }
 { // A series and no season on record: the XML of today adds none
   Two t;xmlText(t.a,"SQL_ARCHIVE_SEASON","NONE");t.net.updates(8);assert(t.a.game.m_bNetLabelled&&t.a.game.m_szLoopHistoryState.empty());Net net;Machine a,b;xmlText(a,"SQL_ARCHIVE_SERIES","Loaded");xmlText(a,"SQL_ARCHIVE_SEASON","Today");load(a,t.a,0,0);load(b,t.a,1,1);net.pcs.push_back(&a);net.pcs.push_back(&b);g_pNet=&net;net.updates(20);
   assert(ask(a,LABELS)=="League of A|-|1|4"&&ask(b,LABELS)=="League of A|-|1|4"); }
 { // The host's database is missing after the load: its registration comes to a PC that has the game on record, which stays as it is
   Two t;t.net.updates(5);t.net.deliver();std::string const game=ask(t.a,GAME);Net net;Machine a,b;load(a,t.a,0,0);load(b,t.a,1,1);on(a);bool const ok=a.db.uninit();assert(ok);(void)ok;net.pcs.push_back(&a);net.pcs.push_back(&b);g_pNet=&net;net.updates(20);
   assert(b.db.m_sqlite!=NULL&&ask(b,GAME)==game&&countOf(b,"registration ignored: the game has its row")==1&&a.game.m_szLoopHistoryState=="REFUSED"&&b.game.m_szLoopHistoryState=="REFUSED"); }
 { // With everything: nothing is sent
   Two t;t.net.updates(20);Net net;Machine a,b;load(a,t.a,0,0);load(b,t.a,1,1);net.pcs.push_back(&a);net.pcs.push_back(&b);g_pNet=&net;net.updates(20);assert(net.iSent==0&&a.lookups==0&&b.game.m_szLoopHistoryState=="NO_FILE"); }
 { // From a later turn: nothing is sent
   Two t;t.net.updates(20);t.net.turn();Net net;Machine a,b;load(a,t.a,0,0);load(b,t.a,1,1);net.pcs.push_back(&a);net.pcs.push_back(&b);g_pNet=&net;net.updates(20);assert(net.iSent==0&&ask(a,GAME)==ask(b,GAME)); }
 { // The map is made anew (AUTO_REGEN_MAP, or WorldBuilder): a new record with a new ID
   Two t;t.net.updates(20);Machine* pcs[]={&t.a,&t.b};t.a.clock.dwLowDateTime=101;for(int i=0;i<2;i++) { on(*pcs[i]);bool const ok=pcs[i]->db.reset();assert(ok);(void)ok;pcs[i]->game.resetNetworkSetup();pcs[i]->game.registerInDatabase(); }
   for(int i=0;i<2;i++) { on(*pcs[i]);pcs[i]->game.clearLoopHistory(); }t.net.updates(20);assert(t.net.iSent==6&&t.net.iReceipts==4);sameRecord(t,idOf(101)); }
 { // Pitboss, hotseat and PBEM: nothing of this. Single player: the PC registers the game by itself, as ever, and sends nothing.
   GameType const kinds[]={GAME_MP_NEW,GAME_HOTSEAT_NEW,GAME_PBEM_NEW,GAME_SP_NEW};
   for(int k=0;k<4;k++)
   { players();Net net;g_pNet=&net;Machine a;net.pcs.push_back(&a);a.init.m_bPitboss=(k==0);a.archive="no such folder/file";xmlText(a,"SQL_ARCHIVE_SERIES","Solo");setUp(a,0,0,kinds[k]);net.updates(20);assert(net.iSent==0);
     if(k<3) assert(a.db.m_sqlite==NULL);else assert(ask(a,GAME)==idOf(100)+" " SQL_RULESET_KEY " 3"&&ask(a,LABELS)=="Solo|-|1|4"&&said(a).back()=="game registered"); } }
 std::cout<<"savegames from before the registration, from in between and from later, a map made anew, and the other kinds of game: passed\n";
}
// --- The history of past games ----------------------------------------------
static std::string receipt(Machine const& m,int iFrom) { Lines const l=said(m,("net receipt of player "+num(iFrom)+": ").c_str());assert(l.size()==1);return l[0].substr(l[0].find(": ")+2); }
static std::string hex(unsigned u) { char sz[16];std::sprintf(sz,"%08x",u);return sz; }
// The bytes that a savegame would have of the history of a PC
static std::string historyOf(Machine& m) { on(m);FDataStreamBase out;m.game.writeLoopHistory(&out);return out.bytes(); }
static std::string bytesOf(Seed::Stage const& k,char const* szState) { std::vector<unsigned char> v;bool const ok=Seed::encodeSnapshot(k,szState,v);assert(ok&&SQLSeedData::validate(k)==NULL);(void)ok;return std::string(v.begin(),v.end()); }
// A game of the past in the archive file of a PC: single player, 200 turns, labelled as the PC's XML says; the civ of iVictor takes the last city of iVictim
static void pastGame(char const* szFile,int iClock,int iVictor,int iVictim,char const* szSeries,char const* szSeason)
{ Machine m;m.archive=szFile;xmlText(m,"SQL_ARCHIVE_SERIES",szSeries);xmlText(m,"SQL_ARCHIVE_SEASON",szSeason);xmlInt(m,"SQL_ARCHIVE_SEED_GAMES",0);players();g_testPlayers[1].m_bHuman=false;g_iLater=iClock;setUp(m,0,0,GAME_SP_NEW);g_iLater=0;
  m.game.m_iTurn=50;m.game.recordWar(P(iVictor),P(iVictim),iVictor,iVictim,true,false,false,NO_PLAYER,WARPLAN_TOTAL,MIN_INT,MIN_INT);m.game.m_iTurn=90;
  g_testPlayers[static_cast<size_t>(iVictim)].m_iCities=0;m.game.recordLastCityLoss(P(iVictim),P(iVictor),true);m.game.recordElimination(g_testPlayers[static_cast<size_t>(iVictim)]);g_testPlayers[static_cast<size_t>(iVictim)].m_bAlive=false;
  m.game.m_iTurn=200;m.game.m_eGameState=GAMESTATE_EXTENDED;m.game.recordFinalStandings(NO_PLAYER);m.game.recordEnding(false,"VICTORY_TIME",P(iVictor),1,false,false,false,1);
  if(countOf(m,"game ended: VICTORY, turn 200; archived (game ")!=1) for(size_t i=0;i<m.dll.m_log.size();i++) std::cerr<<m.dll.m_log[i];
  assert(countOf(m,"game ended: VICTORY, turn 200; archived (game ")==1); }
static int g_iPastClock=5000;
static void past(char const* szFile,int iVictor,int iVictim,char const* szSeries="League of A",char const* szSeason="Season 3") { pastGame(szFile,++g_iPastClock,iVictor,iVictim,szSeries,szSeason); }
// "A took the last city of B" as the history has it: who conquered whom, and how often
static std::string conquests(Machine& m)
{ on(m);Seed::Stage const& k=m.game.getLoopHistory();std::string r;for(size_t i=0;i<k.pairs.size();i++) if(k.pairs[i].aiValue[Seed::PAIR_CONQUESTS]>0)
   r+=(r.empty()?"":" ")+k.leaders[static_cast<size_t>(k.pairs[i].iLeader)].szLeaderKey+">"+k.leaders[static_cast<size_t>(k.pairs[i].iOther)].szLeaderKey+":"+num(k.pairs[i].aiValue[Seed::PAIR_CONQUESTS]);return r; }
static char const* const FILE_A="host.sqlite";static char const* const FILE_B="guest.sqlite";
static bool isThere(char const* sz) { std::ifstream f(sz);return f.good(); }
static std::string fileBytes(char const* sz) { std::ifstream f(sz,std::ios::binary);return std::string((std::istreambuf_iterator<char>(f)),std::istreambuf_iterator<char>()); }
static double seconds() { timeval t;gettimeofday(&t,NULL);return static_cast<double>(t.tv_sec)+static_cast<double>(t.tv_usec)/1e6; }
static void histories()
{
 std::remove(FILE_A);std::remove(FILE_B);past(FILE_A,0,1);past(FILE_B,2,3);past(FILE_B,3,2,"Cup of B","NONE");
 std::string const fileA=fileBytes(FILE_A),fileB=fileBytes(FILE_B);assert(!fileA.empty()&&!fileB.empty());
 for(int delay=0;delay<5;delay++) for(int first=0;first<2;first++)
 { // Each PC has past games of its own. What counts is the host's: on both PCs, byte for byte, from the same update on.
   Two t;t.a.archive=FILE_A;t.b.archive=FILE_B;t.net.iDelay=delay;t.net.bExecuteFirst=(first==1);int iAt=-1;
   for(int i=0;i<60;i++)
   { t.net.update();bool const a=!t.a.game.m_szLoopHistoryState.empty();assert(a==!t.b.game.m_szLoopHistoryState.empty());if(a&&iAt<0) iAt=i;
     // (Until then nobody has any of it, the host neither)
     if(!a) { assert(t.a.game.m_kLoopHistory.pairs.empty()&&t.a.game.m_kLoopHistory.leaders.empty()&&t.b.game.m_kLoopHistory.leaders.empty()&&t.a.attitudes.empty()); } }
   assert(iAt>=6&&t.a.game.getLoopHistoryState()=="SEEDED"&&historyOf(t.a)==historyOf(t.b)&&conquests(t.a)=="LEADER_A>LEADER_B:1"&&conquests(t.b)==conquests(t.a));
   assert(t.a.lookups==1&&t.b.lookups==0);   // nobody looks for another file
   // The attitudes of those who have met are worked out anew, at the same update, when the history is there; then the log's lines about it
   assert(t.a.attitudes.size()==2&&t.b.attitudes==t.a.attitudes&&t.a.attitudes[0].find(": "+num(static_cast<int>(t.a.game.m_kLoopHistory.pairs.size()))+" pairs, SEEDED")!=std::string::npos&&t.a.attitudes[1]=="trace network");
   assert(t.a.uwai.m_iCleared==1&&t.b.uwai.m_iCleared==1);
   assert(countOf(t.a,"network game: history SEEDED, ")==1&&said(t.a,"network game: history ")==said(t.b,"network game: history ")&&t.net.iSent==3);
   assert(t.a.game.m_aHostHistory.empty()&&t.a.game.m_aNetHistory.empty()&&t.b.game.m_aNetHistory.empty()&&t.a.game.m_iHostWait==-1);
   // It is not in the database, and the archive files are as they were
   assert(ask(t.a,"SELECT count(*) FROM SeedInfo;")=="0"&&ask(t.b,"SELECT count(*) FROM SeedLeader;")=="0"&&fileBytes(FILE_A)==fileA&&fileBytes(FILE_B)==fileB);
   // It is what a single-player game of the host would have read
   { Machine solo;solo.archive=FILE_A;xmlText(solo,"SQL_ARCHIVE_SERIES","League of A");xmlText(solo,"SQL_ARCHIVE_SEASON","Season 3");setUp(solo,0,0,GAME_SP_NEW);assert(solo.game.getLoopHistoryState()=="SEEDED"&&historyOf(solo)==historyOf(t.a)); }
   // Saved and loaded on both PCs: the same history, and nothing is sent or read again
   { Net net;Machine a,b;a.archive=FILE_A;load(a,t.b,0,0);load(b,t.b,1,1);net.pcs.push_back(&a);net.pcs.push_back(&b);g_pNet=&net;net.updates(10);assert(net.iSent==0&&historyOf(a)==historyOf(t.a)&&historyOf(b)==historyOf(a)&&a.lookups==0); }
 }
 { // The other PC is the host: its file, its labels
   players();Net net;g_pNet=&net;Machine a,b;a.archive=FILE_A;b.archive=FILE_B;xmlText(a,"SQL_ARCHIVE_SERIES","League of A");xmlText(a,"SQL_ARCHIVE_SEASON","Season 3");xmlText(b,"SQL_ARCHIVE_SERIES","Cup of B");xmlText(b,"SQL_ARCHIVE_SEASON","NONE");
   net.pcs.push_back(&a);net.pcs.push_back(&b);setUp(a,1,0);setUp(b,0,1);net.updates(20);assert(conquests(a)=="LEADER_D>LEADER_C:1"&&historyOf(a)==historyOf(b)&&a.lookups==0&&b.lookups==1); }
 { // The map is made anew: the same history comes again, and a receipt of it
   Two t;t.a.archive=FILE_A;t.net.updates(20);std::string const h=historyOf(t.a);assert(t.a.game.m_szLoopHistoryState=="SEEDED");Machine* pcs[]={&t.a,&t.b};
   for(int i=0;i<2;i++) { on(*pcs[i]);pcs[i]->game.clearLoopHistory();bool const ok=pcs[i]->db.reset();assert(ok);(void)ok;pcs[i]->game.resetNetworkSetup();pcs[i]->game.registerInDatabase(); } t.net.updates(20);assert(historyOf(t.a)==h&&historyOf(t.b)==h&&t.net.iReceipts==4); }
 { // A PC without a database remembers the same. So do all if it is the host's that is missing, and then that is nothing.
   Two t;t.a.archive=FILE_A;on(t.b);bool ok=t.b.db.uninit();assert(ok);t.net.updates(20);assert(t.b.db.m_sqlite==NULL&&historyOf(t.a)==historyOf(t.b)&&conquests(t.b)=="LEADER_A>LEADER_B:1"&&t.b.attitudes==t.a.attitudes);
   Two u;u.a.archive=FILE_A;on(u.a);ok=u.a.db.uninit();assert(ok);(void)ok;u.net.updates(20);assert(u.a.game.getLoopHistoryState()=="REFUSED"&&historyOf(u.a)==historyOf(u.b)&&!ask(u.b,GAME).empty()&&countOf(u.a,"seed: left out: no database on the host")==1); }
 { // Why a host may have nothing to send, which the others are told: switched off, no file, no game with these labels, a file that is none
   { std::ofstream f("garbage.sqlite");f<<std::string(5000,'x'); } struct Case { char const* szFile;int iGames;char const* szSeries;char const* szState; };
   Case const cases[]={{FILE_A,0,"League of A","OFF"},{"no such file.sqlite",10,"League of A","NO_FILE"},{"garbage.sqlite",10,"League of A","REFUSED"}};
   for(size_t i=0;i<3;i++)
   { Two t;t.a.archive=cases[i].szFile;t.b.archive=FILE_B;xmlInt(t.a,"SQL_ARCHIVE_SEED_GAMES",cases[i].iGames);xmlText(t.a,"SQL_ARCHIVE_SERIES",cases[i].szSeries);t.net.updates(20);
     assert(t.a.game.getLoopHistoryState()==cases[i].szState&&historyOf(t.a)==historyOf(t.b)&&t.b.game.m_kLoopHistory.leaders.empty()&&t.b.lookups==0);
     // (No pairs, no new attitudes; and "no past games" is not a problem of the transfer)
     assert(t.b.attitudes==Lines(1,"trace network")&&countOf(t.b,(std::string("network game: history ")+cases[i].szState+", ").c_str())==1&&!isThere("no such file.sqlite")); }
   { // Another program holds the file: the host waits for a moment, a single-player game for about two seconds
     Two t;t.a.archive=FILE_A;sqlite3* other=NULL;int rc=sqlite3_open(FILE_A,&other);assert(rc==SQLITE_OK);rc=sqlite3_exec(other,"BEGIN EXCLUSIVE;",NULL,NULL,NULL);assert(rc==SQLITE_OK);(void)rc;double const dStart=seconds();t.net.updates(20);double const dNetwork=seconds()-dStart;
     Machine solo;solo.archive=FILE_A;setUp(solo,0,0,GAME_SP_NEW);double const dSingle=seconds()-dStart-dNetwork;sqlite3_exec(other,"ROLLBACK;",NULL,NULL,NULL);sqlite3_close(other);
     assert(t.b.game.getLoopHistoryState()=="REFUSED"&&historyOf(t.a)==historyOf(t.b)&&solo.game.getLoopHistoryState()=="REFUSED"&&dNetwork>0.2&&dSingle>1.5&&dNetwork+1<dSingle); }
   // (A file whose games have other labels: none in the window, and still in the victory table)
   Two t;t.a.archive=FILE_A;xmlText(t.a,"SQL_ARCHIVE_SERIES","Another");t.net.updates(20);assert(t.a.game.getLoopHistoryState()=="SEEDED"&&conquests(t.b).empty()&&historyOf(t.a)==historyOf(t.b)); }
 std::cout<<"the history of past games: the host's on every PC, at the same update and byte for byte, no other file, no database, saved and loaded, and a host without past games: passed\n";
}
// A history with iLeaders leaders, every pair among them, and iVictories rows of victories
static Seed::Stage madeUp(int iLeaders,int iVictories)
{ Seed::Stage k;k.kCounts.iGamesAsked=k.kCounts.iGamesSeen=k.kCounts.iGamesInHistory=k.kCounts.iGamesUsed=10;if(iVictories>0) k.labels.push_back(Seed::Label());
  for(int i=0;i<iLeaders;i++) { Seed::Leader l;char sz[32];std::sprintf(sz,"LEADER_%03d",i);l.szLeaderKey=sz;l.szPersonalityKey=sz;l.aiValue[0]=i;k.leaders.push_back(l); }
  for(int i=0;i<iLeaders;i++) for(int j=0;j<iLeaders;j++) if(i!=j) { Seed::Pair q;q.iLeader=i;q.iOther=j;q.aiValue[Seed::PAIR_CONQUESTS]=i+j;q.aiValue[0]=300*i;k.pairs.push_back(q); }
  for(int i=0;i<iVictories;i++) { Seed::Victory v;char sz[64];std::sprintf(sz,"CIVILIZATION_%05d",i);v.iLeader=0;v.iLabel=0;v.szCivKey=sz;v.szVictoryKey="VICTORY_CONQUEST";v.iGamesEnabled=1;k.victories.push_back(v); }
  return k; }
// The parts of a history, as the host would send them
static std::vector<Packet> parts(std::string const& sz,int iSender=0,unsigned uiGame=22u)
{ std::vector<Packet> r;unsigned char const* p=reinterpret_cast<unsigned char const*>(sz.data());int const n=static_cast<int>(sz.size()),PART=CvNetLoopHistory::MAX_PART_BYTES;
  for(int i=0;i*PART<n;i++) { CvNetLoopHistory m(P(iSender),uiGame,Seed::SnapshotCodec::checksum(p,n),n,i,p+i*PART,std::min(PART,n-i*PART));FDataStreamBase out;m.PutInBuffer(&out);assert(out.bytes().size()<=4000);
   Packet k;k.eType=GAMEMESSAGE_LOOP_HISTORY;k.szBytes=out.bytes();k.iWait=0;r.push_back(k); } return r; }
static void setInt(Packet& k,int iField,int iValue) { std::memcpy(&k.szBytes[static_cast<size_t>(4*iField)],&iValue,4); }
// Two PCs that are ready for the history, with a host that sends nothing by itself
struct Ready : Two { Ready() { net.updates(8);net.bLose=true;a.game.m_szLoopHistoryState.clear();b.game.m_szLoopHistoryState.clear();a.game.m_iHostWait=-1;net.wire.clear();a.attitudes.clear();b.attitudes.clear();
  a.game.m_iNetParts=b.game.m_iNetParts=0;a.dll.m_log.clear();b.dll.m_log.clear();assert(a.game.m_eNetHost==P(0)&&b.game.m_bNetLabelled); } };
static bool refusedOnBoth(Two& t,char const* szWhy)
{ std::string const line=std::string("network game: history REFUSED: ")+szWhy+" (part ";return t.a.game.m_szLoopHistoryState=="REFUSED"&&t.b.game.m_szLoopHistoryState=="REFUSED"&&t.a.game.m_kLoopHistory.leaders.empty()&&t.b.game.m_kLoopHistory.pairs.empty()&&bothSaid(t,line.c_str())&&historyOf(t.a)==historyOf(t.b); }
static void transfers()
{
 int const PART=CvNetLoopHistory::MAX_PART_BYTES;assert(PART==3976);
 { // The whole way with histories of 1 to 66 parts: the host sends one part per update, and never has more than four under way
   int const leaders[]={2,49,49,60};int const victories[]={0,0,343,4700};int most=0;
   for(int k=0;k<4;k++) for(int delay=-1;delay<12;delay+=4)
   { Two t;t.net.iDelay=delay;int rows=victories[k];while(bytesOf(madeUp(leaders[k],rows),"SEEDED").size()>256u*1024u) rows-=20;std::string const bytes=bytesOf(madeUp(leaders[k],rows),"SEEDED");int const n=(static_cast<int>(bytes.size())+PART-1)/PART;assert(bytes.size()<=256u*1024u);most=std::max(most,n);
     while(t.net.iSent<2) t.net.update();t.a.game.m_aHostHistory.assign(bytes.begin(),bytes.end());int last=t.net.iSent;
     for(int i=0;i<400&&t.a.game.m_szLoopHistoryState.empty();i++) { t.net.update();assert(t.net.iSent-last<=1&&t.net.wire.size()<=4u);last=t.net.iSent; }
     assert(t.net.iSent==2+n&&t.a.game.m_szLoopHistoryState=="SEEDED"&&historyOf(t.a)==historyOf(t.b)&&historyOf(t.a).substr(4)==bytes&&t.a.lookups==0);
     assert(countOf(t.a,"history")==0&&said(t.a).size()<60&&countOf(t.a,"net message: step 3 of the host goes out")==1&&countOf(t.a,"net message: step 3 of the host is not back")==0); }
   assert(most>=60); }
 { // A history that fills its last part to the last byte: no further part, which would have no bytes
   Seed::Stage k=madeUp(49,0);for(size_t at=0;bytesOf(k,"SEEDED").size()%static_cast<size_t>(PART)!=0;at++) k.leaders[at%k.leaders.size()].szPersonalityKey+="x";
   std::string const whole=bytesOf(k,"SEEDED");int const n=static_cast<int>(whole.size())/PART;Two t;t.net.iDelay=5;while(t.net.iSent<2) t.net.update();t.a.game.m_aHostHistory.assign(whole.begin(),whole.end());int iFirst=-1,iLast=-1;
   for(int i=0;i<90;i++) { t.net.update();if(iFirst<0&&t.b.game.m_iNetParts>0) iFirst=t.b.game.m_iSlice;if(iLast<0&&!t.b.game.m_szLoopHistoryState.empty()) iLast=t.b.game.m_iSlice; } assert(t.net.iSent==2+n&&historyOf(t.a).substr(4)==whole&&historyOf(t.b)==historyOf(t.a)&&iFirst>15&&iLast>iFirst);
   // (The whole line about it, with the updates in which the first part came and the last)
   assert(said(t.b,"network game: history ")==Lines(1,"network game: history SEEDED, "+num(n*PART)+" bytes, hash "+hex(t.b.game.m_uiNetHash)+", 49 leaders, 2352 pairs, "+num(n)+" parts, slices "+num(iFirst)+" to "+num(iLast))); }
 { // Sizes around the edge of a part (only the assembly is looked at: the bytes are no history)
   int const sizes[]={1,PART-1,PART,PART+1,2*PART,2*PART+1,256*1024};
   for(size_t k=0;k<sizeof(sizes)/sizeof(sizes[0]);k++) { Ready t;std::vector<Packet> const p=parts(std::string(static_cast<size_t>(sizes[k]),'x'));assert(static_cast<int>(p.size())==(sizes[k]+PART-1)/PART);
     for(size_t i=0;i<p.size();i++) { assert(t.a.game.m_szLoopHistoryState.empty()&&t.a.game.m_iNetParts==static_cast<int>(i));t.net.execute(p[i]); } assert(refusedOnBoth(t,"its format")); } }
 std::string const good=bytesOf(madeUp(20,0),"SEEDED");std::vector<Packet> const p=parts(good);size_t const n=p.size();assert(n==3);
 { // In order: the history. Every part once more: passed over.
   Ready t;for(size_t i=0;i<n;i++) { t.net.execute(p[i]);if(i+1<n) { t.net.execute(p[i]);t.net.execute(p[0]); } } assert(t.a.game.m_szLoopHistoryState=="SEEDED"&&historyOf(t.a).substr(4)==good&&historyOf(t.b)==historyOf(t.a)&&countOf(t.a,"history: a part came again")==4);
   // Afterwards nothing changes it any more: not the same parts, not another history, not from anybody
   std::vector<Packet> const q=parts(bytesOf(madeUp(3,0),"SEEDED"));for(size_t i=0;i<n;i++) t.net.execute(p[i]);t.net.execute(q[0]);t.net.execute(parts(good,1)[0]);assert(historyOf(t.a).substr(4)==good&&historyOf(t.b)==historyOf(t.a)&&t.a.attitudes.size()==2); }
 { // A part is lost in the middle, or at the beginning; the last two are swapped
   { Ready t;t.net.execute(p[0]);t.net.execute(p[2]);assert(refusedOnBoth(t,"a part is missing"));t.net.execute(p[1]);assert(refusedOnBoth(t,"a part is missing")); }
   { Ready t;t.net.execute(p[1]);assert(refusedOnBoth(t,"a part is missing"));t.net.execute(p[0]);t.net.execute(p[1]);t.net.execute(p[2]);assert(refusedOnBoth(t,"a part is missing")); }
   // The last one is lost: nobody has a history, and nobody has a part of one
   Ready t;t.net.execute(p[0]);t.net.execute(p[1]);assert(t.a.game.m_szLoopHistoryState.empty()&&t.a.game.getLoopHistory().leaders.empty()&&t.b.game.getLoopHistory().leaders.empty()&&t.a.attitudes.empty()); }
 { // Numbers that make no sense, in the first part and in a later one
   struct Case { int iPart,iField,iValue;char const* szWhy; };
   Case const cases[]={{0,3,0,"its size"},{0,3,-1,"its size"},{0,3,256*1024+1,"its size"},{0,3,INT_MAX,"its size"},{0,3,INT_MIN,"its size"},{0,4,1,"a part is missing"},{0,4,-1,"a part is missing"},{0,4,INT_MIN,"a part is missing"},
    {0,3,100,"the length of a part"},{1,3,5000,"parts of two histories"},{1,2,77,"parts of two histories"},{1,4,2,"a part is missing"},{1,4,INT_MAX,"a part is missing"}};
   for(size_t i=0;i<sizeof(cases)/sizeof(cases[0]);i++) { Ready t;std::vector<Packet> q=p;setInt(q[static_cast<size_t>(cases[i].iPart)],cases[i].iField,cases[i].iValue);for(size_t j=0;j<=static_cast<size_t>(cases[i].iPart);j++) t.net.execute(q[j]);assert(refusedOnBoth(t,cases[i].szWhy)); } }
 { // A length that the array of a message does not have: nothing is read into it, and nobody takes the part
   int const lengths[]={-1,INT_MIN,PART+1,INT_MAX};for(size_t i=0;i<4;i++) { Ready t;Packet q=p[0];setInt(q,5,lengths[i]);q.szBytes.resize(24);t.net.execute(q);assert(refusedOnBoth(t,"the length of a part")); }
   Ready t;Packet q=p[0];setInt(q,5,PART-1);q.szBytes.resize(24+static_cast<size_t>(PART)-1);t.net.execute(q);assert(refusedOnBoth(t,"the length of a part"));
   Ready u;u.net.execute(p[0]);u.net.execute(p[1]);q=p[2];setInt(q,5,0);q.szBytes.resize(24);u.net.execute(q);assert(refusedOnBoth(u,"the length of a part")); }
 { // Any damaged byte: the hash tells. And bytes that are whole, and no history, or one with a row that refers to nothing
   for(size_t at=0;at<good.size();at+=997) { std::vector<Packet> q=p;q[at/static_cast<size_t>(PART)].szBytes[24+at%static_cast<size_t>(PART)]^=1;Ready t;for(size_t i=0;i<n;i++) t.net.execute(q[i]);assert(refusedOnBoth(t,"its hash")); }
   { Ready t;t.net.execute(parts("not a history at all")[0]);assert(refusedOnBoth(t,"its format")); }
   { Seed::Stage k=madeUp(3,0);k.pairs[0].iOther=99;std::vector<unsigned char> v;bool const ok=Seed::encodeSnapshot(k,"SEEDED",v);assert(ok);(void)ok;Ready t;t.net.execute(parts(std::string(v.begin(),v.end()))[0]);assert(refusedOnBoth(t,"bad pair")); }
   { std::vector<unsigned char> v;bool const ok=Seed::encodeSnapshot(Seed::Stage(),"",v);assert(ok);(void)ok;Ready t;t.net.execute(parts(std::string(v.begin(),v.end()))[0]);assert(refusedOnBoth(t,"its format")); } }   // (the state "never asked")
 { // A history of wins only with a bad row: refused like any other, and a savegame can hold that state
   Seed::Stage k=madeUp(3,0);k.bWinsOnly=true;k.pairs[0].iOther=99;std::vector<unsigned char> v;bool const ok=Seed::encodeSnapshot(k,"WINS_ONLY",v);assert(ok);(void)ok;Ready t;t.net.execute(parts(std::string(v.begin(),v.end()))[0]);assert(refusedOnBoth(t,"bad pair")&&!t.a.game.m_kLoopHistory.bWinsOnly&&historyOf(t.a).substr(4)==bytesOf(Seed::Stage(),"REFUSED")); }
 { // The history is the first message that the PCs take: its sender is the host from then on
   std::vector<Packet> const other=parts(good,1);Two t;t.net.execute(p[0]);t.net.execute(other[1]);assert(t.a.game.m_iNetParts==1&&t.b.game.m_iNetParts==1&&t.a.game.m_eNetHost==P(0)); }
 { // Another game in the same process, after one that was left during the transfer; and one where only the guest had left one
   std::string const big=bytesOf(madeUp(49,343),"SEEDED");Two t;t.a.archive=FILE_A;while(t.net.iSent<2) t.net.update();t.a.game.m_aHostHistory.assign(big.begin(),big.end());while(t.b.game.m_iNetParts<2) t.net.update();t.net.wire.clear();
   Machine* pcs[]={&t.a,&t.b};for(int i=0;i<2;i++) { on(*pcs[i]);pcs[i]->game.resetNetworkGame();pcs[i]->game.clearLoopHistory();bool const ok=pcs[i]->db.reset();assert(ok);(void)ok;pcs[i]->game.m_iSlice=0;pcs[i]->game.registerInDatabase(); }
   t.net.updates(30);assert(t.a.game.m_szLoopHistoryState=="SEEDED"&&conquests(t.b)=="LEADER_A>LEADER_B:1"&&historyOf(t.a)==historyOf(t.b));
   Two u;u.a.archive=FILE_A;u.b.game.m_aNetHistory.assign(5,'x');on(u.b);u.b.game.resetNetworkGame();u.net.updates(30);assert(u.a.game.m_szLoopHistoryState=="SEEDED"&&historyOf(u.a)==historyOf(u.b)); }
 { // From somebody else, and of another game: as if nothing had come
   Ready t;t.net.execute(p[0]);std::vector<Packet> const other=parts(good,1),old=parts(good,0,23u);{ Packet nobody=p[1];setInt(nobody,0,-1);t.net.execute(nobody);setInt(nobody,0,18);t.net.execute(nobody);setInt(nobody,0,INT_MAX);t.net.execute(nobody); } t.net.execute(other[1]);t.net.execute(old[1]);assert(t.a.game.m_iNetParts==1&&bothSaid(t,"net message: history from player 1, slice 8, ignored: another player is the host")&&bothSaid(t,"history ignored: it is for another game"));
   t.net.execute(p[1]);t.net.execute(p[2]);assert(t.a.game.m_szLoopHistoryState=="SEEDED"&&historyOf(t.b).substr(4)==good);
   Ready u;u.net.execute(old[0]);u.net.execute(parts(good,2)[0]);assert(u.a.game.m_szLoopHistoryState.empty()&&u.b.game.m_iNetParts==0); }
 { // The first turn ends during the transfer: it is brought to its end. It ends before: no history.
   Ready t;t.net.execute(p[0]);t.net.turn();t.net.execute(p[1]);t.net.execute(p[2]);assert(t.a.game.m_szLoopHistoryState=="SEEDED"&&historyOf(t.a)==historyOf(t.b));
   Ready u;u.net.turn();u.net.execute(p[0]);assert(u.a.game.m_szLoopHistoryState.empty()&&u.a.game.m_iNetParts==0&&bothSaid(u,"net message: history from player 0, slice 8, ignored: the first turn is over"));
   // (The host goes on sending in the first case, and gives up in the second)
   std::string const big=bytesOf(madeUp(49,343),"SEEDED");Two v;while(v.net.iSent<5) { v.net.update();if(v.net.iSent==2&&v.a.game.m_aHostHistory.empty()) v.a.game.m_aHostHistory.assign(big.begin(),big.end()); } assert(v.a.game.m_iNetParts>0);v.net.turn();v.net.updates(40);assert(v.b.game.m_szLoopHistoryState=="SEEDED"&&historyOf(v.b).substr(4)==big);
   // (The receipts wait for it: they are about the history that the game has got, and not about none)
   { std::string const hash=hex(Seed::SnapshotCodec::checksum(reinterpret_cast<unsigned char const*>(big.data()),static_cast<int>(big.size())));assert(v.net.iReceipts==2&&receipt(v.a,1).find("history MATCH "+hash+"|"+hash+", ")==0&&receipt(v.b,0)==receipt(v.a,1)); }
   // (The last part is lost: the receipts come without it, in the fourth turn after the first)
   { Ready x;x.net.bLose=false;x.a.game.m_bReceiptTaken=x.a.game.m_bReceiptSent=x.b.game.m_bReceiptTaken=x.b.game.m_bReceiptSent=false;x.net.iReceipts=0;x.net.execute(p[0]);x.net.execute(p[1]);for(int i=0;i<3;i++) { x.net.turn();x.net.updates(9);assert(x.net.iReceipts==0); }
     x.net.turn();x.net.updates(9);assert(x.net.iReceipts==2&&receipt(x.a,1).find("history MATCH ")==0&&x.a.game.m_szLoopHistoryState.empty()); }
   Two w;w.net.iDelay=6;while(w.net.iSent<3) w.net.update();w.net.turn();w.net.updates(40);assert(w.a.game.m_szLoopHistoryState.empty()&&w.b.game.m_szLoopHistoryState.empty()&&countOf(w.a,"network game: the host sends no more: the first turn is over")==1); }
 { // The map is made anew during the transfer: nothing of it is left, and the next one is whole
   std::string const big=bytesOf(madeUp(49,343),"SEEDED");Two t;while(t.a.game.m_iNetParts<2) { t.net.update();if(t.net.iSent==2&&t.a.game.m_aHostHistory.empty()) t.a.game.m_aHostHistory.assign(big.begin(),big.end()); }
   assert(t.b.game.m_iNetParts==2&&!t.b.game.m_aNetHistory.empty());t.net.wire.clear();Machine* pcs[]={&t.a,&t.b};for(int i=0;i<2;i++) { on(*pcs[i]);pcs[i]->game.m_bReceiptTaken=true;bool const ok=pcs[i]->db.reset();assert(ok);(void)ok;pcs[i]->game.resetNetworkSetup();
     CvGame const& g=pcs[i]->game;assert(g.m_aNetHistory.empty()&&g.m_aHostHistory.empty()&&g.m_iNetParts==0&&g.m_iHostParts==0&&!g.m_bReceiptTaken&&!g.m_bReceiptSent&&g.m_aReceipt[Seed::RECEIPT_HISTORY_BYTES]==0); }
   t.net.updates(20);assert(t.a.game.m_szLoopHistoryState=="NO_FILE"&&historyOf(t.a)==historyOf(t.b)&&receipt(t.a,1).find("history MATCH ")==0); }
 { // What is too large goes without its victories; if that does not help, not at all
   Two t;on(t.a);Seed::Stage k=madeUp(49,6000);assert(bytesOf(k,"SEEDED").size()>256u*1024u);t.a.game.packHostHistory(k,"SEEDED");std::string const sent(t.a.game.m_aHostHistory.begin(),t.a.game.m_aHostHistory.end());
   assert(sent==bytesOf(madeUp(49,0),"SEEDED")&&countOf(t.a,"seed: too large for the network, sent without its 6000 rows of victories")==1);
   k=madeUp(49,6000);k.bWinsOnly=true;for(size_t i=0;i<k.victories.size();i++) { k.victories[i].iWins=1;k.victories[i].iGamesEnabled=k.victories[i].iGamesRetired=-1; } t.a.game.packHostHistory(k,"WINS_ONLY");{ Seed::Stage d;std::string z;assert(Seed::decodeSnapshot(&t.a.game.m_aHostHistory[0],static_cast<int>(t.a.game.m_aHostHistory.size()),d,z)&&z=="WINS_ONLY"&&d.pairs.size()==49u*48u&&d.victories.empty()&&SQLSeedData::validate(d)==NULL); }
   k=madeUp(120,0);assert(bytesOf(k,"SEEDED").size()>256u*1024u);t.a.game.packHostHistory(k,"SEEDED");assert(std::string(t.a.game.m_aHostHistory.begin(),t.a.game.m_aHostHistory.end())==bytesOf(Seed::Stage(),"REFUSED")&&countOf(t.a,"seed: left out: too large for the network")==1);
   k=madeUp(120,50);t.a.game.packHostHistory(k,"SEEDED");assert(std::string(t.a.game.m_aHostHistory.begin(),t.a.game.m_aHostHistory.end())==bytesOf(Seed::Stage(),"REFUSED")&&countOf(t.a,"seed: left out: too large for the network")==2);
   // (what fits is not touched)
   k=madeUp(49,343);t.a.game.packHostHistory(k,"SEEDED");assert(t.a.game.m_aHostHistory.size()==bytesOf(madeUp(49,343),"SEEDED").size()); }
 { // The constructor of a message refuses a part that it has no room for
   int const failed=g_iFailedAsserts;unsigned char c[1]={7};CvNetLoopHistory m(P(0),1u,2u,3,4,c,PART+1);CvNetLoopHistory e(P(0),1u,2u,3,4,NULL,1);CvNetLoopHistory less(P(0),1u,2u,3,4,c,-1);FDataStreamBase out,out2;m.PutInBuffer(&out);less.PutInBuffer(&out2);assert(out.bytes().size()==24&&out2.bytes().size()==24&&g_iFailedAsserts==failed+3);g_iFailedAsserts=failed; }
 std::cout<<"the transfer: 1 to "<<66<<" parts, the edges of a part, repeated, lost, swapped, damaged and foreign parts, numbers that make no sense, the end of the turn, what is too large: passed\n";
}
// --- The receipts ----------------------------------------------------------
// (The screen of a network game gets nothing; what would be a problem for it is told from news here)
static bool problem(Machine const& m) { return m.db.m_bStatusPending&&m.db.m_bStatusProblem; }
static void receipts()
{
 for(int delay=0;delay<6;delay++) for(int first=0;first<2;first++)
 { Two t;t.a.archive=FILE_A;t.net.iDelay=delay;t.net.bExecuteFirst=(first==1);t.net.updates(50);assert(t.net.iReceipts==2);
   std::string const h=historyOf(t.a).substr(4),hash=hex(Seed::SnapshotCodec::checksum(reinterpret_cast<unsigned char const*>(h.data()),static_cast<int>(h.size()))),size=num(static_cast<int>(h.size())),n=num(t.a.db.getNumCommandsExecuted());
   std::string const want="history MATCH "+hash+"|"+hash+", "+size+"|"+size+" bytes; seeds MATCH; records MATCH, "+n+"|"+n+" commands";
   // Every PC has one line for every PC, itself included
   assert(receipt(t.a,0)==want&&receipt(t.a,1)==want&&receipt(t.b,0)==want&&receipt(t.b,1)==want&&!problem(t.a)&&!problem(t.b)); }
 { // Another language: the records differ, and that is no problem
   Two t;t.a.archive=FILE_A;t.b.language=1;t.net.updates(20);assert(receipt(t.a,1).find("history MATCH ")==0&&receipt(t.a,1).find("; seeds MATCH; records differ, ")!=std::string::npos&&receipt(t.a,0).find("records MATCH")!=std::string::npos&&!problem(t.a)); }
 { // A PC without a database: its record is missing
   Two t;t.a.archive=FILE_A;on(t.b);bool const ok=t.b.db.uninit();assert(ok);(void)ok;t.net.updates(20);assert(receipt(t.a,1).find("history MATCH ")==0&&receipt(t.a,1).find("; records missing, ")!=std::string::npos&&receipt(t.b,0).find("; records missing, ")!=std::string::npos&&receipt(t.a,0).find("records MATCH")!=std::string::npos); }
 { // One number of the history is another one on one PC (it has never happened): both PCs say so, as a problem
   Two t;t.a.archive=FILE_A;while(t.a.game.m_szLoopHistoryState.empty()) t.net.update();t.b.game.m_kLoopHistory.pairs[0].aiValue[Seed::PAIR_CONQUESTS]++;t.net.updates(10);
   assert(receipt(t.a,1).find("history MISMATCH ")==0&&receipt(t.b,0).find("history MISMATCH ")==0&&receipt(t.a,0).find("history MATCH ")==0&&receipt(t.b,1).find("history MATCH ")==0&&problem(t.a)&&problem(t.b));
   { Two w;w.b.game.m_uiSyncSeed=99;w.net.updates(20);w.net.turn();w.net.updates(10);assert(countOf(w.b,"history ignored: it is for another game")==1&&receipt(w.a,1).find("; seeds MISMATCH; ")!=std::string::npos&&receipt(w.b,0)=="this PC has none of its own yet");
     unsigned v[Seed::NUM_RECEIPT_VALUES];std::copy(w.a.game.m_aReceipt,w.a.game.m_aReceipt+Seed::NUM_RECEIPT_VALUES,v);v[Seed::RECEIPT_SYNC_SEED]++;on(w.a);w.a.game.compareLoopReceipt(P(1),v);assert(said(w.a).back().find("history MATCH")!=std::string::npos&&said(w.a).back().find("seeds MISMATCH")!=std::string::npos); }
   Two u;u.b.game.m_uiMapSeed=99;u.net.updates(20);assert(receipt(u.a,1).find("; seeds MISMATCH; ")!=std::string::npos&&receipt(u.b,0).find("; seeds MISMATCH; ")!=std::string::npos&&problem(u.a)); }
 { // No host: after the first turn, the PCs agree that there is no history. Nobody says anything before.
   Two t;seat(t.a,GAME_MP_NEW,1,0,1,1);t.a.init.noteLocalHost();t.net.updates(30);assert(t.net.iReceipts==0&&t.net.iSent==0);t.net.turn();t.net.updates(10);assert(t.net.iReceipts==2&&receipt(t.a,1).find("history MATCH ")==0&&receipt(t.a,1).find("; records missing, 0|0 commands")!=std::string::npos); }
 { // A loaded game: at once, on any turn
   Two t;t.a.archive=FILE_A;t.net.updates(20);t.net.turn();Net net;Machine a,b;load(a,t.a,0,0);load(b,t.a,1,1);net.pcs.push_back(&a);net.pcs.push_back(&b);g_pNet=&net;net.updates(3);assert(net.iSent==0&&net.iReceipts==2&&receipt(a,1).find("history MATCH ")==0&&receipt(b,0).find("; records MATCH, ")!=std::string::npos);
   // (The two PCs have saved the game each for itself, in two languages: the history is the same all the same)
   Two u;u.a.archive=FILE_A;u.b.language=1;u.net.updates(20);u.net.turn();Net net2;Machine c,d;load(c,u.a,0,0);load(d,u.b,1,1);net2.pcs.push_back(&c);net2.pcs.push_back(&d);g_pNet=&net2;net2.updates(3);assert(receipt(c,1).find("history MATCH ")==0&&receipt(c,1).find("records differ")!=std::string::npos); }
 { // A receipt that comes too early, a sender that is none, the longest numbers, and no active player
   Two t;unsigned v[Seed::NUM_RECEIPT_VALUES];for(int i=0;i<Seed::NUM_RECEIPT_VALUES;i++) v[i]=0xffffffffu;on(t.a);t.a.game.compareLoopReceipt(P(1),v);assert(said(t.a).back()=="net receipt of player 1: this PC has none of its own yet");
   t.net.updates(20);on(t.a);for(int i=0;i<Seed::NUM_RECEIPT_VALUES;i++) t.a.game.m_aReceipt[i]=0xfffffffeu;t.a.game.compareLoopReceipt(TEST_PLAYER_MIN,v);assert(said(t.a).back().size()==160&&said(t.a).back().find("net receipt of player -2147483648: history MISMATCH ffffffff|fffffffe, 4294967295|4294967294 bytes; seeds MISMATCH; records differ, 42949")==0);
   // (the numbers are those of the update in which the history was there, also if they go out later)
   Two u;u.b.game.m_eActive=NO_PLAYER;u.net.updates(20);assert(u.net.iReceipts==1&&u.b.game.m_bReceiptTaken);int const iCommands=u.b.db.getNumCommandsExecuted();on(u.b);u.b.game.recordContact(static_cast<TeamTypes>(1),static_cast<TeamTypes>(3));u.b.game.m_eActive=P(1);u.net.updates(5);
   assert(u.net.iReceipts==2&&receipt(u.a,1).find("records MATCH, "+num(iCommands)+"|"+num(iCommands)+" commands")!=std::string::npos); }
 std::cout<<"the receipts: one from every PC, every line of the log, another language, no database, a difference in the history or a seed, no host, loaded games: passed\n";
}
int main() { players();hostNotes();hostUpdates();probes();registration();refusals();savegames();histories();transfers();receipts();assert(g_iFailedAsserts==0);std::cout<<"network game tests passed\n";return 0; }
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
DB_TAG='	// XANA: 01-02-2027 The database in network games (Claude)\n'
HISTORY_TAG='	// XANA: 01-02-2027 The history of past games in network games (Claude)\n'
RECEIPT_TAG='	// XANA: 01-02-2027 Whether the machines of a network game agree (Claude)\n'
def stubs():
 """The stubs of the net command driver, for a process with more than one PC."""
 net=(ROOT/'tests/test_sqlite_net_command.py').read_text()
 part=lambda name: re.search(r"^%s=r'''(.*?)^'''"%name,net,re.S|re.M).group(1)
 stub=part('STUB').replace('TestInitCore','CvInitCore');game=part('GAME_H')
 init_h=(DLL/'CvInitCore.h').read_text();game_h=(DLL/'CvGame.h').read_text()
 # One database, init core and EXE per PC
 stub=rep(stub,'class CvDatabaseManager; extern CvDatabaseManager g_database;\n#define DB g_database\n','class CvDatabaseManager; extern CvDatabaseManager* g_pDatabase;\n#define DB (*g_pDatabase)\n')
 stub=rep(stub,'inline TestUWAI& getUWAI() { static TestUWAI kUWAI; return kUWAI; }','extern TestUWAI* g_pUWAI; inline TestUWAI& getUWAI() { return *g_pUWAI; }')
 stub=rep(stub,'TestDefines* getDefinesVarSystem()const { static TestDefines kDefines; return &kDefines; }','TestDefines* getDefinesVarSystem()const { return g_pDefines; }')
 stub=rep(stub,'struct TestUWAI { bool m_bEnabled; TestUWAI():m_bEnabled(true) {}','struct TestUWAI { bool m_bEnabled; int m_iCleared; TestUWAI():m_bEnabled(true),m_iCleared(0) {} void invalidateUICache() { m_iCleared++; }')
 stub=rep(stub,'enum { MAX_PLAYERS=19 };','enum { MAX_PLAYERS=19, MAX_CIV_PLAYERS=18 };')
 stub=rep(stub,'CvInitCore& getInitCore()const { static CvInitCore kInitCore; return kInitCore; }','CvInitCore& getInitCore()const { return *g_pInitCore; }')
 stub=rep(stub,'struct TestGlobals {','extern CvInitCore* g_pInitCore; extern TestDefines* g_pDefines;\nstruct TestGlobals {')
 # The init core's part is the DLL's own text: the block of CvInitCore.h and the flag
 stub=rep(stub,'struct CvInitCore { GameType m_eType; CvInitCore():m_eType(GAME_SP_NEW),m_bPitboss(false) {}',
  'struct CvInitCore { PlayerTypes m_eActive; std::map<int,int> m_netIDs; GameType m_eType; CvInitCore():m_eActive(NO_PLAYER),m_eType(GAME_SP_NEW),m_bPitboss(false) { m_bLocalHost=false; }')
 stub=rep(stub,' // XANA: 12-21-2026 (Claude) For CvGame::recordSettings: the name is handed out by value, as CvInitCore does;',' bool m_bLocalHost;\n'
  ' PlayerTypes getActivePlayer()const{return m_eActive;} int getNetID(PlayerTypes e)const{std::map<int,int>::const_iterator it=m_netIDs.find(e);return it==m_netIDs.end()?-1:it->second;}\n'
  +tagged(init_h,HOST_TAG,'\tLocalHostStatus noteLocalHost();\n')+' // XANA: 12-21-2026 (Claude) For CvGame::recordSettings: the name is handed out by value, as CvInitCore does;')
 stub=rep(stub,'struct FakeDLL { void sendMessageData(CvMessageData* pData);\n',
  'struct FakeDLL { void sendMessageData(CvMessageData* pData);\n'
  ' int m_iLocalID,m_iAsked;bool m_bPitbossHost,m_bLobbyHost;std::map<int,int> m_assigned;FakeDLL():m_iLocalID(-1),m_iAsked(0),m_bPitbossHost(false),m_bLobbyHost(false) {}\n'
  ' int GetLocalNetworkID() { m_iAsked++;return m_iLocalID; } bool IsPitbossHost()const{return m_bPitbossHost;} bool isFMPMgrHost() { m_iAsked++;return m_bLobbyHost; }\n'
  ' int getAssignedNetworkID(int iPlayer) { m_iAsked++;if(m_assigned.count(iPlayer)==0) std::abort();return m_assigned[iPlayer]; }\n')   # (asked for a player that is not there: the EXE would read past its list)
 # The game's part likewise
 game=rep(game,' void showDatabaseStatus();\n',' void showDatabaseStatus();\n'+tagged(game_h,HOST_TAG,'\tvoid updateNetworkGame();\n')+tagged(game_h,HOST_TAG,'\tvoid resetNetworkGame();\n')+tagged(game_h,DB_TAG,'\tvoid resetNetworkSetup();\n')+
  tagged(game_h,HISTORY_TAG,'\tvoid receiveLoopHistory(')+tagged(game_h,RECEIPT_TAG,'\tvoid compareLoopReceipt(')+tagged(game_h,RECEIPT_TAG,'\tvoid updateLoopReceipt();\n')+' void refreshLoopAttitudes(); void traceLoopMemory(char const* szPhase, TeamTypes eFirst = NO_TEAM, TeamTypes eSecond = NO_TEAM) const;\n'
  ' int m_iSlice; int getTurnSlice()const{return m_iSlice;} bool isPitboss()const{return GC.getInitCore().getPitboss();} int getElapsedGameTurns()const{return m_iTurn-m_iStartTurn;}\n')
 game=rep(game,' void recordSetup(); void queryHostLabels(CvString& szSeries, CvString& szSeason) const;\n',' void recordSetup();\n')
 game=rep(game,'m_bRiseFall(false) {}\n','m_bRiseFall(false) { m_iSlice=0; }\n')
 # The net message of a command, its sender, and the registration of a game, as they are in the DLL's sources
 data_h=(DLL/'CvMessageData.h').read_text();data_cpp=(DLL/'CvMessageData.cpp').read_text();control_cpp=(DLL/'CvMessageControl.cpp').read_text();game_cpp=(DLL/'CvGame.cpp').read_text()
 def cut(text,start,end): i=text.index(start);return text[i:text.index(end,i)]
 head='#include "CvGameCoreDLL.h"\n#include "CvGame.h"\n'
 control_h=(DLL/'CvMessageControl.h').read_text();control=rep(part('CONTROL_H'),'bool sendSQLCommand(CvSQLCommand const& kCommand); };',cut(control_h,'bool sendSQLCommand(CvSQLCommand const& kCommand);','};')+'};')
 files={'CvGameCoreDLL.h':stub,'CvGame.h':game,'CvMessageControl.h':control,'CoreAI.h':'#include "CvGame.h"\n',
  'CvMessageData.h':part('DATA_H').replace('@CLASS@',cut(data_h,'class CvNetSQLCommand : public CvMessageData','#endif')),
  'net_message.cpp':head+'#include "CvMessageData.h"\n#include "CvMessageControl.h"\nnamespace { PlayerTypes getActivePlayer() { return GC.getGame().getActivePlayer(); } bool isActive() { return getActivePlayer()!=NO_PLAYER; } }\n'
   +data_cpp[data_cpp.index('CvNetSQLCommand::CvNetSQLCommand(PlayerTypes ePlayer) :'):]+control_cpp[control_cpp.index('bool CvMessageControl::sendSQLCommand(CvSQLCommand const& kCommand)'):],
  'game_glue.cpp':head+'#include "CvDatabaseManager.h"\n#include "CvSeedData.h"\n#include "CvSeedSnapshot.h"\n#line 1 "CvGame.cpp (cut)"\n'
   +cut(game_cpp,'void CvGame::registerInDatabase()\n','// XANA: 12-16-2026 Per-game database in the savegame (Claude)\n'),
  # Which class a message becomes on the PC that receives it: the DLL's own cases
  'factory.cpp':head+'#include "CvMessageData.h"\nCvMessageData* CvMessageData::createMessage(GameMessageTypes eType)\n{\n\tswitch (eType)\n\t{\n'+cut(data_cpp,'\tcase GAMEMESSAGE_SQL_COMMAND:\n','\tdefault:\n')+'\tdefault: break;\n\t}\n\treturn NULL;\n}\n',
  'init_core.cpp':'#include "CvGameCoreDLL.h"\n#line 1 "CvInitCore.cpp (cut)"\n'+function((DLL/'CvInitCore.cpp').read_text(),'CvInitCore::LocalHostStatus CvInitCore::noteLocalHost()\n')}
 return files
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
 functions=re.findall(r'\n(?:void|bool) CvGame::(\w+)\(',network);assert 'compareLoopReceipt' in functions;assert len(functions)==len(set(functions))
 bodies=dict((name,nocomment(function(network,re.search(r'\n((?:void|bool) CvGame::%s\()'%name,network).group(1)))) for name in functions)
 for name in functions: assert ('isLocalHost' in bodies[name])==(name in ('updateNetworkGame','updateHostNote','probeNetwork')),name
 # XANA: 01-02-2027 The database in network games (Claude)
 # What all PCs do alike, called by Execute of a net message, asks nothing that one PC has to itself before the state that
 # all PCs share is settled: not for the host's own steps, no XML, no clock, no active player; and a PC's database only after
 # the notes of what has arrived. The other way round, the host's updates change none of those notes.
 EXECUTED={'acceptHostMessage','registerFromNetwork','labelFromNetwork','receiveLoopHistory','installLoopHistory'}
 SHARED=('m_eNetHost','m_bNetRegistered','m_bNetLabelled','m_iNetParts','m_iNetBytes','m_uiNetHash','m_iNetSlice')
 for name in functions:
  body=bodies[name]
  if name in EXECUTED:
   for own in ('m_iHostSent','m_iHostWait','m_iHostNotes','defineInt','defineText','GetSystemTime','getActivePlayer','sendSQLCommand','sendLoopHistory','readSeed','readArchiveSeed','m_aHostHistory','m_iHostParts','GetLocalNetworkID'): assert own not in body,(name,own)
  elif name!='resetNetworkSetup':
   for shared in SHARED: assert not re.search(r'\b%s\s*=[^=]|\b%s\+\+'%(shared,shared),body),(name,shared)
   assert 'm_kLoopHistory' not in body and not re.search(r'm_szLoopHistoryState\s*=[^=]|m_aNetHistory',body),(name,'the history')
 for name,note in (('registerFromNetwork','m_bNetRegistered = true;'),('labelFromNetwork','m_bNetLabelled = true;')):
  body=bodies[name];first=body[:body.index(note)]
  assert 'DB.isValid()' not in first and 'SQLGameData' not in first and 'execute()' not in first and first.count('return;')==2 and body.count('m_eNetHost = eSender;')==1,name
 # (the history asks no database at all: a PC without one has to remember the same as the others)
 for name in ('acceptHostMessage','receiveLoopHistory','installLoopHistory'): assert 'DB.isValid()' not in bodies[name] and 'isOwnerThread' not in bodies[name] and not re.search(r'SQL(?!SeedData::validate)',bodies[name]) and not re.search(r'DB\.(?!logState\()',bodies[name]),name
 history=bodies['installLoopHistory'];assert history.index('decodeSnapshot(')<history.index('SQLSeedData::validate(')<history.index('m_szLoopHistoryState = "REFUSED";')<history.index('refreshLoopAttitudes();')<history.index('invalidateUICache();')<history.index('traceLoopMemory("network");')<history.index('exportDebugCopy();')
 # A receipt is for the log: what it says is another thing on every PC, so comparing it changes nothing (the function is const),
 # and no number of a PC's database goes into the game's own test of whether it is in sync.
 assert '\tvoid compareLoopReceipt(PlayerTypes eSender, unsigned int const* pValues) const;\n' in (DLL/'CvGame.h').read_text() and not re.search(r'getCommandDigest|getNumCommandsExecuted|m_aReceipt|LoopHistory',nocomment(function(game,'int CvGame::calculateSyncChecksum()\n')))
 # The two commands reach these functions through Execute, and through nothing else
 calls={}
 for path in sorted(DLL.glob('*.cpp')):
  for name in re.findall(r'\b(registerFromNetwork|labelFromNetwork)\(',nocomment(path.read_text(errors='replace'))): calls[(path.name,name)]=calls.get((path.name,name),0)+1
 assert calls=={('CvGameNetwork.cpp','registerFromNetwork'):1,('CvGameNetwork.cpp','labelFromNetwork'):1,('CvMessageData.cpp','registerFromNetwork'):1,('CvMessageData.cpp','labelFromNetwork'):1},calls
 # Regenerate Map starts the network's part over together with the database, and also on a PC without one
 assert '\tif (DB.isValid())\n\t\tDB.reset();\n\tresetNetworkSetup();' in function(game,'void CvGame::regenerateMap(/* advc.tsl: */ bool bAutomated)\n')
 # XANA: 01-02-2027 The database in network games (Claude)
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
  # (here it also counts, for each PC, how often it is asked)
  manager=d/'CvDatabaseManager.cpp';s=manager.read_text();s=s[:s.index('static CvString toUTF8(CvWString const& szWide)')]+'''extern CvString testDatabasePath; extern int* g_pLookups; CvString CvDatabaseManager::getLocationForFile(CvString& szFailure, bool) { (*g_pLookups)++; szFailure = (testDatabasePath.empty() ? "test: no path" : ""); return testDatabasePath; }\n''';manager.write_text(s)
  files=stubs();files['test.cpp']=TEST
  for name,text in files.items(): (d/name).write_text(text)
  cpp=['g++','-std=c++03','-pedantic-errors','-Wall','-Wextra','-Wno-unknown-pragmas','-Wno-long-long','-g','-I',str(d)]
  if os.environ.get('SQLITE_TEST_SANITIZE'): cpp[1:1]=['-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer']
  # The new file of the DLL without any warning: the Windows build treats warnings as errors
  subprocess.run(cpp+['-Werror','-c',str(d/'CvGameNetwork.cpp'),'-o',str(d/'network.o')],check=True)
  subprocess.run(cpp+['-Wno-misleading-indentation']+[str(d/(n+'.cpp')) for n in names]+[str(d/'network.o')]+[str(d/n) for n in files if n.endswith('.cpp')]+[library(d),'-ldl','-lpthread','-o',str(d/'test')],check=True)
  subprocess.run([str(d/'test')],check=True,cwd=d)
main()
