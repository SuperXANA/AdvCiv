#!/usr/bin/env python3
"""C++03 host test of the per-game database and its savegame section.

XANA: 12-16-2026 Per-game database in the savegame (Claude)

Compiles the production CvDatabaseManager, CvSQLCommand, CvSQLStructs and the
SQLite wrappers as the DLL has them (WITHOUT the example commands), against
the Civ stubs of tests/test_sqlite_net_command.py and the bundled SQLite
3.55.0, and checks:

- the schema of CvGameDatabaseSchema.h and the three commands written for it:
  the game's row, participants, colonies and their generations, a reused slot;
- CvDatabaseManager::saveImage and loadImage: the layout of the section, save,
  quit, load and continue against a game that was never saved;
- that an image which must not be used is refused, that the game then has no
  database, and that the section is consumed all the same, so that whatever
  follows it in the savegame is read from the right position;
- damaged images with a matching hash: refused, or accepted and usable;
- CvGame::registerInDatabase and recordParticipant, cut out of CvGame.cpp and
  run against stand-ins for the players, the leader and civilization infos
  and the system clock;
- what a game writes when it registers, and when a participant's leader
  head, personality or control changes (XANA: 12-21-2026 (Claude)): the
  settings with the options and victories, the names, the personality
  revisions and the control rows, from CvGame::recordSettings,
  nameParticipants, recordPersonality and recordControl, cut out likewise;
- previous games held in CvGame, their independent savegame section, migration
  from old SQL rows, and their inclusion in the external debug copy only;
- what a loaded savegame of an older schema version gets on top of its
  upgrade (CvGame::completeDatabase), and that a savegame of this version
  gets no command at all, unless it was written while AI Auto Play ran: the
  load ends Auto Play, and that is one row of control (XANA: 12-21-2026
  (Claude));
- the first contacts between participants (XANA: 12-21-2026 (Claude)):
  CvGame::recordContact and recordContacts, cut out likewise, against a
  stand-in for the teams;
- the evaluation record of a war (XANA: 12-21-2026 (Claude)): whom its
  utilities are about, the base values and the personality rows of the
  moment, from CvGame::recordWar and personalityOnRecord;
- the deaths of participants (XANA: 12-21-2026 (Claude)): the note of a
  last city that changes its owner and the row of an elimination, from
  CvGame::recordLastCityLoss and recordElimination;
- the ending (XANA: 12-21-2026 (Claude)): what each participant has then
  and the deaths that the game has not confirmed
  (CvGame::recordFinalStandings), whose player AI Auto Play ran
  (autoPlayHost), and that nothing is recorded afterwards;
- that a game which is not running when it is set up anew gets no row
  (XANA: 12-21-2026 (Claude)): Regenerate Map in a game that has ended and
  is played on;
- the store of the labels that are typed in the game (XANA: 01-01-2027
  (Claude)): SQLGameLabels of CvSQLStructs.cpp by itself: what a box
  becomes, the typed, kept and last used slots, the order in which a game
  takes from them, the outcome kept for the screen;
- what a new game does with that store when it is registered (XANA:
  01-01-2027 (Claude)): typed or kept labels and their scope in place of
  the XML's, all of them or none, the line in the log and the source on the
  screen, labels given up by a game that gets no row, and that a game with
  its row and a loaded savegame take nothing;
- the Match, a third label (XANA: 01-01-2027 (Claude)): its command, which
  only a game with a Match runs, SQLSettingsData::setMatch and queryMatch,
  the Match of the XML and a typed one, the column that a savegame of an
  earlier schema version gets, and the Match in the archive file;
- what a game keeps when its map is regenerated (XANA: 01-01-2027 (Claude)):
  CvGame::keepGameLabels, cut out likewise, and the registration that
  follows it, in the order of CvGame::regenerateMap: the labels, the Match
  and the scope of the seed of the game that is replaced, whatever the XML
  says by then and also after a load, typed labels that keep waiting, a game
  without a settings row or without a database, a game that has ended, and
  the automated regeneration during a setup;
- what the screen on which labels are typed asks of the game and tells it
  (XANA: 01-01-2027 (Claude)): CvGame::applyGameLabels, clearGameLabels,
  isGameLabelsPending, getGameLabel, getGameLabelScope and
  getGameLabelOutcome, cut out likewise: each label and the scope from each
  of their four sources (the XML as a game would store it, what is waiting,
  what was applied last, this game's record), and that the boxes of an
  untouched screen give the game that the XML alone gives (CyGame's six
  functions of the same names, through which Python calls them, are not
  compiled here: the driver checks their text);
- the setup trace (XANA: 01-01-2027 (Claude)): CvGame::traceSetup, cut out
  likewise: no line unless SQL_DEBUG_SETUP_TRACE is 1, the exact line,
  without a database, without an active player, a long name of a call, and
  that a line changes nothing else but the SQLite error that it reports
  (the calls of the trace are in code that is not compiled here: the driver
  checks that each is the first statement of its function, under a test of
  GC.isCachingDone, and that what they call through GC, which is const, is
  a const function of CvGlobals);
- the labels of a running game, changed in the game until its first turn
  ends or the first two teams meet (XANA: 01-02-2027 (Claude)):
  CvGame::hasGameLabels, canRelabelGame and relabelInDatabase with
  CvGame::requestSeed, cut out likewise, and CvGame::relabelGame, which the
  driver takes from CvGame.cpp by itself, with spies in the place of the
  two functions of the AI that it calls after a change: nothing done for
  values that are stored as the same, each label and the scope alone with
  its commands, the row's own bUWAI, the seed read first and a refusal that
  changes nothing, each term of the gate, a loaded game, Regenerate Map
  after a change, the store of typed labels left alone, and the debug copy
  (the real refreshLoopAttitudes is compiled by tests/test_loop_refresh.py).
  Since the review of round 2 also CvGame::getGameLabelScopeShown and
  getGameLabelScopeTyped (the scope that the popup shows, which is the
  XML's for a game without one on record, and the scope that a typed word
  names), a game whose seed was refused at setup under another scope than
  that of a season, a recorded label that is the word NONE, a call on
  another thread, which is refused before any statement of the game's
  connection (an authorizer watches the connection), a file that another
  connection holds, and a relabelled game that ends and is read back from
  the archive file by the next game's seed;
- the popup "Game Details" of a running game, which shows the labels of
  that game and calls relabelGame (XANA: 01-02-2027 (Claude)):
  CvDLLButtonPopup::launchAdminPopup and the case BUTTONPOPUP_ADMIN of
  CvDLLButtonPopup::OnOkClicked, in a file that no host test compiles. The
  driver checks their text (the file is the file as it was but for two
  tagged blocks and one include, the groups of the widgets, which are four
  edit boxes and no check box since the review of round 2, the guard of
  every read-back, the one call of relabelGame, const functions through
  const objects, every text key), and it cuts the two pieces out of the
  file and compiles and runs them
  against the DLL's own string classes, its PopupReturn and the
  declarations of its headers, with a screen that writes every call down
  and a game whose functions are spies: what the popup shows for a game
  without labels, with labels that can be changed and with labels that are
  fixed, and what OK hands to the game from an untouched popup, from other
  texts, from each word of the scope in any letters and from what is no
  such word, and from a popup that gives less back or lacks the text of a
  box (the EXE, which builds the popup from these calls and fills what OK
  gets, is not tested);
- the tab of the Options screen on which labels are typed (XANA: 01-01-2027
  (Claude)): Python and a text file, which nothing here compiles and only
  the game can run. The driver checks their text (plain ASCII, nothing that
  Python 2.4 lacks, nothing of BUG, every callback, text key and function
  of CyGame that the tab names exists, and the two files of the stock
  screen are the files as they were but for what was added), and it runs
  the tab's module, which is written in what Python 2.4 and Python 3 have
  in common, against stand-ins for the game and for the tab control: what
  the tab shows at the main menu and in a running game, Apply, Last used,
  XML defaults, the drop-down, and what happens when something fails, also
  on a tab control that writes no label or switches no widget off; and it
  runs the three pieces that the stock screen's file has got, which attach
  the tab only where all of it is installed and log why it is left out
  (the real tab control, what the EXE calls and when, and Python 2.4 itself
  are not tested);
- the status that the game shows on screen (XANA: 12-18-2026 (Claude)):
  CvGame::showDatabaseStatus, cut out likewise, against a stand-in for the
  screen that records every message (what the real addMessage and the EXE do
  with one is not tested): which events are news or problems, when they
  wait, what the two lines say;
- static rules: the size of the schema's string literals, no forbidden words
  in the schema, every command prepares against the production schema, and
  every read in CvSQLStructs.cpp that can return several rows has an ORDER BY.

This is not a Civ4 DLL build and not an in-game test. CvGame::write and read
and the calls in CvPlayer.cpp are not compiled here, and when the EXE
calls setFinalInitialized is outside its reach.

Run from the repository root: python3 tests/test_sqlite_savegame.py
SQLITE_TEST_LIBRARY may name a prebuilt SQLite 3.55.0 static library.
SQLITE_TEST_SANITIZE=1 adds ASan and UBSan.
"""
import hashlib, os, pathlib, re, shutil, subprocess, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
DLL=ROOT/'CvGameCoreDLL'
FUZZ=int(os.environ.get('SQLITE_TEST_FUZZ','400'))
TEST=r'''
#include "CvGameCoreDLL.h"
#include "CvGame.h"
#define private public
#include "CvDatabaseManager.h"
#include "SQLiteConnection.h"
#include "SQLiteStatement.h"
#include "SQLiteTransaction.h"
#include "CvSQLCommand.h"
#include "CvSeedData.h" // XANA: 12-23-2026 The seed in the game's database (Claude)
#include <ctime>
#undef private
#include "CvDatabaseFwd.h"
#include "CvGameDatabaseSchema.h"   // (the steps, for images of earlier schema versions)
#include <cassert>
#include <iostream>
#include <fstream>
#include <sys/stat.h>   // XANA: 12-23-2026 (Claude) mkdir, for a folder of the archive file's name
#include <unistd.h>
#include <sstream>
#include <set>
#include <cstdio>
CvDatabaseManager g_database; TestGlobals GC; CvString testDatabasePath(":memory:"); unsigned long g_ulTestThread=1;
// XANA: 12-21-2026 (Claude) How often the stand-in for CvDatabaseManager::getLocationForFile was asked for the path of the
// archive file, and how often it was told to make the folders (see the driver)
int g_iPathLookups=0,g_iPathFolders=0;
static CvGame g_game; CvGame& TestGlobals::getGame()const { return g_game; }
FakeDLL g_fakeDLL; FakeDLL* gDLL=&g_fakeDLL;
int g_iFailedAsserts=0;
// The stand-ins that the two functions from CvGame.cpp see
std::vector<CvPlayer> g_testPlayers;
CvTeam g_testTeams[MAX_TEAMS];   // XANA: 12-21-2026 (Claude) and the teams that CvGame::recordContact asks
// XANA: 12-21-2026 (Claude) A seventh leader and civilization, whose keys have 128 bytes: one more than a command takes
static const char* const LEADERS[]={"LEADER_A","LEADER_B","LEADER_C","LEADER_D","LEADER_E","LEADER_\xC9", // (the sixth is Latin-1, not UTF-8)
  "LEADER_LONG_01234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345"};
static const char* const CIVS[]={"CIVILIZATION_A","CIVILIZATION_B","CIVILIZATION_C","CIVILIZATION_D","CIVILIZATION_E","CIVILIZATION_F",
  "CIVILIZATION_LONG_01234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789",
  "CIVILIZATION_H"};   // (an eighth: the leaders and the civilizations differ in number, as they do in the game)
// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
// What the leaders and civilizations are called (CvInfoBase::getDescription,
// CvCivilizationInfo::getShortDescription): wide text, as the game has it. In
// UTF-8 the second leader's name has a character of two bytes, the third's
// has three of three bytes, the fourth's has one of four (two units here, as
// on Windows), and the fifth's has 200 bytes, more than a command takes.
static const wchar_t NAME_2[]={'B','j',0xF6,'r','n',0};
static const wchar_t NAME_3[]={0x79E6,0x59CB,0x7687,0};
static const wchar_t NAME_4[]={'D','i','d','o',' ',static_cast<wchar_t>(0xD83C),static_cast<wchar_t>(0xDFB2),0};
static const std::wstring NAME_LONG(100,static_cast<wchar_t>(0xE9));
static const wchar_t CIV_2[]={'N','o','r','v',0xE8,'g','e',0};
static const wchar_t CIV_3[]={0x8FE6,0x592A,0x57FA,0};
static const wchar_t* const LEADER_NAMES[]={L"Alexander",NAME_2,NAME_3,NAME_4,NAME_LONG.c_str(),L"Latin",L"Long"};
static const wchar_t* const CIV_NAMES[]={L"Greece",CIV_2,L"China",CIV_3,L"England",NULL,L"Long",L"Persia"};   // (the sixth has no name)
static const int NUM_LEADERS=static_cast<int>(sizeof(LEADERS)/sizeof(LEADERS[0])),NUM_CIVS=static_cast<int>(sizeof(CIVS)/sizeof(CIVS[0]));
// (The DLL's infos assert the index as well, and then read beyond their array.)
TestInfo TestGlobals::getInfo(LeaderHeadTypes e)const { assert(e>=0&&e<NUM_LEADERS);TestInfo i;i.m_szType=LEADERS[e];i.m_szName=LEADER_NAMES[e];return i; }
// (The record takes a civilization's short description. Its description is another text, which no row may hold.)
TestCivInfo TestGlobals::getInfo(CivilizationTypes e)const { assert(e>=0&&e<NUM_CIVS);TestCivInfo i;i.m_szType=CIVS[e];i.m_szName=L"the description of a civilization";i.m_szShortName=CIV_NAMES[e];return i; }
int TestGlobals::getNumLeaderHeadInfos()const { return NUM_LEADERS; }
int TestGlobals::getNumCivilizationInfos()const { return NUM_CIVS; }
// The type keys of the settings. Not const: a test can give a type another key, or none.
static const char* g_handicapKeys[]={"HANDICAP_SETTLER","HANDICAP_NOBLE","HANDICAP_DEITY"};
static const char* g_worldKeys[]={"WORLDSIZE_DUEL","WORLDSIZE_STANDARD"};
static const char* g_climateKeys[]={"CLIMATE_TEMPERATE","CLIMATE_ARID"};
static const char* g_seaLevelKeys[]={"SEALEVEL_LOW","SEALEVEL_MEDIUM"};
static const char* g_eraKeys[]={"ERA_ANCIENT","ERA_CLASSICAL"};
static const char* g_speedKeys[]={"GAMESPEED_QUICK","GAMESPEED_NORMAL"};
static const char* g_calendarKeys[]={"CALENDAR_DEFAULT","CALENDAR_SEASONS"};
static const char* g_victoryKeys[]={"VICTORY_SCORE","VICTORY_TIME","VICTORY_CONQUEST","VICTORY_DOMINATION"};
static const char* g_optionKeys[NUM_GAMEOPTION_TYPES]={"GAMEOPTION_RISE_FALL","GAMEOPTION_AGGRESSIVE_AI","GAMEOPTION_NO_BARBARIANS","GAMEOPTION_RANDOM_PERSONALITIES","GAMEOPTION_NO_EVENTS"};
template<size_t N> static TestInfo keyInfo(const char* (&keys)[N],int e) { assert(e>=0&&e<static_cast<int>(N));TestInfo i;i.m_szType=keys[e];return i; }
TestInfo TestGlobals::getInfo(HandicapTypes e)const { return keyInfo(g_handicapKeys,e); }
TestInfo TestGlobals::getInfo(WorldSizeTypes e)const { return keyInfo(g_worldKeys,e); }
TestInfo TestGlobals::getInfo(ClimateTypes e)const { return keyInfo(g_climateKeys,e); }
TestInfo TestGlobals::getInfo(SeaLevelTypes e)const { return keyInfo(g_seaLevelKeys,e); }
TestInfo TestGlobals::getInfo(EraTypes e)const { return keyInfo(g_eraKeys,e); }
TestInfo TestGlobals::getInfo(GameSpeedTypes e)const { return keyInfo(g_speedKeys,e); }
TestInfo TestGlobals::getInfo(CalendarTypes e)const { return keyInfo(g_calendarKeys,e); }
TestInfo TestGlobals::getInfo(VictoryTypes e)const { return keyInfo(g_victoryKeys,e); }
TestInfo TestGlobals::getInfo(GameOptionTypes e)const { return keyInfo(g_optionKeys,e); }
int TestGlobals::getNumVictoryInfos()const { return static_cast<int>(sizeof(g_victoryKeys)/sizeof(g_victoryKeys[0])); }
// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
static FILETIME g_clock={1000,2000};
void GetSystemTimeAsFileTime(FILETIME* pTime) { *pTime=g_clock; }
typedef std::string Bytes;
static const int SENTINEL=0x5AFE600D;                             // what follows the section in the "savegame"
static sqlite3* raw() { return DB.m_sqlite->m_database; }
// XANA: 01-01-2027 (Claude) The store of typed labels is of the process, not of a game: put back with every game of the
// tests, so that no case hands labels to the next. (A case that types labels does so after this.)
static void newGame() { g_game.clearLoopHistory();SQLGameLabels::reset();bool ok=DB.reset()&&DB.isValid();assert(ok); }
static const std::string& lastLog() { assert(!gDLL->m_log.empty());return gDLL->m_log.back(); }
static bool logged(const char* what) { return lastLog().find(std::string("sqlite.log: ")+what)==0; }
// XANA: 12-23-2026 The seed of a new game (Claude) The line before the last: before the line of a registration comes the line of the seed
static const std::string& lineBefore() { assert(gDLL->m_log.size()>=2);return gDLL->m_log[gDLL->m_log.size()-2]; }
static bool loggedBefore(const char* what) { return lineBefore().find(std::string("sqlite.log: ")+what)==0; }
static void gameType(GameType eType) { GC.getInitCore().m_eType=eType; }
// The schema version of this binary (plus add), as text. The tests name no
// version by its number: the same text runs against the DLL's version and
// against an invented next one.
static std::string ver(int add=0) { std::ostringstream s;s<<(SQL_SCHEMA_VERSION+add);return s.str(); }
// One value per row, rows joined by ';'. False if SQLite reports an error.
static bool textOf(sqlite3* db,const char* sql,std::string& out)
{ sqlite3_stmt* s=NULL;out.clear(); if(sqlite3_prepare_v2(db,sql,-1,&s,NULL)!=SQLITE_OK) return false;
  int rc;bool first=true; while((rc=sqlite3_step(s))==SQLITE_ROW) { const unsigned char* t=sqlite3_column_text(s,0); if(!first) out+=";"; first=false; out+=t?reinterpret_cast<const char*>(t):"(null)"; }
  sqlite3_finalize(s); return rc==SQLITE_DONE; }
static std::string textAt(sqlite3* db,const char* sql) { std::string s;bool ok=textOf(db,sql,s);assert(ok);return s; }
static std::string text(const char* sql) { return textAt(raw(),sql); }
static Bytes imageOf(sqlite3* db) { sqlite3_int64 n=0;unsigned char* p=sqlite3_serialize(db,"main",&n,0);assert(p!=NULL);Bytes s(reinterpret_cast<const char*>(p),static_cast<size_t>(n));sqlite3_free(p);return s; }
static const char* const PARTICIPANTS="SELECT iParticipantID || ':' || iPlayerID || ':' || szLeaderKey || ':' || szCivKey || ':' || bHumanAtJoin || ':' || ifnull(iParentParticipantID, '-') || ':' || iGeneration || ':' || iTurnJoined FROM Participant ORDER BY iParticipantID;";
// The test's own FNV-1a, to compare with what the manager writes.
static unsigned fnv(const Bytes& b) { unsigned h=2166136261u; for(size_t i=0;i<b.size();i++) h=(h^static_cast<unsigned char>(b[i]))*16777619u; return h; }
static void put(Bytes& out,unsigned v) { out.append(reinterpret_cast<const char*>(&v),sizeof(v)); }
static unsigned getAt(const Bytes& b,size_t at) { unsigned v=0;assert(at+sizeof(v)<=b.size());std::memcpy(&v,b.data()+at,sizeof(v));return v; }
// A savegame section as saveImage lays it out, followed by the sentinel.
static Bytes section(const Bytes& image,int commands,unsigned digest,bool goodHash=true)
{ Bytes s;put(s,static_cast<unsigned>(image.size()));put(s,goodHash?fnv(image):fnv(image)+1);put(s,static_cast<unsigned>(commands));put(s,digest);s+=image;put(s,static_cast<unsigned>(SENTINEL));return s; }
// Loads a section into a new game. Whatever the outcome, the sentinel must
// be the next thing in the stream, and nothing may be left after it.
static bool load(const Bytes& bytes)
{ newGame();FDataStreamBase in(bytes);bool const ok=DB.loadImage(&in);
  int next=0;in.Read(&next);assert(next==SENTINEL);assert(in.left()==0&&in.m_iOverruns==0);
  assert(ok==DB.isValid()); if(!ok) assert(DB.m_sqlite==NULL);
  return ok; }
static bool refused(const Bytes& image,const char* why)
{ if(load(section(image,7,7u))) return false; return logged(why); }
// A copy of image changed by SQL, as another program could have written it.
static Bytes withSql(const Bytes& image,const char* sql)
{ sqlite3* db=NULL;int rc=sqlite3_open(":memory:",&db);assert(rc==SQLITE_OK);
  unsigned char* p=static_cast<unsigned char*>(sqlite3_malloc64(image.size()));assert(p!=NULL);std::memcpy(p,image.data(),image.size());
  rc=sqlite3_deserialize(db,"main",p,static_cast<sqlite3_int64>(image.size()),static_cast<sqlite3_int64>(image.size()),SQLITE_DESERIALIZE_FREEONCLOSE|SQLITE_DESERIALIZE_RESIZEABLE);assert(rc==SQLITE_OK);
  char* err=NULL;rc=sqlite3_exec(db,sql,NULL,NULL,&err); if(rc!=SQLITE_OK) { std::cerr<<sql<<": "<<(err?err:"?")<<"\n";assert(false); }
  Bytes const out=imageOf(db);sqlite3_close(db);return out; }

// The game that the tests play: its row, three participants at the start,
// then, from step 1 on, colonies. Returns false at the first step that fails.
static bool play(int from,int to)
{ SQLGameData game;SQLParticipantData who;
  for(int step=from;step<to;step++) switch(step) {
   case 0: if(!game.registerGame("0123456789abcdef",SQL_RULESET_KEY,0)) return false;
           if(!who.add(static_cast<PlayerTypes>(0),"LEADER_A","CIVILIZATION_A",true,0)) return false;
           if(!who.add(static_cast<PlayerTypes>(1),"LEADER_B","CIVILIZATION_B",false,0)) return false;
           if(!who.add(static_cast<PlayerTypes>(2),"LEADER_C","CIVILIZATION_C",false,0)) return false;
           break;
   case 1: if(!who.add(static_cast<PlayerTypes>(3),"LEADER_D","CIVILIZATION_D",false,120)) return false;
           if(!who.setParent(static_cast<PlayerTypes>(3),static_cast<PlayerTypes>(0),120)) return false;
           break;
   case 2: if(!who.add(static_cast<PlayerTypes>(4),"LEADER_E","CIVILIZATION_E",false,180)) return false;
           if(!who.setParent(static_cast<PlayerTypes>(4),static_cast<PlayerTypes>(3),180)) return false;
           break;
   // Slot 1 is used again (its first holder is gone), by a colony of the colony's colony.
   case 3: if(!who.add(static_cast<PlayerTypes>(1),"LEADER_F","CIVILIZATION_F",false,240)) return false;
           if(!who.setParent(static_cast<PlayerTypes>(1),static_cast<PlayerTypes>(4),240)) return false;
           break;
   default: assert(false); }
  return true; }
static const int STEPS=4;

static void records()
{
 SQLGameData game;SQLParticipantData who;
 // The ID: 16 hexadecimal digits, and another one when any of the four numbers differs.
 { std::set<std::string> ids;
   for(int i=0;i<5;i++) { unsigned v[4]={1000,2000,3000,4000}; if(i>0) v[i-1]++; ids.insert(SQLGameData::makeGameID(v[0],v[1],v[2],v[3]).c_str()); }
   assert(ids.size()==5);
   for(std::set<std::string>::const_iterator it=ids.begin();it!=ids.end();++it) { assert(it->size()==16);assert(it->find_first_not_of("0123456789abcdef")==std::string::npos); }
   assert(SQLGameData::makeGameID(0,0,0,0)!=SQLGameData::makeGameID(0,0,0,1));
   assert(SQLGameData::makeGameID(1,2,3,4)==SQLGameData::makeGameID(1,2,3,4));
   assert(SQLGameData::makeGameID(1,2,3,4)!=SQLGameData::makeGameID(4,3,2,1)); }
 // Without a database: nothing is written and nothing fails loudly.
 assert(DB.uninit());int const before=g_iFailedAsserts;
 assert(!game.isRegistered());assert(!game.registerGame("0123456789abcdef","m",0));assert(game.queryGameID().empty());
 assert(!who.add(static_cast<PlayerTypes>(0),"LEADER_A","CIVILIZATION_A",true,0));assert(who.query(static_cast<PlayerTypes>(0))==-1);
 assert(!who.setParent(static_cast<PlayerTypes>(1),static_cast<PlayerTypes>(0),0));
 assert(g_iFailedAsserts==before&&DB.getNumCommandsExecuted()==0);
 // Before the game has its row, nobody is added: the caller adds everyone then.
 newGame();
 assert(!who.add(static_cast<PlayerTypes>(0),"LEADER_A","CIVILIZATION_A",true,0));
 assert(!who.setParent(static_cast<PlayerTypes>(1),static_cast<PlayerTypes>(0),0));
 assert(DB.getNumCommandsExecuted()==0&&text("SELECT count(*) FROM Participant;")=="0");
 // The game.
 assert(play(0,STEPS));
 assert(game.isRegistered());assert(game.queryGameID()=="0123456789abcdef");
 assert(text("SELECT iSingleton || ':' || szGameID || ':' || szRulesetKey || ':' || iStartTurn FROM Game;")=="1:0123456789abcdef:" SQL_RULESET_KEY ":0");
 assert(text(PARTICIPANTS)=="0:0:LEADER_A:CIVILIZATION_A:1:-:0:0;1:1:LEADER_B:CIVILIZATION_B:0:-:0:0;2:2:LEADER_C:CIVILIZATION_C:0:-:0:0;"
   "3:3:LEADER_D:CIVILIZATION_D:0:0:1:120;4:4:LEADER_E:CIVILIZATION_E:0:3:2:180;5:1:LEADER_F:CIVILIZATION_F:0:4:3:240");
 // A slot stands for the participant that holds it now.
 assert(who.query(static_cast<PlayerTypes>(0))==0&&who.query(static_cast<PlayerTypes>(1))==5&&who.query(static_cast<PlayerTypes>(4))==4&&who.query(static_cast<PlayerTypes>(9))==-1);
 int const commands=DB.getNumCommandsExecuted();assert(commands==1+6+3);
 // What must not happen, does not, and leaves the rows as they are.
 std::string const rows=text(PARTICIPANTS);
 assert(!game.registerGame("fedcba9876543210","m",5));                                            // a second game row
 assert(!who.setParent(static_cast<PlayerTypes>(9),static_cast<PlayerTypes>(0),240));              // nobody in the child's slot
 assert(!who.setParent(static_cast<PlayerTypes>(2),static_cast<PlayerTypes>(9),240));              // nobody in the parent's slot
 assert(!who.setParent(static_cast<PlayerTypes>(1),static_cast<PlayerTypes>(1),240));              // its own parent
 assert(!who.setParent(static_cast<PlayerTypes>(0),static_cast<PlayerTypes>(3),240));              // a parent that joined later
 assert(!who.setParent(static_cast<PlayerTypes>(1),static_cast<PlayerTypes>(0),240));              // a second parent (5, the newest, joined on 240)
 assert(!who.setParent(static_cast<PlayerTypes>(1),static_cast<PlayerTypes>(0),241));              // not the colony of this turn
 { int const asserts=g_iFailedAsserts;
   assert(!who.add(static_cast<PlayerTypes>(6),"LEADER_\xC9","CIVILIZATION_G",false,300));         // not UTF-8: refused as a command
   assert(!who.add(static_cast<PlayerTypes>(6),"","CIVILIZATION_G",false,300));                    // an empty key: refused by the table
   assert(g_iFailedAsserts==asserts+1); }
 assert(text(PARTICIPANTS)==rows);assert(text("SELECT count(*) FROM Game;")=="1");
 // Only the last of these reached the database as a command (and failed
 // there); the others were turned down before, so the digest does not hold them.
 assert(DB.getNumCommandsExecuted()==commands+1);
 assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
 // Every command of the DLL prepares against the schema of the DLL, uses
 // named parameters only, and none of them may arrive from the network yet.
 for(int i=0;i<NUM_SQLCOMMAND_TYPES;i++)
 { const SQLCommandInfo* info=CvSQLCommand::getInfo(static_cast<SQLCommandTypes>(i));assert(info!=NULL);
   sqlite3_stmt* s=NULL;const char* tail=NULL;int rc=sqlite3_prepare_v2(raw(),info->szSQL,-1,&s,&tail);
   if(rc!=SQLITE_OK) { std::cerr<<info->szKey<<": "<<sqlite3_errmsg(raw())<<"\n";assert(false); }
   assert(tail!=NULL&&*tail=='\0');assert(!sqlite3_stmt_readonly(s));
   assert(sqlite3_bind_parameter_count(s)==info->iNumParams);
   for(int j=0;j<info->iNumParams;j++) assert(sqlite3_bind_parameter_index(s,info->aParams[j].szName)>0);
   sqlite3_finalize(s);assert(!info->bNetwork);
   // XANA: 12-21-2026 (Claude) No command needs a table or an index that SQLite makes for
   // the length of the statement, or a sorter: the temp store is a part of the library that
   // the game's connection does not use. (A co-routine needs none of these.)
   { std::string const explain=std::string("EXPLAIN ")+info->szSQL;sqlite3_stmt* e=NULL;rc=sqlite3_prepare_v2(raw(),explain.c_str(),-1,&e,NULL);assert(rc==SQLITE_OK);int opcodes=0;
     while(sqlite3_step(e)==SQLITE_ROW) { std::string const op=reinterpret_cast<const char*>(sqlite3_column_text(e,1));opcodes++;
       if(op=="OpenEphemeral"||op=="OpenAutoindex"||op=="SorterOpen"||op=="OpenPseudo") { std::cerr<<info->szKey<<": "<<op<<"\n";assert(false); } }
     sqlite3_finalize(e);assert(opcodes>5); } }
 // XANA: 12-21-2026 (Claude) Nor does any read of CvSQLStructs.cpp: the same four, for every SELECT
 // that the file holds (the driver writes their texts into test_reads.h; a read is not in the command table).
 { static const char* const reads[]={
#include "test_reads.h"
   };
   size_t const count=sizeof(reads)/sizeof(reads[0]);assert(count>=20);
   for(size_t k=0;k<count;k++)
   { std::string const explain=std::string("EXPLAIN ")+reads[k];sqlite3_stmt* e=NULL;
     if(sqlite3_prepare_v2(raw(),explain.c_str(),-1,&e,NULL)!=SQLITE_OK) { std::cerr<<reads[k]<<": "<<sqlite3_errmsg(raw())<<"\n";assert(false); }
     int opcodes=0;
     while(sqlite3_step(e)==SQLITE_ROW) { std::string const op=reinterpret_cast<const char*>(sqlite3_column_text(e,1));opcodes++;
       if(op=="OpenEphemeral"||op=="OpenAutoindex"||op=="SorterOpen"||op=="OpenPseudo") { std::cerr<<reads[k]<<": "<<op<<"\n";assert(false); } }
     sqlite3_finalize(e);assert(opcodes>5); } }
 assert(NUM_SQLCOMMAND_TYPES==37);   // XANA: 12-21-2026 (Claude) 8 until then (XANA: 12-23-2026 (Claude) 22 until the fourteen of the seed; XANA: 01-01-2027 (Claude) 36 until the Match)
 // XANA: 01-01-2027 (Claude) The command of the Match is the newest: behind the seed's, so that every older command has
 // the number that it had. One text, stored as NULL if it is empty or the word NONE; never from the network.
 { assert(SQLCOMMAND_SETTINGS_SET_MATCH==SQLCOMMAND_SEED_INFO_SET_LEFT_OUT+1&&SQLCOMMAND_SETTINGS_SET_MATCH==NUM_SQLCOMMAND_TYPES-1);
   const SQLCommandInfo* const info=CvSQLCommand::getInfo(SQLCOMMAND_SETTINGS_SET_MATCH);assert(info!=NULL);
   assert(std::string(info->szKey)=="SettingsSetMatch"&&std::string(info->szSQL)=="UPDATE GameSettings SET szMatch = nullif(nullif(:szMatch, ''), 'NONE');");
   assert(!info->bNetwork&&info->iNumParams==1&&std::string(info->aParams[0].szName)==":szMatch"&&info->aParams[0].eType==SQLPARAM_TEXT);
   for(int i=0;i<NUM_SQLCOMMAND_TYPES-1;i++) assert(std::string(CvSQLCommand::getInfo(static_cast<SQLCommandTypes>(i))->szKey)!="SettingsSetMatch"); }
 // A colony whose own row could not be added. The newest row of its slot is
 // then that of a dead former holder, which must not become a colony.
 { newGame();assert(game.registerGame("0123456789abcdef","m",0));
   assert(who.add(static_cast<PlayerTypes>(0),"LEADER_A","CIVILIZATION_A",true,0));assert(who.add(static_cast<PlayerTypes>(1),"LEADER_B","CIVILIZATION_B",false,0));
   int const asserts=g_iFailedAsserts;
   assert(!who.add(static_cast<PlayerTypes>(1),"LEADER_\xC9","CIVILIZATION_C",false,50));assert(g_iFailedAsserts==asserts+1);
   assert(!who.setParent(static_cast<PlayerTypes>(1),static_cast<PlayerTypes>(0),50));             // the former holder is the newest, but joined on turn 0
   assert(who.add(static_cast<PlayerTypes>(2),"LEADER_D","CIVILIZATION_D",false,0));
   assert(!who.add(static_cast<PlayerTypes>(2),"LEADER_\xC9","CIVILIZATION_E",false,0));
   assert(!who.setParent(static_cast<PlayerTypes>(1),static_cast<PlayerTypes>(0),0));              // same turn, and not the newest (that is slot 2's)
   // (Not covered: a former holder that joined on this same turn and is still
   // the newest. Its slot would have to be free again within the turn.)
   assert(text(PARTICIPANTS)=="0:0:LEADER_A:CIVILIZATION_A:1:-:0:0;1:1:LEADER_B:CIVILIZATION_B:0:-:0:0;2:2:LEADER_D:CIVILIZATION_D:0:-:0:0"); }
 assert(DB.uninit());
 std::cout<<"game and participant records: passed\n";
}

// The two functions as CvGame.cpp has them.
static void gameSetup()
{
 // Slots 0 to 4: the human, an AI, a slot whose player is not alive, the human
 // of a game in AI Auto Play (isHuman is off then), another AI. Then a minor
 // civ and the barbarians, both alive and neither of them a participant.
 g_testPlayers.clear();
 g_testPlayers.push_back(CvPlayer(0,0,0,true,true,false));g_testPlayers.push_back(CvPlayer(1,1,1,true,false,false));
 g_testPlayers.push_back(CvPlayer(2,2,2,false,false,false));g_testPlayers.push_back(CvPlayer(3,3,3,true,false,true));
 g_testPlayers.push_back(CvPlayer(4,4,4,true,false,false));
 g_testPlayers.push_back(CvPlayer(5,0,0,true,false,false,false));g_testPlayers.push_back(CvPlayer(6,0,0,true,false,false,false));
 SQLGameData game;
 // Without a database: nothing happens.
 assert(DB.uninit());int const asserts=g_iFailedAsserts;gDLL->m_log.clear();
 g_game.registerInDatabase();g_game.recordParticipant(g_testPlayers[0]);assert(g_iFailedAsserts==asserts&&gDLL->m_log.empty());
 // The game has been set up.
 newGame();g_game.m_iStartTurn=5;g_game.m_iTurn=5;g_game.registerInDatabase();
 std::string const id=game.queryGameID().c_str();
 assert(id==SQLGameData::makeGameID(2000,1000,11,22).c_str());                              // clock high, clock low, map seed, sync seed
 assert(text("SELECT szGameID || ':' || szRulesetKey || ':' || iStartTurn FROM Game;")==id+":" SQL_RULESET_KEY ":5");
 assert(text(PARTICIPANTS)=="0:0:LEADER_A:CIVILIZATION_A:1:-:0:5;1:1:LEADER_B:CIVILIZATION_B:0:-:0:5;2:3:LEADER_D:CIVILIZATION_D:1:-:0:5;3:4:LEADER_E:CIVILIZATION_E:0:-:0:5");
 // 25 commands, all for this game. The game, a row, name and personality for each of the
 // four, control for two human players, and ten settings commands (no options or victories).
 assert(DB.getNumCommandsExecuted()==25);assert(logged("game registered: thread 1"));assert(lastLog().find("rows Game|Participant|War 1|4|0, ")!=std::string::npos);
 assert(loggedBefore("seed: none (no archive file): thread 1")&&text("SELECT count(*) FROM SeedInfo;")=="0");
 Seed::Counts const& counts=g_game.getLoopHistory().kCounts;
 assert(g_game.getLoopHistoryState()=="NO_FILE"&&counts.iGamesAsked==10&&counts.iMinTurns==10&&counts.iGamesSeen==0);
 // The registered game and the empty database both occupy 40 pages in schema 7.
 assert(imageOf(raw()).size()==40*1024);
 // Called again (it is not, but a savegame brings its rows along): nothing changes.
 { int const asserts=g_iFailedAsserts;Bytes const image=imageOf(raw());g_game.registerInDatabase();
   assert(imageOf(raw())==image&&DB.getNumCommandsExecuted()==25&&g_iFailedAsserts==asserts); }
 // A colony joins on turn 90 in the slot that was free, and gets its parent.
 g_testPlayers[2]=CvPlayer(2,2,2,true,false,false);g_game.m_iTurn=90;g_game.recordParticipant(g_testPlayers[2]);
 assert(SQLParticipantData().setParent(static_cast<PlayerTypes>(2),static_cast<PlayerTypes>(1),90));
 assert(text("SELECT iParticipantID || ':' || iPlayerID || ':' || szLeaderKey || ':' || iParentParticipantID || ':' || iGeneration || ':' || iTurnJoined FROM Participant WHERE iParticipantID = 4;")=="4:2:LEADER_C:1:1:90");
 // Regenerate Map: the records start over, and the game is another one.
 assert(DB.reset());assert(!game.isRegistered());g_clock.dwLowDateTime=1001;g_game.m_iTurn=0;g_game.m_iStartTurn=0;g_game.registerInDatabase();
 assert(game.queryGameID()!=id.c_str());assert(text("SELECT count(*) FROM Participant;")=="5");
 // A player added before the game is registered is covered by the registration, not twice.
 assert(DB.reset());g_game.recordParticipant(g_testPlayers[0]);assert(DB.getNumCommandsExecuted()==0);
 g_game.registerInDatabase();assert(text("SELECT count(*) FROM Participant;")=="5");
 // A participant whose row cannot be written (here: a key that is not
 // UTF-8): the game gives up its database rather than map slots wrongly.
 { int const asserts=g_iFailedAsserts;g_game.m_iTurn=95;g_game.recordParticipant(CvPlayer(7,5,5,true,false,false));
   assert(g_iFailedAsserts==asserts+2);                                     // the refused command, and the giving up
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: a participant's row could not be written"));
   FDataStreamBase none;DB.saveImage(&none);assert(none.bytes().size()==4);
   g_game.recordParticipant(g_testPlayers[0]);g_game.registerInDatabase();assert(!DB.isValid()); }
 // Not single player: no database, so nothing to register.
 gameType(GAME_HOTSEAT_NEW);assert(!DB.reset());g_game.registerInDatabase();assert(game.queryGameID().empty());gameType(GAME_SP_NEW);
 assert(DB.uninit());
 std::cout<<"CvGame::registerInDatabase and recordParticipant: passed\n";
}

static void saveAndLoad()
{
 SQLParticipantData who;
 // The whole game, never saved.
 newGame();assert(play(0,STEPS));
 Bytes const whole=imageOf(raw());std::string const rows=text(PARTICIPANTS);
 unsigned const digest=DB.getCommandDigest();int const commands=DB.getNumCommandsExecuted();
 // The same on a second database: the same bytes.
 newGame();assert(play(0,STEPS));assert(imageOf(raw())==whole&&DB.getCommandDigest()==digest);
 for(int saveAt=1;saveAt<=STEPS;saveAt++)
 {
  newGame();assert(play(0,saveAt));
  Bytes const image=imageOf(raw());unsigned const digestThen=DB.getCommandDigest();int const commandsThen=DB.getNumCommandsExecuted();
  gDLL->m_log.clear();FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);
  // The layout: size, hash, counter, digest, the image; then the caller's data.
  Bytes const bytes=save.bytes();
  assert(bytes.size()==16+image.size()+4);assert(image.size()%1024==0&&image.size()>=4096);
  assert(getAt(bytes,0)==image.size()&&getAt(bytes,4)==fnv(image)&&getAt(bytes,8)==static_cast<unsigned>(commandsThen)&&getAt(bytes,12)==digestThen);
  assert(bytes.substr(16,image.size())==image);assert(bytes==section(image,commandsThen,digestThen));
  assert(logged("saved: thread 1 (database opened by 1)"));
  // The numbers in the line, which the first run in the game compares
  { int size=-1,commandsLogged=-1;unsigned hash=0,digestLogged=0;
    assert(std::sscanf(lastLog().c_str()+lastLog().find("image "),"image %d bytes, hash %x, commands %d, digest %x",&size,&hash,&commandsLogged,&digestLogged)==4);
    assert(size==static_cast<int>(image.size())&&hash==fnv(image)&&commandsLogged==commandsThen&&digestLogged==digestThen); }
  // Saving changes nothing, and saving twice gives the same bytes.
  assert(imageOf(raw())==image);
  { FDataStreamBase again;DB.saveImage(&again);again.Write(SENTINEL);assert(again.bytes()==bytes); }
  // The game goes on after the save; then the player quits and loads.
  if(saveAt<STEPS) { assert(play(saveAt,STEPS));assert(imageOf(raw())==whole); }
  assert(DB.uninit());
  for(int twice=0;twice<2;twice++)
  { assert(load(bytes));assert(logged("loaded: thread 1"));
    { int size=-1,commandsLogged=-1;unsigned hash=0,digestLogged=0;
      assert(std::sscanf(lastLog().c_str()+lastLog().find("image "),"image %d bytes, hash %x, commands %d, digest %x",&size,&hash,&commandsLogged,&digestLogged)==4);
      assert(size==static_cast<int>(image.size())&&hash==fnv(image)&&commandsLogged==commandsThen&&digestLogged==digestThen); }
    assert(imageOf(raw())==image);                                       // the rows of the save, nothing later
    assert(DB.getCommandDigest()==digestThen&&DB.getNumCommandsExecuted()==commandsThen);
    assert(text("PRAGMA foreign_keys;")=="1"&&text("PRAGMA user_version;")==ver()&&text("PRAGMA page_size;")=="1024");
    { sqlite3_int64 limit=-1;assert(sqlite3_file_control(raw(),"main",SQLITE_FCNTL_SIZE_LIMIT,&limit)==SQLITE_OK);assert(limit==16*1024*1024); }
    { SQLiteTransaction t;assert(t.isValid());assert(t.commit()); }
    assert(who.query(static_cast<PlayerTypes>(0))==0);
    assert(play(saveAt,STEPS));
    assert(imageOf(raw())==whole&&text(PARTICIPANTS)==rows&&DB.getCommandDigest()==digest&&DB.getNumCommandsExecuted()==commands); }
 }
 // A game without a database is saved as such, and loads as such.
 { gameType(GAME_MP_NEW);assert(!DB.reset());FDataStreamBase none;DB.saveImage(&none);none.Write(SENTINEL);gameType(GAME_SP_NEW);
   assert(none.bytes().size()==8&&getAt(none.bytes(),0)==0);assert(logged("saved without a database"));
   assert(!load(none.bytes()));assert(logged("loaded without a database")); }
 // The image of a single-player save while the type read from the save is
 // another one (cannot happen with saves of this DLL; a section must be consumed anyway).
 { gameType(GAME_PBEM_LOAD);assert(!DB.reset());FDataStreamBase in(section(whole,commands,digest));
   assert(!DB.loadImage(&in));int next=0;in.Read(&next);assert(next==SENTINEL&&in.left()==0);gameType(GAME_SP_NEW);
   assert(!DB.isValid());assert(DB.m_sqlite==NULL);assert(logged("refused: no database in this game mode")); }
 // A single-player save loaded into a network game: while the save is read,
 // the type is still that of the save. The image loads; once the EXE has set
 // the session's type, the database is out of use and the next save has none.
 { gameType(GAME_SP_LOAD);assert(load(section(whole,commands,digest)));assert(DB.isValid());
   gameType(GAME_MP_LOAD);assert(!DB.isValid());SQLParticipantData who;int const count=DB.getNumCommandsExecuted();
   assert(!who.add(static_cast<PlayerTypes>(7),"LEADER_Z","CIVILIZATION_Z",false,400));assert(DB.getNumCommandsExecuted()==count);
   FDataStreamBase out;DB.saveImage(&out);assert(out.bytes().size()==4&&getAt(out.bytes(),0)==0);assert(logged("saved without a database: thread 1 (database opened by 1), game type 5,"));
   gameType(GAME_SP_NEW); }
 // Never save inside a transaction: reported, and saved without a database rather than with a wrong one.
 { newGame();assert(play(0,2));int const asserts=g_iFailedAsserts;
   { SQLiteTransaction t;assert(t.isActive());assert(DB.exec("UPDATE Participant SET iTurnJoined = 999;"));
     FDataStreamBase inside;DB.saveImage(&inside);assert(inside.bytes().size()==4&&getAt(inside.bytes(),0)==0); }
   assert(g_iFailedAsserts==asserts+1);
   FDataStreamBase after;DB.saveImage(&after);assert(getAt(after.bytes(),0)>0); }
 // Another thread than the one that opened the database: saved all the same,
 // named in every log line, and reported once.
 { newGame();int const asserts=g_iFailedAsserts;g_ulTestThread=2;
   FDataStreamBase other;DB.saveImage(&other);other.Write(SENTINEL);assert(g_iFailedAsserts==asserts+1);assert(logged("saved: thread 2 (database opened by 1)"));
   FDataStreamBase again;DB.saveImage(&again);assert(g_iFailedAsserts==asserts+1);assert(logged("saved: thread 2 (database opened by 1)"));
   g_ulTestThread=1;assert(load(other.bytes())); }
 assert(DB.uninit());
 std::cout<<"save, quit, load and continue: passed\n";
}

static void badImages()
{
 newGame();assert(play(0,STEPS));Bytes const good=imageOf(raw());size_t const pages=good.size()/1024;assert(pages>=4);
 int const commands=DB.getNumCommandsExecuted();unsigned const digest=DB.getCommandDigest();
 std::string const ddl=text("SELECT group_concat(sql, '; ') FROM sqlite_schema;");
 assert(load(section(good,commands,digest)));
 // The hash that is stored with the image.
 assert(!load(section(good,commands,digest,false)));assert(logged("refused: hash"));
 { Bytes b=good;b[good.size()-1]^=1;Bytes s=section(good,commands,digest);s.replace(16,good.size(),b);assert(!load(s));assert(logged("refused: hash")); }
 // From here on the hash matches: someone, or something, wrote these images.
 // Refused by the header, before SQLite sees them:
 assert(refused(Bytes(1024,'\0'),"refused: header"));assert(refused(Bytes(4096,'\xff'),"refused: header"));
 assert(refused(good.substr(0,(pages/2)*1024),"refused: header"));                              // cut to half the pages
 assert(refused(good.substr(0,good.size()-1),"refused: header"));                               // one byte short
 assert(refused(good.substr(0,1),"refused: header"));
 assert(refused(good+Bytes(1024,'\0'),"refused: header"));                                      // one page too many
 { Bytes b=good;b[3]='x';assert(refused(b,"refused: header")); }                                 // magic
 { Bytes b=good;b[16]=0x02;b[17]=0x00;assert(refused(b,"refused: header")); }                    // page size 512
 { Bytes b=good;b[18]=2;b[19]=2;assert(refused(b,"refused: header")); }                          // marked as WAL
 { Bytes b=good;b[59]=2;assert(refused(b,"refused: header")); }                                  // says UTF-16
 // A real UTF-16 database with the same tables, as sqlite3_open16 made them.
 { sqlite3* db=NULL;const unsigned short name[]={':','m','e','m','o','r','y',':',0};int rc=sqlite3_open16(name,&db);assert(rc==SQLITE_OK);
   rc=sqlite3_exec(db,("PRAGMA page_size = 1024; "+ddl+"; PRAGMA user_version = "+ver()+";").c_str(),NULL,NULL,NULL);assert(rc==SQLITE_OK);
   Bytes const utf16=imageOf(db);sqlite3_close(db);assert(utf16[59]==2);assert(refused(utf16,"refused: header")); }
 // Refused by what is in them:
 // A version above this DLL's (a newer DLL's save), and none at all.
 assert(refused(withSql(good,("PRAGMA user_version = "+ver(1)+";").c_str()),"refused: version"));
 // The tables of this version under the number of the one before: not what that version had.
 if(SQL_SCHEMA_VERSION>1) assert(refused(withSql(good,("PRAGMA user_version = "+ver(-1)+";").c_str()),"refused: content"));
 assert(refused(withSql(good,"PRAGMA user_version = 0;"),"refused: version"));
 assert(refused(withSql(good,"PRAGMA user_version = -1;"),"refused: version"));
 assert(refused(withSql(good,"CREATE TABLE Sneak (x);"),"refused: content"));
 assert(refused(withSql(good,"CREATE VIEW Sneak AS SELECT * FROM Game;"),"refused: content"));
 assert(refused(withSql(good,"CREATE TRIGGER Sneak AFTER INSERT ON Participant BEGIN DELETE FROM Game; END;"),"refused: content"));
 assert(refused(withSql(good,"DROP INDEX ParticipantSlot;"),"refused: content"));
 assert(refused(withSql(good,"PRAGMA foreign_keys = OFF; ALTER TABLE Participant ADD COLUMN szExtra TEXT;"),"refused: content"));
 assert(refused(withSql(good,"ALTER TABLE Game RENAME TO Games;"),"refused: content"));
 { Bytes b=good;b.replace(1024,1024,Bytes(1024,'\0'));assert(refused(b,"refused: content")); }   // page 2 wiped
 // Rows that the rules of the tables do not allow are a matter of content too,
 // but SQLite checks them only when asked: integrity_check does (CHECK, NOT NULL).
 assert(refused(withSql(good,"PRAGMA ignore_check_constraints = ON; UPDATE Participant SET bHumanAtJoin = 7 WHERE iParticipantID = 1;"),"refused: content"));
 // A parent that does not exist: integrity_check does not look at foreign keys, the loader does.
 // (Participant 5 is given a parent that satisfies every CHECK, and that parent is then removed.)
 assert(refused(withSql(good,"PRAGMA foreign_keys = OFF; UPDATE Participant SET iParentParticipantID = 2 WHERE iParticipantID = 5; DELETE FROM Participant WHERE iParticipantID = 2;"),"refused: content"));
 // Accepted: the same tables with other rows. The checks cannot know better.
 assert(load(section(withSql(good,"UPDATE Participant SET iTurnJoined = 1 WHERE iParticipantID = 5;"),commands,digest)));
 // A size that saveImage never writes: the section cannot be told from what
 // follows it. Reported; the game has no database.
 { int const asserts=g_iFailedAsserts;
   const int sizes[]={-1,-1024,32*1024*1024,0x7fffffff};
   for(int i=0;i<4;i++) { Bytes s;put(s,static_cast<unsigned>(sizes[i]));put(s,1u);put(s,2u);put(s,3u);
     newGame();FDataStreamBase in(s);assert(!DB.loadImage(&in));assert(!DB.isValid());assert(in.left()==0&&in.m_iOverruns==0);assert(logged("refused: size"));
     CvString e,d;bool problem=false;assert(DB.takeStatus(e,d,problem)&&problem); }                  // XANA: 12-18-2026 (Claude) a problem for the screen
   assert(g_iFailedAsserts==asserts+4); }
 // A larger image than this DLL takes (a later DLL may allow one): skipped,
 // and the savegame read on.
 { int const asserts=g_iFailedAsserts;Bytes big(16*1024*1024+1024,'\0');big.replace(0,good.size(),good);
   assert(!load(section(big,commands,digest)));assert(logged("refused: size"));assert(g_iFailedAsserts==asserts);
   CvString e,d;bool problem=false;assert(DB.takeStatus(e,d,problem)&&problem); }
 // No memory for the image: refused, the section read to its end.
 { newGame();FDataStreamBase in(section(good,commands,digest));              // (the section ends with the sentinel)
   sqlite3_int64 const limit=sqlite3_memory_used()+static_cast<sqlite3_int64>(good.size()/2);
   sqlite3_hard_heap_limit64(limit);assert(sqlite3_hard_heap_limit64(-1)==limit);   // (needs SQLite's memory statistics)
   bool const ok=DB.loadImage(&in);sqlite3_hard_heap_limit64(0);
   int next=0;in.Read(&next);assert(!ok&&next==SENTINEL&&in.left()==0&&in.m_iOverruns==0);
   assert(DB.m_sqlite==NULL);assert(logged("refused: out of memory"));
   CvString e,d;bool problem=false;assert(DB.takeStatus(e,d,problem)&&problem); }
 // A section that ends early (a cut-off savegame): refused, nothing read past the end is used.
 { Bytes s=section(good,commands,digest);s.resize(16+good.size()/2);newGame();FDataStreamBase in(s);assert(!DB.loadImage(&in));assert(!DB.isValid());assert(in.m_iOverruns>0); }
 // The connection that receives the image is in a transaction: SQLite refuses, the game has no database.
 { newGame();assert(DB.exec("BEGIN IMMEDIATE;"));FDataStreamBase in(section(good,commands,digest));assert(!DB.loadImage(&in));assert(!DB.isValid());assert(logged("refused: deserialize"));
   // XANA: 12-18-2026 (Claude) With SQLite's reason (5: SQLITE_BUSY), and a problem for the screen
   assert(lastLog().find(", SQLite error 5\n")!=std::string::npos);
   CvString e,d;bool problem=false;assert(DB.takeStatus(e,d,problem)&&problem&&d.find(" SQLite error 5 (database is locked).")!=std::string::npos); }
 // After any refusal, the next game has a database again.
 newGame();assert(play(0,STEPS));assert(imageOf(raw())==good);
 assert(DB.uninit());
 std::cout<<"images that must not be used: passed\n";
}

// XANA: 12-18-2026 Database status on screen (Claude)
// CvGame::showDatabaseStatus as CvGame.cpp has it, against a stand-in for the
// screen: what the player is told, when, of which kind and in which colour.
static std::vector<TestMessage>& screen() { return gDLL->UI().m_messages; }
static const int WAIT=8;                                           // updates before news is shown (STATUS_DELAY_UPDATES)
// Runs the game's updates until the pending news is on screen, and returns it
// as "<what happened and the state>|<image, error, threads>". The news is
// told once, at once, to the active player, in two lines of printable ASCII
// without the characters that the screen takes for markup.
static std::string shown(bool problem,bool major)
{ size_t const before=screen().size();assert(DB.isStatusPending());
  for(int i=0;i<WAIT;i++) { g_game.showDatabaseStatus();assert(screen().size()==before&&DB.isStatusPending()); }
  g_game.showDatabaseStatus();assert(screen().size()==before+2&&!DB.isStatusPending());
  TestMessage const event=screen()[before],details=screen()[before+1];
  const TestMessage* both[]={&event,&details};
  for(int i=0;i<2;i++)
  { TestMessage const& m=*both[i];
    assert(m.m_ePlayer==g_game.getActivePlayer()&&m.m_bForce&&m.m_iLength==-1);
    assert(m.m_eType==(major?MESSAGE_TYPE_MAJOR_EVENT:MESSAGE_TYPE_INFO));
    assert(m.m_eColor==(problem?TEST_COLOR_WARNING:NO_COLOR));
    assert(m.m_szText.size()<200); for(size_t c=0;c<m.m_szText.size();c++) { char const ch=m.m_szText[c];assert(ch>=32&&ch<127&&ch!='<'&&ch!='>'&&ch!='&'); } }
  g_game.showDatabaseStatus();assert(screen().size()==before+2);
  // The debugger was given the line that the log got.
  assert(!debugOutput().empty()&&debugOutput().back()==lastLog());
  // The second line begins with what tells one DLL from another: the SQLite
  // version, when the manager was compiled ("Mmm dd yyyy hh:mm:ss"), and
  // whether assertions are compiled in (not in this test build).
  std::string const head=std::string("SQLite ")+sqlite3_libversion()+", DLL of ",flag=", assertions off.";
  std::string const& d=details.m_szText;size_t const stamp=head.size();
  assert(d.compare(0,stamp,head)==0&&d.compare(stamp+20,flag.size(),flag)==0);
  assert(d[stamp+3]==' '&&d[stamp+6]==' '&&d[stamp+11]==' '&&d[stamp+14]==':'&&d[stamp+17]==':');
  return event.m_szText+"|"+d.substr(stamp+20+flag.size()); }
static std::string shown(bool problem) { return shown(problem,problem); }      // news: an ordinary message; a problem: a major event
// No news: updates show nothing.
static bool silent() { size_t const before=screen().size();bool const pending=DB.isStatusPending();for(int i=0;i<=WAIT;i++) g_game.showDatabaseStatus();return !pending&&screen().size()==before; }
// News that has to wait: any number of updates shows nothing and loses nothing.
static bool waits() { size_t const before=screen().size();for(int i=0;i<3*WAIT;i++) g_game.showDatabaseStatus();return DB.isStatusPending()&&screen().size()==before; }
static bool has(const std::string& line,const char* what) { return line.find(what)!=std::string::npos; }
// What the details say about the game's image as it is now, on one thread.
static std::string nowSaid() { Bytes const image=imageOf(raw());char said[96];std::sprintf(said,"| Image %d bytes, hash %08x. One thread (1).",static_cast<int>(image.size()),fnv(image));return said; }
static void statusOnScreen()
{
 char expect[300];
 std::string const one="| One thread (1).";
 gameType(GAME_SP_NEW);assert(DB.uninit());screen().clear();
 g_testPlayers.clear();g_testPlayers.push_back(CvPlayer(0,0,0,true,true,false));g_testPlayers.push_back(CvPlayer(1,1,1,true,false,false));
 g_testPlayers.push_back(CvPlayer(2,0,0,true,false,false,false));                              // a minor civ
 // A new database whose game has not been set up yet.
 // (An event that is not a save or a load reports the image as it is.)
 newGame();assert(shown(false)=="SQLite: new database. Database on: schema "+ver()+", game not registered yet, 0 participants, 0 commands."+nowSaid());
 assert(silent());
 // A new game: the registration is the news that the screen shows.
 newGame();g_game.m_iTurn=0;g_game.m_iStartTurn=0;g_game.registerInDatabase();
 std::string const id=SQLGameData().queryGameID().c_str();assert(id.size()==16);
 std::string const on=" Database on: schema "+ver()+", game "+id+", 2 participants, 18 commands.";
 assert(shown(false)=="SQLite: game registered (labels: XML)."+on+nowSaid());
 assert(silent());
 Bytes const image=imageOf(raw());
 std::sprintf(expect,"| Image %d bytes, hash %08x. One thread (1).",static_cast<int>(image.size()),fnv(image));
 std::string const imageSaid=expect;
 // The first save is told, later ones are not: they are in the log.
 FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);
 assert(shown(false)=="SQLite: saved."+on+imageSaid);
 { FDataStreamBase again;DB.saveImage(&again);assert(silent());assert(logged("saved: thread 1")); }
 // A log line that is not news leaves the screen alone. The debugger gets it.
 // It carries the size and hash of the image as it is: those of the save.
 DB.logState("savegame read",CvDatabaseManager::STATUS_LOG_ONLY);assert(silent());assert(logged("savegame read: thread 1"));assert(debugOutput().back()==lastLog());
 { int size=-1;unsigned hash=0;assert(std::sscanf(lastLog().c_str()+lastLog().find("image "),"image %d bytes, hash %x",&size,&hash)==2);
   assert(size==static_cast<int>(image.size())&&hash==fnv(image)); }
 // Inside a transaction the image is not whole: no numbers. Nor without a database.
 { SQLiteTransaction t;assert(t.isActive());assert(DB.exec("UPDATE Participant SET iTurnJoined = iTurnJoined;"));
   DB.logState("savegame read",CvDatabaseManager::STATUS_LOG_ONLY);assert(has(lastLog(),", image 0 bytes, hash 00000000, ")); }
 { Bytes const keep=save.bytes();assert(DB.uninit());DB.logState("savegame read",CvDatabaseManager::STATUS_LOG_ONLY);
   assert(logged("savegame read: thread 1")&&has(lastLog(),", image 0 bytes, hash 00000000, ")&&has(lastLog(),"rows Game|Participant|War -,"));assert(load(keep));(void)shown(false); }
 // Loaded: the size and the hash of the save. The "new database" of the
 // reset before the load is not shown: the latest news wins.
 assert(load(save.bytes()));assert(shown(false)=="SQLite: loaded."+on+imageSaid);
 // After a load, the first save is told again.
 { FDataStreamBase next;DB.saveImage(&next);assert(shown(false)=="SQLite: saved."+on+imageSaid);DB.saveImage(&next);assert(silent()); }

 // When the news is shown. It waits, and is not lost, while the screen
 // cannot show a message or the message would be dropped or shown twice:
 { FDataStreamBase again;assert(load(save.bytes()));
   TestGlobals::testGraphics()=false;assert(waits());TestGlobals::testGraphics()=true;             // the graphics are not up
   g_game.m_bFinalInitialized=false;assert(waits());g_game.m_bFinalInitialized=true;             // the game is still being set up
   g_game.m_eActive=NO_PLAYER;assert(waits());g_game.m_eActive=static_cast<PlayerTypes>(0);       // nobody to tell
   g_game.m_bInBetweenTurns=true;assert(waits());g_game.m_bInBetweenTurns=false;                 // not the human's turn
   g_game.m_eActive=static_cast<PlayerTypes>(1);assert(waits());g_game.m_eActive=static_cast<PlayerTypes>(0);   // an AI player
   g_game.m_bMultiPlayer=true;assert(waits());g_game.m_bMultiPlayer=false;                       // single player only
   // AI Auto Play in a Rise & Fall game: no message gets through.
   g_testPlayers[0]=CvPlayer(0,0,0,true,false,true);g_game.m_bRiseFall=true;assert(waits());g_game.m_bRiseFall=false;
   // AI Auto Play otherwise: only a major event gets through, so the news is
   // one, also in between turns (the human has no turn then).
   g_game.m_bInBetweenTurns=true;assert(shown(false,true)=="SQLite: loaded."+on+imageSaid);g_game.m_bInBetweenTurns=false;
   g_testPlayers[0]=CvPlayer(0,0,0,true,true,false); }
 // The first update of a new game makes an autosave before the registration
 // has been shown: the save does not take its place, and the next save is told.
 { newGame();g_game.registerInDatabase();
   FDataStreamBase autosave;DB.saveImage(&autosave);assert(logged("saved: thread 1"));
   assert(shown(false)=="SQLite: game registered (labels: XML)."+on+nowSaid());
   FDataStreamBase second;DB.saveImage(&second);assert(shown(false)=="SQLite: saved."+on+nowSaid());
   DB.saveImage(&second);assert(silent()); }
 // The same when the save comes from another thread: the registration first,
 // the thread at the next save.
 { newGame();g_game.registerInDatabase();g_ulTestThread=2;FDataStreamBase other;DB.saveImage(&other);g_ulTestThread=1;
   assert(shown(false)=="SQLite: game registered (labels: XML)."+on+nowSaid());
   g_ulTestThread=2;DB.saveImage(&other);g_ulTestThread=1;
   std::string const s=shown(true);assert(has(s,"SQLite: saved. Database on: ")&&has(s,". THREADS DIFFER: event 2, database 1, game 1.")); }
 // A database that could not be made, and then the autosave: the problem stays.
 { assert(!load(section(image,3,0u,false)));FDataStreamBase autosave;DB.saveImage(&autosave);assert(logged("saved without a database"));
   assert(has(shown(true),"SQLite: refused: hash. No database (game type 0).|"));
   DB.saveImage(&autosave);assert(shown(false)=="SQLite: saved without a database. No database (game type 0)."+one); }
 // A save by another thread than the one whose save has been told is told too
 // (the first save of a game is an autosave; a quick save might come from elsewhere).
 { newGame();(void)shown(false);FDataStreamBase first;DB.saveImage(&first);(void)shown(false);
   g_ulTestThread=2;FDataStreamBase quick;DB.saveImage(&quick);g_ulTestThread=1;
   std::string const s=shown(true);assert(has(s,"SQLite: saved. Database on: ")&&has(s,". THREADS DIFFER: event 2, database 1, game 1."));
   g_ulTestThread=2;DB.saveImage(&quick);g_ulTestThread=1;assert(silent());                          // that thread again: told already
   DB.saveImage(&quick);assert(has(shown(false),"SQLite: saved. Database on: "));DB.saveImage(&quick);assert(silent()); }
 // A problem that is waiting stays: what follows is mostly its consequence.
 { assert(!load(section(image,3,0u,false)));DB.logEvent("loaded a savegame from before the database",0,0,CvDatabaseManager::STATUS_NEWS);
   DB.logEvent("given up: a participant's row could not be written",0,0,CvDatabaseManager::STATUS_PROBLEM);
   assert(has(shown(true),"SQLite: refused: hash. No database (game type 0).|"));assert(silent());
   // The next game does not inherit it.
   assert(!load(section(image,3,0u,false)));newGame();assert(has(shown(false),"SQLite: new database.")); }
 // A save that leaves the database out is a problem at once, whatever is waiting.
 { newGame();g_game.registerInDatabase();int const asserts=g_iFailedAsserts;
   { SQLiteTransaction t;assert(t.isActive());assert(DB.exec("UPDATE Participant SET iTurnJoined = iTurnJoined;"));
     FDataStreamBase inside;DB.saveImage(&inside);assert(shown(true)=="SQLite: NOT saved: the database was inside a transaction."+on+one); }
   assert(g_iFailedAsserts==asserts+1); }
 // Later news restarts the wait, and the latest news is what is shown.
 { newGame();for(int i=0;i<WAIT;i++) g_game.showDatabaseStatus();                                 // the next update would show "new database"
   g_game.registerInDatabase();assert(has(shown(false),"SQLite: game registered (labels: XML).")); }

 // A refused image is a problem, and the game has no database.
 assert(!load(section(image,3,0u,false)));
 std::sprintf(expect,"SQLite: refused: hash. No database (game type 0).| Image %d bytes, hash %08x. One thread (1).",static_cast<int>(image.size()),fnv(image)+1);
 assert(shown(true)==expect);
 { FDataStreamBase none;DB.saveImage(&none);assert(shown(false)=="SQLite: saved without a database. No database (game type 0)."+one);
   DB.saveImage(&none);assert(silent()); }
 // A savegame that another thread writes: a problem, with the three threads
 // (the thread of the save, of the database, of the game).
 { newGame();(void)shown(false);g_ulTestThread=2;FDataStreamBase other;DB.saveImage(&other);g_ulTestThread=1;
   std::string const s=shown(true);assert(has(s,"SQLite: saved. Database on: ")&&has(s,". THREADS DIFFER: event 2, database 1, game 1."));
   // Not every save: once per game started or loaded.
   g_ulTestThread=2;DB.saveImage(&other);g_ulTestThread=1;assert(silent()); }
 // The game runs on another thread than the one that opened the database: said, and no problem by itself.
 { newGame();g_ulTestThread=3;std::string const s=shown(false);g_ulTestThread=1;assert(has(s,". THREADS DIFFER: event 1, database 1, game 3.")); }
 // XANA: 12-20-2026 (Claude) No game at all (the EXE resets the game before
 // it loads another one): a line for the log, nothing for the screen.
 { newGame();(void)shown(false);gameType(GAME_NONE);assert(!DB.reset());assert(logged("no game is set up: no database: thread 1 (database opened by 1), game type -1,"));
   assert(!DB.isStatusPending()&&silent());gameType(GAME_SP_NEW); }
 // Without a database, the thread that opened the last one says nothing.
 // (The screen shows nothing in a hotseat game; the manager makes the lines all the same.)
 { newGame();(void)shown(false);gameType(GAME_HOTSEAT_NEW);g_ulTestThread=4;assert(!DB.reset());
   assert(shown(false)=="SQLite: no database in this kind of game. No database (game type 6).| One thread (4).");
   g_ulTestThread=5;FDataStreamBase none;DB.saveImage(&none);none.Write(SENTINEL);g_ulTestThread=4;
   assert(shown(false)=="SQLite: saved without a database. No database (game type 6).| THREADS DIFFER: event 5, game 4.");
   g_ulTestThread=1;
   // Such a savegame, loaded.
   FDataStreamBase in(none.bytes());assert(!DB.loadImage(&in));assert(shown(false)=="SQLite: loaded without a database. No database (game type 6)."+one);
   // A single-player save in this kind of game: no fault of the savegame.
   FDataStreamBase single(save.bytes());assert(!DB.loadImage(&single));
   assert(shown(false)=="SQLite: refused: no database in this game mode. No database (game type 6)."+imageSaid);
   gameType(GAME_SP_NEW); }
 // A single-player save loaded into another kind of game: loaded while the
 // save is read, out of use once the EXE has announced the kind of game.
 { gameType(GAME_SP_LOAD);assert(load(save.bytes()));gameType(GAME_MP_LOAD);
   assert(shown(false)=="SQLite: loaded. Database out of use now (game type 5)."+imageSaid);gameType(GAME_SP_NEW); }
 // Saved inside a transaction: the savegame has no image. A problem, told every time.
 { newGame();g_game.registerInDatabase();(void)shown(false);{ FDataStreamBase first;DB.saveImage(&first);(void)shown(false); }
   int const asserts=g_iFailedAsserts;
   { SQLiteTransaction t;assert(t.isActive());assert(DB.exec("UPDATE Participant SET iTurnJoined = iTurnJoined;"));
     for(int twice=0;twice<2;twice++)
     { FDataStreamBase inside;DB.saveImage(&inside);assert(getAt(inside.bytes(),0)==0);
       assert(shown(true)=="SQLite: NOT saved: the database was inside a transaction."+on+one); } }
   assert(g_iFailedAsserts==asserts+2);
   // The next good save is told, as the first one after other news.
   FDataStreamBase after;DB.saveImage(&after);assert(has(shown(false),"SQLite: saved. Database on: ")); }
 // The game gives up its database (a participant that cannot be recorded).
 { newGame();g_game.registerInDatabase();(void)shown(false);int const asserts=g_iFailedAsserts;
   g_game.recordParticipant(CvPlayer(7,5,5,true,false,false));assert(g_iFailedAsserts==asserts+2&&!DB.isValid());
   assert(shown(true)=="SQLite: given up: a participant's row could not be written. Database out of use now (game type 0)."+one); }
 // Records that cannot be read when the event happens: a problem.
 { newGame();(void)shown(false);assert(DB.exec("DROP TABLE Participant;"));FDataStreamBase save;DB.saveImage(&save);
   assert(has(shown(true),("SQLite: saved. Database on: schema "+ver()+", game UNREADABLE, 0 commands.|").c_str())); }
 // A savegame can hold any 16 characters as the game's ID (the schema asks
 // for the length only). The screen gets none that it takes for markup.
 // (Here: markup, a control character, and a letter that is not ASCII.)
 { assert(load(section(withSql(image,"UPDATE Game SET szGameID = '<b>&\x01\xC3\xA9 16 chars!';"),3,0u)));
   std::string const s=shown(false);assert(has(s,("SQLite: loaded. Database on: schema "+ver()+", game ?b????? 16 chars!, 2 participants, 3 commands.|").c_str())); }
 // A database that cannot be closed (a statement is still in use) cannot be
 // replaced: said by reset and by init alike.
 { newGame();(void)shown(false);sqlite3_stmt* s=NULL;assert(sqlite3_prepare_v2(raw(),"SELECT 1;",-1,&s,NULL)==SQLITE_OK);
   assert(!DB.reset());assert(logged("no database: the previous one could not be closed"));
   assert(shown(true)=="SQLite: no database: the previous one could not be closed. No database (game type 0)."+one);
   assert(!DB.init());sqlite3_finalize(s);assert(DB.uninit()); }
 // A game that cannot be registered (here: a start turn that the table does
 // not allow): a problem, with SQLite's code for the failed command.
 { newGame();(void)shown(false);int const asserts=g_iFailedAsserts,turn=g_game.m_iStartTurn;g_game.m_iStartTurn=-1;g_game.registerInDatabase();g_game.m_iStartTurn=turn;
   assert(g_iFailedAsserts==asserts+1&&!DB.isValid());
   assert(shown(true)=="SQLite: no database: the game could not be registered. Database out of use now (game type 0).| SQLite error 275 (constraint failed). One thread (1)."); }
 // Showing the news runs no statement on the connection.
 { newGame();struct Count { static int seen(void* n,int,const char*,const char*,const char*,const char*) { ++*static_cast<int*>(n);return SQLITE_OK; } };
   int statements=0;sqlite3_set_authorizer(raw(),&Count::seen,&statements);(void)shown(false);sqlite3_set_authorizer(raw(),NULL,NULL);assert(statements==0); }
 // Showing the news makes no call to SQLite: it works in the middle of a
 // statement of the game, and leaves the next save alone.
 { newGame();sqlite3_stmt* s=NULL;assert(sqlite3_prepare_v2(raw(),"SELECT 1 UNION ALL SELECT 2;",-1,&s,NULL)==SQLITE_OK&&sqlite3_step(s)==SQLITE_ROW);
   sqlite3_int64 const before=sqlite3_total_changes64(raw());int const steps=sqlite3_stmt_status(s,SQLITE_STMTSTATUS_VM_STEP,0);
   assert(has(shown(false),"SQLite: new database."));
   assert(sqlite3_stmt_status(s,SQLITE_STMTSTATUS_VM_STEP,0)==steps&&sqlite3_total_changes64(raw())==before);
   assert(sqlite3_step(s)==SQLITE_ROW&&sqlite3_column_int(s,0)==2);sqlite3_finalize(s); }
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"the status on screen: passed\n";
}
// XANA: 12-18-2026 Database status on screen (Claude)

// XANA: 12-20-2026 War history in the game's database (Claude)
// The history of the game: the functions that CvTeam and CvGame call, as
// CvGame.cpp has them. (The calls themselves are in code that is not
// compiled here; the driver checks that they are where they belong.)
static PlayerTypes P(int slot) { return static_cast<PlayerTypes>(slot); }
static const char* const WARS="SELECT iWarID || ':' || iStartTurn || ':' || iDeclarerParticipantID || '>' || iTargetParticipantID || ':' || iDeclarerTeamID || '>' || iTargetTeamID"
  " || ':' || szCauseKey || ':' || szWarPlanKey || ':' || ifnull(iSponsorParticipantID, '-') || ':' || ifnull(iDeclarerUtility, '-') || '|' || ifnull(iTargetUtility, '-')"
  " || ':' || ifnull(iEndTurn, '-') || ':' || ifnull(szEndKey, '-') || ':' || ifnull(iLoserParticipantID, '-') FROM War ORDER BY iWarID;";
static std::string war(int id) { std::ostringstream q;q<<"SELECT * FROM ("<<std::string(WARS).substr(0,std::strlen(WARS)-1)<<") LIMIT 1 OFFSET "<<id<<";";return text(q.str().c_str()); }
// XANA: 12-21-2026 The game is archived when its ending is recorded (Claude)
// The archive file of the tests that end a game: a real file in the test's folder. Every game of this test has the
// same game ID (the test's clock stands still), and a file keeps the first record of a game: historyGame and
// autoPlayGame remove the file. The tests that write it say so: main sets SQL_ARCHIVE_WRITE to 0 for all others.
static const char* const ARCHIVE="endings.sqlite";
static void noArchive() { std::remove(ARCHIVE);std::remove((std::string(ARCHIVE)+"-journal").c_str()); }
static bool isFile(const char* name) { std::ifstream in(name,std::ios::binary);return in.good(); }
static Bytes bytesOf(const char* name) { std::ifstream in(name,std::ios::binary);assert(in.good());std::stringstream ss;ss<<in.rdbuf();return ss.str(); }
// What a connection of its own finds in the archive file: one value per row, the rows joined by ';'
static std::string archived(const char* sql)
{ sqlite3* db=NULL;int rc=sqlite3_open_v2(ARCHIVE,&db,SQLITE_OPEN_READONLY,NULL);assert(rc==SQLITE_OK);
  std::string s;bool const ok=textOf(db,sql,s);assert(ok);rc=sqlite3_close(db);assert(rc==SQLITE_OK);return s; }
// The size and the hash of the game's image as a line of the log has them
static std::string imageSaid(const std::string& line) { size_t const from=line.find(", image "),to=line.find(", commands ");assert(from!=std::string::npos&&to!=std::string::npos);return line.substr(from,to-from); }
// The archive file (which had no game) has the game of the database as its game 1, and the last line of the log
// says so. Table by table the file holds what the game's database holds: the row of the game with its ending and
// its settings, every participant with its names and with what it had at the end, and every other row. (A game
// of this DLL has no row from after its ending, so nothing is left out.) The file is sound, and the record hash
// is the one of these rows, as the log's line has it.
// XANA: 12-21-2026 (Claude) (step A14: apart from archiveHasGame, for a game that is archived when it is loaded)
static void fileHasGame()
{ if(!has(lastLog(),"; archived (game 1 of the file, record hash ")) { std::cerr<<lastLog()<<"\n";assert(false); }
  struct Rows { const char* columns;const char* game;const char* file; };
  const Rows rows[]={
    { "g.szGameID || ':' || g.szRulesetKey || ':' || g.iStartTurn || ':' || iEndTurn || ':' || szEndKey || ':' || ifnull(szVictoryKey, '-') || ':' || ifnull(iWinnerParticipantID, '-') || ':' || bExtended || ':' || iSessions",
      "Game AS g JOIN GameEnd USING (iSingleton)","Game AS g" },
    { "ifnull(iModID, '-') || '|' || ifnull(szModName, '-') || '|' || ifnull(szSeries, '-') || '|' || ifnull(szSeason, '-') || '|' || ifnull(szHandicapKey, '-') || '|' || ifnull(szAIHandicapKey, '-') || '|' || ifnull(szWorldSizeKey, '-')"
      " || '|' || ifnull(szClimateKey, '-') || '|' || ifnull(szSeaLevelKey, '-') || '|' || ifnull(szStartEraKey, '-') || '|' || ifnull(szGameSpeedKey, '-') || '|' || ifnull(szCalendarKey, '-') || '|' || ifnull(iStartYear, '-')"
      " || '|' || ifnull(szMapScriptName, '-') || '|' || ifnull(iMapWidth, '-') || '|' || ifnull(iMapHeight, '-') || '|' || ifnull(iMaxTurns, '-') || '|' || ifnull(bScenario, '-') || '|' || ifnull(bUWAI, '-') || '|' || ifnull(iMajorCivsAtStart, '-')"
      " || '|' || ifnull(szMatch, '-')",   // XANA: 01-01-2027 (Claude) the Match, as the other two labels
      "GameSettings","Game" },
    { "iOptionID || ':' || szOptionKey","GameOption ORDER BY iOptionID","GameOption ORDER BY iOptionID" },
    { "iVictoryID || ':' || szVictoryKey","GameVictory ORDER BY iVictoryID","GameVictory ORDER BY iVictoryID" },
    { "iToVersion || ':' || iFromVersion || ':' || iTurn","SchemaUpgrade ORDER BY iToVersion","SchemaUpgrade ORDER BY iToVersion" },
    { "p.iParticipantID || ':' || p.iPlayerID || ':' || p.szLeaderKey || ':' || p.szCivKey || ':' || p.bHumanAtJoin || ':' || ifnull(p.iParentParticipantID, '-') || ':' || p.iGeneration || ':' || p.iTurnJoined"
      " || ':' || ifnull(szLeaderName, '-') || '/' || ifnull(szCivName, '-') || ':' || ifnull(iScore, '-') || ':' || ifnull(bAlive, '-') || ':' || ifnull(iTeamLeaderParticipantID, '-') || ':' || ifnull(bAutoPlay, '-')",
      "Participant AS p LEFT JOIN ParticipantName USING (iParticipantID) LEFT JOIN ParticipantEnd USING (iParticipantID) ORDER BY p.iParticipantID","Participant AS p ORDER BY p.iParticipantID" },
    { "iPersonalityID || ':' || iParticipantID || ':' || iTurn || ':' || iWarsBefore || ':' || ifnull(szLeaderKey, '-') || '/' || ifnull(szPersonalityKey, '-')","ParticipantPersonality ORDER BY iPersonalityID","ParticipantPersonality ORDER BY iPersonalityID" },
    { "iControlID || ':' || iParticipantID || ':' || iTurn || ':' || iWarsBefore || ':' || szControlKey","ParticipantControl ORDER BY iControlID","ParticipantControl ORDER BY iControlID" },
    { "iParticipantID || ':' || iOtherParticipantID || ':' || iTurn || ':' || bInheritedWar","Contact ORDER BY iParticipantID, iOtherParticipantID","Contact ORDER BY iParticipantID, iOtherParticipantID" },
    { "w.iWarID || ':' || w.iStartTurn || ':' || w.iDeclarerParticipantID || ':' || w.iTargetParticipantID || ':' || w.szCauseKey || ':' || w.szWarPlanKey || ':' || ifnull(w.iSponsorParticipantID, '-') || ':' || ifnull(w.iDeclarerUtility, '-')"
      " || ':' || ifnull(w.iTargetUtility, '-') || ':' || ifnull(iAgainstParticipantID, '-') || ':' || ifnull(iDeclarerBaseUtility, '-') || ':' || ifnull(iTargetBaseUtility, '-') || ':' || ifnull(iDeclarerPersonalityID, '-')"
      " || ':' || ifnull(iAgainstPersonalityID, '-') || ':' || ifnull(w.iEndTurn, '-') || ':' || ifnull(w.szEndKey, '-') || ':' || ifnull(w.iLoserParticipantID, '-') || ':' || ifnull(w.iPersonalitiesBefore, '-')",
      "War AS w LEFT JOIN WarEvaluation USING (iWarID) ORDER BY w.iWarID","War AS w ORDER BY w.iWarID" },
    { "iEliminationID || ':' || iTurn || ':' || iParticipantID || ':' || szCauseKey || ':' || ifnull(iTakerParticipantID, '-') || ':' || ifnull(iScore, '-') || ':' || bConfirmed || ':' || ifnull(iPersonalitiesBefore, '-')","Elimination ORDER BY iEliminationID","Elimination ORDER BY iEliminationID" } };
  for(size_t i=0;i<sizeof(rows)/sizeof(rows[0]);i++)
  { std::string const had=text((std::string("SELECT ")+rows[i].columns+" FROM "+rows[i].game+";").c_str()),got=archived((std::string("SELECT ")+rows[i].columns+" FROM "+rows[i].file+";").c_str());
    if(got!=had||(i<2&&had.empty())) { std::cerr<<"the archive's rows "<<i<<": "<<got<<"\nthe game's: "<<had<<"\n";assert(false); } }
  assert(archived("SELECT count(*) || ':' || min(iArchiveID) || ':' || min(iGameSchemaVersion) || ':' || min(length(szRecordHash)) || ':' || min(iRecordHashVersion) || ':' || min(length(szArchivedUTC)) FROM Game;")=="1:1:"+ver()+":16:2:19");
  assert(archived("SELECT (SELECT count(*) FROM GameOption WHERE iArchiveID <> 1) + (SELECT count(*) FROM Participant WHERE iArchiveID <> 1) + (SELECT count(*) FROM War WHERE iArchiveID <> 1) + (SELECT count(*) FROM Contact WHERE iArchiveID <> 1);")=="0");
  assert(archived("PRAGMA integrity_check;")=="ok"&&archived("PRAGMA foreign_key_check;").empty()&&archived("PRAGMA application_id;")=="1131824961"&&archived("PRAGMA user_version;")=="3");   // XANA: 01-01-2027 (Claude) 3: the Match (2 until then)
  { sqlite3* db=NULL;int rc=sqlite3_open_v2(ARCHIVE,&db,SQLITE_OPEN_READONLY,NULL);assert(rc==SQLITE_OK);const char* failure="";
    bool const intact=CvDatabaseManager::isRecordIntact(db,1,failure);assert(intact);
    std::string hash;bool const read=textOf(db,"SELECT szRecordHash FROM Game;",hash);assert(read&&has(lastLog(),("record hash "+hash+")").c_str()));
    rc=sqlite3_close(db);assert(rc==SQLITE_OK); } }
// The game has just recorded its ending: the line before the last is the ending's, the last one the archive's, which
// begins with it and gives the same image; and the file has the game.
static void archiveHasGame()
{ size_t const n=gDLL->m_log.size();assert(n>=2);
  if(!has(lastLog(),"; archived (game 1 of the file, record hash ")) { std::cerr<<lastLog()<<"\n";assert(false); }
  assert(gDLL->m_log[n-2].find("sqlite.log: game ended: ")==0&&imageSaid(lastLog())==imageSaid(gDLL->m_log[n-2]));
  { std::string const ending=gDLL->m_log[n-2].substr(12,gDLL->m_log[n-2].find(": thread ")-12);assert(lastLog().find("sqlite.log: "+ending+"; archived (game 1 of the file, record hash ")==0); }
  fileHasGame(); }
// XANA: 12-21-2026 The game is archived when its ending is recorded (Claude)
// A registered game on turn 5: slots 0 (the human), 1, 3 (the human of a game
// in AI Auto Play) and 4 hold participants 0 to 3; slot 2 is free, 5 is a
// minor civ and 6 the barbarians. The registration has been shown.
static void historyGame()
{ g_testPlayers.clear();noArchive();   // XANA: 12-21-2026 (Claude) (no archive file from the game before)
  g_testPlayers.push_back(CvPlayer(0,0,0,true,true,false));g_testPlayers.push_back(CvPlayer(1,1,1,true,false,false));
  g_testPlayers.push_back(CvPlayer(2,2,2,false,false,false));g_testPlayers.push_back(CvPlayer(3,3,3,true,false,true));
  g_testPlayers.push_back(CvPlayer(4,4,4,true,false,false));
  g_testPlayers.push_back(CvPlayer(5,0,0,true,false,false,false));g_testPlayers.push_back(CvPlayer(6,0,0,true,false,false,false));
  g_game.m_eGameState=GAMESTATE_ON;   // XANA: 12-21-2026 (Claude) the game is running, whatever the test before has left
  // XANA: 12-23-2026 The seed of a new game (Claude) The registration asks once for the path of the archive file, for the
  // game's seed (there is no file: noArchive). The tests that use this game count the lookups that an ending or a load
  // causes, so the registration's own is taken off again.
  int const lookups=g_iPathLookups,folders=g_iPathFolders;
  newGame();g_game.m_iStartTurn=5;g_game.m_iTurn=5;g_game.registerInDatabase();assert(DB.getNumCommandsExecuted()==25);(void)shown(false);
  assert(g_iPathLookups==lookups+1&&g_iPathFolders==folders&&g_game.getLoopHistoryState()=="NO_FILE"&&text("SELECT count(*) FROM SeedInfo;")=="0");g_iPathLookups=lookups; }
// The call for a war that a team declared directly, with a plan for total war
static void declare(int from,int on) { g_game.recordWar(P(from),P(on),from,on,true,false,false,NO_PLAYER,WARPLAN_TOTAL,MIN_INT,MIN_INT); }
// What must not be written is not: no command, no log line, no failed assertion, the same bytes.
struct Untouched { Bytes image;int commands,asserts;size_t lines;
 Untouched():image(DB.isValid()?imageOf(raw()):Bytes()),commands(DB.getNumCommandsExecuted()),asserts(g_iFailedAsserts),lines(gDLL->m_log.size()) {}
 bool still()const { return (DB.isValid()?imageOf(raw()):Bytes())==image&&DB.getNumCommandsExecuted()==commands&&g_iFailedAsserts==asserts&&gDLL->m_log.size()==lines; } };
static void wars()
{
 gameType(GAME_SP_NEW);
 // Without a database, and in the setup of a game (before its row exists): nothing.
 { assert(DB.uninit());Untouched none;assert(!g_game.isRecordingHistory());declare(0,1);assert(none.still()); }
 { newGame();Untouched setup;assert(!g_game.isRecordingHistory());declare(0,1);assert(setup.still());
   assert(!SQLWarData().add(5,P(0),P(1),0,1,"DIRECT","TOTAL",NO_PLAYER)&&setup.still()&&SQLWarData().queryNewest()==-1); }
 historyGame();assert(g_game.isRecordingHistory());
 // (The flag is false only before the game is registered; asked all the same.)
 { g_game.m_bFinalInitialized=false;Untouched early;assert(!g_game.isRecordingHistory());declare(0,1);assert(early.still());g_game.m_bFinalInitialized=true; }
 // A war: one command, one row, one line for the log and the debugger, nothing for the screen.
 declare(0,1);
 assert(text(WARS)=="0:5:0>1:0>1:DIRECT:TOTAL:-:-|-:-:-:-");assert(DB.getNumCommandsExecuted()==25+1);
 assert(logged("war 0: slot 0 on 1, turn 5, DIRECT TOTAL, utility none|none: thread 1 (database opened by 1), game type 0, image "));assert(debugOutput().back()==lastLog());assert(silent());
 { int size=-1;unsigned hash=0;assert(std::sscanf(lastLog().c_str()+lastLog().find("image "),"image %d bytes, hash %x",&size,&hash)==2);
   Bytes const image=imageOf(raw());assert(size==static_cast<int>(image.size())&&hash==fnv(image)); }
 assert(SQLWarData().queryNewest()==0);
 // How a war came about. A follower is a follower whatever else is said of it;
 // then a random event, a sponsor, the war queue.
 g_game.m_iTurn=40;
 g_game.recordWar(P(3),P(4),3,4,false,true,true,P(0),WARPLAN_DOGPILE,MIN_INT,MIN_INT);assert(war(1)=="1:40:2>3:3>4:FOLLOWER:DOGPILE:0:-|-:-:-:-");
 g_game.recordWar(P(4),P(3),4,3,true,true,true,P(1),WARPLAN_LIMITED,MIN_INT,MIN_INT);assert(war(2)=="2:40:3>2:4>3:EVENT:LIMITED:1:-|-:-:-:-");   // (a second war of the pair is a second row)
 g_game.recordWar(P(1),P(3),1,3,true,true,false,P(4),WARPLAN_LIMITED,MIN_INT,MIN_INT);assert(war(3)=="3:40:1>2:1>3:HIRED:LIMITED:3:-|-:-:-:-");
 g_game.recordWar(P(1),P(4),1,4,true,true,false,NO_PLAYER,WARPLAN_ATTACKED,MIN_INT,MIN_INT);assert(war(4)=="4:40:1>3:1>4:QUEUED:ATTACKED:-:-|-:-:-:-");
 // A sponsor without a participant (it cannot be told from here who that is): none named.
 g_game.recordWar(P(0),P(3),0,3,true,false,false,P(9),WARPLAN_TOTAL,MIN_INT,MIN_INT);assert(war(5)=="5:40:0>2:0>3:HIRED:TOTAL:-:-|-:-:-:-");
 assert(logged("war 5: slot 0 on 3, turn 40, HIRED TOTAL, utility none|none: thread 1"));assert(has(lastLog(),", rows Game|Participant|War 1|4|6, SQLite error 0\n"));
 // Every war plan has its key, and a number that is none of them too (Python can pass any).
 { const char* const keys[]={"NONE","ATTACKED_RECENT","ATTACKED","PREPARING_LIMITED","PREPARING_TOTAL","LIMITED","TOTAL","DOGPILE","UNKNOWN","UNKNOWN"};
   const int plans[]={NO_WARPLAN,WARPLAN_ATTACKED_RECENT,WARPLAN_ATTACKED,WARPLAN_PREPARING_LIMITED,WARPLAN_PREPARING_TOTAL,WARPLAN_LIMITED,WARPLAN_TOTAL,WARPLAN_DOGPILE,NUM_WARPLAN_TYPES,-7};
   for(int i=0;i<10;i++) { g_game.recordWar(P(4),P(0),4,0,true,false,false,NO_PLAYER,static_cast<WarPlanTypes>(plans[i]),MIN_INT,MIN_INT);
     std::ostringstream q;q<<"SELECT szWarPlanKey FROM War WHERE iWarID = "<<(6+i)<<";";assert(text(q.str().c_str())==keys[i]); } }
 assert(text("SELECT count(*) FROM War;")=="16"&&DB.getNumCommandsExecuted()==25+16);
 // Not recorded: a side without a participant (a free slot, a minor civ, the
 // barbarians, nobody), one side twice, one team twice, no team.
 { Untouched skipped;
   declare(2,1);declare(1,2);declare(5,1);declare(1,6);declare(-1,1);declare(1,-1);declare(1,1);
   g_game.recordWar(P(0),P(1),3,3,true,false,false,NO_PLAYER,WARPLAN_TOTAL,MIN_INT,MIN_INT);g_game.recordWar(P(1),P(1),1,3,true,false,false,NO_PLAYER,WARPLAN_TOTAL,MIN_INT,MIN_INT);
   g_game.recordWar(P(0),P(1),-1,1,true,false,false,NO_PLAYER,WARPLAN_TOTAL,MIN_INT,MIN_INT);g_game.recordWar(P(0),P(1),0,-1,true,false,false,NO_PLAYER,WARPLAN_TOTAL,MIN_INT,MIN_INT);
   assert(skipped.still()); }
 // A slot that is used again stands for its new holder (a colony in slot 2,
 // and slot 1 after its first holder is gone).
 g_game.m_iTurn=90;g_testPlayers[2]=CvPlayer(2,2,2,true,false,false);g_game.recordParticipant(g_testPlayers[2]);g_game.recordParticipant(CvPlayer(1,4,4,true,false,false));
 g_game.recordWar(P(2),P(1),2,1,true,false,false,NO_PLAYER,WARPLAN_LIMITED,MIN_INT,MIN_INT);assert(war(16)=="16:90:4>5:2>1:DIRECT:LIMITED:-:-|-:-:-:-");
 assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
 // What the war was worth to each side: a second command, only if there is a
 // value. No value is NULL, never 0; 0 and negative numbers are values.
 { g_game.m_iTurn=95;int const before=DB.getNumCommandsExecuted();
   g_game.recordWar(P(0),P(4),0,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,37,-12);assert(war(17)=="17:95:0>3:0>4:DIRECT:TOTAL:-:37|-12:-:-:-");
   assert(DB.getNumCommandsExecuted()==before+2);assert(logged("war 17: slot 0 on 4, turn 95, DIRECT TOTAL, utility 37|-12: thread 1"));assert(silent());
   g_game.recordWar(P(4),P(0),4,0,true,false,false,NO_PLAYER,WARPLAN_LIMITED,MIN_INT,0);assert(war(18)=="18:95:3>0:4>0:DIRECT:LIMITED:-:-|0:-:-:-");
   assert(logged("war 18: slot 4 on 0, turn 95, DIRECT LIMITED, utility none|0: thread 1"));
   g_game.recordWar(P(0),P(4),0,4,true,false,false,P(1),WARPLAN_LIMITED,-2147483647,MIN_INT);assert(war(19)=="19:95:0>3:0>4:HIRED:LIMITED:5:-2147483647|-:-:-:-");   // (slot 1 has its second holder)
   assert(DB.getNumCommandsExecuted()==before+6);
   g_game.recordWar(P(0),P(4),0,4,true,false,false,NO_PLAYER,WARPLAN_LIMITED,MIN_INT,MIN_INT);assert(DB.getNumCommandsExecuted()==before+7);
   assert(text("SELECT typeof(iDeclarerUtility) || typeof(iTargetUtility) FROM War WHERE iWarID >= 17 ORDER BY iWarID;")=="integerinteger;nullinteger;integernull;nullnull"); }
 // A long line reaches the log whole (the screen's text is shorter; this is not for the screen).
 { g_game.recordParticipant(CvPlayer(17,0,0,true,false,false));g_game.recordParticipant(CvPlayer(18,1,1,true,false,false));g_game.m_iTurn=12345;
   g_game.recordWar(P(17),P(18),17,18,false,false,false,NO_PLAYER,WARPLAN_PREPARING_LIMITED,-123456789,-987654321);
   assert(logged("war 21: slot 17 on 18, turn 12345, FOLLOWER PREPARING_LIMITED, utility -123456789|-987654321: thread 1 (database opened by 1), game type 0, image "));
   assert(lastLog().find(", SQLite error 0\n")==lastLog().size()-std::strlen(", SQLite error 0\n"));assert(silent()); }
 // Saved, played on, loaded: the wars of the save, and the game goes on as if never saved.
 { g_game.m_iTurn=100;Bytes const then=imageOf(raw());std::string const rows=text(WARS);
   FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);
   declare(0,4);Bytes const on=imageOf(raw());unsigned const digest=DB.getCommandDigest();int const commands=DB.getNumCommandsExecuted();
   assert(load(save.bytes()));assert(imageOf(raw())==then&&text(WARS)==rows);
   declare(0,4);assert(imageOf(raw())==on&&DB.getCommandDigest()==digest&&DB.getNumCommandsExecuted()==commands); }
 // A row that cannot be written although everything is in place (here a
 // trigger stands in for a full database): the game gives up its database.
 { historyGame();declare(0,1);assert(DB.exec("CREATE TRIGGER NoWar BEFORE INSERT ON War BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   int const asserts=g_iFailedAsserts;declare(1,0);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: a war could not be recorded: thread 1"));assert(has(lastLog(),", SQLite error 1811\n"));
   assert(shown(true)=="SQLite: given up: a war could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed). One thread (1).");
   { Untouched gone;declare(0,4);assert(gone.still()); }
   FDataStreamBase none;DB.saveImage(&none);assert(none.bytes().size()==4&&logged("saved without a database")); }
 // The same when the war's row is written and its utilities are not.
 { historyGame();assert(DB.exec("CREATE TRIGGER NoUtility BEFORE UPDATE ON War BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   declare(0,1);assert(DB.isValid());                                                              // without a value there is no second command
   int const asserts=g_iFailedAsserts;g_game.recordWar(P(1),P(0),1,0,true,false,false,NO_PLAYER,WARPLAN_TOTAL,5,MIN_INT);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: a war's utility could not be recorded: thread 1"));
   assert(has(shown(true),"SQLite: given up: a war's utility could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed).")); }
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"the wars of the game: passed\n";
}
// How wars end: by agreement (CvTeam::makePeace), with the team that has no
// living member any more (changeAliveCount), and who capitulated (setVassal).
static const char* const OPEN_TWICE="SELECT count(*) FROM (SELECT 1 FROM War WHERE iEndTurn IS NULL "
  "GROUP BY min(iDeclarerTeamID, iTargetTeamID), max(iDeclarerTeamID, iTargetTeamID) HAVING count(*) > 1);";
static void warEnds()
{
 gameType(GAME_SP_NEW);historyGame();
 // No war: nothing ends, nothing is written.
 { Untouched nothing;g_game.recordWarEnd(0,1,false);g_game.recordWarEnd(0,1,true);g_game.recordWarEndOfTeam(0,1,false);g_game.recordWarEndOfTeam(1,0,true);
   g_game.recordCapitulation(0,1);assert(nothing.still()); }
 // Peace, told by either side: one command, the row closed, a line for the log only.
 declare(0,1);g_game.m_iTurn=20;
 { int const before=DB.getNumCommandsExecuted();g_game.recordWarEnd(1,0,false);assert(DB.getNumCommandsExecuted()==before+1); }
 assert(war(0)=="0:5:0>1:0>1:DIRECT:TOTAL:-:-|-:20:PEACE:-");assert(logged("war 0 ended: turn 20, PEACE: thread 1 (database opened by 1)"));assert(silent());
 // It has ended: a second end, of whatever kind, finds no war.
 { Untouched over;g_game.recordWarEnd(0,1,false);g_game.recordWarEndOfTeam(1,0,false);g_game.recordCapitulation(1,0);assert(over.still()); }
 // The command itself keeps a war that has ended as it is.
 { std::string const row=war(0);assert(SQLWarData().end(0,99,"ELIMINATION",0));assert(war(0)==row); }
 // The same two teams again, the other one declaring. This war ends by
 // capitulation; the first war keeps its end.
 g_game.m_iTurn=30;declare(1,0);assert(SQLWarData().queryOpen(0,1)==1&&SQLWarData().queryOpen(1,0)==1);
 g_game.m_iTurn=44;g_game.recordWarEnd(0,1,true);
 assert(war(1)=="1:30:1>0:1>0:DIRECT:TOTAL:-:-|-:44:CAPITULATION:-"&&war(0)=="0:5:0>1:0>1:DIRECT:TOTAL:-:-|-:20:PEACE:-");
 assert(logged("war 1 ended: turn 44, CAPITULATION: thread 1"));
 // Who capitulated is told a moment later: not on another turn, not for
 // another pair, not twice, and never for a war that ended in peace.
 { Untouched wrong;g_game.m_iTurn=45;g_game.recordCapitulation(1,0);g_game.m_iTurn=44;g_game.recordCapitulation(1,3);g_game.recordCapitulation(4,0);assert(wrong.still()); }
 assert(SQLWarData().queryCapitulated(44,0,1)==1&&SQLWarData().queryCapitulated(44,1,0)==1&&SQLWarData().queryCapitulated(20,0,1)==-1);
 { int const before=DB.getNumCommandsExecuted();g_game.recordCapitulation(1,0);assert(DB.getNumCommandsExecuted()==before+1); }
 assert(war(1)=="1:30:1>0:1>0:DIRECT:TOTAL:-:-|-:44:CAPITULATION:1");assert(logged("war 1: lost by team 1: thread 1"));assert(silent());
 { Untouched told;g_game.recordCapitulation(1,0);g_game.recordCapitulation(0,1);assert(told.still()); }
 // The command itself keeps a loser that is named, and names none for a war that is running.
 { std::string const row=war(1);assert(SQLWarData().setLoser(1,0));assert(war(1)==row); }
 // A team without a living member: its wars end, and it has lost them...
 g_game.m_iTurn=50;declare(3,4);declare(0,4);g_game.m_iTurn=60;
 assert(SQLWarData().setLoser(2,3));assert(war(2)=="2:50:2>3:3>4:DIRECT:TOTAL:-:-|-:-:-:-");
 g_game.recordWarEndOfTeam(4,3,false);g_game.recordWarEndOfTeam(4,0,false);
 assert(war(2)=="2:50:2>3:3>4:DIRECT:TOTAL:-:-|-:60:ELIMINATION:3"&&war(3)=="3:50:0>3:0>4:DIRECT:TOTAL:-:-|-:60:ELIMINATION:3");
 assert(logged("war 3 ended: turn 60, ELIMINATION, lost by team 4: thread 1"));
 // ...unless its last member lives on in another team (a permanent alliance).
 declare(3,0);g_game.m_iTurn=70;g_game.recordWarEndOfTeam(3,0,true);
 assert(war(4)=="4:60:2>0:3>0:DIRECT:TOTAL:-:-|-:70:MERGED:-");assert(logged("war 4 ended: turn 70, MERGED: thread 1"));
 // A team number that is used again (a colony in the slot and team of the
 // eliminated player): its war is its own, and so is its defeat.
 g_game.m_iTurn=80;g_game.recordParticipant(CvPlayer(4,2,2,true,false,false));assert(SQLParticipantData().query(P(4))==4);
 declare(4,0);assert(text(OPEN_TWICE)=="0");g_game.m_iTurn=85;g_game.recordWarEndOfTeam(4,0,false);
 assert(war(5)=="5:80:4>0:4>0:DIRECT:TOTAL:-:-|-:85:ELIMINATION:4"&&war(3)=="3:50:0>3:0>4:DIRECT:TOTAL:-:-|-:60:ELIMINATION:3");
 // A loser that is neither side of the war is not named, and nothing fails.
 declare(0,1);g_game.endWar(0,1,"PEACE",9);assert(war(6)=="6:85:0>1:0>1:DIRECT:TOTAL:-:-|-:85:PEACE:-");
 // Wars that the database does not know (the barbarians', the setup's, those
 // of a savegame from before this table) end without a command.
 { Untouched unknown;g_game.recordWarEnd(5,6,false);g_game.recordWarEndOfTeam(6,0,false);g_game.recordWarEnd(0,3,false);assert(unknown.still()); }
 assert(text("SELECT count(*) FROM War WHERE iEndTurn IS NULL;")=="0"&&text(OPEN_TWICE)=="0");
 assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
 // Not while the game is not recording: its setup, another kind of game, no database.
 { declare(1,3);g_game.m_bFinalInitialized=false;Untouched early;g_game.recordWarEnd(1,3,false);g_game.recordWarEndOfTeam(3,1,false);g_game.recordCapitulation(1,3);
   assert(early.still());g_game.m_bFinalInitialized=true; }
 // Saved with a war running, played on to its end, loaded: the war runs again, and ends the same way.
 { Bytes const then=imageOf(raw());FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);
   g_game.m_iTurn=99;g_game.recordWarEnd(1,3,true);g_game.recordCapitulation(3,1);Bytes const on=imageOf(raw());unsigned const digest=DB.getCommandDigest();
   assert(war(7)=="7:85:1>2:1>3:DIRECT:TOTAL:-:-|-:99:CAPITULATION:2");
   assert(load(save.bytes()));assert(imageOf(raw())==then&&SQLWarData().queryOpen(3,1)==7);
   g_game.recordWarEnd(1,3,true);g_game.recordCapitulation(3,1);assert(imageOf(raw())==on&&DB.getCommandDigest()==digest); }
 // A capitulation that the game is told while it is not recording names no loser.
 { g_game.m_iTurn=100;declare(0,4);g_game.recordWarEnd(0,4,true);g_game.m_bFinalInitialized=false;Untouched early;g_game.recordCapitulation(4,0);
   assert(early.still());g_game.m_bFinalInitialized=true;g_game.recordCapitulation(4,0);assert(logged("war 8: lost by team 4: thread 1")); }
 // An end that cannot be written although the war is there: the game gives up its database.
 { historyGame();declare(0,1);assert(DB.exec("CREATE TRIGGER NoEnd BEFORE UPDATE ON War BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   int const asserts=g_iFailedAsserts;g_game.recordWarEnd(0,1,false);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: a war's end could not be recorded: thread 1"));
   assert(has(shown(true),"SQLite: given up: a war's end could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed)."));
   { Untouched gone;g_game.recordWarEnd(0,1,false);g_game.recordWarEndOfTeam(0,1,false);g_game.recordCapitulation(0,1);assert(gone.still()); } }
 { historyGame();declare(0,1);g_game.recordWarEnd(0,1,true);assert(DB.exec("CREATE TRIGGER NoLoser BEFORE UPDATE ON War BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   int const asserts=g_iFailedAsserts;g_game.recordCapitulation(1,0);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid());assert(logged("given up: a war's loser could not be recorded: thread 1"));(void)shown(true); }
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"the ends of wars: passed\n";
}
// How the game ended: CvGame::recordEnding with what CvGame::setGameState knows.
static const char* const ENDING="SELECT iSingleton || ':' || iEndTurn || ':' || szEndKey || ':' || ifnull(szVictoryKey, '-') || ':' || ifnull(iWinnerParticipantID, '-')"
  " || ':' || bExtended || ':' || iSessions FROM GameEnd;";
struct Facts { bool over;const char* victory;int winner,humans;bool limit,retired,riseFall;const char* expect; };
static void end(const Facts& f,int sessions=1) { g_game.recordEnding(f.over,f.victory,P(f.winner),f.humans,f.limit,f.retired,f.riseFall,sessions); }
// XANA: 12-21-2026 The game is archived when its ending is recorded (Claude)
// The ending as CvGame::setGameState records it the first time the state changes: what every participant has, then the ending
static void finishGame(const Facts& f,int sessions=1) { g_game.m_eGameState=(f.over?GAMESTATE_OVER:GAMESTATE_EXTENDED);g_game.recordFinalStandings(NO_PLAYER);end(f,sessions); }
// (The XML's defines: see below.)
static void defineInt(const char* name,int value);static void defineText(const char* name,const char* value);static void undefine(const char* name);
// XANA: 12-21-2026 The game is archived when its ending is recorded (Claude)
static void endings()
{
 gameType(GAME_SP_NEW);
 // XANA: 12-21-2026 (Claude) Here the game writes its archive file, as the XML says by default (no entry: 1)
 undefine("SQL_ARCHIVE_WRITE");testDatabasePath=ARCHIVE;
 // What kind of ending it was, from the facts (the winner is slot 4, participant 3).
 const Facts cases[]={
  // A victory is one whatever else is true. During AI Auto Play the game goes straight on.
  { true,"VICTORY_CONQUEST",4,1,false,false,false,"1:210:VICTORY:VICTORY_CONQUEST:3:0:1" },
  { false,"VICTORY_SPACE_RACE",4,1,true,true,true,"1:210:VICTORY:VICTORY_SPACE_RACE:3:1:1" },
  { true,"VICTORY_TIME",0,0,true,false,false,"1:210:VICTORY:VICTORY_TIME:0:0:1" },
  { true,"VICTORY_SCORE",9,1,false,false,false,"1:210:VICTORY:VICTORY_SCORE:-:0:1" },          // a winner without a participant: not named
  // Retiring is known for certain (also in a Rise & Fall game, whose "End game" retires).
  { true,"",-1,1,false,true,false,"1:210:RETIRED:-:-:0:1" },
  { true,"",-1,1,true,true,true,"1:210:RETIRED:-:-:0:1" },
  // No human left and the game over: a defeat. The human of a game in AI Auto Play counts as one.
  { true,"",-1,0,false,false,false,"1:210:DEFEAT:-:-:0:1" },
  { true,"",-1,0,true,false,false,"1:210:DEFEAT:-:-:0:1" },
  { true,NULL,4,0,false,false,false,"1:210:DEFEAT:-:-:0:1" },                                   // (no victory: a winner from elsewhere is not named)
  // The turn limit without a winner; in AI Auto Play it leads into extended play.
  { true,"",-1,1,true,false,false,"1:210:TIME:-:-:0:1" },
  { false,"",-1,1,true,false,false,"1:210:TIME:-:-:1:1" },
  { false,"",-1,0,true,false,false,"1:210:TIME:-:-:1:1" },                                      // (not over: nobody is defeated)
  // Rise & Fall has turns without a human: no defeat there, and the turn limit is the turn limit.
  { true,"",-1,0,true,false,true,"1:210:TIME:-:-:0:1" },
  { true,"",-1,0,false,false,true,"1:210:RISE_FALL:-:-:0:1" },
  { true,"",-1,1,false,false,true,"1:210:RISE_FALL:-:-:0:1" },
  // A caller that the DLL does not know.
  { true,"",-1,1,false,false,false,"1:210:OTHER:-:-:0:1" },
  { false,"",-1,1,false,false,false,"1:210:OTHER:-:-:1:1" },
  // Retiring comes before a defeat (a combination that a game does not produce today).
  { true,"",-1,0,false,true,false,"1:210:RETIRED:-:-:0:1" } };
 for(size_t i=0;i<sizeof(cases)/sizeof(cases[0]);i++)
 { historyGame();g_game.m_iTurn=210;assert(!SQLGameData().isEnded());
   // XANA: 12-21-2026 (Claude) The standings first, as CvGame::setGameState has them written (four commands)
   g_game.m_eGameState=(cases[i].over?GAMESTATE_OVER:GAMESTATE_EXTENDED);g_game.recordFinalStandings(NO_PLAYER);
   size_t const lines=gDLL->m_log.size();int const lookups=g_iPathLookups,folders=g_iPathFolders;assert(!isFile(ARCHIVE));
   int const before=DB.getNumCommandsExecuted();
   end(cases[i]);if(text(ENDING)!=cases[i].expect) { std::cerr<<"ending "<<i<<": "<<text(ENDING)<<"\n";assert(false); }
   assert(SQLGameData().isEnded()&&DB.getNumCommandsExecuted()==before+1);
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
   // XANA: 12-21-2026 The game is archived when its ending is recorded (Claude)
   // Two lines: the ending for the log, then what became of the game's record, which is the news for the screen. The
   // path was asked for once, with its folders. The file has the game as it ended, for every kind of ending: the
   // row of the ending says what the savegame's says; four participants with a name, a personality and what each
   // had at the end; who played the two that the AI did not; no war, no death.
   { std::string const expect(cases[i].expect);std::string const key=expect.substr(6,expect.find(':',6)-6);   // ("1:210:<key>:...")
     assert(gDLL->m_log.size()==lines+2&&gDLL->m_log[lines].find("sqlite.log: game ended: "+key+", turn 210: thread 1 (database opened by 1)")==0);
     assert(logged(("game ended: "+key+", turn 210; archived (game 1 of the file, record hash ").c_str()));
     assert(g_iPathLookups==lookups+1&&g_iPathFolders==folders+1);
     assert(shown(false).find("SQLite: game ended: "+key+", turn 210; archived. Database on: schema "+ver()+", game ")==0);
     archiveHasGame();
     assert(archived("SELECT '1:' || iEndTurn || ':' || szEndKey || ':' || ifnull(szVictoryKey, '-') || ':' || ifnull(iWinnerParticipantID, '-') || ':' || bExtended || ':' || iSessions FROM Game;")==expect);
     assert(archived("SELECT group_concat(iPlayerID || szLeaderKey || ifnull(bAlive, '-') || ifnull(bAutoPlay, '-'), ',') FROM (SELECT * FROM Participant ORDER BY iParticipantID);")
       ==text("SELECT group_concat(iPlayerID || szLeaderKey || '1' || (iPlayerID = 3), ',') FROM (SELECT * FROM Participant ORDER BY iParticipantID);"));
     assert(archived("SELECT (SELECT count(*) FROM Participant) || ':' || (SELECT count(*) FROM ParticipantPersonality) || ':' || (SELECT group_concat(iParticipantID || szControlKey, ',') FROM (SELECT * FROM ParticipantControl ORDER BY iControlID))"
       " || ':' || (SELECT count(*) FROM War) || ':' || (SELECT count(*) FROM Elimination) || ':' || (SELECT count(*) FROM SchemaUpgrade) || ':' || (SELECT iMajorCivsAtStart FROM Game);")=="4:4:0HUMAN,2AUTOPLAY:0:0:0:4"); }
   // XANA: 12-21-2026 The game is archived when its ending is recorded (Claude)
 }
 // The ending is a line for the log, and news for the screen. XANA: 12-21-2026 (Claude) The news is the line of
 // the archive, which begins with the ending's (until then the ending's own line was the news, and "26 commands":
 // the four rows of the standings are written here as the game writes them).
 { historyGame();g_game.m_iTurn=210;finishGame(cases[0],3);assert(text(ENDING)=="1:210:VICTORY:VICTORY_CONQUEST:3:0:3");
   assert(gDLL->m_log[gDLL->m_log.size()-2].find("sqlite.log: game ended: VICTORY, turn 210: thread 1 (database opened by 1)")==0);
   assert(logged("game ended: VICTORY, turn 210; archived (game 1 of the file, record hash "));
   std::string const id=SQLGameData().queryGameID().c_str();
   assert(shown(false)=="SQLite: game ended: VICTORY, turn 210; archived. Database on: schema "+ver()+", game "+id+", 4 participants, 30 commands."+nowSaid());
   // The first ending is the ending: what follows (extended play, a second
   // "victory", retiring from it) writes nothing. XANA: 12-21-2026 (Claude) Nor is the archive file asked again.
   { Bytes const file=bytesOf(ARCHIVE);int const lookups=g_iPathLookups;Untouched ended;g_game.m_iTurn=300;end(cases[1]);end(cases[4]);end(cases[6]);finishGame(cases[4]);
     assert(ended.still()&&bytesOf(ARCHIVE)==file&&g_iPathLookups==lookups&&archived("SELECT szEndKey || iEndTurn FROM Game;")=="VICTORY210"); }
   // XANA: 12-21-2026 (Claude) Nothing is recorded after the ending: the database holds the game as it
   // ended. (Until that day these two lines held that wars went on being recorded in extended play.)
   { Untouched after;assert(!g_game.isRecordingHistory());declare(0,1);g_game.recordWarEnd(0,1,false);assert(after.still()); }
   assert(text("SELECT count(*) FROM War;")=="0"&&text(ENDING)=="1:210:VICTORY:VICTORY_CONQUEST:3:0:3");
   // A savegame of the finished game carries the ending: loaded, the game has ended already.
   FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);assert(load(save.bytes()));assert(SQLGameData().isEnded());
   { Untouched loaded;end(cases[4]);declare(0,1);assert(loaded.still()&&!g_game.isRecordingHistory());   // XANA: 12-21-2026 (Claude) nor a war
     assert(!SQLGameData().recordEnding(300,"OTHER","",NO_PLAYER,false,1));assert(loaded.still()); } }
 // XANA: 12-21-2026 The game is archived when its ending is recorded (Claude)
 // A game that the file has already: a savegame from before the ending is loaded, and the game ends again, in
 // another way and later. The game's database has the new ending. The file keeps the record that it has, byte
 // for byte, and the news says "archived before".
 { historyGame();g_game.m_iTurn=210;FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);
   finishGame(cases[0]);archiveHasGame();Bytes const file=bytesOf(ARCHIVE);(void)shown(false);
   assert(load(save.bytes()));assert(!SQLGameData().isEnded());g_game.m_iTurn=215;finishGame(cases[4]);assert(text(ENDING)=="1:215:RETIRED:-:-:0:1");
   assert(gDLL->m_log[gDLL->m_log.size()-2].find("sqlite.log: game ended: RETIRED, turn 215: thread 1 (database opened by 1)")==0);
   assert(logged("game ended: RETIRED, turn 215; archived before (game 1 of the file): thread 1 (database opened by 1)"));
   assert(shown(false).find("SQLite: game ended: RETIRED, turn 215; archived before. Database on: schema ")==0);
   assert(bytesOf(ARCHIVE)==file&&archived("SELECT szEndKey || iEndTurn FROM Game;")=="VICTORY210"); }
 // An installation that writes no archive (SQL_ARCHIVE_WRITE 0): one more line in the log, which says so, and
 // nothing on screen about it. Nobody asks for the path: no folder is made, no file is made, and a file that is
 // there is not opened (here it is not a database, which nobody finds out). The game has its ending.
 { defineInt("SQL_ARCHIVE_WRITE",0);
   for(int there=0;there<2;there++)
   { historyGame();g_game.m_iTurn=210;if(there) { std::ofstream out(ARCHIVE,std::ios::binary);out<<"not a database";assert(out.good()); }
     size_t const lines=gDLL->m_log.size();int const lookups=g_iPathLookups,folders=g_iPathFolders,asserts=g_iFailedAsserts;
     finishGame(cases[0]);assert(text(ENDING)=="1:210:VICTORY:VICTORY_CONQUEST:3:0:1"&&DB.isValid()&&g_iFailedAsserts==asserts);
     assert(gDLL->m_log.size()==lines+2&&gDLL->m_log[lines].find("sqlite.log: game ended: VICTORY, turn 210: thread 1 (database opened by 1)")==0);
     assert(logged("game ended: VICTORY, turn 210; not archived: SQL_ARCHIVE_WRITE is 0: thread 1 (database opened by 1)"));
     // (that line gives the game's image like the ending's line before it, and like the line of a write)
     assert(imageSaid(lastLog())==imageSaid(gDLL->m_log[lines])&&!has(lastLog(),", image 0 bytes, hash 00000000,"));
     assert(g_iPathLookups==lookups&&g_iPathFolders==folders&&silent());
     assert(there?bytesOf(ARCHIVE)==Bytes("not a database"):!isFile(ARCHIVE));assert(!isFile((std::string(ARCHIVE)+"-journal").c_str())); }
   // (Any other number means "write": only 0 switches the archive off.)
   defineInt("SQL_ARCHIVE_WRITE",-1);historyGame();g_game.m_iTurn=210;finishGame(cases[0]);archiveHasGame();
   defineInt("SQL_ARCHIVE_WRITE",2);historyGame();g_game.m_iTurn=210;finishGame(cases[0]);archiveHasGame();
   // (And a text where the number belongs is no number: the default, "write".)
   defineText("SQL_ARCHIVE_WRITE","0");historyGame();g_game.m_iTurn=210;finishGame(cases[0]);archiveHasGame();
   undefine("SQL_ARCHIVE_WRITE"); }
 // A record that the file does not take is a problem on screen, in at most 12 characters behind "NOT archived: ";
 // the log's line says more. The game keeps its database and its ending, and nothing fails an assertion: the
 // archive is no part of the game. Here: no path (the folders cannot be found or made); a file that is something
 // else (it stays as it is); a game whose record lacks what a game of this DLL has (no standings: nothing of
 // the game is in the file, which is new and stays empty).
 { historyGame();g_game.m_iTurn=210;testDatabasePath="";int const asserts=g_iFailedAsserts,lookups=g_iPathLookups;
   finishGame(cases[0]);assert(logged("game ended: VICTORY, turn 210; NOT archived: no path (test: no path): thread 1 (database opened by 1)"));
   assert(shown(true).find("SQLite: game ended: VICTORY, turn 210; NOT archived: no path. Database on: schema ")==0);
   assert(DB.isValid()&&SQLGameData().isEnded()&&g_iFailedAsserts==asserts&&g_iPathLookups==lookups+1&&!isFile(ARCHIVE));testDatabasePath=ARCHIVE; }
 { historyGame();g_game.m_iTurn=210;{ std::ofstream out(ARCHIVE,std::ios::binary);out<<"not a database, but somebody's notes";assert(out.good()); }
   finishGame(cases[9]);assert(logged("game ended: TIME, turn 210; NOT archived: not SQLite (the file's first bytes): thread 1 (database opened by 1)"));
   assert(shown(true).find("SQLite: game ended: TIME, turn 210; NOT archived: not SQLite. Database on: schema ")==0);
   assert(DB.isValid()&&text(ENDING)=="1:210:TIME:-:-:0:1"&&bytesOf(ARCHIVE)==Bytes("not a database, but somebody's notes")); }
 { historyGame();g_game.m_iTurn=210;int const asserts=g_iFailedAsserts;Bytes image;
   end(cases[4]);assert(logged("game ended: RETIRED, turn 210; NOT archived: incomplete (check 9): thread 1 (database opened by 1)"));image=imageOf(raw());
   assert(shown(true).find("SQLite: game ended: RETIRED, turn 210; NOT archived: incomplete. Database on: schema ")==0);
   assert(DB.isValid()&&text(ENDING)=="1:210:RETIRED:-:-:0:1"&&g_iFailedAsserts==asserts&&bytesOf(ARCHIVE).empty()&&imageOf(raw())==image); }
 // XANA: 12-21-2026 The game is archived when its ending is recorded (Claude)
 // The winner's slot has had two holders: the one who holds it now has won. XANA: 12-21-2026 (Claude) In the file too.
 { historyGame();g_game.m_iTurn=90;g_game.recordParticipant(CvPlayer(1,4,4,true,false,false));assert(SQLParticipantData().query(P(1))==4);
   g_game.m_iTurn=210;const Facts won={ true,"VICTORY_CONQUEST",1,1,false,false,false,"" };finishGame(won);assert(text(ENDING)=="1:210:VICTORY:VICTORY_CONQUEST:4:0:1");
   archiveHasGame();assert(archived("SELECT iWinnerParticipantID || ':' || (SELECT group_concat(iParticipantID || '/' || iPlayerID || '/' || ifnull(bAutoPlay, '-'), ',') FROM (SELECT * FROM Participant ORDER BY iParticipantID)) FROM Game;")=="4:0/0/0,1/1/-,2/3/1,3/4/0,4/1/0"); }
 // A war that is running when the game ends stays without an end. XANA: 12-21-2026 (Claude) In the file too.
 { historyGame();declare(0,1);g_game.m_iTurn=210;finishGame(cases[6]);assert(war(0)=="0:5:0>1:0>1:DIRECT:TOTAL:-:-|-:-:-:-");
   archiveHasGame();assert(archived("SELECT iWarID || ':' || iStartTurn || ':' || iDeclarerParticipantID || '>' || iTargetParticipantID || ':' || ifnull(iEndTurn, '-') || ifnull(szEndKey, '-') || ifnull(iLoserParticipantID, '-') || ':' || (SELECT szEndKey FROM Game) FROM War;")=="0:5:0>1:---:DEFEAT"); }
 // Not while the game is not recording: no database, its setup, before it has its row. XANA: 12-21-2026 (Claude) Then nobody asks for the archive's path either.
 { int const lookups=g_iPathLookups;
 { assert(DB.uninit());Untouched none;end(cases[0]);assert(none.still()); }
 { newGame();Untouched setup;end(cases[0]);assert(setup.still());assert(!SQLGameData().recordEnding(1,"OTHER","",NO_PLAYER,false,1)&&DB.getNumCommandsExecuted()==0); }
 { historyGame();g_game.m_bFinalInitialized=false;Untouched early;end(cases[0]);assert(early.still());g_game.m_bFinalInitialized=true; }
   assert(g_iPathLookups==lookups&&!isFile(ARCHIVE)); }
 // An ending that cannot be written although everything is in place: the game gives up its database. XANA: 12-21-2026 (Claude) And archives nothing.
 { historyGame();assert(DB.exec("CREATE TRIGGER NoEnding BEFORE INSERT ON GameEnd BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   int const asserts=g_iFailedAsserts,lookups=g_iPathLookups;end(cases[0]);assert(g_iFailedAsserts==asserts+1&&g_iPathLookups==lookups&&!isFile(ARCHIVE));
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: the game's ending could not be recorded: thread 1"));
   assert(has(shown(true),"SQLite: given up: the game's ending could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed)."));
   { Untouched gone;end(cases[0]);assert(gone.still()); } }
 // XANA: 12-21-2026 (Claude) The tests that follow write no archive.
 noArchive();defineInt("SQL_ARCHIVE_WRITE",0);testDatabasePath=":memory:";
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"the ending of the game: passed\n";
}
// XANA: 12-20-2026 War history in the game's database (Claude)

// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
// What a game writes when it registers, and when a participant's leader head,
// personality or control changes: CvGame::recordSettings, nameParticipants,
// recordPersonality and recordControl as CvGame.cpp has them. (CvPlayer's
// setters call the last two; the driver checks that text.)
static const char* const SETTINGS="SELECT iSingleton || '|' || iModID || '|' || ifnull(szModName, '-') || '|' || ifnull(szSeries, '-') || '|' || ifnull(szSeason, '-')"
  " || '|' || ifnull(szHandicapKey, '-') || '|' || ifnull(szAIHandicapKey, '-') || '|' || ifnull(szWorldSizeKey, '-') || '|' || ifnull(szClimateKey, '-') || '|' || ifnull(szSeaLevelKey, '-')"
  " || '|' || ifnull(szStartEraKey, '-') || '|' || ifnull(szGameSpeedKey, '-') || '|' || ifnull(szCalendarKey, '-') || '|' || iStartYear || '|' || ifnull(szMapScriptName, '-')"
  " || '|' || iMapWidth || '|' || iMapHeight || '|' || iMaxTurns || '|' || bScenario || '|' || ifnull(bUWAI, '-') || '|' || iMajorCivsAtStart FROM GameSettings;";
static const char* const OPTIONS="SELECT iOptionID || ':' || szOptionKey FROM GameOption ORDER BY iOptionID;";
static const char* const VICTORIES="SELECT iVictoryID || ':' || szVictoryKey FROM GameVictory ORDER BY iVictoryID;";
static const char* const NAMES="SELECT iParticipantID || ':' || ifnull(szLeaderName, '-') || '/' || ifnull(szCivName, '-') FROM ParticipantName ORDER BY iParticipantID;";
static const char* const REVISIONS="SELECT iPersonalityID || ':' || iParticipantID || ':' || iTurn || ':' || iWarsBefore || ':' || ifnull(szLeaderKey, '-') || '/' || ifnull(szPersonalityKey, '-') FROM ParticipantPersonality ORDER BY iPersonalityID;";
static const char* const CONTROLS="SELECT iControlID || ':' || iParticipantID || ':' || iTurn || ':' || iWarsBefore || ':' || szControlKey FROM ParticipantControl ORDER BY iControlID;";
static const char* const LABELS="SELECT ifnull(szSeries, '-') || '|' || ifnull(szSeason, '-') || '|' || ifnull(bUWAI, '-') FROM GameSettings;";
// XANA: 01-01-2027 (Claude) The Match, the third label of the settings row: its text, or "-" for none (NULL); and what
// SQLSettingsData::queryMatch says of it ("!" in front if it answers false; it has then emptied the text it was given).
static const char* const MATCH="SELECT ifnull(szMatch, '-') FROM GameSettings;";
static const char* const MATCH_TYPE="SELECT typeof(szMatch) FROM GameSettings;";
static std::string matchOf() { CvString match("mark");bool const ok=SQLSettingsData().queryMatch(match);return (ok?"":"!")+std::string(match.c_str()); }
// The XML defines that the game finds. (A number has a text beside it and a
// text a number: what is not of the type asked for must not be read.)
static std::map<std::string,std::string> g_defineTexts;
static void defineText(const char* name,const char* value) { std::string& s=g_defineTexts[name];s=value;FVariable v;v.m_eType=FVARTYPE_STRING;v.m_iValue=987654;v.m_szValue=const_cast<char*>(s.c_str());GC.getDefinesVarSystem()->m_variables[name]=v; }
static void defineInt(const char* name,int value) { static char notText[]="NOT A TEXT";FVariable v;v.m_eType=FVARTYPE_INT;v.m_iValue=value;v.m_szValue=notText;GC.getDefinesVarSystem()->m_variables[name]=v; }
static void undefine(const char* name) { GC.getDefinesVarSystem()->m_variables.erase(name); }
static void person(size_t index,int leader) { g_testPlayers[index].m_ePersonality=static_cast<LeaderHeadTypes>(leader); }
static void head(size_t index,int leader) { g_testPlayers[index].m_eLeader=static_cast<LeaderHeadTypes>(leader); }
// Who plays the player at index: a person, AI Auto Play in the human's place (isHuman is off then), or neither
static void seat(size_t index,bool human,bool autoPlay) { g_testPlayers[index].m_bHuman=human;g_testPlayers[index].m_bHumanDisabled=autoPlay; }
static const char* const KEY_128="ERA_LONG_01234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678";
// The game of the tests as it is set up by default: see the constructor of the stand-in for CvGame.
static void defaultSettings()
{ CvGame const fresh;g_game.m_eHandicap=fresh.m_eHandicap;g_game.m_eAIHandicap=fresh.m_eAIHandicap;g_game.m_eStartEra=fresh.m_eStartEra;g_game.m_eGameSpeed=fresh.m_eGameSpeed;
  g_game.m_eCalendar=fresh.m_eCalendar;g_game.m_iStartYear=fresh.m_iStartYear;g_game.m_iMaxTurns=fresh.m_iMaxTurns;g_game.m_bScenario=false;g_game.m_uiOptions=0;g_game.m_uiVictories=0;g_game.m_bRiseFall=false;
  GC.getMap()=TestMap();GC.getInitCore().m_szMapScriptName.clear();getUWAI().m_bEnabled=true;
  undefine("SAVE_VERSION");undefine("SQL_ARCHIVE_SERIES");undefine("SQL_ARCHIVE_SEASON");undefine("SQL_ARCHIVE_MATCH"); }   // XANA: 01-01-2027 (Claude) the Match
// The game of historyGame once more, with the settings that the test has made: how many commands its registration takes depends on them.
static void settingsGame() { newGame();g_game.m_iStartTurn=5;g_game.m_iTurn=5;g_game.registerInDatabase();(void)shown(false); }
static void settings()
{
 gameType(GAME_SP_NEW);defaultSettings();SQLSettingsData set;
 assert(std::strlen(KEY_128)==128&&std::strlen(LEADERS[6])==128&&std::strlen(CIVS[6])==128);
 // A registered game holds how it was set up: one row, every setting in its
 // column. The mod's ID is the define SAVE_VERSION; the labels are NULL without
 // their defines; UWAI is in charge; four major civs at the start.
 defineInt("SAVE_VERSION",14223);GC.getInitCore().m_szMapScriptName=L"Pangaea.py";
 { int const asserts=g_iFailedAsserts;historyGame();assert(g_iFailedAsserts==asserts); }
 assert(text(SETTINGS)=="1|14223|Test Mod|-|-|HANDICAP_NOBLE|HANDICAP_DEITY|WORLDSIZE_STANDARD|CLIMATE_TEMPERATE|SEALEVEL_MEDIUM|ERA_ANCIENT|GAMESPEED_NORMAL|CALENDAR_DEFAULT|-4000|Pangaea.py|84|52|500|0|1|4");
 assert(text(OPTIONS).empty()&&text(VICTORIES).empty()&&set.isRecorded());
 assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
 // Once: told again, or registered again, nothing is written, whatever the game is like by then.
 { Untouched kept;g_game.m_iMaxTurns=7;g_game.m_uiOptions=6;defineText("SQL_ARCHIVE_SERIES","later");g_game.recordSettings();g_game.registerInDatabase();assert(kept.still()); }
 // Every setting with another value: each lands in its own column. A scenario
 // is known to the game or to CvInitCore; no turn limit is 0; UWAI not in charge.
 { defaultSettings();defineInt("SAVE_VERSION",303);defineText("SQL_ARCHIVE_SERIES","Winter Cup");defineText("SQL_ARCHIVE_SEASON","2026/27 (b)");getUWAI().m_bEnabled=false;
   g_game.m_eHandicap=static_cast<HandicapTypes>(0);g_game.m_eAIHandicap=static_cast<HandicapTypes>(1);g_game.m_eStartEra=static_cast<EraTypes>(1);g_game.m_eGameSpeed=static_cast<GameSpeedTypes>(0);
   g_game.m_eCalendar=static_cast<CalendarTypes>(1);g_game.m_iStartYear=1200;g_game.m_iMaxTurns=0;g_game.m_bScenario=true;
   GC.getMap().m_eWorldSize=static_cast<WorldSizeTypes>(0);GC.getMap().m_eClimate=static_cast<ClimateTypes>(1);GC.getMap().m_eSeaLevel=static_cast<SeaLevelTypes>(0);GC.getMap().m_iWidth=40;GC.getMap().m_iHeight=24;
   // (The map script's name is not known to come with a folder; if it does, the folder is left out.)
   GC.getInitCore().m_szMapScriptName=L"Mods\\Test Mod\\PrivateMaps/Earth18Civs.CivBeyondSwordWBSave";
   historyGame();
   assert(text(SETTINGS)=="1|303|Test Mod|Winter Cup|2026/27 (b)|HANDICAP_SETTLER|HANDICAP_NOBLE|WORLDSIZE_DUEL|CLIMATE_ARID|SEALEVEL_LOW|ERA_CLASSICAL|GAMESPEED_QUICK|CALENDAR_SEASONS|1200|Earth18Civs.CivBeyondSwordWBSave|40|24|0|1|0|4");
   g_game.m_bScenario=false;historyGame();assert(text("SELECT bScenario FROM GameSettings;")=="0");
   gameType(GAME_SP_SCENARIO);historyGame();assert(text("SELECT bScenario FROM GameSettings;")=="1");gameType(GAME_SP_NEW); }
 // The options that are on and the victories that are valid, one row each, in the order of the XML.
 { defaultSettings();g_game.m_bRiseFall=true;g_game.m_uiOptions=(1u<<2)|(1u<<4);g_game.m_uiVictories=(1u<<0)|(1u<<2)|(1u<<3);int const before=25;settingsGame();
   assert(text(OPTIONS)=="0:GAMEOPTION_RISE_FALL;1:GAMEOPTION_NO_BARBARIANS;2:GAMEOPTION_NO_EVENTS"&&text(VICTORIES)=="0:VICTORY_SCORE;1:VICTORY_CONQUEST;2:VICTORY_DOMINATION");
   assert(DB.getNumCommandsExecuted()==before+3+3);
   // All of them.
   g_game.m_uiOptions=~0u;g_game.m_uiVictories=~0u;settingsGame();assert(text("SELECT (SELECT count(*) FROM GameOption) || ':' || (SELECT count(*) FROM GameVictory);")=="5:4"); }
 // A setting that the game does not have (NO_...), a type without a key, and
 // a key that a command would refuse (128 bytes, or not UTF-8): NULL in the
 // row, or left out of the list. Never cut, and it costs nothing: no failed
 // assertion, the database kept.
 { defaultSettings();int const asserts=g_iFailedAsserts;
   g_game.m_eHandicap=NO_HANDICAP;g_game.m_eAIHandicap=NO_HANDICAP;g_game.m_eStartEra=NO_ERA;g_game.m_eGameSpeed=NO_GAMESPEED;g_game.m_eCalendar=NO_CALENDAR;
   GC.getMap().m_eWorldSize=NO_WORLDSIZE;GC.getMap().m_eClimate=NO_CLIMATE;GC.getMap().m_eSeaLevel=NO_SEALEVEL;historyGame();
   assert(text(SETTINGS)=="1|0|Test Mod|-|-|-|-|-|-|-|-|-|-|-4000|-|84|52|500|0|1|4"&&DB.getNumCommandsExecuted()==25);     // (no SAVE_VERSION either: 0, and no assertion)
   defaultSettings();const char* const era=g_eraKeys[0];const char* const speed=g_speedKeys[1];const char* const calendar=g_calendarKeys[0];
   g_eraKeys[0]=KEY_128;g_speedKeys[1]="GAMESPEED_\xC9";g_calendarKeys[0]=NULL;
   const char* const option=g_optionKeys[2];const char* const option4=g_optionKeys[4];const char* const victory=g_victoryKeys[1];g_optionKeys[2]=KEY_128;g_optionKeys[4]=NULL;g_victoryKeys[1]="VICTORY_\xC9";
   g_game.m_uiOptions=(1u<<1)|(1u<<2)|(1u<<3)|(1u<<4);g_game.m_uiVictories=(1u<<0)|(1u<<1)|(1u<<2);settingsGame();
   assert(text(SETTINGS)=="1|0|Test Mod|-|-|HANDICAP_NOBLE|HANDICAP_DEITY|WORLDSIZE_STANDARD|CLIMATE_TEMPERATE|SEALEVEL_MEDIUM|-|-|-|-4000|-|84|52|500|0|1|4");
   assert(text(OPTIONS)=="0:GAMEOPTION_AGGRESSIVE_AI;1:GAMEOPTION_RANDOM_PERSONALITIES"&&text(VICTORIES)=="0:VICTORY_SCORE;1:VICTORY_CONQUEST");
   assert(g_iFailedAsserts==asserts&&DB.isValid());
   g_eraKeys[0]=era;g_speedKeys[1]=speed;g_calendarKeys[0]=calendar;g_optionKeys[2]=option;g_optionKeys[4]=option4;g_victoryKeys[1]=victory; }
 // The map script's name is display text: UTF-8, cut between two characters to what a command takes.
 { defaultSettings();std::wstring name(L"Kart");name+=static_cast<wchar_t>(0xE4);name+=L" ";name+=static_cast<wchar_t>(0x4E16);name+=static_cast<wchar_t>(0xD83C);name+=static_cast<wchar_t>(0xDFB2);
   GC.getInitCore().m_szMapScriptName=name;historyGame();assert(text("SELECT szMapScriptName FROM GameSettings;")=="Kart\xC3\xA4 \xE4\xB8\x96\xF0\x9F\x8E\xB2");
   GC.getInitCore().m_szMapScriptName=std::wstring(L"folder/")+std::wstring(90,static_cast<wchar_t>(0xE4));int const asserts=g_iFailedAsserts;historyGame();
   assert(text("SELECT length(szMapScriptName) || ':' || length(CAST(szMapScriptName AS BLOB)) FROM GameSettings;")=="63:126"&&g_iFailedAsserts==asserts);
   // (Nothing follows the last separator: the name is what stands before it, with it. Never no name where there is one.)
   GC.getInitCore().m_szMapScriptName=L"Maps/Inland_Sea/";historyGame();assert(text("SELECT szMapScriptName FROM GameSettings;")=="Inland_Sea/");
   GC.getInitCore().m_szMapScriptName=L"\\";historyGame();assert(text("SELECT szMapScriptName FROM GameSettings;")=="\\"); }
 // The labels: free text of the game's narrow strings. Printable ASCII stays,
 // any other byte is a question mark, a long text is cut to what a command
 // takes. NONE (the word itself) and an empty text are no label. Never refused.
 { defaultSettings();defineText("SQL_ARCHIVE_SERIES","NONE");defineText("SQL_ARCHIVE_SEASON","");historyGame();assert(text(LABELS)=="-|-|1");
   defineText("SQL_ARCHIVE_SERIES","");defineText("SQL_ARCHIVE_SEASON","NONE");historyGame();assert(text(LABELS)=="-|-|1");
   defineText("SQL_ARCHIVE_SERIES","none");defineText("SQL_ARCHIVE_SEASON","NONE ");historyGame();assert(text(LABELS)=="none|NONE |1");
   defineText("SQL_ARCHIVE_SERIES","S\xE9rie d'\xC3\xA9t\xE9\t1");defineText("SQL_ARCHIVE_SEASON",std::string(200,'s').c_str());
   int const asserts=g_iFailedAsserts;historyGame();assert(g_iFailedAsserts==asserts&&DB.isValid());
   std::string const cut="SELECT length(szSeason) || ':' || (szSeason = '"+std::string(127,'s')+"') FROM GameSettings;";
   assert(text("SELECT szSeries FROM GameSettings;")=="S?rie d'??t??1"&&text(cut.c_str())=="127:1");
   // A define of the other type is as good as none: a number where a text belongs is no label, a text where the mod's ID belongs is 0.
   defineInt("SQL_ARCHIVE_SERIES",3);defineText("SQL_ARCHIVE_SEASON","S3");defineText("SAVE_VERSION","14223");historyGame();
   assert(text(LABELS)=="-|S3|1"&&text("SELECT iModID FROM GameSettings;")=="0"&&g_iFailedAsserts==asserts); }
 // XANA: 01-01-2027 Game labels typed in the game (Claude)
 // The Match, a third label: the define SQL_ARCHIVE_MATCH, free text like the other two. Only a game that has a
 // Match runs a command for it. Without one, a registration is the 25 commands that it always was, with the same
 // digest and the same image, and the column is NULL: with no entry, with an empty one, with the word NONE (which
 // the mod's XML has) and with a number where the text belongs.
 { defaultSettings();defineText("SQL_ARCHIVE_SERIES","Cup");historyGame();
   assert(text(MATCH)=="-"&&text(MATCH_TYPE)=="null"&&matchOf().empty()&&DB.getNumCommandsExecuted()==25);
   Bytes const plain=imageOf(raw());unsigned const digest=DB.getCommandDigest();std::string const row=text(SETTINGS);
   for(int i=0;i<3;i++)
   { if(i==0) defineText("SQL_ARCHIVE_MATCH",""); else if(i==1) defineText("SQL_ARCHIVE_MATCH","NONE"); else defineInt("SQL_ARCHIVE_MATCH",3);
     int const asserts=g_iFailedAsserts;historyGame();
     assert(text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==25&&DB.getCommandDigest()==digest&&imageOf(raw())==plain&&g_iFailedAsserts==asserts); }
   // A Match: one command more, and its text in its column. The rest of the row is what it was.
   defineText("SQL_ARCHIVE_MATCH","Final");settingsGame();
   assert(text(MATCH)=="Final"&&matchOf()=="Final"&&text(SETTINGS)==row&&text(LABELS)=="Cup|-|1"&&DB.getNumCommandsExecuted()==26&&DB.getCommandDigest()!=digest&&imageOf(raw())!=plain);
   // NONE is that word and nothing else, and the blanks of an XML text are part of it, as with the other two labels.
   defineText("SQL_ARCHIVE_MATCH","none");settingsGame();assert(text(MATCH)=="none"&&DB.getNumCommandsExecuted()==26);
   defineText("SQL_ARCHIVE_MATCH","NONE ");settingsGame();assert(text(MATCH)=="NONE "&&DB.getNumCommandsExecuted()==26);
   defineText("SQL_ARCHIVE_MATCH"," ");settingsGame();assert(text(MATCH)==" "&&DB.getNumCommandsExecuted()==26);
   // Printable ASCII stays, any other byte is a question mark (a text of such bytes alone is a Match of question
   // marks, not an empty one), and a long text is cut to what a command takes. Never refused.
   { int const asserts=g_iFailedAsserts;
     defineText("SQL_ARCHIVE_MATCH","Fin\xE9 n\xC2\xB0\t1");settingsGame();assert(text(MATCH)=="Fin? n???1"&&DB.getNumCommandsExecuted()==26);
     defineText("SQL_ARCHIVE_MATCH","\xE9\xE9");settingsGame();assert(text(MATCH)=="??"&&DB.getNumCommandsExecuted()==26);
     defineText("SQL_ARCHIVE_MATCH",std::string(200,'m').c_str());settingsGame();
     std::string const cut="SELECT length(szMatch) || ':' || (szMatch = '"+std::string(127,'m')+"') FROM GameSettings;";
     assert(text(cut.c_str())=="127:1"&&matchOf()==std::string(127,'m')&&DB.getNumCommandsExecuted()==26&&g_iFailedAsserts==asserts&&DB.isValid()); }
   // Three labels, each with its own define and its own column.
   defineText("SQL_ARCHIVE_SERIES","A");defineText("SQL_ARCHIVE_SEASON","B");defineText("SQL_ARCHIVE_MATCH","C");settingsGame();assert(text(LABELS)=="A|B|1"&&text(MATCH)=="C");
   undefine("SQL_ARCHIVE_SERIES");undefine("SQL_ARCHIVE_SEASON");settingsGame();assert(text(LABELS)=="-|-|1"&&text(MATCH)=="C"&&DB.getNumCommandsExecuted()==26);
   // Once, like the rest of the settings: told again, nothing is written, whatever the XML says by then.
   { Untouched kept;defineText("SQL_ARCHIVE_MATCH","later");g_game.recordSettings();undefine("SQL_ARCHIVE_MATCH");g_game.recordSettings();assert(kept.still()&&text(MATCH)=="C"); } }
 // XANA: 01-01-2027 Game labels typed in the game (Claude)
 // The functions by themselves. The row needs a registered game and is written once.
 { defaultSettings();assert(DB.uninit());Untouched none;assert(!set.isRecorded()&&!set.add(1,"m",L"s",1,1,1,1,false)&&!set.setLabels("a","b",true)&&!set.setKey(SQLSETTING_HANDICAP,"H"));assert(none.still()); }
 { newGame();Untouched setup;assert(!set.add(1,"m",L"s",1,1,1,1,false)&&!set.setLabels("a","b",true)&&!set.setKey(SQLSETTING_HANDICAP,"H"));g_game.recordSettings();assert(setup.still());
   assert(SQLGameData().registerGame("0123456789abcdef","m",0));
   // The folder's name is a narrow string of the game; no name at all is NULL.
   assert(set.add(7,"M\xF6""d\t1",NULL,3,4,-5,6,true)&&text(SETTINGS)=="1|7|M?d?1|-|-|-|-|-|-|-|-|-|-|-5|-|3|4|6|1|-|0");                // (the row before its other commands; nobody has joined)
   { Untouched once;assert(!set.add(8,"m",L"s",1,1,1,1,false));assert(once.still()); }
   assert(set.setLabels(NULL,"B",false)&&text(LABELS)=="-|B|0"&&set.setLabels("A",NULL,true)&&text(LABELS)=="A|-|1");
   // Each key number has its column; a number that is none of the eight is turned down before it is a command.
   const char* const columns[]={"szHandicapKey","szAIHandicapKey","szWorldSizeKey","szClimateKey","szSeaLevelKey","szStartEraKey","szGameSpeedKey","szCalendarKey"};
   assert(NUM_SQLSETTING_KEYS==8);
   for(int k=0;k<NUM_SQLSETTING_KEYS;k++)
   { std::ostringstream key;key<<"KEY_"<<k;assert(set.setKey(static_cast<SQLSettingKeyTypes>(k),key.str().c_str()));
     std::string const q=std::string("SELECT ")+columns[k]+" FROM GameSettings;";assert(text(q.c_str())==key.str()); }
   assert(text(SETTINGS)=="1|7|M?d?1|A|-|KEY_0|KEY_1|KEY_2|KEY_3|KEY_4|KEY_5|KEY_6|KEY_7|-5|-|3|4|6|1|1|0");
   assert(set.setKey(SQLSETTING_CLIMATE,"")&&text("SELECT ifnull(szClimateKey, '-') FROM GameSettings;")=="-");
   assert(text(SETTINGS)=="1|7|M?d?1|A|-|KEY_0|KEY_1|KEY_2|-|KEY_4|KEY_5|KEY_6|KEY_7|-5|-|3|4|6|1|1|0");                                  // (a key that is set leaves the seven others as they are)
   { Untouched bad;assert(!set.setKey(static_cast<SQLSettingKeyTypes>(-1),"X")&&!set.setKey(NUM_SQLSETTING_KEYS,"X")&&!set.setKey(static_cast<SQLSettingKeyTypes>(1000),"X"));assert(bad.still()); }
   // The lists number their rows; an empty key is refused by the table.
   assert(set.addOption("A")&&set.addOption("B")&&set.addVictory("V")&&text(OPTIONS)=="0:A;1:B"&&text(VICTORIES)=="0:V");
   int const asserts=g_iFailedAsserts;assert(!set.addOption("")&&!set.addVictory("")&&g_iFailedAsserts==asserts&&text(OPTIONS)=="0:A;1:B"); }
 // XANA: 01-01-2027 Game labels typed in the game (Claude)
 // The two functions of the Match by themselves. They need a database and the settings row, like those of the
 // labels: without either, nothing is written, and the question answers false with an empty text.
 { defaultSettings();assert(DB.uninit());{ Untouched none;assert(!set.setMatch("M")&&matchOf()=="!");assert(none.still()); }
   newGame();{ Untouched setup;assert(!set.setMatch("M")&&matchOf()=="!");assert(setup.still()); }
   assert(SQLGameData().registerGame("0123456789abcdef","m",0));{ Untouched registered;assert(!set.setMatch("M")&&matchOf()=="!");assert(registered.still()); }
   // The row without a Match: the question answers true, with an empty text.
   assert(set.add(7,"m",L"s",3,4,-5,6,true)&&set.setLabels("A","B",true)&&matchOf().empty()&&text(MATCH_TYPE)=="null");
   int const commands=DB.getNumCommandsExecuted();
   assert(set.setMatch("Final")&&text(MATCH)=="Final"&&matchOf()=="Final"&&DB.getNumCommandsExecuted()==commands+1);
   // The Match's command writes its column and no other, and the labels' command leaves the Match as it is.
   assert(text(LABELS)=="A|B|1"&&set.setLabels("C",NULL,false)&&text(LABELS)=="C|-|0"&&text(MATCH)=="Final");
   assert(set.setMatch("Semi")&&text(MATCH)=="Semi"&&text(LABELS)=="C|-|0"&&text(SETTINGS)=="1|7|m|C|-|-|-|-|-|-|-|-|-|-5|s|3|4|6|1|0|0");
   // No text, an empty text and the word NONE are no Match: NULL, not an empty text. Any other text is a Match.
   { const char* const none[]={NULL,"","NONE"};
     for(int i=0;i<3;i++) assert(set.setMatch("again")&&text(MATCH)=="again"&&set.setMatch(none[i])&&text(MATCH_TYPE)=="null"&&matchOf().empty()); }
   assert(set.setMatch("none")&&text(MATCH)=="none"&&set.setMatch("NONE ")&&text(MATCH)=="NONE "&&set.setMatch(" NONE")&&matchOf()==" NONE");
   // Printable ASCII stays, any other byte is a question mark, and a long text is cut to what a command takes.
   int const asserts=g_iFailedAsserts;
   assert(set.setMatch("Fin\xE9 n\xC2\xB0\t1")&&text(MATCH)=="Fin? n???1"&&matchOf()=="Fin? n???1");
   assert(set.setMatch(std::string(200,'m').c_str())&&matchOf()==std::string(127,'m')&&g_iFailedAsserts==asserts);
   assert(set.setMatch((std::string(127,'n')+"x").c_str())&&matchOf()==std::string(127,'n')&&set.setMatch(std::string(127,'o').c_str())&&matchOf()==std::string(127,'o'));
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty()); }
 // XANA: 01-01-2027 Game labels typed in the game (Claude)
 // A folder without a name and a map script without one are NULL, not an empty text.
 { newGame();assert(SQLGameData().registerGame("0123456789abcdef","m",0)&&set.add(1,"",L"",1,1,1,1,false));
   assert(text("SELECT typeof(szModName) || typeof(szMapScriptName) FROM GameSettings;")=="nullnull"); }
 // A key of 127 bytes is the longest that a command takes, and is stored whole. The function that
 // judges a key, by itself: NULL and an empty key are no key, 128 bytes are too many.
 { defaultSettings();std::string const key127(KEY_128,127);const char* const world=g_worldKeys[1];g_worldKeys[1]=key127.c_str();int const asserts=g_iFailedAsserts;historyGame();
   assert(text("SELECT szWorldSizeKey FROM GameSettings;")==key127&&g_iFailedAsserts==asserts);g_worldKeys[1]=world;
   assert(SQLText::key(key127.c_str())==key127.c_str()&&SQLText::key(KEY_128).empty()&&SQLText::key(NULL).empty()&&SQLText::key("").empty()&&SQLText::key("KEY_\xC9").empty()); }
 // iMajorCivsAtStart: the participants without a parent that joined on the first turn on which anyone
 // joined. Not a colony of that very turn, and not one who joined later (a savegame from before the
 // settings existed gets its row at a load, long after the start).
 { defaultSettings();historyGame();g_testPlayers[2]=CvPlayer(2,2,2,true,false,false);g_game.recordParticipant(g_testPlayers[2]);assert(SQLParticipantData().setParent(P(2),P(1),5));
   assert(DB.exec("DELETE FROM GameSettings;"));g_game.recordSettings();assert(text("SELECT iMajorCivsAtStart FROM GameSettings;")=="4");
   assert(DB.exec("UPDATE Participant SET iTurnJoined = 7 WHERE iParticipantID = 3; DELETE FROM GameSettings;"));
   g_game.m_iTurn=90;g_game.recordSettings();assert(text("SELECT iMajorCivsAtStart FROM GameSettings;")=="3");
   // (The first turn on which anyone joined need not be the game's start turn. Five now: slot 2 has a player.)
   newGame();g_game.m_iStartTurn=0;g_game.m_iTurn=37;g_game.registerInDatabase();(void)shown(false);
   assert(text("SELECT (SELECT iStartTurn FROM Game) || ':' || (SELECT min(iTurnJoined) FROM Participant) || ':' || iMajorCivsAtStart FROM GameSettings;")=="0:37:5"); }
 // A settings row that cannot be written although everything is in place (a
 // trigger stands in for a full database): the game gives up its database.
 // The same for each of the commands that follow the row.
 { const char* const triggers[]={"CREATE TRIGGER NoSettings BEFORE INSERT ON GameSettings BEGIN SELECT RAISE(ABORT, 'refused'); END;",
     "CREATE TRIGGER NoLabels BEFORE UPDATE OF bUWAI ON GameSettings BEGIN SELECT RAISE(ABORT, 'refused'); END;",
     "CREATE TRIGGER NoKey BEFORE UPDATE OF szCalendarKey ON GameSettings WHEN NEW.szCalendarKey IS NOT NULL BEGIN SELECT RAISE(ABORT, 'refused'); END;",
     "CREATE TRIGGER NoOption BEFORE INSERT ON GameOption BEGIN SELECT RAISE(ABORT, 'refused'); END;",
     "CREATE TRIGGER NoVictory BEFORE INSERT ON GameVictory BEGIN SELECT RAISE(ABORT, 'refused'); END;"};
   defaultSettings();g_game.m_uiOptions=2;g_game.m_uiVictories=1;
   for(int k=0;k<5;k++)
   { newGame();assert(DB.exec(triggers[k]));int const asserts=g_iFailedAsserts;g_game.registerInDatabase();assert(g_iFailedAsserts==asserts+1);
     assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: the game's settings could not be written: thread 1"));
     assert(has(shown(true),"SQLite: given up: the game's settings could not be written. Database out of use now (game type 0).| SQLite error 1811 (constraint failed).")); } }
 // XANA: 01-01-2027 Game labels typed in the game (Claude)
 // The same for the command of the Match, which only a game with a Match runs: without one the trigger has nothing
 // to refuse, and the game is registered.
 { const char* const noMatch="CREATE TRIGGER NoMatch BEFORE UPDATE OF szMatch ON GameSettings BEGIN SELECT RAISE(ABORT, 'refused'); END;";
   defaultSettings();newGame();assert(DB.exec(noMatch));int asserts=g_iFailedAsserts;g_game.registerInDatabase();
   assert(g_iFailedAsserts==asserts&&DB.isValid()&&set.isRecorded()&&text(MATCH_TYPE)=="null");(void)shown(false);
   defineText("SQL_ARCHIVE_MATCH","Final");newGame();assert(DB.exec(noMatch));asserts=g_iFailedAsserts;g_game.registerInDatabase();assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: the game's settings could not be written: thread 1"));
   assert(has(shown(true),"SQLite: given up: the game's settings could not be written. Database out of use now (game type 0).| SQLite error 1811 (constraint failed)."));
   // Where the Match is written: when the two other labels are in the row (with them, bUWAI), and before the first
   // type key. Written anywhere else, this trigger would refuse it.
   newGame();assert(DB.exec("CREATE TRIGGER MatchInPlace BEFORE UPDATE OF szMatch ON GameSettings WHEN OLD.bUWAI IS NULL OR OLD.szHandicapKey IS NOT NULL "
     "BEGIN SELECT RAISE(ABORT, 'out of place'); END;"));
   asserts=g_iFailedAsserts;g_game.registerInDatabase();assert(g_iFailedAsserts==asserts&&DB.isValid()&&text(MATCH)=="Final"&&text("SELECT szHandicapKey FROM GameSettings;")=="HANDICAP_NOBLE");(void)shown(false); }
 // XANA: 01-01-2027 Game labels typed in the game (Claude)
 defaultSettings();assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"the settings of the game, its options and victories, and XANA: 01-01-2027 (Claude) the Match of the XML (a command only for a game that has one): passed\n";
}
static void names()
{
 gameType(GAME_SP_NEW);defaultSettings();SQLParticipantData who;
 std::string longName;for(int k=0;k<63;k++) longName+="\xC3\xA9";                          // 100 letters of two bytes, cut to 126 bytes
 // A registered game holds what its participants are called: the XML's name
 // of each leader and civilization, as UTF-8, whatever the bytes per character.
 historyGame();
 std::string const first="0:Alexander/Greece;1:Bj\xC3\xB6rn/Norv\xC3\xA8ge;2:Dido \xF0\x9F\x8E\xB2/\xE8\xBF\xA6\xE5\xA4\xAA\xE5\x9F\xBA;3:"+longName+"/England";
 assert(text(NAMES)==first);
 assert(text("SELECT length(szLeaderName) || ':' || length(CAST(szLeaderName AS BLOB)) FROM ParticipantName ORDER BY iParticipantID;")=="9:9;5:6;6:9;63:126");
 { Untouched named;g_game.nameParticipants();g_game.registerInDatabase();assert(named.still()); }
 // One who joins later is named with its row. In a slot that has had a holder,
 // both keep their own names: the names go by the keys in each one's row.
 { g_game.m_iTurn=90;g_testPlayers[2]=CvPlayer(2,2,2,true,false,false);int const before=DB.getNumCommandsExecuted();g_game.recordParticipant(g_testPlayers[2]);
   assert(DB.getNumCommandsExecuted()==before+3);                                                   // (a row, a name, a personality; the AI plays it)
   g_testPlayers[1].m_bAlive=false;g_testPlayers[1]=CvPlayer(1,0,2,true,false,false);g_game.recordParticipant(g_testPlayers[1]);assert(who.query(P(1))==5);
   assert(text(NAMES)==first+";4:\xE7\xA7\xA6\xE5\xA7\x8B\xE7\x9A\x87/China;5:Alexander/China");
   assert(who.queryLeaderKey(1)=="LEADER_B"&&who.queryCivKey(1)=="CIVILIZATION_B"&&who.queryLeaderKey(5)=="LEADER_A"&&who.queryCivKey(5)=="CIVILIZATION_C"&&who.queryLeaderKey(9).empty()&&who.queryCivKey(-1).empty()); }
 // A key that the XML does not know (any more), the key of another kind of
 // info, and a civilization without a name: a row without that name.
 { g_game.m_iTurn=95;assert(who.add(P(7),"LEADER_GONE","CIVILIZATION_F",false,95)&&who.add(P(8),"CIVILIZATION_A","LEADER_A",false,95)&&who.add(P(9),"LEADER_D","HANDICAP_NOBLE",false,95));
   int const before=DB.getNumCommandsExecuted();int const asserts=g_iFailedAsserts;g_game.nameParticipants();assert(DB.getNumCommandsExecuted()==before+3&&g_iFailedAsserts==asserts);
   assert(text("SELECT iParticipantID || ':' || ifnull(szLeaderName, '-') || '/' || ifnull(szCivName, '-') FROM ParticipantName WHERE iParticipantID > 5 ORDER BY iParticipantID;")=="6:-/-;7:-/-;8:Dido \xF0\x9F\x8E\xB2/-");
   assert(who.queryUnnamedAfter(-1)==-1&&who.queryUnnamedAfter(5)==-1);
   { Untouched named;g_game.nameParticipants();assert(named.still()); } }
 // The last civilization of the XML, which has more civilizations than leaders here, is found like any other.
 { historyGame();assert(who.add(P(7),"LEADER_E","CIVILIZATION_H",false,5));g_game.nameParticipants();
   assert(text("SELECT szLeaderName || '/' || szCivName FROM ParticipantName WHERE iParticipantID = 4;")==longName+"/Persia"); }
 // The names by themselves: wide text in, UTF-8 out; nobody twice, and nobody who is not there.
 { historyGame();int const asserts=g_iFailedAsserts;assert(!who.addNames(0,L"again",L"again")&&!who.addNames(99,L"nobody",L"nowhere")&&g_iFailedAsserts==asserts&&text(NAMES)==first);
   assert(who.add(P(7),"LEADER_A","CIVILIZATION_A",false,5)&&who.queryUnnamedAfter(-1)==4&&who.queryUnnamedAfter(3)==4&&who.queryUnnamedAfter(4)==-1);
   assert(who.addNames(4,NULL,L"")&&text("SELECT typeof(szLeaderName) || typeof(szCivName) FROM ParticipantName WHERE iParticipantID = 4;")=="nullnull"); }
 // A savegame can hold any participant ID: the loop goes over the rows that
 // are there. (An ID below 0 is not named; the game makes none.)
 { historyGame();assert(DB.exec("INSERT INTO Participant VALUES (2000000000, 9, 'LEADER_A', 'CIVILIZATION_A', 0, NULL, 0, 5), (2147483647, 10, 'LEADER_B', 'CIVILIZATION_B', 0, NULL, 0, 5), (-5, 11, 'LEADER_C', 'CIVILIZATION_C', 0, NULL, 0, 5);"));
   int const before=DB.getNumCommandsExecuted();g_game.nameParticipants();assert(DB.isValid()&&DB.getNumCommandsExecuted()==before+2);
   assert(text("SELECT iParticipantID || ':' || szLeaderName FROM ParticipantName WHERE iParticipantID NOT BETWEEN 0 AND 3 ORDER BY iParticipantID;")=="2000000000:Alexander;2147483647:Bj\xC3\xB6rn");
   { Untouched named;g_game.nameParticipants();assert(named.still()); } }
 // Without a database, and before the game has its row: nothing.
 { assert(DB.uninit());Untouched none;g_game.nameParticipants();assert(!who.addNames(0,L"a",L"b"));assert(g_iFailedAsserts==none.asserts&&gDLL->m_log.size()==none.lines); }
 { newGame();Untouched setup;g_game.nameParticipants();assert(setup.still()); }
 // Names that cannot be written although everything is in place: the game gives up its database.
 { newGame();assert(DB.exec("CREATE TRIGGER NoName BEFORE INSERT ON ParticipantName BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   int const asserts=g_iFailedAsserts;g_game.registerInDatabase();assert(g_iFailedAsserts==asserts+1&&!DB.isValid()&&DB.m_sqlite==NULL);
   assert(logged("given up: a participant's names could not be written: thread 1"));
   assert(has(shown(true),"SQLite: given up: a participant's names could not be written. Database out of use now (game type 0).| SQLite error 1811 (constraint failed).")); }
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"the names of the participants: passed\n";
}
static void personalities()
{
 gameType(GAME_SP_NEW);defaultSettings();SQLParticipantData who;
 // At the registration every participant gets its row: its leader head and
 // its personality, the start turn, and no war on record before it.
 historyGame();std::string const first="0:0:5:0:LEADER_A/LEADER_A;1:1:5:0:LEADER_B/LEADER_B;2:2:5:0:LEADER_D/LEADER_D;3:3:5:0:LEADER_E/LEADER_E";
 assert(text(REVISIONS)==first);
 assert(who.queryNewestPersonality()==3&&who.queryPersonality(0)==0&&who.queryPersonality(3)==3&&who.queryPersonality(4)==-1&&who.queryPersonality(-1)==-1);
 assert(who.isPersonality(1,"LEADER_B","LEADER_B")&&!who.isPersonality(1,"LEADER_B","LEADER_E")&&!who.isPersonality(1,"LEADER_E","LEADER_B")&&!who.isPersonality(1,"LEADER_B","")&&!who.isPersonality(1,"","LEADER_B")
   &&!who.isPersonality(9,"","")&&!who.isPersonality(9,"LEADER_B","LEADER_B"));
 // Random Personalities: the AI in slot 1 has the face of leader B and the personality of leader E.
 { newGame();person(1,4);g_game.registerInDatabase();(void)shown(false);
   assert(text(REVISIONS)=="0:0:5:0:LEADER_A/LEADER_A;1:1:5:0:LEADER_B/LEADER_E;2:2:5:0:LEADER_D/LEADER_D;3:3:5:0:LEADER_E/LEADER_E");
   assert(text("SELECT szLeaderKey FROM Participant WHERE iParticipantID = 1;")=="LEADER_B"); }
 // A change (CvPlayer::setPersonalityType tells the game): one command, one
 // row with the turn, one line for the log and the debugger, nothing for the screen.
 historyGame();
 { g_game.m_iTurn=60;person(1,2);int const before=DB.getNumCommandsExecuted();g_game.recordPersonality(g_testPlayers[1]);
   assert(DB.getNumCommandsExecuted()==before+1&&text(REVISIONS)==first+";4:1:60:0:LEADER_B/LEADER_C");
   assert(logged("personality 4: slot 1, turn 60: thread 1 (database opened by 1), game type 0, image "));assert(debugOutput().back()==lastLog());assert(silent()); }
 // A change that changes nothing writes nothing: told again on this turn or a later one, no command, no row, no line.
 { Untouched same;g_game.recordPersonality(g_testPlayers[1]);g_game.m_iTurn=61;g_game.recordPersonality(g_testPlayers[1]);g_game.recordPersonality(g_testPlayers[0]);
   g_game.recordPersonality(g_testPlayers[3]);g_game.recordPersonality(g_testPlayers[4]);assert(same.still()); }
 // There and back on one turn: two rows. The newest row of a participant is what holds.
 { person(0,3);g_game.recordPersonality(g_testPlayers[0]);person(0,0);g_game.recordPersonality(g_testPlayers[0]);
   assert(text("SELECT iPersonalityID || ':' || iTurn || ':' || szPersonalityKey FROM ParticipantPersonality WHERE iParticipantID = 0 ORDER BY iPersonalityID;")=="0:5:LEADER_A;5:61:LEADER_D;6:61:LEADER_A");
   assert(who.isPersonality(0,"LEADER_A","LEADER_A")&&!who.isPersonality(0,"LEADER_A","LEADER_D")&&who.queryPersonality(0)==6&&who.queryNewestPersonality()==6); }
 // The leader head changes in place (CvPlayer::changeLeader sets the
 // personality anew, and the setter tells the game) while the personality
 // stays, as Random Personalities can pick it: a row. Table Participant keeps
 // the leader that the participant joined with.
 { historyGame();g_game.m_iTurn=20;head(1,2);int const before=DB.getNumCommandsExecuted();g_game.recordPersonality(g_testPlayers[1]);
   assert(DB.getNumCommandsExecuted()==before+1&&text(REVISIONS)==first+";4:1:20:0:LEADER_C/LEADER_B");
   assert(logged("personality 4: slot 1, turn 20: thread 1")&&text("SELECT szLeaderKey FROM Participant WHERE iParticipantID = 1;")=="LEADER_B");
   assert(who.isPersonality(1,"LEADER_C","LEADER_B")&&!who.isPersonality(1,"LEADER_B","LEADER_B")&&!who.isPersonality(1,"LEADER_C","LEADER_C")&&!who.isPersonality(1,"","LEADER_B")&&!who.isPersonality(1,"LEADER_C",""));
   { Untouched same;g_game.recordPersonality(g_testPlayers[1]);assert(same.still()); }
   // Both at once, and the head alone back again.
   head(1,3);person(1,3);g_game.recordPersonality(g_testPlayers[1]);head(1,1);g_game.recordPersonality(g_testPlayers[1]);
   assert(text(REVISIONS)==first+";4:1:20:0:LEADER_C/LEADER_B;5:1:20:0:LEADER_D/LEADER_D;6:1:20:0:LEADER_B/LEADER_D");
   // A leader head or a personality without a key that a command takes (none
   // at all, a number beyond the leaders, a key that is not UTF-8 or has 128
   // bytes) is NULL: no failed assertion, the database kept. NULL again is no change.
   int const asserts=g_iFailedAsserts;head(1,5);g_game.recordPersonality(g_testPlayers[1]);
   { Untouched none;head(1,-1);g_game.recordPersonality(g_testPlayers[1]);head(1,7);g_game.recordPersonality(g_testPlayers[1]);head(1,1000000);g_game.recordPersonality(g_testPlayers[1]);
     head(1,6);g_game.recordPersonality(g_testPlayers[1]);head(1,INT_MIN);g_game.recordPersonality(g_testPlayers[1]);assert(none.still()); }
   head(1,1);person(1,6);g_game.recordPersonality(g_testPlayers[1]);
   { Untouched none;person(1,-1);g_game.recordPersonality(g_testPlayers[1]);person(1,5);g_game.recordPersonality(g_testPlayers[1]);person(1,NUM_LEADERS);g_game.recordPersonality(g_testPlayers[1]);assert(none.still()); }
   assert(DB.isValid()&&g_iFailedAsserts==asserts&&text(REVISIONS)==first+";4:1:20:0:LEADER_C/LEADER_B;5:1:20:0:LEADER_D/LEADER_D;6:1:20:0:LEADER_B/LEADER_D;7:1:20:0:-/LEADER_D;8:1:20:0:LEADER_B/-");
   assert(who.isPersonality(1,"LEADER_B","")); }
 // iWarsBefore: how many wars were on record when the row was written. It
 // orders a change against every war of the game, also on one turn.
 { historyGame();g_game.m_iTurn=30;declare(0,1);person(4,0);g_game.recordPersonality(g_testPlayers[4]);declare(1,4);declare(4,0);person(4,1);g_game.recordPersonality(g_testPlayers[4]);
   assert(text("SELECT iPersonalityID || ':' || iTurn || ':' || iWarsBefore || ':' || szPersonalityKey FROM ParticipantPersonality WHERE iParticipantID = 3 ORDER BY iPersonalityID;")=="3:5:0:LEADER_E;4:30:1:LEADER_A;5:30:3:LEADER_B");
   assert(text("SELECT group_concat(iWarID, ',') FROM (SELECT iWarID FROM War WHERE iWarID < (SELECT iWarsBefore FROM ParticipantPersonality WHERE iPersonalityID = 4) ORDER BY iWarID);")=="0");
   // A war that has ended still counts: the number is that of the rows of table War, not of the wars that are running.
   g_game.m_iTurn=31;g_game.recordWarEnd(0,1,false);person(4,2);g_game.recordPersonality(g_testPlayers[4]);
   assert(text("SELECT iTurn || ':' || iWarsBefore || ':' || (SELECT count(*) FROM War WHERE iEndTurn IS NULL) FROM ParticipantPersonality WHERE iPersonalityID = 6;")=="31:3:2"); }
 // The function by itself: true and no command for the two keys that hold,
 // one command if either differs; false if there is no such participant.
 { historyGame();Untouched same;assert(who.setPersonality(0,"LEADER_A","LEADER_A",99)&&!who.setPersonality(4,"LEADER_A","LEADER_A",99)&&!who.setPersonality(-1,"LEADER_A","LEADER_A",99));assert(same.still());
   int const before=DB.getNumCommandsExecuted();
   assert(who.setPersonality(0,NULL,"LEADER_A",21)&&who.setPersonality(0,LEADERS[6],"LEADER_A",22)&&who.setPersonality(0,"","LEADER_A",23)&&who.setPersonality(0,"LEADER_A","LEADER_A",24)&&who.setPersonality(0,"LEADER_A",NULL,25));
   assert(DB.getNumCommandsExecuted()==before+3&&text("SELECT iTurn || ':' || ifnull(szLeaderKey, '-') || '/' || ifnull(szPersonalityKey, '-') FROM ParticipantPersonality WHERE iParticipantID = 0 ORDER BY iPersonalityID;")=="5:LEADER_A/LEADER_A;21:-/LEADER_A;24:LEADER_A/LEADER_A;25:LEADER_A/-"); }
 // Whose row a slot's newest row is. A player that the game's iterators do not
 // list is not spoken for: a dead one, a minor civ, the barbarians, a slot
 // without a player, and a player that is being set up in a slot. Slot 1's
 // holder dies; a colony is set up there with another personality
 // (CvGame::addPlayer and CvPlayer::initInGame set it before the newcomer has
 // its row). The dead holder's rows stay as they are.
 { historyGame();g_game.m_iTurn=70;std::string const before=text(REVISIONS);
   g_testPlayers[1].m_bAlive=false;
   { Untouched dead;person(1,0);g_game.recordPersonality(g_testPlayers[1]);assert(dead.still()); }                       // (addPlayer, on the slot's old player)
   CvPlayer colony(1,4,4,true,false,false);colony.m_ePersonality=static_cast<LeaderHeadTypes>(3);
   { Untouched early;g_game.recordPersonality(colony);assert(early.still()); }                                            // (initInGame: alive, not listed yet)
   { Untouched others;g_game.recordPersonality(g_testPlayers[5]);g_game.recordPersonality(g_testPlayers[6]);g_game.recordPersonality(CvPlayer(9,0,0,true,false,false));
     g_game.recordPersonality(g_testPlayers[2]);assert(others.still()); }
   // The newcomer's row, and with it its name and its personality, on the turn of joining; no line for these.
   int const commands=DB.getNumCommandsExecuted();size_t const lines=gDLL->m_log.size();
   g_game.recordParticipant(colony);g_testPlayers[1]=colony;
   assert(DB.getNumCommandsExecuted()==commands+3&&gDLL->m_log.size()==lines);
   assert(who.query(P(1))==4&&text(REVISIONS)==before+";4:4:70:0:LEADER_E/LEADER_D"&&who.queryPersonality(1)==1&&who.queryPersonality(4)==4);
   // From now on the slot speaks for the newcomer.
   g_game.m_iTurn=71;person(1,1);g_game.recordPersonality(g_testPlayers[1]);assert(text(REVISIONS)==before+";4:4:70:0:LEADER_E/LEADER_D;5:4:71:0:LEADER_E/LEADER_B");
   assert(logged("personality 5: slot 1, turn 71: thread 1")); }
 // Python adds a player to slot 1 with the CIVILIZATION of the slot's dead
 // holder (CvGame::addPlayer takes any): neither the slot's old player object
 // nor the newcomer before its row is listed by the game. Nothing is written.
 { historyGame();g_game.m_iTurn=70;g_testPlayers[1].m_bAlive=false;std::string const before=text(REVISIONS);
   { Untouched old;head(1,3);person(1,4);g_game.recordPersonality(g_testPlayers[1]);assert(old.still()); }
   CvPlayer newcomer(1,3,1,true,false,false);newcomer.m_ePersonality=static_cast<LeaderHeadTypes>(0);
   { Untouched early;g_game.recordPersonality(newcomer);assert(early.still()); }
   g_game.recordParticipant(newcomer);g_testPlayers[1]=newcomer;assert(who.query(P(1))==4&&text(REVISIONS)==before+";4:4:70:0:LEADER_D/LEADER_A"); }
 // A player that the game lists, in a slot whose newest row has another
 // civilization (the row is a former holder's; XANA: 12-23-2026 (Claude) or
 // the civilization has been changed in place and the game has not been
 // told yet, which CvPlayer::changeCiv does at its end, recordCivChange):
 // the row is not that player's, and nothing is written. Nor for a living major civ without any row
 // (WorldBuilder brought it to life).
 { historyGame();g_game.m_iTurn=71;g_testPlayers[4].m_eCiv=static_cast<CivilizationTypes>(2);Untouched other;person(4,0);g_game.recordPersonality(g_testPlayers[4]);g_game.recordPersonality(g_testPlayers[4],true);
   g_testPlayers[4].m_eCiv=NO_CIVILIZATION;g_game.recordPersonality(g_testPlayers[4]);g_game.recordPersonality(g_testPlayers[4],true);
   g_testPlayers[4].m_eCiv=static_cast<CivilizationTypes>(6);g_game.recordPersonality(g_testPlayers[4]);                                    // (a key that a command would refuse names nobody)
   g_testPlayers[2].m_bAlive=true;person(2,0);g_game.recordPersonality(g_testPlayers[2]);g_game.recordPersonality(g_testPlayers[2],true);g_testPlayers[2].m_bAlive=false;assert(other.still());
   g_testPlayers[4].m_eCiv=static_cast<CivilizationTypes>(4);g_game.recordPersonality(g_testPlayers[4]);assert(text("SELECT iTurn || ':' || szPersonalityKey FROM ParticipantPersonality WHERE iPersonalityID = 4;")=="71:LEADER_A"); }
 assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
 // Not while the game is not recording: no database, its setup (no row of the game), before final initialization.
 { assert(DB.uninit());Untouched none;g_game.recordPersonality(g_testPlayers[0]);g_game.recordPersonality(g_testPlayers[0],true);assert(!who.setPersonality(0,"LEADER_A","LEADER_B",1));assert(none.still()); }
 { newGame();Untouched setup;person(0,2);g_game.recordPersonality(g_testPlayers[0]);g_game.recordPersonality(g_testPlayers[0],true);assert(!who.setPersonality(0,"LEADER_A","LEADER_A",1));assert(setup.still()); }
 { historyGame();g_game.m_bFinalInitialized=false;Untouched early;person(0,2);g_game.recordPersonality(g_testPlayers[0]);assert(early.still());g_game.m_bFinalInitialized=true; }
 // Saved, changed, loaded: the personalities of the save; the change again gives the same bytes.
 { historyGame();g_game.m_iTurn=30;FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);Bytes const then=imageOf(raw());
   person(4,0);g_game.recordPersonality(g_testPlayers[4]);Bytes const on=imageOf(raw());unsigned const digest=DB.getCommandDigest();
   assert(load(save.bytes()));assert(imageOf(raw())==then);g_game.recordPersonality(g_testPlayers[4]);assert(imageOf(raw())==on&&DB.getCommandDigest()==digest); }
 // A row that cannot be written although everything is in place: the game gives up its database.
 { historyGame();assert(DB.exec("CREATE TRIGGER NoPersonality BEFORE INSERT ON ParticipantPersonality BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   int const asserts=g_iFailedAsserts;person(1,3);g_game.recordPersonality(g_testPlayers[1]);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: a participant's personality could not be written: thread 1"));
   assert(has(shown(true),"SQLite: given up: a participant's personality could not be written. Database out of use now (game type 0).| SQLite error 1811 (constraint failed)."));
   { Untouched gone;g_game.recordPersonality(g_testPlayers[1]);assert(gone.still()); } }
 // The same for the row of one who joins.
 { historyGame();assert(DB.exec("CREATE TRIGGER NoPersonality BEFORE INSERT ON ParticipantPersonality BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   int const asserts=g_iFailedAsserts;g_testPlayers[2]=CvPlayer(2,2,2,true,true,false);g_game.recordParticipant(g_testPlayers[2]);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid());assert(logged("given up: a participant's personality could not be written: thread 1"));(void)shown(true); }
 // A participant whose leader or civilization key a command refuses still
 // costs the game its database: no cut key, no invented one, and nothing lands
 // on the slot's former holder. Here a colony in slot 1 whose key has 128 bytes.
 for(int which=0;which<2;which++)
 { historyGame();g_game.m_iTurn=70;g_testPlayers[1].m_bAlive=false;CvPlayer colony(1,which==0?6:2,which==0?2:6,true,true,false);
   int const asserts=g_iFailedAsserts;g_game.recordParticipant(colony);assert(g_iFailedAsserts==asserts+2&&!DB.isValid()&&DB.m_sqlite==NULL);   // (the refused command, and the giving up)
   assert(logged("given up: a participant's row could not be written: thread 1"));(void)shown(true); }
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"leader heads and personalities: passed\n";
}
static void controls()
{
 gameType(GAME_SP_NEW);defaultSettings();SQLParticipantData who;
 // At the registration, a row for each participant that the AI does not play:
 // the human (slot 0), and the human of a game in AI Auto Play (slot 3, participant 2).
 historyGame();std::string const first="0:0:5:0:HUMAN;1:2:5:0:AUTOPLAY";
 assert(text(CONTROLS)==first);
 assert(who.queryControl(0)=="HUMAN"&&who.queryControl(1)=="AI"&&who.queryControl(2)=="AUTOPLAY"&&who.queryControl(3)=="AI"&&who.queryControl(99)=="AI"&&who.queryNewestControl()==1);
 // AI Auto Play from the game's first turn: the human's row of the
 // registration, and a second row on the same turn when Auto Play starts
 // (CvPlayer::setHumanDisabled tells the game). One command, one line for the
 // log and the debugger, nothing for the screen.
 { g_testPlayers.clear();g_testPlayers.push_back(CvPlayer(0,0,0,true,true,false));g_testPlayers.push_back(CvPlayer(1,1,1,true,false,false));
   newGame();g_game.m_iStartTurn=0;g_game.m_iTurn=0;g_game.registerInDatabase();(void)shown(false);assert(text(CONTROLS)=="0:0:0:0:HUMAN");
   // (isHuman is off while Auto Play runs the player. Should it ever not be: Auto Play is what counts.)
   seat(0,true,true);int const before=DB.getNumCommandsExecuted();g_game.recordControl(g_testPlayers[0]);seat(0,false,true);
   assert(DB.getNumCommandsExecuted()==before+1&&text(CONTROLS)=="0:0:0:0:HUMAN;1:0:0:0:AUTOPLAY");
   assert(logged("control 1: slot 0, turn 0, AUTOPLAY: thread 1 (database opened by 1), game type 0, image "));assert(debugOutput().back()==lastLog());
   // (During Auto Play the screen is given major events only, and the log line is none.)
   assert(!DB.isStatusPending());
   // A change that changes nothing writes nothing.
   { Untouched same;g_game.recordControl(g_testPlayers[0]);g_game.m_iTurn=9;g_game.recordControl(g_testPlayers[0]);g_game.recordControl(g_testPlayers[1]);assert(same.still()); }
   // Auto Play ends 40 turns later: the human plays again.
   g_game.m_iTurn=40;seat(0,true,false);g_game.recordControl(g_testPlayers[0]);assert(text(CONTROLS)=="0:0:0:0:HUMAN;1:0:0:0:AUTOPLAY;2:0:40:0:HUMAN");
   assert(logged("control 2: slot 0, turn 40, HUMAN: thread 1")&&who.queryControl(0)=="HUMAN"&&who.queryNewestControl()==2);
   // The human's seat passes to another civ (CvGame::changeHumanPlayer; the
   // host of Auto Play is conquered, Rise & Fall): the one is the AI's from
   // now on, the other a person's. The AI gets a row only as a change.
   g_game.m_iTurn=50;seat(0,false,false);g_game.recordControl(g_testPlayers[0]);seat(1,true,false);g_game.recordControl(g_testPlayers[1]);
   assert(text(CONTROLS)=="0:0:0:0:HUMAN;1:0:0:0:AUTOPLAY;2:0:40:0:HUMAN;3:0:50:0:AI;4:1:50:0:HUMAN"&&who.queryControl(0)=="AI"&&who.queryControl(1)=="HUMAN");
   { Untouched same;g_game.recordControl(g_testPlayers[0]);g_game.recordControl(g_testPlayers[1]);assert(same.still()); }
   // The new seat on Auto Play at once: two rows of one turn. And iWarsBefore, as for the personalities.
   declare(0,1);seat(1,false,true);g_game.recordControl(g_testPlayers[1]);
   assert(text("SELECT iControlID || ':' || iTurn || ':' || iWarsBefore || ':' || szControlKey FROM ParticipantControl WHERE iParticipantID = 1 ORDER BY iControlID;")=="4:50:0:HUMAN;5:50:1:AUTOPLAY");
   // (A war that has ended still counts.)
   g_game.recordWarEnd(0,1,false);seat(1,true,false);g_game.recordControl(g_testPlayers[1]);
   assert(text("SELECT iWarsBefore || ':' || szControlKey || ':' || (SELECT count(*) FROM War WHERE iEndTurn IS NULL) FROM ParticipantControl WHERE iControlID = 6;")=="1:HUMAN:0");
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty()); }
 // The function by itself: true and no command for what holds (the AI for one
 // without a row), a command for a change; false if there is no such participant or no key.
 { historyGame();Untouched same;assert(who.setControl(0,"HUMAN",9)&&who.setControl(1,"AI",9)&&who.setControl(2,"AUTOPLAY",9)&&!who.setControl(4,"HUMAN",9)&&!who.setControl(-1,"AI",9)&&!who.setControl(0,NULL,9));assert(same.still());
   int const before=DB.getNumCommandsExecuted();assert(who.setControl(1,"HUMAN",9)&&who.setControl(1,"AI",9)&&who.setControl(1,"AI",10));
   assert(DB.getNumCommandsExecuted()==before+2&&text(CONTROLS)==first+";2:1:9:0:HUMAN;3:1:9:0:AI");
   int const asserts=g_iFailedAsserts;assert(!who.setControl(0,"",9)&&g_iFailedAsserts==asserts&&text(CONTROLS)==first+";2:1:9:0:HUMAN;3:1:9:0:AI"); }   // (an empty key: refused by the table)
 // Whose row a slot's newest row is, as for the personalities. Slot 0's holder
 // (the human) dies, and another player is set up in the slot: what its
 // setters tell the game before it has its row lands on nobody.
 { historyGame();g_game.m_iTurn=70;g_testPlayers[0].m_bAlive=false;
   { Untouched dead;seat(0,false,false);g_game.recordControl(g_testPlayers[0]);seat(0,true,false);g_game.recordControl(g_testPlayers[0]);assert(dead.still()); }
   CvPlayer newcomer(0,1,2,true,false,true);
   { Untouched early;g_game.recordControl(newcomer);newcomer.m_bHumanDisabled=false;g_game.recordControl(newcomer);assert(early.still()); }
   { Untouched others;g_game.recordControl(g_testPlayers[5]);g_game.recordControl(g_testPlayers[6]);g_game.recordControl(CvPlayer(9,0,0,true,true,false));g_game.recordControl(g_testPlayers[2]);assert(others.still()); }
   // A newcomer that the AI plays (a colony) gets no row; one that a person plays gets its row with its participant, and no line.
   int const commands=DB.getNumCommandsExecuted();size_t const lines=gDLL->m_log.size();g_game.recordParticipant(newcomer);g_testPlayers[0]=newcomer;
   assert(DB.getNumCommandsExecuted()==commands+3&&gDLL->m_log.size()==lines&&who.query(P(0))==4&&text(CONTROLS)==first);
   g_testPlayers[1].m_bAlive=false;CvPlayer joiner(1,2,3,true,true,false);g_game.recordParticipant(joiner);g_testPlayers[1]=joiner;
   assert(DB.getNumCommandsExecuted()==commands+7&&gDLL->m_log.size()==lines&&who.query(P(1))==5&&text(CONTROLS)==first+";2:5:70:0:HUMAN");
   // From now on the slots speak for the newcomers: participant 0's rows stay as they are.
   g_game.m_iTurn=71;seat(0,true,false);g_game.recordControl(g_testPlayers[0]);seat(1,false,true);g_game.recordControl(g_testPlayers[1]);
   assert(text(CONTROLS)==first+";2:5:70:0:HUMAN;3:4:71:0:HUMAN;4:5:71:0:AUTOPLAY"&&who.queryControl(0)=="HUMAN"&&who.queryControl(4)=="HUMAN"&&who.queryControl(5)=="AUTOPLAY");
   assert(logged("control 4: slot 1, turn 71, AUTOPLAY: thread 1")); }                                                    // (the line names the slot, not the participant, which is 5)
 // A listed player in a slot whose newest row has another civilization, and a living major civ without a row: nothing.
 { historyGame();g_testPlayers[4].m_eCiv=static_cast<CivilizationTypes>(2);Untouched other;seat(4,true,false);g_game.recordControl(g_testPlayers[4]);g_game.recordControl(g_testPlayers[4],true);
   g_testPlayers[2].m_bAlive=true;seat(2,true,false);g_game.recordControl(g_testPlayers[2]);g_game.recordControl(g_testPlayers[2],true);g_testPlayers[2].m_bAlive=false;assert(other.still()); }
 // What the functions above never send, the tables themselves refuse (another program that changes the
 // image is the only way in): a row for nobody, an empty key, an ID that is taken, a turn or a number
 // of wars below 0, a text where a number belongs, a flag that is neither 0 nor 1, a second settings row.
 { historyGame();Untouched rows;
   const char* const bad[]={"INSERT INTO ParticipantPersonality VALUES (9, 77, 5, 0, 'LEADER_A', 'LEADER_A');","INSERT INTO ParticipantPersonality VALUES (9, 0, 5, 0, '', 'LEADER_A');",
     "INSERT INTO ParticipantPersonality VALUES (9, 0, 5, 0, 'LEADER_A', '');","INSERT INTO ParticipantPersonality VALUES (0, 0, 5, 0, NULL, NULL);","INSERT INTO ParticipantPersonality VALUES (9, 0, -1, 0, NULL, NULL);",
     "INSERT INTO ParticipantPersonality VALUES (9, 0, 5, -1, NULL, NULL);","INSERT INTO ParticipantPersonality VALUES (9, 0, 'five', 0, NULL, NULL);",
     "INSERT INTO ParticipantControl VALUES (9, 77, 5, 0, 'HUMAN');","INSERT INTO ParticipantControl VALUES (9, 0, 5, 0, NULL);","INSERT INTO ParticipantControl VALUES (9, 0, 5, 0, '');",
     "INSERT INTO ParticipantControl VALUES (0, 0, 5, 0, 'AI');","INSERT INTO ParticipantControl VALUES (9, 0, -1, 0, 'AI');","INSERT INTO ParticipantControl VALUES (9, 0, 5, -1, 'AI');",
     "INSERT INTO ParticipantName VALUES (77, 'a', 'b');","INSERT INTO ParticipantName VALUES (0, 'a', 'b');","INSERT INTO GameOption VALUES (0, NULL);","INSERT INTO GameOption VALUES (0, '');","INSERT INTO GameVictory VALUES (0, '');",
     "UPDATE GameSettings SET bScenario = 2;","UPDATE GameSettings SET bUWAI = 2;","UPDATE GameSettings SET iMajorCivsAtStart = -1;","UPDATE GameSettings SET iSingleton = 2;","UPDATE GameSettings SET iModID = NULL;",
     "UPDATE GameSettings SET iMapWidth = 'wide';","INSERT INTO GameSettings (iSingleton, iModID, iStartYear, iMapWidth, iMapHeight, iMaxTurns, bScenario, iMajorCivsAtStart) VALUES (1, 0, 0, 0, 0, 0, 0, 0);"};
   for(size_t k=0;k<sizeof(bad)/sizeof(bad[0]);k++) { int const rc=sqlite3_exec(raw(),bad[k],NULL,NULL,NULL);if((rc&0xFF)!=SQLITE_CONSTRAINT) { std::cerr<<bad[k]<<": "<<rc<<"\n";assert(false); } }
   assert(rows.still()); }
 // Not while the game is not recording: no database, its setup, before final initialization.
 { assert(DB.uninit());Untouched none;g_game.recordControl(g_testPlayers[0]);g_game.recordControl(g_testPlayers[0],true);assert(!who.setControl(0,"HUMAN",1));assert(none.still()); }
 { newGame();Untouched setup;g_game.recordControl(g_testPlayers[0]);g_game.recordControl(g_testPlayers[0],true);assert(!who.setControl(0,"HUMAN",1));assert(setup.still()); }
 { historyGame();g_game.m_bFinalInitialized=false;Untouched early;seat(0,false,true);g_game.recordControl(g_testPlayers[0]);assert(early.still());g_game.m_bFinalInitialized=true; }
 // Saved, changed, loaded: the rows of the save; the change again gives the same bytes.
 { historyGame();g_game.m_iTurn=30;FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);Bytes const then=imageOf(raw());
   seat(0,false,true);g_game.recordControl(g_testPlayers[0]);Bytes const on=imageOf(raw());unsigned const digest=DB.getCommandDigest();
   assert(load(save.bytes()));assert(imageOf(raw())==then);g_game.recordControl(g_testPlayers[0]);assert(imageOf(raw())==on&&DB.getCommandDigest()==digest); }
 // A row that cannot be written although everything is in place: the game
 // gives up its database, for a change and for one who joins.
 { historyGame();assert(DB.exec("CREATE TRIGGER NoControl BEFORE INSERT ON ParticipantControl BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   int const asserts=g_iFailedAsserts;seat(0,false,true);g_game.recordControl(g_testPlayers[0]);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: a participant's control could not be written: thread 1"));
   assert(has(shown(true),"SQLite: given up: a participant's control could not be written. Database out of use now (game type 0).| SQLite error 1811 (constraint failed)."));
   { Untouched gone;g_game.recordControl(g_testPlayers[0]);assert(gone.still()); } }
 { historyGame();assert(DB.exec("CREATE TRIGGER NoControl BEFORE INSERT ON ParticipantControl BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   int const asserts=g_iFailedAsserts;g_testPlayers[2]=CvPlayer(2,2,2,true,true,false);g_game.recordParticipant(g_testPlayers[2]);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid());assert(logged("given up: a participant's control could not be written: thread 1"));(void)shown(true); }
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"who plays a participant: passed\n";
}
// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)

// Damaged copies of a good image, each with a matching hash. Either the
// loader refuses the copy, or the game can use it: the commands below run
// without SQLite reporting a damaged database, and a final check passes.
static unsigned g_x=1;
static unsigned rnd(unsigned n) { g_x^=g_x<<13;g_x^=g_x>>17;g_x^=g_x<<5;return g_x%n; }
static void fuzz(int count)
{
 newGame();assert(play(0,STEPS));Bytes const good=imageOf(raw());
 int const commands=DB.getNumCommandsExecuted();unsigned const digest=DB.getCommandDigest();
 int header=0,version=0,content=0,accepted=0,same=0;std::set<Bytes> seen;
 for(int i=0;i<count;i++)
 {
  Bytes b=good;
  // A quarter of the damage goes to the 100-byte header, the rest anywhere.
  // (Where the schema's rows are depends on their length: here they have
  // moved off page 1, which keeps stale bytes that SQLite never reads.)
  size_t const at=rnd(4)==0?rnd(100):rnd(static_cast<unsigned>(b.size()));
  switch(rnd(5)) {
   case 0: b[at]^=static_cast<char>(1u<<rnd(8)); break;
   case 1: b[at]=static_cast<char>(rnd(256)); break;
   case 2: for(size_t j=at;j<b.size()&&j<at+4;j++) b[j]=static_cast<char>(rnd(256)); break;
   case 3: for(size_t j=at;j<b.size()&&j<at+1+rnd(64);j++) b[j]=0; break;
   default: { size_t const from=rnd(static_cast<unsigned>(b.size())); for(size_t j=0;j<32&&at+j<b.size()&&from+j<b.size();j++) b[at+j]=good[from+j]; } }
  if(b==good||!seen.insert(b).second) { same++;continue; }
  if(!load(section(b,commands,digest)))
  { if(logged("refused: header")) header++; else if(logged("refused: version")) version++; else { assert(logged("refused: content"));content++; }
    continue; }
  accepted++;
  // An accepted image may hold other rows, so a command may fail (a slot
  // without a participant, a constraint). It must not fail as a damaged database.
  SQLParticipantData who;
  for(int j=0;j<12;j++)
  { who.add(static_cast<PlayerTypes>(5+j%3),"LEADER_Z","CIVILIZATION_Z",false,300+j);
    int const rc=sqlite3_errcode(raw());assert(rc!=SQLITE_CORRUPT&&rc!=SQLITE_NOTADB&&rc!=SQLITE_INTERNAL);
    who.setParent(static_cast<PlayerTypes>(5+j%3),static_cast<PlayerTypes>(j%5),300+j);
    int const rc2=sqlite3_errcode(raw());assert(rc2!=SQLITE_CORRUPT&&rc2!=SQLITE_NOTADB&&rc2!=SQLITE_INTERNAL); }
  assert(text("PRAGMA integrity_check;")=="ok");
  FDataStreamBase out;DB.saveImage(&out);assert(getAt(out.bytes(),0)>0);
 }
 assert(header+version+content+accepted+same==count);assert(header>0&&content>0);
 std::cout<<"damaged images with a matching hash: "<<count<<" tried, "<<same<<" unchanged or repeated, "<<header<<" refused by the header, "
   <<version<<" refused by their version, "<<content<<" refused by their content, "<<accepted<<" accepted and then used without an error from SQLite\n";
 assert(DB.uninit());
}

// XANA: 12-20-2026 War history in the game's database (Claude)
// An image as a DLL of schema version v left it in a savegame: the steps of
// the versions up to v, on a database of the make that the manager produces,
// with a game and four participants (one of them a colony) in its tables.
static const char* const OLD_ROWS="0:0:LEADER_A:CIVILIZATION_A:1:-:0:0;1:1:LEADER_B:CIVILIZATION_B:0:-:0:0;2:2:LEADER_C:CIVILIZATION_C:0:-:0:0;3:3:LEADER_D:CIVILIZATION_D:0:0:1:120";
static Bytes imageOfVersion(int v)
{ sqlite3* db=NULL;int rc=sqlite3_open(":memory:",&db);assert(rc==SQLITE_OK);
  rc=sqlite3_exec(db,"PRAGMA page_size = 1024; PRAGMA foreign_keys = ON;",NULL,NULL,NULL);assert(rc==SQLITE_OK);
  int steps=0;
  for(int i=0;i<GameDatabaseSchema::iNumSteps;i++)
  { if(GameDatabaseSchema::aSteps[i].iVersion>v) continue;
    rc=sqlite3_exec(db,GameDatabaseSchema::aSteps[i].szSQL,NULL,NULL,NULL);assert(rc==SQLITE_OK);steps++; }
  assert(steps>0&&steps<GameDatabaseSchema::iNumSteps);
  rc=sqlite3_exec(db,"INSERT INTO Game VALUES (1, '0123456789abcdef', '" SQL_RULESET_KEY "', 0);"
    "INSERT INTO Participant VALUES (0, 0, 'LEADER_A', 'CIVILIZATION_A', 1, NULL, 0, 0), (1, 1, 'LEADER_B', 'CIVILIZATION_B', 0, NULL, 0, 0),"
    " (2, 2, 'LEADER_C', 'CIVILIZATION_C', 0, NULL, 0, 0), (3, 3, 'LEADER_D', 'CIVILIZATION_D', 0, 0, 1, 120);",NULL,NULL,NULL);assert(rc==SQLITE_OK);
  std::ostringstream number;number<<"PRAGMA user_version = "<<v<<";";
  rc=sqlite3_exec(db,number.str().c_str(),NULL,NULL,NULL);assert(rc==SQLITE_OK);
  Bytes const out=imageOf(db);sqlite3_close(db);return out; }
static const char* const SCHEMA="SELECT type || '|' || name || '|' || tbl_name || '|' || ifnull(sql, '') FROM sqlite_schema ORDER BY type, name;";
// XANA: 12-21-2026 Schema version 3 of the game's database (Claude)
// How many rows each table of schema version 3 has, in the order of the steps.
static const char* const ROWS_OF_3="SELECT (SELECT count(*) FROM GameSettings) || ':' || (SELECT count(*) FROM GameOption) || ':' || (SELECT count(*) FROM GameVictory) || ':' || (SELECT count(*) FROM ParticipantName)"
  " || ':' || (SELECT count(*) FROM ParticipantPersonality) || ':' || (SELECT count(*) FROM ParticipantControl) || ':' || (SELECT count(*) FROM Contact) || ':' || (SELECT count(*) FROM WarEvaluation)"
  " || ':' || (SELECT count(*) FROM LastCityLoss) || ':' || (SELECT count(*) FROM Elimination) || ':' || (SELECT count(*) FROM ParticipantEnd) || ':' || (SELECT count(*) FROM SchemaUpgrade);";
// A savegame of schema version v (2 or later: the first with wars and an
// ending) of a game that has ended and was played on, as the DLL of version 2
// left it: a war that is over, one that was running when the game ended on
// turn 210, and from extended play a colony in the slot of a dead player (its
// parent is participant 1) with a war of its own.
static const char* const ENDED_ROWS="0:0:LEADER_A:CIVILIZATION_A:1:-:0:0;1:1:LEADER_B:CIVILIZATION_B:0:-:0:0;2:2:LEADER_C:CIVILIZATION_C:0:-:0:0;3:3:LEADER_D:CIVILIZATION_D:0:0:1:120;4:2:LEADER_E:CIVILIZATION_E:0:1:1:220";
static const char* const ENDED_WARS="0:40:0>1:0>1:DIRECT:TOTAL:-:37|-12:90:CAPITULATION:1;1:200:3>1:3>1:HIRED:LIMITED:0:-|-:-:-:-;2:225:4>0:2>0:DIRECT:TOTAL:-:5|-:-:-:-";
static const char* const ENDED_ENDING="1:210:VICTORY:VICTORY_CONQUEST:0:1:2";
static Bytes endedImageOfVersion(int v)
{ assert(v>=2);
  return withSql(imageOfVersion(v),"INSERT INTO Participant VALUES (4, 2, 'LEADER_E', 'CIVILIZATION_E', 0, 1, 1, 220);"
    // XANA: 01-01-2027 (Claude) The wars by their columns, those of version 2: since schema version 8 the loops over the earlier
    // versions reach version 7, whose table War has a column more (iPersonalitiesBefore, which an old row leaves NULL).
    "INSERT INTO War (iWarID, iStartTurn, iDeclarerParticipantID, iTargetParticipantID, iDeclarerTeamID, iTargetTeamID, szCauseKey, szWarPlanKey, iSponsorParticipantID, "
    "iDeclarerUtility, iTargetUtility, iEndTurn, szEndKey, iLoserParticipantID) "
    "VALUES (0, 40, 0, 1, 0, 1, 'DIRECT', 'TOTAL', NULL, 37, -12, 90, 'CAPITULATION', 1), (1, 200, 3, 1, 3, 1, 'HIRED', 'LIMITED', 0, NULL, NULL, NULL, NULL, NULL),"
    " (2, 225, 4, 0, 2, 0, 'DIRECT', 'TOTAL', NULL, 5, NULL, NULL, NULL, NULL);"
    "INSERT INTO GameEnd VALUES (1, 210, 'VICTORY', 'VICTORY_CONQUEST', 0, 1, 2);"); }
// XANA: 12-21-2026 Schema version 3 of the game's database (Claude)
// Savegames of every earlier schema version of this DLL: accepted, upgraded
// by the steps of the later versions, and then a game like any other.
static void olderVersions()
{
 newGame();std::string const fresh=text(SCHEMA);
 for(int v=1;v<SQL_SCHEMA_VERSION;v++)
 { Bytes const old=imageOfVersion(v);
   assert(load(section(old,5,7u)));
   std::ostringstream said;said<<"loaded and upgraded from version "<<v<<": thread 1";assert(logged(said.str().c_str()));
   assert(text("PRAGMA user_version;")==ver());assert(text(SCHEMA)==fresh);assert(text(PARTICIPANTS)==OLD_ROWS);
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
   assert(DB.getNumCommandsExecuted()==5&&DB.getCommandDigest()==7u);                         // as the savegame had them
   assert(SQLGameData().queryGameID()=="0123456789abcdef");
   // What the later versions added is there, and empty.
   if(v<2) assert(text("SELECT (SELECT count(*) FROM War) || ':' || (SELECT count(*) FROM GameEnd);")=="0:0");
   if(v<3) assert(text(ROWS_OF_3)=="0:0:0:0:0:0:0:0:0:0:0:0");   // XANA: 12-21-2026 (Claude)
   // The game goes on; saved, it loads as a game of this version.
   assert(SQLParticipantData().add(static_cast<PlayerTypes>(4),"LEADER_E","CIVILIZATION_E",false,300));
   FDataStreamBase out;DB.saveImage(&out);out.Write(SENTINEL);Bytes const image=imageOf(raw());
   assert(load(out.bytes()));assert(logged("loaded: thread 1"));assert(imageOf(raw())==image);
   // The same rows under a number that this DLL does not reach yet: refused.
   std::ostringstream next;next<<"PRAGMA user_version = "<<(SQL_SCHEMA_VERSION+1)<<";";
   assert(refused(withSql(old,next.str().c_str()),"refused: version")); }
 // XANA: 12-21-2026 Schema version 3 of the game's database (Claude)
 // A game that has ended and was played on (see endedImageOfVersion): accepted
 // and upgraded like any other, with its wars and its ending as they were.
 for(int v=2;v<SQL_SCHEMA_VERSION;v++)
 { Bytes const ended=endedImageOfVersion(v);
   assert(load(section(ended,11,7u)));
   std::ostringstream said;said<<"loaded and upgraded from version "<<v<<": thread 1";assert(logged(said.str().c_str()));
   assert(text("PRAGMA user_version;")==ver()&&text(SCHEMA)==fresh&&text(PARTICIPANTS)==ENDED_ROWS&&text(WARS)==ENDED_WARS&&text(ENDING)==ENDED_ENDING);
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
   assert(DB.getNumCommandsExecuted()==11&&DB.getCommandDigest()==7u&&SQLGameData().isEnded());
   if(v<3) assert(text(ROWS_OF_3)=="0:0:0:0:0:0:0:0:0:0:0:0");
   // Saved, it loads as a game of this version with the same bytes.
   FDataStreamBase out;DB.saveImage(&out);out.Write(SENTINEL);Bytes const image=imageOf(raw());
   assert(load(out.bytes()));assert(logged("loaded: thread 1"));assert(imageOf(raw())==image&&text(WARS)==ENDED_WARS&&text(ENDING)==ENDED_ENDING); }
 // XANA: 12-21-2026 Schema version 3 of the game's database (Claude)
 assert(DB.uninit());
 std::cout<<"savegames of "<<(SQL_SCHEMA_VERSION-1)<<" earlier schema version(s): upgraded and playable\n";
}
// XANA: 12-20-2026 War history in the game's database (Claude)

// XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)
// A savegame of an earlier schema version, loaded: what the game then adds to
// its record (CvGame::completeDatabase, which CvGame::onAllGameDataRead calls
// when a savegame has been read; the driver checks that text).
static const char* const UPGRADES="SELECT iFromVersion || '>' || iToVersion || ':' || iTurn FROM SchemaUpgrade ORDER BY iToVersion;";
// The players as they are when the savegame of OLD_ROWS is loaded on turn 150:
// slot 0 is the human's, with AI Auto Play running; slot 1 has the personality
// of leader E; the player of slot 2 is dead and its slot has not been used
// again (what its flags say about who plays it is of no account); slot 3 is
// the colony. Then a slot that has never had a player, a minor civ and the
// barbarians.
// (In the game the human's player is not on Auto Play when a savegame has
// been read: a load ends Auto Play, see the comment of CvGame::recordControl.
// The function is told what the players are like and does not ask why.
// XANA: 12-21-2026 (Claude) readPlayers makes them what a load makes them.
// One kind of load does leave the player on Auto Play: a Rise & Fall game
// that is loaded into a retirement, where CvPlayer::read starts it again.)
static void oldPlayers()
{ g_testPlayers.clear();g_testPlayers.push_back(CvPlayer(0,0,0,true,false,true));g_testPlayers.push_back(CvPlayer(1,1,1,true,false,false));
  g_testPlayers.push_back(CvPlayer(2,2,2,false,false,false));g_testPlayers.push_back(CvPlayer(3,3,3,true,false,false));
  g_testPlayers.push_back(CvPlayer(4,4,4,false,false,false));g_testPlayers.push_back(CvPlayer(5,0,0,true,false,false,false));g_testPlayers.push_back(CvPlayer(6,0,0,true,false,false,false));
  g_testPlayers[1].m_ePersonality=static_cast<LeaderHeadTypes>(4);g_testPlayers[2].m_bEverAlive=true;g_testPlayers[2].m_bHuman=true;g_game.m_iTurn=150;g_game.m_eGameState=GAMESTATE_ON; }
// XANA: 12-21-2026 A load that ends AI Auto Play gets its control row (Claude)
// What a load does to the players, as far as the record of control goes:
// CvPlayer::read begins with reset, which clears the flag of AI Auto Play,
// and reads no such flag; isHuman then follows the status of the slot, which
// Auto Play has not touched. The player that Auto Play ran is a person's
// again, and neither of CvPlayer's setters has been called. (The driver
// checks that text.)
static void readPlayers() { for(size_t i=0;i<g_testPlayers.size();i++) if(g_testPlayers[i].m_bHumanDisabled) seat(i,true,false); }
// A registered game on turn 5 that one person plays: slot 0, participant 0.
// The AI plays slots 1, 3 and 4 (participants 1 to 3); slot 2 is free, 5 is a
// minor civ and 6 the barbarians. 24 commands: one row of control.
static void soloGame()
{ g_testPlayers.clear();noArchive();
  g_testPlayers.push_back(CvPlayer(0,0,0,true,true,false));g_testPlayers.push_back(CvPlayer(1,1,1,true,false,false));
  g_testPlayers.push_back(CvPlayer(2,2,2,false,false,false));g_testPlayers.push_back(CvPlayer(3,3,3,true,false,false));
  g_testPlayers.push_back(CvPlayer(4,4,4,true,false,false));
  g_testPlayers.push_back(CvPlayer(5,0,0,true,false,false,false));g_testPlayers.push_back(CvPlayer(6,0,0,true,false,false,false));
  g_game.m_eGameState=GAMESTATE_ON;newGame();g_game.m_iStartTurn=5;g_game.m_iTurn=5;g_game.registerInDatabase();assert(DB.getNumCommandsExecuted()==24);(void)shown(false); }
// The game's section of a savegame, as it is now, with what follows it
static Bytes sectionNow() { FDataStreamBase out;DB.saveImage(&out);out.Write(SENTINEL);return out.bytes(); }
// XANA: 12-21-2026 A load that ends AI Auto Play gets its control row (Claude)
static void completions()
{
 gameType(GAME_SP_NEW);defaultSettings();defineInt("SAVE_VERSION",14223);defineText("SQL_ARCHIVE_SEASON","S1");GC.getInitCore().m_szMapScriptName=L"Pangaea.py";SQLGameData game;
 std::string const names="0:Alexander/Greece;1:Bj\xC3\xB6rn/Norv\xC3\xA8ge;2:\xE7\xA7\xA6\xE5\xA7\x8B\xE7\x9A\x87/China;3:Dido \xF0\x9F\x8E\xB2/\xE8\xBF\xA6\xE5\xA4\xAA\xE5\x9F\xBA";
 std::string const settings="|14223|Test Mod|-|S1|HANDICAP_NOBLE|HANDICAP_DEITY|WORLDSIZE_STANDARD|CLIMATE_TEMPERATE|SEALEVEL_MEDIUM|ERA_ANCIENT|GAMESPEED_NORMAL|CALENDAR_DEFAULT|-4000|Pangaea.py|84|52|500|0|1|";
 std::string longName;for(int k=0;k<63;k++) longName+="\xC3\xA9";                          // (the fifth leader's name, cut to 126 bytes)
 // The manager knows which schema version the image had that it put in place: none for a new database.
 newGame();assert(DB.getLoadedVersion()==0);
 for(int v=1;v<3;v++) // Only pre-Build A games need first personality and control rows.
 { std::ostringstream row,said;row<<v<<">"<<SQL_SCHEMA_VERSION<<":150";said<<"savegame of schema version "<<v<<" completed: thread 1 (database opened by 1), game type 0, image ";
   oldPlayers();assert(load(section(imageOfVersion(v),5,7u)));assert(DB.getLoadedVersion()==v&&text(ROWS_OF_3)=="0:0:0:0:0:0:0:0:0:0:0:0");
   // The game completes its record: the upgrade itself, a name for each
   // participant, the settings as they are now (ten commands), and the first
   // rows of those who still hold their slot: leader head and personality
   // also for the dead one, and who plays the living one that the AI does
   // not. All with the turn of the load. One line for the log says that the numbers
   // of the savegame no longer hold; the screen is told nothing more.
   int const asserts=g_iFailedAsserts;size_t const lines=gDLL->m_log.size();g_game.completeDatabase();assert(DB.isValid()&&g_iFailedAsserts==asserts);
   assert(text(UPGRADES)==row.str()&&text(NAMES)==names&&text(SETTINGS)=="1"+settings+"3"&&text(OPTIONS).empty()&&text(VICTORIES).empty());
   assert(text(REVISIONS)=="0:0:150:0:LEADER_A/LEADER_A;1:1:150:0:LEADER_B/LEADER_E;2:2:150:0:LEADER_C/LEADER_C;3:3:150:0:LEADER_D/LEADER_D"&&text(CONTROLS)=="0:0:150:0:AUTOPLAY");
   // (XANA: 12-21-2026 (Claude) Then the game asks who plays each of the living, as at every load: after their
   // first rows nobody differs from the record. No command and no line for that.)
   assert(DB.getNumCommandsExecuted()==5+1+4+10+4+1&&DB.getCommandDigest()!=7u&&text(ROWS_OF_3)=="1:0:0:4:4:1:0:0:0:0:0:1");
   assert(gDLL->m_log.size()==lines+1&&logged(said.str().c_str()));assert(debugOutput().back()==lastLog());
   { std::ostringstream news;news<<"SQLite: loaded and upgraded from version "<<v<<". Database on: schema "<<ver()<<", game 0123456789abcdef, 4 participants, 25 commands.";assert(has(shown(false,true),news.str().c_str())); }
   assert(text(PARTICIPANTS)==OLD_ROWS&&text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
   // Once: told again, nothing is written. (The manager still says v: it is the data that tells.)
   { Untouched done;g_game.completeDatabase();g_game.m_iTurn=151;g_game.completeDatabase();assert(done.still()&&DB.getLoadedVersion()==v); }
   // Saved, the image is of this version: loaded a second time it gets no
   // command at all while everybody is played as the record says, whatever
   // personality anybody has by then and whoever is alive again. Such a
   // change is told by CvPlayer's setters, not found at a load.
   { FDataStreamBase out;DB.saveImage(&out);out.Write(SENTINEL);Bytes const image=imageOf(raw());unsigned const digest=DB.getCommandDigest();
     assert(load(out.bytes()));assert(logged("loaded: thread 1")&&DB.getLoadedVersion()==SQL_SCHEMA_VERSION);
     Untouched loaded;g_game.m_iTurn=160;g_game.completeDatabase();g_testPlayers[1].m_ePersonality=static_cast<LeaderHeadTypes>(2);g_testPlayers[2].m_bHuman=false;
     g_testPlayers[2].m_bAlive=true;g_game.completeDatabase();assert(loaded.still()&&imageOf(raw())==image&&DB.getCommandDigest()==digest&&DB.getNumCommandsExecuted()==25&&text(UPGRADES)==row.str());
     // XANA: 12-21-2026 (Claude) Who plays a player is the one thing that the game does find at a load, for the
     // load itself can change it. This savegame says that AI Auto Play runs slot 0. That holds for the stand-in's
     // player; in the game the load has ended Auto Play (readPlayers). Then: one command, the row of the change
     // with the turn of the load, and its line. No line about a completed savegame: this one lacked nothing.
     std::string const revisions=text(REVISIONS);readPlayers();g_game.completeDatabase();
     assert(DB.getNumCommandsExecuted()==26&&DB.getCommandDigest()!=digest&&text(CONTROLS)=="0:0:150:0:AUTOPLAY;1:0:160:0:HUMAN"&&text(REVISIONS)==revisions&&text(UPGRADES)==row.str());
     assert(gDLL->m_log.size()==loaded.lines+1&&logged("control 1: slot 0, turn 160, HUMAN: thread 1 (database opened by 1), game type 0, image "));
     { Untouched again;g_game.completeDatabase();assert(again.still()); } }
   // XANA: 12-21-2026 (Claude) The old savegame as the game loads it, with a person playing slot 0: the first row
   // says HUMAN, and what the game then asks about the living finds nothing to add. The same count, the one line.
   { oldPlayers();readPlayers();assert(load(section(imageOfVersion(v),5,7u)));size_t const n=gDLL->m_log.size();g_game.completeDatabase();
     assert(text(CONTROLS)=="0:0:150:0:HUMAN"&&DB.getNumCommandsExecuted()==5+1+4+10+4+1&&gDLL->m_log.size()==n+1&&logged(said.str().c_str()));(void)shown(false); }
   // The old savegame itself, loaded once more, is upgraded once more: its image has no such row.
   { oldPlayers();assert(load(section(imageOfVersion(v),5,7u)));assert(DB.getLoadedVersion()==v&&text(UPGRADES).empty()); }
   // The version is forgotten with the database: a refused image, the next new game, a game without a database.
   assert(refused(withSql(imageOfVersion(v),"PRAGMA user_version = 99;"),"refused: version")&&DB.getLoadedVersion()==0);
   assert(load(section(imageOfVersion(v),5,7u))&&DB.getLoadedVersion()==v);newGame();assert(DB.getLoadedVersion()==0);
   assert(load(section(imageOfVersion(v),5,7u))&&DB.getLoadedVersion()==v);assert(DB.uninit()&&DB.getLoadedVersion()==0);
   // A slot that has passed to another participant: the newest one gets the
   // first rows, with what the player in the slot is like now. The former one
   // gets its names, which go by the keys of its row, and nothing else. A
   // player whose civilization is not that of its slot's newest row gets no row either.
   { oldPlayers();g_testPlayers[2]=CvPlayer(2,4,4,true,true,false);g_testPlayers[3].m_eCiv=static_cast<CivilizationTypes>(0);
     assert(load(section(withSql(imageOfVersion(v),"INSERT INTO Participant VALUES (4, 2, 'LEADER_E', 'CIVILIZATION_E', 0, 1, 1, 130);"),6,7u)));g_game.completeDatabase();
     assert(text(REVISIONS)=="0:0:150:0:LEADER_A/LEADER_A;1:1:150:0:LEADER_B/LEADER_E;2:4:150:0:LEADER_E/LEADER_E"&&text(CONTROLS)=="0:0:150:0:AUTOPLAY;1:4:150:0:HUMAN");
     assert(text("SELECT count(*) FROM ParticipantName;")=="5"&&text(SETTINGS)=="1"+settings+"3"&&DB.getNumCommandsExecuted()==6+1+5+10+3+2); }
   // A game that has ended (and was played on; a later DLL records nothing
   // after an ending): the upgrade, the names and the settings are still
   // written, for they say what the record is. Nothing is added to the
   // game's history: no personality, no control. The same if only the
   // ending's row says so, or only the game's state, over or played on (a
   // savegame of version 1 has no such row: a game that had ended under it is
   // known by its state).
   for(int how=0;how<4;how++)
   { if(how<2&&v<2) continue;
     oldPlayers();g_game.m_iTurn=300;g_game.m_eGameState=(how==0||how==3?GAMESTATE_EXTENDED:(how==1?GAMESTATE_ON:GAMESTATE_OVER));
     std::ostringstream late;late<<v<<">"<<SQL_SCHEMA_VERSION<<":300";int const before=(how<2?11:5),people=(how<2?5:4);
     assert(load(section(how<2?endedImageOfVersion(v):imageOfVersion(v),before,7u)));assert(game.isEnded()==(how<2));
     g_game.completeDatabase();assert(DB.isValid()&&logged(said.str().c_str()));
     assert(text(UPGRADES)==late.str()&&text(SETTINGS)=="1"+settings+"3"&&DB.getNumCommandsExecuted()==before+1+people+10);
     { std::ostringstream rows;rows<<"1:0:0:"<<people<<":0:0:0:0:0:0:0:1";assert(text(ROWS_OF_3)==rows.str()); }
     if(how<2) assert(text(NAMES)==names+";4:"+longName+"/England"&&text(WARS)==ENDED_WARS&&text(ENDING)==ENDED_ENDING&&text(PARTICIPANTS)==ENDED_ROWS);
     { Untouched done;g_game.completeDatabase();assert(done.still()); }
     g_game.m_eGameState=GAMESTATE_ON; }
   // An upgrade that cannot be noted, and names that cannot be written: the game gives up its database.
   { oldPlayers();assert(load(section(imageOfVersion(v),5,7u)));assert(DB.exec("CREATE TRIGGER NoUpgrade BEFORE INSERT ON SchemaUpgrade BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
     int const failed=g_iFailedAsserts;g_game.completeDatabase();assert(g_iFailedAsserts==failed+1&&!DB.isValid()&&DB.m_sqlite==NULL);
     assert(logged("given up: the upgrade of the savegame could not be recorded: thread 1"));
     assert(has(shown(true,true),"SQLite: given up: the upgrade of the savegame could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed).")); }
   { oldPlayers();assert(load(section(imageOfVersion(v),5,7u)));assert(DB.exec("CREATE TRIGGER NoName BEFORE INSERT ON ParticipantName BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
     int const failed=g_iFailedAsserts;g_game.completeDatabase();assert(g_iFailedAsserts==failed+1&&!DB.isValid());
     assert(logged("given up: a participant's names could not be written: thread 1"));(void)shown(true,true); } }
 // A savegame of this version lacks nothing: no command, whoever is alive and whatever anybody's personality is.
 // (XANA: 12-21-2026 (Claude) And while everybody is played as the record says. Here the stand-in's players are
 // what they were when the game was saved: slot 3 is on AI Auto Play before and after, as its row has it.)
 { defaultSettings();historyGame();g_game.m_iTurn=40;FDataStreamBase out;DB.saveImage(&out);out.Write(SENTINEL);
   assert(load(out.bytes()));assert(DB.getLoadedVersion()==SQL_SCHEMA_VERSION);Untouched loaded;g_game.completeDatabase();
   g_testPlayers[0].m_ePersonality=static_cast<LeaderHeadTypes>(3);g_testPlayers[2].m_bAlive=true;g_testPlayers[2].m_bEverAlive=true;g_game.completeDatabase();assert(loaded.still());
   // XANA: 12-21-2026 (Claude) As the game loads that savegame, a person plays slot 3 (readPlayers). That player
   // is not the first that the game asks about, and its participant has another number than its slot: one
   // command, the row of participant 2, and the line names slot 3. Nobody else gets a row (slot 0 is played as
   // its row says; slot 2 is alive by now and has no participant).
   { readPlayers();int const before=DB.getNumCommandsExecuted();size_t const n=gDLL->m_log.size();g_game.completeDatabase();
     assert(DB.getNumCommandsExecuted()==before+1&&text(CONTROLS)=="0:0:5:0:HUMAN;1:2:5:0:AUTOPLAY;2:2:40:0:HUMAN");
     assert(gDLL->m_log.size()==n+1&&logged("control 2: slot 3, turn 40, HUMAN: thread 1 (database opened by 1), game type 0, image "));
     Untouched again;g_game.completeDatabase();assert(again.still()); } }
 // XANA: 12-21-2026 A load that ends AI Auto Play gets its control row (Claude)
 // Who plays a player can change at a load, and neither of CvPlayer's setters tells it: a savegame that was
 // written while AI Auto Play ran the human's player is loaded with a person playing (readPlayers). The game
 // finds that when the savegame has been read, and records it like any other change of control.
 { SQLParticipantData who;const char* const REST="SELECT (SELECT count(*) FROM Participant) || ':' || (SELECT count(*) FROM ParticipantName) || ':' || (SELECT count(*) FROM ParticipantPersonality)"
     " || ':' || (SELECT count(*) FROM War) || ':' || (SELECT count(*) FROM Contact) || ':' || (SELECT count(*) FROM SchemaUpgrade) || ':' || (SELECT count(*) FROM GameEnd) || ':' || (SELECT count(*) FROM GameSettings);";
   // A game that one person plays, with a war, saved on turn 45. Not written under Auto Play: loaded, no command.
   soloGame();g_game.m_iTurn=30;declare(1,4);g_game.m_iTurn=45;Bytes const byHand=sectionNow();
   { assert(load(byHand));readPlayers();Untouched loaded;g_game.completeDatabase();assert(loaded.still()&&text(CONTROLS)=="0:0:5:0:HUMAN"); }
   // The game goes on: Auto Play from turn 50 (CvPlayer::setHumanDisabled tells the record), a second war,
   // and an autosave on turn 60 while Auto Play runs.
   g_game.m_iTurn=50;seat(0,false,true);g_game.recordControl(g_testPlayers[0]);g_game.m_iTurn=55;declare(3,1);g_game.m_iTurn=60;
   assert(text(CONTROLS)=="0:0:5:0:HUMAN;1:0:50:1:AUTOPLAY"&&text(REST)=="4:4:4:2:0:0:0:1");
   Bytes const autosave=sectionNow(),image=imageOf(raw());int const commands=DB.getNumCommandsExecuted();unsigned const digest=DB.getCommandDigest();
   // That savegame is loaded. One command: the row of the human's participant, HUMAN, with the turn of the load
   // and after the two wars that the record has. One line for the log, the one of every change of control, and
   // nothing more on screen than the news of the load. Nothing says that a savegame was completed, and no other
   // table has changed.
   assert(load(autosave));assert(logged("loaded: thread 1")&&DB.getLoadedVersion()==SQL_SCHEMA_VERSION&&imageOf(raw())==image&&DB.getNumCommandsExecuted()==commands);
   readPlayers();size_t const lines=gDLL->m_log.size();int const asserts=g_iFailedAsserts;g_game.completeDatabase();
   assert(DB.isValid()&&g_iFailedAsserts==asserts&&DB.getNumCommandsExecuted()==commands+1&&DB.getCommandDigest()!=digest);
   assert(text(CONTROLS)=="0:0:5:0:HUMAN;1:0:50:1:AUTOPLAY;2:0:60:2:HUMAN"&&who.queryControl(0)=="HUMAN"&&who.queryNewestControl()==2&&text(REST)=="4:4:4:2:0:0:0:1");
   assert(gDLL->m_log.size()==lines+1&&logged("control 2: slot 0, turn 60, HUMAN: thread 1 (database opened by 1), game type 0, image "));assert(debugOutput().back()==lastLog());
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
   assert(shown(false).find("SQLite: loaded. Database on: schema "+ver()+", game ")==0&&silent());
   Bytes const afterLoad=imageOf(raw());unsigned const digestAfterLoad=DB.getCommandDigest();
   // Once: told again at that load, nothing. Saved, the savegame says that a person plays: loaded, no command.
   { Untouched again;g_game.completeDatabase();assert(again.still()); }
   { Bytes const next=sectionNow();assert(load(next));readPlayers();Untouched loaded;g_game.completeDatabase();g_game.completeDatabase();assert(loaded.still()&&DB.getNumCommandsExecuted()==commands+1); }
   // The autosave itself still says AUTOPLAY: loaded again, the same row is written again, and the game is to the
   // byte what the first load made of it.
   { assert(load(autosave));readPlayers();g_game.completeDatabase();assert(imageOf(raw())==afterLoad&&DB.getNumCommandsExecuted()==commands+1&&DB.getCommandDigest()==digestAfterLoad); }
   // The player still on Auto Play when the savegame has been read: nothing has changed, nothing is written.
   // (The game does that in one case: a Rise & Fall game that is loaded into a retirement. CvPlayer::read then
   // starts Auto Play again, through CvPlayer::setHumanDisabled; the driver checks that text.)
   { assert(load(autosave));seat(0,false,true);Untouched loaded;g_game.completeDatabase();assert(loaded.still()); }
   // (Whatever differs from the record is a change, also where no person plays the player after the load, which
   // the game is not known to do: the game asks about every living major civ and does not ask why. The AI in the
   // seat that Auto Play ran: the row AI. Auto Play running a player whose newest row says HUMAN, in the savegame
   // that was written by hand on turn 45: the row AUTOPLAY.)
   { assert(load(autosave));seat(0,false,false);size_t const n=gDLL->m_log.size();g_game.completeDatabase();
     assert(DB.getNumCommandsExecuted()==commands+1&&text(CONTROLS)=="0:0:5:0:HUMAN;1:0:50:1:AUTOPLAY;2:0:60:2:AI");
     assert(gDLL->m_log.size()==n+1&&logged("control 2: slot 0, turn 60, AI: thread 1 (database opened by 1), game type 0, image ")); }
   { assert(load(byHand));seat(0,false,true);g_game.m_iTurn=45;size_t const n=gDLL->m_log.size();g_game.completeDatabase();g_game.m_iTurn=60;
     assert(text(CONTROLS)=="0:0:5:0:HUMAN;1:0:45:1:AUTOPLAY"&&gDLL->m_log.size()==n+1&&logged("control 1: slot 0, turn 45, AUTOPLAY: thread 1 (database opened by 1), game type 0, image ")); }
   // Not for another participant's record: the player of slot 0 has got another civilization since its row was
   // written (changed in place, which ends its record: see participantOf in CvGame.cpp). The newest participant
   // of its slot is not this player, and the load writes nothing, whoever plays it now.
   { assert(load(autosave));readPlayers();g_testPlayers[0].m_eCiv=static_cast<CivilizationTypes>(2);Untouched loaded;g_game.completeDatabase();
     assert(loaded.still()&&text(CONTROLS)=="0:0:5:0:HUMAN;1:0:50:1:AUTOPLAY");g_testPlayers[0].m_eCiv=static_cast<CivilizationTypes>(0); }
   // Not for a game that is not running: nothing is added to the history of a game that has ended. Here the
   // game's state says so (played on, or over, after an ending that no row tells).
   { assert(load(autosave));readPlayers();Untouched loaded;g_game.m_eGameState=GAMESTATE_EXTENDED;g_game.completeDatabase();g_game.m_eGameState=GAMESTATE_OVER;g_game.completeDatabase();
     assert(loaded.still());g_game.m_eGameState=GAMESTATE_ON; }
   // Both at one load: the autosave lacks its settings (another program has changed the image). The settings are
   // written, then the row of control; and the line about a completed savegame comes last and is about the
   // settings (without them: the row and its line alone, as above).
   assert(load(autosave));assert(DB.exec("DELETE FROM GameSettings;"));Bytes const lacking=sectionNow();
   { assert(load(lacking));readPlayers();size_t const n=gDLL->m_log.size();g_game.completeDatabase();
     assert(DB.getNumCommandsExecuted()==commands+10+1&&SQLSettingsData().isRecorded()&&text(CONTROLS)=="0:0:5:0:HUMAN;1:0:50:1:AUTOPLAY;2:0:60:2:HUMAN");
     assert(gDLL->m_log.size()==n+2&&gDLL->m_log[n].find("sqlite.log: control 2: slot 0, turn 60, HUMAN: thread 1")==0&&logged(("savegame of schema version "+ver()+" completed: thread 1").c_str()));(void)shown(false); }
   // A row that cannot be written although everything is in place: the game gives up its database, as for
   // every change of control. That is the last line, also where the settings had just been written: a game
   // without a database is not said to have a completed savegame.
   for(int settings=0;settings<2;settings++)
   { assert(load(settings?lacking:autosave));assert(DB.exec("CREATE TRIGGER NoControl BEFORE INSERT ON ParticipantControl BEGIN SELECT RAISE(ABORT, 'refused'); END;"));readPlayers();
     int const failed=g_iFailedAsserts;size_t const n=gDLL->m_log.size();g_game.completeDatabase();assert(g_iFailedAsserts==failed+1&&!DB.isValid()&&DB.m_sqlite==NULL);
     assert(gDLL->m_log.size()==n+1&&logged("given up: a participant's control could not be written: thread 1"));
     assert(has(shown(true),"SQLite: given up: a participant's control could not be written. Database out of use now (game type 0).| SQLite error 1811 (constraint failed).")); }
   // Nor for a game whose ending is on record, whatever its state. Here the game reached its turn limit while
   // Auto Play ran and was played on by it: the newest row says AUTOPLAY, the savegame is of extended play.
   { soloGame();g_game.m_iTurn=50;seat(0,false,true);g_game.recordControl(g_testPlayers[0]);g_game.m_iTurn=210;const Facts limit={ false,"",-1,1,true,false,false,"" };finishGame(limit);
     assert(SQLGameData().isEnded()&&text(CONTROLS)=="0:0:5:0:HUMAN;1:0:50:0:AUTOPLAY");Bytes const played=sectionNow();g_game.m_iTurn=230;
     assert(load(played));readPlayers();Untouched loaded;g_game.completeDatabase();g_game.m_eGameState=GAMESTATE_ON;g_game.completeDatabase();assert(loaded.still()&&text(CONTROLS)=="0:0:5:0:HUMAN;1:0:50:0:AUTOPLAY"); } }
 // XANA: 12-21-2026 A load that ends AI Auto Play gets its control row (Claude)
 // Names and settings go by what is there, not by the version: should a savegame of this version
 // lack them (its image was changed by another program), they are written, and the line says so.
 { historyGame();assert(DB.exec("DELETE FROM GameSettings; DELETE FROM ParticipantName WHERE iParticipantID = 2;"));FDataStreamBase out;DB.saveImage(&out);out.Write(SENTINEL);
   assert(load(out.bytes()));int const before=DB.getNumCommandsExecuted();g_game.completeDatabase();assert(DB.getNumCommandsExecuted()==before+1+10&&text(UPGRADES).empty());
   assert(logged(("savegame of schema version "+ver()+" completed: thread 1").c_str())&&text("SELECT count(*) FROM ParticipantName;")=="4"&&SQLSettingsData().isRecorded());(void)shown(false); }
 // Nor does a new game: its registration has written everything, and no savegame has been upgraded.
 // (XANA: 12-21-2026 (Claude) Who plays a player is not changed here any more: the function asks about that
 // whenever it is called, whatever was loaded. The game calls it when a savegame has been read and at no other
 // time; the driver checks that text.)
 { historyGame();assert(DB.getLoadedVersion()==0);Untouched fresh;g_game.completeDatabase();
   g_testPlayers[1].m_ePersonality=static_cast<LeaderHeadTypes>(3);g_game.completeDatabase();assert(fresh.still()); }
 // Not registered, or no database: nothing.
 { newGame();Untouched none;g_game.completeDatabase();assert(!game.recordUpgrade(1,2,0)&&!game.isUpgradeRecorded(2));assert(none.still()); }
 { assert(DB.uninit());Untouched none;g_game.completeDatabase();assert(!game.recordUpgrade(1,2,0)&&!game.isUpgradeRecorded(2));assert(none.still()); }
 // The record of an upgrade by itself: what is no upgrade is turned down
 // before it becomes a command; an upgrade that is on record is not written again.
 { historyGame();Untouched none;assert(!game.recordUpgrade(3,3,10)&&!game.recordUpgrade(4,3,10)&&!game.recordUpgrade(0,3,10)&&!game.recordUpgrade(-1,3,10)&&none.still());
   assert(!game.isUpgradeRecorded(3)&&game.recordUpgrade(2,3,12)&&game.isUpgradeRecorded(3)&&!game.isUpgradeRecorded(2)&&!game.isUpgradeRecorded(4));
   { Untouched again;assert(game.recordUpgrade(2,3,13)&&game.recordUpgrade(1,3,13)&&again.still()); }
   assert(game.recordUpgrade(1,2,10)&&text(UPGRADES)=="1>2:10;2>3:12");
   // What the function never sends, the table itself refuses: a second upgrade to a version, one
   // that is none (from no version, from the same or a later one), a turn below 0, a text for a number.
   { Untouched rows;const char* const bad[]={"INSERT INTO SchemaUpgrade VALUES (1, 3, 0);","INSERT INTO SchemaUpgrade VALUES (0, 4, 0);","INSERT INTO SchemaUpgrade VALUES (4, 4, 0);",
       "INSERT INTO SchemaUpgrade VALUES (5, 4, 0);","INSERT INTO SchemaUpgrade VALUES (3, 4, -1);","INSERT INTO SchemaUpgrade VALUES (3, 4, 'now');","INSERT INTO SchemaUpgrade VALUES (NULL, 4, 0);"};
     for(size_t k=0;k<sizeof(bad)/sizeof(bad[0]);k++) { int const rc=sqlite3_exec(raw(),bad[k],NULL,NULL,NULL);if((rc&0xFF)!=SQLITE_CONSTRAINT) { std::cerr<<bad[k]<<": "<<rc<<"\n";assert(false); } }
     assert(rows.still()); } }
 defaultSettings();assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"older savegames completed when they are loaded: passed\n";
}
// XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)

// XANA: 12-21-2026 First contacts in the game's database (Claude)
// CvGame::recordContact, which CvTeam::meet calls when two teams have just
// met, and CvGame::recordContacts for the contacts that nothing recorded when
// they were made. (The call in CvTeam::meet is not compiled here; the driver
// checks its text.)
static TeamTypes T(int team) { return static_cast<TeamTypes>(team); }
// (A row that says "inherited war" ends with '!')
static const char* const CONTACTS="SELECT iParticipantID || '-' || iOtherParticipantID || ':' || iTurn || CASE bInheritedWar WHEN 0 THEN '' ELSE '!' END FROM Contact ORDER BY iParticipantID, iOtherParticipantID;";
// The teams of the history game: team n is led by slot n. 0, 1, 3 and 4 are
// major civs alive and 2 has no member. Three that must not get a contact
// although the slot of their leader holds a participant: team 10 has no
// living member any more, 11 is a minor civ, and the barbarians. Nobody has
// met anybody.
static void teams()
{ for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i]=CvTeam();
  const int alive[]={0,1,3,4}; for(int i=0;i<4;i++) { g_testTeams[alive[i]].m_bAlive=true;g_testTeams[alive[i]].m_eLeader=P(alive[i]); }
  g_testTeams[10].m_eLeader=P(3);
  g_testTeams[11].m_bAlive=true;g_testTeams[11].m_bMajor=false;g_testTeams[11].m_eLeader=P(3);
  g_testTeams[BARBARIAN_TEAM].m_bAlive=true;g_testTeams[BARBARIAN_TEAM].m_bMajor=false;g_testTeams[BARBARIAN_TEAM].m_eLeader=P(4); }
// What CvTeam::makeHasMet does to the two teams, on the game's turn or on another
static void met(int a,int b,int turn) { g_testTeams[a].m_aiHasMetTurn[b]=turn;g_testTeams[b].m_aiHasMetTurn[a]=turn; }
// What CvTeam::setAtWar does to the two teams (CvTeam::declareWar and makePeace call it for both)
static void atWar(int a,int b,bool on=true) { g_testTeams[a].m_abAtWar[b]=on;g_testTeams[b].m_abAtWar[a]=on; }
// What CvTeam::meet does: nothing if the team has met the other; else both are marked, and the game is told
static void meet(int a,int b) { if(g_testTeams[a].m_aiHasMetTurn[b]>=0) return; met(a,b,g_game.m_iTurn);g_game.recordContact(T(a),T(b)); }
// The teams as they are when the savegame of OLD_ROWS is loaded (see
// oldPlayers; here the player of slot 2 is alive, and the AI plays it): teams
// 0 to 3 are led by slots 0 to 3 and have met each other, but for 1 and 3 and
// 2 and 3. Team 4 has died; the slot of its former leader has a holder. 0 and 2,
// 0 and 1, 1 and 2 are at war, and so were 0 and the dead team.
static void oldTeams()
{ oldPlayers();g_testPlayers[2].m_bAlive=true;g_testPlayers[2].m_bHuman=false;
  teams();g_testTeams[4]=CvTeam();g_testTeams[2].m_bAlive=true;g_testTeams[2].m_eLeader=P(2);met(0,1,3);met(0,2,10);met(1,2,11);met(0,3,120);met(0,10,50);met(1,11,51);
  g_testTeams[4].m_eLeader=P(1);met(4,0,60);met(4,3,61);
  atWar(0,2);atWar(0,1);atWar(1,2);atWar(0,4); }
static void contacts()
{
 gameType(GAME_SP_NEW);defaultSettings();
 // Without a database, in the setup of a game, and before the game has its row: nothing.
 { teams();assert(DB.uninit());Untouched none;meet(0,1);g_game.recordContacts();assert(none.still()); }
 { teams();newGame();Untouched setup;meet(0,1);g_game.recordContacts();assert(setup.still());
   assert(!SQLContactData().add(P(0),P(1),5,false)&&setup.still()&&!SQLContactData().isRecorded(0,1)); }
 // (Nobody has met anybody: the registration writes no contact.)
 teams();historyGame();assert(text("SELECT count(*) FROM Contact;")=="0");
 { g_game.m_bFinalInitialized=false;Untouched early;meet(0,1);g_game.recordContacts();assert(early.still());g_game.m_bFinalInitialized=true;teams(); }
 // A first contact: one command, one row, one line for the log and the debugger, nothing for the screen.
 g_game.m_iTurn=12;meet(0,1);assert(DB.isValid());
 assert(text(CONTACTS)=="0-1:12");assert(DB.getNumCommandsExecuted()==25+1);
 assert(logged("contact: slot 0 and 1, turn 12: thread 1 (database opened by 1), game type 0, image "));assert(debugOutput().back()==lastLog());assert(silent());
 { int size=-1;unsigned hash=0;assert(std::sscanf(lastLog().c_str()+lastLog().find("image "),"image %d bytes, hash %x",&size,&hash)==2);
   Bytes const image=imageOf(raw());assert(size==static_cast<int>(image.size())&&hash==fnv(image)); }
 assert(SQLContactData().isRecorded(0,1)&&SQLContactData().isRecorded(1,0)&&!SQLContactData().isRecorded(0,2)&&!SQLContactData().isRecorded(1,1));
 // Told again, from either side (CvTeam::meet does not: it returns for teams
 // that have met; a meeting nested in another one can): no command, the row stays.
 { Untouched again;g_game.m_iTurn=40;g_game.recordContact(T(0),T(1));g_game.recordContact(T(1),T(0));meet(0,1);meet(1,0);assert(again.still()); }
 // The lower participant comes first, whichever team is named first (slot 4 holds participant 3).
 g_game.m_iTurn=13;meet(4,0);assert(DB.isValid());assert(text(CONTACTS)=="0-1:12;0-3:13");assert(logged("contact: slot 4 and 0, turn 13: thread 1"));
 // Not recorded: a team with itself, a team without a living member, a minor
 // civ, the barbarians (the leaders of these three hold a participant here),
 // no team, a number beyond the teams, two that have not met.
 { Untouched skipped;g_game.m_iTurn=14;
   met(0,0,14);g_game.recordContact(T(0),T(0));
   met(0,10,14);g_game.recordContact(T(0),T(10));g_game.recordContact(T(10),T(0));
   met(1,11,14);g_game.recordContact(T(1),T(11));g_game.recordContact(T(11),T(1));
   met(1,BARBARIAN_TEAM,14);g_game.recordContact(T(1),BARBARIAN_TEAM);g_game.recordContact(BARBARIAN_TEAM,T(1));
   g_game.recordContact(NO_TEAM,T(1));g_game.recordContact(T(1),NO_TEAM);g_game.recordContact(MAX_TEAMS,T(1));g_game.recordContact(T(1),MAX_TEAMS);
   g_game.recordContact(T(1),T(3));g_game.recordContact(T(3),T(1));
   assert(skipped.still()); }
 // Nor a leader without a participant (team 7 led by slot 9, team 8 by
 // nobody), nor two teams whose leader is the same player.
 { Untouched skipped;
   g_testTeams[7].m_bAlive=true;g_testTeams[7].m_eLeader=P(9);met(0,7,14);g_game.recordContact(T(0),T(7));g_game.recordContact(T(7),T(0));
   g_testTeams[8].m_bAlive=true;met(0,8,14);g_game.recordContact(T(0),T(8));g_game.recordContact(T(8),T(0));
   g_testTeams[9].m_bAlive=true;g_testTeams[9].m_eLeader=P(0);met(0,9,14);g_game.recordContact(T(0),T(9));g_game.recordContact(T(9),T(0));
   assert(skipped.still());g_testTeams[7]=CvTeam();g_testTeams[8]=CvTeam();g_testTeams[9]=CvTeam(); }
 // The turn is the one that the game keeps for the contact, as the first team has it.
 { g_game.m_iTurn=50;met(1,3,7);g_game.recordContact(T(1),T(3));assert(text(CONTACTS)=="0-1:12;0-3:13;1-2:7");
   assert(logged("contact: slot 1 and 3, turn 7: thread 1"));
   g_testTeams[3].m_aiHasMetTurn[4]=20;g_testTeams[4].m_aiHasMetTurn[3]=21;g_game.recordContact(T(3),T(4));assert(text(CONTACTS)=="0-1:12;0-3:13;1-2:7;2-3:20"); }
 assert(DB.getNumCommandsExecuted()==25+4);
 // A slot that is used again stands for its new holder: slot 1 gets a colony
 // (participant 4) with a team that has met nobody. Its contacts are its own,
 // and the first holder's stay.
 { g_game.m_iTurn=90;g_game.recordParticipant(CvPlayer(1,4,4,true,false,false));assert(SQLParticipantData().query(P(1))==4);
   for(int i=0;i<MAX_TEAMS;i++) { g_testTeams[1].m_aiHasMetTurn[i]=-1;g_testTeams[i].m_aiHasMetTurn[1]=-1; }
   g_game.m_iTurn=95;meet(0,1);assert(text(CONTACTS)=="0-1:12;0-3:13;0-4:95;1-2:7;2-3:20");
   { Untouched again;g_game.recordContact(T(1),T(0));g_game.recordContact(T(0),T(1));assert(again.still()); }
   g_game.m_iTurn=97;meet(1,4);assert(text(CONTACTS)=="0-1:12;0-3:13;0-4:95;1-2:7;2-3:20;3-4:97"); }
 assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
 // The command by itself: where there is nothing to write it writes nothing
 // and does not fail. (CvGame::recordContact asks first and issues none.)
 { std::string const rows=text(CONTACTS);int const before=DB.getNumCommandsExecuted();int const asserts=g_iFailedAsserts;SQLContactData contact;
   assert(contact.add(P(0),P(1),200,false));assert(contact.add(P(1),P(0),201,true));                 // the pair has its row; the sides swapped
   assert(contact.add(P(0),P(2),202,false));assert(contact.add(P(2),P(0),202,true));                 // a slot without a participant
   assert(contact.add(NO_PLAYER,P(0),203,false));assert(contact.add(P(9),P(18),203,false));
   assert(contact.add(P(3),P(3),204,false));                                                        // one slot twice
   assert(text(CONTACTS)==rows&&DB.getNumCommandsExecuted()==before+7&&g_iFailedAsserts==asserts&&DB.isValid());
   // What the table refuses is still a failed command: the conflict clause covers the pair alone.
   assert(!contact.add(P(3),P(4),-1,false));assert(!contact.add(P(0),P(1),-1,false));assert(text(CONTACTS)==rows&&g_iFailedAsserts==asserts);
   { CvSQLCommand flag(SQLCOMMAND_CONTACT_ADD);flag.addInt(3).addInt(0).addInt(0).addInt(2);assert(!flag.execute()&&text(CONTACTS)==rows&&g_iFailedAsserts==asserts); }
   // The flag is stored as it is given
   assert(contact.add(P(3),P(0),0,true));assert(text(CONTACTS)==rows.substr(0,rows.find("0-3:13"))+"0-2:0!;"+rows.substr(rows.find("0-3:13"))); }
 // The table itself refuses a pair spelled the other way round, a participant
 // with itself, a second row for a pair, a turn below 0, a participant that
 // does not exist, no turn, a flag that is neither 0 nor 1, no flag.
 { std::string const rows=text(CONTACTS);
   assert(!DB.exec("INSERT INTO Contact VALUES (3, 1, 5, 0);"));assert(!DB.exec("INSERT INTO Contact VALUES (1, 1, 5, 0);"));assert(!DB.exec("INSERT INTO Contact VALUES (0, 1, 5, 0);"));
   assert(!DB.exec("INSERT INTO Contact VALUES (1, 3, -1, 0);"));assert(!DB.exec("INSERT INTO Contact VALUES (1, 99, 5, 0);"));assert(!DB.exec("INSERT INTO Contact VALUES (-1, 3, 5, 0);"));
   assert(!DB.exec("INSERT INTO Contact VALUES (1, 3, NULL, 0);"));assert(!DB.exec("INSERT INTO Contact VALUES (NULL, 3, 5, 0);"));assert(!DB.exec("INSERT INTO Contact VALUES (1, NULL, 5, 0);"));
   assert(!DB.exec("INSERT INTO Contact VALUES (1, 3, 5, 2);"));assert(!DB.exec("INSERT INTO Contact VALUES (1, 3, 5, -1);"));assert(!DB.exec("INSERT INTO Contact VALUES (1, 3, 5, NULL);"));
   assert(!DB.exec("INSERT INTO Contact VALUES (1, 3, 5, 'x');"));assert(!DB.exec("INSERT INTO Contact (iParticipantID, iOtherParticipantID, iTurn) VALUES (1, 3, 5);"));
   assert(text(CONTACTS)==rows);assert(DB.exec("INSERT INTO Contact VALUES (1, 3, 5, 0);"));assert(text(CONTACTS)==rows.substr(0,rows.find("2-3:20"))+"1-3:5;"+rows.substr(rows.find("2-3:20"))); }
 // When CvTeam::meet is the caller, the row never says "inherited war",
 // whatever the two teams are: CvTeam::declareWar lets two teams that have
 // not met meet after it has set them at war and before the war has its row.
 { teams();historyGame();g_game.m_iTurn=60;atWar(0,1);meet(0,1);assert(text(CONTACTS)=="0-1:60");assert(logged("contact: slot 0 and 1, turn 60: thread 1"));
   declare(0,1);assert(text("SELECT count(*) FROM War;")=="1");
   // Told from existing state, a pair that has its row keeps it as it is
   { Untouched kept;g_game.recordContact(T(0),T(1),true);g_game.recordContact(T(1),T(0),true);g_game.recordContacts();assert(kept.still()); }
   // From existing state: at war with a row for the war, at war without one
   // (asked from either side), at peace.
   atWar(3,4);met(3,4,20);declare(4,3);g_game.recordContact(T(3),T(4),true);assert(text(CONTACTS)=="0-1:60;2-3:20");
   atWar(1,4);met(1,4,21);g_game.recordContact(T(4),T(1),true);assert(text(CONTACTS)=="0-1:60;1-3:21!;2-3:20");
   assert(logged("contact: slot 4 and 1, turn 21, inherited war: thread 1"));
   met(0,3,22);g_game.recordContact(T(0),T(3),true);assert(text(CONTACTS)=="0-1:60;0-2:22;1-3:21!;2-3:20");
   // A war that has ended in the record is not the war that the two are in now
   atWar(0,4);met(0,4,23);declare(0,4);g_game.recordWarEnd(0,4,false);g_game.recordContact(T(0),T(4),true);
   assert(text(CONTACTS)=="0-1:60;0-2:22;0-3:23!;1-3:21!;2-3:20");
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty()); }
 // Saved, played on, loaded: the contacts of the save, and the game goes on as if never saved.
 { teams();historyGame();g_game.m_iTurn=30;meet(0,1);meet(3,4);Bytes const then=imageOf(raw());std::string const rows=text(CONTACTS);
   FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);
   g_game.m_iTurn=31;meet(1,4);Bytes const on=imageOf(raw());unsigned const digest=DB.getCommandDigest();int const commands=DB.getNumCommandsExecuted();
   assert(load(save.bytes()));assert(imageOf(raw())==then&&text(CONTACTS)==rows);
   g_testTeams[1].m_aiHasMetTurn[4]=-1;g_testTeams[4].m_aiHasMetTurn[1]=-1;meet(1,4);
   assert(imageOf(raw())==on&&DB.getCommandDigest()==digest&&DB.getNumCommandsExecuted()==commands);
   // Every contact of this game has its row: asked for all of them again, nothing is written.
   { Untouched all;g_game.recordContacts();assert(all.still()); } }
 // A row that cannot be written although everything is in place (a trigger
 // stands in for a full database): the game gives up its database.
 { teams();historyGame();assert(DB.exec("CREATE TRIGGER NoContact BEFORE INSERT ON Contact BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   int const asserts=g_iFailedAsserts;meet(0,1);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: a contact could not be recorded: thread 1"));assert(has(lastLog(),", SQLite error 1811\n"));
   assert(shown(true)=="SQLite: given up: a contact could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed). One thread (1).");
   { Untouched gone;meet(3,4);g_game.recordContacts();assert(gone.still()); } }
 // The registration writes the contacts that exist by then (the setup of a
 // game, a scenario): living major civs that have met, the lower team first,
 // with the game's own turn, which can lie before the start turn. Not those of
 // the minor civ, the barbarians or the team without a living member. A pair
 // that is at war by then (a scenario's war, Always War at a contact of the
 // setup) has no row in table War: its contact says "inherited war".
 { teams();met(1,4,5);met(0,1,0);met(0,3,2);met(3,4,5);met(0,11,0);met(0,BARBARIAN_TEAM,0);met(1,BARBARIAN_TEAM,0);met(0,10,0);met(1,10,3);
   atWar(0,1);atWar(4,3);atWar(0,11);atWar(0,BARBARIAN_TEAM);atWar(1,BARBARIAN_TEAM);atWar(0,4);                       // (0 and 4 are at war and have not met: no row)
   for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i].m_aiHasMetTurn[i]=0;                                 // every team has met itself
   g_testPlayers.clear();
   g_testPlayers.push_back(CvPlayer(0,0,0,true,true,false));g_testPlayers.push_back(CvPlayer(1,1,1,true,false,false));
   g_testPlayers.push_back(CvPlayer(2,2,2,false,false,false));g_testPlayers.push_back(CvPlayer(3,3,3,true,false,true));
   g_testPlayers.push_back(CvPlayer(4,4,4,true,false,false));
   g_testPlayers.push_back(CvPlayer(5,0,0,true,false,false,false));g_testPlayers.push_back(CvPlayer(6,0,0,true,false,false,false));
   newGame();gDLL->m_log.clear();g_game.m_iStartTurn=5;g_game.m_iTurn=5;g_game.registerInDatabase();
   assert(text(CONTACTS)=="0-1:0!;0-2:2;1-3:5;2-3:5!");assert(DB.getNumCommandsExecuted()==25+4);
   // In the order of the teams, and before the registration is announced (after the settings: the driver holds that text)
   // XANA: 12-23-2026 (Claude) (and before the line of the seed, which comes between them and the registration)
   { size_t const n=gDLL->m_log.size();assert(n>=6);const char* const lines[]={"contact: slot 0 and 1, turn 0, inherited war: ","contact: slot 0 and 3, turn 2: ","contact: slot 1 and 4, turn 5: ","contact: slot 3 and 4, turn 5, inherited war: ","seed: none (no archive file): thread 1","game registered: thread 1"};
     for(int i=0;i<6;i++) assert(gDLL->m_log[n-6+i].find(std::string("sqlite.log: ")+lines[i])==0); }
   assert(shown(false).find("SQLite: game registered (labels: XML). Database on: schema "+ver()+", game ")==0);
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
   { Untouched again;g_game.registerInDatabase();g_game.recordContacts();assert(again.still()); } }
 // A savegame from before table Contact: when it has been loaded, the game
 // completes its record (CvGame::completeDatabase), and the living teams get
 // the contacts that the game has kept, with its turns; see oldTeams. Not the
 // team that has died, the minor civ or the team without a living member. A
 // pair at war is marked unless table War has an open row for the two: under
 // version 2, teams 0 and 2 have one (declared by 2), 1 and 2 have a row that
 // has its end (at war again by a declaration that nothing recorded), 0 and 1
 // have none (older than the table). A savegame of version 1 has no such table.
 for(int v=1;v<3;v++) // Only pre-Build A games need contacts reconstructed.
 { std::string const rows=(v<2?"0-1:3!;0-2:10!;0-3:120;1-2:11!":"0-1:3!;0-2:10;0-3:120;1-2:11!");
   Bytes const old=(v<2?imageOfVersion(v):withSql(imageOfVersion(v),"INSERT INTO War VALUES (0, 100, 2, 0, 2, 0, 'DIRECT', 'TOTAL', NULL, NULL, NULL, NULL, NULL, NULL), "
     "(1, 50, 1, 2, 1, 2, 'DIRECT', 'LIMITED', NULL, NULL, NULL, 60, 'PEACE', NULL);"));
   oldTeams();assert(load(section(old,5,7u)));assert(text("SELECT count(*) FROM Contact;")=="0");
   // After the upgrade's row, the names, the settings and the first rows of the four (and of the one whom the AI does not play): four contacts, and then the line.
   gDLL->m_log.clear();g_game.completeDatabase();
   assert(text(CONTACTS)==rows);assert(DB.getNumCommandsExecuted()==5+1+4+10+4+1+4&&gDLL->m_log.size()==5);
   assert(gDLL->m_log[0].find("sqlite.log: contact: slot 0 and 1, turn 3, inherited war: ")==0&&gDLL->m_log[1].find(v<2?"sqlite.log: contact: slot 0 and 2, turn 10, inherited war: ":"sqlite.log: contact: slot 0 and 2, turn 10: ")==0);
   assert(gDLL->m_log[2].find("sqlite.log: contact: slot 0 and 3, turn 120: ")==0&&gDLL->m_log[3].find("sqlite.log: contact: slot 1 and 2, turn 11, inherited war: ")==0&&gDLL->m_log[4].find("sqlite.log: savegame of schema version ")==0);
   assert(text(PARTICIPANTS)==OLD_ROWS&&text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());(void)shown(false,true);
   { Untouched again;g_game.completeDatabase();g_game.recordContacts();assert(again.still()); }
   // Saved now, it is a savegame of this version: loaded, it gets nothing more,
   // whoever leads a team by then. (Why the contacts belong to the load that
   // upgrades and to no other: when a team has a new leader, the sweep gives
   // that leader the team's contacts, and a game that was loaded would differ
   // from one that was not. The last line shows the sweep doing that: slot 3
   // leads team 0 now, and gets the contacts of team 0 with teams 1 and 2.)
   FDataStreamBase out;DB.saveImage(&out);out.Write(SENTINEL);assert(load(out.bytes()));assert(logged("loaded: thread 1"));
   { Untouched loaded;g_game.completeDatabase();g_testTeams[0].m_eLeader=P(3);g_testTeams[3].m_bAlive=false;g_game.completeDatabase();assert(loaded.still()); }
   g_game.recordContacts();assert(text(CONTACTS)==rows+(v<2?";1-3:3!;2-3:10!":";1-3:3!;2-3:10"));
   // The old savegame once more, now of a game that is not running (it had
   // ended before it had a database, or its state says so for another
   // reason): names and settings, and no contact.
   oldTeams();g_game.m_eGameState=GAMESTATE_EXTENDED;assert(load(section(old,5,7u)));g_game.completeDatabase();
   assert(text("SELECT count(*) FROM Contact;")=="0"&&DB.getNumCommandsExecuted()==5+1+4+10);g_game.m_eGameState=GAMESTATE_ON;(void)shown(false,true);
   // The same for a game whose ending is on record.
   if(v>=2)
   { oldTeams();assert(load(section(withSql(old,"INSERT INTO GameEnd VALUES (1, 150, 'VICTORY', 'VICTORY_SCORE', 0, 1, 1);"),6,7u)));assert(SQLGameData().isEnded());
     g_game.completeDatabase();assert(text("SELECT count(*) FROM Contact;")=="0"&&DB.getNumCommandsExecuted()==6+1+4+10);(void)shown(false,true); } }
 // 18 major civs, each a team, everybody has met everybody: 153 rows. What they add to the image.
 { g_testPlayers.clear();for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i]=CvTeam();
   for(int i=0;i<18;i++) { g_testPlayers.push_back(CvPlayer(i,i%5,i%5,true,i==0,false));g_testTeams[i].m_bAlive=true;g_testTeams[i].m_eLeader=P(i); }
   newGame();Bytes const empty=imageOf(raw());g_game.m_iStartTurn=0;g_game.m_iTurn=0;g_game.registerInDatabase();
   int const registration=1+18*3+1+10;assert(DB.getNumCommandsExecuted()==registration);              // (the game; a row, a name and a personality each; the human's control; the settings)
   Bytes const registered=imageOf(raw());
   // In the order in which a game brings them about: scattered over the pairs (here by a fixed shuffle)
   std::vector<std::pair<int,int> > pairs;for(int i=0;i<18;i++) for(int j=i+1;j<18;j++) pairs.push_back(std::make_pair(i,j));
   unsigned x=12345u;for(size_t i=pairs.size()-1;i>0;i--) { x=x*1103515245u+12345u;std::swap(pairs[i],pairs[(x>>8)%(i+1)]); }
   for(size_t i=0;i<pairs.size();i++) { g_game.m_iTurn=1+static_cast<int>(i)*2;if(i%2) meet(pairs[i].first,pairs[i].second); else meet(pairs[i].second,pairs[i].first); }
   assert(text("SELECT count(*) || ':' || min(iTurn) || ':' || max(iTurn) FROM Contact;")=="153:1:305"&&DB.getNumCommandsExecuted()==registration+153);
   assert(text("SELECT count(*) FROM Contact WHERE iParticipantID >= iOtherParticipantID;")=="0");
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
   Bytes const scattered=imageOf(raw());
   // The same contacts written in one go, in the order of the teams (here by
   // the registration; an older savegame gets them the same way): the same rows
   std::string const rows=text(CONTACTS);
   newGame();g_game.m_iTurn=0;g_game.registerInDatabase();assert(text(CONTACTS)==rows&&DB.getNumCommandsExecuted()==registration+153);
   { Untouched again;g_game.recordContacts();assert(again.still()); }
   Bytes const sorted=imageOf(raw());
   std::cout<<"contacts of 18 civs: image "<<empty.size()<<" bytes empty, "<<registered.size()<<" registered, "<<scattered.size()<<" with 153 contacts as they come, "<<sorted.size()<<" with 153 written in one go\n"; }
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i]=CvTeam();
 std::cout<<"first contacts: passed\n";
}
// XANA: 12-21-2026 First contacts in the game's database (Claude)

// XANA: 12-21-2026 The evaluation record of a war (Claude)
// Whom the two utilities of a war are about, the two base values, and the
// personality rows that held when the war was weighed: CvGame::recordWar
// with the values that CvTeam::declareWar gathers before the declaration,
// and CvGame::personalityOnRecord, which declareWar asks there. (That code
// in CvTeam.cpp and UWAI.cpp is not compiled here; the driver checks its text.)
static const char* const EVALUATIONS="SELECT iWarID || ':' || iAgainstParticipantID || ':' || ifnull(iDeclarerBaseUtility, '-') || '|' || ifnull(iTargetBaseUtility, '-') FROM WarEvaluation ORDER BY iWarID;";
static const char* const WEIGHED="SELECT iWarID || ':' || iAgainstParticipantID || ':' || ifnull(iDeclarerPersonalityID, '-') || '|' || ifnull(iAgainstPersonalityID, '-') FROM WarEvaluation ORDER BY iWarID;";
static std::string evaluation(int id) { std::ostringstream q;q<<"SELECT iAgainstParticipantID || ':' || ifnull(iDeclarerBaseUtility, '-') || '|' || ifnull(iTargetBaseUtility, '-') FROM WarEvaluation WHERE iWarID = "<<id<<";";return text(q.str().c_str()); }
static void evaluations()
{
 gameType(GAME_SP_NEW);defaultSettings();historyGame();g_game.m_iTurn=95;
 // A war with a value: the war, its two utilities, and whom they are about
 // (here the target itself) with the two base values: three commands. The line says against whom.
 { int const before=DB.getNumCommandsExecuted();
   g_game.recordWar(P(1),P(4),1,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,37,-12,P(4),37,-12);
   assert(DB.getNumCommandsExecuted()==before+3&&war(0)=="0:95:1>3:1>4:DIRECT:TOTAL:-:37|-12:-:-:-"&&text(EVALUATIONS)=="0:3:37|-12");
   assert(logged("war 0: slot 1 on 4, turn 95, DIRECT TOTAL, utility 37|-12 against slot 4: thread 1 (database opened by 1), game type 0, image "));assert(silent()); }
 // The target is a vassal (slot 4, of slot 3's team): the war's row names the
 // vassal, the evaluation the master's leader. The base values of a DLL whose
 // evaluation also reads the archive differ from the totals, and are kept apart.
 g_game.recordWar(P(1),P(4),1,4,true,false,false,NO_PLAYER,WARPLAN_LIMITED,20,-61,P(3),14,-70);
 assert(war(1)=="1:95:1>3:1>4:DIRECT:LIMITED:-:20|-61:-:-:-"&&text(EVALUATIONS)=="0:3:37|-12;1:2:14|-70");
 assert(logged("war 1: slot 1 on 4, turn 95, DIRECT LIMITED, utility 20|-61 against slot 3: thread 1"));
 // A human declarer has no value of its own; the target's is about the declaration all the same. And the other way round.
 g_game.recordWar(P(0),P(4),0,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,MIN_INT,-75,P(4),MIN_INT,-75);
 assert(evaluation(2)=="3:-|-75");
 assert(logged("war 2: slot 0 on 4, turn 95, DIRECT TOTAL, utility none|-75 against slot 4: thread 1"));
 g_game.recordWar(P(4),P(0),4,0,true,false,false,P(1),WARPLAN_LIMITED,0,MIN_INT,P(0),0,MIN_INT);                      // (a hired war; 0 is a value)
 assert(war(3)=="3:95:3>0:4>0:HIRED:LIMITED:1:0|-:-:-:-"&&text("SELECT iWarID || ':' || iAgainstParticipantID || ':' || typeof(iDeclarerBaseUtility) || typeof(iTargetBaseUtility) FROM WarEvaluation WHERE iWarID = 3;")=="3:0:integernull");
 assert(logged("war 3: slot 4 on 0, turn 95, HIRED LIMITED, utility 0|none against slot 0: thread 1"));
 // Neither side has a value: no row and no third command, whoever is named; the line as before.
 { int const before=DB.getNumCommandsExecuted();std::string const rows=text(EVALUATIONS);
   g_game.recordWar(P(3),P(4),3,4,false,true,false,NO_PLAYER,WARPLAN_DOGPILE,MIN_INT,MIN_INT,P(4),MIN_INT,MIN_INT);
   assert(logged("war 4: slot 3 on 4, turn 95, FOLLOWER DOGPILE, utility none|none: thread 1"));
   g_game.recordWar(P(3),P(1),3,1,true,false,false,NO_PLAYER,WARPLAN_TOTAL,MIN_INT,MIN_INT,P(1),5,6,0,1);              // (base values and personalities without a total: not a war with a value)
   assert(DB.getNumCommandsExecuted()==before+2&&text(EVALUATIONS)==rows);assert(logged("war 5: slot 3 on 1, turn 95, DIRECT TOTAL, utility none|none: thread 1")); }
 // Nobody named (a caller of before version 3), or somebody without a
 // participant (a free slot, a minor civ, the barbarians, no slot): the
 // utilities are written as before, no evaluation, and nothing fails.
 { int const before=DB.getNumCommandsExecuted();int const asserts=g_iFailedAsserts;std::string const rows=text(EVALUATIONS);
   g_game.recordWar(P(1),P(0),1,0,true,false,false,NO_PLAYER,WARPLAN_TOTAL,9,-9);assert(logged("war 6: slot 1 on 0, turn 95, DIRECT TOTAL, utility 9|-9: thread 1"));
   g_game.recordWar(P(1),P(3),1,3,true,false,false,NO_PLAYER,WARPLAN_TOTAL,9,-9,P(2),9,-9);assert(DB.isValid()&&g_iFailedAsserts==asserts);g_game.recordWar(P(4),P(3),4,3,true,false,false,NO_PLAYER,WARPLAN_TOTAL,9,-9,P(5),9,-9);
   g_game.recordWar(P(0),P(1),0,1,true,false,false,NO_PLAYER,WARPLAN_TOTAL,9,-9,P(6),9,-9);g_game.recordWar(P(0),P(3),0,3,true,false,false,NO_PLAYER,WARPLAN_TOTAL,9,-9,P(-7),9,-9);
   assert(DB.getNumCommandsExecuted()==before+10&&text(EVALUATIONS)==rows&&g_iFailedAsserts==asserts&&DB.isValid());
   assert(logged("war 10: slot 0 on 3, turn 95, DIRECT TOTAL, utility 9|-9: thread 1")&&text("SELECT count(*) FROM War WHERE iDeclarerUtility = 9 AND iTargetUtility = -9;")=="5"); }
 // A slot that has had two holders stands for the one who holds it now.
 { g_game.m_iTurn=96;g_game.recordParticipant(CvPlayer(1,4,4,true,false,false));assert(SQLParticipantData().query(P(1))==4);
   g_game.recordWar(P(0),P(4),0,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,MIN_INT,1,P(1),MIN_INT,1);
   assert(evaluation(11)=="4:-|1"); }
 // The longest line that the game can make reaches the log whole.
 { g_game.recordParticipant(CvPlayer(2147483646,0,0,true,false,false));g_game.recordParticipant(CvPlayer(2147483647,1,1,true,false,false));g_game.m_iTurn=2147483647;
   g_game.recordWar(P(2147483646),P(2147483647),17,18,false,false,false,NO_PLAYER,WARPLAN_PREPARING_LIMITED,-2147483647,-2147483647,P(2147483647),-2147483647,-2147483647);
   assert(logged("war 12: slot 2147483646 on 2147483647, turn 2147483647, FOLLOWER PREPARING_LIMITED, utility -2147483647|-2147483647 against slot 2147483647: thread 1 (database opened by 1), game type 0, image "));
   assert(lastLog().find(", SQLite error 0\n")==lastLog().size()-std::strlen(", SQLite error 0\n")); }
 assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
 // The command by itself: a second row for a war, a war that does not exist and a slot without a participant are refused.
 { SQLWarData w;int const asserts=g_iFailedAsserts;assert(!w.addEvaluation(0,P(4),1,1,-1,-1));assert(!w.addEvaluation(99,P(4),1,1,-1,-1));assert(!w.addEvaluation(4,P(2),1,1,-1,-1));assert(g_iFailedAsserts==asserts);
   assert(w.addEvaluation(4,P(4),MIN_INT,MIN_INT,-1,-1)&&text("SELECT typeof(iDeclarerBaseUtility) || typeof(iTargetBaseUtility) FROM WarEvaluation WHERE iWarID = 4;")=="nullnull"); }
 // What the command never sends, the table itself refuses: a row for nobody, for no war, a second row for a
 // war, a personality row that is not there, a text where a number belongs.
 { Untouched rows;const char* const bad[]={"INSERT INTO WarEvaluation VALUES (5, 77, 1, 1, NULL, NULL);","INSERT INTO WarEvaluation VALUES (5, NULL, 1, 1, NULL, NULL);","INSERT INTO WarEvaluation VALUES (77, 0, 1, 1, NULL, NULL);",
     "INSERT INTO WarEvaluation VALUES (0, 0, 1, 1, NULL, NULL);","INSERT INTO WarEvaluation VALUES (5, 0, 1, 1, 77, NULL);","INSERT INTO WarEvaluation VALUES (5, 0, 1, 1, NULL, 77);","INSERT INTO WarEvaluation VALUES (5, 0, 'much', 1, NULL, NULL);"};
   for(size_t k=0;k<sizeof(bad)/sizeof(bad[0]);k++) { int const rc=sqlite3_exec(raw(),bad[k],NULL,NULL,NULL);if((rc&0xFF)!=SQLITE_CONSTRAINT) { std::cerr<<bad[k]<<": "<<rc<<"\n";assert(false); } }
   assert(rows.still()); }
 // The row that holds for a slot (CvTeam::declareWar asks for the leaders of
 // the two teams when it has the utilities): none while the game is not
 // recording, for a slot without a participant, and for nobody; else the
 // newest row of the slot's holder. A read: nothing is written.
 { assert(DB.uninit());assert(g_game.personalityOnRecord(P(0))==-1);newGame();assert(g_game.personalityOnRecord(P(0))==-1);
   historyGame();Untouched read;assert(g_game.personalityOnRecord(P(0))==0&&g_game.personalityOnRecord(P(1))==1&&g_game.personalityOnRecord(P(4))==3&&g_game.personalityOnRecord(P(2))==-1&&g_game.personalityOnRecord(P(6))==-1&&g_game.personalityOnRecord(NO_PLAYER)==-1);
   g_game.m_bFinalInitialized=false;assert(g_game.personalityOnRecord(P(0))==-1);g_game.m_bFinalInitialized=true;assert(read.still());
   person(0,2);g_game.recordPersonality(g_testPlayers[0]);assert(g_game.personalityOnRecord(P(0))==4&&g_game.personalityOnRecord(P(1))==1);
   // A slot with a second holder: the row of the one who holds it now (and none, should that one have none).
   g_game.m_iTurn=96;g_testPlayers[1].m_bAlive=false;g_testPlayers[1]=CvPlayer(1,4,4,true,false,false);g_game.recordParticipant(g_testPlayers[1]);
   assert(g_game.personalityOnRecord(P(1))==5&&SQLParticipantData().queryPersonality(1)==1);
   assert(DB.exec("DELETE FROM ParticipantPersonality WHERE iPersonalityID = 5;")&&g_game.personalityOnRecord(P(1))==-1);
   // (A savegame can hold any participant ID. One of -1 with a row of its own is not taken for "nobody in the slot".)
   assert(DB.exec("INSERT INTO Participant VALUES (-1, 12, 'LEADER_A', 'CIVILIZATION_A', 0, NULL, 0, 5); INSERT INTO ParticipantPersonality VALUES (9, -1, 5, 0, 'LEADER_A', 'LEADER_A');"));
   assert(SQLParticipantData().queryPersonality(-1)==9&&g_game.personalityOnRecord(P(2))==-1&&g_game.personalityOnRecord(NO_PLAYER)==-1); }
 // Turn 287 of the game of Buildkite #46 as a game of this schema: slot 4
 // declares on slot 17, a vassal of slot 6, and is weighed against slot 6 (20
 // and -61); slot 4 gets its war with the master, and slot 13, a vassal of
 // slot 4, follows into both wars, all three without a value. The personality
 // of slot 6 changes on that turn before the evaluation and again after it,
 // before the war is written, and so does that of slot 4 after it: the
 // evaluation names the rows that held in between.
 { g_testPlayers.clear();g_testPlayers.push_back(CvPlayer(4,0,0,true,false,false));g_testPlayers.push_back(CvPlayer(6,1,1,true,false,false));
   g_testPlayers.push_back(CvPlayer(13,2,2,true,false,false));g_testPlayers.push_back(CvPlayer(17,3,3,true,false,false));
   newGame();g_game.m_iStartTurn=0;g_game.m_iTurn=0;g_game.registerInDatabase();g_game.m_iTurn=287;   // (participants 0 to 3; no player in slot 0: the screen is not asked)
   person(1,4);g_game.recordPersonality(g_testPlayers[1]);                                                           // slot 6: B -> E, row 4
   int const declarer=g_game.personalityOnRecord(P(4));int const against=g_game.personalityOnRecord(P(6));assert(declarer==0&&against==4);   // (CvTeam::declareWar, with the utilities)
   person(1,2);g_game.recordPersonality(g_testPlayers[1]);person(0,3);g_game.recordPersonality(g_testPlayers[0]);     // slot 6: E -> C, row 5; slot 4: A -> D, row 6
   FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);Bytes on;unsigned digest=0;
   for(int twice=0;twice<2;twice++)
   { int const before=DB.getNumCommandsExecuted();
     g_game.recordWar(P(4),P(17),4,17,true,false,false,NO_PLAYER,WARPLAN_DOGPILE,20,-61,P(6),20,-61,declarer,against);
     assert(DB.getNumCommandsExecuted()==before+3&&logged("war 0: slot 4 on 17, turn 287, DIRECT DOGPILE, utility 20|-61 against slot 6: thread 1"));
     g_game.recordWar(P(4),P(6),4,6,false,true,false,NO_PLAYER,WARPLAN_DOGPILE,MIN_INT,MIN_INT);g_game.recordWar(P(13),P(17),13,17,false,true,false,NO_PLAYER,WARPLAN_DOGPILE,MIN_INT,MIN_INT);
     g_game.recordWar(P(13),P(6),13,6,false,true,false,NO_PLAYER,WARPLAN_DOGPILE,MIN_INT,MIN_INT);assert(DB.getNumCommandsExecuted()==before+6);
     assert(logged("war 3: slot 13 on 6, turn 287, FOLLOWER DOGPILE, utility none|none: thread 1"));
     assert(text(WARS)=="0:287:0>3:4>17:DIRECT:DOGPILE:-:20|-61:-:-:-;1:287:0>1:4>6:FOLLOWER:DOGPILE:-:-|-:-:-:-;2:287:2>3:13>17:FOLLOWER:DOGPILE:-:-|-:-:-:-;3:287:2>1:13>6:FOLLOWER:DOGPILE:-:-|-:-:-:-");
     assert(text(EVALUATIONS)=="0:1:20|-61"&&text(WEIGHED)=="0:1:0|4");
     // A reader finds the two personalities of the moment, and whose they are, by the two IDs alone.
     assert(text("SELECT d.szPersonalityKey || ' of participant ' || d.iParticipantID || ' against ' || a.szPersonalityKey || ' of participant ' || a.iParticipantID FROM WarEvaluation e JOIN ParticipantPersonality d ON d.iPersonalityID = e.iDeclarerPersonalityID"
       " JOIN ParticipantPersonality a ON a.iPersonalityID = e.iAgainstPersonalityID;")=="LEADER_A of participant 0 against LEADER_E of participant 1");
     assert(text("SELECT szPersonalityKey || ':' || iWarsBefore FROM ParticipantPersonality WHERE iParticipantID = 1 ORDER BY iPersonalityID;")=="LEADER_B:0;LEADER_E:0;LEADER_C:0"&&text("PRAGMA foreign_key_check;").empty());
     // Saved before the wars, loaded, the same again: the same bytes.
     if(twice==0) { on=imageOf(raw());digest=DB.getCommandDigest();assert(load(save.bytes()));assert(text("SELECT count(*) FROM War;")=="0"); }
     else assert(imageOf(raw())==on&&DB.getCommandDigest()==digest); } }
 // Rows that the evaluation cannot name are NULL and cost nothing: none read (-1), numbers that name no row.
 { historyGame();g_game.m_iTurn=95;int const asserts=g_iFailedAsserts;
   g_game.recordWar(P(1),P(4),1,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,37,-12,P(4),37,-12);
   g_game.recordWar(P(0),P(4),0,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,MIN_INT,5,P(4),MIN_INT,5,99,-7);
   g_game.recordWar(P(3),P(4),3,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,1,2,P(4),1,2,INT_MIN,INT_MAX);
   g_game.recordWar(P(4),P(0),4,0,true,false,false,NO_PLAYER,WARPLAN_TOTAL,1,2,P(0),1,2,3,0);
   g_game.recordWar(P(4),P(1),4,1,true,false,false,NO_PLAYER,WARPLAN_TOTAL,1,2,P(1),1,2,3,4);                           // (one of the two names a row)
   assert(DB.isValid()&&g_iFailedAsserts==asserts&&text(WEIGHED)=="0:3:-|-;1:3:-|-;2:3:-|-;3:0:3|0;4:1:3|-");
   SQLWarData w;assert(!w.addEvaluation(0,P(4),1,1,0,0)&&!w.addEvaluation(99,P(4),1,1,0,0)&&!w.addEvaluation(4,P(2),1,1,0,0)); }
 // Saved, played on, loaded, played on again: the same bytes.
 { historyGame();g_game.m_iTurn=100;FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);Bytes const then=imageOf(raw());
   g_game.recordWar(P(1),P(4),1,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,37,-12,P(3),30,-20,1,2);Bytes const on=imageOf(raw());unsigned const digest=DB.getCommandDigest();
   assert(load(save.bytes()));assert(imageOf(raw())==then&&text(EVALUATIONS).empty());
   g_game.recordWar(P(1),P(4),1,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,37,-12,P(3),30,-20,1,2);assert(imageOf(raw())==on&&DB.getCommandDigest()==digest&&text(EVALUATIONS)=="0:2:30|-20"&&text(WEIGHED)=="0:2:1|2"); }
 // An evaluation that cannot be written although the war and its utilities are: the game gives up its database.
 { historyGame();assert(DB.exec("CREATE TRIGGER NoEvaluation BEFORE INSERT ON WarEvaluation BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   declare(0,1);g_game.recordWar(P(1),P(0),1,0,true,false,false,NO_PLAYER,WARPLAN_TOTAL,5,MIN_INT);assert(DB.isValid()&&evaluation(1).empty());   // without a value, or without a name, no third command
   int const asserts=g_iFailedAsserts;g_game.recordWar(P(1),P(4),1,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,5,MIN_INT,P(4),5,MIN_INT);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: a war's evaluation could not be recorded: thread 1"));
   assert(has(shown(true),"SQLite: given up: a war's evaluation could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed).")); }
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"the evaluation record of a war: passed\n";
}
// XANA: 12-21-2026 The evaluation record of a war (Claude)

// XANA: 12-21-2026 Eliminations in the game's database (Claude)
// The deaths of participants: CvGame::recordLastCityLoss, which
// CvPlayer::acquireCity calls when the city that changes its owner was the old
// owner's last, and CvGame::recordElimination, which CvPlayer::setAlive calls
// for a death. (Neither call is compiled here; the driver checks their text.)
static const char* const NOTES="SELECT iParticipantID || ':' || iTurn || ':' || szCauseKey || ':' || ifnull(iTakerParticipantID, '-') FROM LastCityLoss ORDER BY iParticipantID;";
static const char* const ELIMINATIONS="SELECT iEliminationID || ':' || iTurn || ':' || iParticipantID || ':' || szCauseKey || ':' || ifnull(iTakerParticipantID, '-') || ':' || ifnull(iScore, '-') || ':' || bConfirmed FROM Elimination ORDER BY iEliminationID;";
static std::string elimination(int id) { std::ostringstream q;q<<"SELECT * FROM ("<<std::string(ELIMINATIONS).substr(0,std::strlen(ELIMINATIONS)-1)<<") LIMIT 1 OFFSET "<<id<<";";return text(q.str().c_str()); }
// What CvPlayer::acquireCity does when the city that it hands to the player in
// slot taker is the last one of the player at index: the city is gone, and the game is told.
static void loseLastCity(size_t index,int taker,bool conquest) { g_testPlayers[index].m_iCities=0;g_game.recordLastCityLoss(g_testPlayers[index].getID(),P(taker),conquest); }
// What CvPlayer::setAlive does for a death: the game is told before anything is taken from the player.
static void die(size_t index) { g_game.recordElimination(g_testPlayers[index]);g_testPlayers[index].m_bAlive=false;g_testPlayers[index].m_iCities=0; }
// Brought back to life (CvPlayer::verifyAlive: a dead player has been given a unit or a city)
static void revive(size_t index,int cities) { g_testPlayers[index].m_bAlive=true;g_testPlayers[index].m_iCities=cities; }
static void eliminations()
{
 gameType(GAME_SP_NEW);defaultSettings();SQLEliminationData deaths;
 // Without a database, in the setup of a game (no row of the game), and before final initialization: nothing.
 { historyGame();assert(DB.uninit());Untouched none;loseLastCity(1,4,true);die(1);assert(none.still()); }
 { historyGame();newGame();Untouched setup;loseLastCity(1,4,true);die(1);assert(setup.still());
   CvString cause("unset");int taker=77;assert(!deaths.setLastCityLoss(1,5,"CONQUERED",P(4))&&!deaths.add(1,5,"OTHER",-1,0,true)&&!deaths.queryNote(1,5,cause,taker)&&deaths.queryNewest()==-1&&setup.still()); }
 { historyGame();g_game.m_bFinalInitialized=false;Untouched early;loseLastCity(1,4,true);die(1);assert(early.still());g_game.m_bFinalInitialized=true; }
 // A surrender is recorded before the loser is named. A last-city loss can
 // precede death by a save and a turn. Same-turn changes distinguish all
 // four points, even when the original evaluation and final faces differ.
 { historyGame();g_game.m_iTurn=40;
   g_game.recordWar(P(0),P(1),0,1,true,false,false,NO_PLAYER,WARPLAN_TOTAL,37,-12,P(1),30,-20,0,1);
   person(0,2);g_game.recordPersonality(g_testPlayers[0]);g_game.recordWarEnd(0,1,true);
   assert(text("SELECT iPersonalitiesBefore FROM War WHERE iLoserParticipantID IS NULL;")=="5");
   person(0,3);g_game.recordPersonality(g_testPlayers[0]);g_game.recordCapitulation(1,0);
   assert(text("SELECT iPersonalitiesBefore FROM War WHERE iLoserParticipantID = 1;")=="5"&&text(WEIGHED)=="0:1:0|1");
   person(1,2);g_game.recordPersonality(g_testPlayers[1]);loseLastCity(1,0,true);
   assert(text("SELECT iPersonalitiesBefore FROM LastCityLoss;")=="7");
   FDataStreamBase pending;DB.saveImage(&pending);pending.Write(SENTINEL);assert(load(pending.bytes()));
   person(0,4);g_game.recordPersonality(g_testPlayers[0]);person(1,3);g_game.recordPersonality(g_testPlayers[1]);
   g_game.m_iTurn=41;die(1);assert(text("SELECT count(*) FROM ParticipantPersonality;")=="9");
   assert(text("SELECT iPersonalitiesBefore FROM Elimination WHERE szCauseKey = 'CONQUERED';")=="7");
   Bytes const result=imageOf(raw());unsigned const digest=DB.getCommandDigest();
   assert(load(pending.bytes()));revive(1,0);g_game.m_iTurn=40;
   g_game.recordPersonality(g_testPlayers[0]);g_game.recordPersonality(g_testPlayers[1]);g_game.m_iTurn=41;die(1);
   assert(imageOf(raw())==result&&DB.getCommandDigest()==digest); }
 // A pending loss in a v6 save has no snapshot. Do not date it to the death.
 { oldTeams();Bytes const legacy=withSql(imageOfVersion(6),
     "INSERT INTO LastCityLoss VALUES (1,150,'CONQUERED',0,0);"
     "INSERT INTO ParticipantPersonality VALUES (0, 0, 149, 0, 'LEADER_A', 'LEADER_A');");
   assert(load(section(legacy,12,7u))&&DB.getLoadedVersion()==6);
   assert(deaths.add(1,150,"CONQUERED",0,320,true));
   assert(text("SELECT count(*) FROM Elimination WHERE iPersonalitiesBefore IS NULL;")=="1");teams(); }
 // The game of the tests: slots 0, 1, 3 and 4 hold participants 0 to 3; the game has stored a score for each.
 historyGame();g_game.m_scores[0]=900;g_game.m_scores[1]=321;g_game.m_scores[3]=456;g_game.m_scores[4]=789;
 // Conquered: the last city of slot 1 is taken by slot 4, and the player dies
 // in the same call (CvPlayer::acquireCity ends with verifyAlive). The note:
 // one command, one row, a line for the log only. The death: one command, one
 // row with the cause and the taker of the note, the score that the game had
 // stored, and "confirmed"; a line for the log and the debugger, nothing for the screen.
 { g_game.m_iTurn=40;int const before=DB.getNumCommandsExecuted();loseLastCity(1,4,true);
   assert(DB.getNumCommandsExecuted()==before+1&&text(NOTES)=="1:40:CONQUERED:3"&&text(ELIMINATIONS).empty());
   assert(logged("last city: slot 1 lost it to slot 4, turn 40, CONQUERED: thread 1 (database opened by 1), game type 0, image "));assert(debugOutput().back()==lastLog());assert(silent());
   die(1);assert(DB.getNumCommandsExecuted()==before+2&&text(ELIMINATIONS)=="0:40:1:CONQUERED:3:321:1"&&deaths.queryNewest()==0);
   assert(logged("elimination 0: slot 1, turn 40, CONQUERED by participant 3: thread 1 (database opened by 1), game type 0, image "));assert(debugOutput().back()==lastLog());assert(silent());
   { int size=-1;unsigned hash=0;assert(std::sscanf(lastLog().c_str()+lastLog().find("image "),"image %d bytes, hash %x",&size,&hash)==2);
     Bytes const image=imageOf(raw());assert(size==static_cast<int>(image.size())&&hash==fnv(image)); } }
 // Brought back to life with a unit and dead again, on the turn of the first
 // death and on the next: a second and a third row. The note has been used: no
 // city change caused these deaths. (The game has the score 0 for a dead player by then.)
 { g_game.m_scores[1]=0;revive(1,0);die(1);g_game.m_iTurn=41;revive(1,0);g_game.m_scores[1]=7;die(1);
   assert(text(ELIMINATIONS)=="0:40:1:CONQUERED:3:321:1;1:40:1:OTHER:-:0:1;2:41:1:OTHER:-:7:1"&&text(NOTES)=="1:40:CONQUERED:3");
   assert(logged("elimination 2: slot 1, turn 41, OTHER: thread 1")); }
 // Ceded: the last city of the human's player, which AI Auto Play runs (slot
 // 3, participant 2), flips to slot 0. Such a player is not killed inside
 // acquireCity: its death is noticed when the game is next updated, here on
 // the next turn, and a savegame is written in between. The note is in that
 // savegame: loaded, the death has its cause and its taker all the same.
 { g_game.m_iTurn=50;loseLastCity(3,0,false);assert(text(NOTES)=="1:40:CONQUERED:3;2:50:CEDED:0");
   assert(logged("last city: slot 3 lost it to slot 0, turn 50, CEDED: thread 1"));
   FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);Bytes const then=imageOf(raw());
   g_game.m_iTurn=51;die(3);assert(elimination(3)=="3:51:2:CEDED:0:456:1"&&logged("elimination 3: slot 3, turn 51, CEDED by participant 0: thread 1"));
   Bytes const on=imageOf(raw());unsigned const digest=DB.getCommandDigest();int const commands=DB.getNumCommandsExecuted();
   assert(load(save.bytes()));assert(imageOf(raw())==then&&text(NOTES)=="1:40:CONQUERED:3;2:50:CEDED:0"&&deaths.queryNewest()==2);
   revive(3,0);die(3);assert(imageOf(raw())==on&&DB.getCommandDigest()==digest&&DB.getNumCommandsExecuted()==commands); }
 // No note: no change of owner caused the death (the last city was destroyed, or there never was one).
 { g_game.m_iTurn=60;g_testPlayers[4].m_iCities=0;die(4);assert(elimination(4)=="4:60:3:OTHER:-:789:1"&&text(NOTES)=="1:40:CONQUERED:3;2:50:CEDED:0"); }
 assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
 // How old a note may be: of the turn of the death or of the turn before. Not
 // two turns old, and not of a later turn (Python can set the game's turn back).
 { const int deathTurn[]={70,71,72,69};const char* const expect[]={"0:70:1:CEDED:3:321:1","0:71:1:CEDED:3:321:1","0:72:1:OTHER:-:321:1","0:69:1:OTHER:-:321:1"};
   for(int k=0;k<4;k++)
   { historyGame();g_game.m_scores[1]=321;g_game.m_iTurn=70;loseLastCity(1,4,false);g_game.m_iTurn=deathTurn[k];die(1);
     if(text(ELIMINATIONS)!=expect[k]) { std::cerr<<"a note of turn 70, a death on turn "<<deathTurn[k]<<": "<<text(ELIMINATIONS)<<"\n";assert(false); } } }
 // A newer loss takes the place of the older one: the player gets a city back
 // (a gift) and loses it again, another way and to somebody else. One note.
 { historyGame();g_game.m_iTurn=90;loseLastCity(1,4,true);g_testPlayers[1].m_iCities=1;g_game.m_iTurn=91;int const before=DB.getNumCommandsExecuted();loseLastCity(1,0,false);
   assert(DB.getNumCommandsExecuted()==before+1&&text(NOTES)=="1:91:CEDED:0");die(1);assert(text(ELIMINATIONS)=="0:91:1:CEDED:0:321:1"); }
 // A player that dies while it has a city (the City Elimination option: it
 // has lost as many cities as the option allows) has not died of the loss of
 // a last city, whatever its note says: OTHER. The death closes that life and expires its note.
 { historyGame();g_game.m_iTurn=90;loseLastCity(1,4,true);g_testPlayers[1].m_iCities=2;die(1);assert(text(ELIMINATIONS)=="0:90:1:OTHER:-:321:1");
   // (Brought back with a unit and dead again on the next turn: no new city was taken.)
   g_game.m_iTurn=91;revive(1,0);die(1);assert(elimination(1)=="1:91:1:OTHER:-:321:1"); }
 // Who got the city, if not a participant: nobody is named. A minor civ, the
 // barbarians (slots 5 and 6 here), a slot without a participant, nobody.
 { const int takers[]={5,6,2,9,-1};
   for(int k=0;k<5;k++)
   { historyGame();g_game.m_iTurn=30;int const asserts=g_iFailedAsserts;loseLastCity(1,takers[k],true);assert(text(NOTES)=="1:30:CONQUERED:-"&&g_iFailedAsserts==asserts);
     die(1);assert(text(ELIMINATIONS)=="0:30:1:CONQUERED:-:321:1"&&logged("elimination 0: slot 1, turn 30, CONQUERED: thread 1")); } }
 // Who has no participant has neither a note nor a row: a minor civ, the
 // barbarians, a slot that the game does not know, nobody. Nor is a city that
 // "changes" from a player to itself a loss.
 { historyGame();g_game.m_iTurn=30;Untouched nobody;loseLastCity(5,0,true);die(5);loseLastCity(6,0,false);die(6);
   g_game.recordLastCityLoss(P(9),P(0),true);g_game.recordLastCityLoss(NO_PLAYER,P(0),true);g_game.recordElimination(CvPlayer(9,0,0,true,false,false));
   g_game.recordElimination(g_testPlayers[2]);g_game.recordLastCityLoss(P(1),P(1),true);assert(nobody.still()); }
 // A slot that is used again: slot 1's holder is conquered and dies; a colony
 // takes the slot (participant 4) and dies on the same turn without having
 // lost a city to anybody. The former holder's note is not the colony's. Then
 // the colony's own.
 { historyGame();g_game.m_iTurn=120;loseLastCity(1,4,true);die(1);
   g_testPlayers[1]=CvPlayer(1,2,2,true,false,false);g_game.recordParticipant(g_testPlayers[1]);assert(SQLParticipantData().query(P(1))==4);g_game.m_scores[1]=55;
   g_testPlayers[1].m_iCities=0;die(1);assert(text(ELIMINATIONS)=="0:120:1:CONQUERED:3:321:1;1:120:4:OTHER:-:55:1");
   revive(1,1);loseLastCity(1,0,false);assert(text(NOTES)=="1:120:CONQUERED:3;4:120:CEDED:0");die(1);assert(elimination(2)=="2:120:4:CEDED:0:55:1");
   // (As the taker of a city, too, a slot stands for the one who holds it now.)
   revive(1,1);loseLastCity(4,1,true);assert(text(NOTES)=="1:120:CONQUERED:3;3:120:CONQUERED:4;4:120:CEDED:0"); }
 // A row for a player without a city that the game has not declared dead (the
 // game's ending writes these, see there): not confirmed, and only if a note
 // explains it. No note, a note that is too old, or a city: no row at all.
 { historyGame();g_game.m_scores[1]=321;g_game.m_iTurn=200;g_testPlayers[4].m_iCities=0;
   { Untouched none;g_game.recordElimination(g_testPlayers[4],false);g_game.recordElimination(g_testPlayers[0],false);assert(none.still()); }
   loseLastCity(3,4,true);loseLastCity(1,0,false);
   { Untouched has;g_testPlayers[1].m_iCities=1;g_game.recordElimination(g_testPlayers[1],false);g_testPlayers[1].m_iCities=0;assert(has.still()); }
   int const before=DB.getNumCommandsExecuted();g_game.recordElimination(g_testPlayers[3],false);
   assert(DB.getNumCommandsExecuted()==before+1&&text(ELIMINATIONS)=="0:200:2:CONQUERED:3:456:0");
   assert(logged("elimination 0: slot 3, turn 200, CONQUERED by participant 3, not confirmed: thread 1"));assert(silent());
   // (That row has used the note: a second one finds none.)
   { Untouched used;g_game.recordElimination(g_testPlayers[3],false);assert(used.still()); }
   { g_game.m_iTurn=202;Untouched old;g_game.recordElimination(g_testPlayers[1],false);assert(old.still());g_game.m_iTurn=201; }
   g_game.recordElimination(g_testPlayers[1],false);assert(elimination(1)=="1:201:1:CEDED:0:321:0"); }
 // The functions by themselves. A note needs its participant; the taker is a
 // slot, and one that is the participant itself is refused by the table.
 { historyGame();g_game.m_iTurn=30;int const asserts=g_iFailedAsserts;
   { Untouched none;assert(!deaths.setLastCityLoss(4,30,"CEDED",P(0))&&!deaths.setLastCityLoss(-1,30,"CEDED",P(0))&&!deaths.add(4,30,"OTHER",-1,0,true)&&!deaths.add(-1,30,"OTHER",-1,0,true));assert(none.still()); }
   assert(!deaths.setLastCityLoss(1,30,"CEDED",P(1))&&!deaths.setLastCityLoss(1,-1,"CEDED",P(0))&&!deaths.setLastCityLoss(1,30,"",P(0))&&text(NOTES).empty()&&g_iFailedAsserts==asserts);
   assert(deaths.setLastCityLoss(1,30,"CEDED",P(0))&&deaths.setLastCityLoss(3,29,"CONQUERED",NO_PLAYER)&&text(NOTES)=="1:30:CEDED:0;3:29:CONQUERED:-");
   // The note that a death may use: by participant and turn; the two values are set only if there is one.
   CvString cause("unset");int taker=77;
   assert(!deaths.queryNote(0,30,cause,taker)&&!deaths.queryNote(9,30,cause,taker)&&!deaths.queryNote(1,29,cause,taker)&&!deaths.queryNote(1,32,cause,taker)&&cause=="unset"&&taker==77);
   assert(deaths.queryNote(1,30,cause,taker)&&cause=="CEDED"&&taker==0&&deaths.queryNote(1,31,cause,taker)&&deaths.queryNote(3,30,cause,taker)&&cause=="CONQUERED"&&taker==-1&&deaths.queryNote(3,29,cause,taker)&&!deaths.queryNote(3,31,cause,taker));
   // Order follows the writes even when Python moves the clock back. Each death ends that life.
   assert(deaths.add(1,29,"CEDED",0,5,true)&&!deaths.queryNote(1,30,cause,taker));
   assert(deaths.setLastCityLoss(1,30,"CEDED",P(0))&&deaths.add(1,30,"OTHER",-1,5,true)&&!deaths.queryNote(1,30,cause,taker));
   assert(deaths.setLastCityLoss(1,30,"CEDED",P(0))&&deaths.add(3,30,"CEDED",0,5,true)&&deaths.queryNote(1,30,cause,taker));
   assert(deaths.add(1,30,"CEDED",0,5,false)&&!deaths.queryNote(1,30,cause,taker)&&!deaths.queryNote(1,31,cause,taker)&&deaths.queryNewest()==3);
   // A taker that names nobody (none, or a number that is no participant's) is stored as nobody: nothing fails.
   assert(deaths.add(0,30,"CONQUERED",-1,-5,true)&&deaths.add(0,30,"CONQUERED",99,INT_MAX,true)&&deaths.add(0,30,"CONQUERED",INT_MIN,INT_MIN,false)&&g_iFailedAsserts==asserts);
   assert(text("SELECT iEliminationID || ':' || ifnull(iTakerParticipantID, '-') || ':' || iScore || ':' || bConfirmed FROM Elimination WHERE iEliminationID > 3 ORDER BY iEliminationID;")=="4:-:-5:1;5:-:2147483647:1;6:-:-2147483648:0");
   // What the functions never send, the tables themselves refuse: a row for nobody, a participant as its own
   // taker, a taker that is not there, no cause, an empty one, a turn below 0, an ID that is taken, a flag
   // that is neither 0 nor 1, a text where a number belongs, a second note for a participant.
   { Untouched rows;const char* const bad[]={"INSERT INTO LastCityLoss VALUES (77, 5, 'CEDED', NULL, 0, NULL);","INSERT INTO LastCityLoss VALUES (0, 5, 'CEDED', 0, 0, NULL);","INSERT INTO LastCityLoss VALUES (0, 5, 'CEDED', 77, 0, NULL);",
       "INSERT INTO LastCityLoss VALUES (0, 5, NULL, NULL, 0, NULL);","INSERT INTO LastCityLoss VALUES (0, 5, '', NULL, 0, NULL);","INSERT INTO LastCityLoss VALUES (0, -1, 'CEDED', NULL, 0, NULL);","INSERT INTO LastCityLoss VALUES (1, 5, 'CEDED', NULL, 0, NULL);",
       "INSERT INTO LastCityLoss VALUES (NULL, 5, 'CEDED', NULL, 0, NULL);","INSERT INTO LastCityLoss VALUES (0, 'five', 'CEDED', NULL, 0, NULL);",
       "INSERT INTO LastCityLoss VALUES (0, 5, 'CEDED', NULL, -1, NULL);","INSERT INTO LastCityLoss VALUES (0, 5, 'CEDED', NULL, 'bad', NULL);",
       "INSERT INTO Elimination VALUES (9, 5, 77, 'OTHER', NULL, 0, 1, NULL);","INSERT INTO Elimination VALUES (9, 5, 0, 'CEDED', 0, 0, 1, NULL);","INSERT INTO Elimination VALUES (9, 5, 0, 'CEDED', 77, 0, 1, NULL);",
       "INSERT INTO Elimination VALUES (9, 5, 0, NULL, NULL, 0, 1, NULL);","INSERT INTO Elimination VALUES (9, 5, 0, '', NULL, 0, 1, NULL);","INSERT INTO Elimination VALUES (9, -1, 0, 'OTHER', NULL, 0, 1, NULL);",
       "INSERT INTO Elimination VALUES (0, 5, 0, 'OTHER', NULL, 0, 1, NULL);","INSERT INTO Elimination VALUES (9, 5, 0, 'OTHER', NULL, 0, 2, NULL);","INSERT INTO Elimination VALUES (9, 5, 0, 'OTHER', NULL, 0, NULL, NULL);",
       "INSERT INTO Elimination VALUES (9, 5, NULL, 'OTHER', NULL, 0, 1, NULL);","INSERT INTO Elimination VALUES (9, 5, 0, 'OTHER', NULL, 'high', 1, NULL);",
       "INSERT INTO LastCityLoss VALUES (0, 5, 'CONQUERED', 1, 0, -1);",
       "INSERT INTO Elimination VALUES (9, 5, 0, 'CONQUERED', 1, 0, 1, -1);"};
     for(size_t k=0;k<sizeof(bad)/sizeof(bad[0]);k++) { int const rc=sqlite3_exec(raw(),bad[k],NULL,NULL,NULL);if((rc&0xFF)!=SQLITE_CONSTRAINT) { std::cerr<<bad[k]<<": "<<rc<<"\n";assert(false); } }
     assert(rows.still()); }
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty()); }
 // XANA: 12-22-2026 Pimedasus scenarios model a revival by restoring the
 // player's state. No resurrection spell or change to the rules is required.
 // Same turn, different conquerors. Save on each side of the second loss.
 // Even an identical third loss is new evidence. A unit alone gives none.
 { historyGame();g_game.m_iTurn=40;g_game.m_scores[1]=321;
   loseLastCity(1,4,true);die(1);revive(1,1);
   FDataStreamBase before;DB.saveImage(&before);before.Write(SENTINEL);
   assert(load(before.bytes()));CvString cause;int taker=-1;
   assert(!deaths.queryNote(1,40,cause,taker));
   loseLastCity(1,0,true);
   assert(deaths.queryNote(1,40,cause,taker)&&cause=="CONQUERED"&&taker==0);
   FDataStreamBase pending;DB.saveImage(&pending);pending.Write(SENTINEL);
   die(1);Bytes const expected=imageOf(raw());unsigned const digest=DB.getCommandDigest();
   int const commands=DB.getNumCommandsExecuted();
   assert(load(pending.bytes()));revive(1,0);die(1);
   assert(imageOf(raw())==expected&&DB.getCommandDigest()==digest&&DB.getNumCommandsExecuted()==commands);
   revive(1,1);loseLastCity(1,0,true);die(1);revive(1,0);die(1);
   assert(text(ELIMINATIONS)=="0:40:1:CONQUERED:3:321:1;1:40:1:CONQUERED:0:321:1;"
     "2:40:1:CONQUERED:0:321:1;3:40:1:OTHER:-:321:1");
   assert(!deaths.queryNote(1,40,cause,taker)&&!deaths.queryNote(1,41,cause,taker));
   // Two losses before confirmation: newest wins. A different participant dies in between.
   revive(1,1);loseLastCity(1,4,true);revive(1,1);loseLastCity(1,0,false);
   loseLastCity(3,4,true);die(3);
   FDataStreamBase delayed;DB.saveImage(&delayed);delayed.Write(SENTINEL);
   assert(load(delayed.bytes()));g_game.m_iTurn=41;die(1);
   assert(elimination(5)=="5:41:1:CEDED:0:321:1");
   revive(1,1);loseLastCity(1,4,true);die(1);
   assert(elimination(6)=="6:41:1:CONQUERED:3:321:1"); }
 // A failed INSERT cannot consume the evidence, and a retry can use it exactly once.
 { historyGame();g_game.m_iTurn=40;loseLastCity(1,4,true);CvString cause;int taker=-1;
   assert(DB.exec("CREATE TRIGGER StopDeath BEFORE INSERT ON Elimination BEGIN SELECT RAISE(ABORT, 'stop'); END;"));
   assert(!deaths.add(1,40,"CONQUERED",3,321,true)&&deaths.queryNote(1,40,cause,taker));
   assert(DB.exec("DROP TRIGGER StopDeath;"));die(1);
   assert(!deaths.queryNote(1,40,cause,taker)&&deaths.queryNewest()==0); }
 // Actual schema 3 bytes. A prior-turn death permits the later note. Equal-turn
 // and delayed deaths make two notes ambiguous or spent. Nothing rewrites history.
 { oldTeams();Bytes const legacy=withSql(imageOfVersion(3),
     "INSERT INTO LastCityLoss VALUES (0,149,'CEDED',1),(1,150,'CONQUERED',0),(2,149,'CONQUERED',3),(3,150,'CONQUERED',1);"
     "INSERT INTO Elimination VALUES (0,148,0,'CONQUERED',1,18,1),(1,150,1,'CONQUERED',3,30,1),(2,150,2,'CONQUERED',3,50,1);");
   assert(load(section(legacy,12,7u))&&DB.getLoadedVersion()==3);
   CvString cause;int taker=-1;
   assert(deaths.queryNote(0,150,cause,taker)&&cause=="CEDED"&&taker==1);
   assert(!deaths.queryNote(1,150,cause,taker)&&!deaths.queryNote(2,150,cause,taker));
   assert(deaths.queryNote(3,150,cause,taker)&&taker==1);
   g_game.completeDatabase();assert(text(UPGRADES)=="3>"+ver()+":150"&&text(REVISIONS).empty()&&text(CONTACTS).empty());
   assert(text(ELIMINATIONS)=="0:148:0:CONQUERED:1:18:1;1:150:1:CONQUERED:3:30:1;2:150:2:CONQUERED:3:50:1");
   FDataStreamBase converted;DB.saveImage(&converted);converted.Write(SENTINEL);
   assert(load(converted.bytes())&&DB.getLoadedVersion()==SQL_SCHEMA_VERSION);
   g_game.completeDatabase();assert(text(UPGRADES)=="3>"+ver()+":150");
   assert(!deaths.queryNote(1,150,cause,taker));loseLastCity(1,0,true);die(1);
   assert(elimination(3)=="3:150:1:CONQUERED:0:321:1");
   g_testPlayers[0].m_iCities=0;die(0);assert(!deaths.queryNote(0,150,cause,taker));
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty()); }
 teams();
 std::cout<<"Pimedasus revival, delayed loss and v3 migration: passed\n";
 // A note or a row that cannot be written although everything is in place (a
 // trigger stands in for a full database): the game gives up its database.
 { historyGame();assert(DB.exec("CREATE TRIGGER NoNote BEFORE INSERT ON LastCityLoss BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   int const asserts=g_iFailedAsserts;loseLastCity(1,4,true);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: the loss of a last city could not be recorded: thread 1"));assert(has(lastLog(),", SQLite error 1811\n"));
   assert(shown(true)=="SQLite: given up: the loss of a last city could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed). One thread (1).");
   { Untouched gone;loseLastCity(3,4,true);die(1);assert(gone.still()); } }
 { historyGame();assert(DB.exec("CREATE TRIGGER NoDeath BEFORE INSERT ON Elimination BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   loseLastCity(1,4,true);assert(DB.isValid());int const asserts=g_iFailedAsserts;die(1);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: an elimination could not be recorded: thread 1"));
   assert(has(shown(true),"SQLite: given up: an elimination could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed).")); }
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();g_game.m_scores.clear();
 std::cout<<"last cities and eliminations: passed\n";
}
// XANA: 12-21-2026 Eliminations in the game's database (Claude)

// XANA: 12-21-2026 The ending in the game's database (Claude)
// What each participant has when the game ends, the deaths that the game has
// not got round to by then, and the stop: CvGame::recordFinalStandings and
// recordEnding as CvGame::setGameState calls them the first time the game
// leaves its running state, CvGame::autoPlayHost as CvGame::setWinner asks it
// just before the victory event, and CvGame::isRecordingHistory afterwards.
// (setWinner and setGameState are not compiled here; the driver checks their text.)
static const char* const ENDS="SELECT iParticipantID || ':' || iScore || ':' || bAlive || ':' || ifnull(iTeamLeaderParticipantID, '-') || ':' || ifnull(bAutoPlay, '-') FROM ParticipantEnd ORDER BY iParticipantID;";
// A registered game of four on turn 5 in which AI Auto Play runs the human's
// player (slot 0); the AI plays slots 1, 3 and 4. Each is a team by itself
// (see teams), and the game has stored a score for each. Participants 0 to 3.
static void autoPlayGame()
{ g_testPlayers.clear();g_testPlayers.push_back(CvPlayer(0,0,0,true,false,true));g_testPlayers.push_back(CvPlayer(1,1,1,true,false,false));
  g_testPlayers.push_back(CvPlayer(2,2,2,false,false,false));g_testPlayers.push_back(CvPlayer(3,3,3,true,false,false));g_testPlayers.push_back(CvPlayer(4,4,4,true,false,false));
  g_testPlayers.push_back(CvPlayer(5,0,0,true,false,false,false));g_testPlayers.push_back(CvPlayer(6,0,0,true,false,false,false));
  noArchive();   // XANA: 12-21-2026 (Claude) (no archive file from the game before)
  teams();g_game.m_eGameState=GAMESTATE_ON;g_game.m_scores.clear();g_game.m_scores[0]=900;g_game.m_scores[1]=321;g_game.m_scores[3]=456;g_game.m_scores[4]=789;g_game.m_scores[5]=11;
  newGame();g_game.m_iStartTurn=5;g_game.m_iTurn=5;g_game.registerInDatabase();assert(DB.getNumCommandsExecuted()==24);(void)shown(false,true); }
// What CvGame::setWinner and CvGame::setGameState do for the game's record
// when the team that the player in slot leader leads wins. setWinner notes
// whose player AI Auto Play runs and then reports the victory; the Auto Play
// script ends Auto Play in that event (CvPlayer::setHumanDisabled tells the
// game's record). setGameState changes the state and, the first time, writes
// the standings with that note and then the ending.
static void win(int leader)
{ PlayerTypes const host=g_game.autoPlayHost();
  for(size_t i=0;i<g_testPlayers.size();i++) if(g_testPlayers[i].m_bHumanDisabled) { seat(i,true,false);g_game.recordControl(g_testPlayers[i]); }
  assert(g_game.autoPlayHost()==NO_PLAYER);g_game.m_eGameState=GAMESTATE_OVER;
  g_game.recordFinalStandings(host);g_game.recordEnding(true,"VICTORY_CONQUEST",P(leader),1,false,false,false,1); }
// The same for an ending without a winner: no note
static void finish(const Facts& f) { g_game.m_eGameState=(f.over?GAMESTATE_OVER:GAMESTATE_EXTENDED);g_game.recordFinalStandings(NO_PLAYER);end(f); }
// Everything that the game's hooks can tell the record, three turns on: wars
// between slots that hold participants, the end of a war, a first contact
// (teams 1 and 3), a personality and who plays slot 1, its last city and its
// death, a colony in a slot that was free and one in slot 1, each with its
// parent. True if none of it was written. (In a game that is recording all
// of it is written, bar the end of a war that is not running.)
static bool silentRecord()
{ Untouched nothing;int const turn=g_game.m_iTurn;g_game.m_iTurn=turn+3;
  declare(0,1);declare(3,1);g_game.recordWarEnd(0,1,false);g_game.recordWarEndOfTeam(1,3,false);g_game.recordCapitulation(1,0);
  g_testTeams[1].m_aiHasMetTurn[3]=-1;g_testTeams[3].m_aiHasMetTurn[1]=-1;meet(1,3);g_game.recordContact(T(3),T(1));g_game.recordContacts();
  CvPlayer changed=g_testPlayers[1];changed.m_ePersonality=static_cast<LeaderHeadTypes>(0);changed.m_bHuman=true;g_game.recordPersonality(changed);g_game.recordControl(changed);
  g_game.recordLastCityLoss(P(1),P(0),true);CvPlayer dying=g_testPlayers[1];dying.m_iCities=0;g_game.recordElimination(dying);
  // (A colony of extended play gets no row, and so no parent; a slot that had a holder keeps standing for that one.)
  CvPlayer colony(7,2,2,true,false,false);g_game.recordParticipant(colony);bool const parent=SQLParticipantData().setParent(P(7),P(1),g_game.m_iTurn);
  CvPlayer second(1,4,4,true,false,false);g_game.recordParticipant(second);bool const parent2=SQLParticipantData().setParent(P(1),P(0),g_game.m_iTurn);
  bool const ok=(!g_game.isRecordingHistory()&&g_game.personalityOnRecord(P(0))==-1&&!parent&&!parent2&&nothing.still());g_game.m_iTurn=turn;return ok; }
static void standings()
{
 gameType(GAME_SP_NEW);defaultSettings();SQLParticipantData who;
 // XANA: 12-21-2026 (Claude) These games write their archive file (see archiveHasGame): each of them is one that the
 // DLL can produce, and the file must take every one.
 undefine("SQL_ARCHIVE_WRITE");testDatabasePath=ARCHIVE;
 // A victory during AI Auto Play. Just before the event AI Auto Play runs the
 // human's player; the event ends that; on entering setGameState it runs
 // nobody's. The rows are written with what was noted before the event: one
 // per participant, with the score that the game has stored, alive, the
 // leader of its team (each is its own), and the flag for the human's
 // participant. Four commands, no line; then the ending as before.
 { autoPlayGame();g_game.m_iTurn=210;assert(g_game.isAwaitingEnding()&&g_game.isRecordingHistory());
   PlayerTypes const host=g_game.autoPlayHost();assert(host==P(0));
   seat(0,true,false);g_game.recordControl(g_testPlayers[0]);assert(logged("control 1: slot 0, turn 210, HUMAN: thread 1"));
   assert(g_game.autoPlayHost()==NO_PLAYER);g_game.m_eGameState=GAMESTATE_OVER;assert(g_game.isAwaitingEnding()&&!g_game.isRecordingHistory());
   int const before=DB.getNumCommandsExecuted();size_t const lines=gDLL->m_log.size();int const asserts=g_iFailedAsserts;
   g_game.recordFinalStandings(host);
   assert(text(ENDS)=="0:900:1:0:1;1:321:1:1:0;2:456:1:2:0;3:789:1:3:0");
   assert(DB.getNumCommandsExecuted()==before+4&&gDLL->m_log.size()==lines&&g_iFailedAsserts==asserts&&text(ENDING).empty()&&g_game.isAwaitingEnding());
   g_game.recordEnding(true,"VICTORY_CONQUEST",P(4),1,false,false,false,1);
   // XANA: 12-21-2026 (Claude) (the archive's line follows the ending's since step A13; the archive is no command of the game)
   assert(text(ENDING)=="1:210:VICTORY:VICTORY_CONQUEST:3:0:1"&&DB.getNumCommandsExecuted()==before+5&&gDLL->m_log[gDLL->m_log.size()-2].find("sqlite.log: game ended: VICTORY, turn 210: thread 1")==0&&!g_game.isAwaitingEnding());
   archiveHasGame();assert(archived("SELECT group_concat(iScore || '/' || bAutoPlay, ',') FROM (SELECT * FROM Participant ORDER BY iParticipantID);")=="900/1,321/0,456/0,789/0");
   // (The control rows say the same, to the turn: Auto Play from the registration to the turn of the victory.)
   assert(text(CONTROLS)=="0:0:5:0:AUTOPLAY;1:0:210:0:HUMAN");
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
   // The standings are written once, with the first ending.
   { Untouched again;g_game.recordFinalStandings(host);g_game.recordFinalStandings(NO_PLAYER);win(1);assert(again.still()); } }
 // Without that note the rows would say that a person played the game: the flag is gone by then.
 { autoPlayGame();g_game.m_iTurn=210;seat(0,true,false);g_game.m_eGameState=GAMESTATE_OVER;g_game.recordFinalStandings(NO_PLAYER);
   assert(text(ENDS)=="0:900:1:0:0;1:321:1:1:0;2:456:1:2:0;3:789:1:3:0"); }
 // An ending without a winner has no note (Retire, a defeat, the turn limit:
 // no victory event): what holds at that moment. Here Auto Play still runs.
 { autoPlayGame();g_game.m_iTurn=210;const Facts time={ false,"",-1,1,true,false,false,"" };finish(time);
   assert(text(ENDS)=="0:900:1:0:1;1:321:1:1:0;2:456:1:2:0;3:789:1:3:0"&&text(ENDING)=="1:210:TIME:-:-:1:1"&&g_game.autoPlayHost()==P(0));
   archiveHasGame(); }   // XANA: 12-21-2026 (Claude)
 // Whose player AI Auto Play runs, by itself: nobody's; the one whose flag is
 // set; not a player that the game does not have (a slot that was never used).
 { autoPlayGame();assert(g_game.autoPlayHost()==P(0));seat(0,true,false);assert(g_game.autoPlayHost()==NO_PLAYER);seat(3,false,true);assert(g_game.autoPlayHost()==P(3));
   seat(3,false,false);seat(2,false,true);assert(g_game.autoPlayHost()==NO_PLAYER);seat(2,false,false);
   // (A player that has died and still has the flag is found: the standings go through the same players.)
   seat(1,false,true);g_testPlayers[1].m_bAlive=false;assert(g_game.autoPlayHost()==P(1));g_testPlayers[1].m_bAlive=true;seat(1,false,false);
   Untouched read;(void)g_game.autoPlayHost();(void)g_game.isAwaitingEnding();assert(read.still()); }
 // The dead are written as 0: the game need not have updated its scores since
 // a death (a human player who is conquered: the game ends in the same
 // update). And a player that is alive is alive, with or without a city.
 { teams();historyGame();g_game.m_scores[0]=900;g_game.m_scores[1]=321;g_game.m_scores[3]=456;g_game.m_scores[4]=789;g_game.m_iTurn=120;
   g_testPlayers[0].m_bAlive=false;g_testPlayers[0].m_iCities=0;g_testPlayers[4].m_iCities=0;
   const Facts defeat={ true,"",-1,0,false,false,false,"" };finish(defeat);
   assert(text(ENDS)=="0:0:0:0:0;1:321:1:1:0;2:456:1:2:1;3:789:1:3:0"&&text(ENDING)=="1:120:DEFEAT:-:-:0:1"&&text(ELIMINATIONS).empty());
   archiveHasGame(); }   // XANA: 12-21-2026 (Claude)
 // A civ that was brought back to life and died again has two rows in table
 // Elimination and one row here: dead, 0. One that was brought back and lives
 // has its death on record and is alive at the end, with a score.
 { autoPlayGame();g_game.m_iTurn=100;loseLastCity(1,4,true);die(1);loseLastCity(3,4,false);die(3);
   g_game.m_iTurn=130;revive(1,0);g_game.m_scores[1]=40;die(1);revive(3,2);g_game.m_scores[3]=50;g_game.m_iTurn=210;win(4);
   assert(text(ELIMINATIONS)=="0:100:1:CONQUERED:3:321:1;1:100:2:CEDED:3:456:1;2:130:1:OTHER:-:40:1"&&text(ENDS)=="0:900:1:0:1;1:0:0:1:0;2:50:1:2:0;3:789:1:3:0");
   archiveHasGame();assert(archived("SELECT count(*) FROM Elimination;")=="3"); }   // XANA: 12-21-2026 (Claude)
 // XANA: 12-22-2026 A colony reuses a slot, then Pimedasus restores
 // that colony twice. End before the final deferred death is confirmed.
 // The cache test separately exercises how the colony gets into the iterator.
 { autoPlayGame();g_game.m_iTurn=40;die(1);
   g_testPlayers[1]=CvPlayer(1,2,2,true,false,false);g_game.recordParticipant(g_testPlayers[1]);
   assert(who.setParent(P(1),P(4),40)&&who.query(P(1))==4);
   loseLastCity(1,4,true);die(1);revive(1,1);
   g_testPlayers[1].m_ePersonality=static_cast<LeaderHeadTypes>(4);
   g_game.recordPersonality(g_testPlayers[1]);seat(1,true,false);g_game.recordControl(g_testPlayers[1]);
   assert(text("SELECT szPersonalityKey FROM ParticipantPersonality WHERE iParticipantID=4 ORDER BY iPersonalityID DESC LIMIT 1;")=="LEADER_E");
   assert(who.queryControl(4)=="HUMAN");
   loseLastCity(1,0,true);die(1);revive(1,1);loseLastCity(1,3,true);win(3);
   archiveHasGame();
   assert(archived("SELECT iEliminationID || ':' || iTurn || ':' || iParticipantID || ':' || iTakerParticipantID || ':' || bConfirmed "
     "FROM Elimination WHERE szCauseKey='CONQUERED' ORDER BY iEliminationID;")=="1:40:4:3:1;2:40:4:0:1;3:40:4:2:0");
   assert(archived("SELECT count(*) FROM Elimination;")=="4"&&archived("SELECT count(*) FROM Participant;")=="5");
   assert(archived("SELECT iParentParticipantID || ':' || bAlive FROM Participant WHERE iParticipantID=4;")=="3:1");
   { Untouched after;die(1);assert(after.still()); } }
 // XANA: 12-23-2026 A changed civilization gets its own participant (Claude)
 // What CvPlayer::changeCiv tells the game (CvGame::recordCivChange). Slot 4 holds participant 3; its team has met
 // teams 0 and 1 on turn 20 and is at war with team 1, a war that it declared.
 { autoPlayGame();g_game.m_iTurn=20;meet(4,0);meet(4,1);meet(0,1);atWar(4,1);declare(4,1);g_game.m_iTurn=30;
   std::string const rows=text(PARTICIPANTS),faces=text(REVISIONS),seats=text(CONTROLS),pairs=text(CONTACTS);
   // (the civilization that its row has: nothing)
   { Untouched same;g_game.recordCivChange(g_testPlayers[4]);assert(same.still()); }
   g_testPlayers[4].m_eCiv=static_cast<CivilizationTypes>(2);g_game.recordCivChange(g_testPlayers[4]);
   // Its new row, with the leader that it has and the turn; its face and personality, after the one war; nobody but the AI
   // plays it, so no row says who does; and the two teams that its team has met, with the turn of that contact. The war with
   // team 1 has its row, so the contact is not one with an inherited war. One line for the log.
   assert(who.query(P(4))==4&&text(PARTICIPANTS)==rows+";4:4:LEADER_E:CIVILIZATION_C:0:-:0:30"&&text(REVISIONS)==faces+";4:4:30:1:LEADER_E/LEADER_E"&&text(CONTROLS)==seats);
   assert(pairs=="0-1:20;0-3:20;1-3:20"&&text(CONTACTS)=="0-1:20;0-3:20;0-4:20;1-3:20;1-4:20");
   assert(text("SELECT iParticipantID || ':' || szLeaderName || ':' || szCivName FROM ParticipantName WHERE iParticipantID >= 3 ORDER BY iParticipantID;").find(";4:")!=std::string::npos);
   assert(logged("participant 4: slot 4 has another civilization, turn 30 (was participant 3): thread 1"));
   // (told again: nothing more)
   { Untouched again;g_game.recordCivChange(g_testPlayers[4]);assert(again.still()); }
   // What the player does from now on goes to its new row; the war that it began under the old one ends by its teams
   person(4,0);g_game.recordPersonality(g_testPlayers[4]);
   assert(text("SELECT iParticipantID || ':' || szPersonalityKey FROM ParticipantPersonality ORDER BY iPersonalityID DESC LIMIT 1;")=="4:LEADER_A");
   atWar(4,1,false);g_game.recordWarEnd(4,1,false);
   assert(text("SELECT iDeclarerParticipantID || '>' || iTargetParticipantID || ':' || iStartTurn || ':' || iEndTurn || ':' || szEndKey FROM War;")=="3>1:20:30:PEACE");
   // Saved and loaded: the same rows; the ending: the former row is superseded, the new one has the player's standing
   { FDataStreamBase stream;DB.saveImage(&stream);stream.Write(SENTINEL);std::string const all=text(PARTICIPANTS)+text(REVISIONS)+text(CONTACTS);
     assert(load(stream.bytes())&&text(PARTICIPANTS)+text(REVISIONS)+text(CONTACTS)==all); }
   g_game.m_iTurn=40;win(4);
   assert(text(ENDS)=="0:900:1:0:1;1:321:1:1:0;2:456:1:2:0;3:0:0:-:-;4:789:1:4:0");
   archiveHasGame();
   assert(archived("SELECT iParticipantID || ':' || szCivKey || ':' || iTurnJoined || ':' || iScore || ':' || bAlive FROM Participant WHERE iPlayerID = 4 ORDER BY iParticipantID;")=="3:CIVILIZATION_E:5:0:0;4:CIVILIZATION_C:30:789:1");
   assert(archived("SELECT iWinnerParticipantID FROM Game;")=="4"&&archived("SELECT count(*) FROM Elimination;")=="0"); }
 // Not for a civilization that a command does not take: that game gives up its database, as for any participant
 { autoPlayGame();g_testPlayers[4].m_eCiv=static_cast<CivilizationTypes>(6);int const asserts=g_iFailedAsserts;g_game.recordCivChange(g_testPlayers[4]);
   assert(!DB.isValid()&&g_iFailedAsserts==asserts+2);g_iFailedAsserts=asserts; }   // (the command's own assertion, and the game's)
 // Nothing for a dead player, a minor civ, a slot without a row, no civilization, and while the game is not recording
 { autoPlayGame();Untouched none;
   g_testPlayers[4].m_eCiv=static_cast<CivilizationTypes>(2);g_testPlayers[4].m_bAlive=false;g_game.recordCivChange(g_testPlayers[4]);g_testPlayers[4].m_bAlive=true;
   g_testPlayers[4].m_bMajor=false;g_game.recordCivChange(g_testPlayers[4]);g_testPlayers[4].m_bMajor=true;
   g_testPlayers[4].m_eCiv=NO_CIVILIZATION;g_game.recordCivChange(g_testPlayers[4]);g_testPlayers[4].m_eCiv=static_cast<CivilizationTypes>(4);
   g_testPlayers[2].m_bAlive=true;g_testPlayers[2].m_eCiv=static_cast<CivilizationTypes>(3);g_game.recordCivChange(g_testPlayers[2]);g_testPlayers[2].m_bAlive=false;
   g_testPlayers[5].m_eCiv=static_cast<CivilizationTypes>(3);g_game.recordCivChange(g_testPlayers[5]);
   assert(none.still());
   g_testPlayers[4].m_eCiv=static_cast<CivilizationTypes>(2);
   g_game.m_eGameState=GAMESTATE_EXTENDED;g_game.recordCivChange(g_testPlayers[4]);g_game.m_eGameState=GAMESTATE_ON;assert(none.still());
   assert(DB.uninit());g_game.recordCivChange(g_testPlayers[4]); }
 { g_game.m_eGameState=GAMESTATE_ON;newGame();Untouched setup;g_testPlayers[4].m_eCiv=static_cast<CivilizationTypes>(1);g_game.recordCivChange(g_testPlayers[4]);assert(setup.still()); }   // (True Starts: before the game is registered)
 teams();
 std::cout<<"a changed civilization: a new participant, its rows and its contacts; nothing otherwise\n";
 // XANA: 12-23-2026 A changed civilization gets its own participant (Claude)
 // A team of two wins: its leader is named as the winner, and each member's
 // row names the leader of its team. So every member of the winning team is
 // found. A team whose leader has no participant, or that has none: nobody is named.
 { autoPlayGame();g_testPlayers[4].m_iTeam=3;g_testTeams[4]=CvTeam();g_testTeams[1].m_eLeader=P(9);g_testPlayers[0].m_iTeam=12;g_game.m_iTurn=250;win(3);
   assert(text(ENDS)=="0:900:1:-:1;1:321:1:-:0;2:456:1:2:0;3:789:1:2:0"&&text(ENDING)=="1:250:VICTORY:VICTORY_CONQUEST:2:0:1");
   assert(text("SELECT group_concat(iParticipantID, ',') FROM (SELECT iParticipantID FROM ParticipantEnd WHERE iTeamLeaderParticipantID = (SELECT iWinnerParticipantID FROM GameEnd) ORDER BY iParticipantID);")=="2,3");
   // XANA: 12-21-2026 (Claude) The same question to the archive file
   archiveHasGame();assert(archived("SELECT group_concat(iParticipantID, ',') FROM (SELECT p.iParticipantID FROM Participant AS p JOIN Game AS g USING (iArchiveID) WHERE p.iTeamLeaderParticipantID = g.iWinnerParticipantID ORDER BY p.iParticipantID);")=="2,3"); }
 // A slot that a colony has taken over, and the colony wins. One row per
 // participant row: the colony has what the slot's player has; the former
 // holder of the slot has nothing at this moment, and no value in the last
 // two columns. With a savegame between the colony's birth and the ending,
 // loaded, the same bytes.
 // XANA: 12-21-2026 (Claude) And the same bytes when the game lists the slot's player twice among those that were
 // ever alive, as the DLL does from the birth of such a colony until a savegame is loaded (CvAgents::colonyCreated
 // adds the player to a sequence that still has the former holder's entry; see the stand-in for PlayerIter). The
 // colony gets one row: a second command for it would fail on the table's key, and the game would give up its
 // database at its ending. The same seven commands in all three: the end of Auto Play, five rows, the ending.
 { Bytes images[3];
   for(int saved=0;saved<3;saved++)
   { autoPlayGame();g_game.m_iTurn=100;loseLastCity(1,4,true);die(1);
     g_game.m_iTurn=120;g_testPlayers[1]=CvPlayer(1,2,2,true,false,false);g_game.recordParticipant(g_testPlayers[1]);assert(who.setParent(P(1),P(4),120)&&who.query(P(1))==4);g_game.m_scores[1]=77;
     if(saved==1) { FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);assert(load(save.bytes()));(void)shown(false,true); }
     if(saved==2) { testListedTwice()=P(1);int ever=0,living=0,all=0;
       for(PlayerIter<EVER_ALIVE> it;it.hasNext();++it) { all++;if(it->getID()==P(1)) ever++; }
       for(PlayerIter<MAJOR_CIV> it;it.hasNext();++it) if(it->getID()==P(1)) living++;
       assert(ever==2&&living==1&&all==7); }                                                       // (slots 0, 1, 1, 3, 4, the minor civ, the barbarians)
     int const asserts=g_iFailedAsserts,before=DB.getNumCommandsExecuted();
     g_game.m_iTurn=200;win(1);testListedTwice()=NO_PLAYER;
     assert(DB.isValid()&&g_iFailedAsserts==asserts&&DB.getNumCommandsExecuted()==before+1+5+1);
     assert(text(ENDS)=="0:900:1:0:1;1:0:0:-:-;2:456:1:2:0;3:789:1:3:0;4:77:1:4:0"&&text(ENDING)=="1:200:VICTORY:VICTORY_CONQUEST:4:0:1");
     assert(text("SELECT (SELECT count(*) FROM Participant) || ':' || (SELECT count(*) FROM ParticipantEnd) || ':' || (SELECT count(*) FROM ParticipantEnd WHERE bAutoPlay IS NULL AND iTeamLeaderParticipantID IS NULL);")=="5:5:1");
     assert(text(ELIMINATIONS)=="0:100:1:CONQUERED:3:321:1"&&text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
     // XANA: 12-21-2026 (Claude) In the file: the colony with its parent, the former holder without the last two values
     archiveHasGame();assert(archived("SELECT group_concat(iParticipantID || '/' || iPlayerID || '/' || ifnull(iParentParticipantID, '-') || '/' || ifnull(bAutoPlay, '-'), ',') FROM (SELECT * FROM Participant ORDER BY iParticipantID);")=="0/0/-/1,1/1/-/-,2/3/-/0,3/4/-/0,4/1/3/0");
     images[saved]=imageOf(raw()); }
   assert(images[0]==images[1]&&images[0]==images[2]); }
 // XANA: 12-21-2026 (Claude) The same look when the participant that is listed twice is not the newest one. After
 // the colony in slot 1 (participant 4), a player joins in the slot that was free (participant 5). When the game
 // lists slot 1 for the second time, participant 5 has no row yet, and that does not make the colony's second
 // turn a first one: a row each, the same bytes as in the game that lists everybody once, and eight commands.
 { Bytes images[2];
   for(int twice=0;twice<2;twice++)
   { autoPlayGame();g_game.m_iTurn=100;loseLastCity(1,4,true);die(1);
     g_game.m_iTurn=120;g_testPlayers[1]=CvPlayer(1,2,2,true,false,false);g_game.recordParticipant(g_testPlayers[1]);assert(who.setParent(P(1),P(4),120)&&who.query(P(1))==4);g_game.m_scores[1]=77;
     g_game.m_iTurn=130;g_testPlayers[2]=CvPlayer(2,1,7,true,false,false);g_testTeams[2].m_bAlive=true;g_testTeams[2].m_eLeader=P(2);g_game.recordParticipant(g_testPlayers[2]);assert(who.query(P(2))==5);g_game.m_scores[2]=55;
     if(twice) testListedTwice()=P(1);
     int const asserts=g_iFailedAsserts,before=DB.getNumCommandsExecuted();
     g_game.m_iTurn=200;win(1);testListedTwice()=NO_PLAYER;
     assert(DB.isValid()&&g_iFailedAsserts==asserts&&DB.getNumCommandsExecuted()==before+1+6+1);
     assert(text(ENDS)=="0:900:1:0:1;1:0:0:-:-;2:456:1:2:0;3:789:1:3:0;4:77:1:4:0;5:55:1:5:0"&&text(ENDING)=="1:200:VICTORY:VICTORY_CONQUEST:4:0:1");
     assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
     archiveHasGame();images[twice]=imageOf(raw()); }
   assert(images[0]==images[1]); }
 // A participant for whose slot the game has no player (here: a row that
 // came with a savegame), and a participant with any ID: a row like a
 // former holder's. (An ID below 0 gets none; the game makes no such ID.)
 { autoPlayGame();assert(who.add(P(9),"LEADER_C","CIVILIZATION_C",false,5));
   assert(DB.exec("INSERT INTO Participant VALUES (2000000000, 10, 'LEADER_A', 'CIVILIZATION_A', 0, NULL, 0, 5), (-5, 11, 'LEADER_B', 'CIVILIZATION_B', 0, NULL, 0, 5);"));
   g_game.m_iTurn=210;int const before=DB.getNumCommandsExecuted();win(4);assert(DB.isValid()&&DB.getNumCommandsExecuted()==before+1+6+1);
   assert(text(ENDS)=="0:900:1:0:1;1:321:1:1:0;2:456:1:2:0;3:789:1:3:0;4:0:0:-:-;2000000000:0:0:-:-");
   // XANA: 12-21-2026 (Claude) Such a game is not archived: its record lacks what the DLL writes for every
   // participant (a name; for the ID below 0 also the row of the ending). The file has nothing of it.
   assert(logged("game ended: VICTORY, turn 210; NOT archived: incomplete (check 9): thread 1")&&bytesOf(ARCHIVE).empty()); }
 // A death that the game has not got round to. The game tests for a victory
 // before it looks who has died, and the conquest victory counts cities. The
 // last rival of slot 4 is the human's player, which AI Auto Play runs: it
 // loses its last city to slot 4 and is not killed in that call. When the
 // game is next updated (a savegame may have been written in between), slot
 // 4 has won. The death gets its row with the ending: cause and taker from
 // the note, the score of the moment, not confirmed. In the standings the
 // player is alive, as the game has it. With and without the savegame: the same bytes.
 { Bytes images[2];
   for(int saved=0;saved<2;saved++)
   { autoPlayGame();g_game.m_iTurn=100;loseLastCity(1,4,true);die(1);g_game.m_iTurn=110;loseLastCity(3,4,true);die(3);
     g_game.m_iTurn=150;loseLastCity(0,4,true);assert(text(NOTES)=="0:150:CONQUERED:3;1:100:CONQUERED:3;2:110:CONQUERED:3");
     if(saved) { FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);assert(load(save.bytes()));(void)shown(false,true); }
     g_game.m_iTurn=151;int const before=DB.getNumCommandsExecuted();size_t const lines=gDLL->m_log.size();win(4);
     assert(text(ELIMINATIONS)=="0:100:1:CONQUERED:3:321:1;1:110:2:CONQUERED:3:456:1;2:151:0:CONQUERED:3:900:0");
     assert(text(ENDS)=="0:900:1:0:1;1:0:0:1:0;2:0:0:2:0;3:789:1:3:0"&&text(ENDING)=="1:151:VICTORY:VICTORY_CONQUEST:3:0:1");
     // (the end of Auto Play, the death, the four, the ending; three lines: control, elimination, game ended)
     // XANA: 12-21-2026 (Claude) (and the archive's line, since step A13: four lines)
     assert(DB.getNumCommandsExecuted()==before+1+1+4+1&&gDLL->m_log.size()==lines+4);
     assert(gDLL->m_log[lines+1].find("sqlite.log: elimination 2: slot 0, turn 151, CONQUERED by participant 3, not confirmed: thread 1")==0);
     // (The death is written before the standings: its line counts two commands, the end of Auto Play and itself.)
     { int commands=-1;assert(std::sscanf(gDLL->m_log[lines+1].c_str()+gDLL->m_log[lines+1].find(", commands "),", commands %d",&commands)==1&&commands==before+2); }
     assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
     // XANA: 12-21-2026 (Claude) In the file: the death that the game had not confirmed, of a participant that the file has as alive
     archiveHasGame();assert(archived("SELECT group_concat(e.iParticipantID || '/' || e.bConfirmed || '/' || p.bAlive, ',') FROM Elimination AS e JOIN Participant AS p USING (iArchiveID, iParticipantID) ORDER BY e.iEliminationID;")=="1/1/0,2/1/0,0/0/1");
     // Then the game looks who has died (CvGame::testAlive, CvPlayer::setAlive): the record has ended.
     { Untouched after;die(0);assert(after.still()); }
     images[saved]=imageOf(raw()); }
   assert(images[0]==images[1]); }
 // Only a death that the note of a last city explains is written with the
 // ending: not for a living player without a city that has no note (it never
 // had a city, or its last one was destroyed), whose note is too old, or
 // that has a city again. Nor for one that is dead, a minor civ or the barbarians.
 { autoPlayGame();g_game.m_iTurn=100;g_testPlayers[1].m_iCities=0;loseLastCity(3,4,true);g_game.m_iTurn=102;loseLastCity(4,1,false);g_testPlayers[4].m_iCities=1;
   g_testPlayers[5].m_iCities=0;g_testPlayers[6].m_iCities=0;g_testPlayers[2].m_iCities=0;int const before=DB.getNumCommandsExecuted();win(4);
   assert(text(ELIMINATIONS).empty()&&text(ENDS)=="0:900:1:0:1;1:321:1:1:0;2:456:1:2:0;3:789:1:3:0"&&DB.getNumCommandsExecuted()==before+1+4+1);
   archiveHasGame(); }   // XANA: 12-21-2026 (Claude)
 // A dead player gets no such row, whatever its note says: here one that the
 // game declared dead while it had a city again (its death is OTHER, and the
 // note of its last city expired at death). Its death is on record
 // as the game declared it, and that is all.
 { autoPlayGame();g_game.m_iTurn=100;loseLastCity(1,4,true);g_testPlayers[1].m_iCities=1;die(1);assert(text(ELIMINATIONS)=="0:100:1:OTHER:-:321:1"&&text(NOTES)=="1:100:CONQUERED:3");
   { CvString cause;int taker=-1;assert(!SQLEliminationData().queryNote(1,101,cause,taker)); }
   g_game.m_iTurn=101;int const before=DB.getNumCommandsExecuted();win(4);
   assert(text(ELIMINATIONS)=="0:100:1:OTHER:-:321:1"&&text(ENDS)=="0:900:1:0:1;1:0:0:1:0;2:456:1:2:0;3:789:1:3:0"&&DB.getNumCommandsExecuted()==before+1+4+1);
   archiveHasGame(); }   // XANA: 12-21-2026 (Claude)
 // Nothing is recorded after the ending: the database holds the game as it
 // ended. Wars, their ends, contacts, personalities, control, last cities,
 // deaths, a colony and its parent, the standings, a second ending. The same
 // when the savegame of the ended game has been loaded, and when the game
 // then completes its record (it lacks nothing).
 { autoPlayGame();g_game.m_iTurn=60;declare(0,1);assert(!silentRecord());                          // (while the game records, the same calls do write)
   autoPlayGame();g_game.m_iTurn=60;declare(0,1);meet(0,4);g_game.m_iTurn=210;win(4);
   archiveHasGame();Bytes const file=bytesOf(ARCHIVE);int const lookups=g_iPathLookups;   // XANA: 12-21-2026 (Claude) Nor does the archive file hear of any of it.
   Bytes const ended=imageOf(raw());assert(silentRecord());
   { Untouched again;win(1);const Facts retire={ true,"",-1,1,false,true,false,"" };finish(retire);assert(again.still()); }
   assert(bytesOf(ARCHIVE)==file&&g_iPathLookups==lookups);   // XANA: 12-21-2026 (Claude)
   FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);assert(load(save.bytes()));assert(imageOf(raw())==ended);(void)shown(false);
   assert(silentRecord());{ Untouched loaded;g_game.completeDatabase();win(1);assert(loaded.still()); }
   // (Not by the game's state alone: the ending's row says it, whatever the state is.)
   g_game.m_eGameState=GAMESTATE_ON;assert(silentRecord()&&!g_game.isAwaitingEnding()); }
 // A player that has joined on the turn of the ending, before it, and has no
 // parent: it gets none afterwards. (The record of a colony's parent looks
 // for the newest participant, joined on this turn and without a parent.)
 { autoPlayGame();g_game.m_iTurn=210;g_testPlayers[2]=CvPlayer(2,2,2,true,false,false);g_game.recordParticipant(g_testPlayers[2]);assert(who.query(P(2))==4);
   win(4);archiveHasGame();   // XANA: 12-21-2026 (Claude)
   Untouched after;assert(!who.setParent(P(2),P(0),210)&&who.queryParent(4)==-1);assert(after.still()); }
 // A game that is not running and has no ending on record: a savegame of a
 // game that had ended before the DLL that wrote it recorded endings (schema
 // version 1), played on in extended play. When it has been loaded, the game
 // completes its record with names and settings, and that is all: nothing of
 // extended play is recorded. (An ending cannot follow either:
 // CvGame::setGameState takes the first change away from the running state
 // for the ending, and that change is long past.)
 for(int v=1;v<SQL_SCHEMA_VERSION;v++)
 { for(int state=0;state<2;state++)
   { oldTeams();g_game.m_eGameState=(state==0?GAMESTATE_EXTENDED:GAMESTATE_OVER);assert(load(section(imageOfVersion(v),5,7u)));
     g_game.completeDatabase();assert(DB.getNumCommandsExecuted()==5+1+4+10&&!SQLGameData().isEnded());(void)shown(false,true);
     assert(silentRecord()&&g_game.isAwaitingEnding()&&text("SELECT (SELECT count(*) FROM War) || ':' || (SELECT count(*) FROM Contact) || ':' || (SELECT count(*) FROM Elimination);")=="0:0:0"); }
   // (The same savegame of a game that is running: the same calls do write.)
   oldTeams();assert(load(section(imageOfVersion(v),5,7u)));g_game.completeDatabase();(void)shown(false,true);assert(g_game.isRecordingHistory()&&!silentRecord()); }
 g_game.m_eGameState=GAMESTATE_ON;
 // Who joins: once the game is registered, only while it is recording. (Before the
 // registration nobody is added: the registration adds everyone who is alive then.)
 { autoPlayGame();g_game.m_bFinalInitialized=false;Untouched early;g_game.recordParticipant(CvPlayer(2,2,2,true,false,false));assert(early.still());g_game.m_bFinalInitialized=true;
   g_game.recordParticipant(CvPlayer(2,2,2,true,false,false));assert(who.query(P(2))==4); }
 // Not while there is nothing to end: no database, the setup of a game (no
 // row of the game), before final initialization.
 { autoPlayGame();assert(DB.uninit());Untouched none;assert(!g_game.isAwaitingEnding());win(4);assert(none.still());g_game.m_eGameState=GAMESTATE_ON; }
 { autoPlayGame();newGame();Untouched setup;assert(!g_game.isAwaitingEnding());win(4);assert(!who.addEnd(0,1,true,P(0),false)&&!who.addEndOfFormer(0)&&who.queryWithoutEndAfter(-1)==-1);assert(setup.still());g_game.m_eGameState=GAMESTATE_ON; }
 { autoPlayGame();g_game.m_bFinalInitialized=false;Untouched early;assert(!g_game.isAwaitingEnding());win(4);assert(early.still());g_game.m_bFinalInitialized=true;g_game.m_eGameState=GAMESTATE_ON; }
 // The functions by themselves: a row per participant, once; who has none yet.
 { autoPlayGame();int const asserts=g_iFailedAsserts;assert(who.queryWithoutEndAfter(-1)==0&&who.queryWithoutEndAfter(0)==1&&who.queryWithoutEndAfter(3)==-1);
   assert(who.addEnd(1,-7,false,P(4),true)&&who.addEndOfFormer(3)&&who.queryWithoutEndAfter(-1)==0&&who.queryWithoutEndAfter(0)==2&&who.queryWithoutEndAfter(2)==-1);
   assert(text(ENDS)=="1:-7:0:3:1;3:0:0:-:-");
   assert(!who.addEnd(1,5,true,P(0),false)&&!who.addEndOfFormer(3)&&!who.addEnd(9,5,true,P(0),false)&&!who.addEndOfFormer(-1)&&text(ENDS)=="1:-7:0:3:1;3:0:0:-:-"&&g_iFailedAsserts==asserts);
   assert(who.addEnd(0,INT_MAX,true,NO_PLAYER,false)&&who.addEnd(2,INT_MIN,true,P(9),true)&&text(ENDS)=="0:2147483647:1:-:0;1:-7:0:3:1;2:-2147483648:1:-:1;3:0:0:-:-");
   // What the functions never send, the table itself refuses: a row for nobody, a second row, no score,
   // flags that are neither 0 nor 1, a leader that is not there, a text where a number belongs. (Not
   // refused: NULL for the participant, which SQLite turns into the next free row number. Hence the
   // command names its participant by ID, and the function looks whether there is one.)
   { assert(who.add(P(7),"LEADER_A","CIVILIZATION_A",false,5));Untouched rows;
     const char* const bad[]={"INSERT INTO ParticipantEnd VALUES (77, 0, 0, NULL, NULL);","INSERT INTO ParticipantEnd VALUES (0, 0, 0, NULL, NULL);","INSERT INTO ParticipantEnd VALUES (4, NULL, 0, NULL, NULL);",
       "INSERT INTO ParticipantEnd VALUES (4, 0, 2, NULL, NULL);","INSERT INTO ParticipantEnd VALUES (4, 0, NULL, NULL, NULL);","INSERT INTO ParticipantEnd VALUES (4, 0, 0, NULL, 2);",
       "INSERT INTO ParticipantEnd VALUES (4, 0, 0, 77, NULL);","INSERT INTO ParticipantEnd VALUES (4, 'none', 0, NULL, NULL);"};
     for(size_t k=0;k<sizeof(bad)/sizeof(bad[0]);k++) { int const rc=sqlite3_exec(raw(),bad[k],NULL,NULL,NULL);if((rc&0xFF)!=SQLITE_CONSTRAINT) { std::cerr<<bad[k]<<": "<<rc<<"\n";assert(false); } }
     assert(rows.still()); }
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty()); }
 // A row that cannot be written although everything is in place (a trigger
 // stands in for a full database): the game gives up its database, and has
 // no ending either. For a holder's row, a former holder's row, and a death.
 { const char* const triggers[]={"CREATE TRIGGER NoEnd BEFORE INSERT ON ParticipantEnd WHEN NEW.bAutoPlay IS NOT NULL BEGIN SELECT RAISE(ABORT, 'refused'); END;",
     "CREATE TRIGGER NoEnd BEFORE INSERT ON ParticipantEnd WHEN NEW.bAutoPlay IS NULL BEGIN SELECT RAISE(ABORT, 'refused'); END;",
     "CREATE TRIGGER NoDeath BEFORE INSERT ON Elimination BEGIN SELECT RAISE(ABORT, 'refused'); END;"};
   for(int k=0;k<3;k++)
   { autoPlayGame();g_game.m_iTurn=100;loseLastCity(1,4,true);g_testPlayers[1].m_bAlive=false;g_testPlayers[1]=CvPlayer(1,2,2,true,false,false);g_game.recordParticipant(g_testPlayers[1]);
     loseLastCity(3,4,true);assert(DB.exec(triggers[k]));
     int const asserts=g_iFailedAsserts;win(4);assert(g_iFailedAsserts==asserts+1&&!DB.isValid()&&DB.m_sqlite==NULL);
     assert(logged(k<2?"given up: a participant's end could not be recorded: thread 1":"given up: an elimination could not be recorded: thread 1"));
     assert(has(shown(true),k<2?"SQLite: given up: a participant's end could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed).":"SQLite: given up: an elimination could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed)."));
     { Untouched gone;win(1);assert(gone.still()&&!g_game.isAwaitingEnding()); } } }
 // A whole game of 18 civs, for its size: every pair has met (153 contacts),
 // 32 wars with an evaluation, 40 changes of personality, 12 civs conquered
 // one after the other, and a victory. What the game's image holds then.
 { g_testPlayers.clear();for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i]=CvTeam();g_game.m_eGameState=GAMESTATE_ON;g_game.m_scores.clear();
   for(int i=0;i<18;i++) { g_testPlayers.push_back(CvPlayer(i,i%5,i%5,true,false,i==0));g_testTeams[i].m_bAlive=true;g_testTeams[i].m_eLeader=P(i);g_game.m_scores[i]=1000+i; }
   newGame();g_game.m_iStartTurn=0;g_game.m_iTurn=0;g_game.registerInDatabase();Bytes const registered=imageOf(raw());
   for(int i=0;i<18;i++) for(int j=i+1;j<18;j++) { g_game.m_iTurn=1+i+j;meet(i,j); }
   for(int k=0;k<40;k++) { g_game.m_iTurn=50+k;person(static_cast<size_t>(k%18),(k+1+k%18)%5);g_game.recordPersonality(g_testPlayers[k%18]); }
   for(int k=0;k<32;k++) { int const a=k%18,b=(k*7+5)%18;if(a==b) continue;g_game.m_iTurn=100+k;
     g_game.recordWar(P(a),P(b),a,b,true,false,false,NO_PLAYER,WARPLAN_TOTAL,40-k,-k,P(b),40-k,-k,g_game.personalityOnRecord(P(a)),g_game.personalityOnRecord(P(b))); }
   for(int k=1;k<=12;k++) { g_game.m_iTurn=200+k;loseLastCity(static_cast<size_t>(k),17,true);die(static_cast<size_t>(k)); }
   g_game.m_iTurn=300;win(17);assert(DB.isValid());
   archiveHasGame();size_t const archiveBytes=bytesOf(ARCHIVE).size();   // XANA: 12-21-2026 (Claude) the file with this game alone
   std::string const rows=text("SELECT (SELECT count(*) FROM Contact) || ' contacts, ' || (SELECT count(*) FROM War) || ' wars, ' || (SELECT count(*) FROM WarEvaluation) || ' evaluations, ' || (SELECT count(*) FROM ParticipantPersonality) || ' personality rows, '"
     " || (SELECT count(*) FROM Elimination) || ' eliminations, ' || (SELECT count(*) FROM ParticipantEnd) || ' end rows';");
   assert(rows.find("153 contacts, ")==0&&rows.find(" 12 eliminations, 18 end rows")!=std::string::npos&&text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
   std::cout<<"a game of 18 civs: image "<<registered.size()<<" bytes registered, "<<imageOf(raw()).size()<<" bytes ended, with "<<rows<<", after "<<DB.getNumCommandsExecuted()<<" commands\n";
   std::cout<<"the archive file with that game alone: "<<archiveBytes<<" bytes\n"; }   // XANA: 12-21-2026 (Claude)
 g_game.m_eGameState=GAMESTATE_ON;g_game.m_scores.clear();
 noArchive();defineInt("SQL_ARCHIVE_WRITE",0);testDatabasePath=":memory:";   // XANA: 12-21-2026 (Claude) the tests that follow write no archive
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i]=CvTeam();
 std::cout<<"the standings at the ending, and the stop after it: passed\n";
}
// XANA: 12-21-2026 The ending in the game's database (Claude)

// XANA: 12-21-2026 A second chance when an ended game is loaded (Claude)
// CvGame::archiveIfEnded as CvGame.cpp has it: an ended game whose savegame is loaded gets a second chance to go
// into the archive file. What CvGame::onAllGameDataRead does for the game's record once a savegame has been read
// (the function itself is not compiled here; the driver checks its text): the record is completed, then the chance.
static bool readSavegame(const Bytes& bytes) { bool const ok=load(bytes);g_game.completeDatabase();g_game.archiveIfEnded();return ok; }
static Bytes savegame() { FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);return save.bytes(); }
static void fileOf(const Bytes& bytes) { std::ofstream out(ARCHIVE,std::ios::binary);out.write(bytes.data(),static_cast<std::streamsize>(bytes.size()));out.close();assert(out.good()); }
static void secondChances()
{
 gameType(GAME_SP_NEW);defaultSettings();undefine("SQL_ARCHIVE_WRITE");testDatabasePath=ARCHIVE;
 const Facts victory={ true,"VICTORY_CONQUEST",4,1,false,false,false,"" },retired={ true,"",-1,1,false,true,false,"" };
 Bytes const notes("somebody's notes, not a database");
 // The retry. A game ends while the archive's place is taken by another file: a problem, and the game is saved. That
 // savegame is loaded while the other file is still there: the same problem, one line, one request for the path.
 // It is loaded again when the file is gone: the game is archived, which is news; the file has the game as it
 // ended. Nothing of it is written on the game's connection: image, command counter and digest are the savegame's.
 { historyGame();g_game.m_iTurn=210;fileOf(notes);finishGame(victory);
   assert(logged("game ended: VICTORY, turn 210; NOT archived: not SQLite (the file's first bytes): thread 1 (database opened by 1)"));(void)shown(true);
   Bytes const save=savegame(),image=imageOf(raw());int const commands=DB.getNumCommandsExecuted();unsigned const digest=DB.getCommandDigest();g_game.m_iTurn=214;
   { assert(load(save));g_game.completeDatabase();assert(logged("loaded: thread 1"));
     size_t const lines=gDLL->m_log.size();int const lookups=g_iPathLookups,folders=g_iPathFolders,asserts=g_iFailedAsserts;g_game.archiveIfEnded();
     assert(gDLL->m_log.size()==lines+1&&logged("loaded an ended game; NOT archived: not SQLite (the file's first bytes): thread 1 (database opened by 1)"));
     assert(g_iPathLookups==lookups+1&&g_iPathFolders==folders+1&&g_iFailedAsserts==asserts&&bytesOf(ARCHIVE)==notes&&DB.isValid());
     assert(shown(true).find("SQLite: loaded an ended game; NOT archived: not SQLite. Database on: schema "+ver()+", game ")==0); }
   noArchive();
   { assert(load(save));g_game.completeDatabase();size_t const lines=gDLL->m_log.size();int const lookups=g_iPathLookups;g_game.archiveIfEnded();
     assert(gDLL->m_log.size()==lines+1&&logged("loaded an ended game; archived (game 1 of the file, record hash ")&&g_iPathLookups==lookups+1);
     assert(imageSaid(lastLog())==imageSaid(gDLL->m_log[lines-1]));                                   // (the image of the "loaded" line)
     fileHasGame();assert(archived("SELECT szEndKey || iEndTurn || szVictoryKey || iWinnerParticipantID FROM Game;")=="VICTORY210VICTORY_CONQUEST3");
     assert(imageOf(raw())==image&&DB.getNumCommandsExecuted()==commands&&DB.getCommandDigest()==digest);
     assert(shown(false).find("SQLite: loaded an ended game; archived. Database on: schema "+ver()+", game ")==0); }
   // Loaded once more, and again in a later session: the file has the game. That is the ordinary case and a line
   // for the log only: the screen gets the news of the load, and not a byte of the file changes.
   Bytes const file=bytesOf(ARCHIVE);
   for(int again=0;again<2;again++)
   { assert(load(save));g_game.completeDatabase();size_t const lines=gDLL->m_log.size();int const lookups=g_iPathLookups;g_game.archiveIfEnded();
     assert(gDLL->m_log.size()==lines+1&&logged("loaded an ended game; archived before (game 1 of the file): thread 1 (database opened by 1)")&&g_iPathLookups==lookups+1);
     assert(bytesOf(ARCHIVE)==file&&imageOf(raw())==image&&DB.getNumCommandsExecuted()==commands&&DB.getCommandDigest()==digest);
     assert(shown(false).find("SQLite: loaded. Database on: schema "+ver()+", game ")==0&&silent()); }
   // Told twice at one load, it asks twice and changes nothing. And the whole of what the game does at a load, in one go.
   { g_game.archiveIfEnded();g_game.archiveIfEnded();assert(bytesOf(ARCHIVE)==file&&logged("loaded an ended game; archived before (game 1 of the file): thread 1"));
     assert(readSavegame(save)&&logged("loaded an ended game; archived before (game 1 of the file): thread 1")&&bytesOf(ARCHIVE)==file); } }
 // An installation that writes no archive (SQL_ARCHIVE_WRITE 0), and the savegame of a game that ended there: one
 // line for the log, nothing on screen but the load's news. Nobody asks for the path, whether the file is
 // missing (it is not made) or there (it is not opened; here it is no database, which nobody finds out).
 // With the switch on again, the same savegame is archived: the game ended where no archive was written.
 { defineInt("SQL_ARCHIVE_WRITE",0);historyGame();g_game.m_iTurn=210;finishGame(victory);Bytes const save=savegame();(void)silent();
   for(int there=0;there<2;there++)
   { if(there) fileOf(notes);else noArchive();
     assert(load(save));g_game.completeDatabase();size_t const lines=gDLL->m_log.size();int const lookups=g_iPathLookups,folders=g_iPathFolders;g_game.archiveIfEnded();
     assert(gDLL->m_log.size()==lines+1&&logged("loaded an ended game; not archived: SQL_ARCHIVE_WRITE is 0: thread 1 (database opened by 1)"));
     assert(g_iPathLookups==lookups&&g_iPathFolders==folders&&(there?bytesOf(ARCHIVE)==notes:!isFile(ARCHIVE))&&!isFile((std::string(ARCHIVE)+"-journal").c_str()));
     assert(shown(false).find("SQLite: loaded. Database on: schema ")==0&&silent()); }
   undefine("SQL_ARCHIVE_WRITE");noArchive();assert(readSavegame(save));
   assert(logged("loaded an ended game; archived (game 1 of the file, record hash "));fileHasGame();(void)shown(false); }
 // A victory that the file did not get (no path that day), saved; then a savegame from before the victory is
 // loaded and the game is retired, which is archived: the first record of this game ID to arrive. When the
 // savegame of the victory is loaded afterwards, the file has the game: "archived before", for the log only,
 // and the file keeps the retirement byte for byte. The savegame keeps its victory.
 { historyGame();g_game.m_iTurn=200;Bytes const before=savegame();int lookups=g_iPathLookups;
   // (The savegame of a game that is running: loaded, nobody asks for the archive.)
   { assert(load(before));g_game.completeDatabase();size_t const lines=gDLL->m_log.size();g_game.archiveIfEnded();assert(gDLL->m_log.size()==lines&&g_iPathLookups==lookups&&!isFile(ARCHIVE)); }
   g_game.m_iTurn=210;testDatabasePath="";finishGame(victory);assert(logged("game ended: VICTORY, turn 210; NOT archived: no path (test: no path): thread 1"));
   Bytes const won=savegame();testDatabasePath=ARCHIVE;assert(!isFile(ARCHIVE));(void)shown(true);
   assert(readSavegame(before)&&!SQLGameData().isEnded());g_game.m_iTurn=205;g_game.m_eGameState=GAMESTATE_ON;finishGame(retired);archiveHasGame();
   assert(archived("SELECT szEndKey || iEndTurn FROM Game;")=="RETIRED205");Bytes const file=bytesOf(ARCHIVE);(void)shown(false);
   assert(load(won));g_game.completeDatabase();size_t const lines=gDLL->m_log.size();lookups=g_iPathLookups;g_game.archiveIfEnded();
   assert(gDLL->m_log.size()==lines+1&&logged("loaded an ended game; archived before (game 1 of the file): thread 1 (database opened by 1)")&&g_iPathLookups==lookups+1);
   assert(bytesOf(ARCHIVE)==file&&archived("SELECT count(*) || szEndKey || iEndTurn FROM Game;")=="1RETIRED205"&&text(ENDING)=="1:210:VICTORY:VICTORY_CONQUEST:3:0:1");
   assert(shown(false).find("SQLite: loaded. Database on: schema ")==0&&silent()); }
 // The file has another game: the loaded one becomes its game 2, and the first is as it was.
 { historyGame();g_game.m_iTurn=210;finishGame(retired);archiveHasGame();Bytes const first=bytesOf(ARCHIVE);
   g_clock.dwLowDateTime=2001;historyGame();g_clock.dwLowDateTime=2000;g_game.m_iTurn=180;testDatabasePath="";finishGame(victory);testDatabasePath=ARCHIVE;
   Bytes const save=savegame();fileOf(first);assert(readSavegame(save));
   assert(logged("loaded an ended game; archived (game 2 of the file, record hash ")&&shown(false).find("SQLite: loaded an ended game; archived. Database on: schema ")==0);
   assert(archived("SELECT group_concat(iArchiveID || szEndKey || iEndTurn, ',') FROM (SELECT * FROM Game ORDER BY iArchiveID);")=="1RETIRED210,2VICTORY180");
   assert(archived("SELECT count(DISTINCT szGameID) || ':' || (SELECT count(*) FROM Participant WHERE iArchiveID = 1) || ':' || (SELECT count(*) FROM Participant WHERE iArchiveID = 2) FROM Game;")=="2:4:4");
   assert(archived("PRAGMA integrity_check;")=="ok"&&archived("PRAGMA foreign_key_check;").empty());
   { sqlite3* db=NULL;int rc=sqlite3_open_v2(ARCHIVE,&db,SQLITE_OPEN_READONLY,NULL);assert(rc==SQLITE_OK);const char* failure="";
     bool const intact=CvDatabaseManager::isRecordIntact(db,1,failure)&&CvDatabaseManager::isRecordIntact(db,2,failure);assert(intact);rc=sqlite3_close(db);assert(rc==SQLITE_OK); } }
 // Only a game that has its ending on record, whatever the game's state says. Nothing, and no request for the
 // path, for: a game without a database; the setup of a game (no row of the game); a running game whose state
 // says "over"; a savegame of schema version 1 of a game that had ended (it has no row of an ending).
 { int const lookups=g_iPathLookups;noArchive();
   { assert(DB.uninit());Untouched none;g_game.archiveIfEnded();assert(none.still()); }
   { newGame();Untouched setup;g_game.archiveIfEnded();assert(setup.still()); }
   { historyGame();g_game.m_iTurn=210;g_game.m_eGameState=GAMESTATE_OVER;Untouched running;g_game.archiveIfEnded();assert(running.still());g_game.m_eGameState=GAMESTATE_ON; }
   { oldPlayers();g_game.m_eGameState=GAMESTATE_EXTENDED;assert(load(section(imageOfVersion(1),5,7u)));g_game.completeDatabase();
     Untouched old;g_game.archiveIfEnded();assert(old.still()&&!SQLGameData().isEnded());g_game.m_eGameState=GAMESTATE_ON; }
   // (The row of an ending without the game's row does not get this far: such an image is refused when it is
   // loaded, and the game has no database.)
   { historyGame();g_game.m_iTurn=210;defineInt("SQL_ARCHIVE_WRITE",0);finishGame(victory);undefine("SQL_ARCHIVE_WRITE");
     Bytes const image=withSql(imageOf(raw()),"PRAGMA foreign_keys = OFF; DELETE FROM GameSettings; DELETE FROM Game;");
     assert(!load(section(image,30,7u))&&!DB.isValid());g_game.completeDatabase();Untouched refusedImage;g_game.archiveIfEnded();assert(refusedImage.still()); }
   assert(g_iPathLookups==lookups&&!isFile(ARCHIVE)); }
 // And for a game whose ending is on record while its state says "running" (the row tells): archived.
 { historyGame();g_game.m_iTurn=210;defineInt("SQL_ARCHIVE_WRITE",0);finishGame(victory);undefine("SQL_ARCHIVE_WRITE");g_game.m_eGameState=GAMESTATE_ON;
   g_game.archiveIfEnded();assert(logged("loaded an ended game; archived (game 1 of the file, record hash "));fileHasGame();(void)shown(false); }
 // A savegame of an earlier schema version of a game that had ended and was played on (version 2 and later:
 // the first with an ending). The game completes its record first: the note of the upgrade, names, settings.
 // Then the file takes it, without the rows from after its ending (the colony of turn 220 and its war of turn
 // 225), and with the note of the upgrade. Without the completion the file refuses it, as it refuses every
 // record without settings that does not say it was upgraded: hence the order in CvGame::onAllGameDataRead.
 for(int v=2;v<SQL_SCHEMA_VERSION;v++)
 { oldPlayers();g_game.m_iTurn=300;g_game.m_eGameState=GAMESTATE_EXTENDED;noArchive();
   assert(load(section(endedImageOfVersion(v),11,7u)));g_game.archiveIfEnded();
   assert(logged("loaded an ended game; NOT archived: incomplete (check 9): thread 1 (database opened by 1)")&&bytesOf(ARCHIVE).empty());(void)shown(true,true);
   noArchive();assert(readSavegame(section(endedImageOfVersion(v),11,7u)));
   // A Build A game without standings is incomplete even after a v3 -> v4 upgrade.
   // The archive driver tests an intact v3 game with all standings present.
   if(v>=3)
   { assert(logged("loaded an ended game; NOT archived: incomplete (check 9): thread 1")&&bytesOf(ARCHIVE).empty());
     (void)shown(true,true);continue; }
   assert(logged("loaded an ended game; archived (game 1 of the file, record hash ")&&shown(false,true).find("SQLite: loaded an ended game; archived. Database on: schema "+ver()+", game 0123456789abcdef, 5 participants, ")==0);
   std::ostringstream expect;expect<<"0123456789abcdef:"<<SQL_SCHEMA_VERSION<<":210:VICTORY:VICTORY_CONQUEST:0:1:2|"<<SQL_SCHEMA_VERSION<<">"<<v<<">300|4|2|Alexander";
   assert(archived("SELECT g.szGameID || ':' || g.iGameSchemaVersion || ':' || g.iEndTurn || ':' || g.szEndKey || ':' || g.szVictoryKey || ':' || g.iWinnerParticipantID || ':' || g.bExtended || ':' || g.iSessions"
     " || '|' || (SELECT group_concat(iToVersion || '>' || iFromVersion || '>' || iTurn, ',') FROM SchemaUpgrade) || '|' || (SELECT count(*) FROM Participant) || '|' || (SELECT count(*) FROM War)"
     " || '|' || (SELECT szLeaderName FROM Participant WHERE iParticipantID = 0) FROM Game AS g;")==expect.str());
   assert(archived("SELECT max(iTurnJoined) || ':' || (SELECT max(iStartTurn) FROM War) || ':' || (SELECT count(*) FROM Participant WHERE szLeaderName IS NULL OR iScore IS NOT NULL) FROM Participant;")=="120:200:0");
   assert(archived("PRAGMA integrity_check;")=="ok"&&archived("PRAGMA foreign_key_check;").empty());
   // (The game's own database keeps all of it.)
   assert(text(PARTICIPANTS)==ENDED_ROWS&&text(WARS)==ENDED_WARS&&text(ENDING)==ENDED_ENDING);
   std::cout<<"an ended game of schema version "<<v<<", archived when it is loaded: the file has "<<bytesOf(ARCHIVE).size()<<" bytes\n";
   // A completion that fails gives up the database, and then nothing is archived.
   oldPlayers();g_game.m_iTurn=300;g_game.m_eGameState=GAMESTATE_EXTENDED;noArchive();int const lookups=g_iPathLookups;
   assert(load(section(endedImageOfVersion(v),11,7u)));assert(DB.exec("CREATE TRIGGER NoUpgrade BEFORE INSERT ON SchemaUpgrade BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   g_game.completeDatabase();assert(!DB.isValid());size_t const lines=gDLL->m_log.size();g_game.archiveIfEnded();assert(gDLL->m_log.size()==lines&&g_iPathLookups==lookups&&!isFile(ARCHIVE));(void)shown(true,true); }
 g_game.m_eGameState=GAMESTATE_ON;noArchive();defineInt("SQL_ARCHIVE_WRITE",0);testDatabasePath=":memory:";   // (the tests that follow write no archive)
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"a second chance when an ended game is loaded: passed\n";
}
// XANA: 12-21-2026 A second chance when an ended game is loaded (Claude)

// XANA: 12-21-2026 A game is registered only while it is running (Claude)
// CvGame::registerInDatabase in a game that is not running. That is Regenerate
// Map in a game that has ended and is played on: CvGame::regenerateMap resets
// the database and sets the game up anew, and the game's state stays what it
// was (that function is not compiled here; the driver checks its text). Such a
// game is not recorded, so it gets no row either. The database stays valid and
// empty, one line for the log says why, and the screen has the news of the
// reset and nothing of a registration. Nothing is written for the game
// afterwards, a save and a load keep it so, and the archive file, which has
// the game that ended, does not hear of it.
static void notRunning()
{
 gameType(GAME_SP_NEW);defaultSettings();SQLGameData game;
 undefine("SQL_ARCHIVE_WRITE");testDatabasePath=ARCHIVE;   // (an archive would be written, if anything asked for one)
 const Facts retired={ true,"",-1,1,false,true,false,"" };
 const GameStateTypes states[]={GAMESTATE_EXTENDED,GAMESTATE_OVER};
 for(int k=0;k<2;k++)
 { // A game that one person plays ends with a victory, is archived, and is played on (or is over).
   teams();soloGame();win(4);assert(has(lastLog(),"game ended: VICTORY, turn 5; archived (game 1 of the file, record hash "));(void)shown(false);
   g_game.m_eGameState=states[k];Bytes const file=bytesOf(ARCHIVE);int const lookups=g_iPathLookups;
   // (A game that has its row is not asked about its state: no line. A savegame brings its rows along.)
   { Untouched registered;g_game.registerInDatabase();assert(registered.still()); }
   // Regenerate Map: the reset, turn 0, and the end of the setup, which asks for the registration.
   assert(DB.reset()&&DB.isValid());Bytes const empty=imageOf(raw());g_game.m_iStartTurn=0;g_game.m_iTurn=0;
   size_t const lines=gDLL->m_log.size();int const asserts=g_iFailedAsserts;
   g_game.registerInDatabase();
   assert(DB.isValid()&&!game.isRegistered()&&game.queryGameID().empty()&&DB.getNumCommandsExecuted()==0&&imageOf(raw())==empty&&g_iFailedAsserts==asserts);
   assert(gDLL->m_log.size()==lines+1&&logged("not registered: the game is not running: thread 1 (database opened by 1), game type 0, image "));
   assert(has(lastLog(),", commands 0, ")&&has(lastLog(),"rows Game|Participant|War 0|0|0, SQLite error 0")&&debugOutput().back()==lastLog());
   // (The line has the size and the hash of the image as it is, the empty one, like every line of its kind.)
   { int size=-1;unsigned hash=0;assert(std::sscanf(lastLog().c_str()+lastLog().find("image "),"image %d bytes, hash %x",&size,&hash)==2);
     assert(size==static_cast<int>(empty.size())&&hash==fnv(empty)); }
   // The screen: the news of the reset, which says that no game is registered. Nothing else.
   assert(shown(false)=="SQLite: new database. Database on: schema "+ver()+", game not registered yet, 0 participants, 0 commands."+nowSaid());assert(silent());
   // Asked again (the game asks only when a setup ends): the line again, and that is all.
   g_game.registerInDatabase();assert(gDLL->m_log.size()==lines+2&&logged("not registered: the game is not running: thread 1")&&imageOf(raw())==empty&&DB.getNumCommandsExecuted()==0&&silent());
   // Nothing is written for such a game: by no hook (wars, their ends, contacts, personality, control, last cities,
   // deaths, colonies and their parents), no settings and no names, no standings and no ending; and when it has
   // been loaded, nothing is completed and nothing is handed to the archive.
   assert(silentRecord()&&!g_game.isRecordingHistory()&&!g_game.isAwaitingEnding());
   { Untouched none;g_game.recordSettings();g_game.nameParticipants();g_game.recordFinalStandings(NO_PLAYER);end(retired);
     g_game.completeDatabase();g_game.archiveIfEnded();assert(none.still()&&imageOf(raw())==empty&&silent()); }
   // A save and a load keep it so: the empty database comes back, and the game does not register it then
   // (a load does not ask; the game's state is the savegame's).
   // (The first save is news, as after any setup, and says the same of the game.)
   { Bytes const save=savegame();
     assert(logged("saved: thread 1")&&shown(false)=="SQLite: saved. Database on: schema "+ver()+", game not registered yet, 0 participants, 0 commands."+nowSaid());
     assert(readSavegame(save));
     assert(DB.isValid()&&!game.isRegistered()&&imageOf(raw())==empty&&DB.getNumCommandsExecuted()==0&&logged("loaded: thread 1"));
     assert(shown(false)=="SQLite: loaded. Database on: schema "+ver()+", game not registered yet, 0 participants, 0 commands."+nowSaid());
     assert(silentRecord()&&imageOf(raw())==empty); }
   // The archive file is as the ending left it, and nobody has asked for its path since.
   assert(bytesOf(ARCHIVE)==file&&g_iPathLookups==lookups);
   // (The state alone decides: the same database in a game that is running gets the game's row and the four participants.)
   g_game.m_eGameState=GAMESTATE_ON;g_game.registerInDatabase();assert(game.isRegistered()&&logged("game registered: thread 1")&&text("SELECT count(*) FROM Participant;")=="4");
   assert(has(shown(false),("SQLite: game registered (labels: XML). Database on: schema "+ver()+", game ").c_str())); }
 g_game.m_eGameState=GAMESTATE_ON;noArchive();defineInt("SQL_ARCHIVE_WRITE",0);testDatabasePath=":memory:";   // (the tests that follow write no archive)
 assert(DB.uninit());
 // A game without a database is told nothing of this: no line, whatever its state.
 for(int k=0;k<2;k++) { g_game.m_eGameState=states[k];Untouched none;g_game.registerInDatabase();assert(none.still()&&!DB.isValid()); }
 g_game.m_eGameState=GAMESTATE_ON;
 gDLL->m_log.clear();screen().clear();for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i]=CvTeam();
 std::cout<<"a game that is not running is not registered: passed\n";
}
// XANA: 12-21-2026 A game is registered only while it is running (Claude)

// The section of a played game (and what follows it), as a file for the second binary.
static void writeFile(const char* name,const Bytes& b) { std::ofstream out(name,std::ios::binary);out.write(b.data(),static_cast<std::streamsize>(b.size()));assert(out.good()); }
static Bytes readFile(const char* name) { std::ifstream in(name,std::ios::binary);std::stringstream ss;ss<<in.rdbuf();assert(in.good()||in.eof());return ss.str(); }
static void writeThisVersion()
{ newGame();assert(play(0,STEPS));FDataStreamBase out;DB.saveImage(&out);out.Write(SENTINEL);
  writeFile("this.section",out.bytes());writeFile("this.rows",text(PARTICIPANTS));assert(DB.uninit()); }
#ifdef TEST_UPGRADE
/*	Built with the DLL's SQL_SCHEMA_VERSION plus 1 and two invented steps (see
	the driver): a DLL of the next round. It loads the save of this DLL. */
static void upgrade()
{
 newGame();std::string const fresh=text(SCHEMA);assert(text("PRAGMA user_version;")==ver());
 // A save of the DLL's version: accepted, upgraded, the rows kept, the new column empty.
 assert(load(readFile("this.section")));assert(logged(("loaded and upgraded from version "+ver(-1)+": thread 1").c_str()));
 assert(text("PRAGMA user_version;")==ver());assert(text(SCHEMA)==fresh);
 assert(text(PARTICIPANTS)==readFile("this.rows"));assert(text("SELECT ifnull(iInvented, '-') FROM Game;")=="-");
 assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
 // The game goes on, also in the new table; saved, it loads as the next version.
 assert(DB.exec("INSERT INTO Invented VALUES (1, 7);"));
 assert(SQLParticipantData().add(static_cast<PlayerTypes>(7),"LEADER_Z","CIVILIZATION_Z",false,300));
 FDataStreamBase out;DB.saveImage(&out);out.Write(SENTINEL);Bytes const image=imageOf(raw());
 assert(load(out.bytes()));assert(logged("loaded: thread 1"));assert(imageOf(raw())==image);
 writeFile("next.section",out.bytes());assert(DB.uninit());
 std::cout<<"a save of this DLL in a DLL of the next schema version: upgraded and playable\n";
}
#endif
// This DLL and the save of the next version's: no database, the section consumed.
static void future()
{ assert(!load(readFile("next.section")));assert(logged("refused: version"));
  std::cout<<"a save of the next schema version in this DLL: refused, the savegame read on\n"; }

// XANA: 12-23-2026 The seed in the game's database (Claude)
// The rows of a seed as SQLSeedData writes them, and what it refuses. (The reader that sums such rows out of an
// archive file has its own driver.)
static const char* const SEED_LEADER_COLUMNS[]={"iAppearances","iWins","iEliminations","iConquests","iScoreSum","iScoreCount","iTurnsPlayer","iTurnsAI",
  "iDeclaredDirect","iDeclaredHired","iDeclaredOther","iReceivedDirect","iReceivedHired","iReceivedOther","iWarsWon","iWarsLost",
  "iDeclarerUtilitySum","iDeclarerUtilityCount","iDeclarerBaseSum","iDeclarerBaseCount","iTargetUtilitySum","iTargetUtilityCount","iTargetBaseSum","iTargetBaseCount"};
static const char* const SEED_PAIR_COLUMNS[]={"iGamesTogether","iGamesMet","iWarsDirect","iWarsHired","iWarsOther","iCapitulations","iConquests","iVoteSum","iVoteCount",
  "iDeclarerUtilitySum","iDeclarerUtilityCount","iDeclarerBaseSum","iDeclarerBaseCount","iTargetUtilitySum","iTargetUtilityCount","iTargetBaseSum","iTargetBaseCount"};
// What the tables of the seed hold, table by table: the columns that are named here, in the order of their keys
static std::string seedRows(sqlite3* db=raw())
{ std::string leaders="SELECT iSeedLeaderID || ':' || szLeaderKey || ':' || ifnull(szPersonalityKey, '-') || ':' || szPlayedKey",pairs="SELECT iSeedLeaderID || ':' || iOtherSeedLeaderID";
  for(int i=0;i<Seed::NUM_LEADER_VALUES;i++) leaders+=std::string(" || ':' || ")+SEED_LEADER_COLUMNS[i];
  for(int i=0;i<Seed::NUM_PAIR_VALUES;i++) pairs+=std::string(" || ':' || ")+SEED_PAIR_COLUMNS[i];
  return "labels "+textAt(db,"SELECT iSeedLabelID || ':' || ifnull(szSeries, '-') || ':' || ifnull(szSeason, '-') FROM SeedLabel ORDER BY iSeedLabelID;")
    +"\nleaders "+textAt(db,(leaders+" FROM SeedLeader ORDER BY iSeedLeaderID;").c_str())+"\npairs "+textAt(db,(pairs+" FROM SeedPair ORDER BY iSeedLeaderID, iOtherSeedLeaderID;").c_str())
    +"\nvictories "+textAt(db,"SELECT iSeedLeaderID || ':' || iSeedLabelID || ':' || szCivKey || ':' || szVictoryKey || ':' || iGamesEnabled || ':' || iGamesRetired || ':' || iWins || ':' || iWinsUnverified "
      "FROM SeedVictory ORDER BY iSeedLeaderID, iSeedLabelID, szCivKey, szVictoryKey;")
    +"\nendings "+textAt(db,"SELECT szEndKey || ':' || iGames FROM SeedEnding ORDER BY szEndKey;")
    +"\ninfo "+textAt(db,"SELECT szStateKey || ':' || iSeedVersion || ':' || iGamesAsked || ':' || iMinTurns || ':' || iGamesSeen || ':' || iGamesInHistory || ':' || iGamesUsed || ':' || iGamesChanged || ':' || iGamesShort || ':' || iGamesOld || ':' || iGamesBeyond FROM SeedInfo;"); }
// The same out of the rows themselves, as the test reads the lists of CvSeedData.h
static std::string num(int n) { std::ostringstream o;o<<n;return o.str(); }
static std::string seedText(Seed::Stage const& s,const char* state="SEEDED")
{ static const char* const played[]={"AI","PLAYER","MIXED"};
  std::string t="labels ";
  for(size_t i=0;i<s.labels.size();i++) t+=(i?";":"")+num(static_cast<int>(i))+":"+(s.labels[i].szSeries.empty()?"-":s.labels[i].szSeries)+":"+(s.labels[i].szSeason.empty()?"-":s.labels[i].szSeason);
  t+="\nleaders ";
  for(size_t i=0;i<s.leaders.size();i++)
  { t+=(i?";":"")+num(static_cast<int>(i))+":"+s.leaders[i].szLeaderKey+":"+(s.leaders[i].szPersonalityKey.empty()?"-":s.leaders[i].szPersonalityKey)+":"+played[s.leaders[i].iPlayed];
    for(int j=0;j<Seed::NUM_LEADER_VALUES;j++) t+=":"+num(s.leaders[i].aiValue[j]); }
  t+="\npairs ";
  for(size_t i=0;i<s.pairs.size();i++) { t+=(i?";":"")+num(s.pairs[i].iLeader)+":"+num(s.pairs[i].iOther); for(int j=0;j<Seed::NUM_PAIR_VALUES;j++) t+=":"+num(s.pairs[i].aiValue[j]); }
  t+="\nvictories ";
  for(size_t i=0;i<s.victories.size();i++) { Seed::Victory const& v=s.victories[i];
    t+=(i?";":"")+num(v.iLeader)+":"+num(v.iLabel)+":"+v.szCivKey+":"+v.szVictoryKey+":"+num(v.iGamesEnabled)+":"+num(v.iGamesRetired)+":"+num(v.iWins)+":"+num(v.iWinsUnverified); }
  t+="\nendings ";
  for(size_t i=0;i<s.endings.size();i++) t+=(i?";":"")+s.endings[i].szEndKey+":"+num(s.endings[i].iGames);
  Seed::Counts const& c=s.kCounts;
  return t+"\ninfo "+state+":"+num(s.bWinsOnly?SQL_SEED_WINS_VERSION:SQL_SEED_VERSION)+":"+num(c.iGamesAsked)+":"+num(c.iMinTurns)+":"+num(c.iGamesSeen)+":"+num(c.iGamesInHistory)+":"+num(c.iGamesUsed)+":"+num(c.iGamesChanged)+":"+num(c.iGamesShort)+":"+num(c.iGamesOld)+":"+num(c.iGamesBeyond); }
static const char* const NO_SEED="labels \nleaders \npairs \nvictories \nendings \ninfo ";
// Rows with a number of their own in every column: five leader rows (the fourth has nothing but zeros, and a
// personality that is not on record; the fifth a key beyond ASCII), four pairs (one of a row with itself, one
// with nothing but its key), three pairs of labels, four victory rows, two kinds of ending.
static Seed::Stage sampleSeed()
{ Seed::Stage s;Seed::Counts& c=s.kCounts;
  c.iGamesAsked=10;c.iMinTurns=11;c.iGamesSeen=12;c.iGamesInHistory=13;c.iGamesUsed=14;c.iGamesChanged=15;c.iGamesShort=16;c.iGamesOld=17;c.iGamesBeyond=18;
  { Seed::Label l;s.labels.push_back(l);l.szSeries="League";s.labels.push_back(l);l.szSeason="Season 1";s.labels.push_back(l); }
  const char* const who[5][2]={{"LEADER_A","LEADER_A"},{"LEADER_A","LEADER_A"},{"LEADER_A","LEADER_B"},{"LEADER_B",""},{"LEADER_\xC3\x89","LEADER_C"}};
  const Seed::PlayedTypes how[5]={Seed::PLAYED_AI,Seed::PLAYED_PLAYER,Seed::PLAYED_MIXED,Seed::PLAYED_AI,Seed::PLAYED_AI};
  for(int i=0;i<5;i++) { Seed::Leader l;l.szLeaderKey=who[i][0];l.szPersonalityKey=who[i][1];l.iPlayed=how[i];
    for(int j=0;j<Seed::NUM_LEADER_VALUES;j++) l.aiValue[j]=(i==3?0:1000*(i+1)+j);
    s.leaders.push_back(l); }
  s.leaders[0].aiValue[Seed::LEADER_DECLARER_UTILITY_SUM]=-77;s.leaders[0].aiValue[Seed::LEADER_DECLARER_BASE_SUM]=-78;
  s.leaders[0].aiValue[Seed::LEADER_TARGET_UTILITY_SUM]=-2147483647;s.leaders[0].aiValue[Seed::LEADER_TARGET_BASE_SUM]=-80;
  const int ends[4][2]={{0,1},{0,4},{1,0},{4,4}};
  for(int i=0;i<4;i++) { Seed::Pair p;p.iLeader=ends[i][0];p.iOther=ends[i][1];
    for(int j=0;j<Seed::NUM_PAIR_VALUES;j++) p.aiValue[j]=(i==2?0:100000*(i+1)+j);
    s.pairs.push_back(p); }
  s.pairs[0].aiValue[Seed::PAIR_VOTE_SUM]=-50;s.pairs[0].aiValue[Seed::PAIR_DECLARER_UTILITY_SUM]=-1;s.pairs[0].aiValue[Seed::PAIR_DECLARER_BASE_SUM]=-2;
  s.pairs[0].aiValue[Seed::PAIR_TARGET_UTILITY_SUM]=-3;s.pairs[0].aiValue[Seed::PAIR_TARGET_BASE_SUM]=-4;
  const int at[4][2]={{0,0},{0,0},{0,2},{4,1}};const char* const keys[4][2]={{"CIVILIZATION_A","VICTORY_CONQUEST"},{"CIVILIZATION_A","VICTORY_SPACE_RACE"},{"CIVILIZATION_B","VICTORY_CONQUEST"},{"CIVILIZATION_\xC3\x89","VICTORY_TIME"}};
  for(int i=0;i<4;i++) { Seed::Victory v;v.iLeader=at[i][0];v.iLabel=at[i][1];v.szCivKey=keys[i][0];v.szVictoryKey=keys[i][1];v.iGamesEnabled=10*i+4;v.iGamesRetired=10*i+3;v.iWins=10*i+2;v.iWinsUnverified=10*i+1;s.victories.push_back(v); }
  { Seed::Ending e;e.szEndKey="RETIRED";e.iGames=2;s.endings.push_back(e);e.szEndKey="VICTORY";e.iGames=3;s.endings.push_back(e); }
  return s; }
static bool refusesSeed(Seed::Stage const& s,const char* why)
{ const char* const said=SQLSeedData::validate(s);
  if(said==NULL||std::string(said)!=why) { std::cerr<<"expected \""<<why<<"\", got "<<(said==NULL?"no refusal":said)<<"\n";return false; }
  Untouched none;SQLSeedData seed;return !seed.publish(s)&&none.still(); }
// Legacy SQL publication is still used to prepare old savegames and to inspect
// historical rows in debug exports. Registration leaves the live tables empty.
static void unseededGame() { historyGame();assert(seedRows()==NO_SEED); }
static void seedRowsTest()
{ SQLSeedData seed;Seed::Stage const sample=sampleSeed();
  // No database, and a game without a seed: nothing is written, and nothing is there
  { assert(DB.uninit());assert(!seed.publish(sample)&&!seed.setInfo("OFF",sample.kCounts)&&!seed.isRecorded());
    unseededGame();assert(!seed.isRecorded()&&seed.queryState().empty()&&seed.queryLeaders()==0&&seed.queryPairs()==0&&seed.queryVictories()==0&&seedRows()==NO_SEED); }
  // The sample: every value in its column, and nothing else changed. 5 leader rows take 5 + 4 * 4 commands (the row of
  // zeros has only its first), 4 pairs 4 + 3 * 3, with 3 labels, 4 victory rows, 2 endings and the 2 of the info: 45.
  { unseededGame();std::string const before=text(PARTICIPANTS);int const commands=DB.getNumCommandsExecuted();
    assert(SQLSeedData::validate(sample)==NULL&&seed.publish(sample));
    if(seedRows()!=seedText(sample)) { std::cerr<<"the tables have:\n"<<seedRows()<<"\nthe rows are:\n"<<seedText(sample)<<"\n";assert(false); }
    assert(DB.getNumCommandsExecuted()==commands+45&&text(PARTICIPANTS)==before);
    assert(seed.isRecorded()&&seed.queryState()=="SEEDED"&&seed.queryLeaders()==5&&seed.queryPairs()==4&&seed.queryVictories()==4);
    assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty()&&sqlite3_get_autocommit(raw())!=0);
    // A game has one seed: a second one, and a row of another state, are refused, and nothing changes
    { Untouched once;assert(!seed.publish(sample)&&!seed.setInfo("OFF",sample.kCounts)&&once.still()); }
    // Saved and loaded: the same image, and the load adds no command
    { FDataStreamBase stream;DB.saveImage(&stream);stream.Write(SENTINEL);Bytes const image=imageOf(raw());unsigned const digest=DB.getCommandDigest();int const count=DB.getNumCommandsExecuted();
      assert(load(stream.bytes())&&imageOf(raw())==image&&DB.getCommandDigest()==digest&&DB.getNumCommandsExecuted()==count&&seedRows()==seedText(sample)); } }
  // A seed without rows (a file whose games had nothing to say), and with only leader rows
  { unseededGame();Seed::Stage none;assert(SQLSeedData::validate(none)==NULL&&seed.publish(none)&&seedRows()==seedText(none)&&seed.queryState()=="SEEDED");
    unseededGame();Seed::Stage few=sample;few.pairs.clear();few.victories.clear();few.labels.clear();few.endings.clear();assert(seed.publish(few)&&seedRows()==seedText(few)); }
  // The row of a game that gets no seed, with and without numbers for what was left out; one row only
  { const char* const states[]={"OFF","NO_FILE","EMPTY","REFUSED","FAILED"};
    for(int i=0;i<5;i++)
    { unseededGame();int const commands=DB.getNumCommandsExecuted();Seed::Stage none;if(i%2==0) none.kCounts=sample.kCounts;
      assert(seed.setInfo(states[i],none.kCounts)&&seedRows()==seedText(none,states[i])&&seed.queryState()==states[i]&&DB.getNumCommandsExecuted()==commands+(i%2==0?2:1));
      Untouched once;assert(!seed.setInfo(states[i],none.kCounts)&&!seed.publish(sample)&&once.still()); }
    unseededGame();Untouched none;Seed::Counts bad;bad.iGamesShort=-1;assert(!seed.setInfo(NULL,sample.kCounts)&&!seed.setInfo("",sample.kCounts)&&!seed.setInfo("OFF",bad)&&none.still()); }
  // What validate refuses, each with its word, and publish with it: nothing is written
  { unseededGame();Seed::Stage s;
    #define BAD(change,why) s=sample;change;assert(refusesSeed(s,why))
    BAD(s.leaders[1].szLeaderKey="",                                "bad leader");                 // a row about nobody
    BAD(s.leaders[1].szLeaderKey=std::string(128,'L'),              "bad leader");                 // a key that no command takes: too long,
    BAD(s.leaders[4].szLeaderKey="LEADER_\xC3",                     "bad leader");                 // cut inside a character,
    BAD(s.leaders[4].szLeaderKey=std::string("LEADER_\0Z",9),       "bad leader");                 // with a NUL,
    BAD(s.leaders[4].szPersonalityKey="LEADER_\xFF",                "bad leader");                 // and a personality of that kind
    BAD(s.leaders[2].iPlayed=3,                                     "bad leader");                 // a kind that is none of the three
    BAD(s.leaders[2].iPlayed=-1,                                    "bad leader");
    BAD(s.leaders[2].aiValue[Seed::LEADER_APPEARANCES]=-1,          "bad leader");                 // a count below 0
    BAD(s.leaders[2].aiValue[Seed::LEADER_TARGET_BASE_COUNT]=-1,    "bad leader");
    BAD(s.leaders[2].aiValue[Seed::LEADER_SCORE_SUM]=-1,            "bad leader");
    BAD(s.leaders[1].iPlayed=Seed::PLAYED_AI,                       "bad order");                  // the key of the row before it
    BAD(std::swap(s.leaders[0],s.leaders[1]),                       "bad order");
    BAD(s.leaders[3].szLeaderKey="LEADER_A",                        "bad order");                  // (A, none, AI) after (A, B, MIXED)
    BAD(s.pairs[1].iOther=5,                                        "bad pair");                   // a row that is not there
    BAD(s.pairs[1].iLeader=-1,                                      "bad pair");
    BAD(s.pairs[3].aiValue[Seed::PAIR_GAMES_MET]=-1,                "bad pair");
    BAD(s.pairs[3].aiValue[Seed::PAIR_VOTE_COUNT]=-1,               "bad pair");
    BAD(s.pairs[1]=s.pairs[0],                                      "bad order");                  // a pair twice
    BAD(std::swap(s.pairs[2],s.pairs[3]),                           "bad order");
    BAD(s.victories[3].iLeader=5,                                   "bad victory");
    BAD(s.victories[3].iLabel=3,                                    "bad victory");
    BAD(s.victories[3].iLabel=-1,                                   "bad victory");
    BAD(s.victories[1].szCivKey="",                                 "bad victory");
    BAD(s.victories[1].szVictoryKey=std::string(128,'V'),           "bad victory");
    BAD(s.victories[1].iWins=-1,                                    "bad victory");
    BAD(s.victories[1]=s.victories[0],                              "bad order");
    BAD(s.labels[2].szSeason=std::string(128,'s'),                  "bad label");
    BAD(s.labels[2].szSeason="\xC0\x80",                            "bad label");
    BAD(s.labels[1].szSeries="",                                    "bad order");                  // the pair of labels of the row before it
    BAD(std::swap(s.labels[1],s.labels[2]),                         "bad order");
    BAD(s.endings[0].szEndKey="",                                   "bad ending");
    BAD(s.endings[0].iGames=0,                                      "bad ending");
    BAD(s.endings[1].szEndKey="RETIRED",                            "bad order");
    BAD(s.kCounts.iGamesAsked=-2,                                   "bad counts");
    BAD(s.kCounts.iMinTurns=-1,                                     "bad counts");
    BAD(s.kCounts.iGamesBeyond=-1,                                  "bad counts");
    #undef BAD
    // (the key of the row before it, in a row whose own key comes later)
    s=sample;s.victories[2].iLabel=0;s.victories[2].szCivKey="CIVILIZATION_A";s.victories[2].szVictoryKey="VICTORY_CONQUEST";assert(refusesSeed(s,"bad order"));
    // Sums can be negative, a personality and a label can be missing, a pair can name one row twice: all in the sample.
    assert(SQLSeedData::validate(sample)==NULL); }
  // Too large: one row more than a list may have, and rows that are reckoned to take more than the limit
  { unseededGame();Seed::Stage s;char key[16];
    for(int i=0;i<=Seed::MAX_LEADERS;i++) { Seed::Leader l;std::sprintf(key,"LEADER_%05d",i);l.szLeaderKey=key;s.leaders.push_back(l); }
    assert(refusesSeed(s,"too large"));s.leaders.pop_back();assert(SQLSeedData::validate(s)==NULL);
    for(int i=0;i<=Seed::MAX_ENDINGS;i++) { Seed::Ending e;std::sprintf(key,"END_%05d",i);e.szEndKey=key;e.iGames=1;s.endings.push_back(e); }
    assert(refusesSeed(s,"too large"));s.endings.pop_back();assert(SQLSeedData::validate(s)==NULL);
    for(int i=0;i<=Seed::MAX_LABELS;i++) { Seed::Label l;std::sprintf(key,"S%05d",i);l.szSeries=key;s.labels.push_back(l); }
    assert(refusesSeed(s,"too large"));s.labels.pop_back();assert(SQLSeedData::validate(s)==NULL);
    // 3,000 rows with every pair among the first 200 of them: 40,000 pairs, which is within the limits ...
    s.leaders.resize(3000);s.endings.clear();s.labels.resize(1);
    for(int a=0;a<200;a++) for(int b=0;b<200;b++) { Seed::Pair p;p.iLeader=a;p.iOther=b;p.aiValue[Seed::PAIR_GAMES_TOGETHER]=1;p.aiValue[Seed::PAIR_VOTE_SUM]=-a;p.aiValue[Seed::PAIR_VOTE_COUNT]=b;s.pairs.push_back(p); }
    assert(SQLSeedData::validate(s)==NULL&&SQLSeedData::rowBytes(s)<Seed::MAX_BYTES);
    // ... and is written: how long that takes, and what it adds to the image
    { size_t const before=imageOf(raw()).size();int const commands=DB.getNumCommandsExecuted();std::clock_t const start=std::clock();
      assert(seed.publish(s));double const took=static_cast<double>(std::clock()-start)/CLOCKS_PER_SEC;
      assert(seed.queryLeaders()==3000&&seed.queryPairs()==40000&&seedRows()==seedText(s)&&text("PRAGMA integrity_check;")=="ok");
      std::printf("a seed of 3,000 leader rows and 40,000 pairs: %d commands in %.2f seconds; the image grows from %d to %d bytes (reckoned: %d for the rows)\n",
        DB.getNumCommandsExecuted()-commands,took,static_cast<int>(before),static_cast<int>(imageOf(raw()).size()),SQLSeedData::rowBytes(s)); }
    // 250 * 250 pairs are within the number of pairs that a seed may have and beyond the bytes
    unseededGame();s.pairs.clear();
    for(int a=0;a<250;a++) for(int b=0;b<250;b++) { Seed::Pair p;p.iLeader=a;p.iOther=b;s.pairs.push_back(p); }
    assert(static_cast<int>(s.pairs.size())<Seed::MAX_PAIRS&&SQLSeedData::rowBytes(s)>Seed::MAX_BYTES&&refusesSeed(s,"too large"));
    s.pairs.clear();s.victories.resize(static_cast<size_t>(Seed::MAX_VICTORIES)+1);assert(refusesSeed(s,"too large")); }
  // A command that fails although the rows passed: at any place, the transaction is taken back. No row of the
  // seed is there, the rest of the database is as it was, and the same rows can be written afterwards. (The
  // commands that ran still count.) A trigger stands for whatever could make a command fail.
  { const char* const places[][2]={{"INSERT ON SeedLabel",""},{"INSERT ON SeedLabel","WHEN NEW.iSeedLabelID = 2 "},{"INSERT ON SeedLeader",""},{"INSERT ON SeedLeader","WHEN NEW.iSeedLeaderID = 4 "},
      {"UPDATE OF iScoreSum ON SeedLeader","WHEN NEW.iSeedLeaderID = 2 "},{"UPDATE OF iDeclaredDirect ON SeedLeader","WHEN NEW.iSeedLeaderID = 4 "},
      {"UPDATE OF iDeclarerUtilitySum ON SeedLeader",""},{"UPDATE OF iTargetUtilitySum ON SeedLeader","WHEN NEW.iSeedLeaderID = 1 "},
      {"INSERT ON SeedPair",""},{"INSERT ON SeedPair","WHEN NEW.iSeedLeaderID = 4 "},{"UPDATE OF iVoteSum ON SeedPair",""},{"UPDATE OF iDeclarerUtilitySum ON SeedPair","WHEN NEW.iSeedLeaderID = 4 "},
      {"UPDATE OF iTargetUtilitySum ON SeedPair",""},{"INSERT ON SeedVictory",""},{"INSERT ON SeedVictory","WHEN NEW.iSeedLeaderID = 4 "},
      {"INSERT ON SeedEnding","WHEN NEW.szEndKey = 'VICTORY' "},{"INSERT ON SeedInfo",""},{"UPDATE OF iGamesChanged ON SeedInfo",""}};
    int const count=static_cast<int>(sizeof(places)/sizeof(places[0]));
    for(int i=0;i<count;i++)
    { unseededGame();std::string const rows=text(PARTICIPANTS);int const commands=DB.getNumCommandsExecuted(),asserts=g_iFailedAsserts;
      assert(DB.exec((std::string("CREATE TRIGGER Stop BEFORE ")+places[i][0]+" "+places[i][1]+"BEGIN SELECT RAISE(ABORT, 'stop'); END;").c_str()));
      Bytes const image=imageOf(raw());
      assert(!seed.publish(sample));g_iFailedAsserts=asserts;
      int const ran=DB.getNumCommandsExecuted()-commands;
      if(seedRows()!=NO_SEED||imageOf(raw())!=image||ran<1||ran>45) { std::cerr<<places[i][0]<<" "<<places[i][1]<<": "<<ran<<" commands ran\n"<<seedRows()<<"\n";assert(false); }
      assert(!seed.isRecorded()&&text(PARTICIPANTS)==rows&&sqlite3_get_autocommit(raw())!=0&&DB.isValid());
      // The game can still say that it has no seed, and why; or, once the hindrance is gone, write the rows
      if(i%2==0) { assert(DB.exec("DROP TRIGGER Stop;"));assert(seed.publish(sample)&&seedRows()==seedText(sample)); }
      else if(std::string(places[i][0]).find("SeedInfo")==std::string::npos) { Seed::Counts none;assert(seed.setInfo("FAILED",none)&&seed.queryState()=="FAILED"&&seed.queryLeaders()==0); } }
    // And if the row of a game without a seed fails as well, the tables stay empty
    unseededGame();assert(DB.exec("CREATE TRIGGER Stop BEFORE INSERT ON SeedInfo BEGIN SELECT RAISE(ABORT, 'stop'); END;"));
    { int const asserts=g_iFailedAsserts;Seed::Counts none;assert(!seed.setInfo("FAILED",none)&&seedRows()==NO_SEED&&sqlite3_get_autocommit(raw())!=0);g_iFailedAsserts=asserts; } }
  // Not inside a transaction that somebody else has begun: nothing is written, and that transaction is left alone
  { unseededGame();assert(DB.exec("BEGIN;"));Untouched open;Seed::Counts none;int const asserts=g_iFailedAsserts;
    assert(!seed.publish(sample)&&!seed.setInfo("OFF",none));g_iFailedAsserts=asserts;assert(sqlite3_get_autocommit(raw())==0);assert(DB.exec("ROLLBACK;"));assert(seedRows()==NO_SEED); }
  teams();
  // XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
  // The scope of a seed and the games outside it: the row of SeedInfo says both, for a seed and for a game without one.
  { const char* const SCOPE="SELECT szScopeKey || ':' || iGamesOutside FROM SeedInfo;";const char* const keys[]={"SEASON","SERIES","ALL"};
    for(int i=0;i<3;i++)
    { unseededGame();Seed::Stage scoped=sample;scoped.kCounts.iScope=i;scoped.kCounts.iGamesOutside=7*i;assert(seed.publish(scoped)&&text(SCOPE)==std::string(keys[i])+":"+num(7*i));
      unseededGame();Seed::Counts none;none.iScope=i;none.iGamesOutside=i;assert(seed.setInfo("EMPTY",none)&&text(SCOPE)==std::string(keys[i])+":"+num(i)&&DB.getNumCommandsExecuted()>0); }
    // (a number that is no scope, or a negative count, is not written)
    unseededGame();Untouched none;Seed::Stage bad=sample;bad.kCounts.iScope=3;assert(!seed.publish(bad)&&std::string(SQLSeedData::validate(bad))=="bad counts");
    bad=sample;bad.kCounts.iScope=-1;assert(!seed.publish(bad));bad=sample;bad.kCounts.iGamesOutside=-1;assert(!seed.publish(bad)&&!seed.setInfo("OFF",bad.kCounts)&&none.still());
    // A savegame of schema version 5 with a seed (the DLL of that version knew no scope and took every game): it says ALL.
    { sqlite3* db=NULL;int rc=sqlite3_open(":memory:",&db);assert(rc==SQLITE_OK);Bytes const five=imageOfVersion(5);
      unsigned char* const copy=static_cast<unsigned char*>(sqlite3_malloc64(five.size()));assert(copy!=NULL);std::memcpy(copy,five.data(),five.size());
      rc=sqlite3_deserialize(db,"main",copy,static_cast<sqlite3_int64>(five.size()),static_cast<sqlite3_int64>(five.size()),SQLITE_DESERIALIZE_FREEONCLOSE|SQLITE_DESERIALIZE_RESIZEABLE);assert(rc==SQLITE_OK);
      rc=sqlite3_exec(db,"INSERT INTO SeedInfo (iSingleton, szStateKey, iSeedVersion, iGamesAsked, iMinTurns, iGamesSeen, iGamesInHistory, iGamesUsed) VALUES (1, 'SEEDED', 1, 10, 10, 4, 4, 4);",NULL,NULL,NULL);assert(rc==SQLITE_OK);
      Bytes const seeded=imageOf(db);rc=sqlite3_close(db);assert(rc==SQLITE_OK);
      oldPlayers();assert(load(section(seeded,5,7u))&&DB.getLoadedVersion()==5&&text(SCOPE)=="ALL:0"&&seed.queryState()=="SEEDED");
      FDataStreamBase rest;g_game.readLoopHistory(&rest,29);
      assert(rest.m_iOverruns==0&&seedRows()==NO_SEED&&g_game.getLoopHistoryState()=="SEEDED"&&g_game.getLoopHistory().kCounts.iScope==Seed::SCOPE_ALL);
      (void)shown(false,true); } }
  // XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
  std::cout<<"the seed's rows: every value in its column, one seed for a game, what is refused, a command that fails at any place, the scope and a seed from before it\n";
}
// XANA: 12-23-2026 The seed in the game's database (Claude)
// XANA: 12-23-2026 The seed of a new game (Claude)
// CvGame::seedFromArchive, which the registration of a game calls: the game asks the archive file for its seed once,
// keeps the result in CvGame and reports it in the log and on the screen.
// The players of historyGame, and a game that is registered while the archive file is as the test has left it. The
// number makes the game's ID. Returns the two lines that the registration has logged, without what follows the event.
static std::string seededGame(int number,const char* trigger=NULL)
{ g_testPlayers.clear();
  g_testPlayers.push_back(CvPlayer(0,0,0,true,true,false));g_testPlayers.push_back(CvPlayer(1,1,1,true,false,false));
  g_testPlayers.push_back(CvPlayer(2,2,2,false,false,false));g_testPlayers.push_back(CvPlayer(3,3,3,true,false,true));
  g_testPlayers.push_back(CvPlayer(4,4,4,true,false,false));
  g_testPlayers.push_back(CvPlayer(5,0,0,true,false,false,false));g_testPlayers.push_back(CvPlayer(6,0,0,true,false,false,false));
  g_game.m_eGameState=GAMESTATE_ON;g_clock.dwLowDateTime=3000u+static_cast<unsigned>(number);
  newGame();(void)shown(false);if(trigger!=NULL) { bool const ok=DB.exec(trigger);assert(ok);(void)ok; }
  g_game.m_iStartTurn=5;g_game.m_iTurn=5;size_t const lines=gDLL->m_log.size();g_game.registerInDatabase();
  assert(seedRows()==NO_SEED);
  std::string said;
  for(size_t i=lines;i<gDLL->m_log.size();i++) { std::string const& line=gDLL->m_log[i];assert(line.find("sqlite.log: ")==0);said+=(i>lines?"|":"")+line.substr(12,line.find(": thread ")-12); }
  return said; }
static std::string historyRows()
{ return g_game.getLoopHistoryState().empty()?NO_SEED:seedText(g_game.getLoopHistory(),g_game.getLoopHistoryState().c_str()); }
static std::string seedInfo()
{ std::string const rows=historyRows();return rows.substr(rows.find("\ninfo ")+6); }
static std::string scopeText()
{ static const char* const scopes[]={"SEASON","SERIES","ALL"};
  Seed::Counts const& c=g_game.getLoopHistory().kCounts;
  assert(c.iScope>=0&&c.iScope<Seed::NUM_SCOPE_TYPES);
  return std::string(scopes[c.iScope])+":"+num(c.iGamesOutside); }
// Read the same values that an AI or interface would see, without any SQL calls.
static std::string rememberedWars(bool directOnly)
{ Seed::Stage const& s=g_game.getLoopHistory();std::string rows;
  for(size_t i=0;i<s.pairs.size();i++)
  { Seed::Pair const& p=s.pairs[i];int const* v=p.aiValue;
    if(directOnly&&v[Seed::PAIR_WARS_DIRECT]==0) continue;
    if(!rows.empty()) rows+=directOnly?" ":";";
    rows+=s.leaders.at(p.iLeader).szLeaderKey+">"+s.leaders.at(p.iOther).szLeaderKey+":"+num(v[Seed::PAIR_WARS_DIRECT]);
    if(!directOnly) rows+=":"+num(v[Seed::PAIR_VOTE_SUM])+"/"+num(v[Seed::PAIR_VOTE_COUNT])+":"+num(v[Seed::PAIR_DECLARER_UTILITY_SUM])+":"+num(v[Seed::PAIR_TARGET_BASE_SUM]); }
  return rows; }
// The end of CvGame::write/read. A version 29 section ends after the image.
static Bytes historySection()
{ FDataStreamBase out;DB.saveImage(&out);g_game.writeLoopHistory(&out);out.Write(SENTINEL);return out.bytes(); }
static void consumeHistory(Bytes const& bytes,unsigned flag,bool expectImage)
{ int const lookups=g_iPathLookups;FDataStreamBase in(bytes);
  assert(DB.loadImage(&in)==expectImage);g_game.readLoopHistory(&in,flag);
  int next=0;in.Read(&next);assert(next==SENTINEL&&in.left()==0&&in.m_iOverruns==0);
  assert(g_iPathLookups==lookups&&DB.isValid()==expectImage&&(!expectImage||seedRows()==NO_SEED)); }
static void restoreHistory(Bytes const& bytes,unsigned flag=30)
{ newGame();consumeHistory(bytes,flag,true); }
// The current game and the history are separate sections. Damage to one must
// leave the other usable and preserve the stream position, without a new read
// from the archive. Start with an actual seeded single-player game.
static void historyIsolation()
{ (void)seededGame(82);(void)shown(false);
  std::string const rows=historyRows();Bytes const image=imageOf(raw()),saved=historySection();
  size_t const lengthAt=16+image.size(),start=lengthAt+4;
  assert(saved.size()==start+getAt(saved,lengthAt)+4&&saved.substr(start,4)=="CvSH"&&g_game.getLoopHistoryState()=="SEEDED");
  int const lookups=g_iPathLookups;
  // A savegame from before the SQLite image has neither section.
  { Bytes after;put(after,SENTINEL);FDataStreamBase in(after);g_game.readLoopHistory(&in,28);
    assert(in.position()==0&&in.m_iOverruns==0&&historyRows()==NO_SEED&&g_game.getLoopHistory().leaders.empty()); }
  // A single changed byte, an invalid key with a recomputed checksum, and
  // a future section one byte larger than the current reader allows.
  for(int i=0;i<3;i++)
  { Bytes bad=saved;
    if(i==0) bad[start+9]^=1;
    if(i==1)
    { size_t const key=bad.find("LEADER_A",start);assert(key!=Bytes::npos);bad[key]='\0';
      unsigned const hash=fnv(bad.substr(start,bad.size()-start-8));std::memcpy(&bad[bad.size()-8],&hash,4); }
    if(i==2)
    { unsigned const n=12*1024*1024+1;bad.resize(lengthAt);put(bad,n);bad.append(n,'x');put(bad,SENTINEL); }
    restoreHistory(bad);
    assert(historyRows()==seedText(Seed::Stage(),"REFUSED")&&imageOf(raw())==image&&logged("seed: refused saved history"));(void)shown(true); }
  // An empty history is valid, and loading it over a seeded game clears every row.
  restoreHistory(saved);
  { Bytes empty=saved.substr(0,lengthAt);put(empty,0);put(empty,SENTINEL);
    consumeHistory(empty,30,true);
    assert(historyRows()==NO_SEED&&g_game.getLoopHistory().leaders.empty()&&historySection()==empty);(void)shown(false); }
  // The seed survives damage to the SQLite image and another save without that image.
  { Bytes bad=saved;bad[4]^=1;newGame();consumeHistory(bad,30,false);
    assert(historyRows()==rows&&logged("refused: hash"));(void)shown(true);
    Bytes const without=historySection();assert(getAt(without,0)==0&&without.substr(4)==saved.substr(lengthAt));
    newGame();consumeHistory(without,30,false);assert(historyRows()==rows);(void)shown(false); }
  // A failed query is not proof of invalid history. Deny only the read,
  // then check the rows are still available for a successful migration.
  { restoreHistory(saved);assert(SQLSeedData().publish(g_game.getLoopHistory()));
    Bytes const old=sectionNow();newGame();FDataStreamBase in(old);
    assert(DB.loadImage(&in));(void)shown(false);
    struct Block { static int read(void*,int op,const char* table,const char*,const char*,const char*)
    { return op==SQLITE_READ && table!=NULL && std::string(table)=="SeedPair" ? SQLITE_DENY : SQLITE_OK; } };
    assert(sqlite3_set_authorizer(raw(),&Block::read,NULL)==SQLITE_OK);
    g_game.readLoopHistory(&in,29);
    assert(sqlite3_set_authorizer(raw(),NULL,NULL)==SQLITE_OK);
    assert(historyRows()==NO_SEED&&seedRows()!=NO_SEED&&logged("seed: legacy history read failed"));(void)shown(true);
    g_game.readLoopHistory(&in,29);
    assert(historyRows()==rows&&seedRows()==NO_SEED&&SQLGameData().isRegistered()); }
  // Reject a malformed final legacy row, even after reading valid leaders,
  // pairs, victories and labels. The current game still loads.
  { restoreHistory(saved);Seed::Stage const& s=g_game.getLoopHistory();
    assert(!s.endings.empty()&&SQLSeedData().publish(s)&&DB.exec("UPDATE SeedEnding SET iGames = 2147483648;"));
    Bytes const damaged=sectionNow();restoreHistory(damaged,29);
    assert(historyRows()==seedText(Seed::Stage(),"REFUSED")&&SQLGameData().isRegistered()&&logged("seed: refused legacy history"));(void)shown(true); }
  // The EXE can select multiplayer after a SP load. Neither an AI query nor
  // a new save may expose history in such a session.
  gameType(GAME_SP_LOAD);restoreHistory(saved);assert(historyRows()==rows);
  gameType(GAME_MP_LOAD);assert(historyRows()==NO_SEED&&g_game.getLoopHistory().leaders.empty());
  Bytes const mp=historySection();assert(mp.size()==12&&getAt(mp,0)==0&&getAt(mp,4)==0&&getAt(mp,8)==SENTINEL);
  // A load already known to be unsupported consumes the bytes and discards them.
  gameType(GAME_PBEM_LOAD);assert(!DB.reset());consumeHistory(saved,30,false);
  gameType(GAME_SP_NEW);assert(historyRows()==NO_SEED&&g_game.getLoopHistory().leaders.empty()&&g_iPathLookups==lookups);
  while(DB.isStatusPending()) g_game.showDatabaseStatus();
  std::cout<<"independent history and current-game sections, invalid history and unsupported modes: passed\n"; }
static void seedAtSetup()
{ gameType(GAME_SP_NEW);defaultSettings();undefine("SQL_ARCHIVE_SEED_GAMES");undefine("SQL_ARCHIVE_SEED_MIN_TURNS");undefine("SQL_ARCHIVE_SEED_SCOPE");testDatabasePath=ARCHIVE;
  const char* const NONE=":1:10:10:0:0:0:0:0:0:0";
  // No file: the game says so, in the log only, and the screen has the registration. No folder is made for the question.
  { noArchive();int const lookups=g_iPathLookups,folders=g_iPathFolders;
    assert(seededGame(0)=="seed: none (no archive file)|game registered"&&seedInfo()==std::string("NO_FILE")+NONE&&g_iPathLookups==lookups+1&&g_iPathFolders==folders&&!isFile(ARCHIVE));
    assert(has(shown(false),"SQLite: game registered (labels: XML). Database on: schema ")&&historyRows().find("labels \nleaders \npairs \nvictories \nendings \ninfo NO_FILE")==0); }
  // A game is played and archived: the person in slot 0 declares war on slot 1; the AI in slot 1 declares a war that it
  // has weighed on slot 4, which wins by conquest on turn 210.
  { undefine("SQL_ARCHIVE_WRITE");(void)seededGame(1);g_game.m_iTurn=40;declare(0,1);
    g_game.m_iTurn=90;g_game.recordWar(P(1),P(4),1,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,37,-12,P(4),30,-20,g_game.personalityOnRecord(P(1)),g_game.personalityOnRecord(P(4)));
    Facts const conquest={ true,"VICTORY_CONQUEST",4,1,false,false,false,"" };
    g_game.m_iTurn=210;finishGame(conquest);assert(has(lastLog(),"; archived (game 1 of the file, record hash ")); }
  Bytes const archive=bytesOf(ARCHIVE);
  // The next game finds it. One line says what the seed is made of; the registration's line follows, and the screen shows both.
  { int const lookups=g_iPathLookups,folders=g_iPathFolders;std::string const said=seededGame(2);
    if(said!="seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history)|game registered") { std::cerr<<said<<"\n"<<historyRows()<<"\n";assert(false); }
    assert(g_iPathLookups==lookups+1&&g_iPathFolders==folders&&bytesOf(ARCHIVE)==archive&&!isFile((std::string(ARCHIVE)+"-journal").c_str()));
    std::string const id=SQLGameData().queryGameID().c_str();
    assert(shown(false)=="SQLite: game registered (labels: XML); seed: 1 games, 4 leaders, 4 pairs. Database on: schema "+ver()+", game "+id+", 4 participants, "+num(DB.getNumCommandsExecuted())+" commands."+nowSaid());
    assert(silent()&&seedInfo()=="SEEDED:1:10:10:1:1:1:0:0:0:0");
    // Who the rows are about: the person, and three that the AI played (one of them a person's own civ under AI Auto Play)
    Seed::Stage const& s=g_game.getLoopHistory();assert(s.leaders.size()==4&&s.pairs.size()==4);
    const char* const leaders[]={"LEADER_A","LEADER_B","LEADER_D","LEADER_E"};
    for(size_t i=0;i<4;i++)
    { Seed::Leader const& l=s.leaders[i];assert(l.szLeaderKey==leaders[i]&&l.iPlayed==(i==0?Seed::PLAYED_PLAYER:Seed::PLAYED_AI));
      assert(l.aiValue[Seed::LEADER_APPEARANCES]==1&&l.aiValue[Seed::LEADER_WINS]==(i==3?1:0));
      assert(l.aiValue[Seed::LEADER_TURNS_PLAYER]==(i==0?205:0)&&l.aiValue[Seed::LEADER_TURNS_AI]==(i==0?0:205)); }
    // Only the AI's declaration carries a vote. Preserve both directions, utility and target base.
    assert(rememberedWars(false)=="LEADER_A>LEADER_B:1:0/0:0:0;LEADER_B>LEADER_A:0:0/0:0:0;LEADER_B>LEADER_E:1:30/1:37:-20;LEADER_E>LEADER_B:0:0/0:0:0");
    assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
    // For the driver, which reads the same file by the rules as it has them: the game's ID, its rows, and the file
    writeFile("seeded.txt",id+"\n"+historyRows()+"\n");writeFile("seeded.sqlite",archive);
    // Asked again (it is not): nothing. Saved and loaded: the seed is the savegame's, and nobody looks for the file.
    std::string const rows=historyRows();
    { Untouched again;g_game.registerInDatabase();CvString const news=g_game.seedFromArchive();assert(again.still()&&news.empty()&&g_iPathLookups==lookups+1); }
    { Bytes const image=imageOf(raw());int const commands=DB.getNumCommandsExecuted();unsigned const digest=DB.getCommandDigest();
      Bytes const save=historySection();assert(historySection()==save&&save.size()>sectionNow().size());
      noArchive();restoreHistory(save);size_t const lines=gDLL->m_log.size();g_game.completeDatabase();g_game.registerInDatabase();g_game.archiveIfEnded();
      assert(imageOf(raw())==image&&DB.getNumCommandsExecuted()==commands&&DB.getCommandDigest()==digest&&historyRows()==rows&&gDLL->m_log.size()==lines&&g_iPathLookups==lookups+1&&!isFile(ARCHIVE));
      assert(historySection()==save);(void)shown(false);writeFile(ARCHIVE,archive); } }
  // Older saves may have either full detail or credited wins only. Both migrate
  // once, keep the original command record, and can be re-saved without SQL rows.
  for(int wins=0;wins<2;wins++)
  { (void)seededGame(80+wins);(void)shown(false);
    Seed::Stage old=g_game.getLoopHistory();old.kCounts.iScope=Seed::SCOPE_ALL;old.bWinsOnly=wins!=0;
    if(wins)
    { assert(old.victories.size()==1);old.victories[0].iGamesEnabled=old.victories[0].iGamesRetired=-1; }
    std::string const expected=seedText(old,wins?"WINS_ONLY":"SEEDED");
    assert(SQLSeedData().publish(old)&&seedRows()==expected);
    int const commands=DB.getNumCommandsExecuted();unsigned const digest=DB.getCommandDigest();
    Bytes const legacy=sectionNow();noArchive();restoreHistory(legacy,29);
    assert(historyRows()==expected&&scopeText()=="ALL:0"&&DB.getNumCommandsExecuted()==commands&&DB.getCommandDigest()==digest);
    Bytes const upgraded=historySection();restoreHistory(upgraded);
    assert(historyRows()==expected&&scopeText()=="ALL:0"&&historySection()==upgraded);
    (void)shown(false);writeFile(ARCHIVE,archive); }
  historyIsolation();
  // A savegame from before the seed (schema version 3): its game has no seed and asks for none.
  { int const lookups=g_iPathLookups;oldPlayers();restoreHistory(section(imageOfVersion(3),5,7u),29);g_game.completeDatabase();g_game.registerInDatabase();
    assert(DB.isValid()&&historyRows()==NO_SEED&&!SQLSeedData().isRecorded()&&g_iPathLookups==lookups&&bytesOf(ARCHIVE)==archive);(void)shown(false,true); }
  // Regenerate Map: another game, which asks anew.
  { (void)seededGame(3);assert(seedInfo()=="SEEDED:1:10:10:1:1:1:0:0:0:0");std::string const rows=historyRows();int const lookups=g_iPathLookups;bool const ok=DB.reset();assert(ok&&seedRows()==NO_SEED);(void)ok;(void)shown(false);
    g_clock.dwLowDateTime=3033u;g_game.registerInDatabase();assert(historyRows()==rows&&seedRows()==NO_SEED&&g_iPathLookups==lookups+1);(void)shown(false); }
  // The two entries of the XML. How many games: 0 is "no seed", and then nothing asks for the path; -1 and less: every
  // game; no more than 1000; an entry that is not a number counts as a missing one. Up to how many turns a game is
  // passed over: the archived game lasted 205.
  { int const lookups=g_iPathLookups;defineInt("SQL_ARCHIVE_SEED_GAMES",0);
    assert(seededGame(4)=="seed: off|game registered"&&seedInfo()=="OFF:1:0:10:0:0:0:0:0:0:0"&&g_iPathLookups==lookups&&has(shown(false),"SQLite: game registered (labels: XML). Database on: schema ")); }
  { struct Asked { int games,asked; };Asked const numbers[]={{-1,-1},{-7,-1},{1,1},{1000,1000},{1001,1000},{2147483647,1000}};
    for(int i=0;i<6;i++)
    { defineInt("SQL_ARCHIVE_SEED_GAMES",numbers[i].games);assert(seededGame(10+i)=="seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history)|game registered");
      assert(seedInfo()=="SEEDED:1:"+num(numbers[i].asked)+":10:1:1:1:0:0:0:0");(void)shown(false); }
    defineText("SQL_ARCHIVE_SEED_GAMES","12");(void)seededGame(16);assert(seedInfo()=="SEEDED:1:10:10:1:1:1:0:0:0:0");(void)shown(false);undefine("SQL_ARCHIVE_SEED_GAMES"); }
  { defineInt("SQL_ARCHIVE_SEED_MIN_TURNS",205);
    assert(seededGame(20)=="seed: none (1 seen, 0 in the victory history, 1 short)|game registered"&&seedInfo()=="EMPTY:1:10:205:1:0:0:0:1:0:0"&&historyRows().find("labels \nleaders \npairs \nvictories \nendings \ninfo EMPTY")==0);
    assert(has(shown(false),"SQLite: game registered (labels: XML). Database on: schema "));
    defineInt("SQL_ARCHIVE_SEED_MIN_TURNS",204);(void)seededGame(21);assert(seedInfo()=="SEEDED:1:10:204:1:1:1:0:0:0:0");(void)shown(false);
    defineInt("SQL_ARCHIVE_SEED_MIN_TURNS",-3);(void)seededGame(22);assert(seedInfo()=="SEEDED:1:10:0:1:1:1:0:0:0:0");(void)shown(false);
    defineText("SQL_ARCHIVE_SEED_MIN_TURNS","none");(void)seededGame(23);assert(seedInfo()=="SEEDED:1:10:10:1:1:1:0:0:0:0");(void)shown(false);undefine("SQL_ARCHIVE_SEED_MIN_TURNS"); }
  // Another mod's games are not this game's past
  { defineInt("SAVE_VERSION",77);assert(seededGame(30)=="seed: none (0 seen, 0 in the victory history)|game registered"&&seedInfo()=="EMPTY:1:10:10:0:0:0:0:0:0:0");(void)shown(false);undefine("SAVE_VERSION"); }
  // An installation that writes no archive reads the file all the same, without a write to it
  { defineInt("SQL_ARCHIVE_WRITE",0);(void)seededGame(31);assert(seedInfo()=="SEEDED:1:10:10:1:1:1:0:0:0:0"&&bytesOf(ARCHIVE)==archive);(void)shown(false);undefine("SQL_ARCHIVE_WRITE"); }
  // A game of the file that is not as it was archived is left out, and the line says so
  { sqlite3* db=NULL;int rc=sqlite3_open_v2(ARCHIVE,&db,SQLITE_OPEN_READWRITE,NULL);assert(rc==SQLITE_OK);
    rc=sqlite3_exec(db,"UPDATE Participant SET iScore = iScore + 1 WHERE iParticipantID = 0;",NULL,NULL,NULL);assert(rc==SQLITE_OK&&sqlite3_changes(db)==1);rc=sqlite3_close(db);assert(rc==SQLITE_OK);
    assert(seededGame(32)=="seed: none (1 seen, 0 in the victory history, 1 changed)|game registered"&&seedInfo()=="EMPTY:1:10:10:1:0:0:1:0:0:0");(void)shown(false);writeFile(ARCHIVE,archive); }
  // A file that cannot be used: the game has no seed and says why, as a problem, which the news of the registration
  // does not take off the screen. The game is registered and records as ever.
  { writeFile(ARCHIVE,std::string(3000,'x'));int const asserts=g_iFailedAsserts;
    assert(seededGame(40)=="seed: left out: not SQLite|game registered"&&seedInfo()==std::string("REFUSED")+NONE&&g_iFailedAsserts==asserts&&DB.isValid()&&SQLGameData().isRegistered());
    assert(has(shown(true),"SQLite: seed: left out: not SQLite. Database on: schema ")&&silent()&&bytesOf(ARCHIVE)==std::string(3000,'x'));
    declare(0,1);assert(text("SELECT count(*) FROM War;")=="1");
    // (no path at all; and a folder of the file's name, with SQLite's code in the line)
    testDatabasePath="";assert(seededGame(41)=="seed: left out: no path|game registered"&&seedInfo()==std::string("REFUSED")+NONE);(void)shown(true);
    noArchive();assert(mkdir("seed-folder.sqlite",0700)==0);testDatabasePath="seed-folder.sqlite";
    assert(seededGame(42)=="seed: left out: open failed|game registered"&&has(gDLL->m_log[gDLL->m_log.size()-2],", SQLite error 14\n")&&has(lastLog(),", SQLite error 0\n"));
    assert(has(shown(true),"SQLite: seed: left out: open failed. Database on: schema ")&&rmdir("seed-folder.sqlite")==0);testDatabasePath=ARCHIVE;writeFile(ARCHIVE,archive); }
  // XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
  // The window of a seed is of the game's own labels. The archived game has none: a game with a label gets the leader
  // rows (for the victory rows, which are of every game) and nothing of that game in them; a game without labels gets
  // it, as above. SQL_ARCHIVE_SEED_SCOPE widens that: to the series, or to every game. Any other text is the usual scope.
  {
    const char* const NOTHING="seed: 0 games, 4 leaders, 0 pairs (1 seen, 1 in the victory history, 1 under other labels)|game registered";
    defineText("SQL_ARCHIVE_SERIES","League");
    { std::string const said=seededGame(60);if(said!=NOTHING) { std::cerr<<said<<"\n";assert(false); }
      Seed::Stage const& s=g_game.getLoopHistory();
      assert(seedInfo()=="SEEDED:1:10:10:1:1:0:0:0:0:0"&&scopeText()=="SEASON:1"&&s.leaders.size()==4&&s.victories.size()==1);
      for(size_t i=0;i<s.leaders.size();i++) assert(s.leaders[i].aiValue[Seed::LEADER_APPEARANCES]==0);
      assert(s.pairs.empty()&&s.endings.empty()&&has(shown(false),"SQLite: game registered (labels: XML); seed: 0 games, 4 leaders, 0 pairs. Database on: schema ")); }
    defineText("SQL_ARCHIVE_SEASON","Season 1");assert(seededGame(61)==NOTHING&&scopeText()=="SEASON:1");(void)shown(false);
    undefine("SQL_ARCHIVE_SERIES");assert(seededGame(62)==NOTHING);(void)shown(false);                       // (a season without a series is a label too)
    defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");                                                             // (no series: the games without a series)
    assert(seededGame(63)=="seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history, scope SERIES)|game registered"&&scopeText()=="SERIES:0");(void)shown(false);
    defineText("SQL_ARCHIVE_SERIES","League");
    assert(seededGame(64)=="seed: 0 games, 4 leaders, 0 pairs (1 seen, 1 in the victory history, 1 under other labels, scope SERIES)|game registered"&&scopeText()=="SERIES:1");(void)shown(false);
    defineText("SQL_ARCHIVE_SEED_SCOPE","ALL");
    assert(seededGame(65)=="seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history, scope ALL)|game registered"&&scopeText()=="ALL:0"&&seedInfo()=="SEEDED:1:10:10:1:1:1:0:0:0:0");(void)shown(false);
    const char* const others[]={"season","SEASONS","all","",NULL};
    for(int i=0;i<5;i++)
    { if(others[i]==NULL) defineInt("SQL_ARCHIVE_SEED_SCOPE",2); else defineText("SQL_ARCHIVE_SEED_SCOPE",others[i]);
      assert(seededGame(66+i)==NOTHING&&scopeText()=="SEASON:1");(void)shown(false); }
    undefine("SQL_ARCHIVE_SEED_SCOPE");
    // The scope is asked also where no seed is: the row says what was asked
    defineInt("SQL_ARCHIVE_SEED_GAMES",0);defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");assert(seededGame(71)=="seed: off|game registered"&&scopeText()=="SERIES:0");(void)shown(false);
    undefine("SQL_ARCHIVE_SEED_GAMES");undefine("SQL_ARCHIVE_SEED_SCOPE");
    // A game with these labels is played and archived: the next game of the season has it, and not the one without labels.
    // A game of the next season has neither; one of the series has the first; a game without labels has only the other.
    { undefine("SQL_ARCHIVE_WRITE");defineText("SQL_ARCHIVE_SERIES","League");defineText("SQL_ARCHIVE_SEASON","Season 1");(void)seededGame(72);(void)shown(false);
      g_game.m_iTurn=60;declare(1,4);Facts const conquest={ true,"VICTORY_CONQUEST",1,1,false,false,false,"" };g_game.m_iTurn=120;finishGame(conquest);
      assert(has(lastLog(),"; archived (game 2 of the file, record hash ")&&archived("SELECT ifnull(szSeries, '-') || '/' || ifnull(szSeason, '-') FROM Game ORDER BY iArchiveID;")=="-/-;League/Season 1");(void)shown(false);
      assert(seededGame(73)=="seed: 1 games, 4 leaders, 2 pairs (2 seen, 2 in the victory history, 1 under other labels)|game registered"&&rememberedWars(true)=="LEADER_B>LEADER_E:1"&&scopeText()=="SEASON:1");(void)shown(false);
      Seed::Stage const& s=g_game.getLoopHistory();assert(s.labels.size()==2&&s.victories.size()==2);
      assert(s.labels[0].szSeries.empty()&&s.labels[0].szSeason.empty()&&s.labels[1].szSeries=="League"&&s.labels[1].szSeason=="Season 1");
      int wins[2]={0,0};
      for(size_t i=0;i<s.victories.size();i++)
      { Seed::Victory const& v=s.victories[i];assert(v.iLabel==0||v.iLabel==1);wins[v.iLabel]+=v.iWins+v.iWinsUnverified; }
      assert(wins[0]==1&&wins[1]==1);
      { std::string const rows=historyRows();Bytes const save=historySection();
        restoreHistory(save);assert(historyRows()==rows&&scopeText()=="SEASON:1");(void)shown(false); }
      defineText("SQL_ARCHIVE_SEASON","Season 2");
      assert(seededGame(74)=="seed: 0 games, 4 leaders, 0 pairs (2 seen, 2 in the victory history, 2 under other labels)|game registered");(void)shown(false);
      defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");
      assert(seededGame(75)=="seed: 1 games, 4 leaders, 2 pairs (2 seen, 2 in the victory history, 1 under other labels, scope SERIES)|game registered"&&rememberedWars(true)=="LEADER_B>LEADER_E:1");(void)shown(false);
      undefine("SQL_ARCHIVE_SEED_SCOPE");undefine("SQL_ARCHIVE_SERIES");undefine("SQL_ARCHIVE_SEASON");
      assert(seededGame(76)=="seed: 1 games, 4 leaders, 4 pairs (2 seen, 2 in the victory history, 1 under other labels)|game registered"&&rememberedWars(true)=="LEADER_A>LEADER_B:1 LEADER_B>LEADER_E:1");(void)shown(false);
      writeFile(ARCHIVE,archive); } }
  // XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
  // Even a pair of triggers rejecting SQL history writes cannot affect registration.
  { int const asserts=g_iFailedAsserts;
    std::string const said=seededGame(50,"CREATE TRIGGER NoPairs BEFORE INSERT ON SeedPair BEGIN SELECT RAISE(ABORT, 'refused'); END;"
      "CREATE TRIGGER NoInfo BEFORE INSERT ON SeedInfo BEGIN SELECT RAISE(ABORT, 'refused'); END;");
    assert(said=="seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history)|game registered");
    assert(seedInfo()=="SEEDED:1:10:10:1:1:1:0:0:0:0"&&g_iFailedAsserts==asserts&&DB.isValid()&&seedRows()==NO_SEED&&sqlite3_get_autocommit(raw())!=0);
    assert(has(shown(false),"SQLite: game registered (labels: XML); seed: 1 games, 4 leaders, 4 pairs.")); }
  noArchive();defineInt("SQL_ARCHIVE_WRITE",0);testDatabasePath=":memory:";
  std::cout<<"the seed when a game is set up: no file, a file with a game (the line, the screen, the rows; asked once; saved and loaded; an older savegame; Regenerate Map), the two XML entries, another mod, "
    "a changed game, the scope by the game's own labels, a file that cannot be used, no SQL seed writes: passed\n"; }
// XANA: 12-23-2026 The seed of a new game (Claude)

// XANA: 12-23-2026 The debug copy of the game's database (Claude)
// CvGame::exportDebugCopy and CvDatabaseManager::exportDebugCopy: the game's database as a file for a database browser.
static const char* const DEBUG_COPY="CvGameDebug.sqlite";   // (beside the archive file, which the tests have in their own folder)
static void noDebugCopy() { std::remove(DEBUG_COPY);std::remove((std::string(DEBUG_COPY)+"-journal").c_str()); }
// Everything that a database holds, as text: its version, every object of its schema with its statement, and every
// row of every current-game table with the type of each cell. Check the extra
// Seed rows of the debug file separately against the in-memory structs.
static std::string everything(sqlite3* db)
{ std::string out;std::vector<std::string> tables;sqlite3_stmt* s=NULL;
  int rc=sqlite3_prepare_v2(db,"SELECT type, name, ifnull(sql, '-') FROM sqlite_schema ORDER BY name;",-1,&s,NULL);assert(rc==SQLITE_OK);
  while((rc=sqlite3_step(s))==SQLITE_ROW)
  { std::string const type=reinterpret_cast<const char*>(sqlite3_column_text(s,0)),name=reinterpret_cast<const char*>(sqlite3_column_text(s,1));
    out+=type+" "+name+": "+reinterpret_cast<const char*>(sqlite3_column_text(s,2))+"\n";if(type=="table") tables.push_back(name); }
  assert(rc==SQLITE_DONE);sqlite3_finalize(s);assert(tables.size()>=20);
  for(size_t t=0;t<tables.size();t++)
  { if(db!=raw()&&tables[t].compare(0,4,"Seed")==0) { out+=tables[t]+":\n";continue; }
    rc=sqlite3_prepare_v2(db,("SELECT * FROM \""+tables[t]+"\";").c_str(),-1,&s,NULL);assert(rc==SQLITE_OK);out+=tables[t]+":";
    while((rc=sqlite3_step(s))==SQLITE_ROW)
    { for(int c=0;c<sqlite3_column_count(s);c++) { const unsigned char* const v=sqlite3_column_text(s,c);out+=num(sqlite3_column_type(s,c))+"="+(v==NULL?"":reinterpret_cast<const char*>(v))+"|"; }
      out+=";"; }
    assert(rc==SQLITE_DONE);sqlite3_finalize(s);out+="\n"; }
  std::string version;bool const ok=textOf(db,"PRAGMA user_version;",version);assert(ok);(void)ok;
  return out+"version "+version; }
// What the file holds, read by a connection of the test: it is sound and has the copy's mark. Empty if there is no file.
static std::string copied()
{ if(!isFile(DEBUG_COPY)) return "";
  sqlite3* db=NULL;int rc=sqlite3_open_v2(DEBUG_COPY,&db,SQLITE_OPEN_READONLY,NULL);assert(rc==SQLITE_OK);
  std::string mark,sound;bool ok=textOf(db,"PRAGMA application_id;",mark)&&textOf(db,"PRAGMA integrity_check;",sound);assert(ok&&mark=="1131824964"&&sound=="ok");(void)ok;   // ("CvGD"; the archive file's is 1131824961, "CvGA")
  assert(textAt(db,"PRAGMA foreign_key_check;").empty()&&seedRows(db)==historyRows()&&seedRows()==NO_SEED);
  assert(textAt(db,"SELECT szScopeKey || ':' || iGamesOutside FROM SeedInfo WHERE iSingleton = 1;")==scopeText());
  std::string const all=everything(db);rc=sqlite3_close(db);assert(rc==SQLITE_OK);
  assert(!isFile((std::string(DEBUG_COPY)+"-journal").c_str()));return all; }
// The copy is asked for by hand; the last line of the log is its line. Nothing of the game has changed.
static std::string exportNow()
{ Bytes const image=DB.isValid()?imageOf(raw()):Bytes();int const commands=DB.getNumCommandsExecuted(),asserts=g_iFailedAsserts;unsigned const digest=DB.getCommandDigest();size_t const lines=gDLL->m_log.size();
  g_game.exportDebugCopy();
  assert((DB.isValid()?imageOf(raw()):Bytes())==image&&DB.getNumCommandsExecuted()==commands&&DB.getCommandDigest()==digest&&g_iFailedAsserts==asserts&&gDLL->m_log.size()<=lines+1);
  if(gDLL->m_log.size()==lines) return "";
  return lastLog().substr(12,lastLog().find(": thread ")-12); }
static void debugCopy()
{ gameType(GAME_SP_NEW);defaultSettings();testDatabasePath=ARCHIVE;noArchive();noDebugCopy();defineInt("SQL_ARCHIVE_WRITE",0);undefine("SQL_DEBUG_EXPORT");
  Facts const conquest={ true,"VICTORY_CONQUEST",4,1,false,false,false,"" };
  // The switch is off (no entry, or 0): no file, no folder and no line, whatever happens to the game.
  for(int k=0;k<2;k++)
  { if(k==1) defineInt("SQL_DEBUG_EXPORT",0);
    int const lookups=g_iPathLookups,folders=g_iPathFolders;assert(seededGame(60+k)=="seed: none (no archive file)|game registered");(void)shown(false);
    assert(exportNow().empty());size_t const lines=gDLL->m_log.size();g_game.m_iTurn=210;finishGame(conquest);assert(gDLL->m_log.size()==lines+2&&has(lastLog(),"; not archived: SQL_ARCHIVE_WRITE is 0"));
    Bytes const save=historySection();restoreHistory(save);g_game.completeDatabase();assert(exportNow().empty());
    assert(g_iPathLookups==lookups+1&&g_iPathFolders==folders&&!isFile(DEBUG_COPY)); }   // (the one lookup: the seed's)
  // On: a game that has been set up is in the file, with its seed's row, and one line says so after the registration's.
  // The folder is made for it.
  defineInt("SQL_DEBUG_EXPORT",1);
  { int const lookups=g_iPathLookups,folders=g_iPathFolders;
    assert(seededGame(62)=="seed: none (no archive file)|game registered|debug copy written"&&g_iPathLookups==lookups+2&&g_iPathFolders==folders+1);
    assert(has(shown(false),"SQLite: game registered (labels: XML). Database on: schema ")&&silent());
    std::string const now=everything(raw());assert(copied()==now&&g_game.getLoopHistoryState()=="NO_FILE"&&has(now,("\nversion "+ver()).c_str()));
    assert(bytesOf(DEBUG_COPY).size()==imageOf(raw()).size());
    // The game goes on: the file is the copy of that moment, until the next one. The ending is one.
    g_game.m_iTurn=40;declare(0,1);assert(copied()==now&&everything(raw())!=now);
    size_t const lines=gDLL->m_log.size();g_game.m_iTurn=210;finishGame(conquest);
    assert(gDLL->m_log.size()==lines+3&&logged("debug copy written: thread 1")&&has(gDLL->m_log[lines+1],"; not archived: SQL_ARCHIVE_WRITE is 0")&&g_iPathFolders==folders+2);
    assert(copied()==everything(raw())&&has(copied(),"GameEnd:")&&has(copied(),"|3=VICTORY_CONQUEST|")&&silent());   // (three lines for the log, none for the screen)
    // A savegame that has been read: the copy is of the loaded game.
    Bytes const save=historySection();std::string const ended=everything(raw());
    (void)seededGame(63);assert(copied()!=ended&&copied()==everything(raw()));(void)shown(false);            // (another game's setup has replaced the copy)
    restoreHistory(save);g_game.completeDatabase();assert(exportNow()=="debug copy written"&&copied()==ended&&everything(raw())==ended);(void)shown(false); }
  // A real history is materialized only on the copy. Removing the archive
  // before a reload must not prevent an identical export.
  { Bytes const archive=readFile("seeded.sqlite");writeFile(ARCHIVE,archive);
    assert(seededGame(65)=="seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history)|game registered|debug copy written");(void)shown(false);
    std::string const rows=historyRows(),current=everything(raw());
    assert(g_game.getLoopHistoryState()=="SEEDED"&&copied()==current&&bytesOf(ARCHIVE)==archive);
    Bytes const save=historySection();noArchive();restoreHistory(save);
    assert(exportNow()=="debug copy written"&&historyRows()==rows&&copied()==current&&!isFile(ARCHIVE));(void)shown(false); }
  // Another program has the file open. In the middle of a read, or holding it for itself: the copy is not written, the
  // game says so as a problem, and the file is as it was. Once the other lets go, the next copy is written.
  { (void)seededGame(64);(void)shown(false);declare(0,1);Bytes const file=bytesOf(DEBUG_COPY);std::string const before=copied();
    const char* const holds[]={"BEGIN; SELECT count(*) FROM Game;","BEGIN EXCLUSIVE;"};
    for(int k=0;k<2;k++)
    { sqlite3* other=NULL;int rc=sqlite3_open_v2(DEBUG_COPY,&other,SQLITE_OPEN_READWRITE,NULL);assert(rc==SQLITE_OK);rc=sqlite3_exec(other,holds[k],NULL,NULL,NULL);assert(rc==SQLITE_OK);
      assert(exportNow()=="debug copy NOT written: file busy"&&has(lastLog(),", SQLite error 5\n")&&bytesOf(DEBUG_COPY)==file);
      assert(has(shown(true),"SQLite: debug copy NOT written: file busy. Database on: schema "));
      rc=sqlite3_exec(other,"ROLLBACK;",NULL,NULL,NULL);assert(rc==SQLITE_OK);rc=sqlite3_close(other);assert(rc==SQLITE_OK);assert(copied()==before); }
    assert(exportNow()=="debug copy written"&&copied()==everything(raw())&&copied()!=before); }
  // A file of that name that is not a copy of ours is left alone: another database, a text, the archive's own file.
  { std::string const now=everything(raw());sqlite3* other=NULL;noDebugCopy();
    int rc=sqlite3_open_v2(DEBUG_COPY,&other,SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE,NULL);assert(rc==SQLITE_OK);
    rc=sqlite3_exec(other,"CREATE TABLE Mine (x); INSERT INTO Mine VALUES ('kept');",NULL,NULL,NULL);assert(rc==SQLITE_OK);rc=sqlite3_close(other);assert(rc==SQLITE_OK);
    Bytes const mine=bytesOf(DEBUG_COPY);assert(exportNow()=="debug copy NOT written: not ours"&&bytesOf(DEBUG_COPY)==mine&&has(lastLog(),", SQLite error 0\n"));(void)shown(true);
    writeFile(DEBUG_COPY,std::string(2000,'t'));assert(exportNow()=="debug copy NOT written: not SQLite"&&bytesOf(DEBUG_COPY)==std::string(2000,'t'));(void)shown(true);
    // (the image itself, as a savegame has it, is no copy either: it lacks the mark)
    writeFile(DEBUG_COPY,imageOf(raw()));assert(exportNow()=="debug copy NOT written: not ours");(void)shown(true);
    // An empty file is a new one
    writeFile(DEBUG_COPY,"");assert(exportNow()=="debug copy written"&&copied()==now); }
  // No path; inside a transaction (the image is not whole then); without a database (nothing to copy, and no line)
  { Bytes const file=bytesOf(DEBUG_COPY);
    testDatabasePath="";assert(exportNow()=="debug copy NOT written: no path (test: no path)"&&bytesOf(DEBUG_COPY)==file);(void)shown(true);testDatabasePath=ARCHIVE;
    // (a transaction that has not read or written yet is none to SQLite, and the image is whole)
    { SQLiteTransaction held;assert(held.isValid());bool const ok=DB.exec("UPDATE Game SET iStartTurn = iStartTurn + 1;");assert(ok);(void)ok;
      assert(exportNow()=="debug copy NOT written: in transaction"&&bytesOf(DEBUG_COPY)==file);held.rollback(); }
    (void)shown(true);assert(DB.uninit());assert(exportNow().empty()&&bytesOf(DEBUG_COPY)==file);
    while(DB.isStatusPending()) g_game.showDatabaseStatus(); }   // (whatever the closing of the database has left for the screen)
  noDebugCopy();undefine("SQL_DEBUG_EXPORT");noArchive();testDatabasePath=":memory:";
  std::cout<<"the debug copy: off (no file, no folder, no line), on (after a game's setup, at its ending, after a load; everything that the game's database holds, and its mark), "
    "a file that another program holds, a file that is not a copy, no path, a transaction, no database: passed\n"; }
// XANA: 12-23-2026 The debug copy of the game's database (Claude)

// XANA: 01-01-2027 Game labels typed in the game (Claude)
// The store that holds labels typed in the game until a game takes them (SQLGameLabels, CvSQLStructs.cpp): what a
// box becomes, the three slots, the order in which a game takes from them, and the outcome that is remembered for
// the screen. The store by itself: it has no database, no line for the log and no XML define of its own. (What a
// game does with it: labelsAtSetup, below.)
typedef SQLGameLabels Labels;typedef SQLGameLabelValues Values;
// One box against its XML text. Whatever the box holds, its label is a text that a command takes as it is.
static std::string box(const wchar_t* typed,const char* xml)
{ CvString const label=Labels::normalize(typed,xml);std::string const s(label.c_str());
  assert(s.size()==label.size()&&s.size()<=static_cast<size_t>(MAX_SQLCOMMAND_TEXT_LENGTH)&&MAX_SQLCOMMAND_TEXT_LENGTH==127);
  assert(s==std::string(CvSQLCommand::asciiFromNarrow(label.c_str()).c_str()));
  for(size_t i=0;i<s.size();i++) assert(s[i]>=32&&s[i]<=126);
  return s; }
static std::string said(const Values& v) { std::ostringstream o;o<<v.szSeries.c_str()<<'|'<<v.szSeason.c_str()<<'|'<<v.szMatch.c_str()<<'|'<<v.iScope;return o.str(); }
static Values values(const char* series,const char* season,const char* match,int scope) { Values v;v.szSeries=series;v.szSeason=season;v.szMatch=match;v.iScope=scope;return v; }
// What a slot holds ("-": nothing), and what a game that is set up gets ("XML": nothing from the store). Each is
// asked with values of the caller's own, which must be as they were when the store has nothing to give.
static const char* const MARK="mark|mark|mark|77";
static std::string typedSlot() { Values v=values("mark","mark","mark",77);bool const waiting=Labels::getTyped(v);assert(waiting==Labels::isTypedWaiting());if(waiting) return said(v);assert(said(v)==MARK);return "-"; }
static std::string lastUsed() { Values v=values("mark","mark","mark",77);if(Labels::getLastUsed(v)) return said(v);assert(said(v)==MARK);return "-"; }
static std::string taken()
{ Values v=values("mark","mark","mark",77);Labels::SourceTypes const source=Labels::take(v);
  if(source==Labels::SOURCE_XML) { assert(said(v)==MARK);return "XML"; }
  assert(source==Labels::SOURCE_TYPED||source==Labels::SOURCE_KEPT);return (source==Labels::SOURCE_TYPED?"TYPED:":"KEPT:")+said(v); }
// The store as it is when the process starts (asking changes nothing)
static bool atStart() { return !Labels::isTypedWaiting()&&typedSlot()=="-"&&lastUsed()=="-"&&!Labels::isKeptArmed()&&Labels::getLastOutcome()==Labels::OUTCOME_NONE; }
static void gameLabels()
{
 gameType(GAME_SP_NEW);defaultSettings();newGame();assert(play(0,1));
 Untouched none;   // (a game with its row and three participants: nothing below writes to it, or a line to the log)
 assert(atStart()&&taken()=="XML"&&atStart());
 // The numbers of the two lists (another step hands them on): as they are written
 assert(Labels::SOURCE_XML==0&&Labels::SOURCE_TYPED==1&&Labels::SOURCE_KEPT==2);
 assert(Labels::OUTCOME_NONE==0&&Labels::OUTCOME_USED_TYPED==1&&Labels::OUTCOME_USED_KEPT==2&&Labels::OUTCOME_DISCARDED_NO_DATABASE==3&&
   Labels::OUTCOME_DISCARDED_NOT_RUNNING==4&&Labels::OUTCOME_DISCARDED_NOT_REGISTERED==5);
 // Values of their own: no label, and the scope of a game that names none
 { Values v;assert(v.szSeries.empty()&&v.szSeason.empty()&&v.szMatch.empty()&&v.iScope==Seed::SCOPE_SEASON&&said(v)=="|||0"); }

 // A box. Nothing in it, or no box at all: no label, whatever the XML text is.
 assert(box(NULL,NULL)==""&&box(NULL,"")==""&&box(L"",NULL)==""&&box(L"","")==""&&box(NULL,"NONE")==""&&box(L"","NONE")=="");
 // Printable ASCII stays what it is: each character from 33 to 126, and a blank between two of them.
 { std::wstring all;std::string want;
   for(int c=33;c<=126;c++) { if(c==80) { all+=L' ';want+=' '; } all+=static_cast<wchar_t>(c);want+=static_cast<char>(c); }
   assert(all.size()==95&&box(all.c_str(),"NONE")==want&&box(all.c_str(),NULL)==want); }
 assert(box(L"Champions League","NONE")=="Champions League");
 // Any other character is one '?': control characters, 127, Latin-1, a letter of Latin Extended whose low byte is
 // 'A', a Chinese character, each half of a surrogate pair, the last number of 16 bits.
 { const wchar_t odd[]={1,9,10,13,31,127,128,0xA0,0xE9,0x141,0x4E2D,static_cast<wchar_t>(0xD83C),static_cast<wchar_t>(0xDFB2),static_cast<wchar_t>(0xFFFF)};
   for(size_t i=0;i<sizeof(odd)/sizeof(odd[0]);i++) { const wchar_t one[]={L'a',odd[i],L'b',0};assert(box(one,"NONE")=="a?b"); }
   // (a wchar_t of 32 bits, as the host has it: a number beyond 16 bits, and a negative one, whose low bytes are 'A')
   if(sizeof(wchar_t)>2) { const wchar_t beyond[]={L'a',static_cast<wchar_t>(0x10041),static_cast<wchar_t>(0x1F600),static_cast<wchar_t>(-191),L'b',0};assert(box(beyond,"NONE")=="a???b"); }
   // (the two ends of what stays)
   { const wchar_t edge[]={L'a',31,32,33,126,127,L'b',0};assert(box(edge,"NONE")=="a? !~?b"); }
   // (a tab or a no-break space is no blank: it is a '?', and stays at the end of a label)
   { const wchar_t tabs[]={9,L'A',0xA0,0};assert(box(tabs,"NONE")=="?A?"); }
   // (the text ends at its first NUL)
   { const wchar_t two[]={L'A',L'B',0,L'C',0};assert(box(two,"NONE")=="AB"); } }
 // A label has at most 127 bytes: 127 characters stay, and of 128 or of 200 the first 127.
 assert(box(std::wstring(127,L'x').c_str(),"NONE")==std::string(127,'x')&&box(std::wstring(128,L'x').c_str(),"NONE")==std::string(127,'x'));
 assert(box(std::wstring(200,L'x').c_str(),"NONE")==std::string(127,'x')&&box(std::wstring(200,static_cast<wchar_t>(0xE9)).c_str(),"NONE")==std::string(127,'?'));
 { std::wstring counted;std::string want;for(int i=0;i<200;i++) counted+=static_cast<wchar_t>(L'0'+i%10);
   for(int i=0;i<127;i++) want+=static_cast<char>('0'+i%10);
   assert(box(counted.c_str(),"NONE")==want); }
 // Typed text loses the blanks at both ends, and none between.
 assert(box(L"  League  One   ","NONE")=="League  One"&&box(L" A","NONE")=="A"&&box(L"A ","NONE")=="A"&&box(L"   ","NONE")==""&&box(L" ","")==""&&box(L" ",NULL)=="");
 // The cut comes after the blanks in front (which may be more than a label has bytes) ...
 assert(box((L"   "+std::wstring(127,L'a')+L"b").c_str(),"NONE")==std::string(127,'a'));
 assert(box((std::wstring(150,L' ')+L"late"+std::wstring(150,L' ')).c_str(),"NONE")=="late");
 // ... and leaves no blank at the end: 126 characters, a blank and more text are 126 characters.
 assert(box((std::wstring(126,L'a')+L" more").c_str(),"NONE")==std::string(126,'a'));
 assert(box((L"  "+std::wstring(126,L'a')+L" more").c_str(),"NONE")==std::string(126,'a'));
 assert(box((std::wstring(120,L'a')+std::wstring(7,L' ')+L"more").c_str(),"NONE")==std::string(120,'a'));             // (the cut is after the last of seven blanks)
 assert(box((std::wstring(120,L'a')+std::wstring(6,L' ')+L"more").c_str(),"NONE")==std::string(120,'a')+"      m");   // (one character later: they are inside the label)
 assert(box((std::wstring(127,L'a')+L"   ").c_str(),"NONE")==std::string(127,'a'));
 // A box that nobody has touched shows the XML text as the game stores it, and stays that: the blanks of an XML
 // text are part of the label, as they were before. The same box against another XML text is typed text.
 assert(box(L"NONE ","NONE ")=="NONE "&&box(L"NONE ","NONE")=="NONE"&&box(L"NONE ",NULL)=="NONE"&&box(L"NONE ","")=="NONE"&&box(L"NONE "," NONE ")=="NONE");
 assert(box(L" Spring  "," Spring  ")==" Spring  "&&box(L" Spring  ","Spring")=="Spring"&&box(L"  ","  ")=="  "&&box(L"  "," ")=="");
 // (It is the whole box that counts: one blank more or less, and it is typed text.)
 assert(box(L"NONE  ","NONE ")=="NONE"&&box(L"NONE","NONE ")=="NONE"&&box(L" NONE ","NONE ")=="NONE");
 // (XML text that is not printable ASCII is stored with a '?' for each such byte, and that is what its box shows.)
 assert(box(L"Saison ?t? ","Saison \xE9t\xE9 ")=="Saison ?t? ");
 { const wchar_t accents[]={L'S',L'a',L'i',L's',L'o',L'n',L' ',0xE9,L't',0xE9,L' ',0};
   assert(box(accents,"Saison \xE9t\xE9 ")=="Saison ?t? "&&box(accents,"NONE")=="Saison ?t?"); }
 // (XML text that is longer than a label, with a blank where it is cut: the box has its first 127 bytes, blank and all.)
 { std::string const longXML=std::string(126,'k')+" tail";std::wstring const inBox=std::wstring(126,L'k')+L" ";
   assert(box(inBox.c_str(),longXML.c_str())==std::string(126,'k')+" "&&box((inBox+L"tail").c_str(),longXML.c_str())==std::string(126,'k')+" ");
   assert(box(inBox.c_str(),"NONE")==std::string(126,'k')&&box((inBox+L"tail").c_str(),"NONE")==std::string(126,'k')); }

 // Apply: the three boxes and the scope wait in the typed slot, and last used has a copy. Asking takes nothing.
 Labels::apply(L"  Champions League ",L"2027",L" Final",Seed::SCOPE_SERIES,"NONE","NONE","NONE");
 assert(Labels::isTypedWaiting()&&typedSlot()=="Champions League|2027|Final|1"&&lastUsed()=="Champions League|2027|Final|1"&&!Labels::isKeptArmed());
 assert(typedSlot()=="Champions League|2027|Final|1"&&lastUsed()=="Champions League|2027|Final|1");
 // A second Apply takes the place of the first, in both.
 Labels::apply(L"one",L"two",L"three",Seed::SCOPE_ALL,NULL,NULL,NULL);assert(typedSlot()=="one|two|three|2"&&lastUsed()=="one|two|three|2");
 // Each box is compared with its own XML text, and with no other.
 Labels::apply(L"X ",L"X ",L"X ",0,"X ","Y","Z");assert(typedSlot()=="X |X|X|0"&&lastUsed()=="X |X|X|0");
 Labels::apply(L"X ",L"X ",L"X ",0,"Y","X ","Z");assert(typedSlot()=="X|X |X|0");
 Labels::apply(L"X ",L"X ",L"X ",0,"Y","Z","X ");assert(typedSlot()=="X|X|X |0");
 // The XML texts are what the caller hands over: the store reads no define.
 defineText("SQL_ARCHIVE_SERIES","Liga ");defineText("SQL_ARCHIVE_SEASON","Liga ");defineText("SQL_ARCHIVE_MATCH","Liga ");defineText("SQL_ARCHIVE_SEED_SCOPE","ALL");
 Labels::apply(L"Liga ",L"Liga ",L"Liga ",Seed::SCOPE_SEASON,NULL,NULL,NULL);assert(typedSlot()=="Liga|Liga|Liga|0");
 undefine("SQL_ARCHIVE_SERIES");undefine("SQL_ARCHIVE_SEASON");undefine("SQL_ARCHIVE_MATCH");undefine("SQL_ARCHIVE_SEED_SCOPE");
 // The scope: one of the three, or else that of a game that names none.
 { const int scopes[]={Seed::SCOPE_SEASON,Seed::SCOPE_SERIES,Seed::SCOPE_ALL,-1,Seed::NUM_SCOPE_TYPES,99,INT_MIN,INT_MAX};const char* const want[]={"0","1","2","0","0","0","0","0"};
   assert(Seed::NUM_SCOPE_TYPES==3);
   for(int i=0;i<8;i++) { Labels::apply(L"s",L"t",L"u",scopes[i],"NONE","NONE","NONE");assert(typedSlot()==std::string("s|t|u|")+want[i]&&lastUsed()==typedSlot()); } }
 // No box and no XML text at all: three empty labels, which wait like any others.
 Labels::apply(NULL,NULL,NULL,Seed::SCOPE_SERIES,NULL,NULL,NULL);assert(Labels::isTypedWaiting()&&typedSlot()=="|||1"&&lastUsed()=="|||1");
 // An empty box is a value (no label), not a wish for the XML text: it waits, and a game takes it.
 Labels::apply(L"",L"   ",NULL,Seed::SCOPE_ALL,"Liga","Liga","Liga");
 assert(Labels::isTypedWaiting()&&typedSlot()=="|||2"&&taken()=="TYPED:|||2"&&!Labels::isTypedWaiting()&&taken()=="XML"&&lastUsed()=="|||2");
 // (So are three empty boxes with the scope of a game that names none, which is what values of their own are: the first
 // Apply of all, one that takes the place of another, and one after which the slot is cleared.)
 Labels::reset();Labels::noteOutcome(Labels::OUTCOME_USED_TYPED);Labels::apply(L"",NULL,L" ",Seed::SCOPE_SEASON,"Liga","Liga","Liga");
 assert(Labels::isTypedWaiting()&&typedSlot()=="|||0"&&lastUsed()=="|||0"&&Labels::getLastOutcome()==Labels::OUTCOME_NONE);
 assert(taken()=="TYPED:|||0"&&!Labels::isTypedWaiting()&&taken()=="XML"&&lastUsed()=="|||0");
 Labels::apply(L"T",L"",L"",Seed::SCOPE_ALL,"NONE","NONE","NONE");Labels::apply(NULL,NULL,NULL,Seed::SCOPE_SEASON,NULL,NULL,NULL);
 assert(Labels::isTypedWaiting()&&typedSlot()=="|||0"&&lastUsed()=="|||0"&&taken()=="TYPED:|||0"&&taken()=="XML");
 Labels::apply(L"",L"",L"",Seed::SCOPE_SEASON,"","","");Labels::clearTyped();assert(!Labels::isTypedWaiting()&&typedSlot()=="-"&&lastUsed()=="|||0"&&taken()=="XML");

 // Clear: the typed slot alone. Last used, what is kept and the outcome stay.
 Labels::reset();Labels::apply(L"A",L"B",L"C",1,"NONE","NONE","NONE");Labels::keep(values("K","L","M",2));Labels::noteOutcome(Labels::OUTCOME_USED_KEPT);
 Labels::clearTyped();assert(!Labels::isTypedWaiting()&&typedSlot()=="-"&&lastUsed()=="A|B|C|1"&&Labels::isKeptArmed()&&Labels::getLastOutcome()==Labels::OUTCOME_USED_KEPT);
 Labels::clearTyped();assert(typedSlot()=="-"&&lastUsed()=="A|B|C|1"&&Labels::isKeptArmed());   // (again: there is nothing to clear)
 assert(taken()=="KEPT:K|L|M|2"&&taken()=="XML"&&lastUsed()=="A|B|C|1");
 Labels::apply(L"D",NULL,NULL,0,NULL,NULL,NULL);assert(typedSlot()=="D|||0"&&lastUsed()=="D|||0");   // (and typed anew)
 // (The mark "as XML" stays as kept values do, whether there is anything to clear or not, and so do kept values that are no labels.)
 Labels::reset();Labels::apply(L"A",L"B",L"C",1,"NONE","NONE","NONE");Labels::keepAsXML();Labels::clearTyped();
 assert(typedSlot()=="-"&&lastUsed()=="A|B|C|1"&&Labels::isKeptArmed());Labels::clearTyped();assert(Labels::isKeptArmed()&&taken()=="XML"&&!Labels::isKeptArmed()&&taken()=="XML");
 Labels::apply(L"A",L"B",L"C",1,"NONE","NONE","NONE");Labels::keep(Values());Labels::clearTyped();assert(Labels::isKeptArmed());Labels::clearTyped();
 assert(Labels::isKeptArmed()&&taken()=="KEPT:|||0"&&!Labels::isKeptArmed()&&taken()=="XML");
 // Last used is of Apply alone: before the first one there is none, whatever is kept or taken.
 Labels::reset();assert(lastUsed()=="-");Labels::keep(values("K","L","M",2));assert(lastUsed()=="-"&&taken()=="KEPT:K|L|M|2"&&lastUsed()=="-"&&typedSlot()=="-");

 // Kept: values, or the mark "as XML". The first one stays until it is taken or dropped.
 Labels::reset();Labels::keep(values("K1","L1","M1",1));assert(Labels::isKeptArmed()&&typedSlot()=="-"&&lastUsed()=="-");
 Labels::keepAsXML();Labels::keep(values("K2","L2","M2",2));assert(Labels::isKeptArmed());
 assert(taken()=="KEPT:K1|L1|M1|1"&&!Labels::isKeptArmed()&&taken()=="XML");
 // (the reverse; the values that came second are not there later either)
 Labels::keepAsXML();assert(Labels::isKeptArmed());Labels::keep(values("K2","L2","M2",2));Labels::keepAsXML();
 assert(Labels::isKeptArmed()&&taken()=="XML"&&!Labels::isKeptArmed()&&taken()=="XML");
 // (taken: the slot is free for the next one, of either kind)
 Labels::keep(values("K3","L3","M3",0));assert(taken()=="KEPT:K3|L3|M3|0");
 Labels::keepAsXML();assert(Labels::isKeptArmed()&&taken()=="XML"&&!Labels::isKeptArmed());
 Labels::keep(values("K4","","",2));assert(Labels::isKeptArmed()&&taken()=="KEPT:K4|||2"&&!Labels::isKeptArmed());
 // (Kept values without a label are values and not the mark: those of a game that was recorded without labels, with
 // another scope or with the scope of a game that names none. They come before typed ones and stay first like any others.)
 Labels::keep(values("","","",Seed::SCOPE_SERIES));assert(Labels::isKeptArmed()&&taken()=="KEPT:|||1"&&!Labels::isKeptArmed()&&taken()=="XML");
 Labels::keep(Values());assert(Labels::isKeptArmed()&&taken()=="KEPT:|||0"&&!Labels::isKeptArmed()&&taken()=="XML");
 Labels::apply(L"T",L"",L"",Seed::SCOPE_ALL,"NONE","NONE","NONE");Labels::keep(Values());assert(taken()=="KEPT:|||0"&&taken()=="TYPED:T|||2"&&taken()=="XML");
 Labels::keep(Values());Labels::keepAsXML();Labels::keep(values("K2","L2","M2",2));assert(taken()=="KEPT:|||0"&&!Labels::isKeptArmed()&&taken()=="XML");
 Labels::keepAsXML();Labels::keep(Values());assert(Labels::isKeptArmed()&&taken()=="XML"&&!Labels::isKeptArmed()&&taken()=="XML");
 // Dropped: nothing is kept, and the slot is free.
 Labels::keep(values("K5","L5","M5",1));Labels::dropKept();assert(!Labels::isKeptArmed()&&taken()=="XML");
 Labels::keepAsXML();Labels::dropKept();assert(!Labels::isKeptArmed());Labels::keep(values("K6","L6","M6",1));assert(taken()=="KEPT:K6|L6|M6|1");
 Labels::keep(values("K7","L7","M7",1));Labels::dropKept();Labels::keepAsXML();assert(Labels::isKeptArmed()&&taken()=="XML"&&!Labels::isKeptArmed());
 Labels::dropKept();assert(!Labels::isKeptArmed()&&taken()=="XML");   // (there is nothing to drop)
 // Kept values are the labels that a game has on record: nothing is trimmed (an XML label keeps its blanks). Whoever
 // hands over anything else gets what the store promises: printable ASCII of 127 bytes, one of the three scopes.
 Labels::keep(values(" A ","NONE ","",Seed::SCOPE_ALL));assert(taken()=="KEPT: A |NONE ||2");
 Labels::keep(values("S\xE9rie","B\tC",std::string(200,'m').c_str(),7));assert(taken()=="KEPT:S?rie|B?C|"+std::string(127,'m')+"|0");
 Labels::keep(values("a","b","c",-1));assert(taken()=="KEPT:a|b|c|0");

 // What a game takes: kept values before typed ones, which go on waiting for the game after it. Then nothing.
 Labels::reset();Labels::apply(L"T1",L"T2",L"T3",Seed::SCOPE_ALL,"NONE","NONE","NONE");Labels::keep(values("K","L","M",1));
 assert(taken()=="KEPT:K|L|M|1"&&Labels::isTypedWaiting()&&typedSlot()=="T1|T2|T3|2"&&!Labels::isKeptArmed());
 assert(taken()=="TYPED:T1|T2|T3|2"&&!Labels::isTypedWaiting()&&typedSlot()=="-");
 assert(taken()=="XML"&&taken()=="XML");
 assert(lastUsed()=="T1|T2|T3|2");   // (last used is what was applied, whatever has been taken since)
 // The mark "as XML": that game gets nothing from the store, and typed values wait for the next one.
 Labels::apply(L"U1",L"U2",L"U3",Seed::SCOPE_SERIES,"NONE","NONE","NONE");Labels::keepAsXML();
 assert(taken()=="XML"&&Labels::isTypedWaiting()&&typedSlot()=="U1|U2|U3|1"&&!Labels::isKeptArmed());
 assert(taken()=="TYPED:U1|U2|U3|1"&&taken()=="XML"&&lastUsed()=="U1|U2|U3|1");
 // Typed values alone: taken once.
 Labels::apply(L"V",L"",L"",0,"NONE","NONE","NONE");assert(taken()=="TYPED:V|||0"&&!Labels::isTypedWaiting()&&taken()=="XML"&&lastUsed()=="V|||0");
 // (Which of the two came first makes no difference, and Apply leaves what is kept.)
 Labels::keep(values("K","L","M",1));Labels::apply(L"W",L"",L"",0,"NONE","NONE","NONE");
 assert(Labels::isKeptArmed()&&taken()=="KEPT:K|L|M|1"&&taken()=="TYPED:W|||0"&&taken()=="XML");
 // (That holds for the mark "as XML" and for kept values that are no labels. Nothing but a take or a drop disarms the
 // slot: not Apply, not the outcome that is noted, and no question to the store.)
 Labels::keepAsXML();Labels::apply(L"T",L"",L"",Seed::SCOPE_ALL,"NONE","NONE","NONE");Labels::noteOutcome(Labels::OUTCOME_USED_TYPED);
 assert(Labels::isKeptArmed()&&typedSlot()=="T|||2"&&lastUsed()=="T|||2"&&Labels::isKeptArmed()&&taken()=="XML"&&taken()=="TYPED:T|||2"&&taken()=="XML");
 Labels::keep(Values());Labels::apply(L"",L"",L"",Seed::SCOPE_SEASON,"NONE","NONE","NONE");Labels::noteOutcome(Labels::OUTCOME_USED_KEPT);
 assert(Labels::isKeptArmed()&&typedSlot()=="|||0"&&lastUsed()=="|||0"&&Labels::isKeptArmed()&&taken()=="KEPT:|||0"&&taken()=="TYPED:|||0"&&taken()=="XML");
 // (And the mark leaves typed values that are no labels waiting for the next game, like any others.)
 Labels::apply(NULL,NULL,NULL,Seed::SCOPE_SEASON,NULL,NULL,NULL);Labels::keepAsXML();
 assert(taken()=="XML"&&Labels::isTypedWaiting()&&typedSlot()=="|||0"&&!Labels::isKeptArmed()&&taken()=="TYPED:|||0"&&taken()=="XML");

 // The outcome: what the caller of take tells the store, remembered until it tells another, or until the next Apply.
 { const Labels::OutcomeTypes all[]={Labels::OUTCOME_USED_TYPED,Labels::OUTCOME_USED_KEPT,Labels::OUTCOME_DISCARDED_NO_DATABASE,
     Labels::OUTCOME_DISCARDED_NOT_RUNNING,Labels::OUTCOME_DISCARDED_NOT_REGISTERED,Labels::OUTCOME_NONE};
   Labels::reset();
   for(int i=0;i<6;i++)
   { Labels::noteOutcome(all[i]);assert(Labels::getLastOutcome()==all[i]);
     // (nothing else changes it: not what is kept, taken, dropped or cleared)
     Labels::keep(values("K","","",0));assert(taken()=="KEPT:K|||0");Labels::keepAsXML();Labels::dropKept();Labels::clearTyped();
     assert(taken()=="XML"&&Labels::getLastOutcome()==all[i]);
     Labels::apply(L"A",NULL,NULL,0,NULL,NULL,NULL);assert(Labels::getLastOutcome()==Labels::OUTCOME_NONE);
     Labels::noteOutcome(all[i]);assert(taken()=="TYPED:A|||0"&&Labels::getLastOutcome()==all[i]); } }

 // Reset, which is the tests' own: everything as at the start.
 Labels::apply(L"A",L"B",L"C",2,"NONE","NONE","NONE");Labels::keep(values("K","L","M",1));Labels::noteOutcome(Labels::OUTCOME_DISCARDED_NOT_RUNNING);
 assert(!atStart());Labels::reset();assert(atStart()&&taken()=="XML"&&atStart());
 Labels::keepAsXML();assert(!atStart());Labels::reset();assert(atStart());
 Labels::apply(L"A",L"B",L"C",2,"NONE","NONE","NONE");assert(taken()=="TYPED:A|B|C|2"&&!atStart());Labels::reset();assert(atStart());   // (last used alone)
 Labels::noteOutcome(Labels::OUTCOME_USED_TYPED);assert(!atStart());Labels::reset();assert(atStart());
 // None of this has written to the game's database, run a command or written a line.
 assert(none.still());
 // The helper that sets up each game of these tests puts the store back, so that no case hands labels to the next.
 Labels::apply(L"A",L"B",L"C",2,"NONE","NONE","NONE");Labels::keep(values("K","L","M",1));Labels::noteOutcome(Labels::OUTCOME_USED_TYPED);
 newGame();assert(atStart()&&taken()=="XML");
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"the store of labels typed in the game: a box (ASCII, '?', 127 bytes, blanks trimmed, an untouched box as the XML has it), "
   "typed, kept and last used, what a game takes and in which order, the outcome, reset: passed\n";
}
// XANA: 01-01-2027 Game labels typed in the game (Claude)

// XANA: 01-01-2027 Game labels typed in the game (Claude)
// What a new game does with that store when it is registered: CvGame::registerInDatabase, and recordSettings and
// seedFromArchive with what the registration hands them. The labels and the scope that were typed or kept take the
// place of the XML's, all of them or none of them; one line for the log says where they are from and how long they
// are (never what they are), and the screen's line of the registration names the source for every game. A game that
// gets no row gives up what was typed for it, and says so. A game that has its row, and a savegame that is loaded,
// take nothing. (XANA: 01-01-2027 (Claude) The Match comes with the values and is written like the other two labels,
// with a command of its own for a game that has one.)
// The lines that the log has got since it had `lines` of them, each without what follows its event
static std::string saidSince(size_t lines)
{ std::string said;
  for(size_t i=lines;i<gDLL->m_log.size();i++) { std::string const& line=gDLL->m_log[i];assert(line.find("sqlite.log: ")==0);said+=(i>lines?"|":"")+line.substr(12,line.find(": thread ")-12); }
  return said; }
// A new database on turn 5 for the players that the test has set up, as newGame makes it, except that the store of
// labels stays as the test has left it (newGame puts it back). The news of the reset is taken off the screen. Games
// of the same number have the same ID.
static void labelDatabase(int number)
{ g_clock.dwLowDateTime=5000u+static_cast<unsigned>(number);g_game.clearLoopHistory();bool const ok=DB.reset()&&DB.isValid();assert(ok);(void)ok;(void)shown(false);
  g_game.m_iStartTurn=5;g_game.m_iTurn=5; }
// The end of a setup in such a database. Returns the lines that it has logged.
static std::string labelGame(int number) { labelDatabase(number);size_t const lines=gDLL->m_log.size();g_game.registerInDatabase();return saidSince(lines); }
// The store: "<typed>;<last used>;<kept or ->;<the number of the last outcome>"
static std::string store() { return typedSlot()+";"+lastUsed()+";"+(Labels::isKeptArmed()?"kept":"-")+";"+num(Labels::getLastOutcome()); }
static void labelsAtSetup()
{
 gameType(GAME_SP_NEW);defaultSettings();undefine("SQL_ARCHIVE_SEED_GAMES");undefine("SQL_ARCHIVE_SEED_MIN_TURNS");undefine("SQL_ARCHIVE_SEED_SCOPE");undefine("SQL_ARCHIVE_MATCH");
 testDatabasePath=ARCHIVE;noArchive();SQLGameData game;
 assert(Labels::OUTCOME_USED_TYPED==1&&Labels::OUTCOME_USED_KEPT==2&&Labels::OUTCOME_DISCARDED_NO_DATABASE==3&&Labels::OUTCOME_DISCARDED_NOT_RUNNING==4&&Labels::OUTCOME_DISCARDED_NOT_REGISTERED==5);
 std::string const PLAIN="seed: none (no archive file)|game registered";   // what a registration logs while there is no archive file
 (void)seededGame(90);(void)shown(false);                                  // (the players of these games; the store as at the start)
 defineText("SQL_ARCHIVE_SERIES","Xml Series");defineText("SQL_ARCHIVE_SEASON","Xml Season");
 // A game for which nothing was typed has the labels of the XML, as ever, and no line about labels. The screen says
 // where its labels are from.
 assert(labelGame(0)==PLAIN&&text(LABELS)=="Xml Series|Xml Season|1"&&store()=="-;-;-;0");
 int const commands=DB.getNumCommandsExecuted();
 { std::string const id=game.queryGameID().c_str();
   assert(shown(false)=="SQLite: game registered (labels: XML). Database on: schema "+ver()+", game "+id+", 4 participants, "+num(commands)+" commands."+nowSaid()); }
 // Typed labels take the place of the XML's: in the settings row, with one line for the log after the settings
 // (source, the bytes of Series, Season and Match, the scope), and on the screen. One command more than a game
 // without a Match: the Match's (XANA: 01-01-2027 (Claude); the Match was written nowhere until then).
 // The typed slot is empty afterwards; what was used last stays, and the outcome says that typed labels were used.
 { Labels::apply(L"Typed One",L" T2 ",L"Final",Seed::SCOPE_SEASON,"Xml Series","Xml Season",NULL);assert(store()=="Typed One|T2|Final|0;Typed One|T2|Final|0;-;0");
   size_t const lines=gDLL->m_log.size();
   assert(labelGame(1)=="labels: typed, 9|2|5 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="Typed One|T2|1"&&text(MATCH)=="Final"&&DB.getNumCommandsExecuted()==commands+1);
   assert(store()=="-;Typed One|T2|Final|0;-;1"&&Labels::getLastOutcome()==Labels::OUTCOME_USED_TYPED);
   // (No line has a label's text. The labels' line is one of the log's like any other: it has the image as it is then.)
   for(size_t i=lines;i<gDLL->m_log.size();i++) assert(!has(gDLL->m_log[i],"Typed")&&!has(gDLL->m_log[i],"T2")&&!has(gDLL->m_log[i],"Final"));
   { std::string const& line=gDLL->m_log[gDLL->m_log.size()-3];assert(line.find("sqlite.log: labels: typed, 9|2|5 bytes, scope SEASON: thread 1 (database opened by 1), game type 0, image ")==0);
     assert(!has(line,"image 0 bytes")&&has(line,"rows Game|Participant|War 1|4|0, SQLite error 0")); }
   std::string const id=game.queryGameID().c_str();
   assert(shown(false)=="SQLite: game registered (labels: typed). Database on: schema "+ver()+", game "+id+", 4 participants, "+num(commands+1)+" commands."+nowSaid());assert(silent());
   // Once: the next game has the XML's labels again and no line, and the store is as that game found it.
   assert(labelGame(2)==PLAIN&&text(LABELS)=="Xml Series|Xml Season|1"&&text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==commands&&store()=="-;Typed One|T2|Final|0;-;1");
   assert(has(shown(false),"SQLite: game registered (labels: XML). Database on: schema ")); }
 // The typed values are used as a whole. An empty box is no label, whatever the XML has for it; so is the word NONE
 // (as in the XML: that word exactly, once the blanks at its ends are gone).
 { Labels::apply(L"",L"Spring",NULL,Seed::SCOPE_SEASON,"Xml Series","Xml Season",NULL);
   assert(labelGame(3)=="labels: typed, 0|6|0 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="-|Spring|1");(void)shown(false);
   Labels::apply(L"Cup",L"   ",NULL,Seed::SCOPE_SEASON,"Xml Series","Xml Season",NULL);
   assert(labelGame(4)=="labels: typed, 3|0|0 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="Cup|-|1");(void)shown(false);
   Labels::apply(L"NONE",L" NONE ",L"NONE",Seed::SCOPE_SEASON,"Xml Series","Xml Season",NULL);
   assert(labelGame(5)=="labels: typed, 4|4|4 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="-|-|1"&&text("SELECT typeof(szSeries) || typeof(szSeason) FROM GameSettings;")=="nullnull");(void)shown(false);
   assert(text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==commands);   // XANA: 01-01-2027 (Claude) (the Match NONE: no Match, and no command for it)
   Labels::apply(L"none",L"NONE 2",NULL,Seed::SCOPE_SEASON,"Xml Series","Xml Season",NULL);
   assert(labelGame(6)=="labels: typed, 4|6|0 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="none|NONE 2|1");(void)shown(false); }
 // Typed values without any label, with the scope that a game has anyway, are typed values all the same: this game
 // has no labels, not the XML's, and says that its labels were typed.
 { Labels::apply(L"",L"",L"",Seed::SCOPE_SEASON,"Xml Series","Xml Season",NULL);
   assert(labelGame(7)=="labels: typed, 0|0|0 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="-|-|1"&&store()=="-;|||0;-;1");
   assert(has(shown(false),"SQLite: game registered (labels: typed). Database on: schema "));
   Labels::apply(NULL,NULL,NULL,Seed::SCOPE_SEASON,NULL,NULL,NULL);Labels::noteOutcome(Labels::OUTCOME_NONE);
   assert(labelGame(8)=="labels: typed, 0|0|0 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="-|-|1"&&store()=="-;|||0;-;1");(void)shown(false); }
 // A box that nobody has touched shows the XML's text, and the game that takes it is, byte for byte, the game that
 // the XML alone gives: the same image after the same commands (the blanks of an XML label are part of it, and a
 // byte that is not ASCII is the '?' that it always was). Its labels count as typed, and the log says so.
 { defineText("SQL_ARCHIVE_SERIES","Liga ");defineText("SQL_ARCHIVE_SEASON","  Fr\xFChjahr 1");
   std::string const xml=labelGame(9);assert(xml==PLAIN&&text(LABELS)=="Liga |  Fr?hjahr 1|1");(void)shown(false);
   Bytes const image=imageOf(raw());unsigned const digest=DB.getCommandDigest();std::string const row=text(SETTINGS);
   Labels::apply(L"Liga ",L"  Fr?hjahr 1",L"",Seed::SCOPE_SEASON,"Liga ","  Fr\xFChjahr 1",NULL);
   assert(labelGame(9)=="labels: typed, 5|12|0 bytes, scope SEASON|"+xml&&imageOf(raw())==image&&DB.getCommandDigest()==digest&&DB.getNumCommandsExecuted()==commands&&text(SETTINGS)==row);
   assert(has(shown(false),"SQLite: game registered (labels: typed). Database on: schema "));
   // (A blank less in a box, and the box is typed text, which has no blanks at its ends: other labels, another image.)
   Labels::apply(L"Liga",L" Fr?hjahr 1",L"",Seed::SCOPE_SEASON,"Liga ","  Fr\xFChjahr 1",NULL);
   assert(labelGame(9)=="labels: typed, 4|10|0 bytes, scope SEASON|"+xml&&text(LABELS)=="Liga|Fr?hjahr 1|1"&&imageOf(raw())!=image);(void)shown(false);
   defineText("SQL_ARCHIVE_SERIES","Xml Series");defineText("SQL_ARCHIVE_SEASON","Xml Season"); }
 // Kept values (what a game that is set up anew hands to its successor; armed by hand here) are used like typed
 // ones, before them, and the line, the screen and the outcome say "kept". What is typed waits for the game after.
 { Labels::apply(L"Next",L"",L"",Seed::SCOPE_SEASON,"Xml Series","Xml Season",NULL);Labels::keep(values("Kept Series","K 2","Semi",Seed::SCOPE_SEASON));
   assert(labelGame(10)=="labels: kept, 11|3|4 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="Kept Series|K 2|1"&&text(MATCH)=="Semi"&&DB.getNumCommandsExecuted()==commands+1);   // XANA: 01-01-2027 (Claude) the Match and its command
   assert(store()=="Next|||0;Next|||0;-;2"&&Labels::getLastOutcome()==Labels::OUTCOME_USED_KEPT);
   assert(has(shown(false),"SQLite: game registered (labels: kept). Database on: schema "));
   assert(labelGame(11)=="labels: typed, 4|0|0 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="Next|-|1"&&text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==commands&&store()=="-;Next|||0;-;1");(void)shown(false);
   // (Kept values that are no labels are values too.)
   Labels::keep(Values());assert(labelGame(12)=="labels: kept, 0|0|0 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="-|-|1"&&store()=="-;Next|||0;-;2");
   assert(has(shown(false),"SQLite: game registered (labels: kept). Database on: schema ")); }
 // The kept mark "as XML": this game has the XML's labels and says nothing of labels, what is typed keeps waiting
 // for the next game, and the outcome is what it was.
 { Labels::apply(L"Waiting",L"W",L"",Seed::SCOPE_ALL,"Xml Series","Xml Season",NULL);Labels::keepAsXML();
   assert(labelGame(13)==PLAIN&&text(LABELS)=="Xml Series|Xml Season|1"&&store()=="Waiting|W||2;Waiting|W||2;-;0"&&scopeText()=="SEASON:0");
   assert(has(shown(false),"SQLite: game registered (labels: XML). Database on: schema "));
   assert(labelGame(14)=="labels: typed, 7|1|0 bytes, scope ALL|"+PLAIN&&text(LABELS)=="Waiting|W|1"&&store()=="-;Waiting|W||2;-;1"&&scopeText()=="ALL:0");(void)shown(false); }

 // XANA: 01-01-2027 Game labels typed in the game (Claude)
 // The Match is one of the values that a game takes as a whole: the typed ones, the kept ones, or the XML's (the
 // define SQL_ARCHIVE_MATCH), never the XML's Match under typed labels. And only a game that has a Match runs the
 // command for it.
 { defineText("SQL_ARCHIVE_MATCH","Xml Match");
   // Nothing typed: the XML's Match, one command more than the same game without one, and no line about labels.
   assert(labelGame(15)==PLAIN&&text(LABELS)=="Xml Series|Xml Season|1"&&text(MATCH)=="Xml Match"&&DB.getNumCommandsExecuted()==commands+1&&store()=="-;Waiting|W||2;-;1");(void)shown(false);
   Bytes const xmlImage=imageOf(raw());unsigned const xmlDigest=DB.getCommandDigest();
   undefine("SQL_ARCHIVE_MATCH");assert(labelGame(15)==PLAIN&&text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==commands);(void)shown(false);
   Bytes const bareImage=imageOf(raw());unsigned const bareDigest=DB.getCommandDigest();assert(bareImage!=xmlImage&&bareDigest!=xmlDigest);
   defineText("SQL_ARCHIVE_MATCH","Xml Match");
   // A Match box that was emptied: no Match, whatever the XML has. No command for it: byte for byte the game that
   // an XML without a Match gives. Blanks alone are an empty box, and the word NONE is no Match either.
   const wchar_t* const empties[]={L"",L"   ",NULL,L"NONE",L" NONE "};const char* const bytes[]={"0","0","0","4","4"};
   for(int i=0;i<5;i++)
   { Labels::apply(L"Xml Series",L"Xml Season",empties[i],Seed::SCOPE_SEASON,"Xml Series","Xml Season","Xml Match");
     assert(labelGame(15)==std::string("labels: typed, 10|10|")+bytes[i]+" bytes, scope SEASON|"+PLAIN&&text(LABELS)=="Xml Series|Xml Season|1"&&text(MATCH_TYPE)=="null");
     assert(DB.getNumCommandsExecuted()==commands&&imageOf(raw())==bareImage&&DB.getCommandDigest()==bareDigest);(void)shown(false); }
   // A box that nobody has touched shows the XML's Match, and the game is the one that the XML alone gives.
   Labels::apply(L"Xml Series",L"Xml Season",L"Xml Match",Seed::SCOPE_SEASON,"Xml Series","Xml Season","Xml Match");
   assert(labelGame(15)=="labels: typed, 10|10|9 bytes, scope SEASON|"+PLAIN&&text(MATCH)=="Xml Match"&&imageOf(raw())==xmlImage&&DB.getCommandDigest()==xmlDigest&&DB.getNumCommandsExecuted()==commands+1);(void)shown(false);
   // Another Match in the box: that one, without the blanks at its ends.
   Labels::apply(L"Xml Series",L"Xml Season",L" Semi-final 2 ",Seed::SCOPE_SEASON,"Xml Series","Xml Season","Xml Match");
   assert(labelGame(15)=="labels: typed, 10|10|12 bytes, scope SEASON|"+PLAIN&&text(MATCH)=="Semi-final 2"&&matchOf()=="Semi-final 2"&&DB.getNumCommandsExecuted()==commands+1&&imageOf(raw())!=xmlImage);(void)shown(false);
   // What is typed beyond ASCII is a question mark for each character, and 200 characters are cut to 127.
   { const wchar_t accents[]={L'F',L'i',L'n',0xE9,L' ',0x4E16,L'\t',L'1',0};int const asserts=g_iFailedAsserts;
     Labels::apply(NULL,NULL,accents,Seed::SCOPE_SEASON,NULL,NULL,"Xml Match");
     assert(labelGame(15)=="labels: typed, 0|0|8 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="-|-|1"&&text(MATCH)=="Fin? ??1"&&DB.getNumCommandsExecuted()==commands+1);(void)shown(false);
     Labels::apply(NULL,NULL,std::wstring(200,L'm').c_str(),Seed::SCOPE_SEASON,NULL,NULL,"Xml Match");
     assert(labelGame(15)=="labels: typed, 0|0|127 bytes, scope SEASON|"+PLAIN&&matchOf()==std::string(127,'m')&&DB.getNumCommandsExecuted()==commands+1&&g_iFailedAsserts==asserts&&DB.isValid());(void)shown(false); }
   // Kept values bring their Match, and kept values without one are no Match under an XML that has one. The kept
   // mark "as XML" is the XML's Match with the XML's labels.
   Labels::reset();Labels::keep(values("K","L","Kept Match",Seed::SCOPE_SEASON));
   assert(labelGame(15)=="labels: kept, 1|1|10 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="K|L|1"&&text(MATCH)=="Kept Match"&&DB.getNumCommandsExecuted()==commands+1);(void)shown(false);
   Labels::keep(values("K","L","",Seed::SCOPE_SEASON));
   assert(labelGame(15)=="labels: kept, 1|1|0 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="K|L|1"&&text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==commands);(void)shown(false);
   Labels::keep(values("K","L","NONE",Seed::SCOPE_SEASON));
   assert(labelGame(15)=="labels: kept, 1|1|4 bytes, scope SEASON|"+PLAIN&&text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==commands);(void)shown(false);
   Labels::keepAsXML();
   assert(labelGame(15)==PLAIN&&text(MATCH)=="Xml Match"&&imageOf(raw())==xmlImage&&DB.getCommandDigest()==xmlDigest&&store()=="-;-;-;2");(void)shown(false);
   // (the XML has no Match, and one is typed)
   undefine("SQL_ARCHIVE_MATCH");Labels::apply(L"Xml Series",L"Xml Season",L"Final",Seed::SCOPE_SEASON,"Xml Series","Xml Season",NULL);
   assert(labelGame(15)=="labels: typed, 10|10|5 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="Xml Series|Xml Season|1"&&text(MATCH)=="Final"&&DB.getNumCommandsExecuted()==commands+1);(void)shown(false);
   Labels::reset(); }
 // After its ending, a game is in the archive file with its Match, as with its two other labels (fileHasGame
 // compares the three, column by column), and a game without a Match has none there. The record hash covers no
 // label: the same game with another Match, and without one, has the same hash.
 { undefine("SQL_ARCHIVE_WRITE");Facts const retired={ true,"",-1,1,false,true,false,"" };std::string hash;
   const wchar_t* const typed[]={L"Final",L"Semi",L""};const char* const stored[]={"Final","Semi","-"};
   const char* const filed[]={"League|Season 1|Final|text","League|Season 1|Semi|text","League|Season 1|-|null"};
   for(int i=0;i<3;i++)
   { noArchive();g_game.m_eGameState=GAMESTATE_ON;Labels::apply(L"League",L"Season 1",typed[i],Seed::SCOPE_SEASON,NULL,NULL,NULL);
     (void)labelGame(16);(void)shown(false);assert(text(LABELS)=="League|Season 1|1"&&text(MATCH)==stored[i]);
     g_game.m_iTurn=210;finishGame(retired);archiveHasGame();(void)shown(false);
     assert(archived("SELECT szSeries || '|' || szSeason || '|' || ifnull(szMatch, '-') || '|' || typeof(szMatch) FROM Game;")==filed[i]);
     std::string const now=archived("SELECT szRecordHash || ':' || iRecordHashVersion FROM Game;");assert(now.size()==18&&(i==0||now==hash));hash=now; }
   // (the XML's Match, for a game for which nothing was typed)
   noArchive();g_game.m_eGameState=GAMESTATE_ON;defineText("SQL_ARCHIVE_SERIES","League");defineText("SQL_ARCHIVE_SEASON","Season 1");defineText("SQL_ARCHIVE_MATCH","Xml Match");
   assert(labelGame(16)==PLAIN);(void)shown(false);g_game.m_iTurn=210;finishGame(retired);archiveHasGame();(void)shown(false);
   assert(archived("SELECT szSeries || '|' || szSeason || '|' || ifnull(szMatch, '-') || '|' || typeof(szMatch) FROM Game;")=="League|Season 1|Xml Match|text");
   assert(archived("SELECT szRecordHash || ':' || iRecordHashVersion FROM Game;")==hash);
   noArchive();g_game.m_eGameState=GAMESTATE_ON;defineInt("SQL_ARCHIVE_WRITE",0);undefine("SQL_ARCHIVE_MATCH");defineText("SQL_ARCHIVE_SERIES","Xml Series");defineText("SQL_ARCHIVE_SEASON","Xml Season"); }
 // XANA: 01-01-2027 Game labels typed in the game (Claude)

 // The scope of the seed comes with the labels. A game without labels is played and archived. The window of a game
 // with the typed series "League" has it only if the typed scope is ALL, whatever the XML says of the scope; and a
 // game for which nothing was typed follows the XML, as ever.
 { undefine("SQL_ARCHIVE_SERIES");undefine("SQL_ARCHIVE_SEASON");undefine("SQL_ARCHIVE_WRITE");(void)seededGame(91);g_game.m_iTurn=40;declare(0,1);
   g_game.m_iTurn=90;g_game.recordWar(P(1),P(4),1,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,37,-12,P(4),30,-20,g_game.personalityOnRecord(P(1)),g_game.personalityOnRecord(P(4)));
   Facts const conquest={ true,"VICTORY_CONQUEST",4,1,false,false,false,"" };
   g_game.m_iTurn=210;finishGame(conquest);assert(has(lastLog(),"; archived (game 1 of the file, record hash "));(void)shown(false);
   g_game.m_eGameState=GAMESTATE_ON;defineInt("SQL_ARCHIVE_WRITE",0); }
 { struct Window { int scope;const char* name;const char* seed;const char* counts; };
   const Window windows[]={
     { Seed::SCOPE_SEASON,"SEASON","seed: 0 games, 4 leaders, 0 pairs (1 seen, 1 in the victory history, 1 under other labels)","SEASON:1" },
     { Seed::SCOPE_SERIES,"SERIES","seed: 0 games, 4 leaders, 0 pairs (1 seen, 1 in the victory history, 1 under other labels, scope SERIES)","SERIES:1" },
     { Seed::SCOPE_ALL,"ALL","seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history, scope ALL)","ALL:0" } };
   const char* const xmlScopes[]={NULL,"SEASON","SERIES","ALL"};
   const char* const xmlSeeds[]={"seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history)","seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history)",
     "seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history, scope SERIES)","seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history, scope ALL)"};
   const char* const xmlCounts[]={"SEASON:0","SEASON:0","SERIES:0","ALL:0"};
   for(int x=0;x<4;x++)
   { if(xmlScopes[x]==NULL) undefine("SQL_ARCHIVE_SEED_SCOPE"); else defineText("SQL_ARCHIVE_SEED_SCOPE",xmlScopes[x]);
     for(int w=0;w<3;w++)
     { Labels::apply(L"League",L"",L"",windows[w].scope,NULL,NULL,NULL);
       std::string const said=labelGame(20+4*x+w),want=std::string("labels: typed, 6|0|0 bytes, scope ")+windows[w].name+"|"+windows[w].seed+"|game registered";
       if(said!=want) { std::cerr<<said<<"\n"<<want<<"\n";assert(false); }
       assert(scopeText()==windows[w].counts&&g_game.getLoopHistory().kCounts.iScope==windows[w].scope&&text(LABELS)=="League|-|1"&&store()=="-;League|||"+num(windows[w].scope)+";-;1");(void)shown(false); }
     // (nothing typed: the XML's scope, and no labels, so that the archived game is in every window)
     assert(labelGame(20+4*x+3)==std::string(xmlSeeds[x])+"|game registered"&&scopeText()==xmlCounts[x]&&text(LABELS)=="-|-|1");(void)shown(false); }
   // Labels and scope are of one source, never some of each: typed values without a label and with the scope of a
   // season, under an XML that has a series and the scope ALL, make a game without labels whose window is its season.
   // That window has the archived game, which the XML's series would keep out of any window but ALL's.
   defineText("SQL_ARCHIVE_SERIES","League");defineText("SQL_ARCHIVE_SEED_SCOPE","ALL");
   Labels::apply(L"",L"",L"",Seed::SCOPE_SEASON,"League",NULL,NULL);
   assert(labelGame(40)=="labels: typed, 0|0|0 bytes, scope SEASON|seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history)|game registered"&&scopeText()=="SEASON:0"&&text(LABELS)=="-|-|1");(void)shown(false);
   // (and the XML's own game there: its series, and every game in the window)
   assert(labelGame(41)=="seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history, scope ALL)|game registered"&&scopeText()=="ALL:0"&&text(LABELS)=="League|-|1");(void)shown(false);
   undefine("SQL_ARCHIVE_SEED_SCOPE");
   assert(labelGame(42)=="seed: 0 games, 4 leaders, 0 pairs (1 seen, 1 in the victory history, 1 under other labels)|game registered"&&scopeText()=="SEASON:1");(void)shown(false);
   // A number that is no scope is not a scope of the caller's: the seed then goes as far as the XML says, as for the
   // -1 of a call without one. (The registration hands over what the store has checked; this is the function alone.)
   { defineText("SQL_ARCHIVE_SEED_SCOPE","ALL");(void)labelGame(45);(void)silent();
     const int none[]={Seed::NUM_SCOPE_TYPES,99,-2,-1};
     for(int i=0;i<4;i++)
     { g_game.clearLoopHistory();assert(g_game.getLoopHistoryState().empty());(void)g_game.seedFromArchive(none[i]);
       assert(g_game.getLoopHistoryState()=="SEEDED"&&g_game.getLoopHistory().kCounts.iScope==Seed::SCOPE_ALL&&scopeText()=="ALL:0");(void)silent(); }
     // (a scope of the caller's is the one that counts, whatever the XML says)
     g_game.clearLoopHistory();(void)g_game.seedFromArchive(Seed::SCOPE_SERIES);assert(g_game.getLoopHistory().kCounts.iScope==Seed::SCOPE_SERIES&&scopeText()=="SERIES:1");(void)silent();
     g_game.clearLoopHistory();(void)g_game.seedFromArchive(Seed::SCOPE_SEASON);assert(g_game.getLoopHistory().kCounts.iScope==Seed::SCOPE_SEASON&&scopeText()=="SEASON:1");(void)silent();
     undefine("SQL_ARCHIVE_SEED_SCOPE"); }
   // Kept values bring their scope too.
   undefine("SQL_ARCHIVE_SERIES");Labels::keep(values("League","Season 1","",Seed::SCOPE_ALL));
   assert(labelGame(43)=="labels: kept, 6|8|0 bytes, scope ALL|seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history, scope ALL)|game registered"&&scopeText()=="ALL:0"&&text(LABELS)=="League|Season 1|1");
   // The screen has the source and the seed's news, whole: 65 characters here and 66 below, where it kept 60 before.
   { std::string const id=game.queryGameID().c_str(),event="game registered (labels: kept); seed: 1 games, 4 leaders, 4 pairs";
     assert(shown(false)=="SQLite: "+event+". Database on: schema "+ver()+", game "+id+", 4 participants, "+num(DB.getNumCommandsExecuted())+" commands."+nowSaid()); }
   Labels::apply(L"League",L"Season 1",L"Final",Seed::SCOPE_ALL,NULL,NULL,NULL);(void)labelGame(44);
   { std::string const id=game.queryGameID().c_str(),event="game registered (labels: typed); seed: 1 games, 4 leaders, 4 pairs";assert(event.size()==66);
     assert(shown(false)=="SQLite: "+event+". Database on: schema "+ver()+", game "+id+", 4 participants, "+num(DB.getNumCommandsExecuted())+" commands."+nowSaid());assert(silent()); } }
 // The longest line that a registration can make for the screen: typed labels, and the 43 characters that a seed's
 // news has at most (1000 games, and as many leader rows and pairs as a seed holds). No archive of these tests is
 // that large, so the line is handed to the manager as the registration hands its own: the screen shows all 76
 // characters of it. The screen keeps 90 characters of an event, and of a longer one the first 90.
 { char news[64];std::sprintf(news,"seed: %d games, %d leaders, %d pairs",1000,Seed::MAX_LEADERS,Seed::MAX_PAIRS);assert(std::strlen(news)==43);
   std::string const longest=std::string("game registered (labels: typed); ")+news;assert(longest.size()==76);
   std::string const id=game.queryGameID().c_str();
   std::string const on=". Database on: schema "+ver()+", game "+id+", 4 participants, "+num(DB.getNumCommandsExecuted())+" commands.";
   DB.logState("game registered",CvDatabaseManager::STATUS_NEWS,longest.c_str());assert(logged("game registered: thread 1")&&shown(false)=="SQLite: "+longest+on+nowSaid());
   std::string exact;for(int i=0;i<90;i++) exact+=static_cast<char>('a'+i%26);
   DB.logState("ninety",CvDatabaseManager::STATUS_NEWS,exact.c_str());assert(shown(false)=="SQLite: "+exact+on+nowSaid());
   DB.logState("more",CvDatabaseManager::STATUS_NEWS,(exact+"MORE").c_str());assert(shown(false)=="SQLite: "+exact+on+nowSaid());
   // (an event without a text of its own for the screen: its first 90 characters, while the log has up to 160)
   DB.logState((exact+exact).c_str(),CvDatabaseManager::STATUS_NEWS);assert(logged((exact+exact.substr(0,70)+": thread 1").c_str())&&shown(false)=="SQLite: "+exact+on+nowSaid());assert(silent()); }
 undefine("SQL_ARCHIVE_SEED_SCOPE");defineText("SQL_ARCHIVE_SERIES","Xml Series");defineText("SQL_ARCHIVE_SEASON","Xml Season");noArchive();

 // A game that gets no row gives up the labels that were typed for it: one line for the log, for the log only, the
 // outcome for the store, and the typed slot is empty. What was used last stays. Where nothing was typed, such a
 // game logs what it always did, and the outcome is what it was.
 // 1. No database. Another kind of game (hotseat here): not a line while nothing is typed.
 { gameType(GAME_HOTSEAT_NEW);bool const none=!DB.reset();assert(none&&!DB.isValid());(void)none;(void)shown(false);
   Labels::reset();Labels::noteOutcome(Labels::OUTCOME_USED_KEPT);
   { Untouched quiet;g_game.registerInDatabase();assert(quiet.still()&&store()=="-;-;-;2"); }
   Labels::apply(L"League",L"S 1",L"Final",Seed::SCOPE_ALL,NULL,NULL,NULL);size_t lines=gDLL->m_log.size();int const asserts=g_iFailedAsserts;
   g_game.registerInDatabase();
   assert(saidSince(lines)=="labels discarded: this game has no database"&&g_iFailedAsserts==asserts&&!DB.isValid()&&store()=="-;League|S 1|Final|2;-;3");
   assert(Labels::getLastOutcome()==Labels::OUTCOME_DISCARDED_NO_DATABASE&&!DB.isStatusPending()&&debugOutput().back()==lastLog());
   assert(has(lastLog(),", game type 6, image 0 bytes, hash 00000000, ")&&has(lastLog(),"rows Game|Participant|War -, SQLite error 0"));
   // (asked again: the store has nothing for it, and not a line)
   { Untouched quiet;g_game.registerInDatabase();assert(quiet.still()&&store()=="-;League|S 1|Final|2;-;3"); }
   // Kept values, and the mark "as XML", are nobody's loss: the slot is taken, nothing is said, what is typed keeps
   // waiting, and the outcome is what it was.
   Labels::apply(L"Typed",L"",L"",Seed::SCOPE_SEASON,NULL,NULL,NULL);Labels::keep(values("Kept","","",Seed::SCOPE_ALL));
   { Untouched quiet;g_game.registerInDatabase();assert(quiet.still()&&store()=="Typed|||0;Typed|||0;-;0"); }
   Labels::keepAsXML();
   { Untouched quiet;g_game.registerInDatabase();assert(quiet.still()&&store()=="Typed|||0;Typed|||0;-;0"); }
   lines=gDLL->m_log.size();g_game.registerInDatabase();assert(saidSince(lines)=="labels discarded: this game has no database"&&store()=="-;Typed|||0;-;3");
   gameType(GAME_SP_NEW);
   // (A single-player game whose database has been given up is such a game too.)
   labelDatabase(50);assert(DB.uninit());Labels::apply(L"Typed",L"",L"",Seed::SCOPE_SEASON,NULL,NULL,NULL);lines=gDLL->m_log.size();g_game.registerInDatabase();
   assert(saidSince(lines)=="labels discarded: this game has no database"&&store()=="-;Typed|||0;-;3"&&has(lastLog(),", game type 0, image 0 bytes, hash 00000000, ")); }
 // 2. A game that is not running (Regenerate Map in a game that has ended): its line, and then that of the labels.
 { const GameStateTypes states[]={GAMESTATE_EXTENDED,GAMESTATE_OVER};
   for(int k=0;k<2;k++)
   { g_game.m_eGameState=states[k];labelDatabase(51+k);Bytes const empty=imageOf(raw());Labels::reset();
     size_t lines=gDLL->m_log.size();g_game.registerInDatabase();assert(saidSince(lines)=="not registered: the game is not running"&&store()=="-;-;-;0");
     Labels::apply(L"League",L"S 1",L"Final",Seed::SCOPE_SERIES,NULL,NULL,NULL);lines=gDLL->m_log.size();int const asserts=g_iFailedAsserts;
     g_game.registerInDatabase();
     assert(saidSince(lines)=="not registered: the game is not running|labels discarded: the game is not running"&&store()=="-;League|S 1|Final|1;-;4");
     assert(Labels::getLastOutcome()==Labels::OUTCOME_DISCARDED_NOT_RUNNING&&g_iFailedAsserts==asserts&&DB.isValid()&&!game.isRegistered()&&imageOf(raw())==empty&&DB.getNumCommandsExecuted()==0&&silent());
     assert(logged("labels discarded: the game is not running: thread 1 (database opened by 1), game type 0, image ")&&debugOutput().back()==lastLog());
     // (kept values and the mark: taken without a word; what is typed keeps waiting)
     Labels::apply(L"Typed",L"",L"",Seed::SCOPE_SEASON,NULL,NULL,NULL);Labels::keep(values("Kept","","",Seed::SCOPE_ALL));
     lines=gDLL->m_log.size();g_game.registerInDatabase();assert(saidSince(lines)=="not registered: the game is not running"&&store()=="Typed|||0;Typed|||0;-;0");
     Labels::keepAsXML();
     lines=gDLL->m_log.size();g_game.registerInDatabase();assert(saidSince(lines)=="not registered: the game is not running"&&store()=="Typed|||0;Typed|||0;-;0");
     assert(imageOf(raw())==empty&&DB.getNumCommandsExecuted()==0&&silent());
     // (The state alone decides: the game that is running takes what is still waiting.)
     g_game.m_eGameState=GAMESTATE_ON;lines=gDLL->m_log.size();g_game.registerInDatabase();
     assert(saidSince(lines)=="labels: typed, 5|0|0 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="Typed|-|1"&&store()=="-;Typed|||0;-;1");(void)shown(false); } }
 // 3. A game that cannot be registered (a start turn that the table does not allow): the problem with SQLite's code,
 // as ever, and then the line of the labels, which takes nothing from the problem: not its code, not the screen.
 { labelDatabase(53);Labels::reset();g_game.m_iStartTurn=-1;size_t lines=gDLL->m_log.size();int asserts=g_iFailedAsserts;g_game.registerInDatabase();
   std::string const plain=saidSince(lines);
   assert(plain=="no database: the game could not be registered"&&g_iFailedAsserts==asserts+1&&!DB.isValid()&&store()=="-;-;-;0");(void)shown(true);
   labelDatabase(54);Labels::apply(L"League",L"S 1",L"Final",Seed::SCOPE_ALL,NULL,NULL,NULL);g_game.m_iStartTurn=-1;lines=gDLL->m_log.size();asserts=g_iFailedAsserts;g_game.registerInDatabase();
   assert(saidSince(lines)==plain+"|labels discarded: the game could not be registered"&&g_iFailedAsserts==asserts+1&&!DB.isValid()&&DB.m_sqlite==NULL&&store()=="-;League|S 1|Final|2;-;5");
   assert(Labels::getLastOutcome()==Labels::OUTCOME_DISCARDED_NOT_REGISTERED&&has(lineBefore(),", SQLite error 275\n")&&has(lastLog(),", SQLite error 0\n")&&debugOutput().back()==lastLog());
   assert(shown(true)=="SQLite: no database: the game could not be registered. Database out of use now (game type 0).| SQLite error 275 (constraint failed). One thread (1).");assert(silent());
   // (kept values and the mark: taken without a word; what is typed keeps waiting)
   labelDatabase(55);Labels::apply(L"Typed",L"",L"",Seed::SCOPE_SEASON,NULL,NULL,NULL);Labels::keep(values("Kept","","",Seed::SCOPE_ALL));g_game.m_iStartTurn=-1;
   lines=gDLL->m_log.size();g_game.registerInDatabase();assert(saidSince(lines)==plain&&store()=="Typed|||0;Typed|||0;-;0");(void)shown(true);
   labelDatabase(56);Labels::keepAsXML();g_game.m_iStartTurn=-1;
   lines=gDLL->m_log.size();g_game.registerInDatabase();assert(saidSince(lines)==plain&&store()=="Typed|||0;Typed|||0;-;0");(void)shown(true);
   g_game.m_iStartTurn=5; }
 // 4. A game that gives up its database after it has got its row has not used the labels that it took: here its
 // settings cannot be written (a trigger stands in for a full database). What was typed for it is given up like that
 // of a game that could not be registered, after the line of the problem and without a word on the screen.
 { const char* const NO_LABELS="CREATE TRIGGER NoLabels BEFORE UPDATE OF bUWAI ON GameSettings BEGIN SELECT RAISE(ABORT, 'refused'); END;";
   std::string const plain="given up: the game's settings could not be written";
   labelDatabase(57);assert(DB.exec(NO_LABELS));
   Labels::apply(L"League",L"",L"",Seed::SCOPE_SEASON,NULL,NULL,NULL);size_t lines=gDLL->m_log.size();int asserts=g_iFailedAsserts;g_game.registerInDatabase();
   assert(saidSince(lines)==plain+"|labels discarded: the game could not be registered"&&g_iFailedAsserts==asserts+1&&!DB.isValid()&&store()=="-;League|||0;-;5");
   assert(Labels::getLastOutcome()==Labels::OUTCOME_DISCARDED_NOT_REGISTERED);
   assert(has(shown(true),"SQLite: given up: the game's settings could not be written. Database out of use now (game type 0).| SQLite error 1811 (constraint failed)."));assert(silent());
   // (kept values: taken without a word, and what is typed keeps waiting; nothing in the store: the problem alone)
   labelDatabase(58);assert(DB.exec(NO_LABELS));Labels::reset();Labels::apply(L"Typed",L"",L"",Seed::SCOPE_SEASON,NULL,NULL,NULL);Labels::keep(values("Kept","","",Seed::SCOPE_ALL));
   lines=gDLL->m_log.size();g_game.registerInDatabase();assert(saidSince(lines)==plain&&!DB.isValid()&&store()=="Typed|||0;Typed|||0;-;0");(void)shown(true);
   labelDatabase(59);assert(DB.exec(NO_LABELS));Labels::reset();
   lines=gDLL->m_log.size();g_game.registerInDatabase();assert(saidSince(lines)==plain&&!DB.isValid()&&store()=="-;-;-;0");(void)shown(true);
   // A Match does not make up for labels that were refused: its command is not sent after a command that has failed,
   // and the game gives up its database as it does without a Match (the XML's, and a typed one).
   labelDatabase(59);assert(DB.exec(NO_LABELS));defineText("SQL_ARCHIVE_MATCH","Final");
   lines=gDLL->m_log.size();asserts=g_iFailedAsserts;g_game.registerInDatabase();assert(saidSince(lines)==plain&&g_iFailedAsserts==asserts+1&&!DB.isValid()&&store()=="-;-;-;0");(void)shown(true);
   undefine("SQL_ARCHIVE_MATCH");
   labelDatabase(59);assert(DB.exec(NO_LABELS));Labels::apply(L"League",L"",L"Final",Seed::SCOPE_SEASON,NULL,NULL,NULL);
   lines=gDLL->m_log.size();asserts=g_iFailedAsserts;g_game.registerInDatabase();
   assert(saidSince(lines)==plain+"|labels discarded: the game could not be registered"&&g_iFailedAsserts==asserts+1&&!DB.isValid()&&store()=="-;League||Final|0;-;5");(void)shown(true);
   Labels::reset(); }
 // XANA: 01-01-2027 (Claude) 5. A game that gives up its database before it gets to its settings: the row of one
 // of its participants cannot be written (the key of that leader is not UTF-8). The line of the problem, and then
 // that of the labels: what was typed for the game is given up like that of a game that could not be registered, the
 // outcome says so, and nothing waits. Kept values are taken without a word: the slot is empty afterwards, and what
 // is typed waits on. With nothing in the store: the problem alone.
 { std::string const plain="given up: a participant's row could not be written";
   g_testPlayers.push_back(CvPlayer(7,5,5,true,false,false));
   labelDatabase(61);Labels::reset();Labels::apply(L"League",L"S 1",L"Final",Seed::SCOPE_ALL,NULL,NULL,NULL);size_t lines=gDLL->m_log.size();int const asserts=g_iFailedAsserts;g_game.registerInDatabase();
   assert(saidSince(lines)==plain+"|labels discarded: the game could not be registered"&&g_iFailedAsserts==asserts+2&&!DB.isValid()&&DB.m_sqlite==NULL&&store()=="-;League|S 1|Final|2;-;5");
   assert(Labels::getLastOutcome()==Labels::OUTCOME_DISCARDED_NOT_REGISTERED&&!Labels::isTypedWaiting()&&!g_game.isGameLabelsPending()&&g_game.getGameLabelOutcome()==5&&debugOutput().back()==lastLog());
   assert(has(shown(true),"SQLite: given up: a participant's row could not be written. Database out of use now (game type 0)."));assert(silent());
   labelDatabase(62);Labels::reset();Labels::apply(L"Typed",L"",L"",Seed::SCOPE_SEASON,NULL,NULL,NULL);Labels::keep(values("Kept","K","Semi",Seed::SCOPE_ALL));assert(Labels::isKeptArmed());
   lines=gDLL->m_log.size();g_game.registerInDatabase();assert(saidSince(lines)==plain&&!DB.isValid()&&!Labels::isKeptArmed()&&store()=="Typed|||0;Typed|||0;-;0");(void)shown(true);
   labelDatabase(63);Labels::reset();lines=gDLL->m_log.size();g_game.registerInDatabase();assert(saidSince(lines)==plain&&!DB.isValid()&&store()=="-;-;-;0");(void)shown(true);
   g_testPlayers.pop_back();
   // (without that participant, the game of the same number is registered, and takes what is still waiting)
   Labels::apply(L"Typed",L"",L"",Seed::SCOPE_SEASON,NULL,NULL,NULL);assert(labelGame(63)=="labels: typed, 5|0|0 bytes, scope SEASON|"+PLAIN&&store()=="-;Typed|||0;-;1");(void)shown(false);Labels::reset(); }
 // 6. A scenario is a new single-player game like any other (GAME_SP_SCENARIO; the cases above are all of
 // GAME_SP_NEW): what was typed is taken exactly as there, once, with the same lines, the same labels and Match on
 // record, the same scope, as many commands and the same outcome. The row says that it is a scenario.
 { const GameType kinds[]={GAME_SP_NEW,GAME_SP_SCENARIO};const char* const types[]={", game type 0, ",", game type 1, "};
   for(int k=0;k<2;k++)
   { gameType(kinds[k]);Labels::reset();Labels::apply(L"Typed One",L" T2 ",L"Final",Seed::SCOPE_SERIES,"Xml Series","Xml Season",NULL);
     assert(labelGame(64)=="labels: typed, 9|2|5 bytes, scope SERIES|"+PLAIN&&text(LABELS)=="Typed One|T2|1"&&text(MATCH)=="Final"&&scopeText()=="SERIES:0"&&DB.getNumCommandsExecuted()==commands+1);
     assert(store()=="-;Typed One|T2|Final|1;-;1"&&Labels::getLastOutcome()==Labels::OUTCOME_USED_TYPED&&text("SELECT bScenario FROM GameSettings;")==(k==0?"0":"1")&&has(lastLog(),types[k]));
     assert(has(shown(false),"SQLite: game registered (labels: typed). Database on: schema "));
     assert(labelGame(65)==PLAIN&&text(LABELS)=="Xml Series|Xml Season|1"&&text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==commands&&store()=="-;Typed One|T2|Final|1;-;1");
     assert(has(shown(false),"SQLite: game registered (labels: XML). Database on: schema ")); }
   gameType(GAME_SP_NEW);Labels::reset(); }
 // 7. A game that gives up its database AFTER its labels were written. Two teams have met before the setup, and the
 // row of their contact cannot be written (a trigger stands in for a full database). The line of the labels, which
 // were written by then, and then that of the problem; the outcome stays "typed labels were used", and the game has
 // no database. That is pinned here as it is built. The rule of the design note: typed labels count as given up only
 // if the database is given up BEFORE they are written (a participant's row or the settings: cases 4 and 5 above).
 { const char* const NO_CONTACT="CREATE TRIGGER NoContact BEFORE INSERT ON Contact BEGIN SELECT RAISE(ABORT, 'refused'); END;";
   std::vector<CvTeam> const before(g_testTeams,g_testTeams+MAX_TEAMS);teams();met(0,1,3);
   labelDatabase(66);assert(DB.exec(NO_CONTACT));Labels::reset();Labels::apply(L"League",L"S 1",L"Final",Seed::SCOPE_ALL,NULL,NULL,NULL);
   size_t const lines=gDLL->m_log.size();int const asserts=g_iFailedAsserts;g_game.registerInDatabase();
   assert(saidSince(lines)=="labels: typed, 6|3|5 bytes, scope ALL|given up: a contact could not be recorded"&&g_iFailedAsserts==asserts+1&&!DB.isValid()&&DB.m_sqlite==NULL);
   assert(store()=="-;League|S 1|Final|2;-;1"&&Labels::getLastOutcome()==Labels::OUTCOME_USED_TYPED&&g_game.getGameLabelOutcome()==1&&!Labels::isTypedWaiting());
   assert(shown(true)=="SQLite: given up: a contact could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed). One thread (1).");assert(silent());
   // (the same game without the trigger: its labels, its contact and its registration)
   Labels::apply(L"League",L"S 1",L"Final",Seed::SCOPE_ALL,NULL,NULL,NULL);
   assert(labelGame(66)=="labels: typed, 6|3|5 bytes, scope ALL|contact: slot 0 and 1, turn 3|"+PLAIN&&text(LABELS)=="League|S 1|1"&&text("SELECT count(*) FROM Contact;")=="1"&&store()=="-;League|S 1|Final|2;-;1");(void)shown(false);
   for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i]=before[i];
   Labels::reset(); }

 // A game that has its row takes nothing: asked again (it is not, but a savegame brings its rows along), it leaves
 // the store as it is, typed values, kept ones and the outcome.
 { Labels::reset();assert(labelGame(60)==PLAIN);(void)shown(false);
   Labels::apply(L"Typed",L"T",L"M",Seed::SCOPE_ALL,NULL,NULL,NULL);Labels::keep(values("Kept","K","",Seed::SCOPE_SERIES));Labels::noteOutcome(Labels::OUTCOME_DISCARDED_NOT_RUNNING);
   { Untouched registered;g_game.registerInDatabase();assert(registered.still()&&store()=="Typed|T|M|2;Typed|T|M|2;kept;4"&&text(LABELS)=="Xml Series|Xml Season|1"); }
   // (also while it is not running: it has its row)
   g_game.m_eGameState=GAMESTATE_OVER;{ Untouched registered;g_game.registerInDatabase();assert(registered.still()&&store()=="Typed|T|M|2;Typed|T|M|2;kept;4"); }g_game.m_eGameState=GAMESTATE_ON;
   assert(taken()=="KEPT:Kept|K||1"&&taken()=="TYPED:Typed|T|M|2"&&taken()=="XML"); }
 // A savegame that is loaded takes nothing either. One from before the settings existed gets its settings row when
 // it has been read (CvGame::completeDatabase), with the labels of the XML as it is then: what is typed, and what
 // is kept, keeps waiting for a new game, no line speaks of labels, and the outcome is what it was.
 { oldPlayers();assert(load(section(imageOfVersion(2),5,7u)));assert(text("SELECT count(*) FROM GameSettings;")=="0");
   Labels::apply(L"Typed",L"T",L"M",Seed::SCOPE_ALL,"Xml Series","Xml Season",NULL);Labels::keep(values("Kept","K","",Seed::SCOPE_SERIES));
   size_t const lines=gDLL->m_log.size();int const asserts=g_iFailedAsserts;g_game.completeDatabase();
   assert(DB.isValid()&&g_iFailedAsserts==asserts&&text(LABELS)=="Xml Series|Xml Season|1"&&store()=="Typed|T|M|2;Typed|T|M|2;kept;0");
   assert(has(saidSince(lines),"savegame of schema version 2 completed")&&!has(saidSince(lines),"labels"));
   { Untouched loaded;g_game.registerInDatabase();g_game.completeDatabase();assert(loaded.still()&&store()=="Typed|T|M|2;Typed|T|M|2;kept;0"); }
   (void)shown(false,true);
   // (and with the mark "as XML" in the kept slot)
   assert(load(section(imageOfVersion(2),5,7u)));Labels::apply(L"Typed",L"T",L"M",Seed::SCOPE_ALL,"Xml Series","Xml Season",NULL);Labels::keepAsXML();
   g_game.completeDatabase();assert(text(LABELS)=="Xml Series|Xml Season|1"&&store()=="Typed|T|M|2;Typed|T|M|2;kept;0");(void)shown(false,true); }
 g_game.m_eGameState=GAMESTATE_ON;g_game.m_iStartTurn=0;g_game.m_iTurn=1;defaultSettings();noArchive();defineInt("SQL_ARCHIVE_WRITE",0);testDatabasePath=":memory:";Labels::reset();
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"typed labels when a game is set up: in place of the XML's and once, empty and NONE, an untouched box, kept values and the mark \"as XML\", the scope of the seed, "
   "the lines and the screen (the longest line whole), given up without a database, in a game that is not running, in one that cannot be registered "
   "and in one that gives up its database before they are written (its settings, a participant's row) but not after (a contact), taken by a scenario as by a new game, "
   "not taken by a game that has its row or by a savegame; the Match typed, kept, emptied over the XML's, and in the archive file: passed\n";
}
// XANA: 01-01-2027 Game labels typed in the game (Claude)

// XANA: 01-01-2027 Game labels typed in the game (Claude)
// The Match and the savegames of earlier schema versions. The step that adds its column is the newest: every
// earlier image gets the column, empty, when it is loaded, and the note of its upgrade when the game completes its
// record. A game that has its settings keeps them: no Match is written into it, whatever the XML says by then (a
// game keeps the labels it was set up with). A savegame from before the settings existed gets its settings at
// that load, with the labels that the XML has then, the Match among them.
static const char* const OLD_SETTINGS="INSERT INTO GameSettings (iSingleton, iModID, szModName, szSeries, szSeason, szHandicapKey, szAIHandicapKey, szWorldSizeKey, szClimateKey, "
  "szSeaLevelKey, szStartEraKey, szGameSpeedKey, szCalendarKey, iStartYear, szMapScriptName, iMapWidth, iMapHeight, iMaxTurns, bScenario, bUWAI, iMajorCivsAtStart) "
  "VALUES (1, 14223, 'Test Mod', 'Old Series', 'Old Season', 'HANDICAP_NOBLE', 'HANDICAP_DEITY', 'WORLDSIZE_STANDARD', 'CLIMATE_TEMPERATE', 'SEALEVEL_MEDIUM', 'ERA_ANCIENT', "
  "'GAMESPEED_NORMAL', 'CALENDAR_DEFAULT', -4000, 'Pangaea.py', 84, 52, 500, 0, 1, 3);";
// What a connection of its own finds in an image
static std::string inImage(const Bytes& image,const char* sql)
{ sqlite3* db=NULL;int rc=sqlite3_open(":memory:",&db);assert(rc==SQLITE_OK);
  unsigned char* p=static_cast<unsigned char*>(sqlite3_malloc64(image.size()));assert(p!=NULL);std::memcpy(p,image.data(),image.size());
  rc=sqlite3_deserialize(db,"main",p,static_cast<sqlite3_int64>(image.size()),static_cast<sqlite3_int64>(image.size()),SQLITE_DESERIALIZE_FREEONCLOSE);assert(rc==SQLITE_OK);
  std::string const found=textAt(db,sql);rc=sqlite3_close(db);assert(rc==SQLITE_OK);(void)rc;return found; }
static const char* const HAS_MATCH="SELECT count(*) FROM pragma_table_info('GameSettings') WHERE name = 'szMatch';";
static void matchUpgrades()
{
 gameType(GAME_SP_NEW);defaultSettings();defineInt("SAVE_VERSION",14223);GC.getInitCore().m_szMapScriptName=L"Pangaea.py";
 defineText("SQL_ARCHIVE_SERIES","Xml Series");defineText("SQL_ARCHIVE_MATCH","Xml Match");
 std::string const oldRow="1|14223|Test Mod|Old Series|Old Season|HANDICAP_NOBLE|HANDICAP_DEITY|WORLDSIZE_STANDARD|CLIMATE_TEMPERATE|SEALEVEL_MEDIUM|ERA_ANCIENT|GAMESPEED_NORMAL|CALENDAR_DEFAULT|-4000|Pangaea.py|84|52|500|0|1|3";
 newGame();std::string const fresh=text(SCHEMA);int withSettings=0;
 // (In a new game's database the column is the last of its table, as it is after an upgrade: its step is the newest.)
 assert(text(HAS_MATCH)=="1"&&text("SELECT name FROM pragma_table_info('GameSettings') ORDER BY cid DESC LIMIT 1;")=="szMatch");
 for(int v=3;v<SQL_SCHEMA_VERSION;v++)
 { // A savegame of a version that has the settings (3 and later), with its settings row: the image has no such column.
   Bytes const old=withSql(imageOfVersion(v),OLD_SETTINGS);assert(inImage(old,HAS_MATCH)=="0");
   // Loaded: upgraded, the column is there and empty, and the row is what it was. Not a command yet.
   oldPlayers();assert(load(section(old,6,7u)));
   { std::ostringstream said;said<<"loaded and upgraded from version "<<v<<": thread 1";assert(logged(said.str().c_str())); }
   assert(text("PRAGMA user_version;")==ver()&&text(SCHEMA)==fresh&&DB.getLoadedVersion()==v&&text(SETTINGS)==oldRow&&text(MATCH_TYPE)=="null"&&matchOf().empty());
   assert(DB.getNumCommandsExecuted()==6&&DB.getCommandDigest()==7u&&text(UPGRADES).empty()&&text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
   // The game completes its record: the note of the upgrade, and what this image of the test lacks besides (four
   // names, and who plays slot 0). Its settings are recorded: no command for them, and none for a Match, although
   // the XML has one by now.
   int const asserts=g_iFailedAsserts;g_game.completeDatabase();assert(DB.isValid()&&g_iFailedAsserts==asserts);
   { std::ostringstream row;row<<v<<">"<<SQL_SCHEMA_VERSION<<":150";assert(text(UPGRADES)==row.str()); }
   assert(DB.getNumCommandsExecuted()==6+1+4+1&&text(SETTINGS)==oldRow&&text(MATCH_TYPE)=="null"&&matchOf().empty());(void)shown(false,true);
   // Saved, it is a savegame of this version, with the column and without a Match; loaded, it gets nothing more.
   { FDataStreamBase out;DB.saveImage(&out);out.Write(SENTINEL);Bytes const image=imageOf(raw());
     assert(load(out.bytes()));assert(logged("loaded: thread 1")&&DB.getLoadedVersion()==SQL_SCHEMA_VERSION&&imageOf(raw())==image&&text(MATCH_TYPE)=="null");
     Untouched loaded;g_game.completeDatabase();assert(loaded.still());(void)shown(false,true); }
   // (The command of the Match runs on an upgraded image as on a new one.)
   oldPlayers();assert(load(section(old,6,7u)));assert(SQLSettingsData().setMatch("Late")&&text(MATCH)=="Late"&&text(SETTINGS)==oldRow&&DB.getNumCommandsExecuted()==7);(void)shown(false,true);
   withSettings++; }
 assert(withSettings==SQL_SCHEMA_VERSION-3);
 // A savegame from before the settings existed (versions 1 and 2) gets its settings when it has been loaded, with
 // the labels of the XML as it is then: its Match too, one command more than without one.
 for(int v=1;v<3;v++)
 { oldPlayers();assert(load(section(imageOfVersion(v),5,7u)));g_game.completeDatabase();
   assert(text(LABELS)=="Xml Series|-|1"&&text(MATCH)=="Xml Match"&&DB.getNumCommandsExecuted()==5+1+4+10+1+4+1);(void)shown(false,true);
   undefine("SQL_ARCHIVE_MATCH");oldPlayers();assert(load(section(imageOfVersion(v),5,7u)));g_game.completeDatabase();
   assert(text(LABELS)=="Xml Series|-|1"&&text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==5+1+4+10+4+1);(void)shown(false,true);
   defineText("SQL_ARCHIVE_MATCH","Xml Match"); }
 // An ended game of the version before this one, with everything that it recorded, as that DLL saved it: loaded
 // by this DLL, completed and then archived (the second chance), it is in the file without a Match and with the
 // note of its upgrade. Made here by this DLL's own functions, and then set back by one version: the column
 // dropped, the version lowered. (What the steps of the version before make is what is left: the image is accepted.)
 { testDatabasePath=ARCHIVE;Facts const retired={ true,"",-1,1,false,true,false,"" };
   undefine("SQL_ARCHIVE_MATCH");historyGame();g_game.m_iTurn=210;finishGame(retired);assert(SQLGameData().isEnded()&&!isFile(ARCHIVE)&&inImage(imageOf(raw()),HAS_MATCH)=="1");
   defineText("SQL_ARCHIVE_MATCH","Xml Match");undefine("SQL_ARCHIVE_WRITE");
   std::ostringstream back;back<<"ALTER TABLE GameSettings DROP COLUMN szMatch; PRAGMA user_version = "<<(SQL_SCHEMA_VERSION-1)<<";";
   Bytes const before=withSql(imageOf(raw()),back.str().c_str());int const commands=DB.getNumCommandsExecuted();unsigned const digest=DB.getCommandDigest();
   assert(inImage(before,HAS_MATCH)=="0");
   noArchive();g_game.m_iTurn=300;g_game.m_eGameState=GAMESTATE_OVER;assert(readSavegame(section(before,commands,digest)));
   assert(DB.getLoadedVersion()==SQL_SCHEMA_VERSION-1&&text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==commands+1);
   { std::ostringstream row;row<<(SQL_SCHEMA_VERSION-1)<<">"<<SQL_SCHEMA_VERSION<<":300";assert(text(UPGRADES)==row.str()); }
   fileHasGame();(void)shown(false);
   { std::ostringstream row;row<<"Xml Series|-|-|null|"<<SQL_SCHEMA_VERSION<<"|"<<SQL_SCHEMA_VERSION<<">"<<(SQL_SCHEMA_VERSION-1)<<">300";
     assert(archived("SELECT ifnull(szSeries, '-') || '|' || ifnull(szSeason, '-') || '|' || ifnull(szMatch, '-') || '|' || typeof(szMatch) || '|' || iGameSchemaVersion || '|' || "
       "(SELECT group_concat(iToVersion || '>' || iFromVersion || '>' || iTurn, ',') FROM SchemaUpgrade) FROM Game;")==row.str()); }
   noArchive();g_game.m_eGameState=GAMESTATE_ON;defineInt("SQL_ARCHIVE_WRITE",0);testDatabasePath=":memory:"; }
 g_game.m_iTurn=1;defaultSettings();assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"the Match and savegames of earlier schema versions: the column empty after the upgrade, no Match for a game that has its settings, "
   "the XML's Match for one from before the settings, an ended game of the version before in the archive file: passed\n";
}
// XANA: 01-01-2027 Game labels typed in the game (Claude)

// XANA: 01-01-2027 Game labels typed in the game (Claude)
// Regenerate Map. A game whose map the player regenerates stays that player's game: the game that is registered in
// its place has the labels, the Match and the scope of the seed that the old one had on record, whatever the XML says
// by then, and says "labels: kept"; labels that were typed in the meantime keep waiting for the next new game.
// CvGame::keepGameLabels, compiled here, hands the values to the kept slot of the store. CvGame::regenerateMap, which
// calls it, is not compiled here (tests/test_regenerated_sessions.py compiles it against spies, and the driver pins
// its text), so these cases do with the game's records what that function does, in its order.
// The start of a regeneration: one by the player keeps the game's labels; then the history is cleared and a valid
// database is reset (the news of the reset is taken off the screen, where it is a major event under AI Auto Play).
static void regenerationStarts(bool byPlayer)
{ if(byPlayer) g_game.keepGameLabels();
  g_game.clearLoopHistory();
  if(DB.isValid()) { bool const ok=DB.reset()&&DB.isValid();assert(ok);(void)ok;(void)shown(false,GET_PLAYER(g_game.getActivePlayer()).isHumanDisabled()); } }
// Its end: final initialization asks for the registration, and a regeneration by the player then drops whatever is
// still kept. (The automated one returns before that: the EXE ends the setup, which is the registration alone.)
// Games of the same number have the same ID, as those of labelGame. Returns the lines that the registration has logged.
static std::string regenerationEnds(int number,bool byPlayer=true)
{ g_clock.dwLowDateTime=5000u+static_cast<unsigned>(number);g_game.m_iStartTurn=5;g_game.m_iTurn=5;size_t const lines=gDLL->m_log.size();
  g_game.registerInDatabase();if(byPlayer) Labels::dropKept();return saidSince(lines); }
static std::string regenerated(int number) { regenerationStarts(true);return regenerationEnds(number); }
// What the game would hand on now: the kept slot after keepGameLabels, taken by hand ("XML": the mark). Nothing is
// written for the question, and what is typed, what was used last and the outcome are as they were.
static std::string handedOn()
{ std::string const typed=typedSlot(),last=lastUsed();Labels::OutcomeTypes const outcome=Labels::getLastOutcome();assert(!Labels::isKeptArmed());
  { Untouched none;g_game.keepGameLabels();assert(none.still()); }
  assert(Labels::isKeptArmed()&&typedSlot()==typed&&lastUsed()==last&&Labels::getLastOutcome()==outcome);
  Labels::SourceTypes source=Labels::SOURCE_TYPED;Values v=values("mark","mark","mark",77);
  { Untouched none;source=Labels::take(v);assert(none.still()); }
  assert(!Labels::isKeptArmed()&&typedSlot()==typed&&lastUsed()==last&&Labels::getLastOutcome()==outcome&&source!=Labels::SOURCE_TYPED);
  if(source==Labels::SOURCE_XML) { assert(said(v)==MARK);return "XML"; }
  return said(v); }
static void labelsAtRegeneration()
{
 gameType(GAME_SP_NEW);defaultSettings();undefine("SQL_ARCHIVE_SEED_GAMES");undefine("SQL_ARCHIVE_SEED_MIN_TURNS");undefine("SQL_ARCHIVE_SEED_SCOPE");
 testDatabasePath=ARCHIVE;noArchive();SQLGameData game;
 std::string const PLAIN="seed: none (no archive file)|game registered";   // what a registration logs while there is no archive file
 (void)seededGame(92);(void)shown(false);                                  // (the players of these games; the store as at the start)

 // A game that was set up with the labels, the Match and the scope of the XML. Then the XML changes, all four.
 defineText("SQL_ARCHIVE_SERIES","Xml Series");defineText("SQL_ARCHIVE_SEASON","Xml Season");defineText("SQL_ARCHIVE_MATCH","Xml Match");defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");
 assert(labelGame(0)==PLAIN&&text(LABELS)=="Xml Series|Xml Season|1"&&text(MATCH)=="Xml Match"&&scopeText()=="SERIES:0"&&store()=="-;-;-;0");(void)shown(false);
 int const commands=DB.getNumCommandsExecuted();unsigned const digest=DB.getCommandDigest();Bytes const image=imageOf(raw());std::string const id=game.queryGameID().c_str(),row=text(SETTINGS);
 defineText("SQL_ARCHIVE_SERIES","Other Series");defineText("SQL_ARCHIVE_SEASON","Other Season");defineText("SQL_ARCHIVE_MATCH","Other Match");defineText("SQL_ARCHIVE_SEED_SCOPE","ALL");
 // What it hands on is what it has on record: its row's labels and Match, and the scope that its seed was asked with.
 assert(handedOn()=="Xml Series|Xml Season|Xml Match|1"&&store()=="-;-;-;0"&&silent());
 // The map is regenerated. The new game has what the old one had, says so in the log (source, bytes and scope, never
 // a text) and on the screen, and the outcome is "kept". Set up at the same moment as the old game, it is that game
 // byte for byte: the same ID, the same image after the same commands, as if the XML had never changed.
 assert(regenerated(0)=="labels: kept, 10|10|9 bytes, scope SERIES|"+PLAIN);
 assert(text(LABELS)=="Xml Series|Xml Season|1"&&text(MATCH)=="Xml Match"&&text(SETTINGS)==row&&scopeText()=="SERIES:0"&&g_game.getLoopHistoryState()=="NO_FILE");
 assert(store()=="-;-;-;2"&&Labels::getLastOutcome()==Labels::OUTCOME_USED_KEPT);
 assert(game.queryGameID()==id.c_str()&&imageOf(raw())==image&&DB.getCommandDigest()==digest&&DB.getNumCommandsExecuted()==commands);
 assert(shown(false)=="SQLite: game registered (labels: kept). Database on: schema "+ver()+", game "+id+", 4 participants, "+num(commands)+" commands."+nowSaid());assert(silent());
 for(size_t i=gDLL->m_log.size()-3;i<gDLL->m_log.size();i++) assert(!has(gDLL->m_log[i],"Xml")&&!has(gDLL->m_log[i],"Other"));
 // Regenerated again, it is another game (another ID) with the same labels: each game hands on what it got.
 assert(regenerated(1)=="labels: kept, 10|10|9 bytes, scope SERIES|"+PLAIN&&game.queryGameID()!=id.c_str()&&text(SETTINGS)==row&&scopeText()=="SERIES:0"&&store()=="-;-;-;2");(void)shown(false);
 // The next new game is the XML's, as the XML is by then: what was kept was for the regenerated game alone.
 assert(labelGame(2)==PLAIN&&text(LABELS)=="Other Series|Other Season|1"&&text(MATCH)=="Other Match"&&scopeText()=="ALL:0"&&store()=="-;-;-;2");
 assert(has(shown(false),"SQLite: game registered (labels: XML). Database on: schema "));
 // A game without labels and without a Match stays one, whatever the XML has by then: kept values that are no labels.
 // (One command fewer than the games above: there is no Match to write.)
 { undefine("SQL_ARCHIVE_SERIES");undefine("SQL_ARCHIVE_SEASON");undefine("SQL_ARCHIVE_MATCH");undefine("SQL_ARCHIVE_SEED_SCOPE");
   assert(labelGame(3)==PLAIN&&text(LABELS)=="-|-|1"&&text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==commands-1);(void)shown(false);
   Bytes const bare=imageOf(raw());
   defineText("SQL_ARCHIVE_SERIES","Other Series");defineText("SQL_ARCHIVE_SEASON","Other Season");defineText("SQL_ARCHIVE_MATCH","Other Match");defineText("SQL_ARCHIVE_SEED_SCOPE","ALL");
   assert(handedOn()=="|||0");
   assert(regenerated(3)=="labels: kept, 0|0|0 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="-|-|1"&&text(MATCH_TYPE)=="null"&&scopeText()=="SEASON:0"&&imageOf(raw())==bare&&DB.getNumCommandsExecuted()==commands-1);
   assert(has(shown(false),"SQLite: game registered (labels: kept). Database on: schema ")); }
 // XANA: 01-01-2027 (Claude) The same under the XML as it is shipped, whose two labels are the word NONE. The game has
 // no label on record, and the game that is registered in its place has none either: the same ID, the same rows and
 // the same image after as many commands, and "kept" in the log and on the screen. One thing is not the same, the
 // digest of its commands (a savegame has it, and so has every line of the log): the first registration handed the
 // XML's word NONE to the command of the labels, and this one hands it the empty text that the row gives for no
 // label. Both are stored as no label, and the digest covers what a command is handed. (It is the digest of the
 // game that an XML without the two entries gives.)
 { defineText("SQL_ARCHIVE_SERIES","NONE");defineText("SQL_ARCHIVE_SEASON","NONE");undefine("SQL_ARCHIVE_MATCH");undefine("SQL_ARCHIVE_SEED_SCOPE");
   assert(labelGame(12)==PLAIN&&text(LABELS)=="-|-|1"&&text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==commands-1&&store()=="-;-;-;2");(void)shown(false);
   Bytes const noneImage=imageOf(raw());unsigned const noneDigest=DB.getCommandDigest();std::string const noneRow=text(SETTINGS),noneID=game.queryGameID().c_str();
   assert(handedOn()=="|||0");
   assert(regenerated(12)=="labels: kept, 0|0|0 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="-|-|1"&&text(SETTINGS)==noneRow&&imageOf(raw())==noneImage&&DB.getNumCommandsExecuted()==commands-1);
   assert(game.queryGameID()==noneID.c_str()&&store()=="-;-;-;2"&&scopeText()=="SEASON:0");
   unsigned const keptDigest=DB.getCommandDigest();assert(keptDigest!=noneDigest);
   assert(shown(false)=="SQLite: game registered (labels: kept). Database on: schema "+ver()+", game "+noneID+", 4 participants, "+num(commands-1)+" commands."+nowSaid());assert(silent());
   undefine("SQL_ARCHIVE_SERIES");undefine("SQL_ARCHIVE_SEASON");
   assert(labelGame(12)==PLAIN&&imageOf(raw())==noneImage&&DB.getCommandDigest()==keptDigest&&DB.getNumCommandsExecuted()==commands-1);(void)shown(false); }
 // The labels are kept as they are stored: those of an XML text keep their blanks and the '?' of a byte that is not
 // ASCII, and a label that is the word NONE with a blank is that label.
 { defineText("SQL_ARCHIVE_SERIES","Liga ");defineText("SQL_ARCHIVE_SEASON","  Fr\xFChjahr 1");defineText("SQL_ARCHIVE_MATCH","NONE ");undefine("SQL_ARCHIVE_SEED_SCOPE");
   assert(labelGame(4)==PLAIN&&text(LABELS)=="Liga |  Fr?hjahr 1|1"&&text(MATCH)=="NONE ");(void)shown(false);
   Bytes const blanks=imageOf(raw());unsigned const blanksDigest=DB.getCommandDigest();
   defineText("SQL_ARCHIVE_SERIES","Xml Series");defineText("SQL_ARCHIVE_SEASON","Xml Season");undefine("SQL_ARCHIVE_MATCH");
   assert(handedOn()=="Liga |  Fr?hjahr 1|NONE |0");
   assert(regenerated(4)=="labels: kept, 5|12|5 bytes, scope SEASON|"+PLAIN&&text(LABELS)=="Liga |  Fr?hjahr 1|1"&&text(MATCH)=="NONE "&&imageOf(raw())==blanks&&DB.getCommandDigest()==blanksDigest);(void)shown(false); }

 // Labels, a Match and a scope that were typed for a game are that game's, and stay with it when its map is
 // regenerated. Other labels that were typed since then are not for it: they wait, through any number of
 // regenerations, for the next new game. (Apply has put the outcome back to "nothing to tell"; it says "kept" then.)
 { Labels::apply(L"Typed Series",L"T 2",L"Final",Seed::SCOPE_ALL,"Xml Series","Xml Season",NULL);
   assert(labelGame(5)=="labels: typed, 12|3|5 bytes, scope ALL|"+PLAIN&&store()=="-;Typed Series|T 2|Final|2;-;1");(void)shown(false);
   Bytes const typedImage=imageOf(raw());
   Labels::apply(L"Next",L"N",L"",Seed::SCOPE_SERIES,"Xml Series","Xml Season",NULL);assert(store()=="Next|N||1;Next|N||1;-;0");
   assert(handedOn()=="Typed Series|T 2|Final|2"&&store()=="Next|N||1;Next|N||1;-;0");
   assert(regenerated(5)=="labels: kept, 12|3|5 bytes, scope ALL|"+PLAIN&&text(LABELS)=="Typed Series|T 2|1"&&text(MATCH)=="Final"&&scopeText()=="ALL:0"&&imageOf(raw())==typedImage);
   assert(store()=="Next|N||1;Next|N||1;-;2"&&has(shown(false),"SQLite: game registered (labels: kept). Database on: schema "));
   assert(regenerated(6)=="labels: kept, 12|3|5 bytes, scope ALL|"+PLAIN&&text(LABELS)=="Typed Series|T 2|1"&&text(MATCH)=="Final"&&scopeText()=="ALL:0"&&store()=="Next|N||1;Next|N||1;-;2");(void)shown(false);
   assert(labelGame(7)=="labels: typed, 4|1|0 bytes, scope SERIES|"+PLAIN&&text(LABELS)=="Next|N|1"&&text(MATCH_TYPE)=="null"&&scopeText()=="SERIES:0"&&store()=="-;Next|N||1;-;1");(void)shown(false); }

 // Also after a load. A savegame has the labels and the Match in its game's settings row and the scope in its
 // history; the store is as it is when the process starts, and the XML says something else.
 { Labels::apply(L"Saved Series",L"S 3",L"Semi",Seed::SCOPE_SERIES,NULL,NULL,NULL);
   assert(labelGame(8)=="labels: typed, 12|3|4 bytes, scope SERIES|"+PLAIN);Bytes const save=historySection();
   restoreHistory(save);g_game.completeDatabase();(void)shown(false);
   assert(DB.getLoadedVersion()==SQL_SCHEMA_VERSION&&store()=="-;-;-;0"&&text(LABELS)=="Saved Series|S 3|1"&&scopeText()=="SERIES:0");
   assert(handedOn()=="Saved Series|S 3|Semi|1");
   assert(regenerated(9)=="labels: kept, 12|3|4 bytes, scope SERIES|"+PLAIN&&text(LABELS)=="Saved Series|S 3|1"&&text(MATCH)=="Semi"&&scopeText()=="SERIES:0");
   assert(DB.getLoadedVersion()==0&&store()=="-;-;-;2"&&has(shown(false),"SQLite: game registered (labels: kept). Database on: schema "));
   // (Loaded again and regenerated while labels are waiting for a new game: they go on waiting.)
   restoreHistory(save);(void)shown(false);Labels::apply(L"Next",L"",L"",Seed::SCOPE_ALL,NULL,NULL,NULL);
   assert(regenerated(10)=="labels: kept, 12|3|4 bytes, scope SERIES|"+PLAIN&&text(LABELS)=="Saved Series|S 3|1"&&store()=="Next|||2;Next|||2;-;2");(void)shown(false);Labels::reset(); }
 // A savegame from before the seed and before the Match (schema version 3) that has its settings row: the labels
 // of the row and no Match, whatever the XML has; and, as its game never asked for a seed (the state of its
 // history is empty), the scope that the XML has now, which is what a new game would ask with.
 { defineText("SQL_ARCHIVE_MATCH","Xml Match");defineText("SQL_ARCHIVE_SEED_SCOPE","ALL");
   oldPlayers();restoreHistory(section(withSql(imageOfVersion(3),OLD_SETTINGS),6,7u),29);g_game.completeDatabase();(void)shown(false,true);
   assert(g_game.getLoopHistoryState().empty()&&scopeText()=="SEASON:0"&&text(LABELS)=="Old Series|Old Season|1"&&text(MATCH_TYPE)=="null");
   assert(handedOn()=="Old Series|Old Season||2");
   assert(regenerated(11)=="labels: kept, 10|10|0 bytes, scope ALL|"+PLAIN&&text(LABELS)=="Old Series|Old Season|1"&&text(MATCH_TYPE)=="null"&&scopeText()=="ALL:0");(void)shown(false,true);
   defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");restoreHistory(section(withSql(imageOfVersion(3),OLD_SETTINGS),6,7u),29);(void)shown(false,true);assert(handedOn()=="Old Series|Old Season||1");
   undefine("SQL_ARCHIVE_SEED_SCOPE");assert(handedOn()=="Old Series|Old Season||0");
   // (One from before the settings, as it is before the game has completed its record: its game has a row and no
   // settings row, so it has no labels on record, and hands on the mark "as XML".)
   restoreHistory(section(imageOfVersion(2),5,7u),29);(void)shown(false,true);
   assert(game.isRegistered()&&!SQLSettingsData().isRecorded()&&handedOn()=="XML");
   undefine("SQL_ARCHIVE_MATCH");(void)seededGame(93);(void)shown(false); }

 // Where the scope is from. A game is played without labels and archived, so that a seed has something to find.
 { undefine("SQL_ARCHIVE_SERIES");undefine("SQL_ARCHIVE_SEASON");undefine("SQL_ARCHIVE_WRITE");(void)seededGame(94);g_game.m_iTurn=40;declare(0,1);
   g_game.m_iTurn=90;g_game.recordWar(P(1),P(4),1,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,37,-12,P(4),30,-20,g_game.personalityOnRecord(P(1)),g_game.personalityOnRecord(P(4)));
   Facts const conquest={ true,"VICTORY_CONQUEST",4,1,false,false,false,"" };
   g_game.m_iTurn=210;finishGame(conquest);assert(has(lastLog(),"; archived (game 1 of the file, record hash "));(void)shown(false);
   g_game.m_eGameState=GAMESTATE_ON;defineInt("SQL_ARCHIVE_WRITE",0); }
 Bytes const archive=bytesOf(ARCHIVE);
 // The history has the scope of every request that was made, and that is the scope which is handed on, whatever the
 // XML says by then (here always another one). A seed (SEEDED): the regenerated game asks with the kept scope and
 // gets the same seed. The typed series "League" has the archived game in its window only if the scope is ALL.
 { struct Window { int scope;const char* xml;const char* name;const char* seed;const char* counts;const char* news; };
   const Window windows[]={
     { Seed::SCOPE_ALL,"SEASON","ALL","seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history, scope ALL)","ALL:0","; seed: 1 games, 4 leaders, 4 pairs" },
     { Seed::SCOPE_SERIES,"ALL","SERIES","seed: 0 games, 4 leaders, 0 pairs (1 seen, 1 in the victory history, 1 under other labels, scope SERIES)","SERIES:1","; seed: 0 games, 4 leaders, 0 pairs" },
     { Seed::SCOPE_SEASON,"ALL","SEASON","seed: 0 games, 4 leaders, 0 pairs (1 seen, 1 in the victory history, 1 under other labels)","SEASON:1","; seed: 0 games, 4 leaders, 0 pairs" } };
   for(int w=0;w<3;w++)
   { undefine("SQL_ARCHIVE_SEED_SCOPE");Labels::apply(L"League",L"",L"",windows[w].scope,NULL,NULL,NULL);
     assert(labelGame(20+w)==std::string("labels: typed, 6|0|0 bytes, scope ")+windows[w].name+"|"+windows[w].seed+"|game registered"&&g_game.getLoopHistoryState()=="SEEDED");(void)shown(false);
     std::string const rows=historyRows();defineText("SQL_ARCHIVE_SEED_SCOPE",windows[w].xml);
     assert(handedOn()==std::string("League|||")+num(windows[w].scope));
     std::string const said=regenerated(20+w),want=std::string("labels: kept, 6|0|0 bytes, scope ")+windows[w].name+"|"+windows[w].seed+"|game registered";
     if(said!=want) { std::cerr<<said<<"\n"<<want<<"\n";assert(false); }
     assert(scopeText()==windows[w].counts&&g_game.getLoopHistory().kCounts.iScope==windows[w].scope&&historyRows()==rows&&text(LABELS)=="League|-|1"&&bytesOf(ARCHIVE)==archive);
     std::string const id=game.queryGameID().c_str(),event=std::string("game registered (labels: kept)")+windows[w].news;
     assert(shown(false)=="SQLite: "+event+". Database on: schema "+ver()+", game "+id+", 4 participants, "+num(DB.getNumCommandsExecuted())+" commands."+nowSaid()); }
   // (and the scope of the XML, for a game for which nothing was typed: it is that game's scope from then on)
   defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");assert(labelGame(23)=="seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history, scope SERIES)|game registered");(void)shown(false);
   undefine("SQL_ARCHIVE_SEED_SCOPE");defineText("SQL_ARCHIVE_SERIES","League");assert(handedOn()=="|||1");
   assert(regenerated(23)=="labels: kept, 0|0|0 bytes, scope SERIES|seed: 1 games, 4 leaders, 4 pairs (1 seen, 1 in the victory history, scope SERIES)|game registered"&&text(LABELS)=="-|-|1"&&scopeText()=="SERIES:0");(void)shown(false);
   undefine("SQL_ARCHIVE_SERIES"); }
 // A request that found no game for its history (EMPTY: the archived game is too short for it), and one that was
 // switched off (OFF): the history has what was asked all the same. (No file at all, NO_FILE: the cases further up.)
 { defineInt("SQL_ARCHIVE_SEED_MIN_TURNS",205);Labels::apply(L"",L"",L"",Seed::SCOPE_SERIES,NULL,NULL,NULL);
   assert(labelGame(24)=="labels: typed, 0|0|0 bytes, scope SERIES|seed: none (1 seen, 0 in the victory history, 1 short, scope SERIES)|game registered"&&g_game.getLoopHistoryState()=="EMPTY");(void)shown(false);
   defineText("SQL_ARCHIVE_SEED_SCOPE","ALL");assert(handedOn()=="|||1");
   assert(regenerated(24)=="labels: kept, 0|0|0 bytes, scope SERIES|seed: none (1 seen, 0 in the victory history, 1 short, scope SERIES)|game registered"&&g_game.getLoopHistoryState()=="EMPTY"&&scopeText()=="SERIES:0");(void)shown(false);
   undefine("SQL_ARCHIVE_SEED_MIN_TURNS");defineInt("SQL_ARCHIVE_SEED_GAMES",0);undefine("SQL_ARCHIVE_SEED_SCOPE");Labels::apply(L"League",L"",L"",Seed::SCOPE_ALL,NULL,NULL,NULL);
   assert(labelGame(25)=="labels: typed, 6|0|0 bytes, scope ALL|seed: off|game registered"&&g_game.getLoopHistoryState()=="OFF"&&scopeText()=="ALL:0");(void)shown(false);
   defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");assert(handedOn()=="League|||2");
   // (so do the two other states that a history can have which is neither empty nor refused)
   { std::string const state=g_game.m_szLoopHistoryState;
     g_game.m_szLoopHistoryState="WINS_ONLY";assert(handedOn()=="League|||2");g_game.m_szLoopHistoryState="FAILED";assert(handedOn()=="League|||2");
     g_game.m_szLoopHistoryState="REFUSED";assert(handedOn()=="League|||1");g_game.m_szLoopHistoryState="";assert(handedOn()=="League|||1");
     g_game.m_szLoopHistoryState=state;assert(handedOn()=="League|||2"); }
   assert(regenerated(25)=="labels: kept, 6|0|0 bytes, scope ALL|seed: off|game registered"&&g_game.getLoopHistoryState()=="OFF"&&scopeText()=="ALL:0");(void)shown(false);
   undefine("SQL_ARCHIVE_SEED_GAMES");undefine("SQL_ARCHIVE_SEED_SCOPE"); }
 // A history that was refused has no scope that can be relied on: the game hands on the scope of the XML, with its own
 // labels. A seed that was refused when the game was set up (the file is not a database) ...
 { writeFile(ARCHIVE,std::string(3000,'x'));Labels::apply(L"League",L"",L"",Seed::SCOPE_ALL,NULL,NULL,NULL);
   assert(labelGame(26)=="labels: typed, 6|0|0 bytes, scope ALL|seed: left out: not SQLite|game registered"&&g_game.getLoopHistoryState()=="REFUSED");(void)shown(true);
   defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");assert(handedOn()=="League|||1");
   undefine("SQL_ARCHIVE_SEED_SCOPE");assert(handedOn()=="League|||0");defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");
   assert(regenerated(26)=="labels: kept, 6|0|0 bytes, scope SERIES|seed: left out: not SQLite|game registered"&&text(LABELS)=="League|-|1"&&scopeText()=="SERIES:0");(void)shown(true);
   undefine("SQL_ARCHIVE_SEED_SCOPE");writeFile(ARCHIVE,archive); }
 // ... and a savegame whose history section is damaged (one bit): its game has its labels, and the XML's scope,
 // where the savegame as it was written hands on the scope of its seed.
 { Labels::apply(L"League",L"",L"",Seed::SCOPE_ALL,NULL,NULL,NULL);(void)labelGame(27);(void)shown(false);assert(g_game.getLoopHistoryState()=="SEEDED");
   Bytes const saved=historySection();size_t const from=16+imageOf(raw()).size()+4;assert(saved.substr(from,4)=="CvSH");
   defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");
   Bytes bad=saved;bad[from+9]^=1;restoreHistory(bad);assert(g_game.getLoopHistoryState()=="REFUSED"&&logged("seed: refused saved history"));(void)shown(true);
   assert(handedOn()=="League|||1");
   restoreHistory(saved);(void)shown(false);assert(g_game.getLoopHistoryState()=="SEEDED"&&handedOn()=="League|||2");
   undefine("SQL_ARCHIVE_SEED_SCOPE"); }
 noArchive();defineText("SQL_ARCHIVE_SERIES","Xml Series");defineText("SQL_ARCHIVE_SEASON","Xml Season");

 // A game that has no labels on record hands on the mark "as XML": the game that is registered in its place reads
 // the XML, as a regenerated game always did, and what is typed is neither taken nor given up. It waits on.
 // 1. No database (hotseat here). A new game of that kind gives up what was typed for it; a regenerated one does
 // not take it in the first place, and says nothing.
 { gameType(GAME_HOTSEAT_NEW);bool const none=!DB.reset();assert(none&&!DB.isValid());(void)none;(void)shown(false);
   Labels::reset();Labels::apply(L"Typed",L"T",L"M",Seed::SCOPE_ALL,NULL,NULL,NULL);Labels::noteOutcome(Labels::OUTCOME_USED_KEPT);
   assert(handedOn()=="XML");
   { Untouched quiet;assert(regenerated(30).empty()&&quiet.still()&&!DB.isValid()&&store()=="Typed|T|M|2;Typed|T|M|2;-;2"); }
   { Untouched quiet;assert(regenerated(30).empty()&&quiet.still()&&store()=="Typed|T|M|2;Typed|T|M|2;-;2"); }
   size_t lines=gDLL->m_log.size();g_game.registerInDatabase();assert(saidSince(lines)=="labels discarded: this game has no database"&&store()=="-;Typed|T|M|2;-;3");
   gameType(GAME_SP_NEW);
   // (A single-player game whose database has been given up is such a game too.)
   labelDatabase(31);assert(DB.uninit());Labels::apply(L"Typed",L"T",L"M",Seed::SCOPE_ALL,NULL,NULL,NULL);assert(handedOn()=="XML");
   { Untouched quiet;assert(regenerated(31).empty()&&quiet.still()&&!DB.isValid()&&store()=="Typed|T|M|2;Typed|T|M|2;-;0"); } }
 // 2. A database without a settings row (its game was never registered): the regenerated game has the labels, the
 // Match and the scope of the XML, says so on the screen and has no line about labels; the outcome is what it was.
 // The labels that were waiting are taken by the next new game.
 { defineText("SQL_ARCHIVE_MATCH","Xml Match");defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");
   Labels::reset();Labels::apply(L"Typed",L"T",L"M",Seed::SCOPE_ALL,NULL,NULL,NULL);Labels::noteOutcome(Labels::OUTCOME_DISCARDED_NOT_RUNNING);
   labelDatabase(32);assert(!game.isRegistered()&&handedOn()=="XML");
   assert(regenerated(32)==PLAIN&&text(LABELS)=="Xml Series|Xml Season|1"&&text(MATCH)=="Xml Match"&&scopeText()=="SERIES:0"&&store()=="Typed|T|M|2;Typed|T|M|2;-;4");
   assert(has(shown(false),"SQLite: game registered (labels: XML). Database on: schema "));
   assert(labelGame(33)=="labels: typed, 5|1|1 bytes, scope ALL|"+PLAIN&&text(LABELS)=="Typed|T|1"&&text(MATCH)=="M"&&scopeText()=="ALL:0"&&store()=="-;Typed|T|M|2;-;1");(void)shown(false);
   undefine("SQL_ARCHIVE_MATCH");undefine("SQL_ARCHIVE_SEED_SCOPE"); }

 // A game that has ended and is regenerated. It hands on what it has, like any other (nothing asks its state), and
 // the registration, which gives a game that is not running no row, takes that from the slot without a word: no
 // line says that labels were given up, and the outcome is what it was. What was typed waits on. The game has no
 // row from then on: regenerated once more, it hands on the mark, and the result is the same.
 { const GameStateTypes states[]={GAMESTATE_EXTENDED,GAMESTATE_OVER};Facts const retired={ true,"",-1,1,false,true,false,"" };
   for(int k=0;k<2;k++)
   { g_game.m_eGameState=GAMESTATE_ON;Labels::reset();Labels::apply(L"League",L"S 1",L"Final",Seed::SCOPE_ALL,NULL,NULL,NULL);
     assert(labelGame(40+k)=="labels: typed, 6|3|5 bytes, scope ALL|"+PLAIN);(void)shown(false);
     g_game.m_iTurn=210;finishGame(retired);assert(game.isEnded()&&silent());g_game.m_eGameState=states[k];
     Labels::apply(L"Waiting",L"W",L"",Seed::SCOPE_SERIES,NULL,NULL,NULL);Labels::noteOutcome(Labels::OUTCOME_USED_TYPED);
     assert(handedOn()=="League|S 1|Final|2");
     regenerationStarts(true);Bytes const empty=imageOf(raw());assert(store()=="Waiting|W||1;Waiting|W||1;kept;1");
     assert(regenerationEnds(40+k)=="not registered: the game is not running"&&store()=="Waiting|W||1;Waiting|W||1;-;1");
     assert(DB.isValid()&&!game.isRegistered()&&imageOf(raw())==empty&&DB.getNumCommandsExecuted()==0&&silent());
     assert(handedOn()=="XML"&&regenerated(42+k)=="not registered: the game is not running"&&store()=="Waiting|W||1;Waiting|W||1;-;1"&&imageOf(raw())==empty&&silent());
     // (The next new game, which is running, takes what has been waiting.)
     g_game.m_eGameState=GAMESTATE_ON;
     assert(labelGame(44+k)=="labels: typed, 7|1|0 bytes, scope SERIES|"+PLAIN&&text(LABELS)=="Waiting|W|1"&&scopeText()=="SERIES:0"&&store()=="-;Waiting|W||1;-;1");(void)shown(false); } }

 // The automated regeneration during the setup of a new game (AUTO_REGEN_MAP) keeps nothing: it clears and resets,
 // any number of times, and the registration at the end of the setup, which the EXE asks for, finds the labels that
 // were typed for the new game and takes them.
 { Labels::reset();Labels::apply(L"New",L"N 1",L"Final",Seed::SCOPE_ALL,NULL,NULL,NULL);labelDatabase(50);
   regenerationStarts(false);regenerationStarts(false);regenerationStarts(false);assert(store()=="New|N 1|Final|2;New|N 1|Final|2;-;0");
   assert(regenerationEnds(50,false)=="labels: typed, 3|3|5 bytes, scope ALL|"+PLAIN&&text(LABELS)=="New|N 1|1"&&text(MATCH)=="Final"&&scopeText()=="ALL:0"&&store()=="-;New|N 1|Final|2;-;1");
   assert(has(shown(false),"SQLite: game registered (labels: typed). Database on: schema ")); }
 // An automated regeneration inside one by the player (the setup that the player's regeneration starts regenerates
 // again): what the player's regeneration has kept stays kept through the clearing and the resets, and the game that
 // is registered at the end has it. The labels that were typed meanwhile wait on.
 { Labels::reset();Labels::apply(L"Mine",L"M 1",L"Semi",Seed::SCOPE_SERIES,NULL,NULL,NULL);
   assert(labelGame(52)=="labels: typed, 4|3|4 bytes, scope SERIES|"+PLAIN);(void)shown(false);
   Labels::apply(L"Next",L"",L"",Seed::SCOPE_ALL,NULL,NULL,NULL);
   regenerationStarts(true);regenerationStarts(false);regenerationStarts(false);assert(store()=="Next|||2;Next|||2;kept;0");
   assert(regenerationEnds(53)=="labels: kept, 4|3|4 bytes, scope SERIES|"+PLAIN&&text(LABELS)=="Mine|M 1|1"&&text(MATCH)=="Semi"&&scopeText()=="SERIES:0"&&store()=="Next|||2;Next|||2;-;2");(void)shown(false);
   // (The first arming stays. Asked again in between, when the database has been reset and the game has no row,
   // the game has only the mark to hand on, which the armed slot does not take.)
   regenerationStarts(true);g_game.keepGameLabels();regenerationStarts(true);assert(store()=="Next|||2;Next|||2;kept;2");
   assert(regenerationEnds(54)=="labels: kept, 4|3|4 bytes, scope SERIES|"+PLAIN&&text(LABELS)=="Mine|M 1|1"&&text(MATCH)=="Semi"&&store()=="Next|||2;Next|||2;-;2");(void)shown(false);
   // The drop at the end of a regeneration. Every registration after a reset takes the slot, so there is nothing
   // left to drop; a registration that takes nothing (that of a game which has its row) would leave the game's
   // labels for the next new game. Dropped, they are gone, and that game gets what was typed for it.
   g_game.keepGameLabels();{ Untouched registered;g_game.registerInDatabase();assert(registered.still()&&store()=="Next|||2;Next|||2;kept;2"); }
   Labels::dropKept();assert(store()=="Next|||2;Next|||2;-;2");
   assert(labelGame(55)=="labels: typed, 4|0|0 bytes, scope ALL|"+PLAIN&&text(LABELS)=="Next|-|1"&&store()=="-;Next|||2;-;1");(void)shown(false); }
 g_game.m_eGameState=GAMESTATE_ON;g_game.m_iStartTurn=0;g_game.m_iTurn=1;defaultSettings();noArchive();defineInt("SQL_ARCHIVE_WRITE",0);testDatabasePath=":memory:";Labels::reset();
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"the labels of a game whose map is regenerated: its own labels, Match and scope kept while the XML changes and after a load, typed labels that wait on, "
   "a game under the XML's word NONE (the same rows, another digest), "
   "the scope by the state of the history, the mark \"as XML\" without a settings row or a database, a game that has ended, the automated regeneration alone and inside the player's, the drop: passed\n";
}
// XANA: 01-01-2027 Game labels typed in the game (Claude)

// XANA: 01-01-2027 Game labels typed in the game (Claude)
// What the screen on which labels are typed asks of the game and tells it: CvGame::applyGameLabels, clearGameLabels,
// isGameLabelsPending, getGameLabel, getGameLabelScope and getGameLabelOutcome, cut out of CvGame.cpp likewise. Python
// calls them through CyGame, whose six functions hand the calls on and are compiled by no host test (the driver pins
// their text). A label is named by a number (0 Series, 1 Season, 2 Match), and so is the source of a value: 0 what
// the XML says, 1 what is waiting for the next new game or else the XML, 2 what was applied last, 3 what this game is
// recorded with.
// The three labels and the scope that the game gives for a source: "<Series>|<Season>|<Match>|<scope>". Whatever the
// source, a label is printable ASCII of at most 127 bytes, and a question changes nothing: not the store, not the
// game's database, not the log. The two questions without a source are answered as the store answers them.
static std::string answered(int source)
{ std::string const before=store();Untouched none;std::string out;
  for(int label=0;label<3;label++)
  { std::string const s=g_game.getGameLabel(label,source).c_str();assert(s.size()<=127);
    for(size_t i=0;i<s.size();i++) assert(s[i]>=32&&s[i]<=126);
    out+=s+"|"; }
  out+=num(g_game.getGameLabelScope(source));
  assert(none.still()&&store()==before&&g_game.isGameLabelsPending()==Labels::isTypedWaiting()&&g_game.getGameLabelOutcome()==static_cast<int>(Labels::getLastOutcome()));
  return out; }
static void labelsForTheScreen()
{
 gameType(GAME_SP_NEW);defaultSettings();undefine("SQL_ARCHIVE_SEED_GAMES");undefine("SQL_ARCHIVE_SEED_MIN_TURNS");undefine("SQL_ARCHIVE_SEED_SCOPE");
 testDatabasePath=ARCHIVE;noArchive();SQLGameData game;
 std::string const PLAIN="seed: none (no archive file)|game registered";   // what a registration logs while there is no archive file
 const char* const DEFINES[]={"SQL_ARCHIVE_SERIES","SQL_ARCHIVE_SEASON","SQL_ARCHIVE_MATCH"};
 std::string const long200=std::string(126,'k')+" "+std::string(73,'z');   // (an XML text of 200 bytes with a blank where a label ends)
 // A game of an XML without labels, and the store as it is when the process starts: nothing is waiting, nothing was
 // applied, there is nothing to tell. The XML has no label and the scope of a season, and so has the game's record.
 (void)seededGame(95);(void)shown(false);
 assert(!g_game.isGameLabelsPending()&&g_game.getGameLabelOutcome()==0&&answered(0)=="|||0"&&answered(1)=="|||0"&&answered(2)=="|||-1"&&answered(3)=="|||0");

 // Source 0, what the XML says: the define's text as a game would store it. No label for an entry that is missing,
 // for one that is a number (its bytes are not read as a text), for an empty text and for the word NONE, that word
 // exactly. Any other text is the label: with its blanks, with a '?' for each byte that is not printable ASCII, and
 // with its first 127 bytes. Each label has a define of its own. While nothing is waiting, source 1 says the same;
 // nothing was applied (source 2), and the game's record (source 3) is what it was.
 { struct Xml { const char* text;bool number;const char* want; };
   const Xml xmls[]={ {NULL,false,""},{NULL,true,""},{"",false,""},{"NONE",false,""},{"NONE ",false,"NONE "},{" NONE",false," NONE"},{"none",false,"none"},{"NONE\xE9",false,"NONE?"},
     {" Liga  1 ",false," Liga  1 "},{"  ",false,"  "},{"S\xE9rie\t1\x7F",false,"S?rie?1?"},{long200.c_str(),false,NULL} };
   for(int label=0;label<3;label++) for(size_t x=0;x<sizeof(xmls)/sizeof(xmls[0]);x++)
   { std::string want[3]={"Xs","Xn","Xm"};for(int k=0;k<3;k++) { defineText(DEFINES[k],want[k].c_str()); }
     if(xmls[x].number) defineInt(DEFINES[label],7);else if(xmls[x].text==NULL) undefine(DEFINES[label]);else defineText(DEFINES[label],xmls[x].text);
     want[label]=(xmls[x].want!=NULL?std::string(xmls[x].want):std::string(126,'k')+" ");
     std::string const all=want[0]+"|"+want[1]+"|"+want[2]+"|0";
     assert(answered(0)==all&&answered(1)==all&&answered(2)=="|||-1"&&answered(3)=="|||0"); } }
 // The scope of the XML: SERIES and ALL, those words exactly, and the scope of a season for anything else.
 { struct Scope { const char* text;int want; };const Scope scopes[]={{NULL,0},{"SEASON",0},{"SERIES",1},{"ALL",2},{"all",0},{"ALL ",0},{"",0},{"NONE",0},{"2",0}};
   for(size_t i=0;i<sizeof(scopes)/sizeof(scopes[0]);i++)
   { if(scopes[i].text==NULL) undefine("SQL_ARCHIVE_SEED_SCOPE");else defineText("SQL_ARCHIVE_SEED_SCOPE",scopes[i].text);
     assert(g_game.getGameLabelScope(0)==scopes[i].want&&g_game.getGameLabelScope(1)==scopes[i].want&&g_game.getGameLabelScope(2)==-1&&g_game.getGameLabelScope(3)==0); }
   defineInt("SQL_ARCHIVE_SEED_SCOPE",2);assert(g_game.getGameLabelScope(0)==0&&g_game.getGameLabelScope(1)==0);undefine("SQL_ARCHIVE_SEED_SCOPE"); }

 // Apply. The game hands the three boxes and the scope to the store with the XML's three texts as they are now, each
 // box with the text of its own label: a box that shows that text leaves the label as the XML has it, blanks and all,
 // and any other box is typed text, without the blanks at its ends. Then the values are waiting (source 1) and were
 // applied last (source 2); the XML (source 0) and the game's record (source 3) are what they were. Not a command,
 // not a line.
 { const char* const turns[3][3]={{"X ","Y","Z"},{"Y","X ","Z"},{"Y","Z","X "}};const char* const want[]={"X |X|X|1","X|X |X|1","X|X|X |1"};
   for(int t=0;t<3;t++)
   { for(int k=0;k<3;k++) { defineText(DEFINES[k],turns[t][k]); }
     { Untouched none;g_game.applyGameLabels(L"X ",L"X ",L"X ",Seed::SCOPE_SERIES);assert(none.still()); }
     assert(g_game.isGameLabelsPending()&&answered(1)==want[t]&&answered(2)==want[t]&&answered(3)=="|||0"&&store()==std::string(want[t])+";"+want[t]+";-;0");
     assert(answered(0)==std::string(turns[t][0])+"|"+turns[t][1]+"|"+turns[t][2]+"|0"); } }
 // What the screen does with that: it fills its boxes and its scope from source 0, and Apply hands them back as they
 // are. The game that takes them is the game that the XML alone gives, for every kind of XML text: the same image,
 // and on record (source 3) what source 0 said. (The same commands too, except that the XML's word NONE is sent as
 // that word and an empty box as an empty text; both are stored as no label.)
 { const char* const kinds[]={NULL,"","NONE","NONE "," Liga  1 ","  ","S\xE9rie\t1\x7F",long200.c_str(),"Cup"};const char* const scopes[]={"SEASON","SERIES","ALL"};
   for(size_t x=0;x<sizeof(kinds)/sizeof(kinds[0]);x++)
   { for(int k=0;k<3;k++) { if(kinds[x]==NULL) undefine(DEFINES[k]);else defineText(DEFINES[k],kinds[x]); }
     defineText("SQL_ARCHIVE_SEED_SCOPE",scopes[x%3]);Labels::reset();
     std::string const xml=answered(0);assert(xml.substr(xml.size()-2)=="|"+num(static_cast<int>(x%3)));
     assert(labelGame(100)==PLAIN);(void)shown(false);assert(answered(3)==xml&&g_game.getGameLabelOutcome()==0);
     Bytes const image=imageOf(raw());unsigned const digest=DB.getCommandDigest();int const commands=DB.getNumCommandsExecuted();
     std::wstring boxes[3];for(int label=0;label<3;label++) { std::string const s=g_game.getGameLabel(label,0).c_str();boxes[label]=std::wstring(s.begin(),s.end()); }
     g_game.applyGameLabels(boxes[0].c_str(),boxes[1].c_str(),boxes[2].c_str(),g_game.getGameLabelScope(0));
     assert(g_game.isGameLabelsPending()&&answered(1)==xml&&answered(2)==xml);
     std::string const said=labelGame(100);assert(said.find("labels: typed, ")==0&&has(said,("|"+PLAIN).c_str()));(void)shown(false);
     assert(imageOf(raw())==image&&DB.getNumCommandsExecuted()==commands&&answered(3)==xml&&g_game.getGameLabelOutcome()==1&&!g_game.isGameLabelsPending());
     assert((DB.getCommandDigest()==digest)==(kinds[x]==NULL||std::strcmp(kinds[x],"NONE")!=0)); } }
 // Typed text is what the store makes of a box, through the game as through the store: printable ASCII, a '?' for any
 // other character, 127 bytes, no blanks at the ends; no box at all is an empty box; a number that is no scope is the
 // scope of a season.
 { for(int k=0;k<3;k++) { defineText(DEFINES[k],"NONE"); } undefine("SQL_ARCHIVE_SEED_SCOPE");Labels::reset();
   const wchar_t accents[]={L' ',L'F',L'i',L'n',0xE9,L' ',0x4E16,L'\t',L'1',L' ',0};
   g_game.applyGameLabels(accents,std::wstring(200,L'm').c_str(),NULL,99);
   assert(answered(1)=="Fin? ??1|"+std::string(127,'m')+"||0"&&answered(2)==answered(1)&&answered(0)=="|||0");
   g_game.applyGameLabels(NULL,NULL,NULL,-1);assert(g_game.isGameLabelsPending()&&answered(1)=="|||0"&&answered(2)=="|||0");
   // (An empty box is a value, no label, whatever the XML says; and that is what is waiting then.)
   for(int k=0;k<3;k++) { defineText(DEFINES[k],"Xml"); } defineText("SQL_ARCHIVE_SEED_SCOPE","ALL");
   g_game.applyGameLabels(L"",L"  ",NULL,Seed::SCOPE_SEASON);assert(answered(1)=="|||0"&&answered(2)=="|||0"&&answered(0)=="Xml|Xml|Xml|2");
   // (The word NONE in a box comes back as it was typed. The game that takes it stores no label, and has none on record.)
   g_game.applyGameLabels(L"NONE",L" NONE ",L"NONE",Seed::SCOPE_SERIES);assert(answered(1)=="NONE|NONE|NONE|1"&&answered(2)=="NONE|NONE|NONE|1");
   assert(labelGame(101)=="labels: typed, 4|4|4 bytes, scope SERIES|"+PLAIN);(void)shown(false);
   assert(answered(3)=="|||1"&&answered(2)=="NONE|NONE|NONE|1"&&answered(1)=="Xml|Xml|Xml|2"); }

 // Clear: nothing is waiting any more, and source 1 is the XML again. What was applied last stays (source 2), and so
 // do the outcome and whatever is kept. Not a command, not a line.
 { Labels::reset();for(int k=0;k<3;k++) { defineText(DEFINES[k],k==0?"Xs":(k==1?"Xn":"Xm")); } undefine("SQL_ARCHIVE_SEED_SCOPE");
   g_game.applyGameLabels(L"A",L"B",L"C",Seed::SCOPE_ALL);Labels::keep(values("K","L","M",1));Labels::noteOutcome(Labels::OUTCOME_DISCARDED_NO_DATABASE);
   assert(g_game.isGameLabelsPending()&&answered(1)=="A|B|C|2"&&answered(2)=="A|B|C|2"&&g_game.getGameLabelOutcome()==3);
   { Untouched none;g_game.clearGameLabels();assert(none.still()); }
   assert(!g_game.isGameLabelsPending()&&answered(1)=="Xs|Xn|Xm|0"&&answered(2)=="A|B|C|2"&&store()=="-;A|B|C|2;kept;3"&&g_game.getGameLabelOutcome()==3);
   g_game.clearGameLabels();assert(store()=="-;A|B|C|2;kept;3"&&answered(2)=="A|B|C|2");   // (again: there is nothing to clear)
   // (What is kept for a game whose map is being regenerated is the answer to no question: neither waiting nor applied.)
   assert(answered(0)=="Xs|Xn|Xm|0"&&answered(1)=="Xs|Xn|Xm|0"&&answered(3)=="|||1");Labels::dropKept();
   // (Apply puts the outcome back to "nothing to tell", and takes the place of what was applied before.)
   g_game.applyGameLabels(L"D",NULL,NULL,Seed::SCOPE_SEASON);assert(g_game.getGameLabelOutcome()==0&&answered(1)=="D|||0"&&answered(2)=="D|||0"); }

 // A number that names no label gives an empty text from every source, and a number that names no source gives an
 // empty text for every label and no scope, here, where every label of every source has a text.
 { Labels::reset();defineText("SQL_ARCHIVE_SEED_SCOPE","ALL");assert(labelGame(102)==PLAIN);(void)shown(false);g_game.applyGameLabels(L"A",L"B",L"C",Seed::SCOPE_SERIES);
   assert(answered(0)=="Xs|Xn|Xm|2"&&answered(1)=="A|B|C|1"&&answered(2)=="A|B|C|1"&&answered(3)=="Xs|Xn|Xm|2");
   const int noLabel[]={-1,3,4,99,INT_MIN,INT_MAX};const int noSource[]={-1,4,5,99,INT_MIN,INT_MAX};
   Untouched none;std::string const before=store();
   for(int i=0;i<6;i++)
   { for(int source=0;source<4;source++) assert(g_game.getGameLabel(noLabel[i],source).empty());
     for(int label=0;label<3;label++) assert(g_game.getGameLabel(label,noSource[i]).empty());
     assert(g_game.getGameLabel(noLabel[i],noSource[i]).empty()&&g_game.getGameLabelScope(noSource[i])==-1); }
   assert(none.still()&&store()==before); }

 // A game takes what is waiting. From then on its record (source 3) has what was typed, as it is stored, and the
 // scope that its seed was asked with; nothing is waiting, so source 1 is the XML again; what was applied last is
 // still that (source 2); and the outcome says that typed labels were used (1).
 { Labels::reset();defineText("SQL_ARCHIVE_SERIES","Xml Series");defineText("SQL_ARCHIVE_SEASON","Xml Season");defineText("SQL_ARCHIVE_MATCH","Xml Match");defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");
   assert(labelGame(103)==PLAIN);(void)shown(false);assert(answered(3)=="Xml Series|Xml Season|Xml Match|1"&&g_game.getGameLabelOutcome()==0);
   g_game.applyGameLabels(L" Typed One ",L"NONE",L"Final",Seed::SCOPE_ALL);
   assert(answered(0)=="Xml Series|Xml Season|Xml Match|1"&&answered(1)=="Typed One|NONE|Final|2"&&answered(2)=="Typed One|NONE|Final|2"&&g_game.getGameLabelOutcome()==0);
   // (Until the new game is registered, "this game" is what the database holds: the record of the game before, and,
   // once the database has been reset for the new game, no settings row and no history: no label and no scope.)
   assert(answered(3)=="Xml Series|Xml Season|Xml Match|1");
   labelDatabase(104);assert(answered(3)=="|||-1"&&answered(1)=="Typed One|NONE|Final|2");
   { size_t const lines=gDLL->m_log.size();g_game.registerInDatabase();assert(saidSince(lines)=="labels: typed, 9|4|5 bytes, scope ALL|"+PLAIN);(void)shown(false); }
   assert(!g_game.isGameLabelsPending()&&g_game.getGameLabelOutcome()==1&&Labels::OUTCOME_USED_TYPED==1);
   assert(answered(3)=="Typed One||Final|2"&&answered(1)=="Xml Series|Xml Season|Xml Match|1"&&answered(2)=="Typed One|NONE|Final|2"&&answered(0)==answered(1));
   assert(text(LABELS)=="Typed One|-|1"&&text(MATCH)=="Final");
   // The XML changes. The record does not; what the XML says does, and with it what the next new game would get.
   defineText("SQL_ARCHIVE_SERIES","Other Series");undefine("SQL_ARCHIVE_SEASON");defineText("SQL_ARCHIVE_MATCH","NONE");defineText("SQL_ARCHIVE_SEED_SCOPE","SEASON");
   assert(answered(3)=="Typed One||Final|2"&&answered(0)=="Other Series|||0"&&answered(1)=="Other Series|||0"&&answered(2)=="Typed One|NONE|Final|2");
   // The scope of the record is that of the game's history, which has it for every request that was made, whatever
   // became of the request. A game that made none (the state of its history is empty) has no scope on record; its
   // labels are those of its row all the same.
   { std::string const state=g_game.m_szLoopHistoryState;assert(state=="NO_FILE");
     const char* const states[]={"SEEDED","WINS_ONLY","OFF","EMPTY","FAILED"};
     for(int i=0;i<5;i++) { g_game.m_szLoopHistoryState=states[i];assert(answered(3)=="Typed One||Final|2"); }
     g_game.m_kLoopHistory.kCounts.iScope=Seed::SCOPE_SERIES;assert(answered(3)=="Typed One||Final|1");
     g_game.m_kLoopHistory.kCounts.iScope=Seed::SCOPE_SEASON;assert(answered(3)=="Typed One||Final|0");
     // (One whose history was refused has none either, whatever its counts say: keepGameLabels does not rely on such
     // a scope, and the screen is not to show a scope that a regenerated game would not keep.)
     for(int i=0;i<Seed::NUM_SCOPE_TYPES;i++) { g_game.m_kLoopHistory.kCounts.iScope=i;g_game.m_szLoopHistoryState="REFUSED";assert(answered(3)=="Typed One||Final|-1");
       g_game.m_szLoopHistoryState="FAILED";assert(answered(3)==std::string("Typed One||Final|")+(i==0?"0":(i==1?"1":"2"))); }
     g_game.m_kLoopHistory.kCounts.iScope=Seed::SCOPE_ALL;g_game.m_szLoopHistoryState="";assert(answered(3)=="Typed One||Final|-1");
     g_game.m_szLoopHistoryState=state;assert(answered(3)=="Typed One||Final|2"); }
   // The player regenerates the map: the game that is registered in its place has the same record, and the outcome
   // says that kept labels were used (2). Nothing was waiting, and nothing is.
   assert(regenerated(105)=="labels: kept, 9|0|5 bytes, scope ALL|"+PLAIN);(void)shown(false);
   assert(answered(3)=="Typed One||Final|2"&&g_game.getGameLabelOutcome()==2&&Labels::OUTCOME_USED_KEPT==2&&!g_game.isGameLabelsPending()&&answered(2)=="Typed One|NONE|Final|2");
   // (Labels that are typed in the meantime keep waiting through a regeneration, and the game says so.)
   g_game.applyGameLabels(L"Next",L"",L"",Seed::SCOPE_SERIES);assert(regenerated(106)=="labels: kept, 9|0|5 bytes, scope ALL|"+PLAIN);(void)shown(false);
   assert(g_game.isGameLabelsPending()&&answered(1)=="Next|||1"&&answered(3)=="Typed One||Final|2"&&g_game.getGameLabelOutcome()==2);g_game.clearGameLabels();
   // Saved and loaded, the game has its record: labels, Match and scope. The store is as it is when the process
   // starts: nothing is waiting, nothing was applied, nothing to tell.
   Bytes const save=historySection();restoreHistory(save);g_game.completeDatabase();(void)shown(false);
   assert(answered(3)=="Typed One||Final|2"&&answered(1)=="Other Series|||0"&&answered(2)=="|||-1"&&g_game.getGameLabelOutcome()==0&&!g_game.isGameLabelsPending());
   // (A savegame whose history section is damaged, by one bit: the history is refused, and a refused history holds no
   // counts any more. It has no scope on record, whatever the seed was asked with; the labels are those of the row.)
   { size_t const from=16+imageOf(raw()).size()+4;assert(save.substr(from,4)=="CvSH");Bytes bad=save;bad[from+9]^=1;
     restoreHistory(bad);assert(g_game.getLoopHistoryState()=="REFUSED"&&logged("seed: refused saved history"));(void)shown(true);
     assert(answered(3)=="Typed One||Final|-1"&&g_game.m_kLoopHistory.kCounts.iScope==Seed::SCOPE_SEASON);
     restoreHistory(save);(void)shown(false);assert(g_game.getLoopHistoryState()=="NO_FILE"&&answered(3)=="Typed One||Final|2"); } }
 // A savegame from before the seed and before the Match that has its settings row: the labels of the row, no Match,
 // and no scope (its game never asked for a seed). One from before the settings, as it is before the game has
 // completed its record: a game row and no settings row, so nothing on record.
 { oldPlayers();restoreHistory(section(withSql(imageOfVersion(3),OLD_SETTINGS),6,7u),29);(void)shown(false,true);
   assert(g_game.getLoopHistoryState().empty()&&answered(3)=="Old Series|Old Season||-1");
   restoreHistory(section(imageOfVersion(2),5,7u),29);(void)shown(false,true);
   assert(game.isRegistered()&&!SQLSettingsData().isRecorded()&&answered(3)=="|||-1");
   (void)seededGame(96);(void)shown(false); }
 // A row that another program has changed need not hold what a command writes. The answer is printable ASCII of at
 // most 127 bytes all the same: a '?' for every other byte (here the two bytes of a letter in UTF-8, a tab and 127).
 { for(int k=0;k<3;k++) { undefine(DEFINES[k]); } undefine("SQL_ARCHIVE_SEED_SCOPE");assert(labelGame(107)==PLAIN);(void)shown(false);
   assert(DB.exec("UPDATE GameSettings SET szSeries = 'S' || char(233) || 'rie', szSeason = replace(hex(zeroblob(100)), '0', 's'), szMatch = char(9) || 'M' || char(127);"));
   assert(text("SELECT length(szSeason) FROM GameSettings;")=="200"&&answered(3)=="S??rie|"+std::string(127,'s')+"|?M?|0"); }

 // Without a database the game has no label on record. A game of another kind (hotseat here), which has no history
 // either: no scope. Typed labels that are waiting when such a game is set up are given up, and the outcome says so (3).
 { Labels::reset();for(int k=0;k<3;k++) { defineText(DEFINES[k],"Xml"); } defineText("SQL_ARCHIVE_SEED_SCOPE","ALL");
   g_game.applyGameLabels(L"League",L"S 1",L"Final",Seed::SCOPE_SERIES);assert(labelGame(108)=="labels: typed, 6|3|5 bytes, scope SERIES|"+PLAIN);(void)shown(false);
   assert(answered(3)=="League|S 1|Final|1"&&g_game.getGameLabelOutcome()==1);
   gameType(GAME_HOTSEAT_NEW);g_game.clearLoopHistory();bool const none=!DB.reset();assert(none&&!DB.isValid());(void)none;(void)shown(false);
   assert(answered(3)=="|||-1"&&answered(0)=="Xml|Xml|Xml|2"&&answered(1)=="Xml|Xml|Xml|2"&&answered(2)=="League|S 1|Final|1");
   g_game.applyGameLabels(L"A",L"",L"",Seed::SCOPE_SEASON);assert(g_game.isGameLabelsPending()&&g_game.getGameLabelOutcome()==0&&answered(1)=="A|||0");
   g_game.registerInDatabase();assert(logged("labels discarded: this game has no database"));
   assert(!g_game.isGameLabelsPending()&&g_game.getGameLabelOutcome()==3&&Labels::OUTCOME_DISCARDED_NO_DATABASE==3&&answered(1)=="Xml|Xml|Xml|2"&&answered(2)=="A|||0"&&answered(3)=="|||-1");
   gameType(GAME_SP_NEW); }
 // XANA: 01-01-2027 (Claude) A single-player savegame that goes on as a game of another kind. The EXE sets the kind
 // of the session after the savegame has been read, and the database and the history, which were read while the kind
 // was the savegame's own, are still in memory. Such a game has no database (CvDatabaseManager::isGameModeSupported
 // asks the kind again), so it has no label on record; and it has no scope on record either, because the scope is
 // read through the two functions that hand the history out, which hand out none then. (Read from the history's
 // members, it was the scope of the single-player game under three empty labels.) The other sources are as ever.
 // Back under a single-player kind, the record is answered again: nothing of it was lost.
 { Labels::reset();for(int k=0;k<3;k++) { defineText(DEFINES[k],"Xml"); } defineText("SQL_ARCHIVE_SEED_SCOPE","SERIES");
   g_game.applyGameLabels(L"League",L"S 1",L"Final",Seed::SCOPE_ALL);assert(labelGame(112)=="labels: typed, 6|3|5 bytes, scope ALL|"+PLAIN);(void)shown(false);
   Bytes const save=historySection();gameType(GAME_SP_LOAD);restoreHistory(save);g_game.completeDatabase();(void)shown(false);
   assert(answered(3)=="League|S 1|Final|2"&&g_game.getLoopHistoryState()=="NO_FILE"&&answered(2)=="|||-1");
   const GameType others[]={GAME_MP_LOAD,GAME_HOTSEAT_LOAD,GAME_PBEM_LOAD,GAME_MP_NEW,GAME_HOTSEAT_SCENARIO,GAME_NONE,GAME_REPLAY};
   for(size_t i=0;i<sizeof(others)/sizeof(others[0]);i++)
   { gameType(others[i]);
     assert(!DB.isValid()&&DB.m_sqlite!=NULL&&g_game.m_szLoopHistoryState=="NO_FILE"&&g_game.m_kLoopHistory.kCounts.iScope==Seed::SCOPE_ALL);
     assert(g_game.getGameLabelScope(3)==-1&&answered(3)=="|||-1"&&g_game.getLoopHistoryState().empty());
     assert(answered(0)=="Xml|Xml|Xml|1"&&answered(1)=="Xml|Xml|Xml|1"&&answered(2)=="|||-1");
     // (whatever the history's members hold: every state, with every scope)
     { std::string const state=g_game.m_szLoopHistoryState;const char* const states[]={"SEEDED","WINS_ONLY","OFF","EMPTY","FAILED","REFUSED",""};
       for(int k=0;k<7;k++) for(int scope=0;scope<Seed::NUM_SCOPE_TYPES;scope++)
       { g_game.m_szLoopHistoryState=states[k];g_game.m_kLoopHistory.kCounts.iScope=scope;assert(g_game.getGameLabelScope(3)==-1); }
       g_game.m_szLoopHistoryState=state;g_game.m_kLoopHistory.kCounts.iScope=Seed::SCOPE_ALL; }
     gameType(GAME_SP_LOAD);assert(DB.isValid()&&g_game.getGameLabelScope(3)==Seed::SCOPE_ALL&&answered(3)=="League|S 1|Final|2"); }
   gameType(GAME_SP_SCENARIO);assert(answered(3)=="League|S 1|Final|2");
   gameType(GAME_SP_NEW);assert(answered(3)=="League|S 1|Final|2");defineText("SQL_ARCHIVE_SEED_SCOPE","ALL"); }
 // The two other ways in which typed labels are given up: a game that is not running (4), and one that cannot be
 // registered (5). A game for which nothing was typed leaves the outcome as it was.
 { g_game.m_eGameState=GAMESTATE_OVER;labelDatabase(109);g_game.applyGameLabels(L"B",L"",L"",Seed::SCOPE_SEASON);g_game.registerInDatabase();
   assert(logged("labels discarded: the game is not running")&&g_game.getGameLabelOutcome()==4&&Labels::OUTCOME_DISCARDED_NOT_RUNNING==4&&!g_game.isGameLabelsPending()&&answered(3)=="|||-1");
   g_game.m_eGameState=GAMESTATE_ON;
   labelDatabase(110);g_game.applyGameLabels(L"C",L"",L"",Seed::SCOPE_SEASON);g_game.m_iStartTurn=-1;g_game.registerInDatabase();
   assert(logged("labels discarded: the game could not be registered")&&g_game.getGameLabelOutcome()==5&&Labels::OUTCOME_DISCARDED_NOT_REGISTERED==5&&!g_game.isGameLabelsPending()&&!DB.isValid());(void)shown(true);
   assert(answered(3)=="|||-1"&&answered(2)=="C|||0");
   assert(labelGame(111)==PLAIN&&g_game.getGameLabelOutcome()==5&&answered(3)=="Xml|Xml|Xml|2");(void)shown(false);
   // A single-player game that gives up its database has no label on record any more. Its seed is still the one that
   // its history holds, and that seed's scope is still the answer.
   assert(DB.uninit());assert(answered(3)=="|||2"&&answered(0)=="Xml|Xml|Xml|2");
   g_game.clearLoopHistory();assert(answered(3)=="|||-1"); }
 for(int k=0;k<3;k++) { undefine(DEFINES[k]); } undefine("SQL_ARCHIVE_SEED_SCOPE");
 g_game.m_eGameState=GAMESTATE_ON;g_game.m_iStartTurn=0;g_game.m_iTurn=1;defaultSettings();noArchive();defineInt("SQL_ARCHIVE_WRITE",0);testDatabasePath=":memory:";Labels::reset();
 (void)DB.uninit();gDLL->m_log.clear();screen().clear();
 std::cout<<"what the screen of the typed labels asks the game: the XML's labels as a game would store them (missing, a number, empty, NONE, blanks, not ASCII, 200 bytes) and its scope, "
   "what is waiting or else the XML, what was applied last, this game's record with and without a database, a settings row and a history, numbers that name nothing, "
   "a single-player savegame that goes on as a game of another kind (no label and no scope), "
   "Apply with the XML's texts (an untouched screen gives the XML's game), Clear, the outcome of every kind: passed\n";
}
// XANA: 01-01-2027 Game labels typed in the game (Claude)

// XANA: 01-02-2027 Game labels changed in the running game (Claude)
// The labels of a running game, changed in the game until its first turn ends or the first two teams meet:
// CvGame::hasGameLabels, canRelabelGame (the gate) and relabelInDatabase, cut out of CvGame.cpp likewise, with
// CvGame::requestSeed, which asks the archive file for them and for CvGame::seedFromArchive; and CvGame::relabelGame,
// which the popup "Game Details" calls (popup_test.cpp). That one is outside the block, and the driver takes it from CvGame.cpp by
// itself. After a change it calls two functions that need the AI and are not compiled here, CvGame::refreshLoopAttitudes
// and traceLoopMemory: spies stand in their place and note the history as it is when they are called.
// (tests/test_loop_refresh.py compiles relabelGame with the real refreshLoopAttitudes against stand-ins for the teams.)
static std::vector<std::string> g_relabelTail;
static std::string historyAtCall() { return g_game.getLoopHistoryState()+":"+num(static_cast<int>(g_game.getLoopHistory().pairs.size())); }
void CvGame::refreshLoopAttitudes() { assert(this==&g_game);g_relabelTail.push_back("refresh "+historyAtCall()); }
void CvGame::traceLoopMemory(char const* szPhase,TeamTypes eFirst,TeamTypes eSecond)const
{ assert(this==&g_game&&eFirst==NO_TEAM&&eSecond==NO_TEAM);g_relabelTail.push_back(std::string("trace ")+szPhase+" "+historyAtCall()); }
// Everything that a change of the labels could touch, as it is at one moment: the game's image (with it the settings
// row), the number and the digest of its commands, its history with its state, its scope and its counts, the store of
// typed labels, the debug copy, the failed assertions, the lines of the log, and how often the path of the archive file
// was asked for and a folder made. still(lines, lookups): all of it is as it was, but for so many more lines and lookups.
struct Frozen { bool valid;Bytes image,copy;int commands,asserts,lookups,folders;unsigned digest;size_t lines;std::string history,typed;
 static std::string historyNow()
 { Seed::Counts const& c=g_game.m_kLoopHistory.kCounts;
   return g_game.m_szLoopHistoryState+"/"+num(c.iScope)+"/"+num(c.iGamesOutside)+"/"+seedText(g_game.m_kLoopHistory,g_game.m_szLoopHistoryState.c_str()); }
 static Bytes copyNow() { return isFile(DEBUG_COPY)?bytesOf(DEBUG_COPY):Bytes(); }
 Frozen():valid(DB.isValid()),image(valid?imageOf(raw()):Bytes()),copy(copyNow()),commands(DB.getNumCommandsExecuted()),asserts(g_iFailedAsserts),lookups(g_iPathLookups),folders(g_iPathFolders),
  digest(DB.getCommandDigest()),lines(gDLL->m_log.size()),history(historyNow()),typed(store()) {}
 bool still(size_t moreLines=0,int moreLookups=0)const
 { return DB.isValid()==valid&&(valid?imageOf(raw()):Bytes())==image&&copyNow()==copy&&DB.getNumCommandsExecuted()==commands&&DB.getCommandDigest()==digest&&g_iFailedAsserts==asserts
     &&g_iPathLookups==lookups+moreLookups&&g_iPathFolders==folders&&gDLL->m_log.size()==lines+moreLines&&historyNow()==history&&store()==typed; } };
// Whether a text is the one that is wanted; if not, both are shown.
static bool reads(std::string const& got,std::string const& want) { if(got!=want) std::cerr<<"got:  "<<got<<"\nwant: "<<want<<"\n";return got==want; }
// A change as the popup asks for it. Returns "<the answer>;<the lines that it has logged>;<the calls that the spies got>".
// Only a change that was done has calls. Whatever the answer, the store of typed labels is as it was.
static std::string relabel(const wchar_t* series,const wchar_t* season,const wchar_t* match,int scope)
{ static const char* const answers[]={"SAME","DONE","CLOSED","REFUSED"};
  size_t const lines=gDLL->m_log.size();std::string const typed=store();assert(g_relabelTail.empty());
  int const answer=g_game.relabelGame(series,season,match,scope);assert(answer>=0&&answer<4&&store()==typed);
  std::string tail;for(size_t i=0;i<g_relabelTail.size();i++) tail+=(i?"|":"")+g_relabelTail[i];
  g_relabelTail.clear();assert(tail.empty()==(answer!=CvGame::GAME_RELABEL_DONE));
  return std::string(answers[answer])+";"+saidSince(lines)+";"+tail; }
static std::wstring wide(std::string const& s) { return std::wstring(s.begin(),s.end()); }
// The popup closed with OK and nothing touched: its three boxes of the labels hold what the game has shown (source 3), and
// its fourth box holds the word of the scope that the game shows (CvGame::getGameLabelScopeShown: the scope on record, or
// the XML's where there is none on record), which the game reads back as that scope (getGameLabelScopeTyped).
static const wchar_t* const SCOPE_BOX[]={L"SEASON",L"SERIES",L"ALL"};
static std::string untouched()
{ std::wstring const a=wide(g_game.getGameLabel(0,3).c_str()),b=wide(g_game.getGameLabel(1,3).c_str()),c=wide(g_game.getGameLabel(2,3).c_str());
  int const shows=g_game.getGameLabelScopeShown();assert(shows>=0&&shows<Seed::NUM_SCOPE_TYPES);
  int const scope=g_game.getGameLabelScopeTyped(SCOPE_BOX[shows]);assert(scope==shows);return relabel(a.c_str(),b.c_str(),c.c_str(),scope); }
// What SQLite is asked on the game's connection while a piece of the test runs: an authorizer notes the table of every
// read and every write of a statement that is prepared. (Setting an authorizer makes SQLite prepare every statement of
// the connection anew before its next step, those of the manager's cache among them: a statement that is only stepped
// is noted too. The game's database must be there while an object of this kind lives.)
struct Asked { std::string tables;
 static int note(void* self,int action,const char* first,const char*,const char*,const char*)
 { if(action==SQLITE_READ||action==SQLITE_UPDATE||action==SQLITE_INSERT||action==SQLITE_DELETE) static_cast<Asked*>(self)->tables+=std::string(first!=NULL?first:"?")+";";
   return SQLITE_OK; }
 Asked() { int const rc=sqlite3_set_authorizer(raw(),&Asked::note,this);assert(rc==SQLITE_OK);(void)rc; }
 ~Asked() { sqlite3_set_authorizer(raw(),NULL,NULL); }
 std::string take() { std::string const t=tables;tables.clear();return t; } };
// A word that can be typed into the popup's box of the scope, and the scope that it names (-1: none). The driver puts
// the same list into popup_test.cpp, where the popup's OK hands the box on.
struct ScopeWord { const wchar_t* typed;int scope; };
static ScopeWord const SCOPE_WORDS[]={
/*@SCOPE_WORDS@*/
};
// The labels of the game are fixed: the gate says so; a change gets one line for the log and changes nothing, whichever
// of the four values differs; nobody looks for the archive file; and an untouched popup is still "the same", without a line.
static bool fixed()
{ if(!g_game.hasGameLabels()||g_game.canRelabelGame()) return false;
  Frozen shut;const char* const LINE="CLOSED;labels NOT changed: the labels of this game are fixed;";
  int const shows=g_game.getGameLabelScopeShown(),scope=(shows==Seed::SCOPE_ALL?Seed::SCOPE_SERIES:Seed::SCOPE_ALL);
  std::wstring const a=wide(g_game.getGameLabel(0,3).c_str()),b=wide(g_game.getGameLabel(1,3).c_str()),c=wide(g_game.getGameLabel(2,3).c_str());
  bool ok=reads(relabel(L"Another",b.c_str(),c.c_str(),shows),LINE)&&reads(relabel(a.c_str(),L"Another",c.c_str(),shows),LINE)
    &&reads(relabel(a.c_str(),b.c_str(),L"Another",shows),LINE)&&reads(relabel(a.c_str(),b.c_str(),c.c_str(),scope),LINE)&&shut.still(4);
  return ok&&reads(untouched(),"SAME;;")&&reads(relabel(NULL,NULL,NULL,shows),"SAME;;")&&shut.still(4)&&!DB.isStatusPending(); }
static void relabels()
{
 gameType(GAME_SP_NEW);defaultSettings();undefine("SQL_ARCHIVE_SEED_GAMES");undefine("SQL_ARCHIVE_SEED_MIN_TURNS");undefine("SQL_ARCHIVE_SEED_SCOPE");undefine("SQL_DEBUG_EXPORT");
 testDatabasePath=ARCHIVE;noArchive();noDebugCopy();teams();SQLGameData game;
 g_game.m_eGameState=GAMESTATE_ON;g_game.m_bFinalInitialized=true;g_game.m_eActive=P(0);g_game.m_iElapsedGameTurns=0;g_game.m_iAIAutoPlay=0;
 assert(CvGame::GAME_RELABEL_SAME==0&&CvGame::GAME_RELABEL_DONE==1&&CvGame::GAME_RELABEL_CLOSED==2&&CvGame::GAME_RELABEL_REFUSED==3);
 // The archive file of these cases: two games of the same four leaders. The first has no labels; in it the person in
 // slot 0 declares war on slot 1 and the AI in slot 1 on slot 4 (four pairs). The second is of the series "League" and
 // its season "Season 1"; in it slot 1 declares war on slot 4 (two pairs).
 { undefine("SQL_ARCHIVE_WRITE");(void)seededGame(200);g_game.m_iTurn=40;declare(0,1);
   g_game.m_iTurn=90;g_game.recordWar(P(1),P(4),1,4,true,false,false,NO_PLAYER,WARPLAN_TOTAL,37,-12,P(4),30,-20,g_game.personalityOnRecord(P(1)),g_game.personalityOnRecord(P(4)));
   Facts const first={ true,"VICTORY_CONQUEST",4,1,false,false,false,"" };g_game.m_iTurn=210;finishGame(first);assert(has(lastLog(),"; archived (game 1 of the file, record hash "));
   defineText("SQL_ARCHIVE_SERIES","League");defineText("SQL_ARCHIVE_SEASON","Season 1");(void)seededGame(201);
   g_game.m_iTurn=60;declare(1,4);Facts const second={ true,"VICTORY_CONQUEST",1,1,false,false,false,"" };g_game.m_iTurn=120;finishGame(second);
   assert(has(lastLog(),"; archived (game 2 of the file, record hash "));undefine("SQL_ARCHIVE_SERIES");undefine("SQL_ARCHIVE_SEASON");defineInt("SQL_ARCHIVE_WRITE",0); }
 Bytes const archive=bytesOf(ARCHIVE);
 // What the file gives to a game, by the game's labels and the scope of its seed
 std::string const NO_LABELS="seed: 1 games, 4 leaders, 4 pairs (2 seen, 2 in the victory history, 1 under other labels)",
   SEASON_1="seed: 1 games, 4 leaders, 2 pairs (2 seen, 2 in the victory history, 1 under other labels)",
   NOBODYS="seed: 0 games, 4 leaders, 0 pairs (2 seen, 2 in the victory history, 2 under other labels)",
   SERIES="seed: 1 games, 4 leaders, 2 pairs (2 seen, 2 in the victory history, 1 under other labels, scope SERIES)",
   EVERY="seed: 2 games, 4 leaders, 4 pairs (2 seen, 2 in the victory history, scope ALL)";

 // A new game without labels, on its first turn: it has labels on record (none), and they can be changed.
 assert(reads(seededGame(210),NO_LABELS+"|game registered"));(void)shown(false);
 std::string const id=game.queryGameID().c_str(),setUp=historyRows(),rowsAtSetup=everything(raw());int const commands=DB.getNumCommandsExecuted();
 assert(g_game.hasGameLabels()&&g_game.canRelabelGame()&&answered(3)=="|||0"&&text(LABELS)=="-|-|1"&&rememberedWars(true)=="LEADER_A>LEADER_B:1 LEADER_B>LEADER_E:1");
 // Nothing differs: the popup was closed with OK and nothing typed. That is the ordinary case, and nothing happens:
 // no command, no line, and nobody looks for the archive file (which cannot be read just now). The same for what is
 // stored as the same: the word NONE and blanks for a label that the game does not have, no box at all, and a number
 // that is no scope for the scope of a season.
 { writeFile(ARCHIVE,std::string(3000,'x'));Frozen same;
   assert(untouched()=="SAME;;"&&relabel(L"",L"",L"",Seed::SCOPE_SEASON)=="SAME;;"&&relabel(NULL,NULL,NULL,Seed::SCOPE_SEASON)=="SAME;;");
   assert(relabel(L"NONE",L" NONE ",L"NONE",Seed::SCOPE_SEASON)=="SAME;;"&&relabel(L"   ",L"",NULL,Seed::SCOPE_SEASON)=="SAME;;");
   assert(relabel(L"",L"",L"",-1)=="SAME;;"&&relabel(L"",L"",L"",Seed::NUM_SCOPE_TYPES)=="SAME;;"&&relabel(L"",L"",L"",INT_MAX)=="SAME;;"&&relabel(L"",L"",L"",INT_MIN)=="SAME;;");
   assert(same.still()&&silent());writeFile(ARCHIVE,archive); }

 // The Series is changed. One command, the labels'; the archive file is read once more, for the seed of the new
 // labels, which no game of the file has: the game's history is that seed now, and a history with pairs has gone, so
 // the AI is asked to work out its attitudes anew, with the new history in place, and the trace gets its phase. Two
 // lines for the log (the bytes of Series, Season and Match and the scope, never a text; the seed's line as a
 // registration writes it), then the news, whose line has the game as it goes on; the screen shows the news with the
 // seed's, every character of it.
 { int const lookups=g_iPathLookups,folders=g_iPathFolders;size_t const lines=gDLL->m_log.size();
   assert(reads(relabel(L"League",L"",L"",Seed::SCOPE_SEASON),"DONE;labels changed: 6|0|0 bytes, scope SEASON|"+NOBODYS+"|labels changed;refresh SEEDED:0|trace relabel SEEDED:0"));
   assert(text(LABELS)=="League|-|1"&&text(MATCH_TYPE)=="null"&&DB.getNumCommandsExecuted()==commands+1&&answered(3)=="League|||0"&&scopeText()=="SEASON:2"&&rememberedWars(true).empty());
   assert(g_iPathLookups==lookups+1&&g_iPathFolders==folders&&bytesOf(ARCHIVE)==archive&&!isFile((std::string(ARCHIVE)+"-journal").c_str())&&game.queryGameID()==id.c_str());
   for(size_t i=lines;i<gDLL->m_log.size();i++) assert(!has(gDLL->m_log[i],"League"));
   assert(reads(shown(false),"SQLite: labels changed; seed: 0 games, 4 leaders, 0 pairs. Database on: schema "+ver()+", game "+id+", 4 participants, "+num(commands+1)+" commands."+nowSaid()));assert(silent());
   assert(untouched()=="SAME;;"&&relabel(L"  League ",L" ",NULL,Seed::SCOPE_SEASON)=="SAME;;"&&g_iPathLookups==lookups+1); }
 // The Season is changed: the game is of the season that the second game of the file is of. One command again, and a
 // history with pairs has come.
 assert(reads(relabel(L"League",L"Season 1",L"",Seed::SCOPE_SEASON),"DONE;labels changed: 6|8|0 bytes, scope SEASON|"+SEASON_1+"|labels changed;refresh SEEDED:2|trace relabel SEEDED:2"));
 assert(text(LABELS)=="League|Season 1|1"&&DB.getNumCommandsExecuted()==commands+2&&answered(3)=="League|Season 1||0"&&scopeText()=="SEASON:1"&&rememberedWars(true)=="LEADER_B>LEADER_E:1");
 assert(reads(shown(false),"SQLite: labels changed; seed: 1 games, 4 leaders, 2 pairs. Database on: schema "+ver()+", game "+id+", 4 participants, "+num(commands+2)+" commands."+nowSaid()));
 // Both are changed, by one command, to labels that no game has; and from those to others that no game has: neither
 // the history that went nor the one that came has pairs then, and the AI is not asked (the trace is).
 assert(reads(relabel(L"Cup",L"Spring",L"",Seed::SCOPE_SEASON),"DONE;labels changed: 3|6|0 bytes, scope SEASON|"+NOBODYS+"|labels changed;refresh SEEDED:0|trace relabel SEEDED:0"));
 assert(text(LABELS)=="Cup|Spring|1"&&DB.getNumCommandsExecuted()==commands+3);(void)shown(false);
 assert(reads(relabel(L"Cup",L"Summer",L"",Seed::SCOPE_SEASON),"DONE;labels changed: 3|6|0 bytes, scope SEASON|"+NOBODYS+"|labels changed;trace relabel SEEDED:0"));
 assert(text(LABELS)=="Cup|Summer|1"&&DB.getNumCommandsExecuted()==commands+4);(void)shown(false);
 // Back to no labels, by the word NONE and an empty box: the game is what its registration made it, row for row and
 // with the history of its setup. (Its commands are more, and so its digest is another.)
 assert(reads(relabel(L"NONE",L"",L"",Seed::SCOPE_SEASON),"DONE;labels changed: 0|0|0 bytes, scope SEASON|"+NO_LABELS+"|labels changed;refresh SEEDED:4|trace relabel SEEDED:4"));
 assert(text(LABELS)=="-|-|1"&&DB.getNumCommandsExecuted()==commands+5&&historyRows()==setUp&&everything(raw())==rowsAtSetup&&answered(3)=="|||0");(void)shown(false);

 // The Match. Set, changed, taken away by an empty box, set again and taken away by the word NONE: one command each
 // time, the Match's own, also for a Match that goes (the column is NULL again); the two other labels are as they
 // were, and the seed, which does not go by the Match, is read again and is the same.
 { const wchar_t* const typed[]={L"Final",L" Game 3 ",L"",L"Semi",L"NONE"};const char* const stored[]={"Final","Game 3","-","Semi","-"};const char* const bytes[]={"5","6","0","4","0"};
   assert(relabel(L"League",L"Season 1",L"",Seed::SCOPE_SEASON).find("DONE;")==0);(void)shown(false);
   int const before=DB.getNumCommandsExecuted();std::string const rows=historyRows();
   for(int i=0;i<5;i++)
   { int const lookups=g_iPathLookups;
     assert(reads(relabel(L"League",L"Season 1",typed[i],Seed::SCOPE_SEASON),std::string("DONE;labels changed: 6|8|")+bytes[i]+" bytes, scope SEASON|"+SEASON_1+"|labels changed;refresh SEEDED:2|trace relabel SEEDED:2"));
     assert(text(MATCH)==stored[i]&&(text(MATCH_TYPE)=="null")==(stored[i][0]=='-')&&text(LABELS)=="League|Season 1|1"&&DB.getNumCommandsExecuted()==before+i+1&&historyRows()==rows&&g_iPathLookups==lookups+1);
     assert(answered(3)==std::string("League|Season 1|")+(stored[i][0]=='-'?"":stored[i])+"|0"&&untouched()=="SAME;;");(void)shown(false); }
   // (No box for the two other labels: they stay, and the Match alone is changed.)
   assert(relabel(NULL,NULL,L"Final",Seed::SCOPE_SEASON).find("DONE;labels changed: 6|8|5 bytes, scope SEASON|")==0&&text(LABELS)=="League|Season 1|1"&&text(MATCH)=="Final"&&DB.getNumCommandsExecuted()==before+6);(void)shown(false);
   // A Match and a label in one change: two commands, the labels' first.
   assert(relabel(L"League",L"Season 2",L"Semi",Seed::SCOPE_SEASON).find("DONE;labels changed: 6|8|4 bytes, scope SEASON|"+NOBODYS)==0&&text(LABELS)=="League|Season 2|1"&&text(MATCH)=="Semi"&&DB.getNumCommandsExecuted()==before+8);(void)shown(false); }

 // The scope alone. No command: the scope is in no table. The image, the number of the commands and their digest are
 // what they were; the history is the seed of the wider window, with the scope that it was asked with and its counts;
 // and the game says what it says of every change.
 { Bytes const image=imageOf(raw());int const before=DB.getNumCommandsExecuted(),lookups=g_iPathLookups;unsigned const digest=DB.getCommandDigest();
   assert(reads(relabel(L"League",L"Season 2",L"Semi",Seed::SCOPE_SERIES),"DONE;labels changed: 6|8|4 bytes, scope SERIES|"+SERIES+"|labels changed;refresh SEEDED:2|trace relabel SEEDED:2"));
   assert(imageOf(raw())==image&&DB.getNumCommandsExecuted()==before&&DB.getCommandDigest()==digest&&g_iPathLookups==lookups+1&&scopeText()=="SERIES:1"&&answered(3)=="League|Season 2|Semi|1"&&g_game.getGameLabelScope(3)==Seed::SCOPE_SERIES);
   assert(reads(shown(false),"SQLite: labels changed; seed: 1 games, 4 leaders, 2 pairs. Database on: schema "+ver()+", game "+id+", 4 participants, "+num(before)+" commands."+nowSaid()));
   assert(untouched()=="SAME;;"&&relabel(NULL,NULL,NULL,Seed::SCOPE_SERIES)=="SAME;;");
   assert(reads(relabel(NULL,NULL,NULL,Seed::SCOPE_ALL),"DONE;labels changed: 6|8|4 bytes, scope ALL|"+EVERY+"|labels changed;refresh SEEDED:4|trace relabel SEEDED:4"));
   assert(imageOf(raw())==image&&DB.getCommandDigest()==digest&&scopeText()=="ALL:0"&&g_game.getGameLabelScope(3)==Seed::SCOPE_ALL);(void)shown(false);
   // (a number that is no scope is the scope of a season, and that differs from ALL)
   assert(reads(relabel(NULL,NULL,NULL,99),"DONE;labels changed: 6|8|4 bytes, scope SEASON|"+NOBODYS+"|labels changed;refresh SEEDED:0|trace relabel SEEDED:0"));
   assert(imageOf(raw())==image&&DB.getCommandDigest()==digest&&scopeText()=="SEASON:2"&&g_game.getGameLabelScope(3)==Seed::SCOPE_SEASON);(void)shown(false); }
 // That scope of a season is the change's own, whatever the XML says. (The request of a registration falls back on
 // the XML's scope for a number that is no scope; the seed of a change is asked for with the scope that the change
 // has made of its number, the one that its line names.) A game that the XML has given the scope ALL, and each number
 // that is no scope: the seed of the season, the season's scope on record, and no command.
 { defineText("SQL_ARCHIVE_SEED_SCOPE","ALL");assert(reads(seededGame(255),EVERY+"|game registered"));(void)shown(false);
   assert(g_game.getGameLabelScope(0)==Seed::SCOPE_ALL&&g_game.getGameLabelScope(3)==Seed::SCOPE_ALL&&answered(3)=="|||2"&&scopeText()=="ALL:0"&&untouched()=="SAME;;");
   Bytes const image=imageOf(raw());int const before=DB.getNumCommandsExecuted();unsigned const digest=DB.getCommandDigest();
   int const none[]={99,-1,Seed::NUM_SCOPE_TYPES,INT_MAX,INT_MIN};
   for(size_t i=0;i<sizeof(none)/sizeof(none[0]);i++)
   { assert(reads(relabel(NULL,NULL,NULL,none[i]),"DONE;labels changed: 0|0|0 bytes, scope SEASON|"+NO_LABELS+"|labels changed;refresh SEEDED:4|trace relabel SEEDED:4"));
     assert(scopeText()=="SEASON:1"&&g_game.getGameLabelScope(3)==Seed::SCOPE_SEASON&&answered(3)=="|||0"&&g_game.getGameLabelScope(0)==Seed::SCOPE_ALL);(void)shown(false);
     assert(relabel(L"",L"",L"",none[i])=="SAME;;"&&untouched()=="SAME;;");
     assert(reads(relabel(NULL,NULL,NULL,Seed::SCOPE_ALL),"DONE;labels changed: 0|0|0 bytes, scope ALL|"+EVERY+"|labels changed;refresh SEEDED:4|trace relabel SEEDED:4"));
     assert(scopeText()=="ALL:0"&&g_game.getGameLabelScope(3)==Seed::SCOPE_ALL);(void)shown(false); }
   assert(imageOf(raw())==image&&DB.getNumCommandsExecuted()==before&&DB.getCommandDigest()==digest);undefine("SQL_ARCHIVE_SEED_SCOPE"); }

 // SQLSettingsData::queryUWAI by itself: the row's value as it is stored, and the question writes nothing. "Not on
 // record", and false for the caller, for a row without a value (its labels' command never ran), without the settings
 // row and without a database.
 { SQLSettingsData set;(void)seededGame(222);(void)shown(false);
   { Untouched asked;bool uwai=false;assert(set.queryUWAI(uwai)&&uwai&&asked.still()); }
   assert(set.setLabels(NULL,NULL,false));{ bool uwai=true;assert(set.queryUWAI(uwai)&&!uwai); }
   assert(DB.exec("UPDATE GameSettings SET bUWAI = NULL;"));{ bool uwai=true;assert(!set.queryUWAI(uwai)&&!uwai); }
   labelDatabase(223);{ bool uwai=true;assert(!set.isRecorded()&&!set.queryUWAI(uwai)&&!uwai); }
   assert(DB.uninit());{ Untouched none;bool uwai=true;assert(!set.queryUWAI(uwai)&&!uwai&&none.still()); } }
 // Whether UWAI was in charge is a fact of the setup, and the command of the labels writes it anew: the change hands
 // it what the row has, whatever the game says by now. (The value is under the record hash of the archive file.)
 for(int k=0;k<2;k++)
 { getUWAI().m_bEnabled=(k==0);(void)seededGame(211+k);(void)shown(false);std::string const row=text(SETTINGS),uwai=(k==0?"1":"0");
   assert(text(LABELS)=="-|-|"+uwai);getUWAI().m_bEnabled=(k!=0);
   assert(relabel(L"League",L"Season 1",L"Final",Seed::SCOPE_SERIES).find("DONE;")==0&&text(LABELS)=="League|Season 1|"+uwai);(void)shown(false);
   assert(relabel(L"",L"",L"",Seed::SCOPE_SEASON).find("DONE;")==0&&text(LABELS)=="-|-|"+uwai&&text(SETTINGS)==row);(void)shown(false);getUWAI().m_bEnabled=true; }

 // What is typed is stored as the store of typed labels would store a box, with the game's recorded label in the
 // place of the XML text: printable ASCII, a '?' for any other character, 127 bytes, no blanks at the ends. No box at
 // all leaves a label as it is.
 { (void)seededGame(213);(void)shown(false);const wchar_t accents[]={L' ',L'F',L'i',L'n',0xE9,L' ',0x4E16,L'\t',L'1',L' ',0};
   assert(reads(relabel(accents,std::wstring(200,L'm').c_str(),L"  Final  ",Seed::SCOPE_SEASON),"DONE;labels changed: 8|127|5 bytes, scope SEASON|"+NOBODYS+"|labels changed;refresh SEEDED:0|trace relabel SEEDED:0"));(void)shown(false);
   assert(answered(3)=="Fin? ??1|"+std::string(127,'m')+"|Final|0"&&text(LABELS)=="Fin? ??1|"+std::string(127,'m')+"|1"&&untouched()=="SAME;;");
   // (200 characters whose first 127 are the label on record: the same label; and the first 126 of them: another)
   assert(relabel(NULL,std::wstring(200,L'm').c_str(),NULL,Seed::SCOPE_SEASON)=="SAME;;"&&relabel(accents,NULL,L"Final",Seed::SCOPE_SEASON)=="SAME;;");
   assert(relabel(NULL,std::wstring(126,L'm').c_str(),NULL,Seed::SCOPE_SEASON).find("DONE;labels changed: 8|126|5 bytes, scope SEASON|")==0);(void)shown(false);
   assert(relabel(L"X",NULL,NULL,Seed::SCOPE_SEASON).find("DONE;labels changed: 1|126|5 bytes")==0&&answered(3)=="X|"+std::string(126,'m')+"|Final|0");(void)shown(false);
   assert(relabel(NULL,L"Y",NULL,Seed::SCOPE_SEASON).find("DONE;labels changed: 1|1|5 bytes")==0&&relabel(NULL,NULL,L"",Seed::SCOPE_SEASON).find("DONE;labels changed: 1|1|0 bytes")==0&&answered(3)=="X|Y||0");(void)shown(false);
   // A label that the row has with blanks (an XML text keeps them): a box that shows it leaves it; typed without them, it is another label.
   defineText("SQL_ARCHIVE_SERIES","Liga ");defineText("SQL_ARCHIVE_SEASON","  Fr\xFChjahr 1");defineText("SQL_ARCHIVE_MATCH","NONE ");(void)seededGame(214);(void)shown(false);
   defaultSettings();assert(answered(3)=="Liga |  Fr?hjahr 1|NONE |0"&&untouched()=="SAME;;"&&relabel(L"Liga ",L"  Fr?hjahr 1",L"NONE ",Seed::SCOPE_SEASON)=="SAME;;");
   assert(relabel(L"Liga",NULL,NULL,Seed::SCOPE_SEASON).find("DONE;labels changed: 4|12|5 bytes")==0&&text(LABELS)=="Liga|  Fr?hjahr 1|1"&&text(MATCH)=="NONE ");(void)shown(false);
   // (the Match "NONE " typed again is the Match on record; typed with more blanks it is the word NONE, which is no Match)
   assert(relabel(NULL,NULL,L"NONE ",Seed::SCOPE_SEASON)=="SAME;;"&&relabel(NULL,NULL,L" NONE  ",Seed::SCOPE_SEASON).find("DONE;labels changed: 4|12|0 bytes")==0&&text(MATCH_TYPE)=="null");(void)shown(false); }
 // A row that another program has changed need not hold what a command writes: here a byte that is no ASCII (the
 // u-umlaut of Latin-1), in each of the three labels in turn. The popup shows such a label as the game answers it,
 // with a '?' for the byte, and a change compares the record as the popup has shown it, not as the row has it: closed
 // with OK and nothing touched, the popup is "the same" and nothing happens (no command, no line, nobody looks for the
 // archive file, which cannot be read just now, and the row keeps its byte), while the labels can still be changed
 // and once they are fixed. The game's own commands write printable ASCII only; it is the row of a savegame that can
 // hold such a byte, and the popup of a game that was loaded must not write a line at every OK.
 { const char* const columns[]={"szSeries","szSeason","szMatch"};const char* const shows[]={"Fr?h|||0","|Fr?h||0","||Fr?h|0"};
   for(int k=0;k<3;k++)
   { std::string const column=columns[k],bytes="SELECT hex("+column+") FROM GameSettings;";
     (void)seededGame(250+k);(void)shown(false);assert(DB.exec(("UPDATE GameSettings SET "+column+" = CAST(x'4672FC68' AS TEXT);").c_str()));
     assert(text(bytes.c_str())=="4672FC68"&&answered(3)==shows[k]&&g_game.canRelabelGame());
     { writeFile(ARCHIVE,std::string(3000,'x'));Frozen foreign;
       assert(reads(untouched(),"SAME;;")&&relabel(NULL,NULL,NULL,Seed::SCOPE_SEASON)=="SAME;;"&&foreign.still()&&silent());
       g_game.m_iElapsedGameTurns=1;assert(fixed());g_game.m_iElapsedGameTurns=0;
       assert(g_game.canRelabelGame()&&text(bytes.c_str())=="4672FC68");writeFile(ARCHIVE,archive); }
     // (that row in a savegame: loaded, the game shows the same label, its labels are fixed, and its popup is as silent)
     { Bytes const save=historySection();restoreHistory(save);g_game.completeDatabase();(void)shown(false);
       assert(DB.getLoadedVersion()==SQL_SCHEMA_VERSION&&text(bytes.c_str())=="4672FC68"&&answered(3)==shows[k]&&fixed()); } } }

 // A game with its new labels is the game that a registration with those labels would have set up: the same rows in
 // every table and the same history with the same counts, under each setting of the seed's XML entries.
 { struct Xml { int games,minTurns,mod; };Xml const xmls[]={{10,10,0},{1,10,0},{-1,0,0},{10,205,0},{10,10,77},{0,10,0}};
   struct Want { const wchar_t* series;const wchar_t* season;const wchar_t* match;int scope; };
   Want const wants[]={{L"League",L"Season 1",L"Final",Seed::SCOPE_SEASON},{L"League",L"Season 2",L"",Seed::SCOPE_SERIES},{L"",L"",L"Game 3",Seed::SCOPE_ALL},{L"Cup",L"",L"",Seed::SCOPE_SEASON}};
   for(size_t x=0;x<sizeof(xmls)/sizeof(xmls[0]);x++) for(size_t w=0;w<sizeof(wants)/sizeof(wants[0]);w++)
   { defineInt("SQL_ARCHIVE_SEED_GAMES",xmls[x].games);defineInt("SQL_ARCHIVE_SEED_MIN_TURNS",xmls[x].minTurns);if(xmls[x].mod!=0) defineInt("SAVE_VERSION",xmls[x].mod);else undefine("SAVE_VERSION");
     Labels::reset();Labels::apply(wants[w].series,wants[w].season,wants[w].match,wants[w].scope,NULL,NULL,NULL);
     std::string const said=labelGame(220);(void)shown(false);std::string const rows=everything(raw()),history=Frozen::historyNow(),seedLine=said.substr(said.find('|')+1,said.rfind('|')-said.find('|')-1);
     assert(labelGame(220).find("labels: ")!=0&&everything(raw())!=rows);(void)shown(false);
     std::string const changed=relabel(wants[w].series,wants[w].season,wants[w].match,wants[w].scope);
     if(changed.find("DONE;labels changed: ")!=0||!has(changed,("|"+seedLine+"|labels changed;").c_str())||everything(raw())!=rows||Frozen::historyNow()!=history)
     { std::cerr<<x<<" "<<w<<"\n"<<changed<<"\n"<<said<<"\n"<<Frozen::historyNow()<<"\n"<<history<<"\n";assert(false); }
     (void)shown(false); }
   undefine("SQL_ARCHIVE_SEED_GAMES");undefine("SQL_ARCHIVE_SEED_MIN_TURNS");undefine("SAVE_VERSION");Labels::reset(); }
 // No seed is an answer too, and no refusal: a game can be relabelled while there is no archive file, while the file
 // has no game of this mod, and while the XML asks for no seed (then nobody looks for the file). The history has the
 // state and the scope of the request each time.
 { (void)seededGame(215);(void)shown(false);int const before=DB.getNumCommandsExecuted();
   noArchive();int lookups=g_iPathLookups;
   assert(reads(relabel(L"A",NULL,NULL,Seed::SCOPE_SERIES),"DONE;labels changed: 1|0|0 bytes, scope SERIES|seed: none (no archive file)|labels changed;refresh NO_FILE:0|trace relabel NO_FILE:0"));
   assert(g_iPathLookups==lookups+1&&!isFile(ARCHIVE)&&g_game.getLoopHistoryState()=="NO_FILE"&&scopeText()=="SERIES:0"&&answered(3)=="A|||1"&&DB.getNumCommandsExecuted()==before+1);
   assert(reads(shown(false),"SQLite: labels changed. Database on: schema "+ver()+", game "+std::string(game.queryGameID().c_str())+", 4 participants, "+num(before+1)+" commands."+nowSaid()));
   writeFile(ARCHIVE,archive);defineInt("SAVE_VERSION",77);
   assert(reads(relabel(L"B",NULL,NULL,Seed::SCOPE_ALL),"DONE;labels changed: 1|0|0 bytes, scope ALL|seed: none (0 seen, 0 in the victory history, scope ALL)|labels changed;trace relabel EMPTY:0"));
   assert(g_game.getLoopHistoryState()=="EMPTY"&&scopeText()=="ALL:0"&&answered(3)=="B|||2");(void)shown(false);undefine("SAVE_VERSION");
   defineInt("SQL_ARCHIVE_SEED_GAMES",0);lookups=g_iPathLookups;
   assert(reads(relabel(L"C",NULL,NULL,Seed::SCOPE_SERIES),"DONE;labels changed: 1|0|0 bytes, scope SERIES|seed: off|labels changed;trace relabel OFF:0"));
   assert(g_iPathLookups==lookups&&g_game.getLoopHistoryState()=="OFF"&&scopeText()=="SERIES:0"&&seedInfo()=="OFF:1:0:10:0:0:0:0:0:0:0"&&answered(3)=="C|||1");(void)shown(false);
   undefine("SQL_ARCHIVE_SEED_GAMES");
   assert(reads(relabel(L"",NULL,NULL,Seed::SCOPE_SEASON),"DONE;labels changed: 0|0|0 bytes, scope SEASON|"+NO_LABELS+"|labels changed;refresh SEEDED:4|trace relabel SEEDED:4"));(void)shown(false); }

 // Read first, commit second. A file that cannot be used for the seed of the new labels: the game says so, as a
 // problem, and nothing has changed: no command has run, and the labels, the Match, the history, its state and its
 // scope are the old ones. A file that is not a database, no path at all, a folder of the file's name (with SQLite's
 // code in the line). And a call on another thread than the database's, which is refused before that, with a line of
 // its own, and without a look for the file (more of it further down).
 { (void)seededGame(216);(void)shown(false);assert(relabel(L"League",L"Season 1",L"Final",Seed::SCOPE_SEASON).find("DONE;")==0);(void)shown(false);
   const wchar_t* const changes[4][3]={{L"Cup",NULL,NULL},{NULL,L"Season 2",NULL},{NULL,NULL,L"Semi"},{NULL,NULL,NULL}};
   for(int c=0;c<4;c++)
   { int const scope=(c==3?Seed::SCOPE_ALL:Seed::SCOPE_SEASON);
     { writeFile(ARCHIVE,std::string(3000,'x'));Frozen old;
       assert(reads(relabel(changes[c][0],changes[c][1],changes[c][2],scope),"REFUSED;labels NOT changed: seed left out: not SQLite;")&&old.still(1,1));
       assert(has(shown(true),"SQLite: labels NOT changed: seed left out: not SQLite. Database on: schema ")&&silent()&&bytesOf(ARCHIVE)==std::string(3000,'x')); }
     { testDatabasePath="";Frozen old;
       assert(reads(relabel(changes[c][0],changes[c][1],changes[c][2],scope),"REFUSED;labels NOT changed: seed left out: no path;")&&old.still(1,1));(void)shown(true);testDatabasePath=ARCHIVE; }
     // (The request says whether the file may be opened for writing, as a registration's does: an installation that writes no
     // archive opens it for reading only, and SQLite then fails at another place, with another code.)
     { noArchive();assert(mkdir("relabel-folder.sqlite",0700)==0);testDatabasePath="relabel-folder.sqlite";
       if(c%2==0) undefine("SQL_ARCHIVE_WRITE");
       Frozen old;
       assert(reads(relabel(changes[c][0],changes[c][1],changes[c][2],scope),"REFUSED;labels NOT changed: seed left out: open failed;")&&old.still(1,1)&&has(lastLog(),c%2==0?", SQLite error 14\n":", SQLite error 266\n"));
       assert(has(shown(true),"SQLite: labels NOT changed: seed left out: open failed. Database on: schema ")&&rmdir("relabel-folder.sqlite")==0);
       defineInt("SQL_ARCHIVE_WRITE",0);testDatabasePath=ARCHIVE;writeFile(ARCHIVE,archive); }
     { Frozen old;g_ulTestThread=2;std::string const said=relabel(changes[c][0],changes[c][1],changes[c][2],scope);g_ulTestThread=1;
       assert(reads(said,"REFUSED;labels NOT changed: not the database's thread;")&&old.still(1,0)&&bytesOf(ARCHIVE)==archive);
       assert(has(lastLog(),": thread 2 (database opened by 1), ")&&has(shown(true),"SQLite: labels NOT changed: not the database's thread. Database on: schema ")); }
     assert(answered(3)=="League|Season 1|Final|0"&&text(LABELS)=="League|Season 1|1"&&text(MATCH)=="Final"&&g_game.getLoopHistoryState()=="SEEDED"&&rememberedWars(true)=="LEADER_B>LEADER_E:1"&&g_game.canRelabelGame()); }
   // The file can be used again: the same change is done.
   assert(reads(relabel(L"Cup",NULL,NULL,Seed::SCOPE_SEASON),"DONE;labels changed: 3|8|5 bytes, scope SEASON|"+NOBODYS+"|labels changed;refresh SEEDED:0|trace relabel SEEDED:0"));(void)shown(false); }
 // A game whose seed was refused when it was set up has no scope on record, and the popup shows the scope of the
 // XML for it, here that of a season: with that scope and its own labels nothing differs, and nothing is asked
 // again. Another scope or another label is a change: refused like the first request while the file is as it was,
 // done once it can be read. (Under another scope of the XML: the cases after this one.)
 { writeFile(ARCHIVE,std::string(3000,'x'));assert(seededGame(217)=="seed: left out: not SQLite|game registered");(void)shown(true);
   assert(g_game.getLoopHistoryState()=="REFUSED"&&g_game.getGameLabelScope(3)==-1&&answered(3)=="|||-1"&&g_game.canRelabelGame()&&g_game.getGameLabelScopeShown()==Seed::SCOPE_SEASON);
   { Frozen refused;assert(untouched()=="SAME;;"&&relabel(L"",L"",L"",Seed::SCOPE_SEASON)=="SAME;;"&&relabel(NULL,NULL,NULL,7)=="SAME;;"&&refused.still());
     assert(relabel(NULL,NULL,NULL,Seed::SCOPE_SERIES)=="REFUSED;labels NOT changed: seed left out: not SQLite;"&&refused.still(1,1)&&g_game.getGameLabelScope(3)==-1);(void)shown(true);
     writeFile(ARCHIVE,archive);assert(untouched()=="SAME;;"&&refused.still(1,1)); }
   assert(reads(relabel(NULL,NULL,NULL,Seed::SCOPE_SERIES),"DONE;labels changed: 0|0|0 bytes, scope SERIES|seed: 1 games, 4 leaders, 4 pairs (2 seen, 2 in the victory history, 1 under other labels, scope SERIES)|labels changed;refresh SEEDED:4|trace relabel SEEDED:4"));
   assert(g_game.getGameLabelScope(3)==Seed::SCOPE_SERIES&&answered(3)=="|||1");(void)shown(false);
   // (with the scope of a season on record now, that scope is what the popup shows, and another is a change)
   assert(relabel(NULL,NULL,NULL,Seed::SCOPE_SEASON).find("DONE;labels changed: 0|0|0 bytes, scope SEASON|"+NO_LABELS)==0&&g_game.getGameLabelScope(3)==Seed::SCOPE_SEASON);(void)shown(false); }

 // The scope that the popup shows for a game and that a change starts from (CvGame::getGameLabelScopeShown). A game
 // with a scope on record shows that one, whatever the XML says by then: set up under each scope of the XML, and with
 // each typed scope while the XML says another.
 { const char* const xmls[]={"SEASON","SERIES","ALL"};
   for(int x=0;x<3;x++)
   { defineText("SQL_ARCHIVE_SEED_SCOPE",xmls[x]);(void)seededGame(260+x);(void)shown(false);
     assert(g_game.getGameLabelScope(3)==x&&g_game.getGameLabelScopeShown()==x);
     for(int now=0;now<3;now++) { defineText("SQL_ARCHIVE_SEED_SCOPE",xmls[now]);assert(g_game.getGameLabelScopeShown()==x&&untouched()=="SAME;;"); }
     undefine("SQL_ARCHIVE_SEED_SCOPE");assert(g_game.getGameLabelScopeShown()==x);
     defineText("SQL_ARCHIVE_SEED_SCOPE",xmls[(x+1)%3]);Labels::reset();Labels::apply(L"",L"",L"",x,NULL,NULL,NULL);
     assert(has(labelGame(263+x),(std::string("labels: typed, 0|0|0 bytes, scope ")+xmls[x]+"|").c_str()));(void)shown(false);
     assert(g_game.getGameLabelScope(3)==x&&g_game.getGameLabelScopeShown()==x&&untouched()=="SAME;;");Labels::reset(); }
   // A game without a scope on record shows the scope of the XML, as the XML says it at that moment, which is what
   // keepGameLabels hands on for it. A history that was refused: set up under each scope of the XML ...
   for(int x=0;x<3;x++)
   { writeFile(ARCHIVE,std::string(3000,'x'));defineText("SQL_ARCHIVE_SEED_SCOPE",xmls[x]);
     assert(seededGame(266+x)=="seed: left out: not SQLite|game registered");(void)shown(true);
     assert(g_game.getLoopHistoryState()=="REFUSED"&&g_game.getGameLabelScope(3)==-1&&g_game.m_kLoopHistory.kCounts.iScope==x);
     for(int now=0;now<3;now++)
     { defineText("SQL_ARCHIVE_SEED_SCOPE",xmls[now]);Frozen refused;
       assert(g_game.getGameLabelScopeShown()==now&&untouched()=="SAME;;"&&refused.still()&&handedOn()=="|||"+num(now)); }
     // ... and with each typed scope: the request had the typed one, the game has none on record, and it shows the XML's.
     for(int typed=0;typed<3;typed++)
     { defineText("SQL_ARCHIVE_SEED_SCOPE",xmls[x]);Labels::reset();Labels::apply(L"",L"",L"",typed,NULL,NULL,NULL);
       assert(has(labelGame(269),"|seed: left out: not SQLite|game registered"));(void)shown(true);
       assert(g_game.getLoopHistoryState()=="REFUSED"&&g_game.m_kLoopHistory.kCounts.iScope==typed&&g_game.getGameLabelScope(3)==-1);
       assert(g_game.getGameLabelScopeShown()==x&&untouched()=="SAME;;"&&handedOn()=="|||"+num(x));Labels::reset(); } }
   writeFile(ARCHIVE,archive);
   // A game that never asked for a seed (its state is empty: a database before its game is registered, as a savegame
   // from before the seed has it), a game without a database, and a single-player game that goes on as a game of a
   // kind that has none, whatever its history holds: the scope of the XML, too.
   for(int x=0;x<3;x++)
   { defineText("SQL_ARCHIVE_SEED_SCOPE",xmls[x]);
     labelDatabase(270);assert(g_game.getLoopHistoryState().empty()&&g_game.getGameLabelScope(3)==-1&&g_game.getGameLabelScopeShown()==x&&g_game.getGameLabelScopeTyped(L"")==x);
     assert(DB.uninit()&&g_game.getGameLabelScopeShown()==x);
     defineText("SQL_ARCHIVE_SEED_SCOPE",xmls[(x+2)%3]);(void)seededGame(271);(void)shown(false);assert(g_game.getGameLabelScopeShown()==(x+2)%3);
     defineText("SQL_ARCHIVE_SEED_SCOPE",xmls[x]);gameType(GAME_HOTSEAT_NEW);assert(g_game.getGameLabelScope(3)==-1&&g_game.getGameLabelScopeShown()==x);gameType(GAME_SP_NEW);
     assert(g_game.getGameLabelScopeShown()==(x+2)%3); }
   // (a missing entry, a number and a text that is none of the three words: the XML's scope is that of a season)
   labelDatabase(272);undefine("SQL_ARCHIVE_SEED_SCOPE");assert(g_game.getGameLabelScopeShown()==Seed::SCOPE_SEASON);
   defineInt("SQL_ARCHIVE_SEED_SCOPE",2);assert(g_game.getGameLabelScopeShown()==Seed::SCOPE_SEASON);
   defineText("SQL_ARCHIVE_SEED_SCOPE","all");assert(g_game.getGameLabelScopeShown()==Seed::SCOPE_SEASON);undefine("SQL_ARCHIVE_SEED_SCOPE");

   // The scope that a word names which was typed into the popup's box of the scope (CvGame::getGameLabelScopeTyped):
   // each of the three words of the XML, in capital, small and mixed letters and with blanks around it, names its
   // scope; no box, an empty box, a number and any other text name none, and the answer is the scope that the game
   // shows. Under each scope on record, and for a game without one under each scope of the XML.
   for(int x=0;x<3;x++)
   { defineText("SQL_ARCHIVE_SEED_SCOPE",xmls[x]);(void)seededGame(273+x);(void)shown(false);undefine("SQL_ARCHIVE_SEED_SCOPE");Frozen asking;int named[4]={0,0,0,0};
     for(size_t w=0;w<sizeof(SCOPE_WORDS)/sizeof(SCOPE_WORDS[0]);w++)
     { ScopeWord const& word=SCOPE_WORDS[w];int const got=g_game.getGameLabelScopeTyped(word.typed);named[word.scope+1]++;
       if(got!=(word.scope<0?x:word.scope)) { std::wcerr<<L"typed: "<<word.typed<<L"\n";std::cerr<<"got "<<got<<" under "<<x<<"\n";assert(false); } }
     assert(named[0]>=8&&named[1]>=4&&named[2]>=4&&named[3]>=4&&g_game.getGameLabelScopeTyped(NULL)==x);
     // (the text is taken as the store takes a box: the blanks in front go before the cut at 127 characters and those at
     // the end after it, and what stands beyond the cut is not read)
     assert(g_game.getGameLabelScopeTyped((std::wstring(200,L' ')+L"all").c_str())==Seed::SCOPE_ALL&&g_game.getGameLabelScopeTyped((L"Series"+std::wstring(200,L' ')).c_str())==Seed::SCOPE_SERIES);
     assert(g_game.getGameLabelScopeTyped((L"SEASON"+std::wstring(121,L' ')+L"S").c_str())==Seed::SCOPE_SEASON&&g_game.getGameLabelScopeTyped((L"SEASON"+std::wstring(120,L' ')+L"S").c_str())==x);
     assert(g_game.getGameLabelScopeTyped(std::wstring(300,L'A').c_str())==x&&asking.still()&&silent()); }
   writeFile(ARCHIVE,std::string(3000,'x'));(void)seededGame(276);(void)shown(true);assert(g_game.getGameLabelScope(3)==-1);
   for(int now=0;now<3;now++)
   { defineText("SQL_ARCHIVE_SEED_SCOPE",xmls[now]);
     assert(g_game.getGameLabelScopeTyped(L"")==now&&g_game.getGameLabelScopeTyped(L"7")==now&&g_game.getGameLabelScopeTyped(NULL)==now&&g_game.getGameLabelScopeTyped(L"other")==now);
     // (the XML's scope, and not the one that waits with typed labels for the next new game)
     Labels::reset();Labels::apply(L"",L"",L"",(now+1)%3,NULL,NULL,NULL);
     assert(g_game.getGameLabelScope(1)==(now+1)%3&&g_game.getGameLabelScopeShown()==now&&g_game.getGameLabelScopeTyped(L"")==now);Labels::reset();
     assert(g_game.getGameLabelScopeTyped(L"season")==Seed::SCOPE_SEASON&&g_game.getGameLabelScopeTyped(L" Series ")==Seed::SCOPE_SERIES&&g_game.getGameLabelScopeTyped(L"ALL")==Seed::SCOPE_ALL); }
   undefine("SQL_ARCHIVE_SEED_SCOPE");writeFile(ARCHIVE,archive);
   // Neither function asks the game's database for anything, on whichever thread it is called (the popup's OK calls the
   // second before the change has looked at the thread), and neither writes a line. The watch does see a question to
   // the record: the gate asks the settings row.
   { (void)seededGame(277);(void)shown(false);Frozen quiet;Asked asked;
     for(unsigned long thread=1;thread<=2;thread++)
     { g_ulTestThread=thread;
       for(size_t w=0;w<sizeof(SCOPE_WORDS)/sizeof(SCOPE_WORDS[0]);w++) (void)g_game.getGameLabelScopeTyped(SCOPE_WORDS[w].typed);
       assert(g_game.getGameLabelScopeShown()==Seed::SCOPE_SEASON&&g_game.getGameLabelScopeTyped(NULL)==Seed::SCOPE_SEASON); }
     g_ulTestThread=1;assert(asked.take().empty()&&quiet.still());
     assert(g_game.canRelabelGame()&&has(asked.take(),"GameSettings;")); } }

 // The case of the review of round 2. The XML says SERIES (then ALL), and the archive file is not a database when the
 // game is set up: its seed is refused, and it has no scope on record. The popup shows the XML's scope for it, so
 // closed with OK and nothing touched it is "the same", while the file is as it was and once it can be read. Then the
 // Match alone is changed, with the scope as the popup shows it: the seed is asked for with the XML's scope, which the
 // line names - not with the scope of a season, which the game was never asked with - and Regenerate Map hands on
 // that scope. The game is then, row for row and with its history, the game that a registration with that Match
 // under the same XML sets up while the file can be read.
 { const char* const xmls[]={"SERIES","ALL"};
   std::string const seeds[]={"seed: 1 games, 4 leaders, 4 pairs (2 seen, 2 in the victory history, 1 under other labels, scope SERIES)",EVERY};
   for(int k=0;k<2;k++)
   { int const scope=(k==0?Seed::SCOPE_SERIES:Seed::SCOPE_ALL);
     defineText("SQL_ARCHIVE_SEED_SCOPE",xmls[k]);writeFile(ARCHIVE,std::string(3000,'x'));
     assert(seededGame(280+k)=="seed: left out: not SQLite|game registered");(void)shown(true);
     assert(g_game.getLoopHistoryState()=="REFUSED"&&g_game.getGameLabelScope(3)==-1&&g_game.getGameLabelScopeShown()==scope&&g_game.canRelabelGame()&&handedOn()=="|||"+num(scope));
     { Frozen refused;assert(untouched()=="SAME;;"&&refused.still());writeFile(ARCHIVE,archive);
       assert(untouched()=="SAME;;"&&relabel(NULL,NULL,NULL,scope)=="SAME;;"&&relabel(L"",L"NONE",L" ",scope)=="SAME;;"&&refused.still()); }
     int const before=DB.getNumCommandsExecuted(),shows=g_game.getGameLabelScopeShown();
     assert(reads(relabel(L"",L"",L"Final",g_game.getGameLabelScopeTyped(SCOPE_BOX[shows])),std::string("DONE;labels changed: 0|0|5 bytes, scope ")+xmls[k]+"|"+seeds[k]+"|labels changed;refresh SEEDED:4|trace relabel SEEDED:4"));
     (void)shown(false);
     assert(DB.getNumCommandsExecuted()==before+1&&text(MATCH)=="Final"&&text(LABELS)=="-|-|1"&&g_game.getGameLabelScope(3)==scope&&g_game.getGameLabelScopeShown()==scope);
     assert(scopeText()==(k==0?"SERIES:1":"ALL:0")&&untouched()=="SAME;;"&&handedOn()=="||Final|"+num(scope));
     std::string const rows=everything(raw()),history=Frozen::historyNow();
     defineText("SQL_ARCHIVE_MATCH","Final");assert(reads(seededGame(280+k),seeds[k]+"|game registered"));(void)shown(false);undefine("SQL_ARCHIVE_MATCH");
     assert(everything(raw())==rows&&Frozen::historyNow()==history&&handedOn()=="||Final|"+num(scope));
     // (the scope alone, for such a game: what differs from the XML's scope is a change, and the XML's is none)
     writeFile(ARCHIVE,std::string(3000,'x'));assert(seededGame(282+k)=="seed: left out: not SQLite|game registered");(void)shown(true);writeFile(ARCHIVE,archive);
     assert(relabel(NULL,NULL,NULL,scope)=="SAME;;"&&relabel(NULL,NULL,NULL,Seed::SCOPE_SEASON).find("DONE;labels changed: 0|0|0 bytes, scope SEASON|"+NO_LABELS)==0&&g_game.getGameLabelScopeShown()==Seed::SCOPE_SEASON);
     (void)shown(false); }
   undefine("SQL_ARCHIVE_SEED_SCOPE");
   // A typed scope is not on record for such a game either: the scope of a change of its Match alone is the XML's
   // (here that of a season), as it is what Regenerate Map would hand on.
   writeFile(ARCHIVE,std::string(3000,'x'));Labels::reset();Labels::apply(L"League",L"Season 1",L"",Seed::SCOPE_ALL,NULL,NULL,NULL);
   assert(has(labelGame(284),"labels: typed, 6|8|0 bytes, scope ALL|seed: left out: not SQLite|game registered"));(void)shown(true);Labels::reset();writeFile(ARCHIVE,archive);
   assert(g_game.getGameLabelScopeShown()==Seed::SCOPE_SEASON&&handedOn()=="League|Season 1||0"&&untouched()=="SAME;;");
   assert(reads(relabel(NULL,NULL,L"Final",g_game.getGameLabelScopeShown()),"DONE;labels changed: 6|8|5 bytes, scope SEASON|"+SEASON_1+"|labels changed;refresh SEEDED:2|trace relabel SEEDED:2"));(void)shown(false);
   assert(handedOn()=="League|Season 1|Final|0"); }

 // A recorded label that is the word NONE, in each of the three labels in turn. No command of the DLL writes that
 // word (the commands of the labels store no label for it): only a row that another program has changed can hold it.
 // The popup shows the word, and a change takes a box that says NONE as no label: the record is compared as no label
 // too, so the popup closed with OK and nothing touched is "the same" and nothing happens - no command, no line, and
 // nobody looks for the archive file - while the labels can still be changed, once they are fixed, and in the game
 // that is loaded from a savegame with such a row (where the popup would otherwise write its line "labels NOT
 // changed" at every OK).
 { const char* const columns[]={"szSeries","szSeason","szMatch"};const char* const shows[]={"NONE|||0","|NONE||0","||NONE|0"};
   for(int k=0;k<3;k++)
   { std::string const column=columns[k],held="SELECT "+column+" FROM GameSettings;",edit="UPDATE GameSettings SET "+column+" = 'NONE';";
     (void)seededGame(290+k);(void)shown(false);assert(DB.exec(edit.c_str()));
     assert(text(held.c_str())=="NONE"&&answered(3)==shows[k]&&g_game.canRelabelGame());
     { writeFile(ARCHIVE,std::string(3000,'x'));Frozen foreign;
       assert(reads(untouched(),"SAME;;")&&relabel(NULL,NULL,NULL,Seed::SCOPE_SEASON)=="SAME;;"&&relabel(L"",L"",L"",Seed::SCOPE_SEASON)=="SAME;;");
       assert(relabel(L"NONE",L" NONE ",L"NONE",Seed::SCOPE_SEASON)=="SAME;;"&&foreign.still()&&silent());
       g_game.m_iElapsedGameTurns=1;assert(fixed());g_game.m_iElapsedGameTurns=0;
       assert(g_game.canRelabelGame()&&text(held.c_str())=="NONE");writeFile(ARCHIVE,archive); }
     { Bytes const save=historySection();restoreHistory(save);g_game.completeDatabase();(void)shown(false);
       assert(DB.getLoadedVersion()==SQL_SCHEMA_VERSION&&text(held.c_str())=="NONE"&&answered(3)==shows[k]&&fixed()); }
     // While the labels can be changed, a change of another label is that change and no other: its command is the only
     // one. The word stays where the command does not write (the Match's command leaves the two labels alone, and
     // the labels' command the Match), and goes where it does: the labels' command stores both labels anew, and the
     // word as no label.
     (void)seededGame(290+k);(void)shown(false);assert(DB.exec(edit.c_str()));int const before=DB.getNumCommandsExecuted();
     if(k<2)
     { assert(relabel(NULL,NULL,L"Final",Seed::SCOPE_SEASON).find("DONE;labels changed: 0|0|5 bytes, scope SEASON|"+NO_LABELS)==0);(void)shown(false);
       assert(DB.getNumCommandsExecuted()==before+1&&text(held.c_str())=="NONE"&&text(MATCH)=="Final"&&untouched()=="SAME;;");
       assert(relabel(k==0?NULL:L"League",k==0?L"Season 1":NULL,NULL,Seed::SCOPE_SEASON).find("DONE;")==0);(void)shown(false);
       assert(DB.getNumCommandsExecuted()==before+2&&text(LABELS)==(k==0?"-|Season 1|1":"League|-|1")); }
     else
     { assert(relabel(L"League",NULL,NULL,Seed::SCOPE_SEASON).find("DONE;labels changed: 6|0|0 bytes, scope SEASON|")==0);(void)shown(false);
       assert(DB.getNumCommandsExecuted()==before+1&&text(MATCH)=="NONE"&&text(LABELS)=="League|-|1"&&untouched()=="SAME;;"); } } }

 // Another thread than the one that opened the database. On which thread the OK of the popup arrives is not known, and
 // SQLite is built without mutexes: the change is refused before anything is asked of the game's connection, with a
 // line of its own as a problem. No command has run, and the image, the counter, the digest and the history are what
 // they were; nobody looks for the archive file; and the only statements that the game's connection has prepared are
 // those that every line of the log makes which is a problem for the screen (the line counts the rows of three
 // tables, and what the screen is to say of the game is read with it: the settings row is not read). With the seed
 // on, and with the seed switched off in the XML, where nothing else would have looked at the thread (the reader of
 // the seed does, and it is not asked then).
 { (void)seededGame(300);(void)shown(false);assert(relabel(L"League",L"Season 1",L"Final",Seed::SCOPE_SERIES).find("DONE;")==0);(void)shown(false);
   const char* const THREAD="REFUSED;labels NOT changed: not the database's thread;";
   std::wstring const a=wide(g_game.getGameLabel(0,3).c_str()),b=wide(g_game.getGameLabel(1,3).c_str()),c=wide(g_game.getGameLabel(2,3).c_str());
   for(int off=0;off<2;off++)
   { if(off==1) defineInt("SQL_ARCHIVE_SEED_GAMES",0);
     Asked asked;DB.logState("a line of the test",CvDatabaseManager::STATUS_PROBLEM);std::string const line=asked.take();
     assert(!line.empty()&&has(line,"Game;")&&!has(line,"GameSettings")&&has(shown(true),"SQLite: a line of the test. Database on: schema ")&&asked.take().empty());
     const wchar_t* const changes[5][3]={{L"Cup",NULL,NULL},{NULL,L"Season 2",NULL},{NULL,NULL,L"Semi"},{NULL,NULL,NULL},{L"",L"",L""}};
     for(int change=0;change<5;change++)
     { int const scope=(change==3?Seed::SCOPE_ALL:Seed::SCOPE_SERIES);Frozen old;
       g_ulTestThread=2;std::string const said=relabel(changes[change][0],changes[change][1],changes[change][2],scope);g_ulTestThread=1;
       assert(reads(said,THREAD)&&old.still(1,0)&&reads(asked.take(),line)&&has(lastLog(),": thread 2 (database opened by 1), "));
       assert(has(shown(true),"SQLite: labels NOT changed: not the database's thread. Database on: schema ")&&asked.take().empty()); }
     // The popup closed with OK and nothing touched, on that thread: refused with the same line. Whether anything
     // differs is in the record, and the record is not asked there. (The boxes are what the popup was given when it
     // was opened, on the database's thread; the scope of its fourth box is asked on the thread of the OK.)
     { Frozen old;g_ulTestThread=2;int const scope=g_game.getGameLabelScopeTyped(SCOPE_BOX[g_game.getGameLabelScopeShown()]);
       std::string const said=relabel(a.c_str(),b.c_str(),c.c_str(),scope);g_ulTestThread=1;
       assert(scope==Seed::SCOPE_SERIES&&reads(said,THREAD)&&old.still(1,0)&&reads(asked.take(),line));(void)shown(true);
       g_ulTestThread=2;std::string const none=relabel(NULL,NULL,NULL,scope);g_ulTestThread=1;
       assert(reads(none,THREAD)&&old.still(2,0)&&reads(asked.take(),line));(void)shown(true); }
     // On the database's thread the same popup is "the same" without a word, and the change is done.
     { Frozen old;assert(untouched()=="SAME;;"&&old.still()&&has(asked.take(),"GameSettings;")); }
     assert(answered(3)=="League|Season 1|Final|1"&&text(LABELS)=="League|Season 1|1"&&text(MATCH)=="Final"&&g_game.canRelabelGame()); }
   assert(reads(relabel(NULL,NULL,L"Semi",Seed::SCOPE_SERIES),"DONE;labels changed: 6|8|4 bytes, scope SERIES|seed: off|labels changed;refresh OFF:0|trace relabel OFF:0"));(void)shown(false);
   undefine("SQL_ARCHIVE_SEED_GAMES");
   // A database without the settings row: the thread is asked first, so the answer on another thread is the refusal
   // (on the database's own: no labels on record, without a word). Without a database there is nothing to ask and
   // nothing to say, on any thread.
   { labelDatabase(301);assert(!g_game.hasGameLabels());Frozen none;g_ulTestThread=2;std::string const said=relabel(L"Cup",NULL,NULL,Seed::SCOPE_ALL);g_ulTestThread=1;
     assert(reads(said,THREAD)&&none.still(1,0));(void)shown(true);assert(relabel(L"Cup",NULL,NULL,Seed::SCOPE_ALL)=="CLOSED;;"&&none.still(1,0));
     assert(DB.uninit());Frozen gone;g_ulTestThread=2;std::string const nothing=relabel(L"Cup",NULL,NULL,Seed::SCOPE_ALL);g_ulTestThread=1;assert(nothing=="CLOSED;;"&&gone.still()); } }

 // Another program holds the archive file for itself. A game that is set up then gets no seed and says so, as before;
 // a change of its labels is refused with the reader's reason and SQLite's code, and changes nothing; closed with OK
 // and nothing touched, the popup does not look for the file. Once the other lets go, the change is done.
 { sqlite3* other=NULL;int rc=sqlite3_open_v2(ARCHIVE,&other,SQLITE_OPEN_READWRITE,NULL);assert(rc==SQLITE_OK);rc=sqlite3_exec(other,"BEGIN EXCLUSIVE;",NULL,NULL,NULL);assert(rc==SQLITE_OK);
   assert(reads(seededGame(305),"seed: left out: file busy|game registered")&&has(gDLL->m_log[gDLL->m_log.size()-2],", SQLite error 5\n"));
   assert(has(shown(true),"SQLite: seed: left out: file busy. Database on: schema ")&&g_game.getLoopHistoryState()=="REFUSED"&&g_game.canRelabelGame());
   { Frozen busy;assert(untouched()=="SAME;;"&&busy.still());
     assert(reads(relabel(L"League",L"Season 1",NULL,Seed::SCOPE_SEASON),"REFUSED;labels NOT changed: seed left out: file busy;")&&busy.still(1,1)&&has(lastLog(),", SQLite error 5\n"));
     assert(has(shown(true),"SQLite: labels NOT changed: seed left out: file busy. Database on: schema ")); }
   rc=sqlite3_exec(other,"ROLLBACK;",NULL,NULL,NULL);assert(rc==SQLITE_OK);rc=sqlite3_close(other);assert(rc==SQLITE_OK);(void)rc;
   assert(reads(relabel(L"League",L"Season 1",NULL,Seed::SCOPE_SEASON),"DONE;labels changed: 6|8|0 bytes, scope SEASON|"+SEASON_1+"|labels changed;refresh SEEDED:2|trace relabel SEEDED:2")&&bytesOf(ARCHIVE)==archive);
   (void)shown(false); }

 // A game that was relabelled and then ends is archived as the game that it is by then: with its new labels, its new
 // Match and the bUWAI of its setup (the game's option has changed since). The next new game with those labels
 // counts it in its seed, and counts no game of the file as changed since it was archived: the record hash of the
 // cross-save file, which bUWAI is under, was made of what the row holds.
 { undefine("SQL_ARCHIVE_WRITE");assert(reads(seededGame(310),NO_LABELS+"|game registered"));(void)shown(false);getUWAI().m_bEnabled=false;
   assert(reads(relabel(L"Cup",L"Spring",L"Final",Seed::SCOPE_SEASON),"DONE;labels changed: 3|6|5 bytes, scope SEASON|"+NOBODYS+"|labels changed;refresh SEEDED:0|trace relabel SEEDED:0"));(void)shown(false);
   assert(text(LABELS)=="Cup|Spring|1"&&text(MATCH)=="Final");
   g_game.m_iTurn=60;declare(1,4);Facts const won={ true,"VICTORY_CONQUEST",1,1,false,false,false,"" };g_game.m_iTurn=130;finishGame(won);
   assert(has(lastLog(),"; archived (game 3 of the file, record hash "));while(DB.isStatusPending()) g_game.showDatabaseStatus();
   { sqlite3* file=NULL;int rc=sqlite3_open_v2(ARCHIVE,&file,SQLITE_OPEN_READONLY,NULL);assert(rc==SQLITE_OK);
     assert(textAt(file,"SELECT ifnull(szSeries, '-') || '|' || ifnull(szSeason, '-') || '|' || ifnull(szMatch, '-') || '|' || bUWAI FROM Game ORDER BY iArchiveID;")=="-|-|-|1;League|Season 1|-|1;Cup|Spring|Final|1");
     rc=sqlite3_close(file);assert(rc==SQLITE_OK);(void)rc; }
   defineText("SQL_ARCHIVE_SERIES","Cup");defineText("SQL_ARCHIVE_SEASON","Spring");
   assert(reads(seededGame(311),"seed: 1 games, 4 leaders, 2 pairs (3 seen, 3 in the victory history, 2 under other labels)|game registered"));(void)shown(false);
   assert(g_game.getLoopHistory().kCounts.iGamesChanged==0&&g_game.getLoopHistory().kCounts.iGamesUsed==1&&rememberedWars(true)=="LEADER_B>LEADER_E:1");
   defaultSettings();defineInt("SQL_ARCHIVE_WRITE",0);writeFile(ARCHIVE,archive); }

 // A command that fails although everything it needs is there costs the game its database, as everywhere: the labels'
 // command, and the Match's after the labels have been written. The history is the old one.
 { const char* const triggers[]={"CREATE TRIGGER NoLabels BEFORE UPDATE OF bUWAI ON GameSettings BEGIN SELECT RAISE(ABORT, 'refused'); END;",
     "CREATE TRIGGER NoMatch BEFORE UPDATE OF szMatch ON GameSettings BEGIN SELECT RAISE(ABORT, 'refused'); END;"};
   for(int k=0;k<2;k++)
   { (void)seededGame(218+k);(void)shown(false);assert(DB.exec(triggers[k]));std::string const history=Frozen::historyNow();int const asserts=g_iFailedAsserts;
     assert(reads(relabel(L"League",L"Season 1",L"Final",Seed::SCOPE_SEASON),"REFUSED;given up: the game's labels could not be written;"));
     assert(g_iFailedAsserts==asserts+1&&!DB.isValid()&&DB.m_sqlite==NULL&&Frozen::historyNow()==history&&!g_game.hasGameLabels()&&!g_game.canRelabelGame());
     assert(has(shown(true),"SQLite: given up: the game's labels could not be written. Database out of use now (game type 0).| SQLite error 1811 (constraint failed)."));
     // (the game has no labels on record any more, and says nothing when it is asked again)
     { Frozen gone;assert(relabel(L"Cup",NULL,NULL,Seed::SCOPE_ALL)=="CLOSED;;"&&gone.still()); }
     // (a change that does not need the command that would fail is done: the Match alone, the labels alone)
     (void)seededGame(218+k);(void)shown(false);assert(DB.exec(triggers[k]));
     if(k==0) assert(relabel(NULL,NULL,L"Final",Seed::SCOPE_SEASON).find("DONE;")==0&&text(MATCH)=="Final");
     else assert(relabel(L"League",L"Season 1",NULL,Seed::SCOPE_SEASON).find("DONE;")==0&&text(LABELS)=="League|Season 1|1");
     (void)shown(false); } }

 // The gate. The labels of a game can be changed while the game is recording, was not loaded, has its settings row
 // with its bUWAI, no turn has ended, AI Auto Play is off, the active player is there, alive, human and has its turn,
 // and no two teams have met. Each of these alone closes it.
 { (void)seededGame(230);(void)shown(false);assert(relabel(L"League",L"Season 1",L"Final",Seed::SCOPE_SERIES).find("DONE;")==0);(void)shown(false);
   assert(g_game.hasGameLabels()&&g_game.canRelabelGame());
   // (a turn has ended; Auto Play; the game is being set up, has ended, is played on after its ending)
   g_game.m_iElapsedGameTurns=1;assert(fixed());g_game.m_iElapsedGameTurns=-1;assert(fixed());g_game.m_iElapsedGameTurns=0;assert(g_game.canRelabelGame());
   g_game.m_iAIAutoPlay=1;assert(fixed());g_game.m_iAIAutoPlay=-1;assert(fixed());g_game.m_iAIAutoPlay=0;assert(g_game.canRelabelGame());
   g_game.m_bFinalInitialized=false;assert(fixed());g_game.m_bFinalInitialized=true;
   g_game.m_eGameState=GAMESTATE_OVER;assert(fixed());g_game.m_eGameState=GAMESTATE_EXTENDED;assert(fixed());g_game.m_eGameState=GAMESTATE_ON;assert(g_game.canRelabelGame());
   // (the active player: none, an AI, a person's own civ under Auto Play, dead, between its turns)
   g_game.m_eActive=NO_PLAYER;assert(fixed());g_game.m_eActive=P(1);assert(fixed());g_game.m_eActive=P(0);assert(g_game.canRelabelGame());
   seat(0,false,true);assert(fixed());seat(0,false,false);assert(fixed());seat(0,true,false);assert(g_game.canRelabelGame());
   g_testPlayers[0].m_bAlive=false;assert(fixed());g_testPlayers[0].m_bAlive=true;
   g_testPlayers[0].m_bTurnActive=false;assert(fixed());g_testPlayers[0].m_bTurnActive=true;assert(g_game.canRelabelGame());
   // (another player's turn state is nobody's business)
   g_testPlayers[1].m_bTurnActive=false;assert(g_game.canRelabelGame());g_testPlayers[1].m_bTurnActive=true;
   // (two teams have met: any two below the barbarians' team, as the Esc menu's Regenerate Map entry looks at them.
   // A team "has met" itself in the game, and the barbarians have met whom they have met: neither fixes a label.)
   { const int pairs[][2]={{0,1},{3,4},{0,MAX_CIV_TEAMS-1},{MAX_CIV_TEAMS-2,MAX_CIV_TEAMS-1},{5,9}};
     for(size_t i=0;i<sizeof(pairs)/sizeof(pairs[0]);i++) { met(pairs[i][0],pairs[i][1],0);assert(fixed());teams(); }
     for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i].m_aiHasMetTurn[i]=0;
     met(0,BARBARIAN_TEAM,0);met(MAX_CIV_TEAMS-1,BARBARIAN_TEAM,3);assert(g_game.canRelabelGame());teams();assert(g_game.canRelabelGame()); }
   // (the settings row does not say whether UWAI was in charge: the command of the labels could not write it back)
   { assert(DB.exec("UPDATE GameSettings SET bUWAI = NULL;"));assert(fixed());
     assert(DB.exec("UPDATE GameSettings SET bUWAI = 0;"));assert(g_game.canRelabelGame()&&relabel(L"Cup",NULL,NULL,Seed::SCOPE_SERIES).find("DONE;")==0&&text(LABELS)=="Cup|Season 1|0");(void)shown(false); }
   // An ending on record, whatever the game's state says: a game that was won.
   { (void)seededGame(231);(void)shown(false);Facts const won={ true,"VICTORY_CONQUEST",4,1,false,false,false,"" };finishGame(won);while(DB.isStatusPending()) g_game.showDatabaseStatus();
     g_game.m_eGameState=GAMESTATE_ON;assert(game.isEnded()&&fixed()); }
   // A game that has its row and no settings row, and a database before the game is registered: no labels on record,
   // so the popup shows none, and a change is answered without a word.
   { labelDatabase(232);assert(!g_game.hasGameLabels()&&!g_game.canRelabelGame());Frozen none;
     assert(relabel(L"Cup",L"S",L"M",Seed::SCOPE_ALL)=="CLOSED;;"&&relabel(NULL,NULL,NULL,Seed::SCOPE_SEASON)=="CLOSED;;"&&none.still());
     assert(game.registerGame("0123456789abcdef","m",0)&&!g_game.hasGameLabels()&&!g_game.canRelabelGame()&&relabel(L"Cup",L"S",L"M",Seed::SCOPE_ALL)=="CLOSED;;"); }
   // A game of a kind that has no database (hotseat here), and a single-player game that has given its database up.
   { gameType(GAME_HOTSEAT_NEW);g_game.clearLoopHistory();bool const none=!DB.reset();assert(none&&!DB.isValid());(void)none;(void)shown(false);
     Frozen hotseat;assert(!g_game.hasGameLabels()&&!g_game.canRelabelGame()&&relabel(L"Cup",L"S",L"M",Seed::SCOPE_ALL)=="CLOSED;;"&&relabel(NULL,NULL,NULL,Seed::SCOPE_SEASON)=="CLOSED;;"&&hotseat.still());
     gameType(GAME_SP_NEW);(void)seededGame(233);(void)shown(false);assert(g_game.canRelabelGame()&&DB.uninit());
     Frozen gone;assert(!g_game.hasGameLabels()&&!g_game.canRelabelGame()&&relabel(L"Cup",L"S",L"M",Seed::SCOPE_ALL)=="CLOSED;;"&&gone.still()); } }

 // Saved and loaded. A game that was relabelled on its first turn has the new labels and the Match in its image and
 // the new history in its history section; loaded, it has them, whatever the archive file holds by then, and its
 // labels are fixed: a game that was loaded is never relabelled, on whichever turn it was saved.
 { (void)seededGame(240);(void)shown(false);assert(reads(relabel(L"League",L"Season 2",L"Final",Seed::SCOPE_SERIES),"DONE;labels changed: 6|8|5 bytes, scope SERIES|"+SERIES+"|labels changed;refresh SEEDED:2|trace relabel SEEDED:2"));(void)shown(false);
   std::string const rows=historyRows(),all=everything(raw());Bytes const image=imageOf(raw()),save=historySection();int const lookups=g_iPathLookups;
   noArchive();restoreHistory(save);g_game.completeDatabase();(void)shown(false);
   assert(DB.getLoadedVersion()==SQL_SCHEMA_VERSION&&imageOf(raw())==image&&everything(raw())==all&&historyRows()==rows&&scopeText()=="SERIES:1"&&answered(3)=="League|Season 2|Final|1"&&g_iPathLookups==lookups);
   assert(rememberedWars(true)=="LEADER_B>LEADER_E:1"&&fixed()&&g_iPathLookups==lookups&&!isFile(ARCHIVE));
   writeFile(ARCHIVE,archive);assert(fixed()&&g_iPathLookups==lookups);
   // (and saved again, it is the savegame that it was loaded from)
   assert(historySection()==save);(void)shown(false);
   // Regenerate Map in that game: the game that is registered in its place is a new game in a new database. It keeps
   // the labels, the Match and the scope (the new ones), and its labels can be changed again.
   assert(handedOn()=="League|Season 2|Final|1");
   assert(reads(regenerated(241),"labels: kept, 6|8|5 bytes, scope SERIES|"+SERIES+"|game registered"));(void)shown(false);
   assert(DB.getLoadedVersion()==0&&g_game.canRelabelGame()&&answered(3)=="League|Season 2|Final|1"&&store()=="-;-;-;2");
   assert(reads(relabel(NULL,L"Season 1",NULL,Seed::SCOPE_SEASON),"DONE;labels changed: 6|8|5 bytes, scope SEASON|"+SEASON_1+"|labels changed;refresh SEEDED:2|trace relabel SEEDED:2"));(void)shown(false);
   // Regenerated again, without a load: the values of the last change, once more.
   assert(handedOn()=="League|Season 1|Final|0"&&reads(regenerated(242),"labels: kept, 6|8|5 bytes, scope SEASON|"+SEASON_1+"|game registered"));(void)shown(false);
   assert(g_game.canRelabelGame()&&answered(3)=="League|Season 1|Final|0"&&text(LABELS)=="League|Season 1|1"&&text(MATCH)=="Final"&&scopeText()=="SEASON:1"); }

 // The store of typed labels has no part in a change. Labels that wait for the next new game keep waiting, what was
 // applied last and the last outcome stay, and the next new game takes what was typed, not what this game has got.
 { (void)seededGame(243);(void)shown(false);Labels::apply(L"Next",L"N",L"M",Seed::SCOPE_ALL,NULL,NULL,NULL);Labels::noteOutcome(Labels::OUTCOME_DISCARDED_NO_DATABASE);
   std::string const waiting=store();assert(waiting=="Next|N|M|2;Next|N|M|2;-;3");
   assert(relabel(L"League",L"Season 1",L"Final",Seed::SCOPE_SERIES).find("DONE;")==0&&store()==waiting&&answered(3)=="League|Season 1|Final|1"&&answered(1)=="Next|N|M|2");(void)shown(false);
   assert(reads(labelGame(244),"labels: typed, 4|1|1 bytes, scope ALL|"+EVERY+"|game registered")&&answered(3)=="Next|N|M|2"&&store()=="-;Next|N|M|2;-;1");(void)shown(false); }

 // The debug copy (SQL_DEBUG_EXPORT): written anew after a change that was done, with the new labels and the new
 // seed, and after no other answer.
 { defineInt("SQL_DEBUG_EXPORT",1);assert(reads(seededGame(245),NO_LABELS+"|game registered|debug copy written"));(void)shown(false);std::string const before=copied();
   assert(has(before,"GameSettings:")&&!has(before,"=League|")&&!has(before,"=Final|"));
   assert(reads(relabel(L"League",L"Season 1",L"Final",Seed::SCOPE_SEASON),"DONE;labels changed: 6|8|5 bytes, scope SEASON|"+SEASON_1+"|labels changed|debug copy written;refresh SEEDED:2|trace relabel SEEDED:2"));
   assert(has(shown(false),"SQLite: labels changed; seed: 1 games, 4 leaders, 2 pairs. Database on: schema "));
   { std::string const now=copied();assert(now==everything(raw())&&now!=before&&has(now,"=League|")&&has(now,"=Season 1|")&&has(now,"=Final|")); }
   { Frozen copy;assert(untouched()=="SAME;;"&&copy.still());
     g_game.m_iElapsedGameTurns=1;assert(fixed());g_game.m_iElapsedGameTurns=0;
     testDatabasePath="";assert(relabel(L"Cup",NULL,NULL,Seed::SCOPE_SEASON)=="REFUSED;labels NOT changed: seed left out: no path;");testDatabasePath=ARCHIVE;(void)shown(true);
     assert(copied()==everything(raw())); }
   undefine("SQL_DEBUG_EXPORT");noDebugCopy(); }

 teams();g_game.m_eGameState=GAMESTATE_ON;g_game.m_iStartTurn=0;g_game.m_iTurn=1;defaultSettings();noArchive();defineInt("SQL_ARCHIVE_WRITE",0);testDatabasePath=":memory:";Labels::reset();
 (void)DB.uninit();gDLL->m_log.clear();screen().clear();
 std::cout<<"the labels of a running game, changed in the game: nothing done for what is stored as the same; the Series, the Season, both, the Match (set, changed, taken away) and the scope alone, "
   "each with its commands, the row's own bUWAI, the seed of the new labels, the lines and the screen; a number that is no scope under another scope of the XML; "
   "a row with a byte that is no ASCII or with the word NONE, which an untouched popup leaves alone; the game that a registration with those labels sets up; no file, no game and no seed; "
   "a file that cannot be used or that another program holds, and a command that fails; the scope that the popup shows (on record, or the XML's for a refused or missing history) and the scope of a typed word; "
   "a game whose seed was refused under the XML's scope SERIES or ALL, which keeps that scope through a change of its Match; another thread, refused before any statement, with the seed on and off; "
   "each term of the gate, a loaded game, a game without labels on record or without a database; Regenerate Map after a change; a relabelled game that ends, in the archive file and in the next game's seed; "
   "the store of typed labels left alone; the debug copy: passed\n";
}
// XANA: 01-02-2027 Game labels changed in the running game (Claude)

// XANA: 01-01-2027 Game labels typed in the game (Claude)
// CvGame::traceSetup, cut out of CvGame.cpp likewise: the setup trace, one line for the log about a call that takes part
// in setting a game up, if SQL_DEBUG_SETUP_TRACE is 1. (The calls themselves are in CvInitCore.cpp, CvDLLButtonPopup.cpp
// and CvGameInterface.cpp, which no host test compiles, and in parts of CvGame.cpp that none compiles: the driver pins
// their text.)
// What a call of the trace has logged, without what follows the event in every line of the log; empty for no line.
// Whatever the switch says, the call changes nothing else: not the game's database or its counters, not what waits for
// the screen or is on it, not the store of typed labels; and no assertion fails. The debugger gets what the log gets.
// One thing a line does take with it, as every line of that log does: the SQLite error that the manager has noted for
// its next event (CvDatabaseManager::noteError). The line reports it, and it is no longer noted; without a line it stays.
static std::string traced(const char* call,int d1=0,int d2=0,int d3=0,int d4=0)
{ bool const valid=DB.isValid(),pending=DB.isStatusPending();Bytes const image=valid?imageOf(raw()):Bytes();int const commands=DB.getNumCommandsExecuted(),asserts=g_iFailedAsserts;
  unsigned const digest=DB.getCommandDigest();size_t const lines=gDLL->m_log.size(),messages=screen().size(),debug=debugOutput().size();std::string const labels=store();
  int const noted=DB.m_iNotedError;
  g_game.traceSetup(call,d1,d2,d3,d4);
  assert(DB.isValid()==valid&&(valid?imageOf(raw()):Bytes())==image&&DB.getNumCommandsExecuted()==commands&&DB.getCommandDigest()==digest&&g_iFailedAsserts==asserts);
  assert(DB.isStatusPending()==pending&&screen().size()==messages&&store()==labels&&gDLL->m_log.size()<=lines+1&&debugOutput().size()-debug==gDLL->m_log.size()-lines);
  if(gDLL->m_log.size()>lines) { assert(debugOutput().back()==lastLog()&&DB.m_iNotedError==0);assert(has(lastLog(),(", SQLite error "+num(noted)+"\n").c_str())); }
  else assert(DB.m_iNotedError==noted);
  return saidSince(lines); }
static void setupTrace()
{
 gameType(GAME_SP_NEW);defaultSettings();testDatabasePath=ARCHIVE;noArchive();
 const char* const SWITCH="SQL_DEBUG_SETUP_TRACE";undefine(SWITCH);
 std::string const STATE=", type 0, active 0, final 1";   // a single-player game that has been set up, with the player of slot 0 active
 (void)seededGame(120);(void)shown(false);
 // Off: no entry, 0, any number other than 1, and an entry that is a text (whatever the text). No line, and nothing else.
 assert(traced("CvGame::init",1).empty());
 { const int off[]={0,2,-1,3,10,11,INT_MAX,INT_MIN};
   for(size_t k=0;k<sizeof(off)/sizeof(off[0]);k++) { defineInt(SWITCH,off[k]);assert(traced("CvGame::init",1).empty()); }
   defineText(SWITCH,"1");assert(traced("CvGame::init",1).empty());defineText(SWITCH,"");assert(traced("CvGame::init",1).empty()); }
 // On: one line, which names the call, has the caller's four numbers in their order, then the game type of the init
 // core, the active player and whether the game is final-initialized. What follows is what every line of the log
 // says: the thread, the game type, the image of the game's database as it is now, its counters and its rows.
 defineInt(SWITCH,1);
 { assert(traced("CvInitCore::setOption",3,5,1,2)=="setup trace: CvInitCore::setOption 3 5 1 2"+STATE);
   Bytes const image=imageOf(raw());char rest[240];
   std::sprintf(rest,": thread 1 (database opened by 1), game type 0, image %d bytes, hash %08x, commands %d, digest %08x, rows Game|Participant|War 1|4|0, SQLite error 0\n",
     static_cast<int>(image.size()),fnv(image),DB.getNumCommandsExecuted(),DB.getCommandDigest());
   assert(lastLog()=="sqlite.log: setup trace: CvInitCore::setOption 3 5 1 2"+STATE+rest&&image.size()>1000);
   // Negative numbers, and numbers that the caller does not give: 0. (The function is const, as CvGame.h declares it.)
   assert(traced("CvGame::reset",-1,1)=="setup trace: CvGame::reset -1 1 0 0"+STATE&&traced("x",0,0,0,-7)=="setup trace: x 0 0 0 -7"+STATE);
   CvGame const& kGame=g_game;size_t const lines=gDLL->m_log.size();kGame.traceSetup("CvGame::setInitialItems");kGame.traceSetup("CvGame::doControl",51);
   assert(saidSince(lines)=="setup trace: CvGame::setInitialItems 0 0 0 0"+STATE+"|setup trace: CvGame::doControl 51 0 0 0"+STATE); }
 // The switch is asked on every call.
 defineInt(SWITCH,0);assert(traced("x").empty());defineInt(SWITCH,1);assert(traced("x")=="setup trace: x 0 0 0 0"+STATE);
 undefine(SWITCH);assert(traced("x").empty());defineInt(SWITCH,2);assert(traced("x").empty());defineInt(SWITCH,1);assert(traced("x")=="setup trace: x 0 0 0 0"+STATE);
 // Nobody is active (as before a game, and at the main menu), and the game is not final-initialized. Another player is active.
 { g_game.m_eActive=NO_PLAYER;g_game.m_bFinalInitialized=false;
   assert(traced("CvInitCore::setActivePlayer",0,3)=="setup trace: CvInitCore::setActivePlayer 0 3 0 0, type 0, active -1, final 0");
   g_game.m_eActive=P(7);assert(traced("x")=="setup trace: x 0 0 0 0, type 0, active 7, final 0");
   g_game.m_bFinalInitialized=true;assert(traced("x")=="setup trace: x 0 0 0 0, type 0, active 7, final 1");g_game.m_eActive=P(0); }
 // A line of the trace is for the log only: news that waits for the screen keeps waiting and is shown as it was, and a
 // line by itself leaves nothing for the screen.
 { (void)seededGame(121);assert(DB.isStatusPending());
   assert(traced("CvGame::setFinalInitialized",1)=="setup trace: CvGame::setFinalInitialized 1 0 0 0"+STATE&&DB.isStatusPending());
   assert(has(shown(false),"SQLite: game registered (labels: XML). Database on: schema ")&&silent());
   assert(traced("x")=="setup trace: x 0 0 0 0"+STATE&&silent()); }
 // An SQLite error that the manager has noted and that no event has reported yet: a line of the trace reports it, as
 // any line of that log would, and the event that follows says 0, in the log and on screen. (So with the trace on,
 // SQLite's error codes are to be read from sqlite.log.) With the trace off, the code waits for its event as ever.
 { DB.noteError(5);assert(traced("CvGame::init",1)=="setup trace: CvGame::init 1 0 0 0"+STATE&&has(lastLog(),", SQLite error 5\n"));
   DB.logState("an event after a line of the trace",CvDatabaseManager::STATUS_NEWS);assert(has(lastLog(),", SQLite error 0\n")&&!has(shown(false),"SQLite error"));
   defineInt(SWITCH,0);DB.noteError(5);assert(traced("CvGame::init",1).empty());
   DB.logState("an event without the trace",CvDatabaseManager::STATUS_NEWS);assert(has(lastLog(),", SQLite error 5\n")&&has(shown(false)," SQLite error 5 (database is locked)."));
   defineInt(SWITCH,1); }
 // Inside a transaction the image is not whole, and the line says 0 for it, as every such line of the log does.
 { SQLiteTransaction held;assert(held.isValid());bool const ok=DB.exec("UPDATE Game SET iStartTurn = iStartTurn + 1;");assert(ok);(void)ok;
   assert(traced("x")=="setup trace: x 0 0 0 0"+STATE&&has(lastLog(),", image 0 bytes, hash 00000000, ")&&has(lastLog(),", rows Game|Participant|War 1|4|0, "));held.rollback(); }
 // A database in which no game is registered yet, as between CvGame::init and the end of a setup.
 { newGame();assert(traced("CvGame::setInitialItems")=="setup trace: CvGame::setInitialItems 0 0 0 0"+STATE&&has(lastLog(),", rows Game|Participant|War 0|0|0, SQLite error 0\n"));(void)shown(false); }
 // The name of a call is text and no format; none at all is a question mark; and a long one is cut to 40 characters.
 // With the longest numbers that there are, the line is whole. (Its game type has one character here and can have 11:
 // 148 characters at most, which the driver computes from the format.)
 { assert(traced("%s%n%d 100%")=="setup trace: %s%n%d 100% 0 0 0 0"+STATE&&traced("")=="setup trace:  0 0 0 0"+STATE&&traced(NULL)=="setup trace: ? 0 0 0 0"+STATE);
   std::string const n40(40,'n'),LOW=" -2147483648";assert(INT_MIN==-2147483647-1&&num(INT_MIN)==LOW.substr(1));
   assert(traced(n40.c_str(),1)=="setup trace: "+n40+" 1 0 0 0"+STATE&&traced((n40+"X").c_str(),1)=="setup trace: "+n40+" 1 0 0 0"+STATE);
   assert(traced((std::string(39,'n')+"Y").c_str())=="setup trace: "+std::string(39,'n')+"Y 0 0 0 0"+STATE);
   g_game.m_eActive=TEST_PLAYER_MIN;std::string const line=traced(std::string(5000,'n').c_str(),INT_MIN,INT_MIN,INT_MIN,INT_MIN);
   assert(line=="setup trace: "+n40+LOW+LOW+LOW+LOW+", type 0, active"+LOW+", final 1"&&line.size()==138&&has(lastLog(),(line+": thread 1 (database opened by 1), game type 0, image ").c_str()));
   assert(traced("x",INT_MAX,INT_MAX,INT_MAX,INT_MAX)=="setup trace: x 2147483647 2147483647 2147483647 2147483647, type 0, active"+LOW+", final 1");g_game.m_eActive=P(0); }
 // Without a database the line is written all the same, with nothing to say about an image or rows. A game of another
 // kind has none, and neither has the main menu (no game type, nobody active); the game type is the init core's.
 { const GameType kinds[]={GAME_HOTSEAT_NEW,GAME_MP_NEW,GAME_PBEM_LOAD,GAME_REPLAY,GAME_NONE};
   for(size_t k=0;k<sizeof(kinds)/sizeof(kinds[0]);k++)
   { gameType(kinds[k]);assert(!DB.isValid());if(kinds[k]==GAME_NONE) { g_game.m_eActive=NO_PLAYER;g_game.m_bFinalInitialized=false; }
     std::string const type=num(kinds[k]);
     assert(traced("CvInitCore::setType",0,1)=="setup trace: CvInitCore::setType 0 1 0 0, type "+type+(kinds[k]==GAME_NONE?", active -1, final 0":", active 0, final 1"));
     assert(has(lastLog(),(", game type "+type+", image 0 bytes, hash 00000000, ").c_str())&&has(lastLog(),", rows Game|Participant|War -, SQLite error 0\n")); }
   g_game.m_eActive=P(0);g_game.m_bFinalInitialized=true;gameType(GAME_SP_NEW);assert(DB.isValid());
   // A single-player game that has given its database up, or never had one
   assert(DB.uninit());assert(traced("CvGame::reset",-1)=="setup trace: CvGame::reset -1 0 0 0"+STATE&&!DB.isValid());
   assert(has(lastLog(),", game type 0, image 0 bytes, hash 00000000, ")&&has(lastLog(),", rows Game|Participant|War -, SQLite error 0\n"));
   defineInt(SWITCH,0);assert(traced("CvGame::reset",-1).empty()); }
 undefine(SWITCH);g_game.m_iStartTurn=0;g_game.m_iTurn=1;noArchive();defineInt("SQL_ARCHIVE_WRITE",0);testDatabasePath=":memory:";Labels::reset();
 while(DB.isStatusPending()) g_game.showDatabaseStatus();   // (whatever the closing of the database has left for the screen)
 gDLL->m_log.clear();screen().clear();
 std::cout<<"the setup trace: off (no entry, 0, another number, a text), on (the exact line, the caller's numbers, the game type, the active player or none, final or not), "
   "asked on every call, for the log only, the noted SQLite error that a line reports, in a transaction, before a game is registered, a long name of a call and the longest numbers, "
   "without a database (another kind of game, the main menu, a database given up), and nothing else changed by any of it: passed\n";
}
// XANA: 01-01-2027 Game labels typed in the game (Claude)

int main(int argc,char** argv)
{
#ifdef TEST_UPGRADE
 (void)argc;(void)argv;
 #ifdef TEST_UPGRADE_FAILS
 { assert(!load(readFile("this.section")));assert(logged("refused: upgrade failed"));assert(DB.m_sqlite==NULL);
   { CvString e,d;bool problem=false;assert(DB.takeStatus(e,d,problem)&&problem&&d.find(" SQLite error ")!=std::string::npos); }   // XANA: 12-18-2026 (Claude)
   newGame();assert(text("PRAGMA user_version;")==ver());                   // a new game is fine
   std::cout<<"a step of the next version that fails on this DLL's save: no database, the savegame read on\n"; }
 #else
 upgrade();
 #endif
#else
 if(argc>2&&std::string(argv[2])=="future") { future();return 0; }
 int const count=argc>1?std::atoi(argv[1]):400;
 // XANA: 12-21-2026 (Claude) No archive file, except in the tests that are about it (endings, standings): a
 // game that ends elsewhere adds one line to the log, which says that nothing is written.
 defineInt("SQL_ARCHIVE_WRITE",0);
 records();gameSetup();saveAndLoad();badImages();statusOnScreen();wars();warEnds();endings();
 settings();names();personalities();controls();   // XANA: 12-21-2026 (Claude)
 fuzz(count);olderVersions();completions();   // XANA: 12-21-2026 (Claude) completions
 contacts();evaluations();eliminations();standings();   // XANA: 12-21-2026 (Claude)
 secondChances();   // XANA: 12-21-2026 (Claude)
 seedRowsTest();   // XANA: 12-23-2026 The seed in the game's database (Claude)
 seedAtSetup();   // XANA: 12-23-2026 The seed of a new game (Claude)
 debugCopy();   // XANA: 12-23-2026 The debug copy of the game's database (Claude)
 notRunning();   // XANA: 12-21-2026 (Claude)
 gameLabels();labelsAtSetup();matchUpgrades();labelsAtRegeneration();labelsForTheScreen();   // XANA: 01-01-2027 Game labels typed in the game (Claude)
 setupTrace();   // XANA: 01-01-2027 (Claude) the setup trace
 relabels();   // XANA: 01-02-2027 Game labels changed in the running game (Claude)
 writeThisVersion();
 std::cout<<"SQLite savegame tests passed; runtime "<<sqlite3_libversion()<<"\n";
#endif
 return 0;
}
'''
# A schema whose last statement is wrong: nothing may be installed, and the game has no database.
BROKEN=r'''
#include "CvGameCoreDLL.h"
#include "CvGame.h"
#define private public
#include "CvDatabaseManager.h"
#include "SQLiteConnection.h"
#undef private
#include "CvDatabaseFwd.h"
#include <cassert>
#include <iostream>
CvDatabaseManager g_database; TestGlobals GC; CvString testDatabasePath(":memory:"); unsigned long g_ulTestThread=1;
// XANA: 12-23-2026 (Claude) The archive's write asks the clock (CvDatabaseManager.cpp); nothing here archives a game
void GetSystemTimeAsFileTime(FILETIME* pTime) { pTime->dwLowDateTime=0; pTime->dwHighDateTime=0; }
int g_iPathLookups=0,g_iPathFolders=0;   // XANA: 12-21-2026 (Claude) (for the stand-in of getLocationForFile)

static CvGame g_game; CvGame& TestGlobals::getGame()const { return g_game; }
FakeDLL g_fakeDLL; FakeDLL* gDLL=&g_fakeDLL;
int g_iFailedAsserts=0;
int main()
{
 // No database, and the reason in the log.
 assert(!DB.init());assert(!DB.isValid());assert(DB.m_sqlite==NULL);assert(!DB.reset());
 assert(gDLL->m_log.size()==2&&gDLL->m_log[0].find("sqlite.log: no database: the schema could not be installed")==0);
 // XANA: 12-18-2026 (Claude) SQLite's own reason is kept (1: SQLITE_ERROR,
 // here a statement that is not SQL): in the log, and as a problem for the screen.
 assert(gDLL->m_log[0].find(", SQLite error 1\n")!=std::string::npos&&gDLL->m_log[1].find(", SQLite error 1\n")!=std::string::npos);
 { CvString s,d;bool problem=false;assert(DB.isStatusPending()&&DB.takeStatus(s,d,problem)&&problem&&!DB.isStatusPending());
   assert(s=="SQLite: no database: the schema could not be installed. No database (game type 0).");
   // (This binary is compiled with FASSERT_ENABLE, as the Debug DLL is.)
   assert(d.find(", assertions on. SQLite error 1 (SQL logic error). One thread (1).")!=std::string::npos);
   assert(!DB.takeStatus(s,d,problem)); }
 // A savegame loaded after that: the cause stays on the screen, not its
 // consequence. (The log gets both lines.)
 { assert(!DB.reset());FDataStreamBase none;none.Write(0);FDataStreamBase in(none.bytes());assert(!DB.loadImage(&in));
   assert(gDLL->m_log.back().find("sqlite.log: loaded without a database")==0);
   CvString s,d;bool problem=false;assert(DB.takeStatus(s,d,problem)&&problem);
   assert(s=="SQLite: no database: the schema could not be installed. No database (game type 0).");
   assert(d.find(" SQLite error 1 (SQL logic error).")!=std::string::npos); }
 // A savegame's image is then refused for that reason, and its section read to the end.
 { FDataStreamBase out;out.Write(1024);out.Write(0u);out.Write(0);out.Write(0u);out.Write(1024,std::string(1024,'\0').c_str());out.Write(0x5AFE600D);
   FDataStreamBase in(out.bytes());assert(!DB.loadImage(&in));int next=0;in.Read(&next);assert(next==0x5AFE600D&&in.left()==0);
   assert(gDLL->m_log.back().find("sqlite.log: refused: no database (it could not be created)")==0); }
 // The schema is installed all or nothing: on a connection of its own, the
 // statements before the broken one leave no table, and no version.
 { DB.m_sqlite=new SQLiteConnection(":memory:");assert(DB.m_sqlite->open());assert(DB.configureConnection());
   assert(!DB.writeSchemaToDatabase(0));int version=-1;assert(!DB.testSchemaVersion(version));assert(version==0);
   sqlite3_stmt* s=NULL;assert(sqlite3_prepare_v2(DB.m_sqlite->m_database,"SELECT count(*) FROM sqlite_schema;",-1,&s,NULL)==SQLITE_OK);
   assert(sqlite3_step(s)==SQLITE_ROW&&sqlite3_column_int(s,0)==0);sqlite3_finalize(s);assert(DB.uninit()); }
 std::cout<<"a schema that does not install: no database, nothing half installed\n";
 return 0;
}
'''
def literals(text):
 """The quoted pieces of C++ source text, comments removed."""
 text=re.sub(r'/\*.*?\*/','',text,flags=re.S);text=re.sub(r'//[^\n]*','',text)
 return re.findall(r'"((?:[^"\\]|\\.)*)"',text)
# XANA: 12-21-2026 A comment mark inside a quoted piece (Claude)
def quoted(text):
 """The quoted pieces of C++ source text as a compiler reads it: a comment mark inside a quoted piece begins no comment."""
 pieces=[];i=0
 while i<len(text):
  if text.startswith('//',i): i=text.find('\n',i);i=len(text) if i<0 else i
  elif text.startswith('/*',i): i=text.find('*/',i+2);i=len(text) if i<0 else i+2
  elif text[i] in '"\'':
   j=i+1
   while j<len(text) and text[j]!=text[i]: j+=2 if text[j]=='\\' else 1
   if text[i]=='"': pieces.append(text[i+1:j])
   i=j+1
  else: i+=1
 return pieces
# XANA: 12-21-2026 A comment mark inside a quoted piece (Claude)
# XANA: 01-01-2027 Game labels typed in the game (Claude)
def game_labels_tab_checks(API,CY_DECLS,cy_def):
 """The Game Labels tab of the Options screen: a new module (Assets/Python/Screens/CvGameLabelsScreen.py), a text file,
 and additions to two files of the stock screen. The game runs them with Python 2.4, and nothing here can: what is
 checked is their text, and the new module, which is written in what Python 2.4 and Python 3 have in common, is also
 run against stand-ins for the game, and so are the pieces that CvOptionsScreen.py has got."""
 import ast, io, sys, tokenize, types, xml.etree.ElementTree
 TAG='# XANA: 01-01-2027 Game labels typed in the game (Claude)\n'
 path=ROOT/'Assets/Python/Screens/CvGameLabelsScreen.py';raw=path.read_bytes()
 # Plain ASCII with Unix line endings, indented with tabs only, and Python 3 can read it.
 assert all(b in (9,10) or 32<=b<127 for b in raw) and raw.endswith(b'\n'),'CvGameLabelsScreen.py is plain ASCII with Unix line endings'
 source=raw.decode('ascii');tree=ast.parse(source)
 assert not re.search(r'(?m)^\t* ',source) and not re.search(r'(?m)[ \t]+$',source),'CvGameLabelsScreen.py is indented with tabs, and no line ends in a blank'
 assert source.split('\n')[1]==TAG.rstrip('\n'),'the tag of the new module'
 nodes=list(ast.walk(tree))
 # What Python 2.4 does not have, or reads differently from Python 3. (What only Python 2 has - a print statement,
 # backticks, "except X, e", "raise X, y", <>, 0777, 10L, ur'' - Python 3 has refused above.) First the constructs:
 # a conditional expression, with, a generator that is sent to, a set or a dictionary written as a comprehension,
 # everything that Python 3 added, and the division of whole numbers, whose result differs. (A starred name is
 # Python 3's in an assignment and old in a call: it is left out of both.)
 BANNED=[ast.IfExp,ast.With,ast.AsyncWith,ast.AsyncFor,ast.AsyncFunctionDef,ast.Await,ast.Yield,ast.YieldFrom,ast.Nonlocal,ast.DictComp,ast.SetComp,ast.Set,ast.Starred,
  ast.JoinedStr,ast.NamedExpr,ast.AnnAssign,ast.MatMult,ast.Div]+[getattr(ast,name) for name in ('Match','TryStar','TypeAlias') if hasattr(ast,name)]
 found=[type(n).__name__ for n in nodes if isinstance(n,tuple(BANNED))]
 # (a try with handlers and a finally in one; "except X as e"; a literal that is neither plain text nor a whole
 # number, a bytes literal among them; keyword-only and positional-only arguments and annotations; a relative
 # import; a class with keywords or a decorator)
 found+=['try/except/finally' for n in nodes if isinstance(n,ast.Try) and n.handlers and n.finalbody]
 found+=['except ... as' for n in nodes if isinstance(n,ast.ExceptHandler) and n.name]
 # (a handler that names what it catches: every handler of the module catches everything, so that no name of an
 # exception has to exist in both Pythons - BaseException is Python 2.5's; and "raise ... from")
 found+=['except with a type' for n in nodes if isinstance(n,ast.ExceptHandler) and n.type is not None]
 found+=['raise ... from' for n in nodes if isinstance(n,ast.Raise) and n.cause]
 found+=['the literal %r'%(n.value,) for n in nodes if isinstance(n,ast.Constant) and not (type(n.value) in (str,int,bool) or n.value is None)]
 found+=['arguments of Python 3' for n in nodes if isinstance(n,ast.FunctionDef) and (n.args.kwonlyargs or n.args.posonlyargs or n.returns or any(a.annotation for a in n.args.args))]
 found+=['relative import' for n in nodes if isinstance(n,ast.ImportFrom) and n.level]
 found+=['class with keywords or a decorator' for n in nodes if isinstance(n,ast.ClassDef) and (n.keywords or n.decorator_list)]
 # Then the names that only one of the two has (the first line: Python 2's, the second: what came after 2.4), and
 # those that mean something else in the other: what gives a list in one and not in the other, and every question
 # about the type of a text (Python 2's str is bytes).
 NAMES=set('unicode basestring long xrange raw_input unichr reduce cmp apply execfile file reload intern coerce buffer '
  'print exec any all next bytes bytearray memoryview format bin ascii BaseException GeneratorExit '
  'input map filter zip round isinstance type'.split())
 found+=[n.id for n in nodes if isinstance(n,ast.Name) and n.id in NAMES]
 found+=[n.attr for n in nodes if isinstance(n,ast.Attribute) and n.attr in set('has_key iteritems iterkeys itervalues keys values items format partition rpartition encode decode'.split())]
 # A number is a whole decimal number, and a quoted piece has no prefix (u, b, r, f)
 tokens=list(tokenize.generate_tokens(io.StringIO(source).readline))
 found+=[t.string for t in tokens if t.type==tokenize.NUMBER and not re.match(r'^(0|[1-9][0-9]*)$',t.string)]
 found+=[t.string[:20] for t in tokens if t.type==tokenize.STRING and t.string[0] not in '"\'']
 assert not found,'CvGameLabelsScreen.py uses what Python 2.4 and Python 3 do not have in common: %s'%found
 # The list above cannot know every name that one of the two Pythons lacks. So the other way round as well: a name
 # that the module reads and does not make itself (by an assignment, a def, a class, an argument or an import) is
 # one of the three classes of the game that it asks, or one of four builtins that Python 2.4 has as Python 3 has
 # them. Any other name - that of an exception that came later, or a slip of the pen - would only be missed in the
 # game, when its line is run, and in a handler that is when something has failed already.
 made=(set(n.id for n in nodes if isinstance(n,ast.Name) and not isinstance(n.ctx,ast.Load))|set(n.name for n in nodes if isinstance(n,(ast.FunctionDef,ast.ClassDef)))
  |set(a.arg for n in nodes if isinstance(n,ast.FunctionDef) for a in n.args.args)|set(a.asname or a.name for n in nodes if isinstance(n,ast.Import) for a in n.names))
 assert sorted(set(n.id for n in nodes if isinstance(n,ast.Name))-made)==['CyGame','CyInterface','CyTranslator','int','len','range','str'],'the names that CvGameLabelsScreen.py reads and does not make'
 # Importing it asks nothing of the game: outside of its functions the module calls nothing (a default value and a
 # decorator would be evaluated when the module is read: it has none), and it imports the game's own module and
 # CvUtil, as every screen does. Inside functions it imports two modules more, when something has failed. None of
 # the four is a file of BUG, and no name of BUG occurs anywhere in it.
 def outside(node):
  calls=[]
  for child in ast.iter_child_nodes(node):
   if isinstance(child,ast.FunctionDef): continue
   calls+=[child] if isinstance(child,ast.Call) else [];calls+=outside(child)
  return calls
 assert not outside(tree) and not [n.name for n in nodes if isinstance(n,ast.FunctionDef) and (n.decorator_list or n.args.defaults or n.args.kw_defaults)],'CvGameLabelsScreen.py calls something when it is imported'
 assert [type(n).__name__ for n in tree.body if not isinstance(n,(ast.Assign,ast.FunctionDef,ast.ClassDef))]==['ImportFrom','Import'],'the statements of the module'
 imports=sorted([a.name for n in nodes if isinstance(n,ast.Import) for a in n.names]+[n.module+' '+','.join(a.name for a in n.names) for n in nodes if isinstance(n,ast.ImportFrom)])
 assert imports==['CvPythonExtensions *','CvUtil','Popup','traceback'] and [a.name for n in tree.body if isinstance(n,ast.Import) for a in n.names]==['CvUtil'],imports
 bug=sorted(p.stem for p in (ROOT/'Assets/Python/BUG').rglob('*.py'));assert len(bug)>50 and 'BugUtil' in bug
 assert not set(bug)&{'CvPythonExtensions','CvUtil','Popup','traceback'} and (ROOT/'Assets/Python/CvUtil.py').is_file() and (ROOT/'Assets/Python/pyHelper/Popup.py').is_file()
 assert not re.search(r'\b(%s)\b'%'|'.join(re.escape(name) for name in bug),source) and not re.search(r'(?i)bug',source),'CvGameLabelsScreen.py names nothing of BUG'
 # What it uses of CvUtil and of Popup is there (CvUtil imports traceback itself, so that module exists in the game).
 util=(ROOT/'Assets/Python/CvUtil.py').read_text(errors='replace').replace('\r\n','\n');popup=(ROOT/'Assets/Python/pyHelper/Popup.py').read_text(errors='replace').replace('\r\n','\n')
 assert ('\nimport traceback\n' in util and '\ndef convertToUnicode(s):\n\t"if the string is non unicode, convert it to unicode by decoding it using 8859-1, latin_1"\n\tif (isinstance(s, str)):\n\t\treturn s.decode("latin_1")\n\treturn s\n' in util
  and "\ndef pyPrint(stuff):\n\tstuff = 'PY:' + stuff + \"\\n\"\n" in util and sorted(set(n.attr for n in nodes if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id=='CvUtil'))==['convertToUnicode','pyPrint']),'what the module uses of CvUtil'
 assert ('\nclass PyPopup:\n' in popup and '\tdef\tsetHeaderString( self, strText, uiFlags = CvUtil.FONT_CENTER_JUSTIFY ):\n' in popup and '\tdef\tsetBodyString( self, strText, uiFlags = CvUtil.FONT_LEFT_JUSTIFY ):\n' in popup
  and '\tdef launch(self, bCreateOkButton = True, eState = PopupStates.POPUPSTATE_IMMEDIATE):\n' in popup
  and sorted(set(n.attr for n in nodes if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id in ('Popup','popup')))==['PyPopup','launch','setBodyString','setHeaderString']),'what the module uses of Popup'
 # Of the game it asks CyGame, CyInterface and CyTranslator, each made anew for one call. CyGame: the six functions
 # of the labels, which CyGameInterface.cpp lists for Python (further up), each with as many arguments as CyGame.h
 # declares. CyInterface: whether the main menu is up, and that is the one test for whether labels can be typed;
 # whether the game is set up is asked nowhere. CyTranslator: a text by its key, without arguments.
 parent={}
 for n in nodes:
  for child in ast.iter_child_nodes(n): parent[child]=n
 asked={}
 for n in nodes:
  if isinstance(n,ast.Name) and n.id[:2]=='Cy' and n.id[2:3].isupper():
   made=parent[n];attr=parent[made];call=parent[attr]
   assert isinstance(made,ast.Call) and made.func is n and not made.args and isinstance(attr,ast.Attribute) and attr.value is made and isinstance(call,ast.Call) and call.func is attr,'line %d: %s is made for one call'%(n.lineno,n.id)
   asked.setdefault(n.id,{}).setdefault(attr.attr,set()).add(len(call.args))
 defs=re.findall(r'^\t\t\.def\("(\w+)", ',cy_def,re.M);assert len(defs)>200
 declared=dict((re.match(r'[\w:]+ (\w+)\(',decl).group(1),0 if decl.endswith('();') else decl.count(',')+1) for decl in CY_DECLS)
 assert sorted(asked)==['CyGame','CyInterface','CyTranslator'] and sorted(asked['CyGame'])==sorted(API) and all(name in defs for name in asked['CyGame']),asked
 assert all(asked['CyGame'][name]=={declared[name]} for name in API) and declared=={'applyGameLabels':4,'clearGameLabels':0,'isGameLabelsPending':0,'getGameLabel':2,'getGameLabelScope':1,'getGameLabelOutcome':0},(asked,declared)
 assert asked['CyInterface']=={'isInMainMenu':{0}} and asked['CyTranslator']=={'getText':{2}},asked
 editable=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='isEditable'];assert len(editable)==1
 assert ast.dump(ast.Module(body=editable[0].body[1:],type_ignores=[]))==ast.dump(ast.parse('if CyInterface().isInMainMenu():\n\treturn True\nreturn False\n')),'the test for whether labels can be typed'
 assert source.count('isInMainMenu')==1 and 'isFinalInitialized' not in source and 'FinalInit' not in source
 callbacks_py=(ROOT/'Assets/Python/EntryPoints/CvOptionsScreenCallbackInterface.py').read_bytes()
 assert b'\tif (CyInterface().isInMainMenu() == False or bForceShowing == True):\r\n' in callbacks_py,'the stock test for the main menu'
 # The tab control is asked as the stock tabs ask it: only functions that CvOptionsScreen.py calls, each with as many
 # arguments as there (the one exception is setEnabled, which BUG's tabs call on an edit box and on a drop-down),
 # and no layout flag or style that the stock tabs do not use.
 options_raw=(ROOT/'Assets/Python/Screens/CvOptionsScreen.py').read_bytes();options=options_raw.decode('ascii')
 def arguments(call):
  depth=0;count=1;text=call[call.index('(')+1:call.rindex(')')]
  for i,c in enumerate(text):
   depth+=c in '([';depth-=c in ')]';count+=(c==',' and depth==0)
  return count
 PRECEDENT=['tab.attachVBox("GameForm", "GameVBox")','tab.attachHBox("GameVBox", "LowerHBox")','tab.attachPanel("GameVBox", "GamePanelCenter")','tab.attachScrollPanel("GamePanelCenter", "GamePanel")',
  'tab.attachVBox("AudioPanel", "AudioPanelVBox")','tab.attachHSeparator("GameVBox", "GameExitSeparator")','tab.attachLabel("ProfilePanelVBox","ProfilesName",localText.getText("TXT_KEY_OPTIONS_SCREEN_EDIT_PROFILE", ()))',
  'tab.attachEdit("ProfilePanelVBox", szWidgetName, szWideEditBoxDesc, self.callbackIFace, szCallbackFunction, szWidgetName)',
  'tab.attachDropDown("ProfilePanelVBox",szWidgetName,szDropdownDesc, aszDropdownElements, self.callbackIFace, szCallbackFunction, szWidgetName, iInitialSelection)',
  'tab.attachButton("LowerHBox", szWidgetName, szOptionDesc, self.callbackIFace, szCallbackFunction, szWidgetName)','tab.setStyle("GamePanelCenter", "Panel_Tan15_Style")',
  'tab.setLayoutFlag("LowerHBox", "LAYOUT_HCENTER")','self.getTabControl().setText("ProfileNameEditBox", szWideProfName)','self.getTabControl().getText("ProfileNameEditBox")',
  'self.getTabControl().setValue("LanguagesDropdownBox", CyGame().getCurrentLanguage())']
 bug_tab=(ROOT/'Assets/Python/BUG/BugOptionsTab.py').read_text(errors='replace').replace('\r\n','\n')
 assert ('\t\t\tscreen.attachEdit(controlPanel, control, value, self.callbackIFace, "handleBugTextEditChange", name)\n\t\t\tscreen.setToolTip(control, option.getTooltip())\n'
  '\t\t\tscreen.setLayoutFlag(control, "LAYOUT_SIZE_HPREFERREDEXPANDING")\n\t\t\tif not option.isEnabled():\n\t\t\t\tscreen.setEnabled(control, False)\n' in bug_tab
  and '\t\t\tif not dropOption.isEnabled():\n\t\t\t\tscreen.setEnabled(dropControl, False)\n' in bug_tab),'BUG switches an edit box and a drop-down of a tab control off'
 stock={'setEnabled':2}
 for call in PRECEDENT:
  assert re.search(r'[\t ]'+re.escape(call)+r'\n',options),call
  stock[re.search(r'\.(\w+)\(',call.replace('getTabControl()','')).group(1)]=arguments(call.replace('getTabControl()',''))
 used={}
 for n in nodes:
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and ast.dump(n.func.value) in (ast.dump(ast.parse('tab',mode='eval').body),ast.dump(ast.parse('self.tab',mode='eval').body)):
   used.setdefault(n.func.attr,set()).add(len(n.args))
 assert used=={name:{count} for name,count in stock.items()},(used,stock)
 # XANA: 01-01-2027 (Claude) Which widget a call is made on. The stock Options screen calls setText on edit boxes only
 # (the two lines of PRECEDENT), and the module also calls it on two labels: the status line and the line about the
 # last outcome. The precedent for that is another stock screen of Beyond the Sword,
 # Assets/Python/Screens/CvWorldBuilderDiplomacyScreen.py, which attaches a label (attachLabel, then setLayoutFlag
 # with "LAYOUT_SIZE_HEXPANDING") and replaces its text with setText whenever its slider is moved. The fork does not
 # ship that file - the game takes it from the BtS installation - so nothing here can read it, and the precedent is
 # named here and in the module, not checked. What is checked is that the module keeps to it, function by function:
 # - a line (attachLine) is a label with that one layout flag; the draw makes two, the status line and the line about
 #   the last outcome, and makes its other labels itself;
 # - setText is called in two functions: show, for the three edit boxes, and setLine, for a line. setLine lets
 #   nothing out: a line that cannot be written is logged, and undoes nothing that a button has done. The status
 #   line and the outcome line are written through setLine and nowhere else;
 # - getText is asked of the edit boxes only, by Apply;
 # - setEnabled, whose one precedent is BUG's tab (above), is called in one place, for a box that is to be switched
 #   off, inside a try of its own: a box that cannot be switched off stays a box, and the draw goes on. The draw asks
 #   for a switched-off box only in a running game: for the scope, in the branch that has no drop-down, and for the
 #   three labels with the flag that says whether the tab takes input. (The run further down shows that no call of
 #   setEnabled is made at the main menu.)
 # - the drop-down's callback lets nothing out either: if it fails, the entry that was kept stays and a line is logged.
 method=dict((n.name,n) for n in nodes if isinstance(n,ast.FunctionDef));assert len(method)==len([n for n in nodes if isinstance(n,ast.FunctionDef)])
 def tab_call(n): return isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and ast.dump(n.func.value) in (ast.dump(ast.parse('tab',mode='eval').body),ast.dump(ast.parse('self.tab',mode='eval').body))
 def callers(attr): return sorted(name for name,f in method.items() if [c for c in ast.walk(f) if tab_call(c) and c.func.attr==attr])
 def body(name): return ast.dump(ast.Module(body=[s for s in method[name].body if not (isinstance(s,ast.Expr) and isinstance(s.value,ast.Constant))],type_ignores=[]))   # (without what the function says about itself)
 def same(name,text): return body(name)==ast.dump(ast.parse(text))
 def calls_of(name,inside=None): return [c for f in ([method[inside]] if inside else method.values()) for c in ast.walk(f) if isinstance(c,ast.Call) and isinstance(c.func,ast.Attribute) and c.func.attr==name and ast.dump(c.func.value)==ast.dump(ast.parse('self',mode='eval').body)]
 assert callers('setText')==['setLine','show'] and callers('getText')==['onApply'] and callers('setEnabled')==['attachBox'] and callers('attachEdit')==['attachBox'] and callers('attachLabel')==['attachLine','draw'],'which function asks the tab control for what'
 assert same('attachLine','self.tab.attachLabel(szParent, szWidgetName, szText)\nself.tab.setLayoutFlag(szWidgetName, "LAYOUT_SIZE_HEXPANDING")\n'),'a line of the tab is a label over the whole width'
 assert same('setLine','try:\n\tself.tab.setText(szWidgetName, szText)\nexcept:\n\tlogFailure(szWhere)\n'),'a line that cannot be written is logged, and nothing is raised'
 assert same('setStatus','self.setLine(self.statusName(), szText, "setStatus")\n') and same('showOutcome','if self.bOutcomeLine:\n\tself.setLine(self.outcomeName(), outcomeText(self.texts), "showOutcome")\n'),'the status line and the outcome line are written through setLine'
 assert len(calls_of('setLine'))==2 and len(calls_of('setLine','setStatus'))==1==len(calls_of('setLine','showOutcome')) and source.count('statusName()')==2 and source.count('outcomeName()')==2,'setLine is called for the two lines, and their names are used for nothing else'
 assert [ast.dump(c.args[1]) for c in calls_of('attachLine')]==[ast.dump(ast.parse(text,mode='eval').body) for text in ('self.statusName()','self.outcomeName()')] and len(calls_of('attachLine','draw'))==2,'the two lines of the tab'
 assert [ast.dump(c.args[0]) for c in ast.walk(method['show']) if tab_call(c) and c.func.attr=='setText']==[ast.dump(ast.parse('self.editName(iLabel)',mode='eval').body)],'show writes the three edit boxes'
 assert [ast.dump(c.args[0]) for c in ast.walk(method['onApply']) if tab_call(c) and c.func.attr=='getText']==[ast.dump(ast.parse('self.editName(iLabel)',mode='eval').body)],'Apply reads the three edit boxes'
 assert same('attachBox','self.tab.attachEdit(szParent, szWidgetName, szText, CALLBACK_MODULE, "DummyCallback", szWidgetName)\nself.tab.setLayoutFlag(szWidgetName, "LAYOUT_SIZE_HPREFERREDEXPANDING")\n'
  'if not bEnabled:\n\ttry:\n\t\tself.tab.setEnabled(szWidgetName, False)\n\texcept:\n\t\tlogFailure("attachBox, setEnabled")\n'),'a box that cannot be switched off stays a box'
 boxes=calls_of('attachBox');assert len(boxes)==2==len(calls_of('attachBox','draw')) and [ast.dump(c.args[3]) for c in boxes]==[ast.dump(ast.parse(text,mode='eval').body) for text in ('bEditable','False')]
 branch=[n for n in ast.walk(method['draw']) if isinstance(n,ast.If) and ast.dump(n.test)==ast.dump(ast.parse('bEditable',mode='eval').body) and [c for s in n.body for c in ast.walk(s) if tab_call(c) and c.func.attr=='attachDropDown']]
 assert len(branch)==1 and [c for s in branch[0].orelse for c in ast.walk(s) if c is boxes[1]] and not [c for s in branch[0].body for c in ast.walk(s) if c is boxes[1]],'the box of the scope is made where the tab takes no input'
 assert same('onScope','try:\n\tiValue, szName = argsList\n\tself.iScope = scopeIndex(iValue)\nexcept:\n\tlogFailure("onScope")\n'),'the callback of the drop-down lets nothing out'
 # A drop-down cannot be asked which entry it shows. So every function that sets it (the draw, which makes it, and
 # the one function that changes it afterwards) also keeps the entry in the screen's object, and besides those only
 # the drop-down's callback and the object's start write that number.
 keeps=lambda f:[a for a in ast.walk(f) if isinstance(a,ast.Assign) and len(a.targets)==1 and isinstance(a.targets[0],ast.Attribute) and a.targets[0].attr=='iScope' and ast.dump(a.targets[0].value)==ast.dump(ast.parse('self',mode='eval').body)]
 sets=lambda f:[c for c in ast.walk(f) if isinstance(c,ast.Call) and isinstance(c.func,ast.Attribute) and c.func.attr in ('setValue','attachDropDown')]
 functions=[n for n in nodes if isinstance(n,ast.FunctionDef)]
 assert sorted(f.name for f in functions if sets(f))==['draw','showScope'] and sorted(f.name for f in functions if keeps(f))==['__init__','draw','onScope','showScope'] and all(len(sets(f))==1==len(keeps(f)) for f in functions if sets(f)),'the entry of the drop-down is kept wherever the drop-down is set'
 assert len(re.findall(r'\btab\s*\.\s*\w+\s*\(',re.sub(r'(?m)#.*$','',source)))==sum(1 for n in nodes if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and ast.dump(n.func.value) in
  (ast.dump(ast.parse('tab',mode='eval').body),ast.dump(ast.parse('self.tab',mode='eval').body))),'every call of the tab control is one that is counted above'
 # (texts: every quoted piece of the module's code; what a function or a class says about itself is none of them)
 said=set(id(n.body[0].value) for n in nodes if isinstance(n,(ast.Module,ast.ClassDef,ast.FunctionDef)) and isinstance(n.body[0],ast.Expr) and isinstance(n.body[0].value,ast.Constant))
 texts=[n.value for n in nodes if isinstance(n,ast.Constant) and type(n.value) is str and id(n) not in said]
 for text in texts:
  if re.match(r'LAYOUT_|CF_',text) or text.endswith('_Style'): assert '"%s"'%text in options,text
 assert sorted(set(t for t in texts if re.match(r'LAYOUT_|CF_',t) or t.endswith('_Style')))==['LAYOUT_HCENTER','LAYOUT_SIZE_HEXPANDING','LAYOUT_SIZE_HPREFERREDEXPANDING','LAYOUT_SIZE_VEXPANDING','Panel_Tan15_Style']
 # Every widget that calls back names the module of the stock callbacks and a function that is defined there: the
 # stock function that does nothing for the edit boxes, and four of the tab's own. Those four stand after everything
 # that the file had before (its text without them is the file as it was: the hash), each is nothing but a call of
 # the new module's function under a try that lets nothing out, the new module is imported nowhere else in that
 # file, and each of the functions that they call exists in the new module and takes the one argument.
 constants=dict((n.targets[0].id,n.value) for n in tree.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name))
 assert ast.literal_eval(constants['CALLBACK_MODULE'])=='CvOptionsScreenCallbackInterface' and ast.literal_eval(constants['LOWER_BOX'])=='LowerHBox'
 assert '\t\tself.callbackIFace = "CvOptionsScreenCallbackInterface"\n' in options and '\t\tbox = "LowerHBox" # That widget name is used by all tabs\n' in options
 called=[]
 for n in nodes:
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ('attachEdit','attachButton','attachDropDown'):
   module,function=n.args[{'attachEdit':3,'attachButton':3,'attachDropDown':4}[n.func.attr]:][:2]
   assert isinstance(module,ast.Name) and module.id=='CALLBACK_MODULE' and isinstance(function,ast.Constant) and type(function.value) is str,'line %d: the callback of a widget'%n.lineno
   called.append((n.func.attr,function.value))
 OWN=['handleGameLabelsScopeDropdownInput','handleGameLabelsApplyButtonInput','handleGameLabelsLastUsedButtonInput','handleGameLabelsDefaultsButtonInput']
 HANDED={'handleGameLabelsScopeDropdownInput':'handleScopeDropdownInput','handleGameLabelsApplyButtonInput':'handleApplyButtonInput','handleGameLabelsLastUsedButtonInput':'handleLastUsedButtonInput',
  'handleGameLabelsDefaultsButtonInput':'handleDefaultsButtonInput'}
 assert sorted(called)==sorted([('attachDropDown',OWN[0])]+[('attachButton',name) for name in OWN[1:]]+[('attachEdit','DummyCallback')]),called
 assert sorted(t for t in texts if t.startswith('handle') or 'Callback' in t)==sorted(OWN+['DummyCallback','CvOptionsScreenCallbackInterface']),'the names of callbacks in the module'
 assert b'\n' not in callbacks_py.replace(b'\r\n',b'') and all(b in (9,10,13) or 32<=b<127 for b in callbacks_py),'CvOptionsScreenCallbackInterface.py is plain ASCII with Windows line endings'
 callbacks_text=callbacks_py.decode('ascii').replace('\r\n','\n')
 assert callbacks_text.count(TAG)==2 and callbacks_text.endswith(TAG) and callbacks_text.count('\n'+TAG)==2
 before,own=callbacks_text[:callbacks_text.index('\n'+TAG)],callbacks_text[callbacks_text.index('\n'+TAG)+1:]
 assert hashlib.sha256(before.replace('\n','\r\n').encode('ascii')).hexdigest()=='f2919e3b4b3c26402f2871ac20e1ce43b72203a814d76fe5b1dfb8a106151c65','CvOptionsScreenCallbackInterface.py before the callbacks of the Game Labels tab is the file as it was'
 assert before.endswith('# </advc.076>\n') and len(re.findall(r'(?m)^def DummyCallback\( argsList \):$',before))==1 and 'GameLabels' not in before
 own_tree=ast.parse(own)
 assert [n.name for n in own_tree.body]==OWN and all(isinstance(n,ast.FunctionDef) for n in own_tree.body) and re.findall(r'(?m)^def (\w+) \( argsList \):$',own)==OWN
 for n in own_tree.body:
  want=ast.parse('def %s(argsList):\n\t"text"\n\ttry:\n\t\timport CvGameLabelsScreen\n\t\tCvGameLabelsScreen.%s(argsList)\n\texcept:\n\t\treturn 0\n\treturn 1\n'%(n.name,HANDED[n.name])).body[0]
  assert isinstance(n.body[0],ast.Expr) and isinstance(n.body[0].value,ast.Constant) and type(n.body[0].value.value) is str;n.body[0].value.value='text'
  assert ast.dump(n)==ast.dump(want),'the callback %s'%n.name
 handed=dict((n.name,len(n.args.args)) for n in tree.body if isinstance(n,ast.FunctionDef) and n.name.startswith('handle'))
 assert handed==dict((name,1) for name in HANDED.values()) and own.count('CvGameLabelsScreen')==len(OWN)*2+1,handed   # (+1: the comment that names the module's file)
 # The texts. Every key that the module names is in the text file and the other way round (the module names each as
 # a whole, in one piece: it builds none), the title of the tab is the one key that CvOptionsScreen.py asks for, and
 # the file has no key that another text file has. The file is plain ASCII with Unix line endings and well-formed:
 # one entry for a key, with the five languages in the order of CIV4GameText_LoopRecall.xml, none of them empty. A
 # letter that ASCII does not have is a numeric character reference to a letter of Latin-1, which is all that the
 # game's text has; no text holds a character that the game's text system reads as a command (% [ ] { }); the English
 # text is ASCII; and no text is longer than a line of the tab (a label and a box that is switched off do not wrap).
 text_path=ROOT/'Assets/XML/Text/CIV4GameText_GameLabels.xml';text_raw=text_path.read_bytes()
 assert all(b in (9,10) or 32<=b<127 for b in text_raw) and text_raw.endswith(b'</Civ4GameText>\n'),'CIV4GameText_GameLabels.xml is plain ASCII with Unix line endings'
 model=(ROOT/'Assets/XML/Text/CIV4GameText_LoopRecall.xml').read_text(encoding='utf-8')
 assert text_raw.startswith(model.split('\n')[0].encode('ascii')+b'\n<!-- XANA: 01-01-2027 Game labels typed in the game (Claude)\n') and model.split('\n')[1]=='<Civ4GameText>'
 LANGUAGES=re.findall(r'^\t\t<(\w+)>',model.split('</TEXT>')[0],re.M)[1:];assert LANGUAGES==['English','French','German','Italian','Spanish']
 root=xml.etree.ElementTree.fromstring(text_raw);entries={}
 assert root.tag=='Civ4GameText' and all(entry.tag=='TEXT' for entry in root) and text_raw.count(b'<!--')==1 and text_raw.index(b'-->')<text_raw.index(b'<Civ4GameText>')
 for entry in root:
  assert [child.tag for child in entry]==['Tag']+LANGUAGES and not entry.attrib and all(not child.attrib and len(child)==0 and child.text and child.text==child.text.strip() for child in entry),entry[0].text
  assert entry[0].text not in entries;entries[entry[0].text]=dict((child.tag,child.text) for child in entry[1:])
 keys=sorted(set(t for t in texts if 'TXT_KEY' in t))
 assert all(re.match(r'^TXT_KEY_GAME_LABELS_[A-Z_]+$',key) for key in keys) and len(keys)==len([t for t in texts if 'TXT_KEY' in t])==26 and source.count('TXT_KEY')==26,keys
 # XANA: 01-02-2027 (Claude) And the keys that the popup "Game Details" of a running game asks for, in the DLL (CvDLLButtonPopup.cpp): six, which are three of the
 # tab's, the three labels, and three of its own (what the popup does with them: game_details_popup_checks, which gets the entries from here). Since the review of
 # round 2 the scope is a fourth edit box and no longer two check boxes or a line of its own: the popup asks for none of the tab's three scopes, and the texts of
 # the two check boxes are gone from the file, which has no key that nothing asks for (the next assertion).
 popup_keys=sorted(set(re.findall(r'"(TXT_KEY_GAME_LABELS_\w+)"',(DLL/'CvDLLButtonPopup.cpp').read_text())))
 assert len(popup_keys)==6 and sorted(set(popup_keys)-set(keys))==['TXT_KEY_GAME_LABELS_GAME_'+name for name in ('FIXED','OPEN','SCOPE')],popup_keys
 assert sorted(set(popup_keys)&set(keys))==['TXT_KEY_GAME_LABELS_'+name for name in ('MATCH','SEASON','SERIES')] and not [key for key in entries if re.search('GAME_SCOPE_|CHECK|BOX',key)],'the popup\'s six keys'
 assert sorted(entries)==sorted(set(keys+['TXT_KEY_GAME_LABELS_TAB']+popup_keys)) and re.findall(r'TXT_KEY_GAME_LABELS\w*',options)==['TXT_KEY_GAME_LABELS_TAB'],'the keys of the text file are the keys that the tab and the popup ask for'
 for other in sorted((ROOT/'Assets/XML/Text').glob('*.xml')):
  if other!=text_path: assert b'TXT_KEY_GAME_LABELS' not in other.read_bytes(),other.name
 for key,entry in entries.items():
  for language,text in entry.items():
   # (XANA: 01-02-2027 (Claude) One text is longer than a line of the tab: the line above the scope's box in the popup "Game Details", which says what each of
   # the three words means. It is a line of a popup's body, which wraps, and it is kept to 160 characters.)
   assert all(32<=ord(c)<256 and not 127<=ord(c)<160 for c in text) and not re.search(r'[%\[\]{}<>&\\]|  ',text) and len(text)<=(160 if key=='TXT_KEY_GAME_LABELS_GAME_SCOPE' else 100),(key,language,text)
  assert all(ord(c)<127 for c in entry['English']),key
 assert text_raw.count(b'&')==len(re.findall(rb'&#(?:19[2-9]|2[0-4][0-9]|25[0-5]);',text_raw))>50,'a letter that ASCII does not have is a numeric character reference'
 # (the words of the XML stay as they are in every language: the three scopes at the head of their entries, and NONE)
 for word in ['SEASON','SERIES','ALL']: assert all(text.startswith(word+':') or text.startswith(word+' :') for text in entries['TXT_KEY_GAME_LABELS_SCOPE_'+word].values()),word
 assert all(' NONE' in text for text in entries['TXT_KEY_GAME_LABELS_HINT_NONE'].values()) and all('127' in text and 'ASCII' in text for text in entries['TXT_KEY_GAME_LABELS_HINT_ASCII'].values())
 # What a text says belongs to its key: two texts under each other's key would name the wrong reason for a discard,
 # or tell of a success where something has failed. The eight texts of the status line and the five outcomes are
 # told apart in every language by telling words: each word stands in the texts of exactly the keys that are named
 # beside it (capitals count: "Applied" begins the two texts of a success, "applied" stands inside two others), and
 # no two keys have the same words.
 TOLD=('STATUS_NONE STATUS_WAITING STATUS_APPLIED STATUS_ADJUSTED STATUS_LAST_USED STATUS_NO_LAST STATUS_READ_ONLY STATUS_FAILED '
  'OUTCOME_USED_TYPED OUTCOME_USED_KEPT OUTCOME_NO_DATABASE OUTCOME_NOT_RUNNING OUTCOME_NOT_REGISTERED').split()
 TELLS=[('STATUS_NONE STATUS_LAST_USED STATUS_FAILED',['Nothing is waiting',"Rien n'est en attente",'Nichts wartet','Niente in attesa','Nada en espera']),
  ('STATUS_WAITING STATUS_APPLIED',['wait for the next new','attendent la prochaine nouvelle','warten auf das n\xe4chste neue','attendono la prossima nuova','esperan la pr\xf3xima partida nueva']),
  ('STATUS_APPLIED STATUS_ADJUSTED',['Applied','Appliqu\xe9','Angewendet','Applicato','Aplicado']),
  ('STATUS_ADJUSTED',['text was adjusted','texte a \xe9t\xe9 ajust\xe9','Text wurde angepasst','testo \xe8 stato adattato','texto se ha ajustado']),
  ('STATUS_LAST_USED',['until Apply',"avant d'appuyer sur",'bis Anwenden','si preme','se pulse']),
  ('STATUS_NO_LAST',['Nothing has been applied',"Rien n'a encore",'noch nichts angewendet','non \xe8 ancora stato applicato','no se ha aplicado']),
  ('STATUS_READ_ONLY',['Read-only','Lecture seule','nur lesbar','Sola lettura','Solo lectura']),
  ('STATUS_FAILED',['Failed','\xc9chec','Fehlgeschlagen','Non riuscito','Error']),
  ('OUTCOME_USED_TYPED',['took the typed','a pris les','\xfcbernommen','ha preso le','tom\xf3 las']),
  ('OUTCOME_USED_KEPT',['kept its own','a gard\xe9 ses propres','seine eigenen Etiketten behalten','ha mantenuto le proprie','conserv\xf3 sus propias']),
  ('OUTCOME_NO_DATABASE OUTCOME_NOT_RUNNING OUTCOME_NOT_REGISTERED',['were discarded','abandonn\xe9es','verworfen','scartate','descartadas']),
  ('OUTCOME_NO_DATABASE',['had no database',"n'avait pas de base de donn\xe9es",'hatte keine Datenbank','non aveva un database','no ten\xeda base de datos']),
  ('OUTCOME_NOT_RUNNING',['was not running',"n'\xe9tait pas en cours",'lief nicht','non era in corso','no estaba en curso']),
  ('OUTCOME_NOT_REGISTERED',['could not be registered',"n'a pas pu \xeatre enregistr\xe9e",'konnte nicht registriert werden','non ha potuto essere registrata','no se pudo registrar'])]
 for index,language in enumerate(LANGUAGES):
  for keys,words in TELLS: assert [key for key in TOLD if words[index] in entries['TXT_KEY_GAME_LABELS_'+key][language]]==keys.split(),(language,words[index])
 assert len(set(tuple(key in keys.split() for keys,words in TELLS) for key in TOLD))==len(TOLD)==13 and all(len(words)==len(LANGUAGES) for keys,words in TELLS)
 # (An outcome is told as what became of the labels. No text of an outcome speaks of "the last game": the DLL keeps
 # an outcome until the next Apply or until a game takes or loses labels again, and a game that takes the XML values
 # in between leaves it as it is - of that game the text would be false.)
 for key in TOLD[8:]: assert not [text for text in entries['TXT_KEY_GAME_LABELS_'+key].values() if re.search('last|derni|letzt|ultim|\xfaltim',text.lower())],key
 # (the short texts - the title of the tab, the three boxes, the three buttons - are these, and the status line
 # names the Apply button by its own text)
 EXACT={'TAB':['Game Labels','\xc9tiquettes de partie','Spiel-Etiketten','Etichette partita','Etiquetas de partida'],'SERIES':['Series:','S\xe9rie :','Serie:','Serie:','Serie:'],
  'SEASON':['Season:','Saison :','Saison:','Stagione:','Temporada:'],'MATCH':['Match:','Match :','Partie:','Incontro:','Encuentro:'],'APPLY':['Apply','Appliquer','Anwenden','Applica','Aplicar'],
  'LAST_USED':['Last used','Derni\xe8res utilis\xe9es','Zuletzt benutzt','Ultime usate','\xdaltimas usadas'],'XML_DEFAULTS':['XML defaults','Valeurs XML','XML-Vorgaben','Valori XML','Valores XML']}
 for key,words in EXACT.items(): assert [entries['TXT_KEY_GAME_LABELS_'+key][language] for language in LANGUAGES]==words,key
 assert all(entries['TXT_KEY_GAME_LABELS_APPLY'][language] in entries['TXT_KEY_GAME_LABELS_STATUS_LAST_USED'][language] for language in LANGUAGES)
 assert all('League' in text and 'league' in text for text in entries['TXT_KEY_GAME_LABELS_HINT_LETTERS'].values())
 # (with the scopes and the hints above, that is every key of the file but one, the line over the drop-down: a text
 # that changes places with that line is then not under its own key, which one of the rules sees)
 # XANA: 01-02-2027 Game labels changed in the running game (Claude)
 # The three texts of the popup "Game Details" of a running game: the line above the box of the scope, the line that
 # says until when the labels can be changed, and the line that says that they are fixed. (Until the review of round
 # 2 there were five: the scope was two check boxes with a text each. A second set of check boxes beside "Allow Debug
 # Tools" is something that no popup of the game has, so the scope is a fourth edit box now, which holds the word of
 # the XML, and the line above it says what to type.)
 GAME=['GAME_SCOPE','GAME_OPEN','GAME_FIXED']
 # The line above the box of the scope asks for one of the three words of the XML and says what each means, in every
 # language: the three words, each once and as they are in the XML, in the order of Seed::ScopeTypes, each directly
 # followed by its meaning in brackets - SEASON by the same series and season, SERIES by the same series of any
 # season, ALL by this mod - and a word that asks the reader to type. A meaning under another word, or a word that is
 # missing or translated, would have the player type a scope that the game then reads as another one, or as none.
 MEANS=[('same series and season','same series','any season','this mod','Type '),('m\xeame s\xe9rie et saison','m\xeame s\xe9rie','toutes saisons','ce mod','Saisir '),
  ('gleiche Serie und Saison','gleiche Serie','jede Saison','dieser Mod',' eingeben'),('stessa serie e stagione','stessa serie','ogni stagione','questo mod','Scrivi '),
  ('misma serie y temporada','misma serie','cualquier temporada','este mod','Escriba ')]
 for index,language in enumerate(LANGUAGES):
  line=entries['TXT_KEY_GAME_LABELS_GAME_SCOPE'][language];season,series,other,every,asks=MEANS[index]
  meant=re.search(r'\bSEASON \(([^()]+)\), SERIES \(([^()]+)\) \w+ ALL \(([^()]+)\)',line)
  assert meant and [len(re.findall(r'\b%s\b'%word,line)) for word in ('SEASON','SERIES','ALL')]==[1,1,1] and line.count('(')==3==line.count(')'),(language,line)
  assert meant.group(1)==season and series in meant.group(2) and other in meant.group(2) and other not in meant.group(1)+meant.group(3) and every in meant.group(3) and every not in meant.group(1)+meant.group(2),(language,line)
  assert asks in line and line.rstrip(' ').endswith(':') and len(line)<=160 and not re.search(r'[Bb]ox|case|Feld|casell|casill|tick|coch|kreuz|spunt|marcad',line),(language,line)
 # What a text says belongs to its key, here too: the texts that are about the scope, the tab's four among them (the
 # line over the drop-down, which is about the next new game where the popup's is about this game, and the three
 # scopes of the drop-down), and the popup's two other lines are told apart in every language by telling words, as
 # the texts of the status line are further up. "Can be changed until" names both ends of the gate (the first turn
 # ends, two teams meet); each of the three words of the XML stands in its own scope of the tab and in the popup's
 # line, which has all three, and in no other text.
 SHOWN=['SCOPE','SCOPE_SEASON','SCOPE_SERIES','SCOPE_ALL']+GAME
 SAYS=[('SCOPE GAME_SCOPE',['learns from','tire ses le\xe7ons','lernt','impara','aprende']),
  ('SCOPE',['the next new game','la prochaine nouvelle partie','das n\xe4chste neue Spiel','la prossima nuova partita','la pr\xf3xima partida nueva']),
  ('GAME_SCOPE',['this game learns','cette partie tire','dieses Spiel lernt','impara questa partita','aprende esta partida']),
  ('SCOPE_SEASON GAME_SCOPE',['SEASON']*5),('SCOPE_SERIES GAME_SCOPE',['SERIES']*5),('SCOPE_ALL GAME_SCOPE',['ALL']*5),
  ('SCOPE_SERIES GAME_SCOPE',['any season','toutes saisons','jede Saison','ogni stagione','cualquier temporada']),
  ('SCOPE_ALL GAME_SCOPE',['of this mod','de ce mod','dieser Mod','di questo mod','este mod']),
  ('GAME_OPEN',['can be changed until its first turn ends or two teams meet',"modifiables jusqu'\xe0 la fin du premier tour ou jusqu'\xe0 la rencontre de deux \xe9quipes",
   '\xe4nderbar, bis die erste Runde endet oder zwei Teams sich treffen',"modificabili fino alla fine del primo turno o all'incontro di due squadre",
   'modificables hasta que termine el primer turno o se encuentren dos equipos']),
  ('GAME_FIXED',['are fixed','sont fix\xe9es','stehen fest','sono fissate','est\xe1n fijadas'])]
 for index,language in enumerate(LANGUAGES):
  for told,words in SAYS: assert [key for key in SHOWN if words[index] in entries['TXT_KEY_GAME_LABELS_'+key][language]]==told.split(),(language,words[index])
 assert len(set(tuple(key in told.split() for told,words in SAYS) for key in SHOWN))==len(SHOWN)==7 and all(len(words)==len(LANGUAGES) for told,words in SAYS)
 for key,entry in entries.items():   # (no other text of the file has one of the three words)
  if key[len('TXT_KEY_GAME_LABELS_'):] not in ('SCOPE_SEASON','SCOPE_SERIES','SCOPE_ALL','GAME_SCOPE'): assert not [text for text in entry.values() if re.search(r'\b(SEASON|SERIES|ALL)\b',text)],key
 assert sorted(entries)==sorted('TXT_KEY_GAME_LABELS_'+key for key in TOLD+list(EXACT)+'SCOPE SCOPE_SEASON SCOPE_SERIES SCOPE_ALL HINT_NONE HINT_LETTERS HINT_ASCII'.split()+GAME)
 # XANA: 01-02-2027 Game labels changed in the running game (Claude)
 # The lists of keys in the module: the scopes in the order of Seed::ScopeTypes, which is the order of the drop-down's
 # entries and of the numbers that the DLL takes and gives, and the outcomes in the order of SQLGameLabels::OutcomeTypes.
 value=lambda name:ast.literal_eval(constants[name])
 seed_h=(DLL/'CvSeedData.h').read_text();structs_h=(DLL/'CvSQLStructs.h').read_text()
 assert re.findall(r'^\t\t(\w+),?',seed_h[seed_h.index('\tenum ScopeTypes\n\t{\n'):seed_h.index('\t\tNUM_SCOPE_TYPES\n')],re.M)[-3:]==['SCOPE_SEASON','SCOPE_SERIES','SCOPE_ALL']
 assert value('SCOPE_KEYS')==tuple('TXT_KEY_GAME_LABELS_SCOPE_'+word for word in ('SEASON','SERIES','ALL')) and value('NUM_SCOPES')==3==value('NUM_LABELS')
 outcomes=re.findall(r'^\t\tOUTCOME_(\w+?),?(?:\t|\n)',structs_h[structs_h.index('\tenum OutcomeTypes\n\t{\n'):structs_h.index('\tstatic CvString normalize(')],re.M)
 assert outcomes==['NONE','USED_TYPED','USED_KEPT','DISCARDED_NO_DATABASE','DISCARDED_NOT_RUNNING','DISCARDED_NOT_REGISTERED']
 assert value('OUTCOME_KEYS')==('',)+tuple('TXT_KEY_GAME_LABELS_OUTCOME_'+name.replace('DISCARDED_','') for name in outcomes[1:])
 assert value('LABEL_KEYS')==tuple('TXT_KEY_GAME_LABELS_'+name for name in ('SERIES','SEASON','MATCH')) and [value('SOURCE_'+name) for name in ('XML','WAITING','LAST_USED','RECORD')]==[0,1,2,3]
 # CvOptionsScreen.py. Without what stands between the tag lines, and with its old loop over four Exit buttons, it
 # is the file as it was (the hash): the four stock tabs are attached and drawn as before. What is new: the loop
 # runs over the Exit buttons that were made; a fifth tab item, attached only inside a try, after the new module has
 # been imported and the DLL has said that it has the labels; its draw, after the four stock draws and inside a try
 # of its own; and the function that draws it, which attaches an Exit button only if the module says that the
 # whole tab is there. The new pieces are in what the two Pythons have in common, too.
 # XANA: 01-01-2027 (Claude) The tab item has a third condition: the file of the callbacks is the one that has the
 # tab's callbacks (the three Python files are installed by hand, and a tab whose widgets name functions that the
 # callback file lacks would be drawn with buttons that do nothing known). And a tab that is left out leaves a line
 # for PythonDbg.log that says why: one line if the DLL or the callback file lacks its functions, and the exception
 # with its traceback if something was raised, at the tab item or at the draw (logGameLabelsFailure, which imports
 # traceback inside its own try, writes through CvUtil.pyPrint and lets nothing out: the screen's file imports
 # CvUtil at its head and traceback nowhere else). The three pieces are run against stand-ins further down.
 assert b'\r' not in options_raw and all(b in (9,10) or 32<=b<127 for b in options_raw),'CvOptionsScreen.py is plain ASCII with Unix line endings'
 LOOP='\t\tfor iTab in range(self.iExitButton): # XANA: 01-01-2027 (Claude) Was range(4). Every Exit button that attachExitButton has made: the Game Labels tab has one too.\n'
 assert options.count(LOOP)==1 and options.count('iExitButton')==4 and 'range(4)' not in options.replace(LOOP,'')
 pieces=re.findall(r'(?ms)^(\t+)'+re.escape(TAG)+r'(.*?)^\1'+re.escape(TAG),options);assert len(pieces)==3 and options.count(TAG)==6,len(pieces)
 was=re.sub(r'(?ms)^(\t+)'+re.escape(TAG)+r'.*?^\1'+re.escape(TAG),'',options.replace(LOOP,'\t\tfor iTab in range(4):\n'))
 FUNCTION_END='\t\n\t# advc.076: Moved here to reduce code duplication\n\tdef attachExitButton(self, tab):\n'
 assert was.count('\t\n'+FUNCTION_END)==1;was=was.replace('\t\n'+FUNCTION_END,FUNCTION_END)   # (the empty line that the new function has after it)
 assert hashlib.sha256(was.encode('ascii')).hexdigest()=='8d0460f0b10a3b4245e9163a022169f2789f15f6297adc2367a42821451e0576','CvOptionsScreen.py without the Game Labels tab is the file as it was'
 code=lambda piece:'\n'.join(line for line in piece.split('\n') if not line.strip().startswith('#'))   # (a piece without its comment lines)
 assert [indent for indent,piece in pieces]==['\t\t','\t\t','\t']
 assert code(pieces[0][1])==('\t\tself.bGameLabelsTab = False\n\t\ttry:\n\t\t\timport CvGameLabelsScreen\n\t\t\timport CvOptionsScreenCallbackInterface\n'
  '\t\t\tif hasattr(CyGame(), "getGameLabel") and hasattr(CvOptionsScreenCallbackInterface, "handleGameLabelsApplyButtonInput"):\n'
  '\t\t\t\tself.pTabControl.attachTabItem("GameLabelsForm", localText.getText("TXT_KEY_GAME_LABELS_TAB", ()))\n\t\t\t\tself.bGameLabelsTab = True\n'
  '\t\t\telse:\n\t\t\t\tCvUtil.pyPrint("CvOptionsScreen, Game Labels tab, left out: the DLL or CvOptionsScreenCallbackInterface.py does not have the tab\'s functions")\n'
  '\t\texcept:\n\t\t\tself.bGameLabelsTab = False\n\t\t\tself.logGameLabelsFailure("the tab item")\n'),'the fifth tab item of the Options screen'
 assert code(pieces[1][1])=='\t\tif self.bGameLabelsTab:\n\t\t\ttry:\n\t\t\t\tself.drawGameLabelsTab()\n\t\t\texcept:\n\t\t\t\tself.logGameLabelsFailure("the draw")\n','the draw of the fifth tab'
 assert code(pieces[2][1])==('\tdef drawGameLabelsTab(self):\n\t\t\n\t\ttab = self.pTabControl\n\t\t\n\t\timport CvGameLabelsScreen\n'
  '\t\tif CvGameLabelsScreen.drawTab(tab, "GameLabelsForm", "GameLabels"):\n\t\t\tself.attachExitButton(tab)\n'
  '\t\n\tdef logGameLabelsFailure(self, szWhere):\n\t\t\n\t\ttry:\n\t\t\timport traceback\n'
  '\t\t\tCvUtil.pyPrint("CvOptionsScreen, Game Labels tab, " + szWhere + ": " + traceback.format_exc())\n\t\texcept:\n\t\t\tpass\n'),'CvOptionsScreen.drawGameLabelsTab and logGameLabelsFailure'
 for indent,piece in pieces: ast.parse(re.sub(r'(?m)^'+indent,'',piece))
 # (the callback that the tab item asks for is one of the tab's own, which the callback file defines: further up;
 # every mention of traceback and of the function that logs is in the pieces above; CvUtil is the file's own import)
 assert 'handleGameLabelsApplyButtonInput' in OWN and options.count('handleGameLabels')==1 and re.findall(r'(?m)^import (\w+)$',options)==['CvUtil'] and 'traceback' not in was
 assert code(options).count('traceback')==2==code(pieces[2][1]).count('traceback') and options.count('logGameLabelsFailure')==3 and options.count('CvOptionsScreenCallbackInterface')==5 and was.count('CvOptionsScreenCallbackInterface')==2,'what the pieces of the Game Labels tab name'   # (5: the two of the file as it was - its head and the name that the stock tabs use - and the import, the test and the line of the tab item)
 tabs='\t\t# Set Tabs\n'+''.join('\t\tself.pTabControl.attachTabItem("%sForm", self.sz%sOptionsTabName)\n'%names for names in [('Game','Game'),('Graphics','Graphics'),('Audio','Audio'),('Other','Other')])+'\t\t'+TAG
 draws=''.join('\t\tself.draw%sTab()\n'%name for name in ('GameOptions','GraphicOptions','AudioOptions','Other'))+'\t\t'+TAG
 assert (options.count(tabs)==1 and options.count(draws)==1 and options.index(tabs)<options.index('\t\tself.iExitButton = 0 # for attachExitButton\n')<options.index(draws)
  and options.count('attachTabItem(')==5 and options.count('drawGameLabelsTab')==2 and options.count('bGameLabelsTab')==4 and options.count('CvGameLabelsScreen')==4),'the four stock tabs first, and the fifth after them'   # (4: two imports, the call, the comment that names the file)
 assert ('def drawTab(tab, szForm, szPrefix):\n' in source and '\ttry:\n\t\tgetScreen().draw(tab, szForm, szPrefix)\n\texcept:\n\t\tlogFailure("drawTab")\n\t\treturn False\n\treturn True\n' in source
  and 'getGameLabel' in defs),'what the Options screen asks of the module and of the DLL'
 # The module, run against stand-ins: a game whose six functions do in short what CvGame's do (those are compiled
 # and tested further down), the main menu, a translator that gives a key's own name, a message box, and a tab
 # control that refuses what the real one could not do: a parent that is no box, a name that is taken, a text where
 # there is neither an edit box nor a label, an entry that a drop-down does not have. A refusal is remembered (the
 # module catches what is raised). Python 3 runs it here and Python 2.4 in the game: the run shows what the module
 # does, not that the game's Python and the EXE's tab control take it.
 # XANA: 01-01-2027 (Claude) The text of an edit box and of a label can be replaced (setText), and only an edit box
 # can be asked for its text (getText). Every call of setEnabled is remembered, also one that fails.
 broken=[]
 def refuse(why): broken.append(why);raise AssertionError(why)
 class Tab:
  def __init__(self): self.widgets={};self.order=[];self.fail=None;self.enabling=[]
  def add(self,kind,parent,name,**more):
   if not (type(parent) is str and type(name) is str and name): refuse('a name that is no text')
   if not (parent=='GameLabelsForm' or self.widgets.get(parent,{}).get('kind') in ('vbox','hbox','panel','scroll')): refuse('%s is attached to %s, which is no box'%(name,parent))
   if name in self.widgets: refuse('the name %s is taken'%name)
   self.widgets[name]=dict(kind=kind,parent=parent,enabled=True,flags=[],**more);self.order.append(name)
  def widget(self,name,kinds):
   if self.widgets.get(name,{}).get('kind') not in kinds: refuse('%s is no %s'%(name,' or '.join(kinds)))
   if self.fail==name: raise RuntimeError('the tab control fails')
   return self.widgets[name]
  def text(self,text):
   if type(text) is not str: refuse('%r is no text'%(text,))
   return text
  def attachVBox(self,parent,name): self.add('vbox',parent,name)
  def attachHBox(self,parent,name): self.add('hbox',parent,name)
  def attachPanel(self,parent,name): self.add('panel',parent,name)
  def attachScrollPanel(self,parent,name): self.add('scroll',parent,name)
  def attachHSeparator(self,parent,name): self.add('separator',parent,name)
  def attachLabel(self,parent,name,text): self.add('label',parent,name,text=self.text(text))
  def attachEdit(self,parent,name,text,module,function,argument): self.add('edit',parent,name,text=self.text(text),module=module,function=function,argument=argument)
  def attachButton(self,parent,name,text,module,function,argument): self.add('button',parent,name,text=self.text(text),module=module,function=function,argument=argument)
  def attachDropDown(self,parent,name,description,choices,module,function,argument,initial):
   if not (type(choices) is tuple and all(type(c) is str for c in choices) and type(initial) is int and 0<=initial<len(choices)): refuse('a drop-down with entry %r of %r'%(initial,choices))
   self.add('dropdown',parent,name,text=self.text(description),choices=choices,value=initial,module=module,function=function,argument=argument)
  def setStyle(self,name,style): self.widget(name,('panel',))['style']=style
  def setLayoutFlag(self,name,flag): self.widget(name,('vbox','hbox','panel','scroll','edit','dropdown','label','button','separator'))['flags'].append(flag)
  def setEnabled(self,name,enabled):
   self.enabling.append((name,enabled))
   if enabled is not False and enabled is not True: refuse('%r is no truth value'%(enabled,))
   self.widget(name,('edit','dropdown','button'))['enabled']=enabled
  def setText(self,name,text): self.widget(name,('edit','label'))['text']=self.text(text)
  def getText(self,name): return self.widget(name,('edit',))['text']
  def setValue(self,name,value):
   widget=self.widget(name,('dropdown',))
   if not (type(value) is int and 0<=value<len(widget['choices'])): refuse('%s has no entry %r'%(name,value))
   widget['value']=value
  # (for the test)
  def texts(self,kind): return [self.widgets[name]['text'] for name in self.order if self.widgets[name]['kind']==kind]
  def boxes(self): return [self.widgets['GameLabelsEdit%d'%i]['text'] for i in range(3)]
  def status(self): return self.widgets['GameLabelsStatus']['text']
  def kinds(self,kind): return [name for name in self.order if self.widgets[name]['kind']==kind]
 # (tab controls that cannot do what no stock screen of the fork asks for. The first raises when the text of a label
 # is to be replaced, and the second ignores that without a word: whether the EXE's replaces the text, raises or
 # ignores the call, only the game can tell. The third raises when a widget is to be switched off.)
 class NoLabelText(Tab):
  def setText(self,name,text):
   if self.widgets.get(name,{}).get('kind')=='label': raise RuntimeError('the tab control writes no label')
   Tab.setText(self,name,text)
 class DeafLabelText(Tab):
  def setText(self,name,text):
   if self.widgets.get(name,{}).get('kind')!='label': Tab.setText(self,name,text)
 class NoSwitch(Tab):
  def setEnabled(self,name,enabled): self.enabling.append((name,enabled));raise RuntimeError('the tab control switches nothing off')
 class Game:
  def __init__(self): self.xml=['NONE','S1',' Cup '];self.xml_scope=0;self.typed=None;self.last=None;self.outcome=0;self.record=None;self.calls=[];self.fail=None;self.deaf=None
  def called(self,name,*arguments):
   self.calls.append((name,)+arguments)
   if self.fail==name: raise RuntimeError('the DLL fails')
   return self.deaf!=name
  def stored(self,text,xml):
   if type(text) is not str: raise TypeError('no text')   # (as Boost.Python refuses what is no text)
   text=''.join(c if 32<=ord(c)<127 else '?' for c in text)[:127]
   return text if text==xml else text.strip(' ')[:127].rstrip(' ')
  def source(self,iSource): return {0:(self.xml,self.xml_scope),1:self.typed or (self.xml,self.xml_scope),2:self.last or (['','',''],-1),3:self.record or (['','',''],-1)}[iSource]
  def applyGameLabels(self,szSeries,szSeason,szMatch,iScope):
   if self.called('applyGameLabels',szSeries,szSeason,szMatch,iScope):
    if type(iScope) is not int: raise TypeError('no number')
    self.typed=self.last=([self.stored(text,xml) for text,xml in zip((szSeries,szSeason,szMatch),self.xml)],iScope if 0<=iScope<3 else 0);self.outcome=0
  def clearGameLabels(self):
   if self.called('clearGameLabels'): self.typed=None
  def isGameLabelsPending(self): self.called('isGameLabelsPending');return self.typed is not None
  def getGameLabel(self,iLabel,iSource):
   self.called('getGameLabel',iLabel,iSource)
   if iSource==1 and self.typed is None: iSource=0   # (nothing waits: what the XML says)
   text=self.source(iSource)[0][iLabel]
   return '' if iSource==0 and text=='NONE' else text   # (the XML's NONE is no label)
  def getGameLabelScope(self,iSource): self.called('getGameLabelScope',iSource);return self.source(iSource)[1]
  def getGameLabelOutcome(self): self.called('getGameLabelOutcome');return self.outcome
 class Interface:
  def isInMainMenu(self): state['asked']+=1;return state['menu']
 class Translator:
  def getText(self,key,arguments):
   assert type(key) is str and arguments==();state['asked']+=1;return '<%s>'%key
 class PyPopup:
  def __init__(self): state['popups'].append([])
  def setHeaderString(self,text): state['popups'][-1].append(('header',text))
  def setBodyString(self,text): state['popups'][-1].append(('body',text))
  def launch(self): state['popups'][-1].append('launch')
 state=dict(menu=True,asked=0,popups=[],printed=[],game=Game())
 def CyGame(): state['asked']+=1;return state['game']
 def printed(text): assert type(text) is str;state['printed'].append(text)
 fakes={'CvPythonExtensions':types.ModuleType('CvPythonExtensions'),'CvUtil':types.ModuleType('CvUtil'),'Popup':types.ModuleType('Popup'),'CvGameLabelsScreen':types.ModuleType('CvGameLabelsScreen')}
 fakes['CvPythonExtensions'].CyGame=CyGame;fakes['CvPythonExtensions'].CyInterface=Interface;fakes['CvPythonExtensions'].CyTranslator=Translator;fakes['Popup'].PyPopup=PyPopup
 fakes['CvUtil'].convertToUnicode=lambda s:s.decode('latin_1') if type(s) is bytes else s;fakes['CvUtil'].pyPrint=printed   # (Python 2's str is Python 3's bytes here: what a tab control might give)
 saved=dict((name,sys.modules.get(name)) for name in fakes)
 try:
  sys.modules.update(fakes);screen=fakes['CvGameLabelsScreen']
  exec(compile(source,str(path),'exec'),screen.__dict__)
  entry={};exec(compile(own,'the callbacks of the Game Labels tab','exec'),entry)
  K=lambda name:'<TXT_KEY_GAME_LABELS_%s>'%name
  def draw(menu=True,make=Tab):
   state['menu']=menu;tab=make();state['game'].calls=[]
   return tab,screen.drawTab(tab,'GameLabelsForm','GameLabels')
  def press(tab,name):
   widget=tab.widgets[name];assert widget['kind']=='button' and widget['enabled'] and widget['module']=='CvOptionsScreenCallbackInterface' and widget['argument']==name
   state['game'].calls=[];return entry[widget['function']](name)
  def choose(tab,value):
   widget=tab.widgets['GameLabelsScope'];assert widget['kind']=='dropdown' and widget['enabled'] and widget['module']=='CvOptionsScreenCallbackInterface' and widget['argument']=='GameLabelsScope'
   widget['value']=value;return entry[widget['function']]((value,'GameLabelsScope'))
  def type_in(tab,*typed):
   for i,text in enumerate(typed):
    widget=tab.widgets['GameLabelsEdit%d'%i];assert widget['kind']=='edit' and widget['enabled'];widget['text']=text
  names=lambda calls:[call[0] for call in calls]
  # Importing the module has asked nothing, and has made no object of the screen.
  assert state['asked']==0 and screen.g_screen is None and not state['game'].calls
  # At the main menu, nothing waiting: the boxes show what the XML says (NONE is no label, and blanks stay), the
  # drop-down the XML's scope, and the line says that nothing waits. Everything is asked from source 1.
  game=state['game'];game.xml_scope=1;tab,drawn=draw()
  assert drawn is True and not broken and screen.g_screen is screen.getScreen() and screen.getScreen().tab is tab
  assert tab.order==['GameLabelsVBox','GameLabelsPanel','GameLabelsScrollPanel','GameLabelsColumn','GameLabelsLabel0','GameLabelsEdit0','GameLabelsLabel1','GameLabelsEdit1','GameLabelsLabel2','GameLabelsEdit2',
   'GameLabelsScopeLabel','GameLabelsScope','GameLabelsHint0','GameLabelsHint1','GameLabelsHint2','GameLabelsStatus','GameLabelsExitSeparator','LowerHBox','GameLabelsApplyButton','GameLabelsLastUsedButton','GameLabelsDefaultsButton'],tab.order
  assert [tab.widgets[name]['parent'] for name in tab.order]==['GameLabelsForm','GameLabelsVBox','GameLabelsPanel','GameLabelsScrollPanel']+['GameLabelsColumn']*12+['GameLabelsVBox']*2+['LowerHBox']*3
  assert [tab.widgets[name]['kind'] for name in tab.order[:4]+tab.order[-5:-3]]==['vbox','panel','scroll','vbox','separator','hbox'] and tab.widgets['LowerHBox']['flags']==['LAYOUT_HCENTER']
  # (XANA: 01-01-2027 (Claude) The status line is a label, the last of them, over the whole width. The edit boxes are
  # the three of the labels, and nothing is switched off at the main menu: no call of setEnabled is made.)
  assert tab.texts('label')==[K('SERIES'),K('SEASON'),K('MATCH'),K('SCOPE'),K('HINT_NONE'),K('HINT_LETTERS'),K('HINT_ASCII'),K('STATUS_NONE')] and tab.texts('button')==[K('APPLY'),K('LAST_USED'),K('XML_DEFAULTS')]
  assert tab.boxes()==['','S1',' Cup '] and tab.status()==K('STATUS_NONE') and tab.texts('edit')==tab.boxes() and tab.kinds('edit')==['GameLabelsEdit%d'%i for i in range(3)]
  assert tab.widgets['GameLabelsStatus']['kind']=='label' and tab.widgets['GameLabelsStatus']['flags']==['LAYOUT_SIZE_HEXPANDING'] and tab.kinds('label')[-1]=='GameLabelsStatus'
  assert [tab.widgets[name]['enabled'] for name in tab.kinds('edit')]==[True,True,True] and tab.enabling==[]
  assert [tab.widgets[name]['flags'] for name in tab.kinds('edit')]==[['LAYOUT_SIZE_HPREFERREDEXPANDING']]*3 and [tab.widgets[name]['flags'] for name in tab.kinds('label')[:-1]]==[[]]*7
  assert all(tab.widgets[name]['function']=='DummyCallback' and tab.widgets[name]['module']=='CvOptionsScreenCallbackInterface' and tab.widgets[name]['argument']==name for name in tab.order if tab.widgets[name]['kind']=='edit')
  scope=tab.widgets['GameLabelsScope'];assert scope['kind']=='dropdown' and scope['choices']==(K('SCOPE_SEASON'),K('SCOPE_SERIES'),K('SCOPE_ALL')) and scope['value']==1 and scope['enabled'] and screen.getScreen().iScope==1
  assert [tab.widgets[name]['function'] for name in tab.order[-3:]]==OWN[1:] and scope['function']==OWN[0]
  assert game.calls==[('getGameLabel',0,1),('getGameLabel',1,1),('getGameLabel',2,1),('getGameLabelScope',1),('isGameLabelsPending',),('getGameLabelOutcome',)],game.calls
  # Apply, nothing touched: the boxes go to the DLL as they are, with the entry that the drop-down was drawn with
  # (no callback has told it), and come back as they are stored: the line says "applied".
  assert press(tab,'GameLabelsApplyButton')==1 and game.calls[0]==('applyGameLabels','','S1',' Cup ',1) and game.typed==(['','S1',' Cup '],1) and tab.status()==K('STATUS_APPLIED') and tab.boxes()==['','S1',' Cup ']
  assert names(game.calls)==['applyGameLabels','isGameLabelsPending','getGameLabel','getGameLabel','getGameLabel','getGameLabelScope'] and all(call[-1]==1 for call in game.calls[2:]) and not state['popups']
  # Typed: blanks at the ends, a letter that ASCII does not have, 200 characters, another entry of the drop-down.
  # The DLL stores them its way, the boxes and the drop-down show what it has stored, and the line says so.
  type_in(tab,'  League ','S\xe9ason 2','x'*200);assert choose(tab,2)==1 and screen.getScreen().iScope==2
  assert press(tab,'GameLabelsApplyButton')==1 and game.calls[0]==('applyGameLabels','  League ','S\xe9ason 2','x'*200,2)
  assert game.typed==(['League','S?ason 2','x'*127],2) and tab.boxes()==['League','S?ason 2','x'*127] and tab.status()==K('STATUS_ADJUSTED') and tab.widgets['GameLabelsScope']['value']==2
  # (a tab control that gives Python 2's str: read as Latin-1, as CvUtil reads it)
  type_in(tab,b'Caf\xe9',b'',b'M1');assert press(tab,'GameLabelsApplyButton')==1 and game.calls[0]==('applyGameLabels','Caf\xe9','','M1',2) and tab.boxes()==['Caf?','','M1'] and tab.status()==K('STATUS_ADJUSTED')
  # (the Season alone, and the Match alone, is stored differently from what was typed: the line says so for every box)
  type_in(tab,'A',' B','C');assert press(tab,'GameLabelsApplyButton')==1 and game.calls[0]==('applyGameLabels','A',' B','C',2) and tab.boxes()==['A','B','C'] and tab.status()==K('STATUS_ADJUSTED')
  type_in(tab,'A','B','C\xe9');assert press(tab,'GameLabelsApplyButton')==1 and game.calls[0]==('applyGameLabels','A','B','C\xe9',2) and tab.boxes()==['A','B','C?'] and tab.status()==K('STATUS_ADJUSTED')
  type_in(tab,'A','B','C?');assert press(tab,'GameLabelsApplyButton')==1 and tab.boxes()==['A','B','C?'] and tab.status()==K('STATUS_APPLIED')
  # (the word NONE and an empty box are stored as they are typed: nothing was adjusted)
  type_in(tab,'NONE','','M1');assert press(tab,'GameLabelsApplyButton')==1 and tab.boxes()==['NONE','','M1'] and tab.status()==K('STATUS_APPLIED') and not broken
  # The screen is opened again while the labels wait: a new tab control shows them, and the callbacks talk to it.
  old=tab;kept=dict((name,dict(widget)) for name,widget in old.widgets.items());tab,drawn=draw()
  assert drawn and tab.boxes()==['NONE','','M1'] and tab.widgets['GameLabelsScope']['value']==2 and tab.status()==K('STATUS_WAITING') and 'GameLabelsOutcome' not in tab.widgets and screen.getScreen().tab is tab
  type_in(tab,'A','B','C');assert press(tab,'GameLabelsApplyButton')==1 and game.typed==(['A','B','C'],2) and old.widgets==kept and screen.g_screen is screen.getScreen()
  # A game has taken them (or given them up): nothing waits, the boxes show the XML again, and a line under the
  # status line tells what became of them, for each outcome that the DLL has. No such line for 0 and for a number
  # that is no outcome.
  for outcome,key in enumerate(['','USED_TYPED','USED_KEPT','NO_DATABASE','NOT_RUNNING','NOT_REGISTERED','',''],0):
   game.typed=None;game.outcome=outcome if outcome<7 else -1;tab,drawn=draw()
   assert drawn and tab.boxes()==['','S1',' Cup '] and tab.widgets['GameLabelsScope']['value']==1 and tab.status()==K('STATUS_NONE')
   if key: assert tab.order[15:17]==['GameLabelsStatus','GameLabelsOutcome'] and tab.widgets['GameLabelsOutcome']['text']==K('OUTCOME_'+key) and tab.widgets['GameLabelsOutcome']['kind']=='label' and tab.widgets['GameLabelsOutcome']['flags']==['LAYOUT_SIZE_HEXPANDING'] and len(tab.order)==22
   else: assert 'GameLabelsOutcome' not in tab.widgets and len(tab.order)==21
   assert tab.kinds('edit')==['GameLabelsEdit%d'%i for i in range(3)] and tab.enabling==[]   # (XANA: 01-01-2027 (Claude) a label, like the status line: nothing is switched off)
  # Last used, with nothing waiting: the boxes and the drop-down show what was applied last, nothing is handed to
  # the DLL, and the line says that nothing waits until Apply is pressed. Apply then uses the entry that Last used
  # has set (no callback has told it), and the line about the last game is emptied: an Apply leaves nothing to tell.
  game.outcome=3;game.xml_scope=0;tab,drawn=draw();assert drawn and screen.getScreen().iScope==0 and tab.widgets['GameLabelsOutcome']['text']==K('OUTCOME_NO_DATABASE')
  type_in(tab,'typed','and','lost');assert press(tab,'GameLabelsLastUsedButton')==1 and tab.boxes()==['A','B','C'] and tab.widgets['GameLabelsScope']['value']==2 and screen.getScreen().iScope==2
  assert tab.status()==K('STATUS_LAST_USED') and game.typed is None and names(game.calls)==['getGameLabelScope','getGameLabel','getGameLabel','getGameLabel','getGameLabelScope','isGameLabelsPending'] and tab.widgets['GameLabelsOutcome']['text']==K('OUTCOME_NO_DATABASE')
  assert press(tab,'GameLabelsApplyButton')==1 and game.calls[0]==('applyGameLabels','A','B','C',2) and tab.status()==K('STATUS_APPLIED') and tab.widgets['GameLabelsOutcome']['text']==''
  # (Last used while they wait: they are what waits, and the line says that)
  type_in(tab,'x','y','z');assert press(tab,'GameLabelsLastUsedButton')==1 and tab.boxes()==['A','B','C'] and tab.status()==K('STATUS_WAITING') and game.typed==(['A','B','C'],2)
  # XML defaults: nothing waits any more, the boxes and the drop-down show what the XML says, what was applied last
  # is still there, and Apply uses the entry that XML defaults has set.
  assert press(tab,'GameLabelsDefaultsButton')==1 and game.typed is None and game.last==(['A','B','C'],2) and tab.boxes()==['','S1',' Cup '] and tab.widgets['GameLabelsScope']['value']==0 and screen.getScreen().iScope==0
  assert tab.status()==K('STATUS_NONE') and names(game.calls)==['clearGameLabels','isGameLabelsPending','getGameLabel','getGameLabel','getGameLabel','getGameLabelScope'] and all(call[-1]==0 for call in game.calls[2:])
  assert press(tab,'GameLabelsApplyButton')==1 and game.calls[0]==('applyGameLabels','','S1',' Cup ',0) and not broken and not state['popups']
  # Last used when the scope that was applied last is SEASON, the first entry, whose number is 0: something was
  # applied (only -1 says that nothing was), so the boxes and the drop-down go back to it; while it waits, and when
  # a game has taken it.
  assert game.last==(['','S1',' Cup '],0);type_in(tab,'x','y','z');assert choose(tab,2)==1 and screen.getScreen().iScope==2
  assert press(tab,'GameLabelsLastUsedButton')==1 and tab.boxes()==['','S1',' Cup '] and tab.widgets['GameLabelsScope']['value']==0 and screen.getScreen().iScope==0 and tab.status()==K('STATUS_WAITING')
  game.typed=None;type_in(tab,'x','y','z');assert choose(tab,1)==1 and screen.getScreen().iScope==1
  assert press(tab,'GameLabelsLastUsedButton')==1 and tab.boxes()==['','S1',' Cup '] and tab.widgets['GameLabelsScope']['value']==0 and screen.getScreen().iScope==0 and tab.status()==K('STATUS_LAST_USED')
  assert game.typed is None and game.last==(['','S1',' Cup '],0) and not broken and not state['popups']
  # Last used before anything was applied in the session: nothing changes, and the line says why.
  state['game']=game=Game();tab,drawn=draw();type_in(tab,'typed','so','far');choose(tab,2)
  assert press(tab,'GameLabelsLastUsedButton')==1 and tab.boxes()==['typed','so','far'] and tab.widgets['GameLabelsScope']['value']==2 and screen.getScreen().iScope==2 and tab.status()==K('STATUS_NO_LAST') and game.calls==[('getGameLabelScope',2)]
  RUNNING=['GameLabelsVBox','GameLabelsPanel','GameLabelsScrollPanel','GameLabelsColumn','GameLabelsLabel0','GameLabelsEdit0','GameLabelsLabel1','GameLabelsEdit1','GameLabelsLabel2','GameLabelsEdit2',
   'GameLabelsScopeLabel','GameLabelsScope','GameLabelsHint0','GameLabelsHint1','GameLabelsHint2','GameLabelsStatus','GameLabelsExitSeparator','LowerHBox']   # (the widgets of the tab in a running game)
  # In a running game: what the game is recorded with, in boxes that are switched off, the scope among them; no
  # drop-down and no button but a row for the Exit button; and the line says that nothing can be typed. Only
  # source 3 is asked, and nothing about what waits.
  for record,shown in [((['R','',' M '],2),K('SCOPE_ALL')),((['R','',' M '],0),K('SCOPE_SEASON')),((['R','',' M '],-1),''),((['R','',' M '],3),'')]:
   game.record=record;game.typed=(['W','W','W'],1);game.outcome=1;tab,drawn=draw(menu=False)
   assert drawn and tab.order[-1]=='LowerHBox' and len(tab.order)==18 and not [name for name in tab.order if tab.widgets[name]['kind'] in ('button','dropdown')] and 'GameLabelsOutcome' not in tab.widgets
   assert tab.order==RUNNING
   # (XANA: 01-01-2027 (Claude) Four boxes, each switched off with one call, and the status line, a label.)
   assert tab.texts('edit')==['R','',' M ',shown] and not [name for name in tab.kinds('edit') if tab.widgets[name]['enabled']] and tab.enabling==[(name,False) for name in tab.kinds('edit')]
   assert tab.kinds('edit')==['GameLabelsEdit0','GameLabelsEdit1','GameLabelsEdit2','GameLabelsScope'] and tab.texts('label')[-1]==K('STATUS_READ_ONLY')==tab.status() and tab.kinds('label')[-1]=='GameLabelsStatus' and len(tab.kinds('label'))==8
   assert game.calls==[('getGameLabel',0,3),('getGameLabel',1,3),('getGameLabel',2,3),('getGameLabelScope',3)] and screen.getScreen().bEditable is False
  # (a callback that arrives all the same changes nothing)
  for name in OWN[1:]:
   game.calls=[];assert entry[name]('a button that is not there')==1 and game.calls==[] and game.typed==(['W','W','W'],1) and tab.status()==K('STATUS_READ_ONLY')
  # (and so does one that arrives in a game for a tab that was drawn at the main menu)
  game.typed=None;tab,drawn=draw();state['menu']=False;type_in(tab,'A','B','C')
  for name in OWN[1:]:
   game.calls=[];assert entry[name](name)==1 and game.calls==[] and game.typed is None and tab.status()==K('STATUS_READ_ONLY') and tab.boxes()==['A','B','C']
  assert not broken and not state['popups'] and not state['printed']
  # What fails. The DLL refuses Apply, a box gives what is no text, the tab control refuses a text, the DLL ignores
  # Apply or Clear: the line says "failed" and not "applied", nothing is left waiting (the line says that too), a
  # message box says the same, and a line goes to the log. Nothing is raised.
  def failing(button,after,fail=None,deaf=None,refuse_box=None,typed=('A','B','C'),waiting=(['W','W','W'],1),last=(['L','L','L'],2)):
   game=state['game']=Game();game.typed=waiting;game.last=(['L','L','L'],2);tab,drawn=draw();assert drawn
   type_in(tab,*typed);game.fail=fail;game.deaf=deaf;tab.fail=refuse_box;state['popups']=[];state['printed']=[]
   assert press(tab,button)==1 and tab.status()==K('STATUS_FAILED') and game.typed is None and game.calls[-1]==('clearGameLabels',),(button,fail,deaf,refuse_box,tab.status(),game.calls)
   assert state['popups']==[[('header',''),('body',K('STATUS_FAILED')),'launch']] and len(state['printed'])==1 and state['printed'][0].startswith('CvGameLabelsScreen, '+after),state['printed']
   assert game.last==last and not broken
   return tab
  failing('GameLabelsApplyButton','onApply: ',fail='applyGameLabels')
  failing('GameLabelsApplyButton','onApply: nothing waits after applyGameLabels: ',deaf='applyGameLabels',waiting=None)
  failing('GameLabelsApplyButton','onApply: ',typed=('A',None,'C'))
  failing('GameLabelsApplyButton','onApply: ',typed=('A','B',7))
  failing('GameLabelsApplyButton','onApply: ',refuse_box='GameLabelsEdit0')   # (the box cannot be read)
  failing('GameLabelsApplyButton','onApply: ',fail='getGameLabelScope',last=(['A','B','C'],1))   # (applied, and then what is stored cannot be shown: given up again)
  failing('GameLabelsLastUsedButton','onLastUsed: ',refuse_box='GameLabelsEdit2')
  failing('GameLabelsLastUsedButton','onLastUsed: ',fail='getGameLabel')
  failing('GameLabelsDefaultsButton','onDefaults: ',refuse_box='GameLabelsScope')
  # (the DLL ignores Clear: the line says "failed", not that nothing waits)
  game=state['game']=Game();game.typed=(['W','W','W'],1);tab,drawn=draw();game.deaf='clearGameLabels';state['popups']=[];state['printed']=[]
  assert press(tab,'GameLabelsDefaultsButton')==1 and tab.status()==K('STATUS_FAILED') and tab.boxes()==['W','W','W'] and len(state['popups'])==1 and state['printed'][0].startswith('CvGameLabelsScreen, onDefaults: labels wait after clearGameLabels: ')
  # (Clear itself fails: the line still says "failed", two lines go to the log, and what waits is out of reach)
  game=state['game']=Game();game.typed=(['W','W','W'],1);tab,drawn=draw();game.fail='clearGameLabels';state['popups']=[];state['printed']=[]
  assert press(tab,'GameLabelsDefaultsButton')==1 and tab.status()==K('STATUS_FAILED') and len(state['popups'])==1 and len(state['printed'])==2 and state['printed'][1].startswith('CvGameLabelsScreen, onDefaults, clearGameLabels: ')
  # XANA: 01-01-2027 (Claude) A line that cannot be written is no failure of a button's work. The status line and the
  # line about the last outcome are labels, and whether the EXE's tab control replaces the text of a label of this
  # tab is for the game to show. If it raises: each button still does all of its work, as the callback that the EXE
  # calls gives it - Apply hands the boxes and the kept entry to the DLL and rewrites the boxes and the drop-down
  # from what is stored, and the labels wait; Last used shows what was applied last; XML defaults clears what waits
  # and shows the XML - no message box comes up, nothing is cleared that the button was not to clear, and each line
  # that could not be written is a line of the log. If it ignores the call without a word: the same, and nothing is
  # logged. The two lines then keep the text that they were drawn with. (Before that day the status line was an edit
  # box that was switched off, and a tab control that could not write it made every button fail: Apply could not work.)
  for make,said in [(NoLabelText,True),(DeafLabelText,False)]:
   where=lambda *lines:['CvGameLabelsScreen, '+line for line in lines] if said else []
   logged=lambda:[line[:line.index(': ')] for line in state['printed']]
   game=state['game']=Game();game.outcome=3;tab,drawn=draw(make=make);state['popups']=[];state['printed']=[]
   assert drawn and len(tab.order)==22 and tab.status()==K('STATUS_NONE') and tab.widgets['GameLabelsOutcome']['text']==K('OUTCOME_NO_DATABASE') and tab.enabling==[]
   type_in(tab,'  League ','S\xe9ason 2','Final');assert choose(tab,2)==1
   assert press(tab,'GameLabelsApplyButton')==1 and game.calls[0]==('applyGameLabels','  League ','S\xe9ason 2','Final',2) and 'clearGameLabels' not in names(game.calls)
   assert game.typed==(['League','S?ason 2','Final'],2) and game.isGameLabelsPending() and tab.boxes()==['League','S?ason 2','Final'] and tab.widgets['GameLabelsScope']['value']==2 and screen.getScreen().iScope==2
   assert not state['popups'] and logged()==where('setStatus','showOutcome','setStatus') and all('Traceback' in line and 'the tab control writes no label' in line for line in state['printed'])
   assert tab.status()==K('STATUS_NONE') and tab.widgets['GameLabelsOutcome']['text']==K('OUTCOME_NO_DATABASE')
   # (Last used, after something else was typed and chosen: back to what was applied, which still waits)
   state['printed']=[];type_in(tab,'x','y','z');assert choose(tab,0)==1 and screen.getScreen().iScope==0
   assert press(tab,'GameLabelsLastUsedButton')==1 and tab.boxes()==['League','S?ason 2','Final'] and tab.widgets['GameLabelsScope']['value']==2 and screen.getScreen().iScope==2
   assert game.typed==(['League','S?ason 2','Final'],2) and not [name for name in names(game.calls) if name in ('clearGameLabels','applyGameLabels')] and not state['popups'] and logged()==where('setStatus','setStatus')
   # (XML defaults: what waits is cleared, which is that button's work, and the boxes and the drop-down show the XML)
   state['printed']=[]
   assert press(tab,'GameLabelsDefaultsButton')==1 and game.typed is None and game.last==(['League','S?ason 2','Final'],2) and tab.boxes()==['','S1',' Cup '] and tab.widgets['GameLabelsScope']['value']==0 and screen.getScreen().iScope==0
   assert names(game.calls).count('clearGameLabels')==1 and not state['popups'] and logged()==where('setStatus','setStatus')
   # (and Apply once more, with what XML defaults has set)
   assert press(tab,'GameLabelsApplyButton')==1 and game.calls[0]==('applyGameLabels','','S1',' Cup ',0) and game.typed==(['','S1',' Cup '],0) and 'clearGameLabels' not in names(game.calls) and not state['popups']
   # (Last used before anything was applied: the boxes stay as they are, and nothing else happens)
   game=state['game']=Game();tab,drawn=draw(make=make);type_in(tab,'typed','so','far');state['printed']=[]
   assert press(tab,'GameLabelsLastUsedButton')==1 and tab.boxes()==['typed','so','far'] and game.typed is None and game.calls==[('getGameLabelScope',2)] and not state['popups'] and logged()==where('setStatus','setStatus')
   # (a button whose work does fail under such a tab control: nothing is left waiting, and the message box says so,
   # where the status line cannot)
   game=state['game']=Game();game.typed=(['W','W','W'],1);tab,drawn=draw(make=make);game.fail='applyGameLabels';state['popups']=[];state['printed']=[]
   assert press(tab,'GameLabelsApplyButton')==1 and game.typed is None and game.calls[-1]==('clearGameLabels',) and state['popups']==[[('header',''),('body',K('STATUS_FAILED')),'launch']]
   assert logged()==(['CvGameLabelsScreen, setStatus','CvGameLabelsScreen, onApply','CvGameLabelsScreen, setStatus'] if said else ['CvGameLabelsScreen, onApply']) and tab.status()==K('STATUS_WAITING')
   # (a callback that arrives in a game for a tab that was drawn at the main menu: nothing is done, as ever)
   game=state['game']=Game();tab,drawn=draw(make=make);state['menu']=False;type_in(tab,'A','B','C');state['popups']=[];state['printed']=[]
   for name in OWN[1:]:
    game.calls=[];assert entry[name](name)==1 and game.calls==[] and game.typed is None and tab.boxes()==['A','B','C']
   assert not state['popups'] and logged()==where('setStatus','setStatus','setStatus') and not broken;state['menu']=True
  # A tab control that switches nothing off (setEnabled raises; BUG's tabs are the only precedent for that call). In
  # a running game the draw goes on all the same: the whole tab is there, every widget of it, with the row for the
  # Exit button last; the four boxes stay boxes that can be typed into, which nothing reads (the tab has no button);
  # and each box that could not be switched off is a line of the log.
  game=state['game']=Game();game.record=(['R','',' M '],2);state['popups']=[];state['printed']=[];tab,drawn=draw(menu=False,make=NoSwitch)
  assert drawn is True and tab.order==RUNNING and tab.order[-1]=='LowerHBox' and tab.widgets['LowerHBox']['kind']=='hbox' and tab.texts('edit')==['R','',' M ',K('SCOPE_ALL')] and tab.status()==K('STATUS_READ_ONLY')
  assert [tab.widgets[name]['enabled'] for name in tab.kinds('edit')]==[True]*4 and tab.enabling==[(name,False) for name in tab.kinds('edit')] and not state['popups']
  assert len(state['printed'])==4 and all(line.startswith('CvGameLabelsScreen, attachBox, setEnabled: Traceback') and 'the tab control switches nothing off' in line for line in state['printed'])
  for name in OWN[1:]:
   game.calls=[];assert entry[name](name)==1 and game.calls==[] and tab.texts('edit')==['R','',' M ',K('SCOPE_ALL')]
  # At the main menu nothing is switched off: the draw and all three buttons make no call of setEnabled, on a tab
  # control that could not take one and on one that could, also when the tab has its second line.
  for make in (NoSwitch,Tab):
   game=state['game']=Game();game.outcome=3;state['popups']=[];state['printed']=[];tab,drawn=draw(make=make);assert drawn and len(tab.order)==22 and tab.enabling==[]
   type_in(tab,'A','B','C');assert press(tab,'GameLabelsApplyButton')==1 and game.typed==(['A','B','C'],0) and tab.status()==K('STATUS_APPLIED') and tab.widgets['GameLabelsOutcome']['text']==''
   assert press(tab,'GameLabelsLastUsedButton')==1 and tab.status()==K('STATUS_WAITING') and press(tab,'GameLabelsDefaultsButton')==1 and tab.status()==K('STATUS_NONE') and game.typed is None
   assert tab.enabling==[] and not state['printed'] and not state['popups'] and not broken
  # (no message box can be made: the rest is as before)
  game=state['game']=Game();tab,drawn=draw();game.fail='applyGameLabels';del fakes['Popup'].PyPopup;state['printed']=[]
  assert press(tab,'GameLabelsApplyButton')==1 and tab.status()==K('STATUS_FAILED') and len(state['printed'])==2 and state['printed'][1].startswith('CvGameLabelsScreen, showFailure: ');fakes['Popup'].PyPopup=PyPopup
  # The drop-down's callback with what is no entry: the first entry, as the DLL counts it; with what it cannot take
  # (nothing at all, one value or three, a value that is no number): XANA: 01-01-2027 (Claude) the callback gives 1
  # as ever and nothing is raised, the entry that is kept stays, and a line goes to the log (before that day such a
  # call left no trace). Apply then hands over the entry that was kept.
  game=state['game']=Game();tab,drawn=draw();assert choose(tab,2)==1 and screen.getScreen().iScope==2
  assert entry[OWN[0]]((7,'GameLabelsScope'))==1 and screen.getScreen().iScope==0 and entry[OWN[0]]((2,'GameLabelsScope'))==1 and screen.getScreen().iScope==2
  state['popups']=[];state['printed']=[];game.calls=[]
  for count,garbage in enumerate([None,(1,'GameLabelsScope','more'),('two','GameLabelsScope'),(1,),'ab1',('0x1','GameLabelsScope'),(None,'GameLabelsScope'),7],1):
   assert entry[OWN[0]](garbage)==1 and screen.getScreen().iScope==2 and tab.widgets['GameLabelsScope']['value']==2,garbage
   assert len(state['printed'])==count and state['printed'][-1].startswith('CvGameLabelsScreen, onScope: Traceback') and not game.calls,garbage
  assert press(tab,'GameLabelsApplyButton')==1 and game.calls[0]==('applyGameLabels','','S1',' Cup ',2) and game.typed==(['','S1',' Cup '],2) and tab.status()==K('STATUS_APPLIED') and not state['popups'] and not broken
  game.typed=None
  # (a scope of the DLL that is no entry, when the tab is drawn: the first entry is shown and kept)
  game.xml_scope=7;tab,drawn=draw();assert drawn and tab.widgets['GameLabelsScope']['value']==0 and screen.getScreen().iScope==0 and not broken
  game.xml_scope=-1;tab,drawn=draw();assert drawn and tab.widgets['GameLabelsScope']['value']==0 and screen.getScreen().iScope==0 and not broken;game.xml_scope=0
  # A draw that fails before anything is attached (the DLL, the text system or the interface refuses): the module
  # says so, the tab control is untouched, a line goes to the log, and the object still stands for the tab that was
  # drawn before.
  before_tab=tab;state['printed']=[]
  for fail in ['getGameLabel','getGameLabelScope','isGameLabelsPending','getGameLabelOutcome']:
   game.fail=fail;failed,drawn=draw();assert drawn is False and failed.order==[] and screen.getScreen().tab is before_tab,fail
  def no_text(self,key,arguments): raise RuntimeError('the text system fails')
  game.fail=None;real=Translator.getText;Translator.getText=no_text
  failed,drawn=draw();assert drawn is False and failed.order==[] and len(state['printed'])==5 and all(line.startswith('CvGameLabelsScreen, drawTab: ') for line in state['printed'])
  Translator.getText=real
  def no_menu(self): raise RuntimeError('the interface fails')
  real=Interface.isInMainMenu;Interface.isInMainMenu=no_menu
  failed,drawn=draw();assert drawn is False and failed.order==[] and len(state['printed'])==6 and screen.getScreen().tab is before_tab
  Interface.isInMainMenu=real
  # (a tab control that refuses a widget: the module says that the tab is not whole, and CvOptionsScreen.py then attaches no Exit button)
  class Refusing(Tab):
   def attachHBox(self,parent,name): raise RuntimeError('the tab control fails')
  state['menu']=True;failed=Refusing();assert screen.drawTab(failed,'GameLabelsForm','GameLabels') is False and 'LowerHBox' not in failed.widgets and not broken
  # A callback when the module cannot be imported, and before any tab was drawn: nothing is raised.
  screen.g_screen=None;assert [entry[name]('x') for name in OWN[1:]]==[1,1,1] and screen.getScreen().tab is None
  del sys.modules['CvGameLabelsScreen'];sys.modules['CvGameLabelsScreen']=None
  assert [entry[name]((1,'x')) for name in OWN]==[0,0,0,0]
 finally:
  for name,module in saved.items():
   if module is None: sys.modules.pop(name,None)
   else: sys.modules[name]=module
 # XANA: 01-01-2027 (Claude) The three pieces of CvOptionsScreen.py, run likewise: as functions of a class of the
 # test's, against stand-ins for the tab control, the DLL, the text system, CvUtil and the two modules that the tab
 # item asks for. The tab item is attached if the new module can be imported, the DLL has the labels and the callback
 # file has the tab's callbacks; the draw then asks the module, and attaches an Exit button if the module says that
 # the whole tab is there. A tab that is left out leaves one line that says why: that the DLL or the callback file
 # lacks its functions, or what was raised, with its traceback. And nothing gets out of the two pieces that
 # interfaceScreen runs, also when the line cannot be written or the traceback module cannot be imported: the four
 # stock tabs are drawn after the first piece and before the second.
 piece_source='class Screen:\n\tdef tabItem(self):\n'+pieces[0][1]+'\tdef draws(self):\n'+pieces[1][1]+pieces[2][1]+'\tdef attachExitButton(self, tab):\n\t\tself.exits.append(tab)\n'
 class TabItems:
  def __init__(self): self.items=[];self.fail=False
  def attachTabItem(self,form,title):
   if self.fail: raise RuntimeError('the tab control attaches no item')
   self.items.append((form,title))
 class NewDLL:
  def getGameLabel(self,iLabel,iSource): return ''
 class OldDLL: pass
 class Text:
  def getText(self,key,arguments): assert arguments==();return '<%s>'%key
 world=dict(dll=NewDLL,printed=[],drawn=[],whole=True,mute=False)
 def the_dll(): return world['dll']()
 def print_line(text):
  assert type(text) is str
  if world['mute']: raise RuntimeError('nothing can be printed')
  world['printed'].append(text)
 def draw_tab(tab,form,prefix):
  world['drawn'].append((tab,form,prefix))
  if world['whole'] is None: raise RuntimeError('the module fails')
  return world['whole']
 util=types.ModuleType('CvUtil');util.pyPrint=print_line
 labels_module=types.ModuleType('CvGameLabelsScreen');labels_module.drawTab=draw_tab
 new_callbacks=types.ModuleType('CvOptionsScreenCallbackInterface');old_callbacks=types.ModuleType('CvOptionsScreenCallbackInterface');old_callbacks.DummyCallback=lambda argsList:1
 for name in OWN+['DummyCallback']: setattr(new_callbacks,name,lambda argsList:1)
 # (a callback file that has the tab's other three callbacks and not the one that is asked for is none that exists:
 # the four stand together at the end of the file; it counts as the old file)
 part_callbacks=types.ModuleType('CvOptionsScreenCallbackInterface')
 for name in OWN[:1]+OWN[2:]: setattr(part_callbacks,name,lambda argsList:1)
 space={'CyGame':the_dll,'localText':Text(),'CvUtil':util};exec(compile(piece_source,'the pieces of CvOptionsScreen.py','exec'),space)
 def options_screen(labels=labels_module,callbacks=new_callbacks,dll=NewDLL):
  sys.modules['CvGameLabelsScreen']=labels;sys.modules['CvOptionsScreenCallbackInterface']=callbacks;world.update(dll=dll,printed=[],drawn=[])
  made=space['Screen']();made.pTabControl=TabItems();made.exits=[];return made
 LEFT_OUT="CvOptionsScreen, Game Labels tab, left out: the DLL or CvOptionsScreenCallbackInterface.py does not have the tab's functions"
 kept_modules=dict((name,sys.modules.get(name)) for name in ('CvGameLabelsScreen','CvOptionsScreenCallbackInterface','traceback'))
 try:
  # Everything is there: the tab item, then the draw with the tab control, the form and the prefix, and the Exit button.
  made=options_screen();made.tabItem();assert made.bGameLabelsTab is True and made.pTabControl.items==[('GameLabelsForm','<TXT_KEY_GAME_LABELS_TAB>')] and not world['printed']
  made.draws();assert world['drawn']==[(made.pTabControl,'GameLabelsForm','GameLabels')] and made.exits==[made.pTabControl] and not world['printed']
  # (the module says that the tab is not whole: no Exit button, and no line - the module has logged why)
  world['whole']=False;made=options_screen();made.tabItem();made.draws();assert len(world['drawn'])==1 and made.exits==[] and not world['printed'];world['whole']=True
  # An older DLL, or the callback file as it was before the tab (or without the callback that is asked for): no tab
  # item, no draw, and one line that says so.
  for dll,callbacks in [(OldDLL,new_callbacks),(NewDLL,old_callbacks),(NewDLL,part_callbacks),(OldDLL,old_callbacks)]:
   made=options_screen(callbacks=callbacks,dll=dll);made.tabItem();assert made.bGameLabelsTab is False and made.pTabControl.items==[] and world['printed']==[LEFT_OUT],(dll,callbacks)
   made.draws();assert world['drawn']==[] and made.exits==[] and world['printed']==[LEFT_OUT]
  # Something is raised at the tab item: one of the two modules cannot be imported (a file that is missing, or one
  # that Python 2.4 cannot read), the DLL fails, the tab control attaches no item. No tab, no draw, and one line
  # with the traceback.
  def raised(made,where,what):
   assert made.bGameLabelsTab is False and made.pTabControl.items==[] and len(world['printed'])==1 and what in world['printed'][0],world['printed']
   assert world['printed'][0].startswith('CvOptionsScreen, Game Labels tab, %s: Traceback (most recent call last):'%where),world['printed']
   made.draws();assert world['drawn']==[] and made.exits==[] and len(world['printed'])==1
  made=options_screen(labels=None);made.tabItem();raised(made,'the tab item','CvGameLabelsScreen')
  made=options_screen(callbacks=None);made.tabItem();raised(made,'the tab item','CvOptionsScreenCallbackInterface')
  def no_dll(): raise RuntimeError('the DLL fails')
  space['CyGame']=no_dll;made=options_screen();made.tabItem();raised(made,'the tab item','the DLL fails');space['CyGame']=the_dll
  made=options_screen();made.pTabControl.fail=True;made.tabItem();raised(made,'the tab item','the tab control attaches no item')
  # Something is raised at the draw (the module's function itself, or the Exit button): the tab item stays, nothing
  # gets out, and one line with the traceback.
  world['whole']=None;made=options_screen();made.tabItem();assert made.bGameLabelsTab is True;made.draws();world['whole']=True
  assert len(world['drawn'])==1 and made.exits==[] and len(world['printed'])==1 and world['printed'][0].startswith('CvOptionsScreen, Game Labels tab, the draw: Traceback') and 'the module fails' in world['printed'][0]
  made=options_screen();made.tabItem();made.exits=None;made.draws();assert len(world['drawn'])==1 and len(world['printed'])==1 and world['printed'][0].startswith('CvOptionsScreen, Game Labels tab, the draw: Traceback')
  made=options_screen(labels=None);made.bGameLabelsTab=True;made.draws();assert len(world['printed'])==1 and 'CvGameLabelsScreen' in world['printed'][0]   # (the module is gone between the two pieces)
  # The line itself cannot be written, or the traceback module cannot be imported: nothing gets out all the same,
  # and the tab is left out as before.
  for mute,no_traceback in [(True,False),(False,True),(True,True)]:
   world['mute']=mute
   if no_traceback: sys.modules['traceback']=None
   made=options_screen(callbacks=old_callbacks);made.tabItem();assert made.bGameLabelsTab is False and made.pTabControl.items==[] and world['printed']==([] if mute else [LEFT_OUT])
   made=options_screen(labels=None);made.tabItem();assert made.bGameLabelsTab is False and made.pTabControl.items==[] and world['printed']==[]
   made=options_screen();made.pTabControl.fail=True;made.tabItem();assert made.bGameLabelsTab is False and world['printed']==[]
   world['whole']=None;made=options_screen();made.tabItem();made.draws();assert made.bGameLabelsTab is True and made.exits==[] and world['printed']==[];world['whole']=True
   made.logGameLabelsFailure('asked by the test')
   world['mute']=False;sys.modules['traceback']=kept_modules['traceback']
 finally:
  for name,module in kept_modules.items():
   if module is None: sys.modules.pop(name,None)
   else: sys.modules[name]=module
 print('the Game Labels tab: its text, its callbacks and text keys, and a run of its module and of the pieces of the Options screen against stand-ins for the game')
 return entries   # XANA: 01-02-2027 (Claude) The texts, for the checks of the popup "Game Details", which shows some of them (game_details_popup_checks)
# XANA: 01-01-2027 Game labels typed in the game (Claude)
# XANA: 01-02-2027 Game labels changed in the running game (Claude)
# What can be typed into the box of the scope in the popup "Game Details", and the scope that it names (0 SEASON, 1
# SERIES, 2 ALL, as Seed::ScopeTypes numbers them; -1: no scope, which means the scope that the popup shows). One list
# for two programs: test.cpp, where the real CvGame::getGameLabelScopeTyped answers, and popup_test.cpp, where the
# popup's OK hands the box to a stand-in of that function which follows the same rule.
SCOPE_WORDS=r'''	{ L"SEASON", 0 }, { L"SERIES", 1 }, { L"ALL", 2 }, { L"season", 0 }, { L"series", 1 }, { L"all", 2 }, { L"Season", 0 }, { L"sErIeS", 1 }, { L"aLl", 2 },
	{ L"  ALL", 2 }, { L"series   ", 1 }, { L" SeaSon ", 0 }, { L"   aLL   ", 2 },
	{ L"", -1 }, { L" ", -1 }, { L"      ", -1 }, { L"0", -1 }, { L"1", -1 }, { L"2", -1 }, { L"-1", -1 }, { L"3", -1 },
	{ L"SEASONS", -1 }, { L"SEASO", -1 }, { L"SERIE", -1 }, { L"AL", -1 }, { L"ALLL", -1 }, { L"A LL", -1 }, { L"SEA SON", -1 }, { L"ALL SERIES", -1 }, { L"SERIES,ALL", -1 },
	{ L"NONE", -1 }, { L"EVERYTHING", -1 }, { L"Saison", -1 }, { L"S\u00c9RIES", -1 }, { L"\tALL", -1 }, { L"ALL\n", -1 }, { L"ALL.", -1 }, { L"\"ALL\"", -1 }, { L"SCOPE_ALL", -1 }, { L"@LL", -1 }, { L"`ll", -1 }, { L"[ALL]", -1 }'''
POPUP_TEST=r'''// XANA: 01-02-2027 Game labels changed in the running game (Claude)
// The popup "Game Details" with the labels of the running game: CvDLLButtonPopup::launchAdminPopup and the case
// BUTTONPOPUP_ADMIN of CvDLLButtonPopup::OnOkClicked, cut out of
// CvDLLButtonPopup.cpp as the file has them. No host test compiles that file. What stands around the cut here is the
// DLL's own text wherever a conversion or a const could matter: the string classes of CvString.h, PopupReturn of
// CvPopupReturn.h with its functions of CvPopupReturn.cpp (vector::at and all), and the declarations of every function
// that the cut calls, line by line from CvDLLInterfaceIFaceBase.h, CvDLLUtilityIFaceBase.h, CvGlobals.h, CvInitCore.h,
// CvGame.h and CvDLLButtonPopup.h (the driver cuts them out when it runs, so none can go stale). The test's own: the
// host's part of what the precompiled header brings, a screen that writes every call of the popup down, and a game
// whose six functions are spies (the real ones are compiled and tested in test.cpp).
// Not tested: the EXE, which builds the popup from these calls and fills the PopupReturn when OK is clicked. What
// the test assumes of it is said where it is assumed.
// The file is compiled twice. With NULL_BOXES, a PopupReturn of the test's own stands in the place of the DLL's: one
// that can say "seven edit boxes" and still hand out no text for one of them, or say "six" and hand out seven
// texts, neither of which the DLL's class ever does (its boxes are strings, and their number is the number that it
// says). The case of OK asks for the number and tests each of its four boxes all the same, as the stock code
// tests its boxes, and only such a PopupReturn can show that each of the five tests is there.
#include <cassert>
#include <cctype>
#include <cstdarg>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <strings.h>
#include <vector>
#include "CvSeedData.h" // (the DLL's header as it is: Seed::ScopeTypes)
typedef wchar_t wchar; typedef unsigned int uint; typedef const char* LPCSTR; typedef const wchar_t* LPCWSTR;
#define _USRDLL
#define DllExport
#define __inline inline
#define SAFE_DELETE_ARRAY(p) { if ((p) != NULL) { delete[] (p); (p) = NULL; } }
#define stricmp strcasecmp
#define strnicmp strncasecmp
#define FAssert(expr) ((void)0)
class FDataStreamBase; class CvPopup {}; class CvGame; class PopupReturn;
// (the names that the cut uses, and the order of the two that the test prints; the numbers are not the DLL's)
enum WidgetTypes { WIDGET_PLOT_LIST, WIDGET_GENERAL };
enum PopupControlLayout { POPUP_LAYOUT_LEFT, POPUP_LAYOUT_CENTER, POPUP_LAYOUT_RIGHT, POPUP_LAYOUT_STRETCH };
enum PopupStates { POPUPSTATE_IMMEDIATE, POPUPSTATE_QUEUED, POPUPSTATE_MINIMIZED };
enum JustificationTypes { DLL_FONT_LEFT_JUSTIFY = 1<<0, DLL_FONT_RIGHT_JUSTIFY = 1<<1, DLL_FONT_CENTER_JUSTIFY = 1<<2 };
enum ButtonPopupTypes { BUTTONPOPUP_TEXT, BUTTONPOPUP_ADMIN = 22 };
class CvPopupInfo { public: ButtonPopupTypes getButtonPopupType() const { return BUTTONPOPUP_ADMIN; } };
// From here to "pop": the DLL's text. (What g++ says about it with the warnings that this file is compiled with is
// not this test's business: MSVC compiles those files as they are.)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wconversion"
#pragma GCC diagnostic ignored "-Wextra"
#pragma GCC diagnostic ignored "-Wignored-qualifiers"
#line 1 "CvString.h (cut)"
/*@STRINGS@*/
#ifndef NULL_BOXES
#line 1 "CvPopupReturn.h (cut)"
/*@RETURN_H@*/
#line 1 "CvPopupReturn.cpp (cut)"
/*@RETURN_CPP@*/
#endif
#pragma GCC diagnostic pop
#ifdef NULL_BOXES
#line 1 "popup_test.cpp (a PopupReturn that lacks a text)"
// What the case BUTTONPOPUP_ADMIN asks of a PopupReturn, with the DLL's signatures. A box within the size can be NULL,
// and the size that it says (iSays, if that is not below 0) need not be the number of its boxes.
class PopupReturn { public: std::vector<const wchar*> aszBoxes; int iCheats, iSays;
	PopupReturn() : iCheats(0), iSays(-1) {}
	const wchar *getEditBoxString(int iGroup = 0) const { return iGroup < static_cast<int>(aszBoxes.size()) ? aszBoxes[static_cast<size_t>(iGroup)] : NULL; }
	int getEditboxSize() const { return iSays >= 0 ? iSays : static_cast<int>(aszBoxes.size()); }
	int getCheckboxBitfield(int iGroup = 0) const { if (iGroup != 2) throw std::out_of_range("a group of check boxes that the popup does not have"); return iCheats; }
};
#endif
#line 1 "popup_test.cpp (the stand-ins)"
// CvString.cpp converts with swprintf and sprintf ("%S"), which the host's library reads differently. Letter by
// letter here, which is the same for ASCII; a label is ASCII (CvGame::getGameLabel).
void CvWString::Copy(const char* s) { clear(); if (s != NULL) for (; *s != '\0'; s++) push_back(static_cast<wchar_t>(static_cast<unsigned char>(*s))); }
void CvString::Copy(const wchar* w) { clear(); if (w != NULL) for (; *w != L'\0'; w++) push_back(static_cast<char>(*w)); }
// The classes of the DLL that the cut asks, each with the declarations of the DLL's header and nothing else
class CvDLLInterfaceIFaceBase { public: virtual ~CvDLLInterfaceIFaceBase() {}
/*@INTERFACE@*/
};
class CvDLLUtilityIFaceBase { public: virtual ~CvDLLUtilityIFaceBase() {}
/*@UTILITY@*/
};
class CvInitCore { public:
/*@INITCORE@*/
	CvWString m_szGameName, m_szAdminPassword;
};
class CvGame { public:
/*@GAME@*/
};
class CvGlobals { public:
/*@GLOBALS@*/
};
/*@DEFINES@*/
class CvDLLButtonPopup { public: CvDLLButtonPopup(CvDLLInterfaceIFaceBase& kUI) : m_kUI(kUI) {} virtual ~CvDLLButtonPopup() {}
/*@POPUP_H@*/
};

// The test's world
static std::string g_log; // every call of the popup's interface, of the utility interface, of getGameLabelScopeTyped and of relabelGame, a line each
static bool g_bLabels = false, g_bOpen = false, g_bMulti = false;
static int g_iShown = 0, g_iCheat = 0, g_iAnswer = 0;
static int g_aiAsked[5]; // hasGameLabels, canRelabelGame, getGameLabel, getGameLabelScopeShown, getGameLabelScopeTyped
static const char* g_aszRecord[3] = { "League", "Season 1", "" };
static const char* const WORDS[3] = { "SEASON", "SERIES", "ALL" }; // (the words of the XML, in the order of Seed::ScopeTypes)
static std::string num(int i) { std::ostringstream s; s << i; return s.str(); }
static std::string narrow(const wchar_t* w) { if (w == NULL) return "NULL"; std::string s; for (; *w != L'\0'; w++) s += (*w < 128 ? static_cast<char>(*w) : '#'); return s; }
// The game: what it is recorded with is source 3. Every other source answers with something else, which a test would see.
bool CvGame::hasGameLabels() const { g_aiAsked[0]++; return g_bLabels; }
bool CvGame::canRelabelGame() const { g_aiAsked[1]++; return g_bOpen; }
CvString CvGame::getGameLabel(int iLabel, int iSource) const
{ g_aiAsked[2]++; if (iSource != 3 || iLabel < 0 || iLabel > 2) return CvString(("source " + num(iSource) + " label " + num(iLabel)).c_str()); return CvString(g_aszRecord[iLabel]); }
// The scope that the game shows is whatever the test says. (The real function answers the scope on record, or else the
// XML's: test.cpp. Here a case "without a scope on record" is one in which the test says the scope of the XML.)
int CvGame::getGameLabelScopeShown() const { g_aiAsked[3]++; return g_iShown; }
// The scope that a typed word names, by the rule of the real function, which test.cpp compiles and runs on the very
// words of the cases here (SCOPE_WORDS): the text without the blanks at its ends, compared with the three words of the
// XML without regard to capital and small letters; for anything else the scope that is shown. The box that it is
// handed goes into the log. It is never to be handed a box that is not there.
int CvGame::getGameLabelScopeTyped(const wchar_t* szScope) const
{
	g_aiAsked[4]++; g_log += "typed(" + narrow(szScope) + ")\n";
	if (szScope == NULL) return -99;
	std::string s = narrow(szScope);
	while (!s.empty() && s[0] == ' ') s.erase(0, 1);
	while (!s.empty() && s[s.size() - 1] == ' ') s.erase(s.size() - 1);
	for (size_t i = 0; i < s.size(); i++) if (s[i] >= 'a' && s[i] <= 'z') s[i] = static_cast<char>(s[i] - 'a' + 'A');
	for (int i = 0; i < 3; i++) if (s == WORDS[i]) return i;
	return g_iShown;
}
bool CvGame::isGameMultiPlayer() const { return g_bMulti; }
int CvGame::relabelGame(const wchar_t* szSeries, const wchar_t* szSeason, const wchar_t* szMatch, int iScope)
{ g_log += "relabelGame(" + narrow(szSeries) + "|" + narrow(szSeason) + "|" + narrow(szMatch) + "|" + num(iScope) + ")\n"; return g_iAnswer; }
static CvGame g_game; static CvInitCore g_core;
// The utility interface: a text is its key, and an md5 is its text in brackets
class Utility : public CvDLLUtilityIFaceBase { public:
	int getChtLvl() { return g_iCheat; }
	void setChtLvl(int iLevel) { g_log += "setChtLvl(" + num(iLevel) + ")\n"; g_iCheat = iLevel; }
	void sendGameInfo(const CvWString& szGameName, const CvWString& szAdminPassword) { g_log += "sendGameInfo(" + narrow(szGameName.c_str()) + "|" + narrow(szAdminPassword.c_str()) + ")\n"; }
	CvWString getText(CvWString szIDTag, ...) { return szIDTag; }
	char* md5String(char* szString) { static char s_szHash[200]; sprintf(s_szHash, "[%.150s]", szString); return s_szHash; }
};
static Utility g_utility;
inline CvGlobals const& CvGlobals::getConstInstance() { static CvGlobals s_kGlobals; return s_kGlobals; }
CvGame& CvGlobals::getGame() const { return g_game; }
CvInitCore& CvGlobals::getInitCore() const { return g_core; }
CvDLLUtilityIFaceBase* CvGlobals::getDLLIFace() const { return &g_utility; }
// The screen: every call as a line, with a mark on an argument that is not what the stock popup passes or leaves to
// the default of the DLL's header. It also keeps what the popup would show: the text of each edit box and the
// ticks of each group of check boxes.
class Screen : public CvDLLInterfaceIFaceBase { public:
	std::vector<int> aiEditGroups, aiBoxGroups, aiBoxes; std::vector<std::wstring> aszEdits; bool bLaunched;
	Screen() : bLaunched(false) {}
	void say(std::string const& s) { assert(!bLaunched); g_log += s + "\n"; } // (nothing is added to a popup that is launched)
	void popupSetHeaderString(CvPopup*, CvWString szText, uint uiFlags) { say("header(" + narrow(szText) + ")" + (uiFlags != DLL_FONT_CENTER_JUSTIFY ? " FLAGS" : "")); }
	void popupSetBodyString(CvPopup*, CvWString szText, uint uiFlags, char *szName, CvWString szHelpText)
	{ say("body(" + narrow(szText) + ")" + (uiFlags != DLL_FONT_LEFT_JUSTIFY || szName != NULL || !szHelpText.empty() ? " ARGUMENTS" : "")); }
	void popupLaunch(CvPopup*, bool bCreateOkButton, PopupStates bState, int iNumPixelScroll)
	{ say(std::string("launch(") + (bCreateOkButton ? "OK" : "no OK") + (bState == POPUPSTATE_IMMEDIATE ? "|immediate)" : "|STATE)") + (iNumPixelScroll != 0 ? " SCROLL" : "")); bLaunched = true; }
	void popupAddSeparator(CvPopup*, int iSpace) { say(std::string("separator") + (iSpace != 0 ? " SPACE" : "")); }
	void popupCreateEditBox(CvPopup*, CvWString szDefaultString, WidgetTypes eWidgetType, CvWString szHelpText, int iGroup,
		PopupControlLayout ctrlLayout, unsigned int preferredCharWidth, unsigned int maxCharCount)
	{
		say("edit(" + num(iGroup) + "|" + narrow(szDefaultString) + "|" + narrow(szHelpText) + "|" + num(static_cast<int>(maxCharCount)) + ")"
				+ (eWidgetType != WIDGET_GENERAL || ctrlLayout != POPUP_LAYOUT_STRETCH || preferredCharWidth != 0 ? " ARGUMENTS" : ""));
		aiEditGroups.push_back(iGroup); aszEdits.push_back(szDefaultString);
	}
	void popupEnableEditBox(CvPopup*, int iGroup, bool bEnable) { say("enable(" + num(iGroup) + (bEnable ? "|on)" : "|off)")); }
	void popupCreateCheckBoxes(CvPopup*, int iNumBoxes, int iGroup, WidgetTypes eWidgetType, PopupControlLayout ctrlLayout)
	{
		say("boxes(" + num(iNumBoxes) + "|" + num(iGroup) + ")" + (eWidgetType != WIDGET_GENERAL || ctrlLayout != POPUP_LAYOUT_CENTER ? " ARGUMENTS" : ""));
		aiBoxGroups.push_back(iGroup); aiBoxes.push_back(0);
	}
	void popupSetCheckBoxText(CvPopup*, int iCheckBoxID, CvWString szText, int iGroup, CvWString szHelpText)
	{ say("text(" + num(iCheckBoxID) + "|" + narrow(szText) + "|" + num(iGroup) + ")" + (!szHelpText.empty() ? " HELP" : "")); }
	void popupSetCheckBoxState(CvPopup*, int iCheckBoxID, bool bChecked, int iGroup)
	{
		say("tick(" + num(iCheckBoxID) + (bChecked ? "|on|" : "|off|") + num(iGroup) + ")");
		for (size_t i = 0; i < aiBoxGroups.size(); i++)
			if (aiBoxGroups[i] == iGroup) { if (bChecked) aiBoxes[i] |= (1 << iCheckBoxID); else aiBoxes[i] &= ~(1 << iCheckBoxID); return; }
		assert(false); // a tick for a group that was not made
	}
};

// Opens the popup for the game as the globals above describe it. Returns what the screen was asked, call by call.
static std::string opened(Screen& kScreen)
{
	g_log.clear(); for (int i = 0; i < 5; i++) g_aiAsked[i] = 0;
	CvDLLButtonPopup kPopup(kScreen); CvPopup kWindow; CvPopupInfo kInfo;
	assert(kPopup.launchAdminPopup(&kWindow, kInfo) && kScreen.bLaunched);
	// No number is that of two widgets, whatever their kinds are
	std::vector<int> aiGroups(kScreen.aiEditGroups); aiGroups.insert(aiGroups.end(), kScreen.aiBoxGroups.begin(), kScreen.aiBoxGroups.end());
	for (size_t i = 0; i < aiGroups.size(); i++) for (size_t j = i + 1; j < aiGroups.size(); j++) assert(aiGroups[i] != aiGroups[j]);
	// One set of check boxes in the whole popup, the one of "Allow Debug Tools" that a single-player game has always
	// had, and none in a game of several players: nothing of the labels is a check box. (No popup of the DLL or of
	// the game's Python has two sets, and Assets/Python/pyHelper/Popup.py says "only 1 set allowed per popup".)
	assert(kScreen.aiBoxGroups.size() == (g_bMulti ? 0u : 1u) && (g_bMulti || kScreen.aiBoxGroups[0] == 2));
	assert(g_aiAsked[4] == 0); // (nothing is typed yet)
	return g_log;
}
static std::string opened() { Screen kScreen; return opened(kScreen); }
#ifndef NULL_BOXES
// What the EXE hands to OnOkClicked, as this test assumes it: the text of each edit box under the number of its
// group, and the ticks of each group of check boxes as bits (box 0 is bit 0) under the number of its group; the
// lists are as long as the highest number needs (the DLL's own setters, which is all that the DLL shows of it).
static void filled(PopupReturn& kReturn, Screen const& kScreen)
{
	for (size_t i = 0; i < kScreen.aiEditGroups.size(); i++) kReturn.setEditBoxString(kScreen.aszEdits[i].c_str(), kScreen.aiEditGroups[i]);
	for (size_t i = 0; i < kScreen.aiBoxGroups.size(); i++) kReturn.setCheckboxBitfield(kScreen.aiBoxes[i], kScreen.aiBoxGroups[i]);
}
#endif
// OK is clicked. Returns what the utility interface and the game were asked; nothing may be thrown. OK asks the game
// for the scope of the typed word and for the change, and for nothing else: not whether it has labels (relabelGame
// answers for a game without them, and nothing of the game's database is to be asked before relabelGame has looked
// at the thread), not the gate, not a label and not the scope that is shown.
static std::string clicked(PopupReturn& kReturn)
{
	g_log.clear(); for (int i = 0; i < 5; i++) g_aiAsked[i] = 0;
	Screen kScreen; CvDLLButtonPopup kPopup(kScreen); CvPopupInfo kInfo;
	try { kPopup.OnOkClicked(NULL, &kReturn, kInfo); }
	catch (std::exception const& kError) { g_log += std::string("THROWN: ") + kError.what() + "\n"; }
	catch (...) { g_log += "THROWN\n"; }
	assert(!kScreen.bLaunched && g_aiAsked[0] == 0 && g_aiAsked[1] == 0 && g_aiAsked[2] == 0 && g_aiAsked[3] == 0 && g_aiAsked[4] <= 1);
	return g_log;
}
static bool same(std::string const& szGot, std::string const& szWant, int iLine)
{
	if (szGot == szWant) return true;
	std::cout << "popup_test.cpp:" << iLine << ": got\n" << szGot << "wanted\n" << szWant; return false;
}
#define SAME(got, want) assert(same(got, want, __LINE__))
static void game(bool bLabels, bool bOpen, int iShown, bool bMulti = false) { g_bLabels = bLabels; g_bOpen = bOpen; g_iShown = iShown; g_bMulti = bMulti; }
// A word that can be typed into the box of the scope, and the scope that it names (-1: none, which is the scope that
// the popup shows). The driver puts the same list into test.cpp, where the real CvGame::getGameLabelScopeTyped answers.
struct ScopeWord { const wchar_t* szTyped; int iScope; };
static ScopeWord const SCOPE_WORDS[] = {
/*@SCOPE_WORDS@*/
};

#line 1 "CvDLLButtonPopup.cpp (cut: OnOkClicked, its head and the case BUTTONPOPUP_ADMIN)"
/*@OK@*/
#line 1 "CvDLLButtonPopup.cpp (cut: launchAdminPopup)"
/*@LAUNCH@*/
#line 1 "popup_test.cpp (the cases)"
int main()
{
	g_core.m_szGameName = L"My game"; g_core.m_szAdminPassword = L"[secret]";
	const std::string SENT = "setChtLvl(0)\nsendGameInfo(My game|[secret])\n";
#ifdef NULL_BOXES
	// A PopupReturn that says "seven edit boxes" and has no text for one of the four boxes of the labels: the game is
	// asked nothing, not for the scope of a word either, and what OK has always done is done. With all four there,
	// it is asked (so the cases before it are not silent for another reason).
	for (int iMissing = 3; iMissing <= 7; iMissing++)
	{
		game(true, true, Seed::SCOPE_SERIES); (void)opened(); PopupReturn kReturn;
		const wchar* const aszBoxes[7] = { L"My game", L"*****", L"", L"Cup", L"Spring", L"Final", L"all" };
		for (int i = 0; i < 7; i++) kReturn.aszBoxes.push_back(i == iMissing ? NULL : aszBoxes[i]);
		assert(kReturn.getEditboxSize() == 7);
		for (int i = 0; i < 7; i++) assert((kReturn.getEditBoxString(i) == NULL) == (i == iMissing));
		SAME(clicked(kReturn), SENT + (iMissing < 7 ? "" : "typed(all)\nrelabelGame(Cup|Spring|Final|2)\n"));
		assert(g_aiAsked[4] == (iMissing < 7 ? 0 : 1));
		// A PopupReturn that has all seven texts and says that it has fewer boxes, or more: asked only from seven on.
		if (iMissing == 7) for (kReturn.iSays = 0; kReturn.iSays <= 9; kReturn.iSays++)
			SAME(clicked(kReturn), SENT + (kReturn.iSays < 7 ? "" : "typed(all)\nrelabelGame(Cup|Spring|Final|2)\n"));
	}
	std::cout << "the popup Game Details, cut out of CvDLLButtonPopup.cpp, with a PopupReturn that lacks the text of one box or says that it has fewer than seven: the game is asked nothing\n";
	return 0;
#else
	// ---- What the popup shows ----
	const std::string NAME = "header(TXT_KEY_POPUP_GAME_DETAILS)\nbody(TXT_KEY_MAIN_MENU_GAME_NAME)\nedit(0|My game|TXT_KEY_MAIN_MENU_GAME_NAME|32)\nseparator\n"
			"body(TXT_KEY_POPUP_ADMIN_PASSWORD)\nedit(1|*****|TXT_KEY_POPUP_ADMIN_PASSWORD|32)\nseparator\n";
	const std::string CHEATS = "boxes(1|2)\ntext(0|TXT_KEY_POPUP_ADMIN_ALLOW_CHEATS|2)\ntick(0|off|2)\n", CHEATING = "boxes(1|2)\ntext(0|TXT_KEY_POPUP_ADMIN_ALLOW_CHEATS|2)\ntick(0|on|2)\n";
	const std::string LAUNCH = "launch(OK|immediate)\n";
	// (one separator before the labels and none between the Match and the scope; a box of a label takes 128 characters:
	// one more than a label has bytes, whatever the EXE's maximum counts)
	const std::string LABELS = "separator\nbody(TXT_KEY_GAME_LABELS_SERIES)\nedit(3|League|TXT_KEY_GAME_LABELS_SERIES|128)\n"
			"body(TXT_KEY_GAME_LABELS_SEASON)\nedit(4|Season 1|TXT_KEY_GAME_LABELS_SEASON|128)\nbody(TXT_KEY_GAME_LABELS_MATCH)\nedit(5||TXT_KEY_GAME_LABELS_MATCH|128)\n";
	const std::string SCOPE[3] = { "body(TXT_KEY_GAME_LABELS_GAME_SCOPE)\nedit(6|SEASON|TXT_KEY_GAME_LABELS_GAME_SCOPE|16)\n",
			"body(TXT_KEY_GAME_LABELS_GAME_SCOPE)\nedit(6|SERIES|TXT_KEY_GAME_LABELS_GAME_SCOPE|16)\n", "body(TXT_KEY_GAME_LABELS_GAME_SCOPE)\nedit(6|ALL|TXT_KEY_GAME_LABELS_GAME_SCOPE|16)\n" };
	const std::string UNTIL = "body(TXT_KEY_GAME_LABELS_GAME_OPEN)\n";
	const std::string FIXED = "body(TXT_KEY_GAME_LABELS_GAME_FIXED)\nenable(3|off)\nenable(4|off)\nenable(5|off)\nenable(6|off)\n";
	// A game without labels on record (no database, or no settings row): the popup as it always was, in single-player
	// and in a game of several players, whatever else the game says; and the game is asked nothing but that.
	for (int iOpen = 0; iOpen < 2; iOpen++)
	{
		game(false, iOpen == 1, Seed::SCOPE_ALL); SAME(opened(), NAME + CHEATS + LAUNCH);
		assert(g_aiAsked[0] == 1 && g_aiAsked[1] == 0 && g_aiAsked[2] == 0 && g_aiAsked[3] == 0);
		game(false, iOpen == 1, Seed::SCOPE_ALL, true); SAME(opened(), NAME + LAUNCH);
	}
	g_iCheat = 1; game(false, false, -1); SAME(opened(), NAME + CHEATING + LAUNCH); g_iCheat = 0;
	// Labels that can be changed: the old widgets first, then the three boxes with the recorded labels (source 3), then
	// the line of the scope and a fourth box with the word of the scope that the game shows - for each of the three
	// scopes, which is also what a game without a scope on record shows under each scope of the XML - and the line
	// that says until when. No check box but the one of the cheats, and no box is switched off.
	for (int iScope = 0; iScope < Seed::NUM_SCOPE_TYPES; iScope++)
	{
		game(true, true, iScope); SAME(opened(), NAME + CHEATS + LABELS + SCOPE[iScope] + UNTIL + LAUNCH);
		assert(g_aiAsked[0] == 1 && g_aiAsked[1] == 1 && g_aiAsked[2] == 3 && g_aiAsked[3] == 1);
		game(true, true, iScope, true); SAME(opened(), NAME + LABELS + SCOPE[iScope] + UNTIL + LAUNCH); // (the groups do not depend on the cheats' box)
		// Labels that are fixed: the same four boxes with the same texts, all four switched off, last; and the line that
		// says that they are fixed.
		game(true, false, iScope); SAME(opened(), NAME + CHEATS + LABELS + SCOPE[iScope] + FIXED + LAUNCH);
		assert(g_aiAsked[0] == 1 && g_aiAsked[1] == 1 && g_aiAsked[2] == 3 && g_aiAsked[3] == 1);
		game(true, false, iScope, true); SAME(opened(), NAME + LABELS + SCOPE[iScope] + FIXED + LAUNCH);
	}
	// (a number that is no scope, which the game never answers: the word of a season)
	{ const int aiNone[] = { -1, 3, 7, -99 };
		for (size_t i = 0; i < sizeof(aiNone) / sizeof(aiNone[0]); i++)
		{ game(true, true, aiNone[i]); SAME(opened(), NAME + CHEATS + LABELS + SCOPE[0] + UNTIL + LAUNCH); game(true, false, aiNone[i]); SAME(opened(), NAME + CHEATS + LABELS + SCOPE[0] + FIXED + LAUNCH); } }
	// Other labels on record, a full-length one among them: it stands in its box whole
	{
		const std::string LONG(127, 'x'); const char* aszOther[3] = { "", LONG.c_str(), "Final" };
		for (int i = 0; i < 3; i++) { const char* szKept = g_aszRecord[i]; g_aszRecord[i] = aszOther[i]; aszOther[i] = szKept; }
		game(true, true, Seed::SCOPE_SEASON); Screen kScreen;
		SAME(opened(kScreen), NAME + CHEATS + "separator\nbody(TXT_KEY_GAME_LABELS_SERIES)\nedit(3||TXT_KEY_GAME_LABELS_SERIES|128)\nbody(TXT_KEY_GAME_LABELS_SEASON)\nedit(4|" + LONG
				+ "|TXT_KEY_GAME_LABELS_SEASON|128)\nbody(TXT_KEY_GAME_LABELS_MATCH)\nedit(5|Final|TXT_KEY_GAME_LABELS_MATCH|128)\n" + SCOPE[0] + UNTIL + LAUNCH);
		PopupReturn kReturn; filled(kReturn, kScreen); SAME(clicked(kReturn), SENT + "typed(SEASON)\nrelabelGame(|" + LONG + "|Final|0)\n");
		for (int i = 0; i < 3; i++) g_aszRecord[i] = aszOther[i];
	}
	// ---- OK ----
	// The popup as it was opened, with nothing touched, in either form and for each scope: the game is handed what it
	// is recorded with - the three labels, and the scope of the word that the fourth box showed (which
	// CvGame::relabelGame answers with "the same": nothing is done) - after everything that OK has always done, once,
	// and whatever relabelGame answers.
	for (int iForm = 0; iForm < 2; iForm++)
	{
		for (int iScope = 0; iScope < Seed::NUM_SCOPE_TYPES; iScope++)
		{
			for (g_iAnswer = 0; g_iAnswer < 4; g_iAnswer++)
			{
				game(true, iForm == 0, iScope); Screen kScreen; (void)opened(kScreen);
				assert(kScreen.aiEditGroups.size() == 6 && kScreen.aiBoxGroups.size() == 1);
				PopupReturn kReturn; filled(kReturn, kScreen);
				assert(kReturn.getEditboxSize() == 7 && kReturn.getCheckboxSize() == 3);
				SAME(clicked(kReturn), SENT + "typed(" + WORDS[iScope] + ")\nrelabelGame(League|Season 1||" + num(iScope) + ")\n");
				assert(g_aiAsked[4] == 1);
				// (the gate may have closed or opened since the popup was opened, and the game may show another scope by
				// now or have no labels on record any more: what is handed on is the popup's, and relabelGame answers)
				g_bOpen = !g_bOpen; g_iShown = (iScope + 1) % 3; g_bLabels = false;
				SAME(clicked(kReturn), SENT + "typed(" + WORDS[iScope] + ")\nrelabelGame(League|Season 1||" + num(iScope) + ")\n");
			}
		}
	}
	g_iAnswer = 0;
	// Other texts in the boxes of the labels, as they are typed: blanks, a letter that is not ASCII, an empty box, which
	// is handed on as an empty text ("no label") and never as "leave it as it is". And the box of the scope: each of the
	// three words in capital, small and mixed letters and with blanks around it names its scope; an empty box, a
	// number and any other text name none, and the game is handed the scope that it shows. Under each scope that the
	// game shows.
	for (int iShown = 0; iShown < Seed::NUM_SCOPE_TYPES; iShown++)
	{
		int aiNamed[4] = { 0, 0, 0, 0 };
		for (size_t iWord = 0; iWord < sizeof(SCOPE_WORDS) / sizeof(SCOPE_WORDS[0]); iWord++)
		{
			ScopeWord const& kWord = SCOPE_WORDS[iWord]; int const iWant = (kWord.iScope < 0 ? iShown : kWord.iScope);
			assert(kWord.iScope >= -1 && kWord.iScope < Seed::NUM_SCOPE_TYPES); aiNamed[kWord.iScope + 1]++;
			game(true, true, iShown); Screen kScreen; (void)opened(kScreen); PopupReturn kReturn; filled(kReturn, kScreen);
			kReturn.setEditBoxString(L" Cup ", 3); kReturn.setEditBoxString(L"", 4); kReturn.setEditBoxString(L"Fin\u00e4le", 5); kReturn.setEditBoxString(kWord.szTyped, 6);
			SAME(clicked(kReturn), SENT + "typed(" + narrow(kWord.szTyped) + ")\nrelabelGame( Cup ||Fin#le|" + num(iWant) + ")\n");
			kReturn.setEditBoxString(L"", 3); kReturn.setEditBoxString(L"", 5);
			SAME(clicked(kReturn), SENT + "typed(" + narrow(kWord.szTyped) + ")\nrelabelGame(|||" + num(iWant) + ")\n");
			// (the popup whose boxes were switched off hands the same on: the gate is relabelGame's)
			g_bOpen = false; SAME(clicked(kReturn), SENT + "typed(" + narrow(kWord.szTyped) + ")\nrelabelGame(|||" + num(iWant) + ")\n");
		}
		assert(aiNamed[0] >= 8 && aiNamed[1] >= 4 && aiNamed[2] >= 4 && aiNamed[3] >= 4);
		// (a text that is longer than a label can be is handed on as it is: the game cuts it)
		{ game(true, true, iShown); Screen kScreen; (void)opened(kScreen); PopupReturn kReturn; filled(kReturn, kScreen);
			const std::wstring LONG(200, L'y'); kReturn.setEditBoxString(LONG.c_str(), 4);
			SAME(clicked(kReturn), SENT + "typed(" + WORDS[iShown] + ")\nrelabelGame(League|" + std::string(200, 'y') + "||" + num(iShown) + ")\n"); }
		// (whatever the groups of check boxes say, also one with the number 6: no check box is the labels')
		{ game(true, false, iShown); Screen kScreen; (void)opened(kScreen); PopupReturn kReturn; filled(kReturn, kScreen);
			kReturn.setEditBoxString(L"x", 5); kReturn.setCheckboxBitfield(3, 2); kReturn.setCheckboxBitfield(3, 6);
			SAME(clicked(kReturn), "setChtLvl(1)\nsendGameInfo(My game|[secret])\ntyped(" + std::string(WORDS[iShown]) + ")\nrelabelGame(League|Season 1|x|" + num(iShown) + ")\n"); g_iCheat = 0; }
	}
	// A popup that gives less back than the four boxes: the game is not asked to change anything, nor for the scope of
	// a word, and nothing is thrown. Six edit boxes or fewer (the popup of a game that had no labels when it was
	// opened has two; six is what the popup of round 2's first form gave back, with the scope as check boxes):
	for (int iEdits = 0; iEdits <= 7; iEdits++)
	{
		game(true, true, Seed::SCOPE_ALL, true); // (a game of several players: the stock code then reads no check box, so none has to be there)
		PopupReturn kReturn; for (int i = 0; i < iEdits; i++) kReturn.setEditBoxString(i == 0 ? L"My game" : (i == 1 ? L"*****" : (i == 6 ? L"series" : L"typed")), i);
		assert(kReturn.getEditboxSize() == iEdits && kReturn.getCheckboxSize() == 0 && (iEdits > 6) == (kReturn.getEditBoxString(6) != NULL) && (iEdits > 5) == (kReturn.getEditBoxString(5) != NULL));
		SAME(clicked(kReturn), std::string("sendGameInfo(") + (iEdits > 0 ? "My game" : "") + "|[secret])\n" + (iEdits > 6 ? "typed(series)\nrelabelGame(typed|typed|typed|1)\n" : ""));
		assert(g_aiAsked[4] == (iEdits > 6 ? 1 : 0));
		// (the same with groups of check boxes up to number 6 and beyond, ticked: they are not the labels')
		if (iEdits <= 6) { kReturn.setCheckboxBitfield(3, 6); kReturn.setCheckboxBitfield(3, 8); SAME(clicked(kReturn), std::string("sendGameInfo(") + (iEdits > 0 ? "My game" : "") + "|[secret])\n"); }
	}
	// What OK has always done is still done, and first, with the statements that it has always had: the name (an empty
	// box is handed on as an empty name), the password (its hash, or none for an empty box), the cheats.
	{
		game(true, true, Seed::SCOPE_SEASON); Screen kScreen; (void)opened(kScreen); PopupReturn kReturn; filled(kReturn, kScreen);
		kReturn.setEditBoxString(L"Other name", 0); kReturn.setEditBoxString(L"pass", 1); kReturn.setCheckboxBitfield(1, 2); kReturn.setEditBoxString(L"Series", 6);
		SAME(clicked(kReturn), "setChtLvl(1)\nsendGameInfo(Other name|[pass])\ntyped(Series)\nrelabelGame(League|Season 1||1)\n");
		kReturn.setEditBoxString(L"", 0); kReturn.setEditBoxString(L"", 1); kReturn.setCheckboxBitfield(0, 2);
		SAME(clicked(kReturn), "setChtLvl(0)\nsendGameInfo(|)\ntyped(Series)\nrelabelGame(League|Season 1||1)\n");
	}
	std::cout << "the popup Game Details, cut out of CvDLLButtonPopup.cpp: what it shows for a game without labels, with labels that can be changed and with labels that are fixed (four edit boxes, one set of check boxes at most), and what OK hands to the game\n";
	return 0;
#endif
}
'''
def game_details_popup_checks(d,entries,nocomment):
 """The popup "Game Details" of a running game, with the labels of that game: CvDLLButtonPopup::launchAdminPopup and the
 case BUTTONPOPUP_ADMIN of CvDLLButtonPopup::OnOkClicked. No host test compiles CvDLLButtonPopup.cpp: MSVC 7.1 is its
 compiler and the game its run. Here its text is checked, and the two pieces
 are cut out and compiled against the text of the DLL's own headers, and run (POPUP_TEST).
 (Since the review of round 2 the scope of the seed is a fourth edit box that holds the word of the XML, where it was
 a second set of check boxes; the two functions that the pieces shared for those boxes are gone, and CvGame answers
 which scope the popup shows and which scope a typed word names.)"""
 TAG='// XANA: 01-02-2027 Game labels changed in the running game (Claude)\n'
 popup_cpp=(DLL/'CvDLLButtonPopup.cpp').read_text();read=lambda name:(DLL/name).read_text()
 # The file. Without the line that includes CvSQLCommand.h and without what stands between the two pairs of tag
 # lines, it is the file as it was before the labels came into the popup (the hash): nothing else in it has changed,
 # the setup trace at the head of launchButtonPopup, "Your Details" (launchDetailsPopup, BUTTONPOPUP_DETAILS) and
 # the file's namespace without a name among it. The header of the class is as it was: no new member and no new
 # virtual function, which the EXE would not know.
 INCLUDE='#include "CvSQLCommand.h" // XANA: 01-02-2027 (Claude) How long a label can be (MAX_SQLCOMMAND_TEXT_LENGTH), for its box in Game Details\n'
 assert popup_cpp.count(INCLUDE)==1 and popup_cpp.count('CvSQLCommand.h')==1 and '#include "CvMessageControl.h"\n'+INCLUDE+'\n\n#define PASSWORD_DEFAULT (L"*****")\n' in popup_cpp
 blocks=re.findall(r'(?ms)^(\t+)'+re.escape(TAG)+r'(.*?)^\1'+re.escape(TAG),popup_cpp)
 assert len(blocks)==2 and popup_cpp.count(TAG)==4 and [indent for indent,piece in blocks]==['\t\t','\t'] and popup_cpp.count('01-02-2027')==5,'the two blocks of the labels in CvDLLButtonPopup.cpp'
 was=re.sub(r'(?ms)^(\t+)'+re.escape(TAG)+r'.*?^\1'+re.escape(TAG),'',popup_cpp.replace(INCLUDE,''))
 assert hashlib.sha256(was.encode('ascii')).hexdigest()=='38d7e1854607fda66cee125d2be88b98dba0e475e43674126fd0b791eb21398c','CvDLLButtonPopup.cpp without the labels in Game Details is the file as it was'
 assert hashlib.sha256((DLL/'CvDLLButtonPopup.h').read_bytes()).hexdigest()=='f95b8408503ba07a20b25e07045c8bff6c1b8c5470d2d61369008c4e706afffa','CvDLLButtonPopup.h is the file as it was'
 ok_block,launch_block=[piece for indent,piece in blocks]
 # No function of the labels in the file's namespace without a name: the two of the scope's check boxes are gone, and
 # nothing in the DLL has their names.
 space=popup_cpp[popup_cpp.index('\nnamespace\n{\n'):];space=space[:space.index('\n}\n')+3]
 assert popup_cpp.count('\nnamespace\n{\n')==1 and space.endswith('\t__inline TeamTypes getActiveTeam()\n\t{\n\t\treturn GC.getGame().getActiveTeam();\n\t}\n}\n') and 'Label' not in space and 'Seed::' not in space
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')): assert not re.search(r'\bgameLabelScope\w*\b',path.read_text(errors='replace')),path.name
 # launchAdminPopup: the function as it was, and the block directly before the popup is launched: every widget of
 # the labels comes after the old ones and before popupLaunch.
 START='bool CvDLLButtonPopup::launchAdminPopup(CvPopup* pPopup, CvPopupInfo &info)\n{\n'
 launch=popup_cpp[popup_cpp.index(START):];launch=launch[:launch.index('\n}\n')+3];assert popup_cpp.count(START)==1
 STOCK_LAUNCH=(START+'\tm_kUI.popupSetHeaderString(pPopup,\n\t\t\tgDLL->getText("TXT_KEY_POPUP_GAME_DETAILS"));\n'
  '\tm_kUI.popupSetBodyString(pPopup,\n\t\t\tgDLL->getText("TXT_KEY_MAIN_MENU_GAME_NAME"));\n'
  '\tm_kUI.popupCreateEditBox(pPopup,\n\t\t\tGC.getInitCore().getGameName(), WIDGET_GENERAL,\n\t\t\tgDLL->getText("TXT_KEY_MAIN_MENU_GAME_NAME"), 0,\n\t\t\tPOPUP_LAYOUT_STRETCH, 0, MAX_GAMENAME_CHAR_COUNT);\n'
  '\tm_kUI.popupAddSeparator(pPopup);\n\tm_kUI.popupSetBodyString(pPopup,\n\t\t\tgDLL->getText("TXT_KEY_POPUP_ADMIN_PASSWORD"));\n'
  '\tm_kUI.popupCreateEditBox(pPopup,\n\t\t\tPASSWORD_DEFAULT, WIDGET_GENERAL,\n\t\t\tgDLL->getText("TXT_KEY_POPUP_ADMIN_PASSWORD"), 1,\n\t\t\tPOPUP_LAYOUT_STRETCH, 0, MAX_PASSWORD_CHAR_COUNT);\n'
  '\tm_kUI.popupAddSeparator(pPopup);\n\tif (!GC.getGame().isGameMultiPlayer())\n\t{\n\t\tm_kUI.popupCreateCheckBoxes(pPopup, 1, 2);\n'
  '\t\tm_kUI.popupSetCheckBoxText(pPopup,\n\t\t\t\t0, gDLL->getText("TXT_KEY_POPUP_ADMIN_ALLOW_CHEATS"), 2);\n'
  '\t\tm_kUI.popupSetCheckBoxState(pPopup,\n\t\t\t\t0, gDLL->getChtLvl() > 0, 2);\n\t}\n')
 END_LAUNCH='\tm_kUI.popupLaunch(pPopup, true, POPUPSTATE_IMMEDIATE);\n\treturn true;\n}\n'
 assert launch==STOCK_LAUNCH+'\t'+TAG+launch_block+'\t'+TAG+END_LAUNCH,'CvDLLButtonPopup::launchAdminPopup: the old widgets, then the labels, then the launch'
 # The block, statement by statement (its comment apart): only for a game with labels on record, through a reference
 # to the game that is const; the scope that the game shows is asked once; a separator; per label a line with its
 # text and a box with the recorded label (source 3), the same text as its help, the groups 3, 4 and 5, and one
 # character more than a label has bytes; then, without a separator, the line of the scope and a fourth box, group
 # 6, with the word of the scope that the game shows (the three words of the XML, and SEASON for any other number)
 # and 16 characters; then the gate, asked once: either the line that says until when, or the line that says
 # "fixed" and the four boxes switched off, last. No check box.
 BOX=('\t\tm_kUI.popupSetBodyString(pPopup,\n\t\t\t\tgDLL->getText("TXT_KEY_GAME_LABELS_%(key)s"));\n\t\tm_kUI.popupCreateEditBox(pPopup,\n'
  '\t\t\t\tCvWString(kGame.getGameLabel(%(label)d, 3)), WIDGET_GENERAL,\n\t\t\t\tgDLL->getText("TXT_KEY_GAME_LABELS_%(key)s"), %(group)d,\n\t\t\t\tPOPUP_LAYOUT_STRETCH, 0, uiLabelLength);\n')
 launch_code=re.sub(r'(?m)^[ \t]*\n','',nocomment(launch_block))
 assert launch_code==('\tCvGame const& kGame = GC.getGame();\n\tif (kGame.hasGameLabels())\n\t{\n\t\tint const iScope = kGame.getGameLabelScopeShown();\n'
  '\t\tunsigned int const uiLabelLength = static_cast<unsigned int>(MAX_SQLCOMMAND_TEXT_LENGTH + 1);\n\t\tm_kUI.popupAddSeparator(pPopup);\n'
  +''.join(BOX%dict(key=key,label=label,group=3+label) for label,key in enumerate(('SERIES','SEASON','MATCH')))+
  '\t\tm_kUI.popupSetBodyString(pPopup,\n\t\t\t\tgDLL->getText("TXT_KEY_GAME_LABELS_GAME_SCOPE"));\n\t\tm_kUI.popupCreateEditBox(pPopup,\n'
  '\t\t\t\tCvWString(iScope == Seed::SCOPE_ALL ? "ALL" :\n\t\t\t\t(iScope == Seed::SCOPE_SERIES ? "SERIES" : "SEASON")), WIDGET_GENERAL,\n'
  '\t\t\t\tgDLL->getText("TXT_KEY_GAME_LABELS_GAME_SCOPE"), 6,\n\t\t\t\tPOPUP_LAYOUT_STRETCH, 0, 16);\n'
  '\t\tif (kGame.canRelabelGame())\n\t\t{\n\t\t\tm_kUI.popupSetBodyString(pPopup,\n\t\t\t\t\tgDLL->getText("TXT_KEY_GAME_LABELS_GAME_OPEN"));\n\t\t}\n\t\telse\n\t\t{\n'
  '\t\t\tm_kUI.popupSetBodyString(pPopup,\n\t\t\t\t\tgDLL->getText("TXT_KEY_GAME_LABELS_GAME_FIXED"));\n'
  '\t\t\tm_kUI.popupEnableEditBox(pPopup, 3, false);\n\t\t\tm_kUI.popupEnableEditBox(pPopup, 4, false);\n\t\t\tm_kUI.popupEnableEditBox(pPopup, 5, false);\n'
  '\t\t\tm_kUI.popupEnableEditBox(pPopup, 6, false);\n\t\t}\n\t}\n'),'the labels in CvDLLButtonPopup::launchAdminPopup'
 # (the words are those that CvGame::getGameLabelScopeTyped reads back, and those of the define: an untouched box names the scope that it shows)
 assert re.findall(r'"(SEASON|SERIES|ALL)"',launch_code)==['ALL','SERIES','SEASON'] and not re.search(r'"(?:SEASON|SERIES|ALL)"',nocomment(ok_block))
 # The numbers of the groups, read from the whole function as a reader of the popup would: an edit box is made for
 # the groups 0, 1, 3, 4, 5 and 6 and ONE set of check boxes, the stock one of group 2 ("Allow Debug Tools"), each
 # once and no number twice; the one text and the one tick go to that set; a box that is switched off is one of the
 # four of the labels, and all four are switched off after everything else. Nothing else makes a widget (no radio
 # button, no button). One set of check boxes is what every popup of the DLL and of the game's Python has at most,
 # and the stock helper for Python popups says that it is the limit (the review of round 2: a second set could have
 # cost every first-turn Game Details its "Allow Debug Tools"); "Your Details" has edit boxes in the groups 0 to 6.
 whole=nocomment(launch);calls=re.findall(r'm_kUI\.(popup\w+)\(((?:[^()]|\((?:[^()]|\([^()]*\))*\))*)\);',whole)
 last=lambda arguments:int(re.search(r'(\d+)\s*$',arguments).group(1))
 edits=[int(re.search(r',\s*(\d+),\s*POPUP_LAYOUT_STRETCH, 0, \w+$',arguments).group(1)) for name,arguments in calls if name=='popupCreateEditBox']
 boxes=[tuple(int(n) for n in re.match(r'pPopup, (\d+), (\d+)$',arguments).groups()) for name,arguments in calls if name=='popupCreateCheckBoxes']
 assert edits==[0,1,3,4,5,6] and boxes==[(1,2)] and len(set(edits+[group for count,group in boxes]))==7,'the groups of the widgets of Game Details'
 assert whole.count('popupCreateCheckBoxes')==1 and 'CheckBox' not in nocomment(launch_block) and 'heckbox' not in nocomment(ok_block),'one set of check boxes, the stock one'
 assert ('"creates check boxes - only 1 set allowed per popup"' in (ROOT/'Assets/Python/pyHelper/Popup.py').read_text()
  and [int(g) for g in re.findall(r'gDLL->getText\("TXT_KEY_[A-Z_]+"\),\s*(\d),\s*POPUP_LAYOUT_STRETCH,\s*0,\s*MAX_\w+\);',nocomment(popup_cpp[popup_cpp.index('bool CvDLLButtonPopup::launchDetailsPopup('):popup_cpp.index(START)]))]==[0,1,2,3,4,5,6]),'what the stock popups show of sets of check boxes and of edit boxes'
 assert sorted(set(name for name,arguments in calls))==['popupAddSeparator','popupCreateCheckBoxes','popupCreateEditBox','popupEnableEditBox','popupLaunch','popupSetBodyString','popupSetCheckBoxState','popupSetCheckBoxText','popupSetHeaderString']
 assert len(calls)==whole.count('m_kUI.') and [name for name,arguments in calls][-5:]==['popupEnableEditBox']*4+['popupLaunch'] and [name for name,arguments in calls].count('popupLaunch')==1
 assert [re.match(r'pPopup,\s*(\d+),.*,\s*(\d+)$',arguments,re.S).groups() for name,arguments in calls if name=='popupSetCheckBoxText']==[('0','2')]
 assert [re.match(r'pPopup,\s*(\d+),.*,\s*(\d+)$',arguments,re.S).groups() for name,arguments in calls if name=='popupSetCheckBoxState']==[('0','2')]
 assert [arguments for name,arguments in calls if name=='popupEnableEditBox']==['pPopup, %d, false'%group for group in (3,4,5,6)]
 # The length of a label's box is the length of a label and one character more: 128, where 127 is the bytes of a
 # text value of a command, which is what CvGame::getGameLabel cuts a label to. Whether the EXE's maximum counts a
 # terminator is not known, and the longest label has to come back whole from a box that nobody has touched (the
 # review of round 2); the game cuts what is typed at 127 in any case. The box of the scope takes 16 characters: the
 # longest of the three words has six. The file includes the header of that number itself (none of its other
 # headers brings it: CvMessageControl.h includes nothing, and the precompiled header has CvSQLStructs.h only).
 command_h=read('CvSQLCommand.h')
 assert ('\tMAX_SQLCOMMAND_TEXT_LENGTH = 127, // bytes in one text value\n' in command_h and len(re.findall(r'\bMAX_SQLCOMMAND_TEXT_LENGTH\b',nocomment(popup_cpp)))==1
  and '#include' not in read('CvMessageControl.h') and '#include "CvSQLCommand.h"' not in read('CvGameCoreDLL.h')+read('CvSQLStructs.h')+read('CvGame.h')+read('CvSeedData.h')),'the length of a label\'s box'
 # OnOkClicked, the case BUTTONPOPUP_ADMIN: the case as it was, and the block after its last statement and before
 # its break. The function's game is the one that is not const (its first statement), which relabelGame needs.
 HEAD='void CvDLLButtonPopup::OnOkClicked(CvPopup* pPopup, PopupReturn *pPopupReturn, CvPopupInfo &info)\n{\n'
 SWITCH='\tCvGame& kGame = GC.getGame();\n\tFAssert(getActivePlayer() != NO_PLAYER); // K-Mod\n\n\tswitch (info.getButtonPopupType())\n\t{\n'
 assert popup_cpp.count(HEAD+SWITCH)==1
 CASE='\tcase BUTTONPOPUP_ADMIN:\n\t{\n';case=popup_cpp[popup_cpp.index(CASE):];case=case[:case.index('\t\tbreak;\n\t}\n')+len('\t\tbreak;\n\t}\n')]
 STOCK_CASE=(CASE+'\t\t// Game details\n\t\tCvWString szGameName;\n\t\tCvWString szAdminPassword = GC.getInitCore().getAdminPassword();\n'
  '\t\tif (pPopupReturn->getEditBoxString(0) && *(pPopupReturn->getEditBoxString(0)))\n\t\t\tszGameName = pPopupReturn->getEditBoxString(0);\n'
  '\t\tif (pPopupReturn->getEditBoxString(1) &&\n\t\t\tCvWString(pPopupReturn->getEditBoxString(1)) != PASSWORD_DEFAULT)\n\t\t{\n'
  '\t\t\tif (*(pPopupReturn->getEditBoxString(1)))\n\t\t\t{\n\t\t\t\tszAdminPassword = CvWString(gDLL->md5String((char*)\n\t\t\t\t\t\tCvString(pPopupReturn->getEditBoxString(1)).GetCString()));\n\t\t\t}\n'
  '\t\t\telse szAdminPassword = L"";\n\t\t}\n\t\tif (!kGame.isGameMultiPlayer())\n\t\t{\n\t\t\tif (pPopupReturn->getCheckboxBitfield(2)\n\t\t\t\t//advc: Redundant\n'
  '\t\t\t\t/*&& pPopupReturn->getCheckboxBitfield(2) > 0*/)\n\t\t\t{\n\t\t\t\tgDLL->setChtLvl(1);\n\t\t\t}\n\t\t\telse gDLL->setChtLvl(0);\n\t\t}\n'
  '\t\tgDLL->sendGameInfo(szGameName, szAdminPassword);\n')
 assert popup_cpp.count(CASE)==1 and case==STOCK_CASE+'\t\t'+TAG+ok_block+'\t\t'+TAG+'\t\tbreak;\n\t}\n','the case BUTTONPOPUP_ADMIN of CvDLLButtonPopup::OnOkClicked: what it always did, then the labels'
 assert popup_cpp.index(HEAD)<popup_cpp.index(CASE)<popup_cpp.index('\tcase BUTTONPOPUP_ADMIN_PASSWORD:\n')<popup_cpp.index('void CvDLLButtonPopup::OnFocus(')
 # The block, as a whole: the popup gave back the four boxes (seven edit boxes at least, and none of the four is
 # missing: PopupReturn::getEditBoxString gives NULL for a box that is not there); then the one call, with the three
 # texts as they are - no test for an empty text - and with the scope that CvGame::getGameLabelScopeTyped makes of
 # the fourth box, and nothing after it. No group of check boxes is read (PopupReturn::getCheckboxBitfield is
 # vector::at, which throws, and nothing may be thrown into the EXE). Neither the gate nor "has the game labels" is
 # asked here: CvGame::relabelGame enforces the first and answers for a game without labels, and it looks at the
 # thread before anything is asked of the game's database (the review of round 2).
 ok_code=re.sub(r'(?m)^[ \t]*\n','',nocomment(ok_block))
 assert ok_code==('\t\tif (pPopupReturn->getEditboxSize() > 6 &&\n\t\t\tpPopupReturn->getEditBoxString(3) != NULL &&\n'
  '\t\t\tpPopupReturn->getEditBoxString(4) != NULL &&\n\t\t\tpPopupReturn->getEditBoxString(5) != NULL &&\n\t\t\tpPopupReturn->getEditBoxString(6) != NULL)\n\t\t{\n'
  '\t\t\tkGame.relabelGame(pPopupReturn->getEditBoxString(3),\n\t\t\t\t\tpPopupReturn->getEditBoxString(4),\n\t\t\t\t\tpPopupReturn->getEditBoxString(5),\n'
  '\t\t\t\t\tkGame.getGameLabelScopeTyped(pPopupReturn->getEditBoxString(6)));\n\t\t}\n'),'the labels in the case BUTTONPOPUP_ADMIN'
 assert len(re.findall(r'\bgetCheckbox\w+\(',nocomment(case)))==1 and 'getCheckboxBitfield(2)' in nocomment(case),'the case reads one group of check boxes, the stock one'
 return_h=read('CvPopupReturn.h');return_cpp=read('CvPopupReturn.cpp')
 assert ('int PopupReturn::getCheckboxBitfield(int iGroup) const\n{\n\treturn m_aiBitField.at(iGroup);\n}\n' in return_cpp and 'int PopupReturn::getCheckboxSize() const\n{\n\treturn m_aiBitField.size();\n}\n' in return_cpp
  and 'wchar const* PopupReturn::getEditBoxString(int iGroup) const\n{\n\tif (iGroup < (int)m_aszEditBoxString.size())\n\t\treturn m_aszEditBoxString.at(iGroup);\n\treturn NULL;\n}\n' in return_cpp
  and 'int PopupReturn::getEditboxSize() const\n{\n\treturn m_aszEditBoxString.size();\n}\n' in return_cpp),'what PopupReturn gives for a group that is not there'
 # Who calls what, in the whole DLL. relabelGame: once, in that case. The gate: once outside CvGame.cpp, in
 # launchAdminPopup. hasGameLabels: once, in launchAdminPopup too (not at OK). The scope that is shown: once, in
 # launchAdminPopup; the scope of the typed word: once, at OK. (tests/test_sqlite_savegame.py counts the same names
 # per file further down, with CvGame's own.)
 code=nocomment(popup_cpp)
 assert (len(re.findall(r'\brelabelGame\s*\(',code))==1==len(re.findall(r'\brelabelGame\s*\(',ok_code)) and len(re.findall(r'\bcanRelabelGame\s*\(',code))==1==len(re.findall(r'\bcanRelabelGame\s*\(',launch_code))
  and len(re.findall(r'\bhasGameLabels\s*\(',code))==1==len(re.findall(r'\bhasGameLabels\s*\(',launch_code)) and len(re.findall(r'\bgetGameLabel\s*\(',code))==3==len(re.findall(r'\bgetGameLabel\(\d, 3\)',launch_code))
  and len(re.findall(r'\bgetGameLabelScope\s*\(',code))==0 and len(re.findall(r'\bgetGameLabelScopeShown\s*\(',code))==1==len(re.findall(r'\bgetGameLabelScopeShown\(\)',launch_code))
  and len(re.findall(r'\bgetGameLabelScopeTyped\s*\(',code))==1==len(re.findall(r'\bgetGameLabelScopeTyped\s*\(',ok_code))
  and not re.search(r'\b(applyGameLabels|clearGameLabels|isGameLabelsPending|getGameLabelOutcome|SQLGameLabels|SQLSettingsData|relabelInDatabase|isOwnerThread|DB)\b',code)),'what the popup asks of the game'
 # What the new code calls through GC, which is const in this DLL, is a const function of CvGlobals, and what it
 # calls through a const reference to the game is a const function of CvGame: MSVC refuses the file otherwise
 # (C2662), and no host test would see it. (The compile further down has the same declarations, cut out of the
 # headers, so g++ would refuse it too.) The OK case calls relabelGame, which is not const, through the function's
 # own reference, which is not const either.
 globals_code=nocomment(read('CvGlobals.h'));game_code=nocomment(read('CvGame.h'));new_code=launch_code+ok_code
 through_gc=re.findall(r'\bGC\.(\w+)\(',new_code)
 assert through_gc==['getGame'] and re.search(r'\bCvGame& getGame\(\)[ \t]*const\b',globals_code) and '\n#define GC CvGlobals::getConstInstance()' in read('CvGlobals.h')
 asked=sorted(set(re.findall(r'\bkGame\.(\w+)\(',launch_code)));assert asked==['canRelabelGame','getGameLabel','getGameLabelScopeShown','hasGameLabels'],asked
 for name in asked+['getGameLabelScopeTyped']: assert re.search(r'\b%s\([^()]*\)[ \t]*const[ \t]*;'%name,game_code),'CvGame::%s is called through a const reference and is not a const function'%name
 assert re.findall(r'\bkGame\.(\w+)\(',ok_code)==['relabelGame','getGameLabelScopeTyped'] and re.search(r'\bint relabelGame\(const wchar_t\* szSeries, const wchar_t\* szSeason,\s*const wchar_t\* szMatch, int iScope\);',game_code)
 # (the fourth box reaches the game as the three others do: PopupReturn::getEditBoxString gives a const wchar*, which is the parameter of the function - wchar is the DLL's wchar_t)
 assert re.search(r'\bint getGameLabelScopeTyped\(const wchar_t\* szScope\) const;',game_code) and '\tconst wchar *getEditBoxString(int iGroup = 0) const;' in read('CvPopupReturn.h') and re.search(r'(?m)^typedef wchar_t\s+wchar;',read('IntegerTraits.h'))
 assert not re.search(r'\b(try|catch|throw|new|delete|static|virtual|class|struct|goto|auto|nullptr|long long)\b',new_code),'nothing in the new code that it has no business with'
 # The texts. Every key that the new code asks for is in the text file, in five languages (the tab's checks have
 # read the file and hold its rules: game_labels_tab_checks, which also counts these keys as asked for). The three
 # labels have the keys of the tab's boxes, each as the line above its box and as the help of the box; three keys
 # are the popup's own: the line above the box of the scope, which is also that box's help, and the two lines of
 # which one ends the labels.
 keys=re.findall(r'"(TXT_KEY_\w+)"',new_code)
 POPUP_KEYS=['SERIES']*2+['SEASON']*2+['MATCH']*2+['GAME_SCOPE']*2+['GAME_OPEN','GAME_FIXED']
 assert keys==['TXT_KEY_GAME_LABELS_'+key for key in POPUP_KEYS] and new_code.count('TXT_KEY')==len(keys) and all(key in entries and len(entries[key])==5 for key in keys),keys
 assert len(re.findall(r'TXT_KEY_GAME_LABELS\w*',popup_cpp))==len(keys),'no key of the labels outside the new code'
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  if path.name!='CvDLLButtonPopup.cpp': assert 'TXT_KEY_GAME_LABELS' not in path.read_text(errors='replace'),path.name   # (nothing else in the DLL shows a text of the labels)
 # The cut, compiled and run. What stands around it is the DLL's own text, cut out here:
 # - CvString.h from the first of its two string classes to the end of the second (CvWString, CvWStringBuffer,
 #   CvString), with every constructor, conversion and operator that the DLL has and no other;
 string_h=read('CvString.h');strings=string_h[string_h.index('// wide string\nclass CvWString : public std::wstring\n'):string_h.index("// DON'T add any data members or virtual functions to these classes,\n")]
 assert re.findall(r'(?m)^class (\w+)',strings)==['CvWString','CvWStringBuffer','CvString'] and strings.startswith('// wide string\nclass CvWString') and strings.rstrip().endswith('static std::string formatv(const char * fmt, va_list args);\n};')
 # - PopupReturn: the class of CvPopupReturn.h with one change (the EXE makes these objects; the DLL's class has no
 #   constructor that the test could call, so the test gets one), and its getters and setters of CvPopupReturn.cpp;
 PRIVATE='class PopupReturn\n{\n\tPopupReturn(PopupReturn const&); // advc: Made private (was unused)\n\npublic:\n'
 return_class=return_h[return_h.index('class PopupReturn\n{\n'):return_h.index('\n#undef CvPopup_SetAtGrow\n')]
 assert return_class.count(PRIVATE)==1 and return_class.rstrip().endswith('std::vector<int> m_aiSpinBoxID;\t\t\t\t\t//\tSpinBox ID\n};')
 return_class=return_class.replace(PRIVATE,PRIVATE+'\tPopupReturn() {} // (the test\'s)\n')
 MACRO='#define CvPopup_SetAtGrow(kArray, iIdx, kValue)\\\n\tif((int)kArray.size() <= iIdx) kArray.resize(iIdx+1);\\\n\tkArray[iIdx] = kValue;\n'
 assert return_cpp.count(MACRO)==1 and return_h.count(MACRO)==1
 return_functions=MACRO+return_cpp[return_cpp.index('void PopupReturn::setSelectedRadioButton(int iValue, int iGroup)\n'):return_cpp.index('// </advc> (end of moved implementations)')]
 # - the declarations of the functions that the cut calls, each the line (or the two lines) of the DLL's header,
 #   with its default arguments and its const. The stand-in classes have nothing else, so a call that the DLL's
 #   header does not allow is refused here as well.
 def lines(text,patterns):
  found=[]
  for pattern in patterns:
   got=re.findall(r'(?m)^\t(?:DllExport )?(%s)'%pattern,text);assert len(got)==1,(pattern,got);found.append('\t'+got[0])
  return '\n'.join(found)
 interface=lines(read('CvDLLInterfaceIFaceBase.h'),[r'virtual void popupSetHeaderString\([^\n]*\) = 0;',r'virtual void popupSetBodyString\([^\n]*\) = 0;',r'virtual void popupLaunch\([^\n]*\) = 0;',
  r'virtual void popupAddSeparator\([^\n]*\) = 0;',r'virtual void popupCreateEditBox\([^\n]*\n[^\n]*\) = 0;',r'virtual void popupEnableEditBox\([^\n]*\) = 0;',
  r'virtual void popupCreateCheckBoxes\([^\n]*\) = 0;',r'virtual void popupSetCheckBoxText\([^\n]*\) = 0;',r'virtual void popupSetCheckBoxState\([^\n]*\) = 0;'])
 assert interface.count('= 0;')==9 and 'CvWString szDefaultString = "", WidgetTypes eWidgetType = WIDGET_GENERAL, CvWString szHelpText = "", int iGroup = 0,\n' in interface and 'unsigned int maxCharCount = 256) = 0;' in interface
 utility=lines(read('CvDLLUtilityIFaceBase.h'),[r'virtual int getChtLvl\(\) = 0;',r'virtual void setChtLvl\(int iLevel\) = 0;',r'virtual void sendGameInfo\([^\n]*\) = 0;',r'virtual CvWString getText\(CvWString szIDTag, \.\.\.\) = 0;',
  r'virtual char\* md5String\(char\* szString\) = 0;'])
 initcore=lines(read('CvInitCore.h'),[r'const CvWString& getGameName\(\) const \{ return m_szGameName; \}',r'const CvWString& getAdminPassword\(\) const \{ return m_szAdminPassword; \}'])
 game=lines(read('CvGame.h'),[r'bool hasGameLabels\(\) const;',r'bool canRelabelGame\(\) const;',r'int relabelGame\(const wchar_t\* szSeries, const wchar_t\* szSeason,\n\t\t\tconst wchar_t\* szMatch, int iScope\);',
  r'CvString getGameLabel\(int iLabel, int iSource\) const;',r'int getGameLabelScopeShown\(\) const;',r'int getGameLabelScopeTyped\(const wchar_t\* szScope\) const;',r'bool isGameMultiPlayer\(\) const;'])
 globals_h=read('CvGlobals.h')
 globals_=lines(globals_h,[r'__inline static CvGlobals const& getConstInstance\(\);',r'CvGame& getGame\(\) const(?= // advc\.inl)',r'CvInitCore& getInitCore\(\) const(?= \{ return \*m_initCore; \})',
  r'CvDLLUtilityIFaceBase\* getDLLIFace\(\) const(?= \{ return m_pDLL; \})']).replace(' const\n',' const;\n')+';'
 assert '#ifndef _USRDLL\n#define gDLL GC.getDLLIFaceNonInl()\n#else\n#define gDLL GC.getDLLIFace()\n#endif\n' in globals_h   # (the DLL is built with _USRDLL)
 defines_h=read('CvDefines.h')
 defines='\n'.join(re.search(r'(?m)^#define %s\b[^\n]*$'%name,text).group(0) for name,text in [('GC',globals_h),('MAX_GAMENAME_CHAR_COUNT',defines_h),('MAX_PASSWORD_CHAR_COUNT',defines_h),('PASSWORD_DEFAULT',popup_cpp)])
 defines+='\n#define gDLL GC.getDLLIFace()\n'+re.search(r'(?m)^enum\n\{\n\tMAX_SQLCOMMAND_PARAMS = 8,\n[^}]*\};\n',command_h).group(0)
 popup_h=lines(read('CvDLLButtonPopup.h'),[r'virtual void OnOkClicked\(CvPopup\* pPopup, PopupReturn \*pPopupReturn, CvPopupInfo &info\);',r'CvDLLInterfaceIFaceBase& m_kUI; // advc',
  r'bool launchAdminPopup\(CvPopup\* pPopup, CvPopupInfo &info\);'])
 # - and the cut itself: the head of OnOkClicked with the case (closed by a default and the two braces), and
 #   launchAdminPopup whole;
 # - the words that can be typed into the box of the scope, which test.cpp gets too (SCOPE_WORDS).
 program=POPUP_TEST
 for mark,text in [('STRINGS',strings),('RETURN_H',return_class),('RETURN_CPP',return_functions),('INTERFACE',interface),('UTILITY',utility),('INITCORE',initcore),('GAME',game),('GLOBALS',globals_),
   ('DEFINES',defines),('POPUP_H',popup_h),('SCOPE_WORDS',SCOPE_WORDS),('OK',HEAD+SWITCH+case+'\tdefault:\n\t\tbreak;\n\t}\n}\n'),('LAUNCH',launch)]:
  assert program.count('/*@%s@*/'%mark)==1;program=program.replace('/*@%s@*/'%mark,text)
 assert '/*@' not in program
 (d/'popup_test.cpp').write_text(program)
 # Every warning is an error, conversions among them (MSVC's /W4 /WX warns about a narrowing that g++ lets pass
 # without -Wconversion). Parameters that are not used are the stock code's (C4100 is switched off in the DLL).
 popup_flags=['g++','-std=c++03','-pedantic-errors','-Wall','-Wextra','-Wconversion','-Werror','-Wno-unused-parameter','-g','-I',str(d)]
 if os.environ.get('SQLITE_TEST_SANITIZE'): popup_flags[1:1]=['-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer']
 subprocess.run(popup_flags+[str(d/'popup_test.cpp'),'-o',str(d/'popup_test')],check=True)
 subprocess.run([str(d/'popup_test')],check=True,cwd=d)
 # (and once more with a PopupReturn that can lack the text of a box within its size: see the head of POPUP_TEST)
 subprocess.run(popup_flags+['-DNULL_BOXES',str(d/'popup_test.cpp'),'-o',str(d/'popup_test_null')],check=True)
 subprocess.run([str(d/'popup_test_null')],check=True,cwd=d)
# XANA: 01-02-2027 Game labels changed in the running game (Claude)
def static_checks():
 schema=(DLL/'CvGameDatabaseSchema.h').read_text()
 # XANA: 12-21-2026 (Claude) The rules below, the hashes of the released steps among them, remove comments with
 # patterns that do not know a quoted piece from code: a comment mark inside a quoted piece would hide what
 # follows it from them, while SQLite keeps a statement's text as it is written and every savegame carries it.
 # So the quoted pieces that those patterns leave must be the ones that a compiler reads. (A comment on a step
 # is C++ text between the steps.)
 assert quoted(schema)==literals(schema),'a comment mark inside a quoted piece of CvGameDatabaseSchema.h, which the hashes of the released steps would not see'
 production,examples=schema.split('#ifdef SQL_EXAMPLE_COMMANDS',1)
 # The example commands, their structs and their Python entry points exist only
 # inside "#ifdef SQL_EXAMPLE_COMMANDS" blocks: the DLL is built without them.
 for path in sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.inl')):
  text=path.read_text(errors='replace')
  if 'SQL_EXAMPLE_COMMANDS' in text:
   assert text.count('#ifdef SQL_EXAMPLE_COMMANDS')==text.count('#endif // SQL_EXAMPLE_COMMANDS'),path.name
   text=re.sub(r'#ifdef SQL_EXAMPLE_COMMANDS.*?#endif // SQL_EXAMPLE_COMMANDS','',text,flags=re.S)
  text=re.sub(r'/\*.*?\*/','',text,flags=re.S);text=re.sub(r'//[^\n]*','',text)
  for word in ['SQLLeaderNoteData','SQLWarHistoryData','SQLCOMMAND_LEADER_NOTE_SET','SQLCOMMAND_LEADER_NOTE_CLEAR','SQLCOMMAND_WAR_DECLARED','sendSQLLeaderNote','LeaderNotes','WarHistory']:
   assert word not in text,'%s is used outside of SQL_EXAMPLE_COMMANDS in %s'%(word,path.name)
 # The whole array without the example block: steps of later versions follow it.
 body=re.sub(r'#ifdef SQL_EXAMPLE_COMMANDS.*?#endif // SQL_EXAMPLE_COMMANDS','',schema.split('aSteps[] =',1)[1].split('};',1)[0],flags=re.S)
 body=re.sub(r'/\*.*?\*/','',body,flags=re.S)
 body=re.sub(r'//[^\n]*','',body)
 # One step per brace pair: its version, and its quoted pieces joined.
 steps=[(int(v),''.join(re.findall(r'"((?:[^"\\]|\\.)*)"',pieces))) for v,pieces in re.findall(r'\{\s*(\d+)\s*,((?:\s*"(?:[^"\\]|\\.)*")+)\s*\}\s*,',body)]
 assert body.count('{')==len(steps)+1,'a step that the test cannot read'   # (+1: the brace that opens the array)
 version=int(re.search(r'#define\s+SQL_SCHEMA_VERSION\s+\((\d+)\)',(DLL/'CvDatabaseSchema.h').read_text()).group(1))
 versions=[v for v,_ in steps]
 assert versions==sorted(versions) and versions[0]==1 and versions[-1]==version,'steps out of order, or SQL_SCHEMA_VERSION is not the version of the last step'
 # A shipped version is frozen: savegames carry the exact text of its steps.
 # (Steps after the example block count too: that is where later ones go.)
 SHIPPED={1:(3,'596e849e61ad3957aa995fd0d3b9f7628dcb5084de41a1a10c9c85600d8310f9'),
          2:(2,'3b472d6640149c637c584fc41e1071c6f38cf8d33e1a52d8ff3f9a4a265acb37'),   # XANA: 12-20-2026 (Claude) tables War and GameEnd
          3:(12,'652fcebca99be773add32b07cf2b6bd73653f203316df2825bda212635e82ae5'),   # XANA: 12-21-2026 (Claude) the twelve tables of Build A (frozen with step A11, the last that fills them)
          4:(2,'f668ad4b7dfa3403a5f336d1baec79ead9bd3b4a27ffcb251301d7deabd99793'),   # XANA: 12-22-2026 Last-city losses across revivals (ChatGPT)
          5:(7,'2cde948f0ddfd48caba523fc40d0f60238806673ce55b239207c8fe227972204'),   # XANA: 12-23-2026 (Claude) the tables of the seed (frozen with step B7 of Build B, which fills them when a game is set up)
          6:(2,'6fdd82c5e690163402a6e6da109067b9c6b164fa367da46f04e8b64bef2a8ad2'),   # XANA: 12-23-2026 (Claude) the scope of a seed and the games outside it (step B10 of Build B)
          7:(3,'ba68397f61b46e7f10eb40b61604ddc87007bee3993efb4aa7fd3165e99a98d4'),   # Event-time attribution
          8:(1,'2d5e01d81ec554d23f8c94035a564bee258079e4b13ad3c0d3498ca6b389c032')}   # XANA: 01-01-2027 (Claude) GameSettings.szMatch, the Match of a game
 for v,(n,h) in SHIPPED.items():
  if v<=version:
   got=hashlib.sha256('\n'.join(st for sv,st in steps if sv==v).encode('ascii')).hexdigest()
   assert sum(1 for sv,_ in steps if sv==v)==n and got==h,'a step of the released schema version %d was changed or added (hash %s); add a step with a new version instead'%(v,got)
 statements=[st for _,st in steps]
 assert len(statements)>=3,statements
 for piece in literals(schema): assert len(piece)<2000,'a quoted piece of %d characters'%len(piece)
 for st in statements:
  assert len(st)<60000 and st.rstrip().endswith(';') and st.count(';')==1,st
  assert not re.search(r'\b(PRAGMA|BEGIN|COMMIT|ROLLBACK|SAVEPOINT|ATTACH|IF\s+NOT\s+EXISTS|REAL|BLOB|ANY)\b',st,re.I),st
  # XANA: 12-23-2026 (Claude) A table of the seed that is read by its whole key only is WITHOUT ROWID as well
  if st.startswith('CREATE TABLE'): assert st.endswith(') STRICT;') or (st.endswith(') STRICT, WITHOUT ROWID;') and st.startswith('CREATE TABLE Seed')),st
 # Reads in CvSQLStructs.cpp: a single row by construction, or ordered.
 structs=re.sub(r'#ifdef SQL_EXAMPLE_COMMANDS.*?#endif // SQL_EXAMPLE_COMMANDS','',(DLL/'CvSQLStructs.cpp').read_text(),flags=re.S)
 structs=re.sub(r'/\*.*?\*/','',structs,flags=re.S);structs=re.sub(r'//[^\n]*','',structs)
 reads=[''.join(re.findall(r'"((?:[^"\\]|\\.)*)"',m)) for m in re.findall(r'((?:"(?:[^"\\]|\\.)*"\s*)+)',structs)]
 reads=[r for r in reads if re.match(r'\s*SELECT\b',r,re.I)]
 assert len(reads)>=3,reads
 for r in reads:
  one_row=(re.match(r'\s*SELECT\s+(count|max|min|sum|ifnull\s*\(\s*(max|min|count|sum))\s*\(',r,re.I) and not re.search(r'GROUP\s+BY',r,re.I)) \
          or re.search(r'\bFROM\s+Game(Settings)?\s*;',r,re.I) \
          or re.search(r'\bFROM\s+Participant\s+WHERE\s+iParticipantID\s*=\s*:\w+\s*;',r,re.I)
  # (the table with one row; a row picked by the whole primary key)
  assert one_row or re.search(r'ORDER\s+BY',r,re.I),'a read without ORDER BY that can return several rows: '+r
 return statements,version,reads   # XANA: 12-21-2026 (Claude) reads: for the compiled test, which asks SQLite how it runs each
with tempfile.TemporaryDirectory(prefix='advciv-sqlsave-') as td:
 d=pathlib.Path(td)
 checked=static_checks();VERSION=checked[1]
 net=(ROOT/'tests/test_sqlite_net_command.py').read_text()
 part=lambda name: re.search(r"^%s=r'''(.*?)^'''"%name,net,re.S|re.M).group(1)
 names=['SQLiteConnection','SQLiteStatement','SQLiteTransaction','CvDatabaseManager','CvSQLCommand','CvSQLStructs']
 for n in names:
  for ext in ['h','cpp']: shutil.copy(DLL/(n+'.'+ext),d)
 for n in ['CvDatabaseFwd.h','CvDatabaseSchema.h','CvGameDatabaseSchema.h','CvArchiveDatabaseSchema.h','SQLiteValue.h','CvDatabaseQuery.h','CvSeedData.h','CvSeedSnapshot.h']: shutil.copy(DLL/n,d)   # XANA: 12-21-2026 (Claude) CvArchiveDatabaseSchema.h
 (d/'sqlite').mkdir();shutil.copy(DLL/'sqlite/sqlite3.h',d/'sqlite')
 # As in the other tests: only the Windows path discovery is replaced.
 # XANA: 12-21-2026 (Claude) Here the stand-in also counts how often it is asked, and how often for the folders: a game
 # whose XML says "no archive" must not ask at all.
 manager=d/'CvDatabaseManager.cpp';s=manager.read_text();s=s[:s.index('static CvString toUTF8(CvWString const& szWide)')]+'''extern CvString testDatabasePath; extern int g_iPathLookups, g_iPathFolders; CvString CvDatabaseManager::getLocationForFile(CvString& szFailure, bool bMakeFolder) { g_iPathLookups++; if (bMakeFolder) g_iPathFolders++; szFailure = (testDatabasePath.empty() ? "test: no path" : ""); return testDatabasePath; }\n''';manager.write_text(s)
 (d/'CvGameCoreDLL.h').write_text(part('STUB'));(d/'CvGame.h').write_text(part('GAME_H'));(d/'CvMessageControl.h').write_text(part('CONTROL_H'))
 assert TEST.count('/*@SCOPE_WORDS@*/')==1;(d/'test.cpp').write_text(TEST.replace('/*@SCOPE_WORDS@*/',SCOPE_WORDS));(d/'broken.cpp').write_text(BROKEN)   # XANA: 01-02-2027 (Claude) SCOPE_WORDS: the words of the scope's box, which popup_test.cpp gets too
 # XANA: 12-21-2026 (Claude) The reads of CvSQLStructs.cpp as C++ literals (their text between the quotes, as the
 # file has it), one per line, for the test's look at how SQLite runs them
 (d/'test_reads.h').write_text(''.join('"%s",\n'%r for r in checked[2]))
 # The two CvGame functions that fill the tables, exactly as CvGame.cpp has them.
 game_cpp=(DLL/'CvGame.cpp').read_text()
 start=game_cpp.index('void CvGame::registerInDatabase()\n');end=game_cpp.index('// XANA: 12-16-2026 Per-game database in the savegame (Claude)\n',start)
 assert 'void CvGame::recordParticipant(CvPlayer const& kPlayer)\n' in game_cpp[start:end]
 # XANA: 01-01-2027 (Claude) CvSQLCommand.h: the cut has CvGame::getGameLabel, which asks CvSQLCommand for a label as a command stores it. CvGame.cpp includes
 # that header itself, before its first function (no header that it includes brings it along; checked with the functions, further down).
 # XANA: 01-02-2027 (Claude) And CvGame::relabelGame, which is outside that block (it calls two functions that need the AI; the test has spies for them):
 # from its first line to the end of its body, exactly as CvGame.cpp has it. (The static checks pin that text and where it is.)
 relabel_at=game_cpp.index('int CvGame::relabelGame(',end);relabel_fn=game_cpp[relabel_at:game_cpp.index('\n}\n',relabel_at)+3]
 (d/'game_glue.cpp').write_text('#include "CvGameCoreDLL.h"\n#include "CvGame.h"\n#include "CvDatabaseManager.h"\n#include "CvSeedData.h"\n#include "CvSeedSnapshot.h"\n#include "CvSQLCommand.h"\n#line 1 "CvGame.cpp (cut)"\n'+game_cpp[start:end]
  +'#line 1 "CvGame.cpp (relabelGame)"\n'+relabel_fn)
 # Where CvGame and CvPlayer call them (not compiled here; their presence is all that can be checked).
 assert re.search(r'itTeam->AI_updateAreaStrategies\(\);\n\tregisterInDatabase\(\);',game_cpp)
 assert 'if (uiFlag >= 29)\n\t\tDB.loadImage(pStream);\n\telse\n\t{\n\t\tDB.uninit();\n' in game_cpp and '\tuiFlag = 30;' in game_cpp
 assert game_cpp.count('readLoopHistory(pStream, uiFlag);')==1 and game_cpp.index('DB.loadImage(pStream);')<game_cpp.index('readLoopHistory(pStream, uiFlag);')<game_cpp.index('m_iTurnLoadedFromSave = m_iElapsedGameTurns;')
 assert 'void CvGame::uninit()\n{\n\tclearLoopHistory();' in game_cpp
 # XANA: 12-18-2026 (Claude) What a savegame from before the database says, and where the screen is fed
 assert 'DB.logEvent("loaded a savegame from before the database", 0, 0,\n\t\t\t\tCvDatabaseManager::STATUS_NEWS);' in game_cpp
 assert 'void CvGame::updateUnprofiled()\n{\n\tshowDatabaseStatus();' in game_cpp and 'void CvGame::showDatabaseStatus()\n' in game_cpp[start:end]
 assert game_cpp.count('DB.saveImage(pStream);')==1 and game_cpp.rindex('DB.saveImage(pStream);')>game_cpp.rindex('REPRO_TEST_END_WRITE();')
 assert game_cpp.count('DB.saveImage(pStream);\n\twriteLoopHistory(pStream);')==1
 assert 'if (DB.isValid())\n\t\tDB.reset();' in game_cpp
 assert 'DB.logState("savegame read", CvDatabaseManager::STATUS_LOG_ONLY);' in game_cpp
 # XANA: 12-20-2026 (Claude) Where the game's history is fed from. No test
 # compiles CvTeam.cpp: the text is all that can be checked here.
 team_cpp=(DLL/'CvTeam.cpp').read_text()
 assert ('\tAI().AI_postDeclareWar(eTarget, eWarPlan);\n\t// XANA: 12-20-2026 War history in the game\'s database (Claude)\n' in team_cpp and
  '\tif (isMajorCiv() && kTarget.isMajorCiv() && isAlive() && kTarget.isAlive())\n\t{\n'
  '\t\tGC.getGame().recordWar(getLeaderID(), kTarget.getLeaderID(), getID(), eTarget,\n'
  '\t\t\t\tbPrimaryDoW, bTriggeringWars, bRandomEvent, eSponsor,\n' in team_cpp),'the call of CvGame::recordWar in CvTeam::declareWar'
 # XANA: 12-21-2026 The evaluation record of a war (Claude)
 # The call ends with whom the utilities are about, the two base values and the two personality rows, in this order.
 TAG_E='\t// XANA: 12-21-2026 The evaluation record of a war (Claude)\n'
 assert ('\t\t\t\tAI().AI_getWarPlan(eTarget), iDeclarerUtility, iTargetUtility,\n'
  '\t\t\t\t// XANA: 12-21-2026 (Claude) The evaluation record\n'
  '\t\t\t\teEvaluatedAgainst, iDeclarerBaseUtility, iTargetBaseUtility,\n'
  '\t\t\t\tiDeclarerPersonality, iAgainstPersonality);\n\t}\n' in team_cpp),'the evaluation record in the call of CvGame::recordWar'
 # They start as "none" and are filled only where the utilities are computed: before the declaration, where
 # nothing has changed yet (the personality rows are read there and nowhere else, not when the war is written).
 assert ('\tint iTargetUtility = MIN_INT;\n'+TAG_E in team_cpp and
  '\tint iDeclarerBaseUtility = MIN_INT;\n\tint iTargetBaseUtility = MIN_INT;\n\tPlayerTypes eEvaluatedAgainst = NO_PLAYER;\n'
  '\tint iDeclarerPersonality = -1;\n\tint iAgainstPersonality = -1;\n'
  +TAG_E+'\tif (bPrimaryDoW && !bTriggeringWars && !isAlwaysWar() &&\n' in team_cpp),'the evaluation record in CvTeam::declareWar starts as none'
 assert team_cpp.count('eEvaluatedAgainst')==4 and team_cpp.count('iDeclarerBaseUtility')==3 and team_cpp.count('iTargetBaseUtility')==3 and team_cpp.count('warUtilityNow(')==2
 assert team_cpp.count('iDeclarerPersonality')==3 and team_cpp.count('iAgainstPersonality')==3 and team_cpp.count('personalityOnRecord(')==2
 assert team_cpp.index('personalityOnRecord(eEvaluatedAgainst);')<team_cpp.index('pLoopDeal->kill(true, /* advc.130j: */ getLeaderID(),')<team_cpp.index('\tsetAtWar(eTarget, true);')
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.inl')):
  if path.name not in ('CvTeam.cpp','CvGame.cpp'): assert 'personalityOnRecord(' not in path.read_text(errors='replace') and (path.name=='UWAI.cpp' or 'warUtilityNow(' not in path.read_text(errors='replace')),path.name
 # XANA: 12-21-2026 The evaluation record of a war (Claude)
 # The two questions to UWAI come first in declareWar, before anything changes,
 # and only for a war that is declared now.
 assert ('\tif (isAtWar(eTarget))\n\t\treturn;\n\t// XANA: 12-20-2026 War history in the game\'s database (Claude)\n' in team_cpp and
  '\tint iDeclarerUtility = MIN_INT;\n\tint iTargetUtility = MIN_INT;\n' in team_cpp and   # XANA: 12-21-2026 (Claude) (the evaluation record's five follow, see above)
  '\tif (bPrimaryDoW && !bTriggeringWars && !isAlwaysWar() &&\n\t\tGC.getGame().isRecordingHistory())\n\t{\n'
  '\t\tTeamTypes const eMaster = GET_TEAM(eTarget).getMasterTeam();\n'
  # XANA: 12-21-2026 (Claude) Each question also hands out the base value. Whom both are about is the leader of
  # the team that was weighed against (the master's, for a vassal), and the two personality rows are those of
  # the declarer's leader and of that leader.
  '\t\tiDeclarerUtility = getUWAI().warUtilityNow(getID(), eMaster, eSponsor,\n\t\t\t\t&iDeclarerBaseUtility);\n'
  '\t\tiTargetUtility = getUWAI().warUtilityNow(eMaster, getID(), NO_PLAYER,\n\t\t\t\t&iTargetBaseUtility);\n'
  '\t\t// XANA: 12-21-2026 The evaluation record of a war (Claude)\n'
  '\t\teEvaluatedAgainst = GET_TEAM(eMaster).getLeaderID();\n'
  '\t\tiDeclarerPersonality = GC.getGame().personalityOnRecord(getLeaderID());\n'
  '\t\tiAgainstPersonality = GC.getGame().personalityOnRecord(eEvaluatedAgainst);\n'
  '\t\t// XANA: 12-21-2026 The evaluation record of a war (Claude)\n\t}\n' in team_cpp),'the questions to UWAI in CvTeam::declareWar'
 assert team_cpp.index('warUtilityNow(')<team_cpp.index('pLoopDeal->kill(true, /* advc.130j: */ getLeaderID(),')<team_cpp.index('\tsetAtWar(eTarget, true);')
 # UWAI::warUtilityNow leaves the resource values as it found them: the copy
 # before the evaluation, the restore after it, no return in between.
 uwai=(DLL/'UWAI.cpp').read_text();body=uwai[uwai.index('int UWAI::warUtilityNow('):];body=body[:body.index('\n}\n')]
 a=body.index('AI_copyBonusValueMemo(aaiMemo[i]);');b=body.index('eval.evaluate(');c=body.index('AI_restoreBonusValueMemo(aaiMemo[i]);')
 assert a<b<c and 'return' not in body[a:c] and body.count('return iUtility;')==1
 assert body.index('kAgent.isHuman()')<body.index('kAgent.uwai()')<a and 'canSchemeAgainst(eTarget, true, false)' in body
 # The war plan that is weighed (limited for a hired war, as UWAI weighs it), and the sponsor as UWAI names it.
 assert ('bool const bTotal = (eSponsor == NO_PLAYER && (eWarPlan == WARPLAN_TOTAL ||\n\t\t\teWarPlan == WARPLAN_PREPARING_TOTAL));' in body and
  'eSponsor == NO_PLAYER ? NO_PLAYER : GET_TEAM(eSponsor).getLeaderID());' in body and
  'iUtility = eval.evaluate(bTotal ? WARPLAN_TOTAL : WARPLAN_LIMITED, 0);' in body),'what UWAI::warUtilityNow evaluates'
 # The guards of warUtilityNow, in their order, the silent report, and the copy and restore over every player.
 # XANA: 12-21-2026 (Claude) The base utility is "none" before the first guard, and the evaluation's own number
 # directly after the evaluation, inside the block of the evaluator: a WarEvaluator with getBaseUtility() passes that there.
 assert body.startswith('int UWAI::warUtilityNow(TeamTypes eAgent, TeamTypes eTarget, PlayerTypes eSponsor,\n\tint* piBaseUtility) const\n{\n'
  '\t// XANA: 12-21-2026 The evaluation record of a war (Claude)\n'),'the signature of UWAI::warUtilityNow'
 assert ('\tif (piBaseUtility != NULL)\n\t\t*piBaseUtility = MIN_INT;\n\t// XANA: 12-21-2026 The evaluation record of a war (Claude)\n'
  '\tif (!isEnabled() || !isReady() || GC.getGame().getElapsedGameTurns() <= 0)\n\t\treturn MIN_INT;\n' in body),'the first guard of UWAI::warUtilityNow'
 assert ('\t\tiUtility = eval.evaluate(bTotal ? WARPLAN_TOTAL : WARPLAN_LIMITED, 0);\n\t\t// XANA: 12-21-2026 The evaluation record of a war (Claude)\n' in body and
  '\t\t\tgetBaseUtility() passes eval.getBaseUtility() here instead. */\n'
  '\t\tif (piBaseUtility != NULL)\n\t\t\t*piBaseUtility = iUtility;\n\t\t// XANA: 12-21-2026 The evaluation record of a war (Claude)\n\t}\n' in body and
  body.count('*piBaseUtility = ')==2 and body.index('*piBaseUtility = MIN_INT;')<body.index('return MIN_INT;')<b<body.index('*piBaseUtility = iUtility;')<c),'the base utility of UWAI::warUtilityNow'
 assert ('\tif (!kAgent.isAlive() || !kAgent.isMajorCiv() || kAgent.isHuman() ||\n\t\tkAgent.getNumCities() <= 0)\n\t{\n\t\treturn MIN_INT;\n\t}\n' in body
  and 'UWAIReport silentReport(true);' in body and body.count('\tfor (int i = 0; i < MAX_PLAYERS; i++)\n\t\tGET_PLAYER((PlayerTypes)i).AI_')==2)
 # What the copy and the restore of the resource values do.
 pai=(DLL/'CvPlayerAI.cpp').read_text()
 assert ('\tkCopy.insert(kCopy.end(), m_aiBonusValue, m_aiBonusValue + iNumBonuses);\n'
  '\tkCopy.insert(kCopy.end(), m_aiBonusValueTrade, m_aiBonusValueTrade + iNumBonuses);\n' in pai)
 assert '\t\tm_aiBonusValue[i] = kCopy[i];\n\t\tm_aiBonusValueTrade[i] = kCopy[iNumBonuses + i];\n' in pai
 # The ends of wars: every place that clears the at-war flags tells the game
 # first or directly after, and setVassal tells who capitulated.
 assert ('\tsetAtWar(eTarget, false);\n\tkTarget.setAtWar(getID(), false);\n\t// XANA: 12-20-2026 War history in the game\'s database (Claude)\n'
  '\tGC.getGame().recordWarEnd(getID(), eTarget, bCapitulate);\n' in team_cpp)
 assert ('\t\t\tif (isAtWar(kLoopTeam.getID()))\n\t\t\t{\n\t\t\t\tGC.getGame().recordWarEndOfTeam(getID(), kLoopTeam.getID(),\n\t\t\t\t\t\tbLastMemberLives);\n\t\t\t}\n' in team_cpp
  and team_cpp.index('recordWarEndOfTeam(')<team_cpp.index('\t\t\tkLoopTeam.setAtWar(getID(), false);\n\t\t\tsetAtWar(kLoopTeam.getID(), false);'))
 assert ('\t\tbool bLastMemberLives = false;\n\t\tfor (int i = 0; i < MAX_PLAYERS; i++)\n\t\t{\n\t\t\tCvPlayer const& kPlayer = GET_PLAYER((PlayerTypes)i);\n'
  '\t\t\tif (kPlayer.getTeam() == getID() && kPlayer.isAlive())\n\t\t\t\tbLastMemberLives = true;\n\t\t}\n' in team_cpp)
 assert team_cpp.count('setAtWar(')-team_cpp.count('void CvTeam::setAtWar(')==6,'a new place that changes the at-war flags: tell the game\'s record'
 assert ('\tif (isVassal(eMaster) == bNewValue)\n\t\treturn; // <advc>\n\t// XANA: 12-20-2026 War history in the game\'s database (Claude)\n' in team_cpp and
  '\tif (bNewValue && bCapitulated)\n\t\tGC.getGame().recordCapitulation(getID(), eMaster);\n' in team_cpp)
 assert team_cpp.count('recordWar(')==1 and team_cpp.index('recordWar(')<team_cpp.index('\tGC.getMap().verifyUnitValidPlot();\n\n\tfor (MemberIter it(getID()); it.hasNext(); ++it)\n\t\tit->verifyUnitStacksValid();')
 for plan in re.findall(r'^\t(WARPLAN_\w+),$',(DLL/'CvEnums.h').read_text().split('ENUM_START(WarPlan, WARPLAN)',1)[1].split('ENUM_END',1)[0],re.M):
  assert 'case %s: return "%s";'%(plan,plan[len('WARPLAN_'):]) in game_cpp[start:end],plan
 assert re.search(r'enum WarPlanTypes \{ NO_WARPLAN=-1, '+', '.join(re.findall(r'^\t(WARPLAN_\w+),$',(DLL/'CvEnums.h').read_text().split('ENUM_START(WarPlan, WARPLAN)',1)[1].split('ENUM_END',1)[0],re.M))+r',\s+NUM_WARPLAN_TYPES \};',part('STUB').replace('\n',' ').replace('  ',' ')),'the stand-in for WarPlanTypes'
 # The game's ending: recorded the first time the state leaves GAMESTATE_ON,
 # before the GameEnd event; CvGame::retire says that it is the caller.
 assert ('\tif (getGameState() == eNewValue)\n\t\treturn;\n\tbool const bFirstEnding = (getGameState() == GAMESTATE_ON); // XANA: 12-20-2026 (Claude)\n'
  '\tm_eGameState = eNewValue;\n' in game_cpp)
 state=game_cpp[game_cpp.index('void CvGame::setGameState(GameStateTypes eNewValue)\n'):];state=state[:state.index('\n}\n')]
 assert ('\t\tTeamTypes const eWinner = getWinner();\n\t\tVictoryTypes const eVictory = getVictory();\n'
  '\t\trecordEnding(eNewValue == GAMESTATE_OVER,\n'
  '\t\t\t\teVictory == NO_VICTORY ? "" : GC.getInfo(eVictory).getType(),\n'
  '\t\t\t\teWinner == NO_TEAM ? NO_PLAYER : GET_TEAM(eWinner).getLeaderID(),\n' in state),'the victory and the winner in setGameState'
 assert state.index('m_eGameState = eNewValue;')<state.index('\tif (bFirstEnding)\n\t{\n')<state.index('recordEnding(eNewValue == GAMESTATE_OVER,')<state.index('CvEventReporter::getInstance().gameEnd();')
 assert ('\t\t\t\tcountHumanPlayersAlive(),\n\t\t\t\tgetMaxTurns() > 0 && getElapsedGameTurns() >= getMaxTurns(),\n'
  '\t\t\t\tm_bRetiring, isOption(GAMEOPTION_RISE_FALL), m_iNumSessions);\n' in state)
 assert game_cpp.count('\t\trecordEnding(eNewValue == GAMESTATE_OVER,')==1 and game_cpp.count('m_eGameState = ')==2      # (the other one is in reset)
 assert '\tm_bRetiring = false; // XANA' in game_cpp
 assert ('\t\t\tm_bRetiring = true; // for the game\'s record of its ending (setGameState)\n\t\t\tsetGameState(GAMESTATE_OVER);\n\t\t\tm_bRetiring = false;\n'
  in (DLL/'CvGameInterface.cpp').read_text())
 # XANA: 12-21-2026 The game is archived when its ending is recorded (Claude)
 # CvGame::recordEnding ends with its line, for the log only, and then hands the record on. CvGame::archiveRecord
 # asks the XML's switch first, in one place, and only then the manager, which is the one that looks for a path.
 # Nothing else in the DLL calls the manager's function or reads the switch.
 TAG_A='// XANA: 12-21-2026 The game is archived when its ending is recorded (Claude)\n'
 code_of=lambda t:re.sub(r'//[^\n]*','',re.sub(r'/\*.*?\*/','',t,flags=re.S))   # (without its comments)
 ending=game_cpp[game_cpp.index('void CvGame::recordEnding(',start):end];ending=ending[:ending.index('\n}\n')+3]
 # XANA: 12-23-2026 (Claude) (the debug copy comes last: it is of the game as it ended and was archived)
 assert (ending.endswith('\tDB.logState(szEvent, CvDatabaseManager::STATUS_LOG_ONLY);\n\tarchiveRecord(szEvent, false);\n\t'+TAG_A+'\texportDebugCopy(); // XANA: 12-23-2026 The debug copy of the game\'s database (Claude)\n}\n') and
  '\tsprintf(szEvent, "game ended: %.20s, turn %d", szEndKey, getGameTurn());\n\t'+TAG_A in ending and 'STATUS_NEWS' not in code_of(ending)),'the end of CvGame::recordEnding'
 handing=game_cpp[game_cpp.index('void CvGame::archiveRecord(',start):end];handing=handing[:handing.index('\n}\n')+3]
 assert handing==('void CvGame::archiveRecord(const char* szEvent, bool bSecondChance)\n{\n'
  '\tif (defineInt("SQL_ARCHIVE_WRITE", 1) == 0)\n\t{\n\t\tchar szOff[160];\n'
  '\t\tsprintf(szOff, "%.60s; not archived: SQL_ARCHIVE_WRITE is 0", szEvent);\n'
  '\t\tDB.logState(szOff, CvDatabaseManager::STATUS_LOG_ONLY);\n\t\treturn;\n\t}\n'
  '\tDB.archiveGame(szEvent, bSecondChance);\n}\n'),'CvGame::archiveRecord'
 calls=[0,0,0,0]
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  code=code_of(path.read_text(errors='replace'))
  for i,what in enumerate([r'\barchiveGame\(',r'SQL_ARCHIVE_WRITE',r'\barchiveRecord\(',r'\barchiveIfEnded\(']):
   found=len(re.findall(what,code));calls[i]+=found
   assert found==0 or path.name in (['CvDatabaseManager.h','CvDatabaseManager.cpp','CvGame.cpp'] if i==0 else ['CvGame.cpp'] if i==1 else ['CvGame.h','CvGame.cpp']),(path.name,what)
 # (declared, defined, called once; the switch: asked once, named once in the log's line; declared, defined, called
 # at the ending and, XANA: 12-21-2026 (Claude) since step A14, at the second chance; that one: declared, defined, called once)
 # XANA: 12-23-2026 The seed of a new game (Claude): the switch is asked a second time, by seedFromArchive, for whether the
 # reader of the seed may open the file for writing (it writes nothing to the file's tables either way)
 assert calls==[3,3,4,3],calls
 # XANA: 12-21-2026 The game is archived when its ending is recorded (Claude)
 # XANA: 12-21-2026 A second chance when an ended game is loaded (Claude)
 # CvGame::archiveIfEnded has its own condition (a database, the game's row, the ending's row; not the game's state
 # and not "recording") and goes through archiveRecord, which asks the switch. CvGame::onAllGameDataRead calls it
 # directly after the completion of the record, which comes after the line "savegame read". (That function is not
 # compiled here: its text is all that can be checked.)
 chance=game_cpp[game_cpp.index('void CvGame::archiveIfEnded()\n',start):end];chance=chance[:chance.index('\n}\n')+3]
 assert chance==('void CvGame::archiveIfEnded()\n{\n\tif (!DB.isValid())\n\t\treturn;\n\tSQLGameData kGameData;\n'
  '\tif (!kGameData.isRegistered() || !kGameData.isEnded())\n\t\treturn;\n\tarchiveRecord("loaded an ended game", true);\n}\n'),'CvGame::archiveIfEnded'
 read=game_cpp[game_cpp.index('void CvGame::onAllGameDataRead()\n'):];read=read[:read.index('\n}\n')]
 assert ('\tcompleteDatabase(); // XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)\n'
  '\tarchiveIfEnded(); // XANA: 12-21-2026 A second chance when an ended game is loaded (Claude)\n' in read),'the second chance in CvGame::onAllGameDataRead'
 assert read.index('DB.logState("savegame read", CvDatabaseManager::STATUS_LOG_ONLY);')<read.index('\tcompleteDatabase();')<read.index('\tarchiveIfEnded();')
 assert code_of(read).count('archiveIfEnded(')==1 and code_of(read).count('completeDatabase(')==1 and 'archiveIfEnded' not in code_of(game_cpp[:start]+game_cpp[end:]).replace(code_of(read),'')
 # XANA: 12-21-2026 A second chance when an ended game is loaded (Claude)
 # The stand-in declarations of the new CvGame functions are those of the real
 # CvGame.h, and the new functions of CvPlayerAI and UWAI are declared as used.
 norm=lambda t:re.sub(r'\s+',' ',t);game_h=norm((DLL/'CvGame.h').read_text());stand=norm(part('GAME_H'))
 for name in ['isRecordingHistory','giveUpHistory','recordWar','recordWarEnd','recordWarEndOfTeam','recordCapitulation','endWar','recordEnding',
   'recordSettings','nameParticipants','recordPersonality','recordControl','completeDatabase',   # XANA: 12-21-2026 (Claude) this line
   'recordContact','recordContacts',   # XANA: 12-21-2026 (Claude) first contacts
   'personalityOnRecord',   # XANA: 12-21-2026 (Claude) the evaluation record; hence "int" in the line after the next
   'recordLastCityLoss','recordElimination',   # XANA: 12-21-2026 (Claude) eliminations
   'isAwaitingEnding','autoPlayHost','recordFinalStandings',   # XANA: 12-21-2026 (Claude) the ending; hence "PlayerTypes" in the line after the next
   'archiveRecord','archiveIfEnded',   # XANA: 12-21-2026 (Claude) the archive file
   'keepGameLabels',   # XANA: 01-01-2027 (Claude) what Regenerate Map keeps of the game's labels
   # XANA: 01-01-2027 (Claude) what the screen of the typed labels asks and tells the game; hence "CvString" in the line after the next
   'applyGameLabels','clearGameLabels','isGameLabelsPending','getGameLabel','getGameLabelScope','getGameLabelOutcome',
   'traceSetup',   # XANA: 01-01-2027 (Claude) the setup trace
   # XANA: 01-02-2027 (Claude) the labels of a running game, changed in the game; and the two functions that relabelGame calls after a change, which
   # the stand-in declares for the spies of this driver (CvGame.h declares both with the other functions of the Loop history)
   'hasGameLabels','canRelabelGame','relabelGame','relabelInDatabase','requestSeed','refreshLoopAttitudes','traceLoopMemory',
   'getGameLabelScopeShown','getGameLabelScopeTyped']:   # XANA: 01-02-2027 (Claude) the scope that the popup "Game Details" shows, and the scope that a typed word names
  decl=re.search(r'(?:bool|void|int|PlayerTypes|CvString) %s\([^)]*\)(?: const)?;'%name,stand).group(0);assert decl in game_h,'CvGame.h does not declare '+decl
 assert '\tvoid AI_copyBonusValueMemo(std::vector<int>& kCopy) const;\n\tvoid AI_restoreBonusValueMemo(std::vector<int> const& kCopy);\n' in (DLL/'CvPlayerAI.h').read_text()
 assert '\tint warUtilityNow(TeamTypes eAgent, TeamTypes eTarget,\n\t\t\tPlayerTypes eSponsor = NO_PLAYER,\n\t\t\tint* piBaseUtility = NULL) const;' in (DLL/'UWAI.h').read_text()   # XANA: 12-21-2026 (Claude) piBaseUtility
 # XANA: 12-21-2026 (Claude) In the cut block: the evaluation's row is the third command of a war, after its
 # utilities, and the personalities are not read again there. MIN_INT, which CvGame.h uses for two defaults, is the DLL's.
 rec=game_cpp[game_cpp.index('void CvGame::recordWar(',start):end];rec=rec[:rec.index('\n}\n')]
 assert rec.index('kWar.setUtility(iWar, iDeclarerUtility, iTargetUtility)')<rec.index('kWar.addEvaluation(iWar, eAgainst, iDeclarerBaseUtility,')<rec.index('DB.logState(') and 'queryPersonality' not in rec and 'personalityOnRecord(' not in rec
 assert 'MIN_INT' in (DLL/'IntegerTraits.h').read_text() and '#define MIN_INT INT_MIN' in part('STUB')
 player_cpp=(DLL/'CvPlayer.cpp').read_text()
 assert 'GC.getGame().recordParticipant(*this);' in player_cpp and 'SQLParticipantData().setParent(getID(), eParent, GC.getGame().getGameTurn());' in player_cpp
 # XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
 # No host test compiles CvPlayer.cpp: the text of its three hooks is all that can be checked here.
 # Personalities. The setter is the one place that changes a personality in a running game (reset and
 # read assign the member), and it tells the game's record once the AI has taken the change.
 TAG_P='\t// XANA: 12-21-2026 Leader heads and personalities in the game\'s database (Claude)\n'
 TAG_C='\t// XANA: 12-21-2026 Who plays a participant, in the game\'s database (Claude)\n'
 assert ('void CvPlayer::setPersonalityType(LeaderHeadTypes eNewValue)\n{\n\tm_ePersonalityType = eNewValue;\n\tAI().AI_updatePersonality(); // advc.104\n'
  +TAG_P+'\tGC.getGame().recordPersonality(*this);\n'+TAG_P+'}\n' in player_cpp),'the call of CvGame::recordPersonality in CvPlayer::setPersonalityType'
 assert player_cpp.count('recordPersonality(')==1 and len(re.findall(r'm_ePersonalityType\s*=[^=]',player_cpp))==3,'a new place that sets a personality: tell the game\'s record'
 # A change of the leader head reaches the record through that setter: the new leader is in place before it is called.
 lead=player_cpp[player_cpp.index('void CvPlayer::changeLeader(LeaderHeadTypes eNewLeader,'):];lead=lead[:lead.index('\n}\n')]
 assert lead.index('GC.getInitCore().setLeader(getID(), eNewLeader);')<lead.index('\tchangePersonalityType();\n') and lead.count('changePersonalityType();')==1
 # Control. Who plays a player is two flags, which change in two functions: setHumanDisabled (AI Auto Play
 # on or off) tells the game once both flags are up to date, and only if the flag has changed.
 assert ('void CvPlayer::setHumanDisabled(bool bNewVal)\n{\n\tif (bNewVal == m_bDisableHuman)\n\t\treturn;\n\tm_bDisableHuman = bNewVal;\n\tm_bAutoPlayJustEnded = true;\n\tupdateHuman();\n'
  +TAG_C+'\tGC.getGame().recordControl(*this);\n'+TAG_C+'\tAI().AI_setHuman(!bNewVal);\n' in player_cpp),'the call of CvGame::recordControl in CvPlayer::setHumanDisabled'
 # setIsHuman (the human's seat passes to another player) tells the game in two places: where it has ended Auto
 # Play for a player and then returns because isHuman was off already, and where the slot's status has changed.
 assert ('void CvPlayer::setIsHuman(bool bNewValue, /* advc.127c: */ bool bUpdateAI)\n{\n'
  '\tbool const bWasHumanDisabled = m_bDisableHuman; // XANA: 12-21-2026 (Claude) For the game\'s record, below\n'
  '\t// <advc.706> Make sure that these are consistent\n\tif (!bNewValue)\n\t\tm_bDisableHuman = false; // </advc.706>\n'+TAG_C in player_cpp and
  '\tif (bWasHumanDisabled && !m_bDisableHuman)\n\t\tGC.getGame().recordControl(*this);\n'+TAG_C+'\tif (bNewValue == isHuman())\n\t\treturn;\n\n'
  '\tGC.getInitCore().setSlotStatus(getID(), bNewValue ? SS_TAKEN :\n\t\t\tSS_COMPUTER); // or SS_OPEN for multiplayer?\n'+TAG_C in player_cpp and
  '\tGC.getGame().recordControl(*this);\n'+TAG_C+'\t// advc.opt (needs to be done before checking the alerts)\n' in player_cpp),'the calls of CvGame::recordControl in CvPlayer::setIsHuman'
 assert player_cpp.count('recordControl(')==3
 # XANA: 12-23-2026 A changed civilization gets its own participant (Claude): the last statement of CvPlayer::changeCiv, behind both of its early returns
 assert ('\tsetupGraphical();\n\tGC.getGame().recordCivChange(*this); // XANA: 12-23-2026 A changed civilization gets its own participant (Claude)\n} // CHANGE_PLAYER: END' in player_cpp
  and player_cpp.count('recordCivChange(')==1),'the call of CvGame::recordCivChange at the end of CvPlayer::changeCiv'
 # The flags are written nowhere else in a running game: m_bDisableHuman in reset, in changeCiv (there and
 # back) and in the two functions above (and once inside a comment), m_bHuman in updateHuman, which
 # CvInitCore::setSlotStatus calls. A new place that changes who plays a player has to tell the game's record.
 assert len(re.findall(r'm_bDisableHuman\s*=[^=]',player_cpp))==6 and len(re.findall(r'm_bHuman\s*=[^=]',player_cpp))==3,'a new place that changes who plays a player: tell the game\'s record'
 # One change of control passes neither function. A savegame does not hold m_bDisableHuman (CvPlayer::read
 # begins with reset, which clears it, and reads no such flag), and CvGame ends AI Auto Play at a load without a
 # call of setHumanDisabled. A savegame that was written under Auto Play is therefore loaded with a person
 # playing. XANA: 12-21-2026 (Claude) The game finds that change itself when the savegame has been read:
 # CvGame::completeDatabase asks recordControl about every living major civ (the loop is pinned below, and
 # completions() in the compiled test loads such a savegame). The three texts here are what that loop is for.
 # (One kind of load leaves the player on Auto Play: a Rise & Fall game that is loaded into a retirement. The
 # end of CvPlayer::read retires again, which goes through CvGame::setAIAutoPlay and CvPlayer::setHumanDisabled:
 # the player is on Auto Play when the loop asks, as its newest row says, and the loop writes nothing. The
 # fourth assertion below holds those texts.)
 assert 'void CvPlayer::read(FDataStreamBase* pStream)\n{\n\treset();\n' in player_cpp and '\tm_bDisableHuman = false; // bbai\n\tm_bAutoPlayJustEnded = false; // advc.127\n' in player_cpp
 assert ('\tpStream->Read(&m_iAIAutoPlay);\n\t// <advc.127> allGameDataRead will handle it properly\n\tif (m_iAIAutoPlay != 0)\n\t\tm_iAIAutoPlay = -1; // </advc.127>\n' in game_cpp and
  '\t\t(m_iAIAutoPlay != 0 && !isNetworkMultiPlayer()))\n\t{\n\t\tm_iAIAutoPlay = 0; // </advc.127>\n' in game_cpp)
 assert '\t\tm_aeSlotStatus[eID] = eSlotStatus;\n\t\tif(CvPlayer::areStaticsInitialized())\n\t\t\tGET_PLAYER(eID).updateHuman();\n' in (DLL/'CvInitCore.cpp').read_text()
 assert ('\tif(kGame.isOption(GAMEOPTION_RISE_FALL) && kGame.getRiseFall().hasRetired())\n\t\tkGame.getRiseFall().retire(); // </advc.706>\n' in player_cpp[player_cpp.index('void CvPlayer::read(FDataStreamBase* pStream)\n'):] and
  '\tg.setAIAutoPlay(t);\n' in (DLL/'RiseFall.cpp').read_text() and '\t\tGET_PLAYER(getActivePlayer()).setHumanDisabled((getAIAutoPlay() != 0));\n' in game_cpp),'Rise & Fall retires again at a load: through the setter'   # XANA: 12-21-2026 (Claude)
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  if path.name!='CvPlayer.cpp': assert not re.search(r'm_ePersonalityType\s*=[^=]|m_bDisableHuman\s*=[^=]|m_bHuman\s*=[^=]',path.read_text(errors='replace')),path.name
 # What the game relies on to leave a former holder's rows alone (participantOf in the cut block): a player
 # that is set up in a slot sets its personality before it has its row, the game's iterators list it only
 # after it has that row, and a colony never has the civilization of a player that has been alive.
 joins=player_cpp[player_cpp.index('void CvPlayer::initInGame(PlayerTypes eID)\n'):player_cpp.index('void CvPlayer::initAlerts(')]
 assert joins.index('\tif (!initOtherData())')<joins.index('GC.getGame().recordParticipant(*this);')<joins.index('GC.getAgents().colonyCreated(getID());')
 assert '\tsetAlive(true);\n\tchangePersonalityType(); // advc.003q: Use BBAI subroutine\n' in player_cpp
 assert '\telse if (bEverAlive)\n\t{\n\t\tGC.getAgents().playerRevived(getID());' in player_cpp
 assert game_cpp.index('\tGET_PLAYER(eNewPlayer).changePersonalityType();\n')<game_cpp.index('\tGET_PLAYER(eNewPlayer).initInGame(eNewPlayer);\n')
 split=player_cpp[player_cpp.index('bool CvPlayer::getSplitEmpireLeaders(CivLeaderArray& kLeaders) const\n'):];split=split[:split.index('\n}\n')]
 assert ('\t\t\tfor (PlayerIter<EVER_ALIVE> itPlayer; itPlayer.hasNext(); ++itPlayer)\n\t\t\t{\n\t\t\t\tif (itPlayer->getCivilizationType() == eLoopCivilization)\n'
  '\t\t\t\t{\n\t\t\t\t\tbValid = false;\n\t\t\t\t\tbreak;\n\t\t\t\t}\n\t\t\t}\n\t\t\tif (!bValid)\n\t\t\t\tcontinue;\n' in split)
 # XANA: 12-23-2026 (Claude) The loop is in isListedMajorCiv since that day, for participantOf and for recordCivChange
 assert ('\t\tfor (PlayerIter<MAJOR_CIV> itPlayer; itPlayer.hasNext(); ++itPlayer)\n\t\t{\n\t\t\tif (itPlayer->getID() == kPlayer.getID())\n\t\t\t\treturn true;\n\t\t}\n\t\treturn false;\n' in game_cpp[start:end] and
  '\t\tif (!bListed)\n\t\t\tbListed = isListedMajorCiv(kPlayer);' in game_cpp[start:end] and
  '\tif (!isListedMajorCiv(kPlayer) || kPlayer.getCivilizationType() == NO_CIVILIZATION)\n\t\treturn;\n\tSQLParticipantData kParticipants;\n\tint const iFormer = kParticipants.query(kPlayer.getID());' in game_cpp[start:end] and
  '\t\tif (!bListed || kPlayer.getCivilizationType() == NO_CIVILIZATION)\n\t\t\treturn -1;\n' in game_cpp[start:end] and
  'szCivKey.compare(kParticipants.queryCivKey(iParticipant)) != 0)' in game_cpp[start:end] and
  game_cpp[start:end].count('\tint const iParticipant = participantOf(kPlayer, bFirst);\n\tif (iParticipant < 0)\n\t\treturn;\n')==2)
 # In the cut block: the registration writes the settings after the participants, and a participant's row brings its name, its personality and its control.
 # XANA: 01-01-2027 Game labels typed in the game (Claude): the registration hands the settings the labels that it has taken
 # from the store (pLabels; NULL for those of the XML), and says in the log where they are from before it goes on to
 # the contacts. The one call without labels is that of completeDatabase: a loaded savegame takes nothing from the store.
 TAG_G='\t// XANA: 01-01-2027 Game labels typed in the game (Claude)\n'
 assert ('\t\trecordParticipant(*itPlayer);\n\t// XANA: 12-21-2026 (Claude) How the game is set up; after the participants, which the settings count\n\trecordSettings(pLabels); // XANA: 01-01-2027 (Claude) pLabels\n'
  +TAG_G in game_cpp[start:end] and
  '\t\tDB.logState(szLabels, CvDatabaseManager::STATUS_LOG_ONLY);\n\t\tSQLGameLabels::noteOutcome(bTyped ? SQLGameLabels::OUTCOME_USED_TYPED :\n\t\t\t\tSQLGameLabels::OUTCOME_USED_KEPT);\n\t}\n'
  # (a game that has given up its database since it took its labels has not used them: what was typed is given up)
  '\telse if (eLabels == SQLGameLabels::SOURCE_TYPED)\n\t{\n\t\tDB.logState("labels discarded: the game could not be registered",\n\t\t\t\tCvDatabaseManager::STATUS_LOG_ONLY);\n'
  '\t\tSQLGameLabels::noteOutcome(SQLGameLabels::OUTCOME_DISCARDED_NOT_REGISTERED);\n\t}\n'+TAG_G+
  '\t// XANA: 12-21-2026 (Claude) The contacts that the setup has made (a scenario\'s too)\n\trecordContacts();\n'   # XANA: 12-21-2026 (Claude) this line: first contacts
  '\t// XANA: 12-23-2026 The seed of a new game (Claude)\n' in game_cpp[start:end] and game_cpp.count('recordSettings();')==1   # (completeDatabase)
  and len(re.findall(r'\brecordSettings\(',code_of(game_cpp)))==3)   # (defined, called by the registration with the labels, called by completeDatabase without)
 # XANA: 12-23-2026 The seed of a new game (Claude): asked for once, by the registration, after everything that the registration
 # records and before its line in the log, which is its last statement; nothing else calls it, and a load does not.
 registration=game_cpp[start:game_cpp.index('\n}\n',start)]
 # XANA: 01-01-2027 (Claude) With the scope that came with the game's labels, or -1 for the XML's; and the screen's text names where the labels are from.
 assert registration.count('seedFromArchive(')==1 and registration.index('recordContacts();')<registration.index('CvString const szSeedNews = seedFromArchive(pLabels != NULL ? pLabels->iScope : -1);')<registration.index('DB.logState("game registered", CvDatabaseManager::STATUS_NEWS, szScreen);')
 assert '\tif (pLabels != NULL && DB.isValid())\n\t{\n\t\tbool const bTyped = (eLabels == SQLGameLabels::SOURCE_TYPED);\n' in registration,'labels count as used only while the game has its database'
 assert ('\t\tchar szScreen[100];\n\t\tsprintf(szScreen, "game registered (labels: %s)%s%.43s",\n\t\t\t\teLabels == SQLGameLabels::SOURCE_TYPED ? "typed" :\n'
  '\t\t\t\t(eLabels == SQLGameLabels::SOURCE_KEPT ? "kept" : "XML"),\n\t\t\t\tszSeedNews.empty() ? "" : "; ", szSeedNews.c_str());\n' in registration),'what the screen is told of a registration'
 DEBUG_CALL='\texportDebugCopy(); // XANA: 12-23-2026 The debug copy of the game\'s database (Claude)\n'
 assert registration.endswith('\t// XANA: 12-23-2026 The seed of a new game (Claude)\n'+DEBUG_CALL.rstrip('\n')) and registration.count('DB.logState(')==7   # (the others: a game that is not running, and XANA: 01-01-2027 (Claude) the labels: discarded in four places, typed or kept)
 # XANA: 12-23-2026 The debug copy of the game's database (Claude): CvGame checks the XML switch before asking
 # the manager, which looks for the path; it is asked for when a game has been set up (the last statement of the
 # registration, above), when the ending has been recorded (the last statement there, above too) and when a savegame
 # has been read, after the second chance of the archive. Only the Loop Memory trace also reads the switch.
 calls=[0,0]
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  code=code_of(path.read_text(errors='replace'))
  for i,what in enumerate([r'\bexportDebugCopy\(',r'SQL_DEBUG_EXPORT']):
   found=len(re.findall(what,code));calls[i]+=found
   assert found==0 or path.name in (['CvDatabaseManager.h','CvDatabaseManager.cpp','CvGame.h','CvGame.cpp'] if i==0 else ['CvGame.cpp']),(path.name,what)
 # XANA: 01-02-2027 (Claude) And when the labels of the running game have been changed: the last statement of CvGame::relabelInDatabase
 # before its answer (pinned with that function, further down). Nine references since then.
 assert calls==[9,2],calls   # Same two readers of the debug switch.
 trace=game_cpp[game_cpp.index('void CvGame::traceLoopMemory('):]
 trace=trace[:trace.index('\n}\n')]
 assert 'if (!CvDatabaseManager::isGameModeSupported() || defineInt("SQL_DEBUG_EXPORT", 0) == 0)\n\t\treturn;' in trace
 assert 'exportDebugCopy(' not in trace and 'DB.' not in trace
 assert trace.index('SQL_DEBUG_EXPORT') < trace.index('getLoopHistory()') < trace.index('AI_getLoopHistoryAttitude(')
 assert re.findall(r'traceLoopMemory\("(\w+)"',game_cpp)==['setup','load','relabel']   # XANA: 01-02-2027 (Claude) relabel: after a change of the labels (CvGame::relabelGame, pinned further down)
 assert game_cpp.count('\tif (!DB.isValid() || defineInt("SQL_DEBUG_EXPORT", 0) == 0)\n\t\treturn;\n\tDB.exportDebugCopy(500, &m_kLoopHistory, m_szLoopHistoryState.c_str());\n}\n')==1
 assert game_cpp.count('\tarchiveIfEnded(); // XANA: 12-21-2026 A second chance when an ended game is loaded (Claude)\n'+DEBUG_CALL)==1
 assert re.search(r'<DefineName>SQL_DEBUG_EXPORT</DefineName>\s*<iDefineIntVal>0</iDefineIntVal>',(ROOT/'Assets/XML/GlobalDefines_advc.xml').read_text(encoding='latin-1'))
 calls=0
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  found=len(re.findall(r'\bseedFromArchive\(',code_of(path.read_text(errors='replace'))));calls+=found
  assert found==0 or path.name in ('CvGame.h','CvGame.cpp'),path.name
 assert calls==3,calls   # declared, defined, called once (XANA: 01-02-2027 (Claude) a change of the labels does not call it: it asks requestSeed itself, below)
 # XANA: 01-01-2027 (Claude) Declared here as in CvGame.h (the list further up takes no function that returns a text)
 assert ' CvString seedFromArchive(int iScope = -1); ' in norm(part('GAME_H')) and '\tCvString seedFromArchive(int iScope = -1); ' in (DLL/'CvGame.h').read_text()
 # XANA: 12-23-2026 (Claude) The scope: asked once, as a text, and SEASON in the XML
 # XANA: 01-01-2027 (Claude) The request has the caller's scope if that is one, else the XML's: seedScope is still the only
 # reader of the define. It has three callers (four places with the function itself): the request; since Regenerate
 # Map keeps a game's scope, CvGame::keepGameLabels for a game whose history has no scope to hand on (pinned with
 # that function, further down); and CvGame::getGameLabelScope, which tells the screen of the typed labels what the
 # XML says (its sources 0 and 1, in one statement; pinned with the six functions of that screen, further down).
 # XANA: 01-02-2027 Game labels changed in the running game (Claude)
 # The request and what becomes of it are requestSeed's since that day: a function of CvGame (the manager's reader is for
 # CvGame alone), in the block that is compiled here, which was the body of seedFromArchive. It is handed the labels and the
 # scope of the request and the stage that the seed goes into, asks the XML's entries, the manager's reader and the
 # validator, and writes neither a line nor anything of the game. Two callers: seedFromArchive, with the labels of the
 # game's row, the caller's scope (-1: the XML's) and the game's own history, which it then gives its state and its line,
 # as before; and relabelInDatabase, with new labels, a new scope and a stage of its own (pinned with that function,
 # further down). The scope's two statements are as they were. The labels of a running game are changed with a scope that is
 # given, and seedScope has one caller more since the review of round 2, its fourth (five places with the function itself):
 # CvGame::getGameLabelScopeShown, which tells the popup "Game Details" and relabelInDatabase the scope of a game that has
 # none on record (its seed was refused at setup, or never asked for): the XML's, which is what keepGameLabels hands on
 # for such a game and what a registration would ask with. That statement is pinned with the function, further down.
 # seedScope is still the only reader of the define: the define's name stands in CvGame.cpp once, in that function (the
 # count a few lines below), and no caller reads the XML by itself.
 HEAD_R='void CvGame::requestSeed(const char* szSeries, const char* szSeason, int iScope,\n\tSeed::Stage& kStage, SeedAnswer& kAnswer) const\n{\n'
 request=game_cpp[game_cpp.index(HEAD_R,start):end];request=request[:request.index('\n}\n')+3];request_code=code_of(request)
 assert ('\tkRequest.iScope = ((iScope >= 0 && iScope < Seed::NUM_SCOPE_TYPES) ? iScope : seedScope());\n\tkStage.kCounts.iScope = kRequest.iScope;\n' in request
  and len(re.findall(r'\bseedScope\(',code_of(game_cpp)))==5 and 'CvString CvGame::seedFromArchive(int iScope)\n{\n' in game_cpp[start:end]),'the scope of the seed\'s request'
 assert (request_code.startswith(HEAD_R+'\tkStage = Seed::Stage();\n\tSeed::Request kRequest;\n') and '\tkRequest.szSeries = szSeries;\n\tkRequest.szSeason = szSeason;\n' in request_code
  and re.findall(r'\bDB\s*\.\s*(\w+)',request_code)==['readSeed'] and '\t\tCvDatabaseManager::SeedRead const eRead = DB.readSeed(kRequest, kStage, szReason);\n' in request_code
  and '\t\tif (eRead == CvDatabaseManager::SEED_READ)\n\t\t\tszReason = SQLSeedData::validate(kStage);\n' in request_code
  and re.findall(r'kAnswer\.szState = ([^;]*);',request_code)==['"OFF"','"NO_FILE"','"REFUSED"','"EMPTY"','(kStage.bWinsOnly ? "WINS_ONLY" : "SEEDED")']
  and re.findall(r'kAnswer\.szReason = ([^;]*);',request_code)==['NULL','szReason']
  # (what it says, word for word as seedFromArchive said it: the five lines for the log, and the two kinds of news, which the line of a seed repeats)
  and re.findall(r'\bsprintf\(kAnswer\.(sz\w+), "([^"]*)"',request_code)==[('szLine','seed: off'),('szLine','seed: none (no archive file)'),('szLine','seed: left out: %.12s'),('szLine','seed: none (%s)'),
   ('szNews','seed: %d games, strategy and wins only'),('szNews','seed: %d games, %d leaders, %d pairs'),('szLine','%s (%s)')]
  and '\tchar szLine[300]; ' in game_cpp[start:end] and '\tchar szNews[64]; ' in game_cpp[start:end]
  and request_code.endswith('\tif (kAnswer.szNews[0] == \'\\0\')\n\t{\n\t\t\n\t\tSeed::Counts const kCounts = kStage.kCounts;\n\t\tkStage = Seed::Stage();\n\t\tkStage.kCounts = kCounts;\n\t}\n}\n')
  and not re.search(r'\bm_\w+|\blog\w*\s*\(|\bexec\w*\s*\(|\bset[A-Z]\w*\s*\(|\badd[A-Z]\w*\s*\(|\bclearLoopHistory\b',request_code)),'CvGame::requestSeed asks, and writes nothing'
 seed_fn=game_cpp[game_cpp.index('CvString CvGame::seedFromArchive(int iScope)\n',start):end];seed_fn=re.sub(r'(?m)^[ \t]*\n','',code_of(seed_fn[:seed_fn.index('\n}\n')+3]))
 assert seed_fn==('CvString CvGame::seedFromArchive(int iScope)\n{\n\tif (!DB.isValid() || !SQLGameData().isRegistered())\n\t\treturn CvString();\n'
  '\tif (!m_szLoopHistoryState.empty())\n\t\treturn CvString();\n\tCvString szSeries;\n\tCvString szSeason;\n\tSQLSettingsData().queryLabels(szSeries, szSeason);\n'
  '\tSeedAnswer kAnswer;\n\trequestSeed(szSeries.GetCString(), szSeason.GetCString(), iScope, m_kLoopHistory, kAnswer);\n\tm_szLoopHistoryState = kAnswer.szState;\n'
  '\tDB.logState(kAnswer.szLine, kAnswer.szReason != NULL ? CvDatabaseManager::STATUS_PROBLEM :\n\t\t\tCvDatabaseManager::STATUS_LOG_ONLY);\n\treturn CvString(kAnswer.szNews);\n}\n'),'CvGame::seedFromArchive'
 calls=[0,0]
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  code=code_of(path.read_text(errors='replace'))
  for i,what in enumerate([r'\brequestSeed\s*\(',r'\breadSeed\s*\(']):
   found=len(re.findall(what,code));calls[i]+=found
   assert found==0 or path.name in (['CvGame.h','CvGame.cpp'] if i==0 else ['CvDatabaseManager.h','CvDatabaseManager.cpp','CvGame.cpp']),(path.name,what)
 assert calls==[4,3],calls   # (requestSeed: declared, defined, called by seedFromArchive and by relabelInDatabase; the reader: declared, defined, called by requestSeed)
 # What a request has come to is a structure of CvGame's own, declared in CvGame.h beside requestSeed and defined with it.
 assert ('\tstruct SeedAnswer;\n\tvoid requestSeed(const char* szSeries, const char* szSeason, int iScope,\n\t\t\tSeed::Stage& kStage, SeedAnswer& kAnswer) const;\n' in (DLL/'CvGame.h').read_text()
  and ' struct SeedAnswer; void requestSeed(const char* szSeries, const char* szSeason, int iScope, Seed::Stage& kStage, SeedAnswer& kAnswer) const;\n' in part('GAME_H')
  and game_cpp[start:end].index('struct CvGame::SeedAnswer\n{\n\tconst char* szState;')<game_cpp[start:end].index(HEAD_R)<game_cpp[start:end].index('CvString CvGame::seedFromArchive(int iScope)\n')),'CvGame::SeedAnswer'
 # XANA: 01-02-2027 Game labels changed in the running game (Claude)
 assert game_cpp.count('defineText("SQL_ARCHIVE_SEED_SCOPE")')==1 and re.search(r'<DefineName>SQL_ARCHIVE_SEED_SCOPE</DefineName>\s*<DefineTextVal>SEASON</DefineTextVal>',(ROOT/'Assets/XML/GlobalDefines_advc.xml').read_text(encoding='latin-1'))
 for name in ('SQL_ARCHIVE_SEED_GAMES','SQL_ARCHIVE_SEED_MIN_TURNS'):
  assert game_cpp.count('defineInt("%s", 10)'%name)==1 and re.search(r'<DefineName>%s</DefineName>\s*<iDefineIntVal>10</iDefineIntVal>'%name,(ROOT/'Assets/XML/GlobalDefines_advc.xml').read_text(encoding='latin-1')),name
 assert ('\t\tkPlayer.isHuman() || kPlayer.isHumanDisabled(), getGameTurn()))\n\t{\n' in game_cpp[start:end] and
  '\t\tnameParticipants();\n\t\trecordPersonality(kPlayer, true);\n\t\trecordControl(kPlayer, true);\n' in game_cpp[start:end] and
  game_cpp.count('recordPersonality(kPlayer, true);')==1 and game_cpp.count('recordControl(kPlayer, true);')==1 and game_cpp.count('nameParticipants();')==2)   # (the other one: completeDatabase)
 # A define that a mod's XML may lack is read without an assertion, which needs an include that no host test
 # would miss; and the three defines of the cross-save file are in the mod's XML, the labels as texts that say NONE.
 assert '#include "FVariableSystem.h"\n' in game_cpp[:game_cpp.index('void CvGame::')] and game_cpp[start:end].count('GC.getDefinesVarSystem()->GetVariable(szName);')==2
 # XANA: 01-01-2027 (Claude) The labels: both from the values that the game has taken, or both from the XML; nothing else sets them.
 assert ('void CvGame::recordSettings(SQLGameLabelValues const* pLabels)\n{\n' in game_cpp[start:end] and
  '\tif (pLabels != NULL)\n\t{\n\t\tbWritten = (bWritten && kSettings.setLabels(pLabels->szSeries.c_str(),\n\t\t\t\tpLabels->szSeason.c_str(), getUWAI().isEnabled()));\n\t}\n'
  '\telse\n\t{\n\t\tbWritten = (bWritten && kSettings.setLabels(defineText("SQL_ARCHIVE_SERIES"),\n\t\t\t\tdefineText("SQL_ARCHIVE_SEASON"), getUWAI().isEnabled()));\n\t}\n' in game_cpp[start:end]
  # XANA: 01-02-2027 (Claude) Nothing else at a registration or a load, that is. A third call: CvGame::relabelInDatabase, for a game whose labels are
  # changed before they are fixed, with the row's own bUWAI and never the option's (pinned with that function, further down).
  and len(re.findall(r'\bsetLabels\(',code_of(game_cpp)))==3),'the labels in CvGame::recordSettings'
 # XANA: 01-01-2027 (Claude) The Match: from where the two other labels are from, after them and before the type keys, and
 # with a command only if the text is one that the command would store (not empty, not the word NONE). Nothing else in
 # the DLL writes a Match. The define is read in one more place, which writes nothing: labelDefine, for the screen of
 # the typed labels (what the XML says, and the XML text that a box is compared with; pinned with the six functions of
 # that screen, further down). Hence two mentions in the code of CvGame.cpp.
 settings_fn=game_cpp[game_cpp.index('void CvGame::recordSettings(SQLGameLabelValues const* pLabels)\n',start):end];settings_fn=settings_fn[:settings_fn.index('\n}\n')]
 assert ('\tconst char* const szMatch = (pLabels != NULL ? pLabels->szMatch.c_str() :\n\t\t\tdefineText("SQL_ARCHIVE_MATCH"));\n'
  '\tif (szMatch != NULL && szMatch[0] != \'\\0\' && std::strcmp(szMatch, "NONE") != 0)\n\t\tbWritten = (bWritten && kSettings.setMatch(szMatch));\n'+TAG_G in settings_fn
  and settings_fn.index('kSettings.setLabels(defineText("SQL_ARCHIVE_SERIES"),')<settings_fn.index('kSettings.setMatch(szMatch)')<settings_fn.index('aszKeys[SQLSETTING_HANDICAP]')
  and code_of(settings_fn).count('setMatch(')==1 and code_of(settings_fn).count('szMatch')==6),'the Match in CvGame::recordSettings'
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  code=code_of(path.read_text(errors='replace'))
  found=(len(re.findall(r'\bsetMatch\(',code)),code.count('SQL_ARCHIVE_MATCH'),code.count('SQLCOMMAND_SETTINGS_SET_MATCH'))
  # XANA: 01-02-2027 (Claude) CvGame.cpp has a second call of setMatch: CvGame::relabelInDatabase, for a game whose Match is changed or taken away
  # before its labels are fixed (pinned with that function, further down). The define is still read in the same two places.
  want={'CvGame.cpp':(2,2,0),'CvSQLStructs.h':(1,0,0),'CvSQLStructs.cpp':(1,0,1),'CvSQLCommand.h':(0,0,1)}.get(path.name,(0,0,0))
  assert found==want,(path.name,found)
 # Its command is the last of the game's own, in the list and in the table.
 command_h=(DLL/'CvSQLCommand.h').read_text();command_cpp=(DLL/'CvSQLCommand.cpp').read_text()
 assert re.search(r'\tSQLCOMMAND_SEED_INFO_SET_LEFT_OUT,\n(?:\t//[^\n]*\n|\t/\*.*?\*/\n)*\tSQLCOMMAND_SETTINGS_SET_MATCH,\n\t//[^\n]*\n#ifdef SQL_EXAMPLE_COMMANDS\n',command_h,re.S),'the place of the Match\'s command in the list'
 assert ('\t\t,\n\t\t// SQLCOMMAND_SETTINGS_SET_MATCH\n' in command_cpp and
  '\t\t{\n\t\t\t"SettingsSetMatch",\n\t\t\t"UPDATE GameSettings SET szMatch = nullif(nullif(:szMatch, \'\'), \'NONE\');",\n\t\t\tfalse,\n\t\t\t1,\n\t\t\t{\n\t\t\t\t{ ":szMatch", SQLPARAM_TEXT }\n\t\t\t}\n\t\t}\n'
  '\t\t// XANA: 01-01-2027 Game labels typed in the game (Claude)\n#ifdef SQL_EXAMPLE_COMMANDS\n' in command_cpp),'the row of the Match\'s command'
 assert ('kSettings.add(defineInt("SAVE_VERSION", 0),' in game_cpp[start:end]
  and '\t\t\tisScenario() || GC.getInitCore().getScenario());\n' in game_cpp[start:end])
 xml=(ROOT/'Assets/XML/GlobalDefines_advc.xml').read_bytes().decode('ascii')
 assert '\n' not in xml.replace('\r\n',''),'GlobalDefines_advc.xml has Windows line endings'
 for label in ['SQL_ARCHIVE_SERIES','SQL_ARCHIVE_SEASON','SQL_ARCHIVE_MATCH']:   # XANA: 01-01-2027 (Claude) the Match
  assert '\t<Define>\r\n\t\t<DefineName>%s</DefineName>\r\n\t\t<DefineTextVal>NONE</DefineTextVal>\r\n\t</Define>\r\n'%label in xml,label
 assert '\t<Define>\r\n\t\t<DefineName>SQL_ARCHIVE_WRITE</DefineName>\r\n\t\t<iDefineIntVal>1</iDefineIntVal>\r\n\t</Define>\r\n' in xml
 for name in ['SQL_ARCHIVE_SERIES','SQL_ARCHIVE_SEASON','SQL_ARCHIVE_MATCH','SQL_ARCHIVE_WRITE','SAVE_VERSION']: assert xml.count('<DefineName>%s</DefineName>'%name)==1,name
 # XANA: 01-01-2027 (Claude) The three labels are three entries in a row, under one comment that names the third.
 assert ('\t</Define>\r\n\t<Define>\r\n\t\t<DefineName>SQL_ARCHIVE_SEASON</DefineName>\r\n\t\t<DefineTextVal>NONE</DefineTextVal>\r\n\t</Define>\r\n'
  '\t<Define>\r\n\t\t<DefineName>SQL_ARCHIVE_MATCH</DefineName>\r\n' in xml and xml.index('SQL_ARCHIVE_MATCH is a third label')<xml.index('<DefineName>SQL_ARCHIVE_SERIES</DefineName>')
  and xml.count('SQL_ARCHIVE_MATCH')==2),'the entry of the Match in GlobalDefines_advc.xml'
 # The stand-ins are what the DLL has: the variable's members and the names of its types, UWAI's accessor,
 # the players' accessors, the infos' names, and the accessors of the settings.
 var_h=(DLL/'FVariableSystem.h').read_text()
 assert ('FVariable const* GetVariable(char const* szVariable) const;' in var_h and '\tFVARTYPE_INT,' in var_h and '\tFVARTYPE_STRING,' in var_h and
  'int\t\t\tm_iValue;' in var_h and 'char*\t\tm_szValue;' in var_h and 'eVariableType\tm_eType;' in var_h)
 assert 'bool isEnabled(bool bInBackground = false) const;' in (DLL/'UWAI.h').read_text() and '#define getUWAI() GC.AI_getGame().uwai()' in (DLL/'UWAI.h').read_text()
 player_h=(DLL/'CvPlayer.h').read_text();globals_h=(DLL/'CvGlobals.h').read_text();real_game_h=(DLL/'CvGame.h').read_text()
 assert ('LeaderHeadTypes getPersonalityType() const { return m_ePersonalityType; }' in player_h and '\tDllExport LeaderHeadTypes getLeaderType() const' in player_h and
  '\t\treturn GC.getInitCore().getLeader(getID());\n' in player_h and 'DllExport bool isHuman() const { return m_bHuman; }' in player_h and
  '\tbool isHumanDisabled() /* advc.127: */ const // and exposed to Python\n\t{\n\t\treturn m_bDisableHuman;\n' in player_h)
 assert 'DllExport wchar const* getDescription(uint uiForm = 0) const;' in (DLL/'CvInfo_Base.h').read_text() and 'DllExport const wchar* getShortDescription(uint uiForm = 0);' in (DLL/'CvInfo_Civilization.h').read_text()
 assert 'typedef wchar_t\t\t\t\twchar;' in (DLL/'IntegerTraits.h').read_text()
 for decl in ['HandicapTypes getHandicapType() const','HandicapTypes getAIHandicap() const','EraTypes getStartEra() const','CalendarTypes getCalendar() const','GameSpeedTypes getGameSpeedType() const',
   'int getStartYear() const','int getMaxTurns() const','bool isScenario() const','bool isOption(GameOptionTypes eIndex) const','bool isVictoryValid(VictoryTypes eVictory) const']: assert decl in real_game_h,decl
 map_h=(DLL/'CvMap.h').read_text();init_h=(DLL/'CvInitCore.h').read_text()
 for decl in ['WorldSizeTypes getWorldSize() const','ClimateTypes getClimate() const','SeaLevelTypes getSeaLevel() const','int getGridWidth() const','int getGridHeight() const']: assert decl in map_h,decl
 assert 'DllExport CvWString getMapScriptName() const;' in init_h and 'bool getScenario() const;' in init_h and 'char const* getName() const { return m_sName.c_str(); }' in (DLL/'ModName.h').read_text()
 assert ('FVariableSystem const* getDefinesVarSystem() const { return m_VarSystem; }' in globals_h and 'CvMap& getMap() const { return *m_map; }' in globals_h and
  '#define NUM_GAMEOPTION_TYPES (GC.getNumGameOptions())' in globals_h and 'ModName const& getModName() const { return m_modName; }' in globals_h)
 # XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
 # XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)
 # What a loaded game adds to its record: directly after the line that says what was read, and
 # after the game's iterators have been brought up to date (the function goes through the players).
 assert 'DllExport bool isAlive() const' in player_h
 read=game_cpp[game_cpp.index('void CvGame::onAllGameDataRead()\n'):];read=read[:read.index('\n}\n')]
 assert ('\tDB.logState("savegame read", CvDatabaseManager::STATUS_LOG_ONLY);\n'
  '\tcompleteDatabase(); // XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)\n' in read and game_cpp.count('completeDatabase();')==1),'the call of CvGame::completeDatabase in CvGame::onAllGameDataRead'
 assert read.index('\tGC.getAgents().gameStart(true); // advc.agent\n')<read.index('DB.logState("savegame read"')
 # In the cut block: the upgrade first, then names and settings, then the first rows. Those only at the load
 # that upgrades a savegame from before version 3 (the version that brought the two tables, not this DLL's
 # version), only for a game that is running and has no ending, and for the dead as well as for the living.
 done=game_cpp[game_cpp.index('void CvGame::completeDatabase()\n',start):end];done=done[:done.index('\n}\n')]
 assert (done.index('recordUpgrade(iLoadedVersion, SQL_SCHEMA_VERSION, getGameTurn())')<done.index('\tnameParticipants();\n\trecordSettings();\n')<done.index('recordPersonality(*itPlayer, true);')
  and '\tif (iLoadedVersion > 0 && iLoadedVersion < 3 && DB.isValid() &&\n\t\tgetGameState() == GAMESTATE_ON && !SQLGameData().isEnded())\n\t{\n'
  '\t\tfor (PlayerIter<EVER_ALIVE> itPlayer; itPlayer.hasNext(); ++itPlayer)\n\t\t{\n\t\t\trecordPersonality(*itPlayer, true);\n\t\t\tif (itPlayer->isAlive())\n\t\t\t\trecordControl(*itPlayer, true);\n\t\t}\n' in done
  and game_cpp.count('recordPersonality(*itPlayer, true);')==1 and game_cpp.count('recordControl(*itPlayer, true);')==1)
 # XANA: 12-21-2026 A load that ends AI Auto Play gets its control row (Claude)
 # After the first rows and the contacts of an older savegame, and at every load: who plays each living major civ
 # goes to recordControl, which writes a change only. Whether the line "completed" is logged has been decided
 # before that loop, by the commands up to there (it is about what a savegame lacked), and it is logged after it.
 TAG_L="\t// XANA: 12-21-2026 A load that ends AI Auto Play gets its control row (Claude)\n"
 assert (done.count(TAG_L)==2 and '\t}\n'+TAG_L in done and '\tbool const bCompleted = (DB.getNumCommandsExecuted() != iCommands);\n' in done and
  '\tif (DB.isValid())\n\t{\n\t\tfor (PlayerIter<MAJOR_CIV> itPlayer; itPlayer.hasNext(); ++itPlayer)\n\t\t\trecordControl(*itPlayer, false);\n\t}\n'+TAG_L+
  '\tif (DB.isValid() && bCompleted)' in done),'the loop over the living in CvGame::completeDatabase'
 assert (done.index('recordControl(*itPlayer, true);')<done.index('\t\trecordContacts();\n')<done.index('bool const bCompleted = ')<done.index('recordControl(*itPlayer, false);')
  <done.index('if (DB.isValid() && bCompleted)')<done.index('"savegame of schema version %d completed"'))
 assert done.count('getNumCommandsExecuted()')==2 and done.count('bCompleted')==2+1 and game_cpp.count('recordControl(*itPlayer, false);')==1   # (bCompleted: once more in a comment)
 assert len(re.findall(r'\brecordControl\(',game_cpp))==4 and len(re.findall(r'\brecordControl\(',game_cpp[start:end]))==4   # (its definition, the two first rows, the loop)
 # XANA: 12-21-2026 A load that ends AI Auto Play gets its control row (Claude)
 # The manager remembers the version of the image that it loaded, and forgets it with the database.
 manager_cpp=(DLL/'CvDatabaseManager.cpp').read_text()
 assert manager_cpp.count('m_iLoadedVersion = 0;')==2 and manager_cpp.count('m_iLoadedVersion = iVersion;')==1 and manager_cpp.count('m_iLoadedVersion')==3
 gone=manager_cpp[manager_cpp.index('bool CvDatabaseManager::uninit()\n'):];gone=gone[:gone.index('\n}\n')];assert 'm_iLoadedVersion = 0;' in gone
 loaded=manager_cpp[manager_cpp.index('bool CvDatabaseManager::loadImage(FDataStreamBase* pStream)\n'):];loaded=loaded[:loaded.index('\n}\n')]
 assert loaded.index('!writeSchemaToDatabase(iVersion)')<loaded.index('m_iLoadedVersion = iVersion;')<loaded.index('logEvent(szLoaded, iSize, uiHash, STATUS_NEWS);') and loaded.count('m_iLoadedVersion')==1
 # The stand-ins are what the DLL has: the game's state, and an iterator that also lists the dead.
 # XANA: 12-21-2026 (Claude) (It lists the barbarians' player as well, last, and it can list a player twice: see the block "One end row" below.)
 assert '\tDllExport GameStateTypes getGameState() const' in real_game_h and re.search(r'enum GameStateTypes \{ GAMESTATE_ON, GAMESTATE_OVER, GAMESTATE_EXTENDED \};',part('STUB'))
 assert 'ENUM_START(GameState, GAMESTATE)\n\tGAMESTATE_ON,\n\tGAMESTATE_OVER,\n\tGAMESTATE_EXTENDED,\n' in (DLL/'CvEnums.h').read_text()
 assert '\tEVER_ALIVE,\n' in (DLL/'AgentPredicates.h').read_text() and '\tDO(EVER_ALIVE) \\\n' in (DLL/'AgentIterator.cpp').read_text()
 assert ('\t\tif (!pPlayer->isEverAlive())\n\t\t\tcontinue;\n\t\tif (!pPlayer->isBarbarian())\n\t\t\tplayerSeqCache(CIV_EVER_ALIVE).push_back(pPlayer);\n' in (DLL/'CvAgents.cpp').read_text()
  and '(eSTATUS == EVER_ALIVE && eRELATION == ANY_AGENT_RELATION) ?\n\t\t\tCvAgents::CIV_EVER_ALIVE :' in (DLL/'AgentIterator.h').read_text())
 # XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)
 # XANA: 12-21-2026 First contacts in the game's database (Claude)
 # CvTeam::meet tells the game directly after it has marked the two teams as met, and nothing
 # else marks teams as met. No test compiles CvTeam.cpp: the text is all that can be checked here.
 TAG_M="\t// XANA: 12-21-2026 First contacts in the game's database (Claude)\n"
 meet=team_cpp[team_cpp.index('void CvTeam::meet(TeamTypes eTeam, bool bNewDiplo,'):];meet=meet[:meet.index('\n}\n')]
 assert ('{\n\tif (isHasMet(eTeam))\n\t\treturn;\n\tCvTeam& kTeam = GET_TEAM(eTeam);\n'
  '\tCvPlot const* pAt = makeHasMet(eTeam, bNewDiplo, pData);\n\tCvPlot const* pOtherAt = kTeam.makeHasMet(getID(), bNewDiplo, pData);\n'
  +TAG_M+'\tGC.getGame().recordContact(getID(), eTeam);\n'+TAG_M in meet),'the call of CvGame::recordContact in CvTeam::meet'
 assert team_cpp.count('recordContact(')==1 and meet.count('return')==1 and 'recordContacts' not in team_cpp
 assert team_cpp.count('traceLoopMemory(')==1 and meet.index('kTeam.AI().AI_updateAttitude(') < meet.index('traceLoopMemory("contact", getID(), eTeam)')
 nocomment=lambda t:re.sub(r'//[^\n]*','',re.sub(r'/\*.*?\*/','',t,flags=re.S))
 team_code=nocomment(team_cpp)
 assert re.findall(r'm_aiHasMetTurn\s*\.\s*(\w+)',team_code)==['reset','resetVal','set','read','readArray','set','write'],'a new place that changes the has-met turns: tell the game\'s record'
 assert len(re.findall(r'\bmakeHasMet\(',team_code))==3 and len(re.findall(r'\bmakeHasMet\(',nocomment(meet)))==2
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  if path.name in ('CvTeam.cpp','CvTeam.h'): continue
  other=nocomment(path.read_text(errors='replace'));assert 'm_aiHasMetTurn' not in other and not re.search(r'\bmakeHasMet\(',other),path.name
 # What the stand-in for teams assumes: "not met" is a turn below 0, the accessors, and the team limits.
 team_h=(DLL/'CvTeam.h').read_text()
 assert ('\t\treturn (m_aiHasMetTurn.get(eOther) >= 0); // advc.091\n' in team_h and
  '\tint getHasMetTurn(TeamTypes eOther) const { return m_aiHasMetTurn.get(eOther); }' in team_h and
  '\tArrayEnumMap<TeamTypes,int,short,-1> m_aiHasMetTurn; // advc.091\n' in team_h and nocomment(team_h).count('m_aiHasMetTurn')==3)
 for decl in ['bool isMajorCiv() const','bool isAlive() const','PlayerTypes getLeaderID() const','\tbool isAtWar(TeamTypes eIndex) const']: assert decl in team_h,decl
 enums=(DLL/'CvEnums.h').read_text()
 assert '\tMAX_CIV_PLAYERS = 18,\n' in enums and 'enum TeamTypes\n{\n\tNO_TEAM = -1,\n\tBARBARIAN_TEAM = MAX_CIV_PLAYERS,\n\tMAX_CIV_TEAMS = BARBARIAN_TEAM,\n\tMAX_TEAMS\n};' in enums
 assert 'enum TeamTypes { NO_TEAM=-1, BARBARIAN_TEAM=18, MAX_CIV_TEAMS=BARBARIAN_TEAM, MAX_TEAMS, ' in part('GAME_H')
 # Only CvGame::recordContacts says "from existing state": the call in CvTeam::meet has two arguments
 # (pinned above), and CvGame.cpp has one caller, inside the block that is compiled here.
 # XANA: 12-23-2026 (Claude) Three: the function, the loop of recordContacts, and the loop of recordCivChange, both from existing state
 assert len(re.findall(r'\brecordContact\(',game_cpp))==3 and len(re.findall(r'\brecordContact\(',game_cpp[start:end]))==3,'another caller of CvGame::recordContact in CvGame.cpp: from existing state, or not?'
 assert '\t\tif (i != eTeam)\n\t\t\trecordContact(eTeam, static_cast<TeamTypes>(i), true);\n' in game_cpp[start:end],'CvGame::recordCivChange tells of contacts from existing state'
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.inl')):
  if path.name not in ('CvTeam.cpp','CvGame.cpp'): assert not re.search(r'\brecordContacts?\(',path.read_text(errors='replace')),path.name
 # The contacts that nothing recorded when they were made are written in two places, both in the block
 # that is compiled here: at the end of the registration (pinned above), and when a savegame from before
 # version 3 is completed, inside the condition of the first rows and after them (the function "done").
 assert game_cpp.count('recordContacts();')==2 and game_cpp[start:end].count('recordContacts();')==2
 assert ('\t\t\t\trecordControl(*itPlayer, true);\n\t\t}\n\t'+TAG_M in done and
  '\t\trecordContacts();\n\t'+TAG_M+'\t}\n'+TAG_L in done and   # XANA: 12-21-2026 (Claude) TAG_L: the loop over the living follows (pinned above)
  done.index('\tif (iLoadedVersion > 0 && iLoadedVersion < 3 && DB.isValid() &&\n')<done.index('recordControl(*itPlayer, true);')<done.index('\t\trecordContacts();\n'))
 # XANA: 12-21-2026 First contacts in the game's database (Claude)
 # XANA: 12-21-2026 Eliminations in the game's database (Claude)
 # No host test compiles CvPlayer.cpp: the text of the two hooks is all that can be checked here.
 # The note of a last city: in CvPlayer::acquireCity, directly after the old city is gone (the old owner's
 # city count has dropped by then), for an old owner without a city, with who gets the city and whether by
 # conquest. Before the new city exists and before anybody is told (Python's cityAcquired could end the
 # game), and before the old owner is killed at the end of the function, which no return statement precedes.
 TAG_X="\t// XANA: 12-21-2026 Eliminations in the game's database (Claude)\n"
 acquire=player_cpp[player_cpp.index('void CvPlayer::acquireCity('):player_cpp.index('void CvPlayer::keepCity(')]
 assert ("\tpOldCity->kill(false, /* advc.001: */ false); // Don't bump units yet\n\tpOldCity = NULL; // advc: Mustn't be accessed past this point\n"+TAG_X in acquire and
  '\tif (GET_PLAYER(eOldOwner).getNumCities() <= 0)\n\t\tGC.getGame().recordLastCityLoss(eOldOwner, getID(), bConquest);\n'+TAG_X in acquire),'the call of CvGame::recordLastCityLoss in CvPlayer::acquireCity'
 assert (acquire.index('PlayerTypes const eOldOwner = pOldCity->getOwner();')<acquire.index('pOldCity->kill(false,')<acquire.index('recordLastCityLoss(')<acquire.index('CvCity* pNewCity = initCity(')
  <acquire.index('CvEventReporter::getInstance().cityAcquired(')<acquire.index('\t\tGET_PLAYER(eOldOwner).verifyAlive();\n')),'the order of things in CvPlayer::acquireCity'
 assert player_cpp.count('recordLastCityLoss(')==1 and not re.search(r'\breturn\b',nocomment(acquire)) and 'FAssert(!bConquest || !bTrade);' in acquire
 # A death: CvPlayer::setAlive tells the game first, while the player still has its cities and the game
 # its score, and before the wars of its team end (changeAliveCount: the war's ELIMINATION row follows the death's row).
 alive=player_cpp[player_cpp.index('void CvPlayer::setAlive(bool bNewValue)\n'):player_cpp.index('void CvPlayer::verifyAlive()\n')]
 assert (alive.startswith('void CvPlayer::setAlive(bool bNewValue)\n{\n\tif (isAlive() == bNewValue)\n\t\treturn;\n'+TAG_X) and
  '\tif (!bNewValue)\n\t\tGC.getGame().recordElimination(*this);\n'+TAG_X+'\t/*\t<advc.003m> Moved up b/c' in alive),'the call of CvGame::recordElimination in CvPlayer::setAlive'
 assert (alive.index('recordElimination(*this);')<alive.index('\t\tkillUnits(); // </advc.003m>\n')<alive.index('\tm_bAlive = bNewValue;\n')<alive.index('changeAliveCount(isAlive() ? 1 : -1);')
  <alive.index('\t\tkillCities();\n')<alive.index('\tkGame.setScoreDirty(true);\n')) and player_cpp.count('recordElimination(')==1
 # Every death passes that function: nothing else clears the flag (reset and setAlive assign it, read
 # reads it), and nothing but CvPlayer::verifyAlive and the setup of a player calls the function. And
 # every change of a city's owner passes acquireCity, which ten places call or define.
 player_code=nocomment(player_cpp)
 assert len(re.findall(r'm_bAlive\s*=[^=]',player_code))==2 and len(re.findall(r'\bsetAlive\(',player_code))==5 and len(re.findall(r'\bsetAlive\(false\)',player_code))==2,'a new place where a player dies: tell the game\'s record'
 owners=0
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.inl')):
  other=nocomment(path.read_text(errors='replace'));owners+=len(re.findall(r'\bacquireCity\(',other))
  if path.name!='CvPlayer.cpp': assert not re.search(r'\bsetAlive\(|m_bAlive\s*=[^=]|\brecordElimination\(|\brecordLastCityLoss\(',other) or path.name=='CvGame.cpp',path.name
 assert owners==10,'a new caller of CvPlayer::acquireCity: does it pass bConquest as the others do?'
 # (CvGame.cpp: the two functions, and since step A11 the call for a death that is not confirmed, inside the block that is compiled here.)
 assert len(re.findall(r'\brecordElimination\(|\brecordLastCityLoss\(',game_cpp))==3 and len(re.findall(r'\brecordElimination\(|\brecordLastCityLoss\(',game_cpp[start:end]))==3 and len(re.findall(r'\bsetAlive\(|m_bAlive',nocomment(game_cpp)))==0
 # The deferred death: the human's player is not killed inside acquireCity while AI Auto Play runs it,
 # but when the game is next updated (CvGame::testAlive), after CvGame::doTurn has tested for a victory.
 assert ('\tif (eOldOwner != NO_PLAYER &&\n' in acquire and '\t\t!GET_PLAYER(eOldOwner).isHumanDisabled())\n\t{\n\t\tGET_PLAYER(eOldOwner).verifyAlive();\n' in acquire)
 # The stand-ins are what the DLL has: a player's number of cities, and the score that the game has stored for a player.
 assert '\tDllExport int getNumCities() const' in player_h and '\tDllExport int getPlayerScore(PlayerTypes ePlayer) const' in real_game_h and '\t\treturn m_aiPlayerScore.get(ePlayer);\n' in real_game_h
 # XANA: 12-21-2026 Eliminations in the game's database (Claude)
 # XANA: 12-21-2026 The ending in the game's database (Claude)
 # No host test compiles CvGame::setWinner or CvGame::setGameState: their text is all that can be checked here.
 # setWinner notes whose player AI Auto Play runs before it reports the victory (the Auto Play script ends
 # Auto Play in that event), and forgets the note when it is through. The note is a member that is not saved.
 TAG_F="\t// XANA: 12-21-2026 The ending in the game's database (Claude)\n"
 winner=game_cpp[game_cpp.index('void CvGame::setWinner(TeamTypes eNewWinner, VictoryTypes eNewVictory)\n'):];winner=winner[:winner.index('\n}\n')+3]
 assert ('\tm_eWinner = eNewWinner;\n\tm_eVictory = eNewVictory;\n'+TAG_F in winner and
  '\tm_eAutoPlayHost = autoPlayHost();\n'+TAG_F+'\t// advc.707: Handled by RiseFall::prepareForExtendedGame\n\tif (!isOption(GAMEOPTION_RISE_FALL))\n'
  '\t{\t// AI_AUTO_PLAY_MOD, 07/09/08, jdog5000:\n\t\tCvEventReporter::getInstance().victory(eNewWinner, eNewVictory);\n\t}\n' in winner),'the note of the Auto Play host in CvGame::setWinner'
 assert winner.endswith("\tgDLL->UI().setDirty(Soundtrack_DIRTY_BIT, true);\n\tm_eAutoPlayHost = NO_PLAYER; // XANA: 12-21-2026 The ending in the game's database (Claude)\n}\n"),'the end of CvGame::setWinner'
 assert (winner.index('m_eAutoPlayHost = autoPlayHost();')<winner.index('\t\tCvEventReporter::getInstance().victory(eNewWinner, eNewVictory);\n')<winner.index('setGameState(GAMESTATE_EXTENDED);')
  <winner.index('else setGameState(GAMESTATE_OVER);')<winner.index('m_eAutoPlayHost = NO_PLAYER;') and len(re.findall(r'\breturn\b',nocomment(winner)))==1 and
  winner.index('\t\treturn;\n')<winner.index('m_eWinner = eNewWinner;'))
 assert ("\tm_bRetiring = false; // XANA: 12-20-2026 War history in the game's database (Claude)\n\tm_eAutoPlayHost = NO_PLAYER; // XANA: 12-21-2026 The ending in the game's database (Claude)\n" in game_cpp and
  game_cpp.count('m_eAutoPlayHost')==4 and len(re.findall(r'm_eAutoPlayHost\s*=[^=]',game_cpp))==3 and game_cpp.count('autoPlayHost()')==2)   # (the call in setWinner, and the function)
 assert ('\tbool m_bRetiring; // XANA: 12-20-2026 (Claude) Only inside CvGame::retire. Not saved.\n'
  '\tPlayerTypes m_eAutoPlayHost; // XANA: 12-21-2026 (Claude) Only inside CvGame::setWinner. Not saved.\n' in real_game_h)
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  if path.name not in ('CvGame.cpp','CvGame.h'): assert 'm_eAutoPlayHost' not in path.read_text(errors='replace') and not re.search(r'\b(recordFinalStandings|autoPlayHost|isAwaitingEnding)\(',path.read_text(errors='replace')),path.name
 # Why the note: the script's handler of the victory event, and what ends Auto Play does to the flag.
 script=(ROOT/'Assets/Python/Contrib/AIAutoPlay.py').read_text(errors='replace').replace('\r\n','\n')
 assert '\tdef onVictory( self, argsList ) :\n\t\tself.checkPlayer()\n\t\tgame.setAIAutoPlay(0)\n' in script,'the victory handler of the Auto Play script'
 # setGameState: the first time the state leaves GAMESTATE_ON, the standings with that note and then the ending.
 assert ('\tif (bFirstEnding)\n\t{\n\t'+TAG_F in state and '\t\trecordFinalStandings(m_eAutoPlayHost);\n\t'+TAG_F+'\t\tTeamTypes const eWinner = getWinner();\n' in state),'the call of CvGame::recordFinalStandings in CvGame::setGameState'
 assert (state.index('m_eGameState = eNewValue;')<state.index('\tif (bFirstEnding)\n\t{\n')<state.index('recordFinalStandings(m_eAutoPlayHost);')<state.index('recordEnding(eNewValue == GAMESTATE_OVER,')
  <state.index('CvEventReporter::getInstance().gameEnd();') and game_cpp.count('recordFinalStandings(')==2)   # (the call, and the function)
 # In the cut block. The game records while it is running and has no ending; the functions of the ending ask
 # without the state; and a player joins the record of a registered game only while the game is recording.
 block=game_cpp[start:end]
 assert ('bool CvGame::isRecordingHistory() const\n{\n' in block and
  '\treturn (DB.isValid() && isFinalInitialized() && SQLGameData().isRegistered() &&\n\t\t\tgetGameState() == GAMESTATE_ON && !SQLGameData().isEnded());\n}\n' in block and
  'bool CvGame::isAwaitingEnding() const\n{\n\treturn (DB.isValid() && isFinalInitialized() && SQLGameData().isRegistered() &&\n\t\t\t!SQLGameData().isEnded());\n}\n' in block)
 assert ('void CvGame::recordParticipant(CvPlayer const& kPlayer)\n{\n\tif (!DB.isValid())\n\t\treturn;\n'+TAG_F in block and
  '\tif (!isRecordingHistory())\n\t\treturn;\n'+TAG_F+'\tif (SQLParticipantData().add(kPlayer.getID(),\n' in block)
 assert block.count('isAwaitingEnding()')==4 and '\tif (bConfirmed ? !isRecordingHistory() : !isAwaitingEnding())\n\t\treturn;\n' in block   # (the function, the standings, the ending, a death that is not confirmed)
 structs_cpp=(DLL/'CvSQLStructs.cpp').read_text()
 assert ('bool SQLParticipantData::setParent(PlayerTypes ePlayer, PlayerTypes eParent, int iTurn)\n{\n'
  '\t// XANA: 12-21-2026 (Claude) Nothing is added to the record of a game that has its ending\n\tif (SQLGameData().isEnded())\n\t\treturn false;\n' in structs_cpp)
 # The stand-ins are what the DLL has: a player's team, and a team's leader (see the block of the contacts).
 assert '\tDllExport TeamTypes getTeam() const { return m_eTeamType; }' in player_h
 # XANA: 12-21-2026 The ending in the game's database (Claude)
 # XANA: 12-21-2026 One end row for a participant whose player is listed twice (Claude)
 # What the game's loops over its players have to reckon with, and what the stand-in for PlayerIter takes from
 # the DLL (no host test compiles CvAgents.cpp or AgentIterator.h: their text is all that can be checked here).
 # PlayerIter<EVER_ALIVE> walks the sequence of the civs that were ever alive as it is, without a filter, and
 # then hands out the barbarians' player; PlayerIter<MAJOR_CIV> walks the sequence of the living major civs,
 # without the barbarians (in the enum MAJOR_CIV is not below CIV_ALIVE).
 agents_cpp=(DLL/'CvAgents.cpp').read_text();iterator_h=(DLL/'AgentIterator.h').read_text()
 assert ('#define bAPPLY_FILTERS (eCACHE_SUBSETEQ == CvAgents::NO_CACHE)\n' in iterator_h and
  '#define bADD_BARBARIANS (eSTATUS < CIV_ALIVE && eRELATION != VASSAL_OF && \\\n' in iterator_h and
  '\t\t\tcase 0:\n\t\t\t\tm_pNext = getBarbarianAgent();\n\t\t\t\tm_iPos++;\n' in iterator_h and
  '(eSTATUS == MAJOR_CIV && eRELATION == ANY_AGENT_RELATION) ?\n\t\t\tCvAgents::MAJOR_ALIVE :' in iterator_h)
 assert re.search(r'enum AgentStatusPredicate\s*\{\s*ANY_AGENT_STATUS,\s*EVER_ALIVE,.*?\bALIVE,.*?\bCIV_ALIVE,.*?\bMAJOR_CIV,',(DLL/'AgentPredicates.h').read_text(),re.S)
 # A player's entry is taken out of the sequences of the living when it dies, and never out of the sequence of
 # those ever alive. A colony's player is added to all three, to the last without a look whether its slot has
 # an entry there (bAssertSuccess false; and the insertion does not depend on that look). So a colony in a slot
 # that had a holder is listed twice by PlayerIter<EVER_ALIVE>, the entries next to each other, and once by
 # PlayerIter<MAJOR_CIV>, until the sequences are built anew, which a load does (gameStart: pinned above).
 defeated=agents_cpp[agents_cpp.index('void CvAgents::playerDefeated(PlayerTypes eDeadPlayer)\n'):agents_cpp.index('void CvAgents::playerSetAliveInGame(')]
 assert ('EVER_ALIVE' not in defeated and '\teraseFromSeqCache(playerSeqCache(CIV_ALIVE), eDeadPlayer);\n'
  '\tif (!GET_PLAYER(eDeadPlayer).isMinorCiv())\n\t\teraseFromSeqCache(playerSeqCache(MAJOR_ALIVE), eDeadPlayer);\n' in defeated)
 assert ('void CvAgents::colonyCreated(PlayerTypes eNewPlayer)\n{\n'
  "\t// Normally, players shouldn't be reused; if reuse does occur, call should still succeed.\n\tplayerSetAliveInGame(eNewPlayer, false);\n}\n" in agents_cpp and
  '\tif (!bRevive)\n\t\tinsertIntoVector(playerSeqCache(CIV_EVER_ALIVE), pPlayer, false);\n'
  '\tinsertIntoVector(playerSeqCache(CIV_ALIVE), pPlayer);\n\tif (!pPlayer->isMinorCiv())\n\t{\n\t\tinsertIntoVector(playerSeqCache(MAJOR_ALIVE), pPlayer);\n' in agents_cpp and
  '\t\t\tFAssert (!bAssertSuccess || iPosID != iAgentID);\n\t\t\tif (iPosID > iAgentID)\n\t\t\t\tbreak;\n\t\t}\n\t\tv.insert(pos, pAgent);\n\t}\n' in agents_cpp)
 assert 'void CvAgents::gameStart(bool bFromSaveGame)\n{\n\tupdateAllCachedSequences();\n' in agents_cpp
 # Such a colony exists: a human player's colony gets the slot of a dead player when no slot is unused, and
 # CvPlayer::initInGame tells CvAgents of it (pinned above: colonyCreated follows recordParticipant).
 reuse=player_cpp[player_cpp.index('PlayerTypes CvPlayer::getSplitEmpirePlayer('):];reuse=reuse[:reuse.index('\n}\n')]
 assert ('\t\tif (!isHuman())\n\t\t\treturn NO_PLAYER; // </kekm.24>\n\t\tfor (PlayerIter<EVER_ALIVE> itPlayer; itPlayer.hasNext(); ++itPlayer)\n\t\t{\n'
  '\t\t\tif (!itPlayer->isAlive())\n\t\t\t{\n\t\t\t\teNewPlayer = itPlayer->getID();\n' in reuse)
 # The loops of the cut block over the game's players: these seven, and no loop over teams or members. Two
 # only read (participantOf, autoPlayHost). Three hand each player to a function that writes a change only
 # and asks first whether the player's slot has a participant, which the barbarians' has not (the first rows
 # and the control of completeDatabase, which also runs when the sequences have just been built anew, and the
 # deaths that are not confirmed, where a row uses up the note that it needs). The registration goes through
 # the living major civs, each of which that sequence has once (a second entry there would trip the
 # assertion of CvAgents' own insertion, pinned above). The seventh writes a row that must not be written
 # twice: the end rows, which ask whether the participant has its row (standings() in the compiled test).
 # A new loop here needs the same look: can a player that is listed twice make it write twice?
 # (The pattern takes every iterator of AgentIterator.h, also one with a relation such as TeamIter<MAJOR_CIV,ENEMY_OF>.)
 assert re.findall(r'\b(\w*Iter\w*\s*<[^<>;(){}]*>|\w*MemberIter\w*)',nocomment(block))==['PlayerIter<MAJOR_CIV>','PlayerIter<MAJOR_CIV>','PlayerIter<EVER_ALIVE>','PlayerIter<MAJOR_CIV>',
  'PlayerIter<EVER_ALIVE>','PlayerIter<MAJOR_CIV>','PlayerIter<EVER_ALIVE>'],'a new loop over the players or teams in the cut block of CvGame.cpp'
 TAG_T='\t\t// XANA: 12-21-2026 One end row for a participant whose player is listed twice (Claude)\n'
 ends=block[block.index('void CvGame::recordFinalStandings(PlayerTypes eAutoPlayHost)\n'):];ends=ends[:ends.index('\n}\n')]
 assert ('\tfor (PlayerIter<EVER_ALIVE> itPlayer; itPlayer.hasNext(); ++itPlayer)\n\t{\n\t\tCvPlayer const& kPlayer = *itPlayer;\n'
  '\t\tint const iParticipant = kParticipants.query(kPlayer.getID());\n\t\tif (iParticipant < 0)\n\t\t\tcontinue;\n'+TAG_T in ends and
  '\t\tif (kParticipants.queryWithoutEndAfter(iParticipant - 1) != iParticipant)\n\t\t\tcontinue;\n'+TAG_T+
  '\t\tbool const bAlive = kPlayer.isAlive();\n\t\tif (!kParticipants.addEnd(iParticipant,\n' in ends and ends.count(TAG_T)==2),'the look before a participant\'s end row in CvGame::recordFinalStandings'
 assert ("inline PlayerTypes& testListedTwice() { static PlayerTypes eSlot=NO_PLAYER; return eSlot; }\n" in part('GAME_H') and
  'if(eStatus==EVER_ALIVE&&!m_bAgain&&g_testPlayers[m_i].m_eID==testListedTwice()) { m_bAgain=true;return *this; }' in part('GAME_H'))
 # XANA: 12-21-2026 One end row for a participant whose player is listed twice (Claude)
 # XANA: 12-21-2026 A game is registered only while it is running (Claude)
 # In the cut block: the registration asks the game's state once the game is known to have no row, and before
 # it reads the clock or writes anything; a game that is not running gets one line for the log and nothing else.
 TAG_R='\t// XANA: 12-21-2026 A game is registered only while it is running (Claude)\n'
 reg=block[:block.index('\n}\n')]   # (registerInDatabase is the first function of the block)
 # XANA: 01-01-2027 Game labels typed in the game (Claude)
 # The registration takes the labels that wait for a new game once on each of its ways, and on none before it knows
 # that the game has no row yet: a game without a database takes them first of all and gives up what was typed; a game
 # that has its row returns before any take; a game that is not running takes them after its line and gives up what
 # was typed; every other game takes them before it reads the clock, uses them, or gives up what was typed if it
 # cannot be registered. "Gives up": one line for the log and the outcome for the store, only for typed labels.
 GIVEN_UP=lambda tabs,why,outcome:(tabs+'{\n'+tabs+'\tDB.logState("labels discarded: '+why+'",\n'+tabs+'\t\t\tCvDatabaseManager::STATUS_LOG_ONLY);\n'
  +tabs+'\tSQLGameLabels::noteOutcome(SQLGameLabels::OUTCOME_DISCARDED_'+outcome+');\n'+tabs+'}\n')
 assert reg.startswith('void CvGame::registerInDatabase()\n{\n'+TAG_G+'\t/*\tEvery attempt to register a new game takes the labels that wait for\n') and reg.count(TAG_G)==10,'the start of CvGame::registerInDatabase'
 assert nocomment(reg).startswith('void CvGame::registerInDatabase()\n{\n\t\n\t\n\tSQLGameLabelValues kLabels;\n\tif (!DB.isValid())\n\t{\n'
  '\t\tif (SQLGameLabels::take(kLabels) == SQLGameLabels::SOURCE_TYPED)\n'+GIVEN_UP('\t\t','this game has no database','NO_DATABASE')+'\t\treturn;\n\t}\n\t\n'
  '\tSQLGameData kGameData;\n\tif (kGameData.isRegistered())\n\t\treturn;\n\tclearLoopHistory();\n\t\n'),'the start of CvGame::registerInDatabase'
 assert ('\tif (getGameState() != GAMESTATE_ON)\n\t{\n\t\tDB.logState("not registered: the game is not running",\n\t\t\t\tCvDatabaseManager::STATUS_LOG_ONLY);\n'
  '\t\t'+TAG_G.lstrip('\t')+'\t\t/*\t(A safeguard: the player\'s Regenerate Map arms the kept slot\n\t\t\tfirst (keepGameLabels), so its take finds that and leaves\n'
  '\t\t\twhat is typed waiting. Only a caller that has kept nothing\n\t\t\tgets here with typed labels, and the DLL has none so far.) */\n'
  '\t\tif (SQLGameLabels::take(kLabels) == SQLGameLabels::SOURCE_TYPED)\n'+GIVEN_UP('\t\t','the game is not running','NOT_RUNNING')+'\t\t'+TAG_G.lstrip('\t')+'\t\treturn;\n\t}\n'
  +TAG_R+TAG_G in reg and reg.count(TAG_R)==2 and reg.count('getGameState()')==1),'the game\'s state in CvGame::registerInDatabase'
 assert ('\tSQLGameLabels::SourceTypes const eLabels = SQLGameLabels::take(kLabels);\n\tSQLGameLabelValues const* const pLabels =\n\t\t\t(eLabels == SQLGameLabels::SOURCE_XML ? NULL : &kLabels);\n'
  +TAG_G+'\tFILETIME kNow;\n' in reg and
  '\t\tDB.uninit();\n\t\t'+TAG_G.lstrip('\t')+'\t\tif (eLabels == SQLGameLabels::SOURCE_TYPED)\n'+GIVEN_UP('\t\t','the game could not be registered','NOT_REGISTERED')+'\t\t'+TAG_G.lstrip('\t')+'\t\treturn;\n\t}\n' in reg),'the labels of a game that is registered'
 # (Three takes, each on a way of its own, and none before the database has been asked. Nothing else in the DLL takes
 # from the store: not a load, not the completion of a savegame, no other function of the game.)
 taking=nocomment(reg)
 assert (taking.count('SQLGameLabels::take(')==3 and taking.count('SQLGameLabels::noteOutcome(')==5 and taking.count('return;')==4
  and taking.index('if (!DB.isValid())')<taking.index('SQLGameLabels::take(')<taking.index('\tif (kGameData.isRegistered())\n\t\treturn;\n')<taking.index('not registered: the game is not running')
  <taking.index('SQLGameLabels::SourceTypes const eLabels')<taking.index('GetSystemTimeAsFileTime(&kNow);')),'where the store of typed labels is asked'
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  other=nocomment(path.read_text(errors='replace'))
  if path.name=='CvGame.cpp': other=nocomment(game_cpp[:start]+block[len(reg):]+game_cpp[end:])
  if path.name not in ('CvSQLStructs.h','CvSQLStructs.cpp'): assert not re.search(r'\bSQLGameLabels\s*::\s*take\s*\(',other),path.name
 # XANA: 01-01-2027 Game labels typed in the game (Claude)
 # What that is for (none of it is compiled here; the text is all that can be checked). The game asks for the
 # registration in one place, at the end of a setup (pinned above), which a new game and Regenerate Map reach.
 # CvGame::regenerateMap resets a valid database on the way and does not touch the game's state. A new game is
 # running (CvGame::reset), and in the DLL the state only ever leaves GAMESTATE_ON: a game that is not running
 # when it is set up anew has ended, and stays without its row.
 regen=game_cpp[game_cpp.index('void CvGame::regenerateMap(/* advc.tsl: */ bool bAutomated)\n'):];regen=regen[:regen.index('\n}\n')]
 # XANA: 12-22-2026 (ChatGPT) Gap 24 permits one read for session accounting. Still forbid state changes.
 session_guard='if (!isGameMultiPlayer() && getGameState() == GAMESTATE_ON)\n\t\tm_iNumSessions = 1;'
 # XANA: 01-01-2027 Game labels typed in the game (Claude)
 # A regeneration by the player (bAutomated false) hands the game's labels to the kept slot of the store once the game
 # is no longer final and before its records go: the history first, then the database. The automated one keeps nothing
 # and returns before the end, where the registration (setFinalInitialized(true)) takes the slot and the function then
 # drops whatever is still kept. (KEEP and DROP stand between those statements with nothing but comments around them.)
 KEEP='\tif (!bAutomated)\n\t\tkeepGameLabels();\n';DROP='\tSQLGameLabels::dropKept();\n';AUTOMATED='\tif (bAutomated)\n\t\treturn; // </advc.tsl>\n'
 assert (regen.index('\tsetFinalInitialized(false);\n')<regen.index(KEEP)<regen.index('\tclearLoopHistory();\n')<regen.index('\tif (DB.isValid())\n\t\tDB.reset();\n')<regen.index(session_guard)
  <regen.index('\tsetInitialItems();\n')<regen.index(AUTOMATED)<regen.index('\tsetFinalInitialized(true);\n')<regen.index(DROP)
  and 'GameState' not in regen.replace(session_guard,'',1)),'CvGame::regenerateMap'
 regen_code=re.sub(r'\n(?:[ \t]*\n)+','\n',nocomment(regen))   # (without its comments and the lines that they leave empty)
 assert ('\tsetFinalInitialized(false);\n'+KEEP+'\tclearLoopHistory();\n\tif (DB.isValid())\n\t\tDB.reset();\n' in regen_code and
  '\tsetInitialItems();\n\tif (bAutomated)\n\t\treturn; \n\tinitScoreCalculation();\n\tsetFinalInitialized(true);\n'+DROP+'\tkMap.setupGraphical();\n' in regen_code),'what CvGame::regenerateMap keeps and drops, and where'
 # The function decides nothing else about labels: one call of keepGameLabels, under that one test of bAutomated, one
 # call of the store (the drop), one clearing of the history, the two changes of the final flag, and no question to the
 # game's records. What is kept, and of which game, is CvGame::keepGameLabels' alone (below).
 assert (len(re.findall(r'\bkeepGameLabels\s*\(',regen_code))==1 and re.findall(r'\bSQLGameLabels\s*::\s*(\w+)',regen_code)==['dropKept'] and regen_code.count('bAutomated')==3
  and regen_code.count('clearLoopHistory();')==1 and re.findall(r'\bsetFinalInitialized\((\w+)\)',regen_code)==['false','true']
  and not re.search(r'\bSQL(Settings|Game|Seed)Data\b|\bSQLGameLabelValues\b|\bseedScope\b|\bm_szLoopHistoryState\b|\bm_kLoopHistory\b',regen_code)),'CvGame::regenerateMap and the labels'
 # CvGame::keepGameLabels, in the block that is compiled here: the mark "as XML" for a game without a database or
 # without its settings row, else the row's labels and Match with the scope of the game's history, or the XML's scope
 # for a history that is empty or was refused. It asks the database whether it is valid and nothing more of the
 # manager, writes nothing (no command, no line, no outcome), does not ask the game's state, and of the store it
 # calls the two that arm the kept slot: never a take, and nothing of the typed slot.
 keep=block[block.index('void CvGame::keepGameLabels()\n'):];keep=keep[:keep.index('\n}\n')];keep_code=nocomment(keep)
 assert block.index('CvString CvGame::seedFromArchive(int iScope)\n')<block.index('void CvGame::keepGameLabels()\n')<block.index('void CvGame::recordParticipant(CvPlayer const& kPlayer)\n')
 assert keep_code.startswith('void CvGame::keepGameLabels()\n{\n\tSQLSettingsData kSettings;\n\tif (!DB.isValid() || !kSettings.isRecorded())\n\t{\n\t\tSQLGameLabels::keepAsXML();\n\t\treturn;\n\t}\n'),'the start of CvGame::keepGameLabels'
 assert ('\tkSettings.queryLabels(kLabels.szSeries, kLabels.szSeason);\n\tkSettings.queryMatch(kLabels.szMatch);\n'
  '\tif (!m_szLoopHistoryState.empty() && m_szLoopHistoryState != "REFUSED")\n\t\tkLabels.iScope = m_kLoopHistory.kCounts.iScope;\n\telse kLabels.iScope = seedScope();\n'
  '\tSQLGameLabels::keep(kLabels);' in keep_code and keep_code.endswith('\tSQLGameLabels::keep(kLabels);')),'what CvGame::keepGameLabels keeps'
 assert (re.findall(r'\bSQLGameLabels\s*::\s*(\w+)',keep_code)==['keepAsXML','keep'] and re.findall(r'\bDB\s*\.\s*(\w+)',keep_code)==['isValid'] and 'GameState' not in keep
  and not re.search(r'\b(set\w*|add\w*|exec\w*|record\w*|log\w*|noteOutcome|take|clearTyped|apply|define\w*)\s*\(',keep_code)),'CvGame::keepGameLabels writes nothing and takes nothing'
 # Nothing else in the DLL arms or drops the kept slot, and nothing but regenerateMap calls keepGameLabels (declared in
 # CvGame.h, defined and called in CvGame.cpp).
 slot=[];keeps=0
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  other=nocomment(path.read_text(errors='replace'));found=len(re.findall(r'\bkeepGameLabels\s*\(',other));keeps+=found
  assert found==0 or path.name in ('CvGame.h','CvGame.cpp'),path.name
  if path.name not in ('CvSQLStructs.h','CvSQLStructs.cpp'): slot+=[(path.name,w) for w in re.findall(r'\bSQLGameLabels\s*::\s*(keep\w*|dropKept|isKeptArmed)\b',other)]
 assert slot==[('CvGame.cpp','dropKept'),('CvGame.cpp','keepAsXML'),('CvGame.cpp','keep')] and keeps==3,(slot,keeps)
 assert '\tvoid keepGameLabels(); ' in real_game_h and ' void keepGameLabels(); ' in part('GAME_H')
 # XANA: 01-01-2027 Game labels typed in the game (Claude)
 # XANA: 01-02-2027 Game labels changed in the running game (Claude)
 # The labels of a running game can be changed until its first turn ends or the first two teams meet. Five functions
 # in the block that is compiled here, between keepGameLabels and the functions of the screen of typed labels, under
 # one tag: hasGameLabels, canRelabelGame (the gate), the two of the scope that the popup shows and that a typed word
 # names (getGameLabelScopeShown, getGameLabelScopeTyped; since the review of round 2) and relabelInDatabase. A sixth,
 # relabelGame, is outside the block (further down). The compiled cases run all six (relabels).
 TAG_B='// XANA: 01-02-2027 Game labels changed in the running game (Claude)\n'
 relabel=block[block.index(TAG_B+'/*\tThe labels of a running game, changed in the game'):];relabel=relabel[:relabel.index('\n}\n'+TAG_B)+3+len(TAG_B)];relabel_code=nocomment(relabel)
 assert (block.index('void CvGame::keepGameLabels()\n')<block.index(relabel)<block.index('bool CvGame::hasGameLabels() const\n')<block.index('bool CvGame::canRelabelGame() const\n')
  <block.index('int CvGame::relabelInDatabase(')<block.index(relabel)+len(relabel)<=block.index('// XANA: 01-01-2027 Game labels typed in the game (Claude)\n/*\tWhat the screen on which the labels of the next new game are typed asks\n')
  and re.findall(r'(?m)^(?:bool|int|void|CvString) CvGame::(\w+)\(',relabel)==['hasGameLabels','canRelabelGame','getGameLabelScopeShown','getGameLabelScopeTyped','relabelInDatabase']),'where the five functions are'
 # Labels on record: a database and the settings row. Nothing else.
 assert 'bool CvGame::hasGameLabels() const\n{\n\treturn (DB.isValid() && SQLSettingsData().isRecorded());\n}\n' in relabel,'CvGame::hasGameLabels'
 # The gate, term by term and in this order: the game is recording and its database is not a savegame's image; the row
 # says whether UWAI was in charge (the command of the labels writes that value anew, so it has to be on record); no
 # turn has ended and AI Auto Play is off; the active player is there, alive, human and has its turn; and no two teams
 # have met, which is the very loop of the Esc menu's Regenerate Map entry (pinned below it: a change of that loop is
 # a question to this one). It writes nothing and says nothing.
 gate=relabel[relabel.index('bool CvGame::canRelabelGame() const\n'):];gate=gate[:gate.index('\n}\n')+3]
 assert gate==('bool CvGame::canRelabelGame() const\n{\n\tif (!isRecordingHistory() || DB.getLoadedVersion() != 0)\n\t\treturn false;\n'
  '\tbool bUWAI = false;\n\tif (!SQLSettingsData().queryUWAI(bUWAI))\n\t\treturn false;\n'
  '\tif (getElapsedGameTurns() != 0 || getAIAutoPlay() != 0)\n\t\treturn false;\n'
  '\tPlayerTypes const eActivePlayer = getActivePlayer();\n\tif (eActivePlayer == NO_PLAYER)\n\t\treturn false;\n'
  '\tCvPlayer const& kActivePlayer = GET_PLAYER(eActivePlayer);\n\tif (!kActivePlayer.isAlive() || !kActivePlayer.isHuman() ||\n\t\t!kActivePlayer.isTurnActive())\n\t{\n\t\treturn false;\n\t}\n'
  '\tfor (int i = 0; i < MAX_CIV_TEAMS; i++)\n\t{\n\t\tfor (int j = i + 1; j < MAX_CIV_TEAMS; j++)\n\t\t{\n'
  '\t\t\tif (GET_TEAM(static_cast<TeamTypes>(i)).isHasMet(static_cast<TeamTypes>(j)))\n\t\t\t\treturn false;\n\t\t}\n\t}\n\treturn true;\n}\n'),'CvGame::canRelabelGame'
 assert ('\tif (GC.getGame().getElapsedGameTurns() == 0 &&\n\t\t!GC.getGame().isGameMultiPlayer() && !GC.getInitCore().getWBMapScript())\n\t{\n'
  '\t\t// Don\'t allow if there has already been diplomacy\n\t\tbool bShow = true;\n\t\tfor (int i = 0; bShow && i < MAX_CIV_TEAMS; i++)\n\t\t{\n'
  '\t\t\tfor (int j = i+1; bShow && j < MAX_CIV_TEAMS; j++)\n\t\t\t{\n\t\t\t\tif (GET_TEAM((TeamTypes)i).isHasMet((TeamTypes)j))\n\t\t\t\t\tbShow = false;\n\t\t\t}\n\t\t}\n'
  in (DLL/'CvDLLButtonPopup.cpp').read_text()),'the loop of the Esc menu\'s Regenerate Map entry, which CvGame::canRelabelGame has too'
 # What the stand-ins of the gate assume is what the DLL has: the two counters of the game, the active player's turn,
 # and "has met" as a turn that is not below 0 (its return is pinned with the contacts, further up).
 assert (re.search(r'\tint getElapsedGameTurns\(\) const[^\n;{}]*\n\t\{\n\t\treturn m_iElapsedGameTurns;\n\t\}\n',real_game_h)
  and re.search(r'\tint getAIAutoPlay\(\) const[^\n;{}]*\n\t\{\n\t\treturn m_iAIAutoPlay;\n\t\}\n',real_game_h)
  and '\tDllExport bool isTurnActive() const { return m_bTurnActive; }\n' in player_h and re.search(r'\tbool isHasMet\(TeamTypes eOther\) const[^\n;{}]*\n\t\{\n\t\treturn \(m_aiHasMetTurn\.get\(eOther\) >= 0\);',team_h)
  and ' bool isHasMet(TeamTypes eOther)const{return m_aiHasMetTurn[eOther]>=0;} ' in part('GAME_H') and ' bool isTurnActive()const{return m_bTurnActive;} ' in part('GAME_H')
  and ' int getElapsedGameTurns()const{return m_iElapsedGameTurns;} int getAIAutoPlay()const{return m_iAIAutoPlay;}\n' in part('GAME_H')
  and '\tint getLoadedVersion() const { return m_iLoadedVersion; }\n' in (DLL/'CvDatabaseManager.h').read_text()),'what the stand-ins of the gate assume'
 # The scope that the popup shows for the game, and that a change starts from: the scope on record (source 3 of
 # getGameLabelScope, which reads the game's history and nothing of its database), if that is one of the three, and
 # else the scope of the XML - never "the scope of a season" for a game that has none on record (the review of round
 # 2: a game whose seed was refused at setup under the XML's scope ALL lost that scope with its first change). This is
 # seedScope's fourth caller. And the scope that a typed word names: the text as the store takes a box, with no XML
 # text beside it; each of the three words of the XML, compared letter by letter without regard to capital and small
 # letters (a loop over plain ASCII: no function of the C library, and no operator of CvString); and for no box and
 # every other text the scope that is shown, which is no change. Neither asks the manager or the settings row for
 # anything: the popup's OK calls the second before it is known on which thread it has arrived.
 shown_fn=relabel[relabel.index('int CvGame::getGameLabelScopeShown() const\n'):];shown_fn=shown_fn[:shown_fn.index('\n}\n')+3]
 assert shown_fn==('int CvGame::getGameLabelScopeShown() const\n{\n\tint const iScope = getGameLabelScope(3);\n\tif (iScope >= 0 && iScope < Seed::NUM_SCOPE_TYPES)\n\t\treturn iScope;\n'
  '\treturn seedScope();\n}\n'),'CvGame::getGameLabelScopeShown'
 typed_fn=relabel[relabel.index('int CvGame::getGameLabelScopeTyped(const wchar_t* szScope) const\n'):];typed_fn=typed_fn[:typed_fn.index('\n}\n')+3]
 assert typed_fn==('int CvGame::getGameLabelScopeTyped(const wchar_t* szScope) const\n{\n\tif (szScope != NULL)\n\t{\n\t\tCvString const szWord = SQLGameLabels::normalize(szScope, NULL);\n'
  '\t\tif (isScopeWord(szWord.c_str(), "SEASON"))\n\t\t\treturn Seed::SCOPE_SEASON;\n\t\tif (isScopeWord(szWord.c_str(), "SERIES"))\n\t\t\treturn Seed::SCOPE_SERIES;\n'
  '\t\tif (isScopeWord(szWord.c_str(), "ALL"))\n\t\t\treturn Seed::SCOPE_ALL;\n\t}\n\treturn getGameLabelScopeShown();\n}\n'),'CvGame::getGameLabelScopeTyped'
 assert ('\tbool isScopeWord(const char* szText, const char* szWord)\n\t{\n\t\tfor (; *szWord != \'\\0\'; szText++, szWord++)\n\t\t{\n\t\t\tchar cLetter = *szText;\n'
  '\t\t\tif (cLetter >= \'a\' && cLetter <= \'z\')\n\t\t\t\tcLetter = static_cast<char>(cLetter - \'a\' + \'A\');\n\t\t\tif (cLetter != *szWord)\n\t\t\t\treturn false;\n\t\t}\n'
  '\t\treturn (*szText == \'\\0\');\n\t}\n' in relabel and len(re.findall(r'\bisScopeWord\(',nocomment(game_cpp)))==4),'the word of a scope, whatever its letters'   # (the helper and its three calls)
 assert (relabel.index('bool CvGame::canRelabelGame() const\n')<relabel.index('int CvGame::getGameLabelScopeShown() const\n')<relabel.index('int CvGame::getGameLabelScopeTyped(')<relabel.index('int CvGame::relabelInDatabase(')
  and not re.search(r'\bDB\b|\bSQLSettingsData\b|\bkSettings\b|\bm_\w+|\bquery\w*\s*\(|\bhasGameLabels\b|\bcanRelabelGame\b',shown_fn+typed_fn)),'the two functions of the scope ask nothing of the database'
 real_h=(DLL/'CvGame.h').read_text()
 assert ('\tbool hasGameLabels() const;\n\tbool canRelabelGame() const;\n\tint getGameLabelScopeShown() const;\n\tint getGameLabelScopeTyped(const wchar_t* szScope) const;\n\tint relabelGame(' in real_h
  and ' int getGameLabelScopeShown() const; int getGameLabelScopeTyped(const wchar_t* szScope) const; ' in part('GAME_H')),'the two functions of the scope are declared, const, beside the gate'
 # The manager's test of the thread, which the change asks before its first statement: the comparison that
 # archiveGame, readSeed and exportDebugCopy make (each still makes its own, as before), const, declared among what is
 # for CvGame alone, and no member of the manager is new.
 manager_h=(DLL/'CvDatabaseManager.h').read_text();manager_code=nocomment((DLL/'CvDatabaseManager.cpp').read_text())
 assert ('bool CvDatabaseManager::isOwnerThread() const\n{\n\treturn (GetCurrentThreadId() == m_uiOwnerThread);\n}\n' in manager_code and manager_h.count('\tbool isOwnerThread() const;\n')==1
  and manager_h.index('private:\n')<manager_h.index('\tbool isOwnerThread() const;\n') and 'public:' not in manager_h[manager_h.index('private:\n'):manager_h.index('\tbool isOwnerThread() const;\n')]
  and len(re.findall(r'GetCurrentThreadId\(\) != m_uiOwnerThread',manager_code))==4 and manager_code.count('m_uiOwnerThread = GetCurrentThreadId();')==1
  and 'virtual' not in nocomment(manager_h) and re.findall(r'(?m)^\t([^\n(){}]*\bm_\w+(?:\[\d+\])?);',nocomment(manager_h))==['StatementPool m_statementPool','SQLiteConnection* m_sqlite',
   'bool m_bDoCache','bool m_bSqlLoaded','bool m_bActive','unsigned long m_iTransactionGeneration','bool m_bTransactionOpen','int m_iCommandsExecuted','unsigned int m_uiCommandDigest',
   'unsigned long m_uiOwnerThread','int m_iLoadedVersion','char m_szStatusEvent[96]','char m_szStatusGame[64]','int m_iStatusImageBytes','unsigned int m_uiStatusImageHash','int m_iStatusError',
   'int m_iNotedError','unsigned long m_uiStatusThread','int m_iStatusUpdates','bool m_bStatusDatabase','bool m_bStatusProblem','bool m_bStatusPending','bool m_bSaveAnnounced',
   'unsigned long m_uiSaveThread']),'CvDatabaseManager::isOwnerThread'   # (the members: those that the class had before, in their order)
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  found=len(re.findall(r'\bisOwnerThread\s*\(',nocomment(path.read_text(errors='replace'))))
  assert found=={'CvDatabaseManager.h':1,'CvDatabaseManager.cpp':1,'CvGame.cpp':1}.get(path.name,0),(path.name,found)   # (declared, defined, asked by relabelInDatabase)
 # The change. In this order, each piece once: no database, and nothing said; another thread than the database's, and
 # the refusal as a problem - the function's first three statements, before anything is asked of the game's connection
 # (the review of round 2: only the reader of the seed looked at the thread, so a change with the seed switched off was
 # made on whatever thread the popup's OK came on, and every OK asked the record there); no labels on record, and
 # nothing said; the record as the popup shows it (each of the three labels through CvSQLCommand::asciiFromNarrow, as
 # CvGame::getGameLabel hands it out, so that a row with a byte that is no ASCII does not make an untouched popup a
 # change, and the word NONE, which only a row that another program has changed can hold, as no label; the scope
 # through getGameLabelScopeShown, which is what the popup shows); nothing differs,
 # and nothing done; then the gate, with the row's own bUWAI read before anything is written, and its line for the log;
 # then the seed of the new labels into a stage of the function's own, and the refusal as a problem before any command;
 # then the commands, the labels' with that bUWAI and the Match's; a command that fails costs the game its database;
 # then the history and its state, the two lines for the log, the news, the debug copy and the answer.
 fn=relabel[relabel.index('int CvGame::relabelInDatabase('):];fn=nocomment(fn[:fn.index('\n}\n')+3])
 HEAD_FN='int CvGame::relabelInDatabase(const wchar_t* szSeries, const wchar_t* szSeason,\n\tconst wchar_t* szMatch, int iScope, bool& bPairs)\n{\n'
 order=[HEAD_FN+'\tbPairs = false;\n\tif (!DB.isValid())\n\t\treturn GAME_RELABEL_CLOSED;\n\t\n'
  '\tif (!DB.isOwnerThread())\n\t{\n\t\tDB.logState("labels NOT changed: not the database\'s thread",\n\t\t\t\tCvDatabaseManager::STATUS_PROBLEM);\n\t\treturn GAME_RELABEL_REFUSED;\n\t}\n'
  '\tif (!hasGameLabels())\n\t\treturn GAME_RELABEL_CLOSED;\n\tSQLSettingsData kSettings;\n','\tkSettings.queryLabels(kOld.szSeries, kOld.szSeason);\n\tkSettings.queryMatch(kOld.szMatch);\n',
  '\tkOld.szSeries = CvSQLCommand::asciiFromNarrow(kOld.szSeries.c_str());\n\tkOld.szSeason = CvSQLCommand::asciiFromNarrow(kOld.szSeason.c_str());\n'
  '\tkOld.szMatch = CvSQLCommand::asciiFromNarrow(kOld.szMatch.c_str());\n'
  '\tif (kOld.szSeries.compare("NONE") == 0)\n\t\tkOld.szSeries.clear();\n\tif (kOld.szSeason.compare("NONE") == 0)\n\t\tkOld.szSeason.clear();\n'
  '\tif (kOld.szMatch.compare("NONE") == 0)\n\t\tkOld.szMatch.clear();\n'
  '\tkOld.iScope = getGameLabelScopeShown();\n',
  # (the new values start as "no label, the scope of a season", which SQLGameLabelValues is when it is made: a number that is no scope leaves that scope)
  '\tSQLGameLabelValues kNew; \n\tkNew.szSeries = relabelText(szSeries, kOld.szSeries);\n\tkNew.szSeason = relabelText(szSeason, kOld.szSeason);\n\tkNew.szMatch = relabelText(szMatch, kOld.szMatch);\n'
  '\tif (iScope >= 0 && iScope < Seed::NUM_SCOPE_TYPES)\n\t\tkNew.iScope = iScope;\n',
  '\tbool const bLabels = (kNew.szSeries.compare(kOld.szSeries) != 0 ||\n\t\t\tkNew.szSeason.compare(kOld.szSeason) != 0);\n\tbool const bMatch = (kNew.szMatch.compare(kOld.szMatch) != 0);\n',
  '\tif (!bLabels && !bMatch && kNew.iScope == kOld.iScope)\n\t\treturn GAME_RELABEL_SAME;\n',
  '\tbool bUWAI = false;\n\tif (!canRelabelGame() || !kSettings.queryUWAI(bUWAI))\n\t{\n\t\tDB.logState("labels NOT changed: the labels of this game are fixed",\n\t\t\t\tCvDatabaseManager::STATUS_LOG_ONLY);\n\t\treturn GAME_RELABEL_CLOSED;\n\t}\n',
  '\tSeed::Stage kStage;\n\tSeedAnswer kAnswer;\n\trequestSeed(kNew.szSeries.c_str(), kNew.szSeason.c_str(), kNew.iScope, kStage, kAnswer);\n',
  '\tif (kAnswer.szReason != NULL)\n\t{\n\t\tchar szRefused[96]; \n\t\tsprintf(szRefused, "labels NOT changed: seed left out: %.12s", kAnswer.szReason);\n'
  '\t\tDB.logState(szRefused, CvDatabaseManager::STATUS_PROBLEM);\n\t\treturn GAME_RELABEL_REFUSED;\n\t}\n',
  '\tbool bWritten = true;\n\tif (bLabels)\n\t\tbWritten = kSettings.setLabels(kNew.szSeries.c_str(), kNew.szSeason.c_str(), bUWAI);\n'
  '\tif (bMatch)\n\t\tbWritten = (bWritten && kSettings.setMatch(kNew.szMatch.c_str()));\n'
  '\tif (!bWritten)\n\t{\n\t\tgiveUpHistory("given up: the game\'s labels could not be written");\n\t\treturn GAME_RELABEL_REFUSED;\n\t}\n',
  '\tbPairs = (!m_kLoopHistory.pairs.empty() || !kStage.pairs.empty());\n\tm_kLoopHistory = kStage;\n\tm_szLoopHistoryState = kAnswer.szState;\n',
  '\tDB.logState(szLabels, CvDatabaseManager::STATUS_LOG_ONLY);\n\tDB.logState(kAnswer.szLine, CvDatabaseManager::STATUS_LOG_ONLY);\n',
  '\tsprintf(szScreen, "labels changed%s%.43s", kAnswer.szNews[0] != \'\\0\' ? "; " : "",\n\t\t\tkAnswer.szNews);\n\tDB.logState("labels changed", CvDatabaseManager::STATUS_NEWS, szScreen);\n'
  '\texportDebugCopy();\n\treturn GAME_RELABEL_DONE;\n}\n']
 places=[fn.find(piece) for piece in order]
 assert -1 not in places and places==sorted(places) and places[0]==0 and all(fn.count(piece)==1 for piece in order) and fn.endswith(order[-1]),('CvGame::relabelInDatabase, piece by piece',places)
 assert ('\tsprintf(szLabels, "labels changed: %d|%d|%d bytes, scope %s",\n\t\t\tstatic_cast<int>(kNew.szSeries.length()),\n\t\t\tstatic_cast<int>(kNew.szSeason.length()),\n'
  '\t\t\tstatic_cast<int>(kNew.szMatch.length()),\n\t\t\tkNew.iScope == Seed::SCOPE_ALL ? "ALL" :\n\t\t\t(kNew.iScope == Seed::SCOPE_SERIES ? "SERIES" : "SEASON"));\n' in fn),'the line of a change: lengths and the scope, never a text'
 # Nothing else: eight ways out, two members written (after the last command), six lines at most and the manager's two
 # tests at the head (no other call of the manager), the five questions and commands of the settings row, and no
 # statement that could put a label's text into a line.
 assert (re.findall(r'\breturn (\w+);',fn)==['GAME_RELABEL_CLOSED','GAME_RELABEL_REFUSED','GAME_RELABEL_CLOSED','GAME_RELABEL_SAME','GAME_RELABEL_CLOSED','GAME_RELABEL_REFUSED','GAME_RELABEL_REFUSED','GAME_RELABEL_DONE']
  and re.findall(r'\b(m_\w+)\s*=[^=]',fn)==['m_kLoopHistory','m_szLoopHistoryState'] and re.findall(r'\bDB\s*\.\s*(\w+)',fn)==['isValid','isOwnerThread']+['logState']*6
  and re.findall(r'\bkSettings\s*\.\s*(\w+)',fn)==['queryLabels','queryMatch','queryUWAI','setLabels','setMatch'] and len(re.findall(r'\bsprintf\(',fn))==3
  and all(re.findall(r'\bsz(?:Series|Season|Match)\b(\.length\(\))?',call)==['.length()']*call.count('.length()') for call in re.findall(r'\b(?:sprintf|logState)\([^;]*;',fn))
  and sum(call.count('.length()') for call in re.findall(r'\bsprintf\([^;]*;',fn))==3),'what CvGame::relabelInDatabase writes and says'
 # The five functions and their helpers ask the store of typed labels for its rule of a box and for nothing else (no
 # take, nothing kept, armed, dropped or noted), never ask whether UWAI is in charge now, and read no XML define of
 # their own: the new labels are what the caller hands in, and the scope is given (requestSeed reads the seed's
 # entries). The XML's scope is asked in one place, through seedScope: getGameLabelScopeShown, for a game that has no
 # scope on record (pinned further up); relabelInDatabase itself names neither seedScope nor a scope of its own choice
 # for the record.
 assert (re.findall(r'\bSQLGameLabels\s*::\s*(\w+)',relabel_code)==['normalize','normalize'] and 'getUWAI' not in relabel_code and not re.search(r'\bdefine\w*\s*\(|\blabelDefine\b|\bseedFromArchive\b',relabel_code)
  and len(re.findall(r'\bseedScope\b',relabel_code))==1==len(re.findall(r'\bseedScope\b',shown_fn)) and 'seedScope' not in fn and 'kOld.iScope = Seed::' not in fn and len(re.findall(r'\bkOld\.iScope\s*=[^=]',fn))==1
  and '\t\tCvString const szLabel = SQLGameLabels::normalize(szTyped, szRecorded.c_str());\n\t\tif (szLabel.compare("NONE") == 0)\n\t\t\treturn CvString();\n\t\treturn szLabel;\n' in relabel_code
  and '\t\tif (szTyped == NULL)\n\t\t\treturn szRecorded;\n' in relabel_code and len(re.findall(r'\bgetUWAI\b',nocomment(block)))==2),'the labels of a change'   # (getUWAI: the two calls of recordSettings)
 # relabelGame, which the popup calls: outside the block that is compiled here, directly after refreshLoopAttitudes.
 # It hands the change to relabelInDatabase and the answer back, and after a change that was done, only then and in
 # this order, it has the attitudes worked out anew if a history with pairs went or came, and the trace of Loop Memory
 # gets its lines. This driver compiles that text with the block, against spies for the two calls; tests/test_loop_refresh.py
 # compiles it with the real refreshLoopAttitudes against its own stand-ins.
 wrapper=game_cpp[game_cpp.index('int CvGame::relabelGame('):];wrapper=wrapper[:wrapper.index('\n}\n')+3]
 assert wrapper==('int CvGame::relabelGame(const wchar_t* szSeries, const wchar_t* szSeason,\n\tconst wchar_t* szMatch, int iScope)\n{\n\tbool bPairs = false;\n'
  '\tint const iResult = relabelInDatabase(szSeries, szSeason, szMatch, iScope, bPairs);\n\tif (iResult != GAME_RELABEL_DONE)\n\t\treturn iResult;\n'
  '\tif (bPairs)\n\t\trefreshLoopAttitudes();\n\ttraceLoopMemory("relabel");\n\treturn iResult;\n}\n'),'CvGame::relabelGame'
 assert end<game_cpp.index('void CvGame::refreshLoopAttitudes()\n')<game_cpp.index('int CvGame::relabelGame(')<game_cpp.index('void CvGame::traceLoopMemory(') and game_cpp.count('int CvGame::relabelGame(')==1
 # Who calls what. relabelGame has one caller, the popup "Game Details" (XANA: 01-02-2027 (Claude) it had none before
 # the popup was built: the case BUTTONPOPUP_ADMIN of CvDLLButtonPopup::OnOkClicked calls it once, behind
 # hasGameLabels, and CvDLLButtonPopup::launchAdminPopup asks hasGameLabels and the gate once each, for what it shows;
 # game_details_popup_checks pins where and how); relabelInDatabase has the one in relabelGame; in CvGame.cpp the gate
 # and hasGameLabels have the ones in relabelInDatabase; queryUWAI has the gate's and relabelInDatabase's.
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  other=nocomment(path.read_text(errors='replace'))
  found=tuple(len(re.findall(r'\b%s\s*\('%name,other)) for name in ('relabelGame','relabelInDatabase','hasGameLabels','canRelabelGame','queryUWAI','getGameLabelScopeShown','getGameLabelScopeTyped'))
  # (XANA: 01-02-2027 (Claude) since the review of round 2 the popup's OK no longer asks hasGameLabels: relabelGame answers for a game without labels, and
  # nothing of the database is asked before the thread is known. The popup asks for the scope that it shows once, when it is built, and for the scope of
  # the typed word once, at OK; in CvGame.cpp the first is also asked by relabelInDatabase and by the second.)
  want={'CvGame.h':(1,1,1,1,0,1,1),'CvGame.cpp':(1,2,2,2,2,3,1),'CvSQLStructs.h':(0,0,0,0,1,0,0),'CvSQLStructs.cpp':(0,0,0,0,1,0,0),'CvDLLButtonPopup.cpp':(1,0,1,1,0,1,1)}.get(path.name,(0,0,0,0,0,0,0))
  assert found==want and 'GAME_RELABEL_' not in (other if path.name not in ('CvGame.h','CvGame.cpp') else ''),(path.name,found)
 # The answers: four, in this order, declared in the public part of CvGame, and the stand-in has the same; the part
 # that is the database's is private, beside refreshLoopAttitudes.
 access=lambda at:[m.group(1) for m in re.finditer(r'(?m)^(public|protected|private):',real_game_h[:at])][-1]
 answers=re.search(r'\tenum GameRelabelTypes\n\t\{\n\t\tGAME_RELABEL_SAME,[^\n]*\n\t\tGAME_RELABEL_DONE,[^\n]*\n\t\tGAME_RELABEL_CLOSED,[^\n]*\n\t\tGAME_RELABEL_REFUSED\t//[^\n]*\n\t\};\n',real_game_h)
 assert (answers and access(answers.start())=='public' and access(real_game_h.index('\tint relabelGame('))=='public' and access(real_game_h.index('\tbool canRelabelGame() const;'))=='public'
  and access(real_game_h.index('\tint relabelInDatabase('))=='private' and access(real_game_h.index('\tvoid refreshLoopAttitudes();'))=='private'
  and ' enum GameRelabelTypes { GAME_RELABEL_SAME, GAME_RELABEL_DONE, GAME_RELABEL_CLOSED, GAME_RELABEL_REFUSED };\n' in part('GAME_H')),'the answers of a change'
 # SQLSettingsData::queryUWAI, beside queryLabels: the row's value as it is stored, by a read of that one column, and
 # "not on record" for a row without a value.
 structs_h=(DLL/'CvSQLStructs.h').read_text();structs_cpp=(DLL/'CvSQLStructs.cpp').read_text()
 assert 'SQLGameLabelValues::SQLGameLabelValues() : iScope(Seed::SCOPE_SEASON) {}\n' in structs_cpp
 assert (structs_h.index('\tbool queryLabels(CvString& szSeries, CvString& szSeason);\n')<structs_h.index('\tbool queryUWAI(bool& bUWAI);\n')<structs_h.index('\tbool setMatch(const char* szMatch);\n')
  and 'bool SQLSettingsData::queryUWAI(bool& bUWAI)\n{\n\tbUWAI = false;\n\tif (!DB.isValid())\n\t\treturn false;\n\tSQLiteStatement kStatement("SettingsUWAIQuery",\n\t\t\t"SELECT bUWAI FROM GameSettings;");\n'
  '\tif (!kStatement.next() || kStatement.isNull(0))\n\t\treturn false;\n\tbUWAI = (kStatement.getInt(0) != 0);\n\treturn true;\n}\n' in structs_cpp),'SQLSettingsData::queryUWAI'
 # XANA: 01-02-2027 Game labels changed in the running game (Claude)
 # XANA: 01-01-2027 Game labels typed in the game (Claude)
 # What the screen of the typed labels asks of the game and tells it: six functions of CvGame, in the block that is
 # compiled here, after keepGameLabels and the helper that names the XML define of a label. (The stand-in declares
 # them as CvGame.h does: the list further up.)
 API=['applyGameLabels','clearGameLabels','isGameLabelsPending','getGameLabel','getGameLabelScope','getGameLabelOutcome']
 api=block[block.index('void CvGame::applyGameLabels('):block.index('void CvGame::recordParticipant(CvPlayer const& kPlayer)\n')];api_code=nocomment(api)
 assert block.index('void CvGame::keepGameLabels()\n')<block.index('\tconst char* labelDefine(int iLabel)\n')<block.index('void CvGame::applyGameLabels(')
 assert [block.index('CvGame::%s('%name) for name in API]==sorted(block.index('CvGame::%s('%name) for name in API) and block.index('CvGame::getGameLabelOutcome(')<block.index('void CvGame::recordParticipant(')
 # The define of a label: the three that CvGame::recordSettings reads, by the number of the label, and none for any other number.
 assert ('\tconst char* labelDefine(int iLabel)\n\t{\n\t\tif (iLabel == 0)\n\t\t\treturn defineText("SQL_ARCHIVE_SERIES");\n\t\tif (iLabel == 1)\n\t\t\treturn defineText("SQL_ARCHIVE_SEASON");\n'
  '\t\tif (iLabel == 2)\n\t\t\treturn defineText("SQL_ARCHIVE_MATCH");\n\t\treturn NULL;\n\t}\n' in block and len(re.findall(r'\blabelDefine\(',nocomment(game_cpp)))==5),'the XML define of a label'   # (the helper, Apply's three, getGameLabel's one)
 # Apply hands the boxes to the store with the XML's three texts, each box with that of its own label, and Clear, the
 # question whether labels are waiting and the outcome are the store's, as they are.
 assert ('void CvGame::applyGameLabels(const wchar_t* szSeries, const wchar_t* szSeason,\n\tconst wchar_t* szMatch, int iScope)\n{\n'
  '\tSQLGameLabels::apply(szSeries, szSeason, szMatch, iScope,\n\t\t\tlabelDefine(0), labelDefine(1), labelDefine(2));\n}\n' in api),'CvGame::applyGameLabels'
 assert ('void CvGame::clearGameLabels()\n{\n\tSQLGameLabels::clearTyped();\n}\n' in api and 'bool CvGame::isGameLabelsPending() const\n{\n\treturn SQLGameLabels::isTypedWaiting();\n}\n' in api and
  'int CvGame::getGameLabelOutcome() const\n{\n\treturn static_cast<int>(SQLGameLabels::getLastOutcome());\n}\n' in api),'CvGame::clearGameLabels, isGameLabelsPending and getGameLabelOutcome'
 # A label of the XML goes through the function that a command's label goes through, and the XML's scope is asked in
 # one statement, for both sources that can have it (seedScope stays the only reader of its define: further up).
 label_fn=api[api.index('CvString CvGame::getGameLabel(int iLabel, int iSource) const\n'):api.index('int CvGame::getGameLabelScope(int iSource) const\n')]
 assert ('\tif (iSource == 0)\n\t{\n\t\tCvString const szXML = CvSQLCommand::asciiFromNarrow(labelDefine(iLabel));\n\t\tif (szXML.compare("NONE") == 0)\n\t\t\treturn CvString();\n\t\treturn szXML;\n\t}\n' in label_fn
  and len(re.findall(r'\bCvSQLCommand\s*::\s*asciiFromNarrow\(',nocomment(label_fn)))==2),'the XML\'s label in CvGame::getGameLabel'   # (the other one: every other label that is handed out)
 assert ('int CvGame::getGameLabelScope(int iSource) const\n{\n\tSQLGameLabelValues kValues;\n\tif (iSource == 1 && SQLGameLabels::getTyped(kValues))\n\t\treturn kValues.iScope;\n'
  '\tif (iSource == 0 || iSource == 1)\n\t\treturn seedScope();\n\tif (iSource == 2 && SQLGameLabels::getLastUsed(kValues))\n\t\treturn kValues.iScope;\n'
  '\tif (iSource == 3)\n\t{\n\t\t\n\t\tstd::string const& szState = getLoopHistoryState();\n\t\tif (!szState.empty() && szState != "REFUSED")\n\t\t\treturn getLoopHistory().kCounts.iScope;\n\t}\n\treturn -1;\n}\n' in api_code),'CvGame::getGameLabelScope'   # (the empty line: a comment)
 # XANA: 01-01-2027 (Claude) The scope of the record is read through the two functions that hand the history out, which
 # hand out none once the kind of the game has no database (the EXE can set another kind after a load): the six
 # functions name the history's two members nowhere, and those two functions are the ones that ask the kind.
 assert not re.search(r'\bm_szLoopHistoryState\b|\bm_kLoopHistory\b',api_code) and re.findall(r'\bgetLoopHistory\w*\(\)',api_code)==['getLoopHistoryState()','getLoopHistory()'],'the six functions of the screen read the history through its two guarded functions'
 assert ('Seed::Stage const& CvGame::getLoopHistory() const\n{\n\tstatic Seed::Stage const kNone;\n\treturn CvDatabaseManager::isGameModeSupported() ? m_kLoopHistory : kNone;\n}\n' in block
  and 'std::string const& CvGame::getLoopHistoryState() const\n{\n\tstatic std::string const szNone;\n\treturn CvDatabaseManager::isGameModeSupported() ? m_szLoopHistoryState : szNone;\n}\n' in block),'the two functions that hand the history out'
 # The six read and fill the store and read the XML and the game's records. None takes from the store, arms or drops
 # the kept slot or notes an outcome, and none asks the manager for anything, runs a command or writes a line.
 assert re.findall(r'\bSQLGameLabels\s*::\s*(\w+)',api_code)==['apply','clearTyped','isTypedWaiting','getTyped','getLastUsed','getTyped','getLastUsed','getLastOutcome'],'what the six functions of the screen ask the store'
 assert (not re.search(r'\bDB\b|\b(set\w*|add\w*|exec\w*|record\w*|log\w*|register\w*|keep\w*|seedFromArchive)\s*\(',api_code)
  and re.findall(r'\bkSettings\s*\.\s*(\w+)',api_code)==['queryMatch','queryLabels']),'the six functions of the screen write nothing'
 # CvGame.cpp includes the header of CvSQLCommand itself, before its first function, as the test's copy of the block does.
 assert '#include "CvSQLCommand.h"' in game_cpp[:game_cpp.index('void CvGame::')],'CvGame.cpp includes CvSQLCommand.h'
 # Python reaches them through CyGame, whose three files no host test compiles: their text is all that can be checked
 # here. Six declarations after getName's; six definitions that hand the call on and nothing else, with wide text in
 # both directions (a label is printable ASCII: each byte is its character); and six entries in the list of what
 # Python sees, directly after getName's, each under the function's own name, with the function of that name and a
 # text that says what it takes and gives. Nothing else in the DLL calls the six.
 cy_h=(DLL/'CyGame.h').read_text();cy_cpp=(DLL/'CyGame.cpp').read_text();cy_def=(DLL/'CyGameInterface.cpp').read_text()
 CY_DECLS=['void applyGameLabels(std::wstring szSeries, std::wstring szSeason, std::wstring szMatch, int iScope);','void clearGameLabels();','bool isGameLabelsPending();',
  'std::wstring getGameLabel(int iLabel, int iSource);','int getGameLabelScope(int iSource);','int getGameLabelOutcome();']
 assert re.search(r'\tstd::wstring getName\(\);\n(?:\t//[^\n]*\n)*'+''.join('\t'+re.escape(decl)+'\n' for decl in CY_DECLS),cy_h),'the six declarations in CyGame.h'
 assert ('void CyGame::applyGameLabels(std::wstring szSeries, std::wstring szSeason, std::wstring szMatch, int iScope)\n{\n'
  '\tm_kGame.applyGameLabels(szSeries.c_str(), szSeason.c_str(), szMatch.c_str(), iScope);\n}\n' in cy_cpp and
  'void CyGame::clearGameLabels()\n{\n\tm_kGame.clearGameLabels();\n}\n' in cy_cpp and
  'bool CyGame::isGameLabelsPending()\n{\n\treturn m_kGame.isGameLabelsPending();\n}\n' in cy_cpp and
  'int CyGame::getGameLabelScope(int iSource)\n{\n\treturn m_kGame.getGameLabelScope(iSource);\n}\n' in cy_cpp and
  'int CyGame::getGameLabelOutcome()\n{\n\treturn m_kGame.getGameLabelOutcome();\n}\n' in cy_cpp),'the definitions in CyGame.cpp'
 wide=cy_cpp[cy_cpp.index('std::wstring CyGame::getGameLabel(int iLabel, int iSource)\n'):];wide=nocomment(wide[:wide.index('\n}\n')+3])
 assert wide==('std::wstring CyGame::getGameLabel(int iLabel, int iSource)\n{\n\t\n\tCvString const szLabel = m_kGame.getGameLabel(iLabel, iSource);\n\tstd::wstring szWide;\n'
  '\tfor (const char* pChar = szLabel.c_str(); *pChar != \'\\0\'; pChar++)\n\t\tszWide += static_cast<wchar_t>(*pChar);\n\treturn szWide;\n}\n'),'CyGame::getGameLabel'
 entries=cy_def[cy_def.index('\t\t.def("getName", &CyGame::getName)\n'):cy_def.index('\t\t.def("getIndexAfterLastDeal", &CyGame::getIndexAfterLastDeal)\n')]
 assert ([line for line in entries.split('\n') if line and not line.startswith('\t\t//')]==['\t\t.def("getName", &CyGame::getName)']+[m.group(0) for m in re.finditer(r'^\t\t\.def\("(\w+)", &CyGame::\1, "[^"\\\n]{10,400}"\)$',entries,re.M)]
  and re.findall(r'^\t\t\.def\("(\w+)", ',entries,re.M)==['getName']+API),'the six entries in CyGameInterface.cpp'
 for name,text in zip(API,re.findall(r'^\t\t\.def\("\w+", &CyGame::\w+, "([^"]*)"\)$',entries,re.M)):
  assert text.startswith({'applyGameLabels':'void (wstring szSeries, wstring szSeason, wstring szMatch, int iScope) - ','clearGameLabels':'void () - ','isGameLabelsPending':'bool () - ',
   'getGameLabel':'wstring (int iLabel, int iSource) - ','getGameLabelScope':'int (int iSource) - ','getGameLabelOutcome':'int () - '}[name]),name
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  other=nocomment(path.read_text(errors='replace'))
  for name in API:
   # (CvGame: declared and defined, the definition inside the block that is compiled here; CyGame: declared, defined, and the call that it hands on)
   found=len(re.findall(r'\b%s\s*\('%name,other));want={'CvGame.h':1,'CvGame.cpp':1,'CyGame.h':1,'CyGame.cpp':2}.get(path.name,0)
   # XANA: 01-02-2027 (Claude) One call more in CvGame.cpp: CvGame::getGameLabelScopeShown asks getGameLabelScope for the scope that the game is recorded
   # with (source 3), for the popup and for relabelInDatabase (the statement is pinned with that function, further up).
   if path.name=='CvGame.cpp' and name=='getGameLabelScope': want=2;assert other.count('\tint const iScope = getGameLabelScope(3);\n')==1
   # XANA: 01-02-2027 (Claude) And the popup "Game Details" asks for the three labels that the running game is recorded with (source 3), to show them: three
   # calls of getGameLabel in CvDLLButtonPopup::launchAdminPopup. The scope it asks through getGameLabelScopeShown (game_details_popup_checks pins both).
   if path.name=='CvDLLButtonPopup.cpp': want={'getGameLabel':3}.get(name,0);assert len(re.findall(r'\bgetGameLabel\(\d, 3\)',other))==3 and not re.search(r'\bgetGameLabelScope\s*\(',other),'the popup asks for what the game is recorded with (source 3)'
   assert found==want and (path.name!='CvGame.cpp' or len(re.findall(r'\bCvGame::%s\('%name,api_code))==1),(path.name,name,found)
   assert other.count('"%s"'%name)==(1 if path.name=='CyGameInterface.cpp' else 0) and other.count('&CyGame::%s,'%name)==(1 if path.name=='CyGameInterface.cpp' else 0),(path.name,name)
 # XANA: 01-01-2027 Game labels typed in the game (Claude)
 # XANA: 01-01-2027 Game labels typed in the game (Claude)
 # The tab of the Options screen on which the labels are typed: Python and a text file, which nothing here compiles
 # and the game alone can run. Their text is checked, and the tab's module is run against stand-ins (the function
 # further up).
 label_texts=game_labels_tab_checks(API,CY_DECLS,cy_def)   # XANA: 01-02-2027 (Claude) label_texts: the entries of the text file, for the popup's checks (below)
 # XANA: 01-01-2027 Game labels typed in the game (Claude)
 # XANA: 01-02-2027 Game labels changed in the running game (Claude)
 # The popup "Game Details" of a running game, which shows the labels of that game and hands what is typed there to
 # CvGame::relabelGame: code of CvDLLButtonPopup.cpp, which nothing here compiles as a file. Its text is checked,
 # and its two pieces are cut out, compiled against the text of the DLL's own headers and run (the function further up).
 game_details_popup_checks(d,label_texts,nocomment)
 # XANA: 01-02-2027 Game labels changed in the running game (Claude)
 # XANA: 01-01-2027 Game labels typed in the game (Claude)
 # The setup trace. CvGame::traceSetup is in the block that is compiled here: it asks the switch first and on every
 # call, only 1 turns it on, and then it makes one line and hands it to the manager as an event for the log only. It
 # asks the manager for nothing else, runs no command and gives nothing back: nothing in the DLL can depend on it.
 trace_fn=block[block.index('void CvGame::traceSetup('):];trace_fn=trace_fn[:trace_fn.index('\n}\n')+3]
 assert trace_fn==('void CvGame::traceSetup(const char* szCall, int iData1, int iData2, int iData3,\n\tint iData4) const\n{\n'
  '\tif (defineInt("SQL_DEBUG_SETUP_TRACE", 0) != 1)\n\t\treturn;\n\tchar szLine[160];\n'
  '\tsprintf(szLine, "setup trace: %.40s %d %d %d %d, type %d, active %d, final %d",\n'
  '\t\t\tszCall != NULL ? szCall : "?", iData1, iData2, iData3, iData4,\n'
  '\t\t\tstatic_cast<int>(GC.getInitCore().getType()),\n'
  '\t\t\tstatic_cast<int>(getActivePlayer()), isFinalInitialized() ? 1 : 0);\n'
  '\tDB.logState(szLine, CvDatabaseManager::STATUS_LOG_ONLY);\n}\n'),'CvGame::traceSetup'
 assert block.index('void CvGame::exportDebugCopy()\n')<block.index('void CvGame::traceSetup(')<block.index('void CvGame::recordContact(')
 # The line fits into its buffer and into what the log keeps of an event (160 characters): the text of the format, 40
 # characters of the call's name, 11 for each of the six numbers that can be anything ("-2147483648"), 1 for the last.
 trace_format=re.search(r'sprintf\(szLine, "([^"\\]*)",',trace_fn).group(1)
 assert re.findall(r'%[^ ,]*',trace_format)==['%.40s']+['%d']*7 and trace_fn.count('szLine')==3
 longest=len(trace_format.replace('%.40s','s'*40).replace('%d','-2147483648',6).replace('%d','1'))
 assert longest==148 and longest<int(re.search(r'\tchar szLine\[(\d+)\];\n',trace_fn).group(1))<=160,longest
 assert '\tsprintf(szLine + iPrefix, "%.160s: thread %lu (database opened by %lu), game type %d, "\n' in manager_cpp,'what the log keeps of an event'
 assert ('\tvoid traceSetup(const char* szCall, int iData1 = 0, int iData2 = 0,\n\t\t\tint iData3 = 0, int iData4 = 0) const;\n' in real_game_h
  and ' void traceSetup(const char* szCall, int iData1 = 0, int iData2 = 0, int iData3 = 0, int iData4 = 0) const;\n' in part('GAME_H')),'the declaration of CvGame::traceSetup'
 # Who calls it is compiled by no host test (CvInitCore.cpp, CvDLLButtonPopup.cpp, CvGameInterface.cpp) or lies outside
 # the slices that the other drivers cut out of CvGame.cpp: the text is all that can be checked. Each call is the first
 # statement of its function and stands under a test of GC.isCachingDone (the init cores are reset several times before
 # the XML is loaded, and CvGame's constructor resets the game while GC is being set up: no define may be asked then).
 # first(...): a function's statements without its comments and the lines that they leave empty.
 init_cpp=(DLL/'CvInitCore.cpp').read_text();popup_cpp=(DLL/'CvDLLButtonPopup.cpp').read_text();interface_cpp=(DLL/'CvGameInterface.cpp').read_text()
 first=lambda text,head:re.sub(r'(?m)^[ \t]*\n','',nocomment(text[text.index(head)+len(head):text.index('\n}\n',text.index(head))]))
 CORE='\tif (GC.isCachingDone())\n\t{\n\t\tGC.getGame().traceSetup("CvInitCore::%s", setupCoreNumber(this),\n\t\t\t\t%s, g_iSetupCopyDepth);\n\t}\n'
 TRACED=[(game_cpp,'void CvGame::init(HandicapTypes eHandicap)\n{\n','\tif (GC.isCachingDone())\n\t\ttraceSetup("CvGame::init", eHandicap);\n\tCvInitCore& ic = GC.getInitCore();\n'),
  (game_cpp,'void CvGame::reset(HandicapTypes eHandicap, bool bConstructorCall)\n{\n','\tif (GC.isCachingDone())\n\t\ttraceSetup("CvGame::reset", eHandicap, bConstructorCall);\n\tuninit();\n'),
  (game_cpp,'void CvGame::setInitialItems()\n{\n','\tif (GC.isCachingDone())\n\t\ttraceSetup("CvGame::setInitialItems");\n\tPROFILE_FUNC();\n'),
  (game_cpp,'void CvGame::setFinalInitialized(bool bNewValue)\n{\n','\tif (GC.isCachingDone())\n\t\ttraceSetup("CvGame::setFinalInitialized", bNewValue);\n\tPROFILE_FUNC();\n'),
  (init_cpp,'void CvInitCore::setOption(GameOptionTypes eIndex, bool bOption)\n{\n',CORE%('setOption','eIndex, bOption')+'\tm_abOptions.set(eIndex, bOption);'),
  (init_cpp,'void CvInitCore::resetGame(/* advc.enum: */ bool bBeforeRead)\n{\n',CORE%('resetGame','bBeforeRead, 0')+'\tm_eType = GAME_NONE;\n'),
  # (the copy from another init core: the count of such copies is raised directly after the trace's line, by an object
  # that lowers it again whichever way the function is left; the options are copied further down, under that count)
  (init_cpp,'void CvInitCore::resetGame(CvInitCore* pSource, bool bClear, bool bSaveGameType)\n{\n',
   CORE%('resetGame(pSource)','pSource == NULL ? -1 : setupCoreNumber(pSource), bClear')+'\tSetupCopyScope kCopying;\n\tFAssert(pSource != NULL);\n'),
  (init_cpp,'void CvInitCore::setType(GameType eType)\n{\n',CORE%('setType','eType, 0')+'\tif (getType() == eType)\n\t\treturn;\n'),
  (init_cpp,'void CvInitCore::setMode(GameMode eMode)\n{\n',CORE%('setMode','eMode, 0')+'\tif (getMode() != eMode)\n'),
  (init_cpp,'void CvInitCore::setActivePlayer(PlayerTypes eActivePlayer)\n{\n',CORE%('setActivePlayer','eActivePlayer, 0')+'\tm_uiTotalNameLength = 0; \n'),
  # (the popup: its type, its first option and the leader of the active player as the init core has it, or -1: no
  # CvPlayer is touched, and the init core's array is asked only for a slot that it has)
  (popup_cpp,'bool CvDLLButtonPopup::launchButtonPopup(CvPopup* pPopup, CvPopupInfo &info)\n{\n',
   '\tif (GC.isCachingDone())\n\t{\n\t\tPlayerTypes const eTracePlayer = GC.getInitCore().getActivePlayer();\n'
   '\t\tGC.getGame().traceSetup("CvDLLButtonPopup::launchButtonPopup",\n\t\t\t\tinfo.getButtonPopupType(), info.getOption1(),\n'
   '\t\t\t\t(eTracePlayer >= 0 && eTracePlayer < MAX_PLAYERS) ?\n\t\t\t\tstatic_cast<int>(GC.getInitCore().getLeader(eTracePlayer)) : -1);\n\t}\n'
   '\tButtonPopupTypes const eType = info.getButtonPopupType();\n'),
  # (the two Details screens, and no other control; before the game is asked whether the control can be done)
  (interface_cpp,'void CvGame::doControl(ControlTypes eControl)\n{\n',
   '\tif (GC.isCachingDone() &&\n\t\t(eControl == CONTROL_DETAILS || eControl == CONTROL_ADMIN_DETAILS))\n\t{\n\t\ttraceSetup("CvGame::doControl", eControl);\n\t}\n'
   '\tif (!canDoControl(eControl))\n\t\treturn;\n')]
 for text,head,want in TRACED:
  assert text.count(head)==1 and first(text,head).startswith(want),'the setup trace as the first statement of '+head.split('(')[0].split(' ')[-1]+':\n'+first(text,head)[:400]
 # Those are all the calls that there are, each with a name of its own that the line keeps whole, and nothing but the
 # trace reads the switch. Regenerate Map is not traced by a line of its own (its setup functions are).
 TRACE_CALLS={'CvGame.h':1,'CvGame.cpp':5,'CvInitCore.cpp':6,'CvDLLButtonPopup.cpp':1,'CvGameInterface.cpp':1};trace_names=[]
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  other=nocomment(path.read_text(errors='replace'))
  assert len(re.findall(r'\btraceSetup\b',other))==TRACE_CALLS.get(path.name,0) and other.count('SQL_DEBUG_SETUP_TRACE')==(1 if path.name=='CvGame.cpp' else 0),path.name
  trace_names+=re.findall(r'\btraceSetup\("([^"]*)"',other)
 assert len(trace_names)==12==len(set(trace_names)) and max(len(name) for name in trace_names)<=40 and sorted(trace_names)==sorted(re.findall(r'traceSetup\("([^"]*)"',''.join(want for text,head,want in TRACED))),trace_names
 assert 'traceSetup' not in regen and 'isCachingDone' not in regen,'CvGame::regenerateMap has no line of the trace'
 # What CvInitCore.cpp has for the trace: the header of CvGame (nothing that the file included before brings it), the
 # count of copies under way, the object that raises and lowers it, and the number of an init core. The count is a
 # plain number (an object of the file owns nothing), nothing else changes it, and only the six calls read it.
 assert '#include "CvGame.h"' in init_cpp[:init_cpp.index('CvInitCore::CvInitCore()\n')] and init_cpp.index('#include "CvGame.h"')<init_cpp.index('namespace\n{\n')<init_cpp.index('CvInitCore::CvInitCore()\n')
 assert re.sub(r'(?m)^[ \t]*\n','',nocomment(init_cpp[init_cpp.index('namespace\n{\n'):init_cpp.index('CvInitCore::CvInitCore()\n')]))==('namespace\n{\n'
  '\tint g_iSetupCopyDepth = 0;\n\tclass SetupCopyScope\n\t{\n\tpublic:\n\t\tSetupCopyScope() { g_iSetupCopyDepth++; }\n\t\t~SetupCopyScope() { g_iSetupCopyDepth--; }\n\t};\n'
  '\tint setupCoreNumber(CvInitCore const* pCore)\n\t{\n\t\tif (pCore == &GC.getInitCore())\n\t\t\treturn 0;\n\t\tCvGlobals& kGlobals = CvGlobals::getInstance();\n'
  '\t\tif (pCore == &kGlobals.getLoadedInitCore())\n\t\t\treturn 1;\n\t\tif (pCore == &kGlobals.getIniInitCore())\n\t\t\treturn 2;\n\t\treturn 3;\n\t}\n}\n'),'what CvInitCore.cpp has for the setup trace'
 init_code=nocomment(init_cpp);copy=first(init_cpp,'void CvInitCore::resetGame(CvInitCore* pSource, bool bClear, bool bSaveGameType)\n{\n')
 assert (re.findall(r'(\+\+|--)?\s*\bg_iSetupCopyDepth\b\s*(\+\+|--|[-+*/%&|^]?=(?!=))?',init_code)==[('','=')]+[('','++'),('','--')]+[('','')]*6
  and len(re.findall(r'\bSetupCopyScope\b',init_code))==4 and len(re.findall(r'\bsetupCoreNumber\(',init_code))==8
  and copy.count('SetupCopyScope kCopying;')==1 and copy.index('SetupCopyScope kCopying;')<copy.index('return;')<copy.index('\t\tsetOption(eLoopGameOption, b);\n')
  and copy.index('SetupCopyScope kCopying;')<copy.index('\t\tresetGame();\n')<copy.index('\t\tsetType(pSource->getType());\n')),'the count of copies between init cores'
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  if path.name!='CvInitCore.cpp': assert not re.search(r'\b(g_iSetupCopyDepth|SetupCopyScope|setupCoreNumber)\b',path.read_text(errors='replace')),path.name
 # The three init cores and the test that guards the calls are what CvGlobals.h has: the cache of the defines exists
 # from the end of the XML's loading until GC is taken down, which deletes it before the game and the defines.
 globals_cpp=(DLL/'CvGlobals.cpp').read_text()
 assert ('\tbool isCachingDone() const { return (m_aiGlobalDefinesCache != NULL); }' in globals_h and '\tCvInitCore& getInitCore() const { return *m_initCore; }' in globals_h
  and '\tDllExport CvInitCore& getLoadedInitCore();\n\tDllExport CvInitCore& getIniInitCore();\n' in globals_h and 'm_aiGlobalDefinesCache(NULL),' in globals_cpp
  and globals_cpp.index('void CvGlobals::uninit()')<globals_cpp.index('\tSAFE_DELETE_ARRAY(m_aiGlobalDefinesCache);')<globals_cpp.index('\tSAFE_DELETE(m_game);')<globals_cpp.index('\tSAFE_DELETE(m_VarSystem);')
  <globals_cpp.index('\tSAFE_DELETE(m_databaseManager);')),'when GC.isCachingDone holds'
 assert ('\tPlayerTypes getActivePlayer() const { return m_eActivePlayer; }' in init_h and '\tDllExport LeaderHeadTypes getLeader(PlayerTypes eID) const { return m_aeLeader.get(eID); }' in init_h
  and '\tDllExport GameType getType() const { return m_eType; }' in init_h and '\tDllExport bool getOption1() const;' in (DLL/'CvPopupInfo.h').read_text()
  and re.search(r'\tDllExport PlayerTypes getActivePlayer\(\) const[^\n]*\n\t\{\n\t\treturn GC\.getInitCore\(\)\.getActivePlayer\(\);\n\t\}\n',real_game_h)),'what the setup trace asks the init core'
 # GC is a const object in this DLL, and none of the files of the trace makes it anything else. So whatever the code
 # of the trace calls through GC has to be a const function of CvGlobals: MSVC refuses the file otherwise (C2662), and
 # no host test would see it, because none compiles these files. (After the review of the step: setupCoreNumber had
 # called getLoadedInitCore and getIniInitCore through GC, and this driver had pinned that text.) The two, which the
 # EXE imports and which have no const twin, are asked of the globals as they are when not const, in setupCoreNumber
 # only; what is asked of those is declared in CvGlobals.h too.
 globals_code=nocomment(globals_h);trace_block=nocomment(init_cpp[init_cpp.index('namespace\n{\n'):init_cpp.index('CvInitCore::CvInitCore()\n')])
 trace_code=trace_block+''.join(want for text,head,want in TRACED)+trace_fn
 assert ('\n#define GC CvGlobals::getConstInstance()' in globals_h and len(re.findall(r'(?m)^[ \t]*#[ \t]*define[ \t]+GC\b',globals_h))==1
  and '\t__inline static CvGlobals const& getConstInstance();\n' in globals_h and '\tDllExport __inline static CvGlobals& getInstance();\n' in globals_h),'GC is const'
 own_gc=[path.name for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl'))
  if re.search(r'(?m)^[ \t]*#[ \t]*(undef|define)[ \t]+GC\b',path.read_text(errors='replace'))]
 assert own_gc==['CvXMLLoadUtilitySet.cpp','CvGlobals.h'] and not set(own_gc)&set(TRACE_CALLS),own_gc   # (the one file that undoes the const is none of the trace's)
 const_of=lambda name:re.search(r'\b%s\([^()]*\)[ \t]*const\b'%name,globals_code)
 through_gc=sorted(set(re.findall(r'\bGC\.(\w+)\(',trace_code)))
 for name in through_gc: assert const_of(name),'CvGlobals::%s is called through GC, which is const, and is not a const function'%name
 assert through_gc==['getGame','getInitCore','isCachingDone'] and len(re.findall(r'\bGC\b',trace_code))==len(re.findall(r'\bGC\.\w+\(',trace_code))>=len(TRACED),through_gc
 through_globals=re.findall(r'\bkGlobals\.(\w+)\(',trace_block)
 assert (through_globals==['getLoadedInitCore','getIniInitCore'] and len(re.findall(r'\bkGlobals\b',trace_code))==3 and len(re.findall(r'\bCvGlobals\b',trace_code))==2
  and trace_block.index('\t\tCvGlobals& kGlobals = CvGlobals::getInstance();\n')<trace_block.index('kGlobals.')),through_globals
 for name in through_globals: assert not const_of(name) and re.search(r'\bCvInitCore& %s\(\);'%name,globals_code),'CvGlobals::'+name
 # The switch in the mod's XML: off, directly after the switch of the debug copy, under a comment that says what it
 # does, that 0 is for playing and where the lines go. (The file is ASCII with Windows line endings: further up.)
 trace_xml=re.search(r'\t<Define>\r\n\t\t<DefineName>SQL_DEBUG_EXPORT</DefineName>\r\n\t\t<iDefineIntVal>0</iDefineIntVal>\r\n\t</Define>\r\n\t<!-- XANA: 01-01-2027 \(Claude\) ([^<>]*?) -->\r\n'
  r'\t<Define>\r\n\t\t<DefineName>SQL_DEBUG_SETUP_TRACE</DefineName>\r\n\t\t<iDefineIntVal>0</iDefineIntVal>\r\n\t</Define>\r\n',xml)
 assert (trace_xml and xml.count('SQL_DEBUG_SETUP_TRACE')==1 and '--' not in trace_xml.group(1) and 'sqlite.log' in trace_xml.group(1)
  and '0 (recommended for playing)' in trace_xml.group(1) and '"setup trace:"' in trace_xml.group(1)),'the entry of the setup trace in GlobalDefines_advc.xml'
 # XANA: 01-01-2027 Game labels typed in the game (Claude)
 assert len(re.findall(r'\bregisterInDatabase\(',nocomment(game_cpp)))==2   # (the call in setFinalInitialized, and the function)
 assert '\tm_eGameState = GAMESTATE_ON;\n' in game_cpp and len(re.findall(r'm_eGameState\s*=[^=]',nocomment(game_cpp)))==2   # (CvGame::reset, CvGame::setGameState)
 for path in sorted(DLL.glob('*.cpp'))+sorted(DLL.glob('*.h'))+sorted(DLL.glob('*.inl')):
  other=nocomment(path.read_text(errors='replace'))
  assert not re.search(r'\bsetGameState\(\s*GAMESTATE_ON\b',other),path.name
  if path.name not in ('CvGame.cpp','CvGame.h'): assert not re.search(r'\bm_eGameState\b|\bregisterInDatabase\(',other),path.name
 # XANA: 12-21-2026 A game is registered only while it is running (Claude)
 lib=os.environ.get('SQLITE_TEST_LIBRARY')
 if not lib:
  # Use exactly the same upstream core source manifest as the Windows build.
  manifest=(DLL/'BuildSQLite/Makefile.sqlite').read_text()
  sources=re.findall(r'\$\(SQLITE_OBJ_DIR\)\\([a-zA-Z0-9_]+)\.obj',manifest.split('sqlite_dll:',1)[0])
  sources=list(dict.fromkeys(sources));assert len(sources)==87
  objects=[]
  for name in sources:
   obj=d/(name+'.o');objects.append(str(obj))
   subprocess.run(['gcc','-std=c89','-w','-DSQLITE_CORE','-DSQLITE_THREADSAFE=0','-DSQLITE_ENABLE_DESERIALIZE','-DSQLITE_OMIT_LOAD_EXTENSION',
                   '-DSQLITE_DISABLE_INTRINSIC=1','-DSQLITE_HAVE_C99_MATH_FUNCS=0','-I',str(DLL/'sqlite'),'-c',str(DLL/'sqlite'/(name+'.c')),'-o',str(obj)],check=True)
  lib=str(d/'libsqlite3_3550.a');subprocess.run(['ar','rcs',lib]+objects,check=True)
 # No SQL_EXAMPLE_COMMANDS: the command table and the schema are those of the DLL.
 flags=['g++','-std=c++03','-pedantic-errors','-Wall','-Wextra','-Wno-unknown-pragmas','-Wno-long-long','-g','-I',str(d)]
 # Any report of UBSan ends the run, as in test_sqlite_serialize.py
 if os.environ.get('SQLITE_TEST_SANITIZE'): flags[1:1]=['-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer']
 sources=[str(d/(n+'.cpp')) for n in names]+[str(d/'game_glue.cpp')]
 subprocess.run(flags+sources+[str(d/'test.cpp'),lib,'-ldl','-lpthread','-o',str(d/'test')],check=True)
 subprocess.run([str(d/'test'),str(FUZZ)],check=True,cwd=d)
 # XANA: 12-23-2026 The seed of a new game (Claude)
 # A second answer for the seed that a game of the test has made (seedAtSetup): the archive file that the DLL's own code
 # wrote, read by the rules as tests/test_sqlite_seed.py has them in Python (reference). The same rows, and the same
 # counts exposed through CvGame.
 import importlib.util, sys
 sys.dont_write_bytecode=True   # (no folder __pycache__ beside the drivers)
 spec=importlib.util.spec_from_file_location('seed_driver',ROOT/'tests/test_sqlite_seed.py');seed_driver=importlib.util.module_from_spec(spec);spec.loader.exec_module(seed_driver)
 seeded=(d/'seeded.txt').read_text(encoding='utf-8').split('\n')
 want=seed_driver.reference(d/'seeded.sqlite',mod=0,own=seeded[0]).split('\n')
 assert len(seeded)==8 and seeded[1:6]==want[:5],'the seed of the test\'s game is not what the rules give:\n%s\n%s'%('\n'.join(seeded[1:6]),'\n'.join(want[:5]))
 counts=dict(w.split('=') for w in want[5].split(' ')[1:])
 assert seeded[6]=='info SEEDED:1:%(asked)s:%(min)s:%(seen)s:%(history)s:%(used)s:%(changed)s:%(short)s:%(old)s:%(beyond)s'%counts,(seeded[6],want[5])
 print('the seed of a game of the test, from a file that the DLL wrote: the rows that the rules give (%d leader rows, %d pairs, %d victory rows)'%tuple(len(seed_driver.rows_of('\n'.join(want),n)) for n in ('leaders','pairs','victories')))
 # A DLL of the next round: the next schema version, with two invented steps.
 # It loads the save that the run above left, and this DLL's binary refuses
 # its save.
 d2=d/'nextversion';d2.mkdir()
 for f in d.iterdir():
  if f.suffix in ('.h','.cpp'): shutil.copy(f,d2)
 shutil.copytree(d/'sqlite',d2/'sqlite')
 v2=(d2/'CvGameDatabaseSchema.h').read_text();later='\t\t// Steps of later versions go here, after the examples.\n';assert v2.count(later)==1
 column='\t\t{ %d, "ALTER TABLE Game ADD COLUMN iInvented INTEGER;" },\n'%(VERSION+1)
 (d2/'CvGameDatabaseSchema.h').write_text(v2.replace(later,later+column+
   '\t\t{ %d, "CREATE TABLE Invented (iInventedID INTEGER NOT NULL PRIMARY KEY, iTurn INTEGER NOT NULL) STRICT;" },\n'%(VERSION+1)))
 v2=(d2/'CvDatabaseSchema.h').read_text();this='SQL_SCHEMA_VERSION (%d)'%VERSION;assert v2.count(this)==1
 (d2/'CvDatabaseSchema.h').write_text(v2.replace(this,'SQL_SCHEMA_VERSION (%d)'%(VERSION+1)))
 flags2=[f if f!=str(d) else str(d2) for f in flags]
 subprocess.run(flags2+['-DTEST_UPGRADE','-Wno-unused-function']+[str(d2/(n+'.cpp')) for n in names]+[str(d2/'game_glue.cpp'),str(d2/'test.cpp'),lib,'-ldl','-lpthread','-o',str(d/'test2')],check=True)
 subprocess.run([str(d/'test2')],check=True,cwd=d)
 subprocess.run([str(d/'test'),'0','future'],check=True,cwd=d)
 # A step of the next version that fails on the rows of this DLL's save (slot
 # 1 holds two participants there): the upgrade fails, and the game has no database.
 d4=d/'nextversionbad';d4.mkdir()
 for f in d2.iterdir():
  if f.suffix in ('.h','.cpp'): shutil.copy(f,d4)
 shutil.copytree(d/'sqlite',d4/'sqlite')
 v4=(d4/'CvGameDatabaseSchema.h').read_text();assert v4.count(column)==1
 (d4/'CvGameDatabaseSchema.h').write_text(v4.replace(column,column+'\t\t{ %d, "CREATE UNIQUE INDEX SlotOnce ON Participant (iPlayerID);" },\n'%(VERSION+1)))
 flags4=[f if f!=str(d) else str(d4) for f in flags]
 subprocess.run(flags4+['-DTEST_UPGRADE','-DTEST_UPGRADE_FAILS','-Wno-unused-function']+[str(d4/(n+'.cpp')) for n in names]+[str(d4/'game_glue.cpp'),str(d4/'test.cpp'),lib,'-ldl','-lpthread','-o',str(d/'test4')],check=True)
 subprocess.run([str(d/'test4')],check=True,cwd=d)
 # The Release build of the DLL compiles FAssert away, and /W4 /WX turns
 # some warnings into errors. Imitate both for the production files.
 d3=d/'release';d3.mkdir()
 for f in d.iterdir():
  if f.suffix in ('.h','.cpp'): shutil.copy(f,d3)
 shutil.copytree(d/'sqlite',d3/'sqlite')
 stub=(d3/'CvGameCoreDLL.h').read_text()
 for a,b in [('#define FAssert(expr) do { if (!(expr)) g_iFailedAsserts++; } while(0)','#define FAssert(expr) ((void)0)')]:
  assert stub.count(a)==1;stub=stub.replace(a,b)
 (d3/'CvGameCoreDLL.h').write_text(stub)
 strict=['g++','-std=c++03','-fsyntax-only','-Wall','-Wextra','-Werror=sign-compare','-Werror=unused-variable','-Werror=unused-but-set-variable',
   '-Werror=unused-function','-Werror=parentheses','-Wno-unknown-pragmas','-Wno-long-long','-I',str(d3)]
 for n in names+['game_glue']:
  subprocess.run(strict+[str(d3/(n+'.cpp'))],check=True)
 # The same manager with a schema whose last statement does not compile.
 header=d/'CvGameDatabaseSchema.h';text=header.read_text()
 marker='{ 1, "CREATE INDEX ParticipantSlot ON Participant (iPlayerID, iParticipantID);" },';assert text.count(marker)==1
 header.write_text(text.replace(marker,marker+'\n\t\t{ 1, "CREATE TABLE Broken (x INTEGER) STRICT; THIS IS NOT SQL;" },'))
 subprocess.run(flags+['-DFASSERT_ENABLE']+[str(d/(n+'.cpp')) for n in ['SQLiteConnection','CvDatabaseManager']]+[str(d/'broken.cpp'),lib,'-ldl','-lpthread','-o',str(d/'broken')],check=True)
 subprocess.run([str(d/'broken')],check=True,cwd=d)
print('static rules for the schema, the commands and the reads: passed')
