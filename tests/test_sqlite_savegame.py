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
- the status that the game shows on screen (XANA: 12-18-2026 (Claude)):
  CvGame::showDatabaseStatus, cut out likewise, against a stand-in for the
  screen that records every message (what the real addMessage and the EXE do
  with one is not tested): which events are news or problems, when they
  wait, what the two lines say;
- static rules: the size of the schema's string literals, no forbidden words
  in the schema, every command prepares against the production schema, and
  every read in CvSQLStructs.cpp that can return several rows has an ORDER BY.

This is not a Civ4 DLL build and not an in-game test. CvGame::write and read
and the two calls in CvPlayer.cpp are not compiled here, and when the EXE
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
#undef private
#include "CvDatabaseFwd.h"
#include "CvGameDatabaseSchema.h"   // (the steps, for images of earlier schema versions)
#include <cassert>
#include <iostream>
#include <fstream>
#include <sstream>
#include <set>
#include <cstdio>
CvDatabaseManager g_database; TestGlobals GC; CvString testDatabasePath(":memory:"); unsigned long g_ulTestThread=1;
static CvGame g_game; CvGame& TestGlobals::getGame()const { return g_game; }
FakeDLL g_fakeDLL; FakeDLL* gDLL=&g_fakeDLL;
int g_iFailedAsserts=0;
// The stand-ins that the two functions from CvGame.cpp see
std::vector<CvPlayer> g_testPlayers;
static const char* const LEADERS[]={"LEADER_A","LEADER_B","LEADER_C","LEADER_D","LEADER_E","LEADER_\xC9"}; // (the last is Latin-1, not UTF-8)
static const char* const CIVS[]={"CIVILIZATION_A","CIVILIZATION_B","CIVILIZATION_C","CIVILIZATION_D","CIVILIZATION_E","CIVILIZATION_F"};
TestInfo TestGlobals::getInfo(LeaderHeadTypes e)const { TestInfo i;i.m_szType=LEADERS[e];return i; }
TestInfo TestGlobals::getInfo(CivilizationTypes e)const { TestInfo i;i.m_szType=CIVS[e];return i; }
static FILETIME g_clock={1000,2000};
void GetSystemTimeAsFileTime(FILETIME* pTime) { *pTime=g_clock; }
typedef std::string Bytes;
static const int SENTINEL=0x5AFE600D;                             // what follows the section in the "savegame"
static sqlite3* raw() { return DB.m_sqlite->m_database; }
static void newGame() { bool ok=DB.reset()&&DB.isValid();assert(ok); }
static const std::string& lastLog() { assert(!gDLL->m_log.empty());return gDLL->m_log.back(); }
static bool logged(const char* what) { return lastLog().find(std::string("sqlite.log: ")+what)==0; }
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
static std::string text(const char* sql) { std::string s;bool ok=textOf(raw(),sql,s);assert(ok);return s; }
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
   sqlite3_finalize(s);assert(!info->bNetwork); }
 assert(NUM_SQLCOMMAND_TYPES==8);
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
 assert(DB.getNumCommandsExecuted()==5);assert(logged("game registered: thread 1"));assert(lastLog().find("rows Game|Participant|War 1|4|0, ")!=std::string::npos);
 // Called again (it is not, but a savegame brings its rows along): nothing changes.
 { int const asserts=g_iFailedAsserts;Bytes const image=imageOf(raw());g_game.registerInDatabase();
   assert(imageOf(raw())==image&&DB.getNumCommandsExecuted()==5&&g_iFailedAsserts==asserts); }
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
 std::string const on=" Database on: schema "+ver()+", game "+id+", 2 participants, 3 commands.";
 assert(shown(false)=="SQLite: game registered."+on+nowSaid());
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
   assert(shown(false)=="SQLite: game registered."+on+nowSaid());
   FDataStreamBase second;DB.saveImage(&second);assert(shown(false)=="SQLite: saved."+on+nowSaid());
   DB.saveImage(&second);assert(silent()); }
 // The same when the save comes from another thread: the registration first,
 // the thread at the next save.
 { newGame();g_game.registerInDatabase();g_ulTestThread=2;FDataStreamBase other;DB.saveImage(&other);g_ulTestThread=1;
   assert(shown(false)=="SQLite: game registered."+on+nowSaid());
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
   g_game.registerInDatabase();assert(has(shown(false),"SQLite: game registered.")); }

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
// A registered game on turn 5: slots 0 (the human), 1, 3 (the human of a game
// in AI Auto Play) and 4 hold participants 0 to 3; slot 2 is free, 5 is a
// minor civ and 6 the barbarians. The registration has been shown.
static void historyGame()
{ g_testPlayers.clear();
  g_testPlayers.push_back(CvPlayer(0,0,0,true,true,false));g_testPlayers.push_back(CvPlayer(1,1,1,true,false,false));
  g_testPlayers.push_back(CvPlayer(2,2,2,false,false,false));g_testPlayers.push_back(CvPlayer(3,3,3,true,false,true));
  g_testPlayers.push_back(CvPlayer(4,4,4,true,false,false));
  g_testPlayers.push_back(CvPlayer(5,0,0,true,false,false,false));g_testPlayers.push_back(CvPlayer(6,0,0,true,false,false,false));
  newGame();g_game.m_iStartTurn=5;g_game.m_iTurn=5;g_game.registerInDatabase();assert(DB.getNumCommandsExecuted()==5);(void)shown(false); }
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
 assert(text(WARS)=="0:5:0>1:0>1:DIRECT:TOTAL:-:-|-:-:-:-");assert(DB.getNumCommandsExecuted()==6);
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
 assert(text("SELECT count(*) FROM War;")=="16"&&DB.getNumCommandsExecuted()==5+16);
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
static void endings()
{
 gameType(GAME_SP_NEW);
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
 { historyGame();g_game.m_iTurn=210;assert(!SQLGameData().isEnded());int const before=DB.getNumCommandsExecuted();
   end(cases[i]);if(text(ENDING)!=cases[i].expect) { std::cerr<<"ending "<<i<<": "<<text(ENDING)<<"\n";assert(false); }
   assert(SQLGameData().isEnded()&&DB.getNumCommandsExecuted()==before+1);
   assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty()); }
 // The ending is news for the screen, and a line for the log.
 { historyGame();g_game.m_iTurn=210;end(cases[0],3);assert(text(ENDING)=="1:210:VICTORY:VICTORY_CONQUEST:3:0:3");
   assert(logged("game ended: VICTORY, turn 210: thread 1 (database opened by 1)"));
   std::string const id=SQLGameData().queryGameID().c_str();
   assert(shown(false)=="SQLite: game ended: VICTORY, turn 210. Database on: schema "+ver()+", game "+id+", 4 participants, 6 commands."+nowSaid());
   // The first ending is the ending: what follows (extended play, a second
   // "victory", retiring from it) writes nothing.
   { Untouched ended;g_game.m_iTurn=300;end(cases[1]);end(cases[4]);end(cases[6]);assert(ended.still()); }
   // Wars go on being recorded in extended play; the ending stays as it is.
   declare(0,1);g_game.recordWarEnd(0,1,false);assert(text("SELECT count(*) FROM War;")=="1"&&text(ENDING)=="1:210:VICTORY:VICTORY_CONQUEST:3:0:3");
   // A savegame of the finished game carries the ending: loaded, the game has ended already.
   FDataStreamBase save;DB.saveImage(&save);save.Write(SENTINEL);assert(load(save.bytes()));assert(SQLGameData().isEnded());
   { Untouched loaded;end(cases[4]);assert(loaded.still());
     assert(!SQLGameData().recordEnding(300,"OTHER","",NO_PLAYER,false,1));assert(loaded.still()); } }
 // The winner's slot has had two holders: the one who holds it now has won.
 { historyGame();g_game.m_iTurn=90;g_game.recordParticipant(CvPlayer(1,4,4,true,false,false));assert(SQLParticipantData().query(P(1))==4);
   g_game.m_iTurn=210;const Facts won={ true,"VICTORY_CONQUEST",1,1,false,false,false,"" };end(won);assert(text(ENDING)=="1:210:VICTORY:VICTORY_CONQUEST:4:0:1"); }
 // A war that is running when the game ends stays without an end.
 { historyGame();declare(0,1);g_game.m_iTurn=210;end(cases[6]);assert(war(0)=="0:5:0>1:0>1:DIRECT:TOTAL:-:-|-:-:-:-"); }
 // Not while the game is not recording: no database, its setup, before it has its row.
 { assert(DB.uninit());Untouched none;end(cases[0]);assert(none.still()); }
 { newGame();Untouched setup;end(cases[0]);assert(setup.still());assert(!SQLGameData().recordEnding(1,"OTHER","",NO_PLAYER,false,1)&&DB.getNumCommandsExecuted()==0); }
 { historyGame();g_game.m_bFinalInitialized=false;Untouched early;end(cases[0]);assert(early.still());g_game.m_bFinalInitialized=true; }
 // An ending that cannot be written although everything is in place: the game gives up its database.
 { historyGame();assert(DB.exec("CREATE TRIGGER NoEnding BEFORE INSERT ON GameEnd BEGIN SELECT RAISE(ABORT, 'refused'); END;"));
   int const asserts=g_iFailedAsserts;end(cases[0]);assert(g_iFailedAsserts==asserts+1);
   assert(!DB.isValid()&&DB.m_sqlite==NULL);assert(logged("given up: the game's ending could not be recorded: thread 1"));
   assert(has(shown(true),"SQLite: given up: the game's ending could not be recorded. Database out of use now (game type 0).| SQLite error 1811 (constraint failed)."));
   { Untouched gone;end(cases[0]);assert(gone.still()); } }
 assert(DB.uninit());gDLL->m_log.clear();screen().clear();
 std::cout<<"the ending of the game: passed\n";
}
// XANA: 12-20-2026 War history in the game's database (Claude)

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
    "INSERT INTO War VALUES (0, 40, 0, 1, 0, 1, 'DIRECT', 'TOTAL', NULL, 37, -12, 90, 'CAPITULATION', 1), (1, 200, 3, 1, 3, 1, 'HIRED', 'LIMITED', 0, NULL, NULL, NULL, NULL, NULL),"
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
 records();gameSetup();saveAndLoad();badImages();statusOnScreen();wars();warEnds();endings();fuzz(count);olderVersions();writeThisVersion();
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
def static_checks():
 schema=(DLL/'CvGameDatabaseSchema.h').read_text()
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
          2:(2,'3b472d6640149c637c584fc41e1071c6f38cf8d33e1a52d8ff3f9a4a265acb37')}   # XANA: 12-20-2026 (Claude) tables War and GameEnd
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
  if st.startswith('CREATE TABLE'): assert st.endswith(') STRICT;'),st
 # Reads in CvSQLStructs.cpp: a single row by construction, or ordered.
 structs=re.sub(r'#ifdef SQL_EXAMPLE_COMMANDS.*?#endif // SQL_EXAMPLE_COMMANDS','',(DLL/'CvSQLStructs.cpp').read_text(),flags=re.S)
 structs=re.sub(r'/\*.*?\*/','',structs,flags=re.S);structs=re.sub(r'//[^\n]*','',structs)
 reads=[''.join(re.findall(r'"((?:[^"\\]|\\.)*)"',m)) for m in re.findall(r'((?:"(?:[^"\\]|\\.)*"\s*)+)',structs)]
 reads=[r for r in reads if re.match(r'\s*SELECT\b',r,re.I)]
 assert len(reads)>=3,reads
 for r in reads:
  one_row=(re.match(r'\s*SELECT\s+(count|max|min|sum|ifnull\s*\(\s*(max|min|count|sum))\s*\(',r,re.I) and not re.search(r'GROUP\s+BY',r,re.I)) \
          or re.search(r'\bFROM\s+Game\s*;',r,re.I) \
          or re.search(r'\bFROM\s+Participant\s+WHERE\s+iParticipantID\s*=\s*:\w+\s*;',r,re.I)
  # (the table with one row; a row picked by the whole primary key)
  assert one_row or re.search(r'ORDER\s+BY',r,re.I),'a read without ORDER BY that can return several rows: '+r
 return statements,version
with tempfile.TemporaryDirectory(prefix='advciv-sqlsave-') as td:
 d=pathlib.Path(td)
 VERSION=static_checks()[1]
 net=(ROOT/'tests/test_sqlite_net_command.py').read_text()
 part=lambda name: re.search(r"^%s=r'''(.*?)^'''"%name,net,re.S|re.M).group(1)
 names=['SQLiteConnection','SQLiteStatement','SQLiteTransaction','CvDatabaseManager','CvSQLCommand','CvSQLStructs']
 for n in names:
  for ext in ['h','cpp']: shutil.copy(DLL/(n+'.'+ext),d)
 for n in ['CvDatabaseFwd.h','CvDatabaseSchema.h','CvGameDatabaseSchema.h','SQLiteValue.h','CvDatabaseQuery.h']: shutil.copy(DLL/n,d)
 (d/'sqlite').mkdir();shutil.copy(DLL/'sqlite/sqlite3.h',d/'sqlite')
 # As in the other tests: only the Windows path discovery is replaced.
 manager=d/'CvDatabaseManager.cpp';s=manager.read_text();s=s[:s.index('static CvString toUTF8(CvWString const& szWide)')]+'''extern CvString testDatabasePath; CvString CvDatabaseManager::getLocationForFile(CvString& szFailure, bool) { szFailure = (testDatabasePath.empty() ? "test: no path" : ""); return testDatabasePath; }\n''';manager.write_text(s)
 (d/'CvGameCoreDLL.h').write_text(part('STUB'));(d/'CvGame.h').write_text(part('GAME_H'));(d/'CvMessageControl.h').write_text(part('CONTROL_H'))
 (d/'test.cpp').write_text(TEST);(d/'broken.cpp').write_text(BROKEN)
 # The two CvGame functions that fill the tables, exactly as CvGame.cpp has them.
 game_cpp=(DLL/'CvGame.cpp').read_text()
 start=game_cpp.index('void CvGame::registerInDatabase()\n');end=game_cpp.index('// XANA: 12-16-2026 Per-game database in the savegame (Claude)\n',start)
 assert 'void CvGame::recordParticipant(CvPlayer const& kPlayer)\n' in game_cpp[start:end]
 (d/'game_glue.cpp').write_text('#include "CvGameCoreDLL.h"\n#include "CvGame.h"\n#include "CvDatabaseManager.h"\n#line 1 "CvGame.cpp (cut)"\n'+game_cpp[start:end])
 # Where CvGame and CvPlayer call them (not compiled here; their presence is all that can be checked).
 assert re.search(r'itTeam->AI_updateAreaStrategies\(\);\n\tregisterInDatabase\(\);',game_cpp)
 assert 'if (uiFlag >= 29)\n\t\tDB.loadImage(pStream);\n\telse\n\t{\n\t\tDB.uninit();\n' in game_cpp and '\tuiFlag = 29;' in game_cpp
 # XANA: 12-18-2026 (Claude) What a savegame from before the database says, and where the screen is fed
 assert 'DB.logEvent("loaded a savegame from before the database", 0, 0,\n\t\t\t\tCvDatabaseManager::STATUS_NEWS);' in game_cpp
 assert 'void CvGame::updateUnprofiled()\n{\n\tshowDatabaseStatus();' in game_cpp and 'void CvGame::showDatabaseStatus()\n' in game_cpp[start:end]
 assert game_cpp.count('DB.saveImage(pStream);')==1 and game_cpp.rindex('DB.saveImage(pStream);')>game_cpp.rindex('REPRO_TEST_END_WRITE();')
 assert 'if (DB.isValid())\n\t\tDB.reset();' in game_cpp
 assert 'DB.logState("savegame read", CvDatabaseManager::STATUS_LOG_ONLY);' in game_cpp
 # XANA: 12-20-2026 (Claude) Where the game's history is fed from. No test
 # compiles CvTeam.cpp: the text is all that can be checked here.
 team_cpp=(DLL/'CvTeam.cpp').read_text()
 assert ('\tAI().AI_postDeclareWar(eTarget, eWarPlan);\n\t// XANA: 12-20-2026 War history in the game\'s database (Claude)\n' in team_cpp and
  '\tif (isMajorCiv() && kTarget.isMajorCiv() && isAlive() && kTarget.isAlive())\n\t{\n'
  '\t\tGC.getGame().recordWar(getLeaderID(), kTarget.getLeaderID(), getID(), eTarget,\n'
  '\t\t\t\tbPrimaryDoW, bTriggeringWars, bRandomEvent, eSponsor,\n' in team_cpp),'the call of CvGame::recordWar in CvTeam::declareWar'
 assert '\t\t\t\tAI().AI_getWarPlan(eTarget), iDeclarerUtility, iTargetUtility);\n' in team_cpp
 # The two questions to UWAI come first in declareWar, before anything changes,
 # and only for a war that is declared now.
 assert ('\tif (isAtWar(eTarget))\n\t\treturn;\n\t// XANA: 12-20-2026 War history in the game\'s database (Claude)\n' in team_cpp and
  '\tint iDeclarerUtility = MIN_INT;\n\tint iTargetUtility = MIN_INT;\n'
  '\tif (bPrimaryDoW && !bTriggeringWars && !isAlwaysWar() &&\n\t\tGC.getGame().isRecordingHistory())\n\t{\n'
  '\t\tTeamTypes const eMaster = GET_TEAM(eTarget).getMasterTeam();\n'
  '\t\tiDeclarerUtility = getUWAI().warUtilityNow(getID(), eMaster, eSponsor);\n'
  '\t\tiTargetUtility = getUWAI().warUtilityNow(eMaster, getID());\n\t}\n' in team_cpp),'the questions to UWAI in CvTeam::declareWar'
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
 assert body.startswith('int UWAI::warUtilityNow(TeamTypes eAgent, TeamTypes eTarget, PlayerTypes eSponsor) const\n{\n'
  '\tif (!isEnabled() || !isReady() || GC.getGame().getElapsedGameTurns() <= 0)\n\t\treturn MIN_INT;\n'),'the first guard of UWAI::warUtilityNow'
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
 # The stand-in declarations of the new CvGame functions are those of the real
 # CvGame.h, and the new functions of CvPlayerAI and UWAI are declared as used.
 norm=lambda t:re.sub(r'\s+',' ',t);game_h=norm((DLL/'CvGame.h').read_text());stand=norm(part('GAME_H'))
 for name in ['isRecordingHistory','giveUpHistory','recordWar','recordWarEnd','recordWarEndOfTeam','recordCapitulation','endWar','recordEnding']:
  decl=re.search(r'(?:bool|void) %s\([^)]*\)(?: const)?;'%name,stand).group(0);assert decl in game_h,'CvGame.h does not declare '+decl
 assert '\tvoid AI_copyBonusValueMemo(std::vector<int>& kCopy) const;\n\tvoid AI_restoreBonusValueMemo(std::vector<int> const& kCopy);\n' in (DLL/'CvPlayerAI.h').read_text()
 assert '\tint warUtilityNow(TeamTypes eAgent, TeamTypes eTarget,\n\t\t\tPlayerTypes eSponsor = NO_PLAYER) const;\n' in (DLL/'UWAI.h').read_text()
 player_cpp=(DLL/'CvPlayer.cpp').read_text()
 assert 'GC.getGame().recordParticipant(*this);' in player_cpp and 'SQLParticipantData().setParent(getID(), eParent, GC.getGame().getGameTurn());' in player_cpp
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
