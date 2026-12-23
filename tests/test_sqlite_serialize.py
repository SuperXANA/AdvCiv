#!/usr/bin/env python3
"""Experiments with database images (sqlite3_serialize / sqlite3_deserialize).

XANA: 12-15-2026 SQLite serialization experiments (Claude)

Establishes what a serialized database image can be relied on for, before any
game code uses one; results are in docs/SQLiteSerialization.md. Properties
that the save-game design depends on are checked and fail the run. Things that
are only measured (sizes, timings, what SQLite does in situations that the
game must avoid) are printed as RESULT and FACT lines.

Three programs are built against the bundled SQLite, compiled with the
defines of CvGameCoreDLL/BuildSQLite/Makefile.sqlite:
  check35x    the C client that the Windows build also runs; prints image hashes
  experiments C++03, with the production wrappers and CvSQLCommand (E1 to E12)
  probes      the same binary in a child process, for calls that may crash

"Two runs" below always means two databases in one process of one binary.
Another compiler, a 32-bit build and Windows are covered only by the image
lines that check35x prints in the Windows build.

This is a host test (GCC, Linux). It is not a Civ4 DLL build and involves no
savegame, no EXE and no second machine.

Run from the repository root: python3 tests/test_sqlite_serialize.py
SQLITE_TEST_SANITIZE=1    builds SQLite with ASan and the tests with ASan and UBSan.
SQLITE_TEST_OBJECT_DIR=d  keeps compiled SQLite objects in d between runs.
SQLITE_TEST_FUZZ=n        number of damaged images per seed (default 400).
SQLITE_TEST_SOURCE=d      uses the sqlite3.c and sqlite3.h in d (an amalgamation
                          of another version) instead of the bundled sources.
"""
import hashlib, os, pathlib, re, shutil, subprocess, sys, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
DLL=ROOT/'CvGameCoreDLL'
SANITIZE=bool(os.environ.get('SQLITE_TEST_SANITIZE'))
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
#include <cassert>
#include <ctime>
#include <iostream>
#include <set>
#include <map>
#include <fstream>
#include <algorithm>
// The workload, hash and reload helper of the C client, so that these
// experiments and the Windows check run the very same statements.
extern "C" {
#include "check-image.h"
}
CvDatabaseManager g_database; TestGlobals GC; CvString testDatabasePath(":memory:"); unsigned long g_ulTestThread=1;
// XANA: 12-23-2026 (Claude) The archive's write asks the clock (CvDatabaseManager.cpp); nothing here archives a game
void GetSystemTimeAsFileTime(FILETIME* pTime) { pTime->dwLowDateTime=0; pTime->dwHighDateTime=0; }
static CvGame g_game; CvGame& TestGlobals::getGame()const { return g_game; }
FakeDLL g_fakeDLL; FakeDLL* gDLL=&g_fakeDLL;
int g_iFailedAsserts=0;
typedef std::string Bytes;
static const unsigned OWNED=SQLITE_DESERIALIZE_FREEONCLOSE|SQLITE_DESERIALIZE_RESIZEABLE;
#define RESULT(x) do { std::cout<<"RESULT "<<x<<"\n"; } while(0)
// Behaviour that depends on the SQLite version. The driver prints these
// together at the end, so that two versions can be compared line by line.
#define FACT(key,x) do { std::cout<<"FACT "<<key<<": "<<x<<"\n"; } while(0)
// Who releases the buffer when sqlite3_deserialize fails with FREEONCLOSE
// set: found out once, in main(), because the answer differs by version.
static bool g_callerFreesAfterFailure=false;

// --- small helpers ----------------------------------------------------------
static Bytes imageOf(sqlite3* db,const char* schema="main",unsigned flags=0)
{ sqlite3_int64 n=0;unsigned char* p=sqlite3_serialize(db,schema,&n,flags);assert(p!=NULL);
  Bytes s(reinterpret_cast<const char*>(p),static_cast<size_t>(n));if(!(flags&SQLITE_SERIALIZE_NOCOPY)) sqlite3_free(p);return s; }
// The image with the three header fields zeroed that a plain ":memory:"
// database never maintains (see image_hash in check-image.h).
static Bytes bodyOf(Bytes s)
{ for(size_t i=24;i<28&&i<s.size();i++) s[i]=0; for(size_t i=92;i<100&&i<s.size();i++) s[i]=0; return s; }
static void run(sqlite3* db,const char* sql)
{ char* err=NULL; if(sqlite3_exec(db,sql,NULL,NULL,&err)!=SQLITE_OK) { std::cerr<<"SQL failed: "<<sql<<": "<<(err?err:"?")<<"\n";assert(false); } }
// One value, or false if SQLite reports an error (damaged images do that).
static bool textOf(sqlite3* db,const char* sql,std::string& out)
{ sqlite3_stmt* s=NULL;out.clear(); if(sqlite3_prepare_v2(db,sql,-1,&s,NULL)!=SQLITE_OK) return false;
  int rc;bool first=true; while((rc=sqlite3_step(s))==SQLITE_ROW) { const unsigned char* t=sqlite3_column_text(s,0); if(!first) out+="\n"; first=false; out+=t?reinterpret_cast<const char*>(t):"(null)"; }
  sqlite3_finalize(s); return rc==SQLITE_DONE; }
static int intOf(sqlite3* db,const char* sql) { std::string s;bool ok=textOf(db,sql,s);assert(ok);return std::atoi(s.c_str()); }
static sqlite3* openDb(bool utf16=false) { sqlite3* db=NULL;int ok=image_open(&db,utf16?1:0);assert(ok);return db; }
static void closeDb(sqlite3* db) { int rc=sqlite3_close(db);assert(rc==SQLITE_OK); }
// A new database with the example schema. loaded: reopened from its own image
// right away, i.e. of the kind that sqlite3_deserialize produces.
static sqlite3* fresh(int pageSize,bool loaded,bool utf16=false,const char* schema=IMAGE_SCHEMA)
{ sqlite3* db=openDb(utf16);char sql[64];sprintf(sql,"PRAGMA page_size = %d;",pageSize);run(db,sql);run(db,schema);
  if(loaded) { int ok=image_reload(&db,utf16?1:0);assert(ok); } return db; }
// sqlite3_deserialize of a copy of image. With FREEONCLOSE, SQLite owns the
// copy once the call has succeeded; without it, *keep receives the copy.
// Who frees it after a failure depends on the version (findOutWhoFrees).
// The copy gets 20 zero bytes more than the image: sqlite3.h of 3.55.0 says
// that a maliciously malformed image can make SQLite read a few bytes
// beyond it.
static const sqlite3_int64 SPARE=20;
static int loadInto(sqlite3* db,const Bytes& image,unsigned flags=OWNED,const char* schema="main",unsigned char** keep=NULL)
{ sqlite3_int64 n=static_cast<sqlite3_int64>(image.size());unsigned char* p=static_cast<unsigned char*>(sqlite3_malloc64(n+SPARE));assert(p!=NULL);
  std::memset(p,0,static_cast<size_t>(n+SPARE));
  if(n>0) std::memcpy(p,image.data(),image.size());
  if(keep) *keep=p;
  int const rc=sqlite3_deserialize(db,schema,p,n,n+SPARE,flags);
  if(rc!=SQLITE_OK&&(flags&SQLITE_DESERIALIZE_FREEONCLOSE)&&g_callerFreesAfterFailure) sqlite3_free(p);
  return rc; }
// A failed deserialize of a buffer from sqlite3_malloc64: did SQLite's own
// memory count drop by the size of the buffer?
static void findOutWhoFrees(bool report)
{ sqlite3* db=openDb();sqlite3_int64 const n=65536;unsigned char* p=static_cast<unsigned char*>(sqlite3_malloc64(n));assert(p!=NULL);std::memset(p,0,static_cast<size_t>(n));
  sqlite3_int64 const before=sqlite3_memory_used();
  int const rc=sqlite3_deserialize(db,"nosuchschema",p,n,n,SQLITE_DESERIALIZE_FREEONCLOSE);assert(rc!=SQLITE_OK);
  sqlite3_int64 const after=sqlite3_memory_used();
  bool const known=before>=n,freed=known&&after<=before-n/2;
  g_callerFreesAfterFailure=known&&!freed;
  if(g_callerFreesAfterFailure) sqlite3_free(p);                    // (if unknown, a leak is the safe side)
  closeDb(db);
  if(report) FACT("buffer after a failed deserialize with FREEONCLOSE",(!known?"unknown (memory statistics are off)":freed?"freed by SQLite":"left to the caller")); }
static sqlite3* loadedFrom(const Bytes& image) { sqlite3* db=openDb();int rc=loadInto(db,image);assert(rc==SQLITE_OK);return db; }
static void ops(sqlite3* db,int from,int to) { int ok=image_ops(db,from,to);assert(ok); }
static void reload(sqlite3*& db,bool utf16=false) { int ok=image_reload(&db,utf16?1:0);assert(ok); }
static Bytes finish(sqlite3* db) { Bytes s=imageOf(db);closeDb(db);return s; }
// The whole workload; reloadEvery>0 reloads the database that often.
static Bytes build(int pageSize,bool loaded,int reloadEvery,bool utf16=false)
{ sqlite3* db=fresh(pageSize,loaded,utf16);
  if(reloadEvery<=0) ops(db,0,IMAGE_OPS);
  else for(int i=0;i<IMAGE_OPS;i+=reloadEvery) { ops(db,i,std::min(i+reloadEvery,IMAGE_OPS)); if(i+reloadEvery<IMAGE_OPS) reload(db,utf16); }
  return finish(db); }
static const char* yn(bool b) { return b?"yes":"no"; }
// How two images of the same size compare, in words.
static std::string versus(const Bytes& a,const Bytes& b)
{ if(a==b) return "byte-identical";
  if(a.size()!=b.size()) return "different sizes";
  if(bodyOf(a)==bodyOf(b)) return "differ in the header counters only";
  size_t n=0;Bytes const x=bodyOf(a),y=bodyOf(b); for(size_t i=0;i<x.size();i++) n+=(x[i]!=y[i]);
  std::ostringstream o;o<<"differ in "<<n<<" bytes beyond the header counters";return o.str(); }
// Microseconds per repetition. 32 repetitions per look at the clock, so
// that the clock itself does not show up in the result.
#define TIME_US(var,stmt) do { std::clock_t t0=std::clock();long reps=0; do { for(int r_=0;r_<32;r_++) { stmt; } reps+=32; } while(std::clock()-t0<CLOCKS_PER_SEC/8); \
  var=1e6*double(std::clock()-t0)/CLOCKS_PER_SEC/double(reps); } while(0)

// --- E1: are images of the same history the same bytes? ----------------------
static void e1()
{
 Bytes const ref=build(1024,true,0);
 assert(build(1024,true,0)==ref);                                   // a second run
 int const sizes[]={512,1024,2048,4096,8192};
 bool headerDiffers=true,bodySame=true;
 for(int k=0;k<5;k++) {
  Bytes const loaded=build(sizes[k],true,0),plain=build(sizes[k],false,0);
  assert(build(sizes[k],true,1000)==loaded);                        // one save and load
  assert(build(sizes[k],true,100)==loaded);                         // nineteen of them
  headerDiffers=headerDiffers&&plain!=loaded;bodySame=bodySame&&bodyOf(plain)==bodyOf(loaded);
 }
 assert(build(4096,true,1000,true)==build(4096,true,0,true));       // UTF-16
 RESULT("E1 same statements, same bytes: yes (two runs; reloaded once; reloaded 19 times; page sizes 512 to 8192; UTF-8 and UTF-16)");
 FACT("loaded database, reloaded 1 or 19 times, versus never reloaded","byte-identical");
 FACT("plain :memory: database versus loaded database, after the workload",(headerDiffers?(bodySame?"differ in the header counters only":"differ beyond the header counters"):"byte-identical"));
 { char hex[16];sprintf(hex,"%08x",image_hash(reinterpret_cast<const unsigned char*>(ref.data()),static_cast<sqlite3_int64>(ref.size()),1));
   FACT("workload image at page size 1024","body hash "<<hex<<", "<<ref.size()<<" bytes"); }
 // Reading, checking and saving do not touch the image.
 { sqlite3* db=fresh(1024,true); std::string s;
   for(int i=0;i<IMAGE_OPS;i+=50) { ops(db,i,i+50);
     bool ok=textOf(db,"SELECT count(*) FROM LeaderNotes;",s)&&textOf(db,"SELECT iWarID FROM WarHistory ORDER BY iAggressorLeaderID, iTurn;",s)
       &&textOf(db,"PRAGMA quick_check;",s)&&s=="ok"&&textOf(db,"PRAGMA integrity_check;",s)&&s=="ok";assert(ok);
     Bytes copy=imageOf(db),inPlace=imageOf(db,"main",SQLITE_SERIALIZE_NOCOPY);assert(copy==inPlace); }
   assert(finish(db)==ref); }
 RESULT("E1 reads, quick_check, integrity_check and serializing after every 50 statements: image unchanged");
 // Preparing each statement anew changes nothing.
 { sqlite3* db=fresh(1024,true); for(int i=0;i<IMAGE_OPS;i++) ops(db,i,i+1); assert(finish(db)==ref); }
 // A write in one run only.
 { sqlite3* db=fresh(1024,true);ops(db,0,1000);
   run(db,"INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) VALUES (1, 2, 3);");
   run(db,"DELETE FROM WarHistory WHERE iWarID = (SELECT max(iWarID) FROM WarHistory);");
   ops(db,1000,IMAGE_OPS);Bytes const s=finish(db);assert(s!=ref);
   RESULT("E1 one-sided write that is deleted again: images "<<versus(s,ref)); }
 { sqlite3* db=fresh(1024,true);ops(db,0,1000);
   run(db,"BEGIN; INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) VALUES (1, 2, 3); ROLLBACK;");
   ops(db,1000,IMAGE_OPS);Bytes const s=finish(db);
   RESULT("E1 one-sided write that is rolled back, loaded database: images "<<versus(s,ref)); }
 // Transaction boundaries are part of the history.
 { sqlite3* db=fresh(1024,true); for(int i=0;i<IMAGE_OPS;i+=10) { run(db,"BEGIN;");ops(db,i,i+10);run(db,"COMMIT;"); }
   std::string rowsHere,rowsRef;sqlite3* r=loadedFrom(ref);
   bool ok=textOf(db,"SELECT count(*) || '/' || sum(iTurn) FROM WarHistory;",rowsHere)&&textOf(r,"SELECT count(*) || '/' || sum(iTurn) FROM WarHistory;",rowsRef);assert(ok&&rowsHere==rowsRef);closeDb(r);
   Bytes const s=finish(db);
   RESULT("E1 same statements in transactions of ten (same rows): images "<<versus(s,ref)); }
 // VACUUM is deterministic, but only if every run does it at the same point.
 { sqlite3* a=fresh(1024,true);ops(a,0,1000);run(a,"VACUUM;");ops(a,1000,IMAGE_OPS);
   sqlite3* b=fresh(1024,true);ops(b,0,1000);run(b,"VACUUM;");ops(b,1000,IMAGE_OPS);
   Bytes const sa=finish(a),sb=finish(b);assert(sa==sb&&sa!=ref);
   RESULT("E1 VACUUM in both runs at the same statement: byte-identical; versus no VACUUM: "<<versus(sa,ref)<<" ("<<sa.size()<<" versus "<<ref.size()<<" bytes)"); }
 // The image reflects the history, not only the content.
 { sqlite3* a=fresh(1024,true); sqlite3* b=fresh(1024,true);char sql[128];
   for(int i=1;i<=200;i++) { sprintf(sql,"INSERT INTO WarHistory VALUES (%d, %d, 1, 2);",i,i);run(a,sql);
     sprintf(sql,"INSERT INTO WarHistory VALUES (%d, %d, 1, 2);",201-i,201-i);run(b,sql); }
   std::string da,db2;bool ok=textOf(a,"SELECT group_concat(iWarID) FROM (SELECT iWarID FROM WarHistory ORDER BY iWarID);",da)
     &&textOf(b,"SELECT group_concat(iWarID) FROM (SELECT iWarID FROM WarHistory ORDER BY iWarID);",db2);assert(ok&&da==db2);
   Bytes const sa=finish(a),sb=finish(b);
   RESULT("E1 same rows inserted in opposite order: images "<<versus(sa,sb)); }
}

// --- E3: how big is an image? ----------------------------------------------
static std::string tenTables()
{ std::string s;char sql[200];
  for(int t=0;t<10;t++) { sprintf(sql,"CREATE TABLE T%d (a INTEGER PRIMARY KEY, b INTEGER NOT NULL, c INTEGER NOT NULL, d INTEGER NOT NULL, e TEXT NOT NULL);",t);s+=sql; }
  for(int t=0;t<6;t++) { sprintf(sql,"CREATE INDEX I%d ON T%d (b, c);",t,t);s+=sql; }
  return s; }
static void fill(sqlite3* db,int rows)
{ sqlite3_stmt* s=NULL;int rc=sqlite3_prepare_v2(db,"INSERT INTO T0 (b, c, d, e) VALUES (?1, ?2, ?3, ?4);",-1,&s,NULL);assert(rc==SQLITE_OK);
  run(db,"BEGIN;");
  for(int i=0;i<rows;i++) { unsigned x=image_mix(static_cast<unsigned>(i));
    sqlite3_bind_int(s,1,static_cast<int>(x%50u));sqlite3_bind_int(s,2,i/4);sqlite3_bind_int(s,3,static_cast<int>((x>>8)%1000u));
    sqlite3_bind_text(s,4,"a remembered deed, 24 ch",-1,SQLITE_STATIC);rc=sqlite3_step(s);assert(rc==SQLITE_DONE);sqlite3_reset(s); }
  run(db,"COMMIT;");sqlite3_finalize(s); }
static void e3()
{
 int const sizes[]={512,1024,4096};
 for(int k=0;k<3;k++) {
  sqlite3* small=fresh(sizes[k],false);size_t const smallEmpty=imageOf(small).size();closeDb(small);
  sqlite3* db=fresh(sizes[k],false,false,tenTables().c_str());size_t const empty=imageOf(db).size();
  fill(db,1000);size_t const full=imageOf(db).size();
  run(db,"DELETE FROM T0 WHERE a % 10 <> 0;");size_t const afterDelete=imageOf(db).size();
  run(db,"VACUUM;");size_t const afterVacuum=imageOf(db).size();
  Bytes const s=imageOf(db);size_t zeros=0; for(size_t i=0;i<s.size();i++) zeros+=(s[i]==0);
  closeDb(db);
  RESULT("E3 page size "<<sizes[k]<<": example schema empty="<<smallEmpty<<" bytes; 10 tables + 6 indexes empty="<<empty
    <<"; with 1000 rows="<<full<<" ("<<(full-empty)/1000<<" bytes per row incl. index); after deleting 900 rows="<<afterDelete
    <<"; after VACUUM="<<afterVacuum<<" ("<<zeros*100/s.size()<<"% zero bytes)"); }
 RESULT("E3 the 2000-statement workload: "<<build(512,true,0).size()<<" bytes at page size 512, "<<build(1024,true,0).size()
   <<" at 1024, "<<build(4096,true,0).size()<<" at 4096");
}

// --- E4: how long do the image operations take? ------------------------------
static volatile unsigned g_sink;
static void e4(bool sanitized)
{
 if(sanitized) { RESULT("E4 timings skipped in a sanitizer build");return; }
 int const rows[]={120,3200,52000};
 for(int k=0;k<3;k++) {
  sqlite3* db=fresh(1024,false,false,tenTables().c_str());fill(db,rows[k]);reload(db);
  Bytes const image=imageOf(db);double plainCopy,copy,inPlace,load,hash,quick,full;std::string s;
  { sqlite3* plain=fresh(1024,false,false,tenTables().c_str());fill(plain,rows[k]);
    TIME_US(plainCopy,{ sqlite3_int64 n=0;unsigned char* p=sqlite3_serialize(plain,"main",&n,0);sqlite3_free(p); });closeDb(plain); }
  TIME_US(copy,{ sqlite3_int64 n=0;unsigned char* p=sqlite3_serialize(db,"main",&n,0);sqlite3_free(p); });
  TIME_US(inPlace,{ sqlite3_int64 n=0;sqlite3_serialize(db,"main",&n,SQLITE_SERIALIZE_NOCOPY); });
  TIME_US(load,{ sqlite3* c=loadedFrom(image);intOf(c,"SELECT count(*) FROM sqlite_master;");closeDb(c); });
  TIME_US(hash,{ g_sink=g_sink^image_hash(reinterpret_cast<const unsigned char*>(image.data()),static_cast<sqlite3_int64>(image.size()),1); });   // the result is used, so the loop stays
  TIME_US(quick,{ textOf(db,"PRAGMA quick_check;",s); });
  TIME_US(full,{ textOf(db,"PRAGMA integrity_check;",s); });
  closeDb(db);
  RESULT("E4 image of "<<image.size()/1024<<" KB: serialize a plain database="<<plainCopy<<" us, a loaded one="<<copy<<" us, in place="<<inPlace<<" us, copy+open+deserialize+first query+close="<<load
    <<" us, FNV-1a hash="<<hash<<" us, quick_check="<<quick<<" us, integrity_check="<<full<<" us"); }
}

// --- E5: save and load through the production wrappers -----------------------
static CvSQLCommand commandFor(int i)
{ unsigned const x=image_mix(static_cast<unsigned>(i)),kind=x%100u;int const player=static_cast<int>((x>>8)%7u),leader=static_cast<int>((x>>12)%50u);
  if(kind<55u) { char note[64];sprintf(note,"note %d on leader %d",i,leader);CvSQLCommand c(SQLCOMMAND_LEADER_NOTE_SET);c.addInt(player).addInt(leader).addInt(i/4).addText(note);return c; }
  if(kind<75u) { CvSQLCommand c(SQLCOMMAND_LEADER_NOTE_CLEAR);c.addInt(player).addInt(leader);return c; }
  CvSQLCommand c(SQLCOMMAND_WAR_DECLARED);c.addInt(i/4).addInt(leader).addInt(static_cast<int>((x>>20)%50u));return c; }
static sqlite3* raw() { return DB.m_sqlite->m_database; }
// False at the first command that fails; g_why then says what SQLite reported.
static std::string g_why;
static bool commands(int from,int to)
{ for(int i=from;i<to;i++) if(!commandFor(i).execute()) { g_why=sqlite3_errmsg(raw());return false; }
  return true; }
// XANA: 12-16-2026 Per-game database in the savegame (Claude)
// The manager creates its database in memory, UTF-8, with the schema that is
// compiled into it (here with the two example tables, SQL_EXAMPLE_COMMANDS),
// and makes it of the loaded kind before the first statement. The save and
// load hooks that this file used to sketch are CvDatabaseManager::saveImage
// and loadImage now; the experiments call those.
static void newGame() { bool ok=DB.reset()&&DB.isValid();assert(ok); }
static void saveGame(FDataStreamBase& out)
{ assert(sqlite3_get_autocommit(raw())!=0);                       // never in the middle of a transaction
  DB.saveImage(&out); }
static bool loadGame(FDataStreamBase& in)
{ newGame();                                                       // CvGame::read begins with reset()
  if(DB.loadImage(&in)) return true;
  g_why=gDLL->m_log.empty()?std::string("loadImage refused the image"):gDLL->m_log.back();return false; }
// XANA: 12-16-2026 Per-game database in the savegame (Claude)
static std::string dump()
{ std::string a,b;bool ok=textOf(raw(),"SELECT iPlayerID || ',' || iLeaderID || ',' || iTurn || ',' || szNote FROM LeaderNotes ORDER BY iPlayerID, iLeaderID;",a)
    &&textOf(raw(),"SELECT iWarID || ',' || iTurn || ',' || iAggressorLeaderID || ',' || iTargetLeaderID FROM WarHistory ORDER BY iWarID;",b);
  return ok?a+"\n--\n"+b:std::string("(unreadable: ")+sqlite3_errmsg(raw())+")"; }
#define STEP(x) do { if(!(x)) { if(g_why.empty()) g_why=#x; return false; } } while(0)
// Save, quit, load and join through CvDatabaseManager and CvSQLCommand.
// False, with g_why set, at the first step that does not hold.
static bool saveLoad()
{
 int const N=600,K=300;g_why.clear();
 // The game without any save or load.
 newGame();
 { std::string enc;STEP(textOf(raw(),"PRAGMA encoding;",enc));STEP(enc=="UTF-8"); }
 STEP(intOf(raw(),"PRAGMA page_size;")==1024);
 STEP(commands(0,N));
 std::string const rows=dump();Bytes const whole=imageOf(raw());unsigned const digest=DB.getCommandDigest();
 // A machine that saves at K, quits, loads and plays on.
 newGame();STEP(commands(0,K));FDataStreamBase save;saveGame(save);STEP(DB.uninit());
 { FDataStreamBase in(save.bytes());STEP(loadGame(in));STEP(in.left()==0&&in.m_iOverruns==0); }
 STEP(DB.isValid()&&DB.getNumCommandsExecuted()==K);
 STEP(intOf(raw(),"PRAGMA foreign_keys;")==1&&intOf(raw(),"PRAGMA user_version;")==SQL_SCHEMA_VERSION);
 { SQLiteTransaction t;STEP(t.isValid());STEP(t.commit()); }           // transaction tracking survived the load
 STEP(commands(K,N));
 STEP(imageOf(raw())==whole&&dump()==rows&&DB.getCommandDigest()==digest&&DB.getNumCommandsExecuted()==N);
 STEP(DB.m_statementPool["LeaderNoteSet"].size()==1);
 // A machine that joins: it only ever sees the save.
 { FDataStreamBase in(save.bytes());STEP(loadGame(in)); } STEP(commands(K,N));
 STEP(imageOf(raw())==whole&&dump()==rows&&DB.getCommandDigest()==digest);
 return DB.uninit();
}
static void e5()
{
 bool const ok=saveLoad();
 if(!ok) std::cerr<<"E5 failed at: "<<g_why<<"\n";
 assert(ok);
 RESULT("E5 through CvDatabaseManager (saveImage, loadImage) and CvSQLCommand: save at 300, quit, load, continue to 600 gives the same rows, digest and image (every byte) as the run without a save; so does a run that only loads that save");
 RESULT("E5 after a load: foreign_keys still on, transaction tracking works, statement cache refills; counter and digest are not in the image and are saved beside it");
 FACT("save, load and join through CvDatabaseManager","works, byte-identical images");
 // The control: a UTF-16 database, which SQLiteConnection::open made through
 // sqlite3_open16 until 2026-12-16. The manager cannot have one any more (it
 // refuses such an image by its header), so this is a connection of its own.
 { sqlite3* db=openDb(true);run(db,IMAGE_SCHEMA);std::string why("works");
   if(loadInto(db,imageOf(db))!=SQLITE_OK) why=std::string("the load fails: ")+sqlite3_errmsg(db);
   else { char* err=NULL;if(sqlite3_exec(db,"INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) VALUES (1, 2, 3);",NULL,NULL,&err)!=SQLITE_OK) why=std::string("fails: ")+(err?err:"?");sqlite3_free(err); }
   sqlite3_close(db);
   FACT("load on a UTF-16 database, as sqlite3_open16 made it until 2026-12-16",why); }
}

// --- E6: what deserialize and serialize expect --------------------------------
static void e6()
{
 Bytes const image=build(1024,true,0);
 { sqlite3* db=openDb();int rc=loadInto(db,image,OWNED,"nosuchschema");closeDb(db);assert(rc!=SQLITE_OK);
   RESULT("E6 deserialize into an unknown schema name: rc="<<rc<<"; with FREEONCLOSE the buffer is then "
     <<(g_callerFreesAfterFailure?"left to the caller (the header says SQLite frees it)":"freed by SQLite, or its fate is unknown (see the FACT line)")); }
 { const char* const write="INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) VALUES (1, 2, 3);";
   sqlite3* db=openDb();int rc=loadInto(db,image,SQLITE_DESERIALIZE_FREEONCLOSE|SQLITE_DESERIALIZE_RESIZEABLE|SQLITE_DESERIALIZE_READONLY);assert(rc==SQLITE_OK);
   int const before=intOf(db,"SELECT count(*) FROM WarHistory;");assert(before>0);
   rc=sqlite3_exec(db,write,NULL,NULL,NULL);int const after=intOf(db,"SELECT count(*) FROM WarHistory;");
   RESULT("E6 SQLITE_DESERIALIZE_READONLY: a write returns rc="<<rc<<" and the row count went from "<<before<<" to "<<after<<" (the header promises read-only)");
   FACT("SQLITE_DESERIALIZE_READONLY",(after==before?"honoured, a write fails":"ignored, a write succeeds"));
   run(db,"PRAGMA query_only = ON;");rc=sqlite3_exec(db,write,NULL,NULL,NULL);assert(rc==SQLITE_READONLY&&intOf(db,"SELECT count(*) FROM WarHistory;")==after);closeDb(db);
   RESULT("E6 PRAGMA query_only = ON on the same connection: a write returns SQLITE_READONLY"); }
 { sqlite3* db=openDb();unsigned char* keep=NULL;int rc=loadInto(db,image,0,"main",&keep);assert(rc==SQLITE_OK);
   run(db,"BEGIN;");rc=SQLITE_OK; for(int i=0;i<4000&&rc==SQLITE_OK;i++) rc=sqlite3_exec(db,"INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) VALUES (1, 2, 3);",NULL,NULL,NULL);
   int const rcCommit=rc==SQLITE_OK?sqlite3_exec(db,"COMMIT;",NULL,NULL,NULL):rc;sqlite3_exec(db,"ROLLBACK;",NULL,NULL,NULL);closeDb(db);sqlite3_free(keep);
   assert(rcCommit!=SQLITE_OK);
   RESULT("E6 without RESIZEABLE: growing beyond the buffer fails with rc="<<rcCommit<<" (SQLITE_FULL is "<<SQLITE_FULL<<")"); }
 { sqlite3* db=fresh(1024,false);sqlite3_int64 n=-1;bool const plainNull=sqlite3_serialize(db,"main",&n,SQLITE_SERIALIZE_NOCOPY)==NULL;
   reload(db);n=-1;const unsigned char* p=sqlite3_serialize(db,"main",&n,SQLITE_SERIALIZE_NOCOPY);assert(p!=NULL&&n>0);
   Bytes const copy=imageOf(db);assert(copy==Bytes(reinterpret_cast<const char*>(p),static_cast<size_t>(n)));closeDb(db);
   RESULT("E6 NOCOPY: "<<(plainNull?"NULL":"a buffer")<<" for a plain :memory: database, the live buffer for a loaded one"); }
 for(int kind=0;kind<2;kind++) { sqlite3* db=fresh(1024,kind==1);ops(db,0,100);Bytes const before=imageOf(db);
   run(db,"BEGIN; INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) VALUES (1, 2, 3);");
   Bytes const during=imageOf(db);run(db,"ROLLBACK;");Bytes const after=imageOf(db);closeDb(db);assert(after==before);
   RESULT("E6 serialize inside an open transaction, "<<(kind?"loaded":"plain")<<" database: image contains the uncommitted row="<<yn(during!=before)<<"; after ROLLBACK the image is the old one again"); }
 // A transaction that does not fit in the page cache spills into the buffer.
 { sqlite3* db=fresh(1024,true,false,tenTables().c_str());fill(db,60000);Bytes const before=imageOf(db);
   run(db,"BEGIN; UPDATE T0 SET b = b + 1, c = c + 7;");Bytes const during=imageOf(db);
   std::string check="not loadable";{ sqlite3* c=openDb(); if(loadInto(c,during)==SQLITE_OK&&!textOf(c,"PRAGMA integrity_check;",check)) check=sqlite3_errmsg(c); sqlite3_close(c); }
   run(db,"ROLLBACK;");assert(imageOf(db)==before);closeDb(db);
   RESULT("E6 serialize inside an open transaction that updates 60000 rows, loaded database: image changed="<<yn(during!=before)<<"; integrity_check of that image: "<<check.substr(0,60));
   FACT("image taken inside a large open transaction, loaded database",(during==before?"the committed state":check=="ok"?"another state that passes integrity_check":"a damaged database")); }
 { sqlite3* db=fresh(1024,true);ops(db,0,100);sqlite3_stmt* s=NULL;
   int rc=sqlite3_prepare_v2(db,"SELECT count(*) FROM WarHistory;",-1,&s,NULL);assert(rc==SQLITE_OK);
   rc=sqlite3_step(s);assert(rc==SQLITE_ROW);int const small=sqlite3_column_int(s,0);sqlite3_reset(s);
   rc=loadInto(db,image);assert(rc==SQLITE_OK);
   rc=sqlite3_step(s);int const big=rc==SQLITE_ROW?sqlite3_column_int(s,0):-1;sqlite3_finalize(s);
   int const expect=intOf(db,"SELECT count(*) FROM WarHistory;");closeDb(db);
   RESULT("E6 a statement prepared before deserialize, reset, then stepped afterwards: rc="<<rc<<", sees the new image="<<yn(big==expect&&big!=small)); }
}

// --- E7: an image is input from another machine --------------------------------
enum Verdict { V_OK, V_PRECHECK, V_DESERIALIZE, V_CHECK, V_SCHEMA, V_VERSION, NUM_VERDICTS };
static const char* const VERDICTS[]={"accepted","refused before SQLite sees it","refused by deserialize","refused by the database check","refused: schema differs","refused: user_version differs"};
static bool schemaOf(sqlite3* db,std::string& out)
{ return textOf(db,"SELECT type || '|' || name || '|' || tbl_name || '|' || rootpage || '|' || ifnull(sql, '') FROM sqlite_master ORDER BY type, name;",out); }
// The checks planned for a load hook. The image is opened on a connection of
// its own that is set to query_only, so that a refused image never touches
// the game's. (SQLITE_DESERIALIZE_READONLY does nothing before 3.27.)
// full: PRAGMA integrity_check instead of the faster quick_check.
static Verdict validate(const Bytes& image,const std::string& schema,int version,bool full=true)
{
 if(image.size()<512||image.size()>(64u<<20)||std::memcmp(image.data(),"SQLite format 3\0",16)!=0) return V_PRECHECK;
 unsigned pageSize=(static_cast<unsigned char>(image[16])<<8)|static_cast<unsigned char>(image[17]); if(pageSize==1) pageSize=65536;
 if(pageSize<512||(pageSize&(pageSize-1))!=0||image.size()%pageSize!=0) return V_PRECHECK;
 if(image[18]!=1||image[19]!=1) return V_PRECHECK;                    // a WAL-mode image cannot be opened from memory
 unsigned const pages=(static_cast<unsigned char>(image[28])<<24)|(static_cast<unsigned char>(image[29])<<16)|(static_cast<unsigned char>(image[30])<<8)|static_cast<unsigned char>(image[31]);
 if(pages!=image.size()/pageSize) return V_PRECHECK;
 sqlite3* db=openDb();Verdict v=V_OK;std::string s;
 if(loadInto(db,image,SQLITE_DESERIALIZE_FREEONCLOSE)!=SQLITE_OK) v=V_DESERIALIZE;
 else if(sqlite3_exec(db,"PRAGMA query_only = ON;",NULL,NULL,NULL)!=SQLITE_OK||!textOf(db,full?"PRAGMA integrity_check;":"PRAGMA quick_check;",s)||s!="ok") v=V_CHECK;
 else if(!schemaOf(db,s)||s!=schema) v=V_SCHEMA;
 else if(!textOf(db,"PRAGMA user_version;",s)||std::atoi(s.c_str())!=version) v=V_VERSION;
 sqlite3_close(db);return v;
}
static Bytes withSql(const char* extra) { sqlite3* db=fresh(1024,true);ops(db,0,200);run(db,extra);return finish(db); }
static void e7()
{
 sqlite3* good=fresh(1024,true);ops(good,0,200);std::string schema;bool ok=schemaOf(good,schema);assert(ok);Bytes const image=finish(good);
 size_t const pages=image.size()/1024;assert(pages>8);
 assert(validate(image,schema,1)==V_OK&&validate(image,schema,1,false)==V_OK);
 assert(validate(build(1024,false,0),schema,1)==V_OK);                                    // a plain image is as acceptable
 assert(validate(Bytes(),schema,1)==V_PRECHECK&&validate(Bytes(1,'S'),schema,1)==V_PRECHECK&&validate(Bytes(511,'\0'),schema,1)==V_PRECHECK);
 assert(validate(image.substr(0,(pages/2)*1024),schema,1)==V_PRECHECK);                   // cut to half the pages
 assert(validate(image.substr(0,image.size()-1),schema,1)==V_PRECHECK);                   // one byte short
 assert(validate(image+Bytes(1024,'\0'),schema,1)==V_PRECHECK);                           // one page too many
 { Bytes b=image;b[3]='x';assert(validate(b,schema,1)==V_PRECHECK); }                     // magic
 { Bytes b=image;b[16]=0x03;b[17]=0x21;assert(validate(b,schema,1)==V_PRECHECK); }        // page size
 { Bytes b=image;b[18]=2;b[19]=2;assert(validate(b,schema,1)==V_PRECHECK); }              // marked as WAL mode
 assert(validate(Bytes(4096,'\xff'),schema,1)==V_PRECHECK);
 // Each page wiped in turn. SQLite keeps no checksums: its checks follow the
 // structure of the database, so a wiped page is reported only if the
 // structure breaks. Rows are read back to see what a passing image lost.
 { const char* const rows="SELECT (SELECT ifnull(group_concat(iPlayerID || ':' || iLeaderID || ':' || iTurn || ':' || hex(szNote), ','), '') FROM (SELECT * FROM LeaderNotes ORDER BY iPlayerID, iLeaderID))"
     " || '/' || (SELECT ifnull(group_concat(iWarID || ':' || iTurn || ':' || iAggressorLeaderID || ':' || iTargetLeaderID, ','), '') FROM (SELECT * FROM WarHistory ORDER BY iWarID));";
   std::string s,want;sqlite3* db=openDb();int rc=loadInto(db,image);assert(rc==SQLITE_OK);ok=textOf(db,"PRAGMA freelist_count;",s)&&textOf(db,rows,want);assert(ok);sqlite3_close(db);
   int const freePages=std::atoi(s.c_str());int caught=0,quick=0,harmless=0,silent=0,unchanged=0;
   for(size_t pg=1;pg<pages;pg++) {
    Bytes b=image;b.replace(pg*1024,1024,Bytes(1024,'\0')); if(b==image) { unchanged++;continue; }
    Verdict const v=validate(b,schema,1); assert(v==V_CHECK||v==V_OK);
    if(v==V_CHECK) { caught++; if(validate(b,schema,1,false)==V_CHECK) quick++; continue; }
    db=openDb();rc=loadInto(db,b);assert(rc==SQLITE_OK);ok=textOf(db,rows,s);sqlite3_close(db);
    if(ok&&s==want) harmless++; else silent++;
   }
   assert(caught>0&&harmless<=freePages);
   { Bytes b=image;b.replace(1024,1024,Bytes(1024,'\0'));assert(validate(b,schema,1)==V_CHECK); }   // page 2: the root of the first table
   std::cout<<"RESULT E7 each of the "<<pages-1<<" pages after the first wiped in turn: integrity_check refuses "<<caught<<" (quick_check "<<quick<<" of them); "
     <<harmless<<" pass with every row unchanged (the image has "<<freePages<<" free pages); "<<silent<<" pass with changed rows (SQLite has no checksums; the last page of a long text is one such); "
     <<unchanged<<" were zero already\n"; }
 assert(validate(withSql("CREATE TRIGGER Sneak AFTER INSERT ON WarHistory BEGIN DELETE FROM LeaderNotes; END;"),schema,1)==V_SCHEMA);
 assert(validate(withSql("CREATE VIEW Sneak AS SELECT * FROM LeaderNotes;"),schema,1)==V_SCHEMA);
 assert(validate(withSql("CREATE TABLE Sneak (x);"),schema,1)==V_SCHEMA);
 assert(validate(withSql("DROP INDEX WarHistoryAggressor;"),schema,1)==V_SCHEMA);
 assert(validate(withSql("PRAGMA user_version = 2;"),schema,1)==V_VERSION);
 { sqlite3* other=fresh(1024,true,false,tenTables().c_str());assert(validate(finish(other),schema,1)==V_SCHEMA); }
 RESULT("E7 hand-made bad images: empty, too short, cut to half its pages, one byte short, one page long, bad magic, bad page size, marked as WAL, all 0xFF: refused before SQLite sees them");
 RESULT("E7 valid images with an extra trigger, view or table, a missing index or another schema: refused by the schema comparison; another user_version: refused by the version comparison");
}
// Damaged copies of a valid image: what do the checks make of them, and what
// does SQLite do with the ones that pass? Run in a child process. The base
// image has overflow pages and free pages (see image_ops).
static unsigned g_x;
static unsigned rnd(unsigned n) { g_x=image_mix(g_x+0x9e3779b9u);return g_x%n; }
static void damage(Bytes& b,int kind)
{
 size_t const page=1024,pages=b.size()/page;
 // Half of the damage goes to the first two pages (header and schema).
 size_t const at=rnd(2)?rnd(2048):rnd(static_cast<unsigned>(b.size()));
 switch(kind) {
 case 0: for(int f=1+static_cast<int>(rnd(6));f>0;f--) { size_t const o=rnd(2)?rnd(2048):rnd(static_cast<unsigned>(b.size()));b[o]=static_cast<char>(b[o]^static_cast<char>(1u<<rnd(8))); } break; // bit flips
 case 1: for(size_t n=1+rnd(64),o=at;n>0&&o<b.size();n--,o++) b[o]=static_cast<char>(rnd(256)); break;      // a run of random bytes
 case 2: { size_t const p1=rnd(static_cast<unsigned>(pages)),p2=rnd(static_cast<unsigned>(pages));             // two pages swapped
   Bytes const t=b.substr(p1*page,page);b.replace(p1*page,page,b.substr(p2*page,page));b.replace(p2*page,page,t); } break;
 case 3: b.replace(rnd(static_cast<unsigned>(pages))*page,page,Bytes(page,'\0')); break;                        // a page of zeros
 case 4: b.replace(rnd(static_cast<unsigned>(pages))*page,page,b.substr(rnd(static_cast<unsigned>(pages))*page,page)); break; // a page copied over another
 default: { static const unsigned char extremes[][4]={{0,0,0,0},{0xff,0xff,0xff,0xff},{0x7f,0xff,0xff,0xff},{0,0,0xff,0xff},{0x80,0,0,0}}; // a number set to an extreme
   const unsigned char* e=extremes[rnd(5)]; for(size_t i=0,n=2+2*rnd(2);i<n&&at+i<b.size();i++) b[at+i]=static_cast<char>(e[4-n+i]); } break;
 }
}
static int fuzz(unsigned seed,int count)
{
 static const char* const KINDS[]={"bit flips","random run","pages swapped","page zeroed","page duplicated","extreme number"};
 sqlite3* good=fresh(1024,true);ops(good,0,700);std::string schema;bool ok=schemaOf(good,schema);assert(ok);Bytes const image=finish(good);
 int tally[NUM_VERDICTS]={0},quickOnly=0,usable=0;g_x=seed*2654435761u+1u;std::set<Bytes> seen;seen.insert(image);
 for(int i=0;i<count;i++) {
  std::fprintf(stderr,"mutant %d (%s)\n",i,KINDS[i%6]);                 // so that a crash names its image
  Bytes b=image;damage(b,i%6);
  if(!seen.insert(b).second) continue;                                  // unchanged, or seen before
  Verdict const v=validate(b,schema,1);tally[v]++;
  if(v==V_CHECK&&validate(b,schema,1,false)==V_OK) quickOnly++;          // quick_check alone would have let it through
  if(v!=V_OK) continue;
  // Passed everything: play on with it as the game would.
  sqlite3* db=openDb(); if(loadInto(db,b)==SQLITE_OK) { std::string s;
    bool fine=textOf(db,"SELECT count(*), sum(length(szNote)) FROM LeaderNotes;",s)&&textOf(db,"SELECT iWarID FROM WarHistory ORDER BY iAggressorLeaderID, iTurn;",s);
    fine=image_ops(db,700,900)&&fine;fine=textOf(db,"PRAGMA integrity_check;",s)&&s=="ok"&&fine;usable+=fine; }
  sqlite3_close(db);
 }
 std::cout<<"FUZZ seed="<<seed<<" distinct damaged images="<<seen.size()-1<<" (base image "<<image.size()<<" bytes)";
 for(int v=1;v<NUM_VERDICTS;v++) std::cout<<"; "<<VERDICTS[v]<<"="<<tally[v];
 std::cout<<" (of which quick_check alone would have accepted "<<quickOnly<<"); passed all checks="<<tally[V_OK]<<", of which "<<usable
   <<" took 200 more statements and a final integrity_check without error\n";
 return 0;
}

// --- E8: text bytes ------------------------------------------------------------
static Bytes roundTrip(sqlite3* db,const Bytes& text,bool viaImage)
{ run(db,"CREATE TABLE IF NOT EXISTS Note (id INTEGER PRIMARY KEY, szNote TEXT NOT NULL); DELETE FROM Note;");
  sqlite3_stmt* s=NULL;int rc=sqlite3_prepare_v2(db,"INSERT INTO Note (id, szNote) VALUES (1, :szNote);",-1,&s,NULL);assert(rc==SQLITE_OK);
  sqlite3_bind_text(s,1,text.c_str(),-1,SQLITE_TRANSIENT);rc=sqlite3_step(s);assert(rc==SQLITE_DONE);sqlite3_finalize(s);
  sqlite3* reader=viaImage?loadedFrom(imageOf(db)):db;
  rc=sqlite3_prepare_v2(reader,"SELECT szNote FROM Note WHERE id = 1;",-1,&s,NULL);assert(rc==SQLITE_OK);rc=sqlite3_step(s);assert(rc==SQLITE_ROW);
  Bytes out(reinterpret_cast<const char*>(sqlite3_column_text(s,0)));sqlite3_finalize(s); if(viaImage) closeDb(reader); return out; }
static void e8()
{
 Bytes all; for(int c=1;c<=255;c++) all+=static_cast<char>(c);         // every byte value except NUL
 { sqlite3* db=openDb(false);assert(roundTrip(db,all,false)==all&&roundTrip(db,all,true)==all);
   std::string enc;textOf(db,"PRAGMA encoding;",enc);closeDb(db);
   RESULT("E8 sqlite3_open(\":memory:\"): encoding "<<enc<<"; all 255 non-NUL byte values come back unchanged, also through an image"); }
 { sqlite3* db=openDb(true);Bytes const out=roundTrip(db,all,false);std::string enc;textOf(db,"PRAGMA encoding;",enc);closeDb(db);
   RESULT("E8 sqlite3_open16 (what SQLiteConnection::open did until 2026-12-16): encoding "<<enc<<"; 255 bytes in, "<<out.size()<<" bytes out, unchanged="<<yn(out==all)); }
 { sqlite3* db=openDb(true);run(db,"PRAGMA encoding = \"UTF-8\";");assert(roundTrip(db,all,false)==all);closeDb(db);
   RESULT("E8 sqlite3_open16 followed by PRAGMA encoding = \"UTF-8\" before the first table: unchanged"); }
 // XANA: 12-16-2026 Per-game database in the savegame (Claude)
 // The manager's own database.
 { newGame();std::string enc,page;textOf(raw(),"PRAGMA encoding;",enc);textOf(raw(),"PRAGMA page_size;",page);
   assert(enc=="UTF-8"&&page=="1024");assert(roundTrip(raw(),all,false)==all&&roundTrip(raw(),all,true)==all);
   bool ok=DB.uninit();assert(ok);
   RESULT("E8 the database that CvDatabaseManager creates: encoding "<<enc<<", page_size "<<page<<" (set before its transaction); all 255 non-NUL byte values come back unchanged, also through an image"); }
 // XANA: 12-16-2026 Per-game database in the savegame (Claude)
}

// --- E9: counter and digest inside the database -----------------------------------
static void counted(sqlite3* db,int from,int to)
{ sqlite3_stmt* s=NULL;int rc=sqlite3_prepare_v2(db,"UPDATE SyncState SET iCommands = iCommands + 1, iDigest = ((iDigest * 31) + :i) % 2147483647;",-1,&s,NULL);assert(rc==SQLITE_OK);
  for(int i=from;i<to;i++) { run(db,"BEGIN;");ops(db,i,i+1);sqlite3_bind_int(s,1,i);rc=sqlite3_step(s);assert(rc==SQLITE_DONE);sqlite3_reset(s);run(db,"COMMIT;"); }
  sqlite3_finalize(s); }
static void e9(bool sanitized)
{
 const char* const extra="CREATE TABLE SyncState (id INTEGER PRIMARY KEY CHECK (id = 1), iCommands INTEGER NOT NULL, iDigest INTEGER NOT NULL); INSERT INTO SyncState VALUES (1, 0, 0);";
 sqlite3* a=fresh(1024,true);run(a,extra);reload(a);counted(a,0,IMAGE_OPS);
 sqlite3* b=fresh(1024,true);run(b,extra);reload(b);counted(b,0,1000);reload(b);counted(b,1000,IMAGE_OPS);
 assert(intOf(a,"SELECT iCommands FROM SyncState;")==IMAGE_OPS&&intOf(a,"SELECT iDigest FROM SyncState;")==intOf(b,"SELECT iDigest FROM SyncState;"));
 Bytes const sa=finish(a),sb=finish(b);assert(sa==sb);
 RESULT("E9 counter and digest in a one-row table, updated in the transaction of each statement: travels with the image, same bytes on a reloaded machine; image "
   <<sa.size()<<" bytes versus "<<build(1024,true,0).size()<<" without");
 if(sanitized) return;
 double plain,with;
 { sqlite3* db=fresh(1024,true);std::clock_t t0=std::clock(); for(int i=0;i<IMAGE_OPS;i++) ops(db,i,i+1); plain=1e6*double(std::clock()-t0)/CLOCKS_PER_SEC/IMAGE_OPS;closeDb(db); }
 { sqlite3* db=fresh(1024,true);run(db,extra);std::clock_t t0=std::clock();counted(db,0,IMAGE_OPS);with=1e6*double(std::clock()-t0)/CLOCKS_PER_SEC/IMAGE_OPS;closeDb(db); }
 RESULT("E9 cost per statement (prepare included): "<<plain<<" us alone, "<<with<<" us with the counter update and an explicit transaction");
}

// --- E10: the per-game database next to the cross-game file ------------------------
struct War { std::string game;int seq,turn,aggressor,target; };
static const char* const ARCHIVE_SCHEMA=
 "CREATE TABLE ArchiveGames (szGameID TEXT PRIMARY KEY, iEndTurn INTEGER NOT NULL) WITHOUT ROWID;"
 "CREATE TABLE ArchiveWars (szGameID TEXT NOT NULL, iSeq INTEGER NOT NULL, iTurn INTEGER NOT NULL, iAggressorLeaderID INTEGER NOT NULL,"
 " iTargetLeaderID INTEGER NOT NULL, PRIMARY KEY (szGameID, iSeq)) WITHOUT ROWID;";
static const char* const SESSION_EXTRA=
 "CREATE TABLE GameInfo (id INTEGER PRIMARY KEY CHECK (id = 1), szGameID TEXT NOT NULL);"
 "CREATE TABLE RememberedWars (szGameID TEXT NOT NULL, iSeq INTEGER NOT NULL, iTurn INTEGER NOT NULL, iAggressorLeaderID INTEGER NOT NULL,"
 " iTargetLeaderID INTEGER NOT NULL, PRIMARY KEY (szGameID, iSeq)) WITHOUT ROWID;";
static void makeArchive(const char* file,const char* rows)
{ std::remove(file);sqlite3* db=NULL;int rc=sqlite3_open(file,&db);assert(rc==SQLITE_OK);run(db,ARCHIVE_SCHEMA);run(db,rows);closeDb(db); }
static void attach(sqlite3* db,const char* file) { std::string sql=std::string("ATTACH '")+file+"' AS archive;";run(db,sql.c_str()); }
// The per-game database of one machine at the start of a new game.
static sqlite3* session(const char* gameId)
{ sqlite3* db=fresh(1024,false);run(db,SESSION_EXTRA);std::string sql=std::string("INSERT INTO GameInfo VALUES (1, '")+gameId+"');";run(db,sql.c_str());reload(db);return db; }
// Host only: the remembered wars of the leaders in this game, in a fixed order.
static std::vector<War> hostRows(sqlite3* db)
{ std::vector<War> rows;sqlite3_stmt* s=NULL;
  int rc=sqlite3_prepare_v2(db,"SELECT szGameID, iSeq, iTurn, iAggressorLeaderID, iTargetLeaderID FROM archive.ArchiveWars "
    "WHERE iAggressorLeaderID IN (3, 47) OR iTargetLeaderID IN (3, 47) ORDER BY szGameID, iSeq;",-1,&s,NULL);assert(rc==SQLITE_OK);
  while(sqlite3_step(s)==SQLITE_ROW) { War w;w.game=reinterpret_cast<const char*>(sqlite3_column_text(s,0));w.seq=sqlite3_column_int(s,1);w.turn=sqlite3_column_int(s,2);
    w.aggressor=sqlite3_column_int(s,3);w.target=sqlite3_column_int(s,4);rows.push_back(w); }
  sqlite3_finalize(s);return rows; }
// Every machine: what executing the host's rows as commands would do.
static void remember(sqlite3* db,const std::vector<War>& rows)
{ sqlite3_stmt* s=NULL;int rc=sqlite3_prepare_v2(db,"INSERT INTO main.RememberedWars VALUES (:g, :s, :t, :a, :d);",-1,&s,NULL);assert(rc==SQLITE_OK);
  for(size_t i=0;i<rows.size();i++) { sqlite3_bind_text(s,1,rows[i].game.c_str(),-1,SQLITE_TRANSIENT);sqlite3_bind_int(s,2,rows[i].seq);sqlite3_bind_int(s,3,rows[i].turn);
    sqlite3_bind_int(s,4,rows[i].aggressor);sqlite3_bind_int(s,5,rows[i].target);rc=sqlite3_step(s);assert(rc==SQLITE_DONE);sqlite3_reset(s); }
  sqlite3_finalize(s); }
// Game over: copy this game's wars into the file, once per game id.
static int harvest(sqlite3* db,int endTurn)
{ char sql[160];run(db,"BEGIN;");
  sprintf(sql,"INSERT OR IGNORE INTO archive.ArchiveGames SELECT szGameID, %d FROM main.GameInfo;",endTurn);run(db,sql);
  int const isNew=sqlite3_changes(db);
  if(isNew) run(db,"INSERT INTO archive.ArchiveWars SELECT (SELECT szGameID FROM main.GameInfo), iWarID, iTurn, iAggressorLeaderID, iTargetLeaderID FROM main.WarHistory ORDER BY iWarID;");
  run(db,"COMMIT;");return isNew; }
static void e10()
{
 makeArchive("archiveA.db","INSERT INTO ArchiveGames VALUES ('game-1', 210), ('game-2', 330);"
   "INSERT INTO ArchiveWars VALUES ('game-1', 1, 40, 47, 3), ('game-1', 2, 90, 12, 5), ('game-2', 1, 15, 3, 47), ('game-2', 2, 60, 8, 3);");
 makeArchive("archiveB.db","INSERT INTO ArchiveGames VALUES ('game-9', 99); INSERT INTO ArchiveWars VALUES ('game-9', 1, 7, 47, 3);");
 // New game. A hosts; B has a different past; C has no file at all.
 sqlite3* a=session("game-3"); sqlite3* b=session("game-3"); sqlite3* c=session("game-3");
 Bytes const start=imageOf(a);assert(imageOf(b)==start&&imageOf(c)==start);
 attach(a,"archiveA.db");attach(b,"archiveB.db");
 assert(imageOf(a)==start&&imageOf(b)==start);                         // attaching a file does not touch the per-game image
 std::vector<War> const rows=hostRows(a);assert(rows.size()==3);       // 12 against 5 does not involve leaders 3 or 47
 remember(a,rows);remember(b,rows);remember(c,rows);
 assert(imageOf(a)==imageOf(b)&&imageOf(b)==imageOf(c)&&imageOf(a)!=start);
 RESULT("E10 three databases next to different cross-game files (one has none) receive the host's "<<rows.size()<<" rows: per-game images byte-identical");
 // Play: the same wars on every machine.
 sqlite3* all[3]={a,b,c}; for(int m=0;m<3;m++) ops(all[m],0,400);
 Bytes const played=imageOf(a);assert(imageOf(b)==played&&imageOf(c)==played);
 // Loading a save while the file is attached keeps the attachment.
 { int rc=loadInto(b,played);assert(rc==SQLITE_OK&&imageOf(b)==played);assert(intOf(b,"SELECT count(*) FROM archive.ArchiveGames;")==1);
   RESULT("E10 deserialize of main while the file is attached: works, and the file stays attached"); }
 // Game over on A and B.
 int const wars=intOf(a,"SELECT count(*) FROM WarHistory;");assert(wars>0);
 assert(harvest(a,400)==1&&harvest(b,400)==1);
 assert(imageOf(a)==played&&imageOf(b)==played);                       // the copy does not touch the per-game image
 assert(intOf(a,"SELECT count(*) FROM archive.ArchiveWars WHERE szGameID = 'game-3';")==wars&&intOf(a,"SELECT count(*) FROM archive.ArchiveGames;")==3);
 assert(intOf(b,"SELECT count(*) FROM archive.ArchiveWars WHERE szGameID = 'game-3';")==wars&&intOf(b,"SELECT count(*) FROM archive.ArchiveGames;")==2);
 // The same game ends a second time (a reload before the end): nothing is added.
 ops(a,400,500);assert(harvest(a,500)==0);
 assert(intOf(a,"SELECT count(*) FROM archive.ArchiveWars WHERE szGameID = 'game-3';")==wars&&intOf(a,"SELECT iEndTurn FROM archive.ArchiveGames WHERE szGameID = 'game-3';")==400);
 Bytes const ended=imageOf(a);
 run(a,"DETACH archive;");run(b,"DETACH archive;");
 assert(imageOf(a)==ended&&imageOf(b)==played);                        // detaching does not touch it either
 closeDb(a);closeDb(b);closeDb(c);
 // The file kept the game after the per-game database is gone.
 { sqlite3* db=NULL;int rc=sqlite3_open("archiveA.db",&db);assert(rc==SQLITE_OK);assert(intOf(db,"SELECT count(*) FROM ArchiveWars WHERE szGameID = 'game-3';")==wars);closeDb(db); }
 RESULT("E10 end of game: "<<wars<<" wars copied into each file once; a second ending of the same game id adds nothing; per-game image untouched by attach, copy and detach");
}

// --- E11: where byte equality ends ----------------------------------------------
// Situations found by trying to break E1. Nothing here is pass or fail:
// each line says what the SQLite under test does, so that two versions can
// be compared. The game has to stay clear of those that differ.
static sqlite3* loadedWith(const char* before,const char* schema)
{ sqlite3* db=openDb();run(db,"PRAGMA page_size = 1024;"); if(before) run(db,before); run(db,schema);reload(db);return db; }
static int quiet(sqlite3* db,const char* sql) { return sqlite3_exec(db,sql,NULL,NULL,NULL); }
static void e11()
{
 const char* const WAR="INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) VALUES (?1, ?2, ?3);";
 // Plain versus loaded once pages have been freed: a plain database's image
 // is its page cache, a loaded one's is what was last written to the buffer.
 { sqlite3* p=fresh(1024,false); sqlite3* l=fresh(1024,true);ops(p,0,IMAGE_OPS);ops(l,0,IMAGE_OPS);
   run(p,"DELETE FROM WarHistory WHERE iTurn < 400;");run(l,"DELETE FROM WarHistory WHERE iTurn < 400;");
   FACT("plain versus loaded database right after a range delete (freed pages)",versus(finish(p),finish(l))); }
 for(int kind=0;kind<2;kind++) { sqlite3* a=fresh(1024,kind==1); sqlite3* b=fresh(1024,kind==1);ops(a,0,500);ops(b,0,500);
   run(b,"BEGIN;"); for(int i=0;i<300;i++) run(b,"INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) VALUES (1, 2, 3);"); run(b,"ROLLBACK;");
   Bytes const sa=finish(a),sb=finish(b);
   FACT((kind?"a rolled-back transaction of 300 inserts, loaded database":"a rolled-back transaction of 300 inserts, plain database"),(sa==sb?std::string("leaves no trace"):"leaves a trace: images "+versus(sa,sb))); }
 // A WITHOUT ROWID table whose only column is its key, and a reload.
 { std::string const schema=std::string(IMAGE_SCHEMA)+"CREATE TABLE MetLeaders (iLeaderID INTEGER PRIMARY KEY) WITHOUT ROWID;";Bytes img[2];
   for(int k=0;k<2;k++) { sqlite3* db=loadedWith(NULL,schema.c_str());run(db,"INSERT INTO LeaderNotes VALUES (5, 7, 9, 'met');"); if(k) reload(db);
     run(db,"INSERT INTO MetLeaders VALUES (1);");img[k]=finish(db); }
   FACT("one-column WITHOUT ROWID table, reloaded before an insert versus not",versus(img[0],img[1])); }
 // A statement kept (reset) across a load into its own connection.
 { Bytes img[2];
   for(int keep=0;keep<2;keep++) { sqlite3* db=fresh(1024,false);sqlite3_stmt* s=NULL;int rc=sqlite3_prepare_v2(db,WAR,-1,&s,NULL);assert(rc==SQLITE_OK);
     for(int i=0;i<40;i++) {
       if(i==20) { if(!keep) { sqlite3_finalize(s);s=NULL; } rc=loadInto(db,imageOf(db));assert(rc==SQLITE_OK); if(!keep) { rc=sqlite3_prepare_v2(db,WAR,-1,&s,NULL);assert(rc==SQLITE_OK); } }
       sqlite3_bind_int(s,1,i/8);sqlite3_bind_int(s,2,i%3);sqlite3_bind_int(s,3,i%2);sqlite3_step(s);sqlite3_reset(s); }
     sqlite3_finalize(s);img[keep]=finish(db); }
   FACT("statement kept across a load into a connection that was plain until then, versus prepared anew",versus(img[0],img[1])); }
 { sqlite3* x=openDb();run(x,"PRAGMA page_size = 1024; CREATE TABLE T2 (v); CREATE TABLE T1 (v);");Bytes const other=finish(x);
   sqlite3* y=openDb();run(y,"PRAGMA page_size = 1024; CREATE TABLE T1 (v); CREATE TABLE T2 (v);");
   sqlite3_stmt* s=NULL;int rc=sqlite3_prepare_v2(y,"INSERT INTO T1 VALUES (1);",-1,&s,NULL);assert(rc==SQLITE_OK);
   rc=loadInto(y,other);assert(rc==SQLITE_OK);rc=sqlite3_step(s);sqlite3_finalize(s);
   int const t1=intOf(y,"SELECT count(*) FROM T1;"),t2=intOf(y,"SELECT count(*) FROM T2;");closeDb(y);
   FACT("statement prepared before a load whose image has its table at another root page",(t1==1&&t2==0?"writes to the right table":t2==1?"writes to the WRONG table":"fails")<<" (rc="<<rc<<")"); }
 // Statements whose effect depends on what the connection has in memory.
 { sqlite3* a=fresh(1024,true); sqlite3* b=fresh(1024,true);ops(a,0,IMAGE_OPS);ops(b,0,IMAGE_OPS);reload(b);
   int const ra=quiet(a,"REINDEX;"),rb=quiet(b,"REINDEX;");Bytes const sa=finish(a),sb=finish(b);
   FACT("REINDEX as the first statement after a load, versus without a load","images "<<versus(sa,sb)<<" (rc "<<ra<<" and "<<rb<<")"); }
 { Bytes img[2];std::string rows[2];
   for(int k=0;k<2;k++) { sqlite3* db=loadedWith(NULL,"CREATE TABLE R (a INTEGER PRIMARY KEY, b INTEGER, c TEXT); CREATE TABLE A (id INTEGER PRIMARY KEY AUTOINCREMENT, x TEXT);");
     run(db,"INSERT INTO R VALUES (41, 31, 'tttt'); ANALYZE; DELETE FROM R; CREATE INDEX Rc ON R (c); ANALYZE;"); if(k) reload(db);
     run(db,"INSERT INTO R VALUES (63, 36, 'fff'); INSERT INTO R VALUES (64, 45, 'ddd'); INSERT INTO A (x) SELECT c FROM R;");
     textOf(db,"SELECT group_concat(id || '=' || x, ' ') FROM (SELECT id, x FROM A ORDER BY id);",rows[k]);img[k]=finish(db); }
   FACT("ANALYZE, then INSERT ... SELECT without ORDER BY, reloaded in between versus not",(rows[0]==rows[1]?"same rows":"DIFFERENT ROWS ("+rows[0]+" versus "+rows[1]+")")<<", images "<<versus(img[0],img[1])); }
 { Bytes img[2];char sql[96];
   for(int k=0;k<2;k++) { sqlite3* db=loadedWith(NULL,"CREATE TABLE T1 (a INTEGER PRIMARY KEY, b); CREATE INDEX T1b ON T1 (b); CREATE TABLE T2 (a INTEGER PRIMARY KEY, b); CREATE INDEX T2b ON T2 (b);");
     for(int i=1;i<40;i++) { sprintf(sql,"INSERT INTO T1 VALUES (%d, %d); INSERT INTO T2 VALUES (%d, %d);",i,i%5,i,i%7);run(db,sql); }
     run(db,"ALTER TABLE T1 ADD COLUMN c;"); if(k) { reload(db);intOf(db,"SELECT count(*) FROM sqlite_master;"); }
     run(db,"ANALYZE;");img[k]=finish(db); }
   FACT("ALTER TABLE ADD COLUMN, then ANALYZE, reloaded in between versus not","images "<<versus(img[0],img[1])); }
 // auto_vacuum = INCREMENTAL.
 { Bytes img[2];char sql[128];
   for(int k=0;k<2;k++) { sqlite3* db=loadedWith("PRAGMA auto_vacuum = 2;","CREATE TABLE R (a INTEGER PRIMARY KEY, c TEXT);");
     for(int i=1;i<=60;i++) { sprintf(sql,"INSERT INTO R VALUES (%d, replace(hex(zeroblob(20)), '00', 'row%05d-'));",i,i);run(db,sql); }
     run(db,"DELETE FROM R WHERE a BETWEEN 1 AND 20;"); if(k) reload(db);
     run(db,"PRAGMA incremental_vacuum(2);");img[k]=finish(db); }
   FACT("auto_vacuum = INCREMENTAL: delete, then incremental_vacuum, reloaded in between versus not","images "<<versus(img[0],img[1])); }
 // Settings of one connection that are not statements of the game.
 { static const char* const WHAT[]={"nothing","PRAGMA cache_size = 1;","sqlite3_db_cacheflush inside the transaction","PRAGMA locking_mode = EXCLUSIVE;","PRAGMA synchronous = OFF;","PRAGMA secure_delete = ON;","PRAGMA reverse_unordered_selects = ON;"};
   Bytes img[7];char sql[128];
   for(int k=0;k<7;k++) { sqlite3* db=loadedWith(NULL,"CREATE TABLE T (a INTEGER PRIMARY KEY, b TEXT);");
     if(k!=0&&k!=2) run(db,WHAT[k]);
     for(int i=1;i<=300;i++) { sprintf(sql,"INSERT INTO T VALUES (%d, replace(hex(zeroblob(50)), '00', 'row%05d-'));",i,i);run(db,sql); }
     run(db,"BEGIN; DELETE FROM T WHERE a % 2 = 0;"); if(k==2) sqlite3_db_cacheflush(db);
     run(db,"DELETE FROM T WHERE a > 20; COMMIT;");img[k]=finish(db); }
   for(int k=1;k<7;k++) FACT("one-sided setting: "<<WHAT[k],"images "<<versus(img[0],img[k])); }
 { Bytes img[2];std::string after;
   for(int k=0;k<2;k++) { sqlite3* db=loadedWith(NULL,"CREATE TABLE T (a INTEGER PRIMARY KEY, b TEXT);");run(db,"PRAGMA secure_delete = ON; INSERT INTO T VALUES (1, 'secret-secret-secret');");
     if(k) { int rc=loadInto(db,imageOf(db));assert(rc==SQLITE_OK);textOf(db,"PRAGMA secure_delete;",after); }
     run(db,"DELETE FROM T;");img[k]=finish(db); }
   FACT("PRAGMA secure_delete = ON across a load into the same connection","afterwards it reads "<<after<<"; images "<<versus(img[0],img[1])); }
 // Values that do not come from the statement or its parameters.
 { Bytes img[2];
   for(int k=0;k<2;k++) { sqlite3* db=loadedWith(NULL,"CREATE TABLE T (a INTEGER PRIMARY KEY, b); CREATE TABLE U (a INTEGER PRIMARY KEY, t);");run(db,"INSERT INTO T (b) VALUES ('war');");
     if(k) reload(db);
     run(db,"INSERT INTO U (t) VALUES (last_insert_rowid());");img[k]=finish(db); }
   FACT("last_insert_rowid() in a statement, reloaded before it versus not","images "<<versus(img[0],img[1])); }
 { Bytes img[2];
   for(int k=0;k<2;k++) { sqlite3* db=loadedWith(NULL,"CREATE TABLE T (a INTEGER PRIMARY KEY, b);");run(db,"INSERT INTO T (a, b) VALUES (9223372036854775807, 'last'); INSERT INTO T (b) VALUES ('next');");img[k]=finish(db); }
   FACT("INSERT without a rowid after the largest rowid is taken, two runs","images "<<versus(img[0],img[1])); }
}

// --- E12: commands of newer SQLite that the design could use ----------------------
// Each on the kind of database the game would hold (loaded from the start),
// and where it writes, with a save and load in the middle versus none.
#if SQLITE_VERSION_NUMBER >= 3044000
// A tally per ordered pair of leaders. STRICT: a value of the wrong type is
// an error. iPair is computed by SQLite and names the pair in either order.
static const char* const RIVALRY=
 "CREATE TABLE Rivalry (iLeaderA INTEGER NOT NULL, iLeaderB INTEGER NOT NULL, iWars INTEGER NOT NULL, iLastTurn INTEGER NOT NULL,"
 " iPair INTEGER GENERATED ALWAYS AS (min(iLeaderA, iLeaderB) * 1000 + max(iLeaderA, iLeaderB)) VIRTUAL,"
 " PRIMARY KEY (iLeaderA, iLeaderB)) STRICT, WITHOUT ROWID;"
 "CREATE INDEX RivalryPair ON Rivalry (iPair);";
static int stepInts(sqlite3* db,const char* sql,int a,int b,int c,sqlite3_int64* out=NULL)
{ sqlite3_stmt* s=NULL;int rc=sqlite3_prepare_v2(db,sql,-1,&s,NULL);assert(rc==SQLITE_OK);
  sqlite3_bind_int(s,1,a);sqlite3_bind_int(s,2,b);sqlite3_bind_int(s,3,c);
  rc=sqlite3_step(s); if(rc==SQLITE_ROW) { if(out) *out=sqlite3_column_int64(s,0); rc=sqlite3_step(s); }
  sqlite3_finalize(s);return rc; }
static const int RIVALRY_WARS=1200;
// 1200 wars among 12 leaders, each recorded with RETURNING and tallied with
// an UPSERT. byHand receives the tally as plain C++ counted it.
static sqlite3* rivalryRun(int reloadAt,std::string& ids,std::map<int,std::map<int,int> >& byHand)
{ std::string const schema=std::string(IMAGE_SCHEMA)+RIVALRY; sqlite3* db=loadedWith(NULL,schema.c_str());std::ostringstream o;byHand.clear();
  for(int i=0;i<RIVALRY_WARS;i++) { unsigned const x=image_mix(static_cast<unsigned>(i));int const a=static_cast<int>((x>>8)%12u),b=static_cast<int>((x>>12)%12u);
    if(i==reloadAt) reload(db);
    sqlite3_int64 id=-1;
    int rc=stepInts(db,"INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) VALUES (?1, ?2, ?3) RETURNING iWarID;",i/4,a,b,&id);assert(rc==SQLITE_DONE);o<<id<<",";
    rc=stepInts(db,"INSERT INTO Rivalry (iLeaderA, iLeaderB, iWars, iLastTurn) VALUES (?2, ?3, 1, ?1)"
      " ON CONFLICT (iLeaderA, iLeaderB) DO UPDATE SET iWars = iWars + 1, iLastTurn = excluded.iLastTurn;",i/4,a,b);assert(rc==SQLITE_DONE);
    byHand[a][b]++; }
  ids=o.str();return db; }
static Bytes fileBytes(const char* name)
{ std::ifstream f(name,std::ios::binary);std::ostringstream o;o<<f.rdbuf();return o.str(); }
static std::vector<std::string> g_functions;
static int noteFunctions(void* deny,int op,const char*,const char* name,const char*,const char*)
{ if(op!=SQLITE_FUNCTION) return SQLITE_OK;
  g_functions.push_back(name?name:"");
  return deny!=NULL&&name!=NULL&&(!std::strcmp(name,"random")||!std::strcmp(name,"last_insert_rowid"))?SQLITE_DENY:SQLITE_OK; }
static void e12()
{
 // UPSERT, RETURNING, STRICT, a generated column and WITHOUT ROWID together.
 std::string ids[2],s,t;std::map<int,std::map<int,int> > byHand;
 sqlite3* db=rivalryRun(-1,ids[0],byHand); sqlite3* other=rivalryRun(RIVALRY_WARS/2,ids[1],byHand);
 Bytes const image=imageOf(db);assert(image==imageOf(other)&&ids[0]==ids[1]);closeDb(other);
 assert(intOf(db,"SELECT sum(iWars) FROM Rivalry;")==RIVALRY_WARS);
 assert(intOf(db,"SELECT count(*) FROM Rivalry AS r WHERE iWars != (SELECT count(*) FROM WarHistory AS w WHERE w.iAggressorLeaderID = r.iLeaderA AND w.iTargetLeaderID = r.iLeaderB);")==0);
 assert(intOf(db,"SELECT sum(iWars) FROM Rivalry WHERE iPair = 3007;")==byHand[3][7]+byHand[7][3]&&byHand[3][7]>0&&byHand[7][3]>0);
 RESULT("E12 UPSERT tally, RETURNING for the new row id, STRICT table with a generated column and WITHOUT ROWID: 1200 wars give the same ids and a byte-identical image with a save and load after 600; tallies equal a count of the rows");
 // What the leaders remember, asked with a window function, and by hand.
 { std::ostringstream want;
   for(std::map<int,std::map<int,int> >::const_iterator a=byHand.begin();a!=byHand.end();++a) { int best=-1,n=0;
     for(std::map<int,int>::const_iterator b=a->second.begin();b!=a->second.end();++b) if(b->second>n) { n=b->second;best=b->first; }
     want<<(a==byHand.begin()?"":" ")<<a->first<<">"<<best<<"x"<<n; }
   bool ok=textOf(db,"SELECT group_concat(a || '>' || b || 'x' || n, ' ' ORDER BY a) FROM (SELECT iAggressorLeaderID AS a, iTargetLeaderID AS b, count(*) AS n,"
     " row_number() OVER (PARTITION BY iAggressorLeaderID ORDER BY count(*) DESC, iTargetLeaderID) AS r FROM WarHistory GROUP BY 1, 2) WHERE r = 1;",s);
   assert(ok&&s==want.str()&&imageOf(db)==image);
   ok=textOf(db,"SELECT json_group_array(json_object('rival', iLeaderB, 'wars', iWars) ORDER BY iWars DESC, iLeaderB) FROM Rivalry WHERE iLeaderA = 3;",s);
   assert(ok&&s.compare(0,10,"[{\"rival\":")==0&&imageOf(db)==image);
   std::string const q="SELECT json_array_length('"+s+"') || ' ' || (SELECT count(*) FROM Rivalry WHERE iLeaderA = 3);";ok=textOf(db,q.c_str(),t);assert(ok&&t=="12 12");
   RESULT("E12 'whom did each leader attack most' with row_number() OVER and ORDER BY inside group_concat: equals the count made in C++; a leader's rivals as one JSON text: 12 entries; neither query changes the image"); }
 // STRICT: a text where a number belongs.
 { const char* const bad="INSERT INTO Rivalry (iLeaderA, iLeaderB, iWars, iLastTurn) VALUES ('Aqasha', 2, 1, 5);";
   int const rc=quiet(db,bad),ext=sqlite3_extended_errcode(db);assert(rc==SQLITE_CONSTRAINT&&imageOf(db)==image);
   sqlite3* lax=loadedWith(NULL,"CREATE TABLE Rivalry (iLeaderA INTEGER NOT NULL, iLeaderB INTEGER NOT NULL, iWars INTEGER NOT NULL, iLastTurn INTEGER NOT NULL);");
   int const rcLax=quiet(lax,bad);bool ok=textOf(lax,"SELECT typeof(iLeaderA) FROM Rivalry;",s);assert(ok);closeDb(lax);
   FACT("a text value for an INTEGER column","STRICT table: refused (rc="<<rc<<", extended "<<ext<<"), image unchanged in every byte; ordinary table: rc="<<rcLax<<", stored as "<<s); }
 // The game's database written out as a file, for looking at it with other tools.
 { std::remove("export.sqlite");int rc=quiet(db,"VACUUM INTO 'export.sqlite';");assert(rc==SQLITE_OK&&imageOf(db)==image);
   Bytes const file=fileBytes("export.sqlite");int const rcAgain=quiet(db,"VACUUM INTO 'export.sqlite';");
   sqlite3* f=NULL;rc=sqlite3_open("export.sqlite",&f);assert(rc==SQLITE_OK);
   bool ok=textOf(f,"PRAGMA integrity_check;",s)&&s=="ok"&&textOf(f,"SELECT count(*) || ' ' || sum(iWarID) FROM WarHistory;",s)&&textOf(db,"SELECT count(*) || ' ' || sum(iWarID) FROM WarHistory;",t);assert(ok&&s==t);closeDb(f);
   run(db,"VACUUM;");Bytes const compact=imageOf(db);
   std::remove("export.sqlite");rc=quiet(db,"VACUUM INTO 'export.sqlite';");assert(rc==SQLITE_OK);Bytes const fileAfter=fileBytes("export.sqlite");std::remove("export.sqlite");
   FACT("VACUUM INTO a file from the game's database","image unchanged; file of "<<file.size()<<" bytes passes integrity_check with the same rows; a second VACUUM INTO the same name: rc="<<rcAgain
     <<"; file versus the image after a VACUUM: "<<versus(fileAfter,compact)); }
 closeDb(db);
 // A cap on how large the loaded database may grow.
 { db=loadedWith(NULL,"CREATE TABLE T (a INTEGER PRIMARY KEY, b TEXT);");sqlite3_int64 was=-1,limit=256*1024,now=-1;
   int rc=sqlite3_file_control(db,"main",SQLITE_FCNTL_SIZE_LIMIT,&was);assert(rc==SQLITE_OK);
   rc=sqlite3_file_control(db,"main",SQLITE_FCNTL_SIZE_LIMIT,&limit);assert(rc==SQLITE_OK&&limit==256*1024);
   int n=0,rcFull=SQLITE_OK; for(;n<100000;n++) if((rcFull=quiet(db,"INSERT INTO T (b) VALUES (hex(zeroblob(200)));"))!=SQLITE_OK) break;
   Bytes const full=imageOf(db);bool ok=textOf(db,"PRAGMA integrity_check;",s);
   assert(rcFull==SQLITE_FULL&&full.size()<=256*1024&&ok&&s=="ok"&&intOf(db,"SELECT count(*) FROM T;")==n);
   int const rcDelete=quiet(db,"DELETE FROM T WHERE a % 2 = 0;"),rcInsert=quiet(db,"INSERT INTO T (b) VALUES ('after');");
   rc=loadInto(db,imageOf(db));assert(rc==SQLITE_OK);rc=sqlite3_file_control(db,"main",SQLITE_FCNTL_SIZE_LIMIT,&now);assert(rc==SQLITE_OK);closeDb(db);
   sqlite3* plain=openDb();run(plain,"CREATE TABLE T (a INTEGER PRIMARY KEY, b TEXT);");sqlite3_int64 p=64*1024;int const rcPlain=sqlite3_file_control(plain,"main",SQLITE_FCNTL_SIZE_LIMIT,&p);
   run(plain,"PRAGMA max_page_count = 64;");int m=0,rcPages=SQLITE_OK; for(;m<100000;m++) if((rcPages=quiet(plain,"INSERT INTO T (b) VALUES (hex(zeroblob(200)));"))!=SQLITE_OK) break;
   closeDb(plain);
   FACT("SQLITE_FCNTL_SIZE_LIMIT on a loaded database","default "<<was<<" bytes; set to 262144: insert "<<n+1<<" fails with rc="<<rcFull<<" (SQLITE_FULL), image "<<full.size()
     <<" bytes and intact; DELETE afterwards rc="<<rcDelete<<", small INSERT rc="<<rcInsert<<"; after a load into the same connection the limit reads "<<now);
   FACT("limits on a plain :memory: database","SQLITE_FCNTL_SIZE_LIMIT rc="<<rcPlain<<" (12 is SQLITE_NOTFOUND); PRAGMA max_page_count = 64: insert "<<m+1<<" fails with rc="<<rcPages); }
 // DEFENSIVE: the schema table cannot be edited by a statement.
 { const char* const edit="PRAGMA writable_schema = ON; UPDATE sqlite_schema SET sql = replace(sql, 'NOT NULL', '') WHERE name = 'WarHistory';";
   sqlite3* open=fresh(1024,true);int const rcOpen=quiet(open,edit);closeDb(open);
   db=fresh(1024,true);int on=-1;int rc=sqlite3_db_config(db,SQLITE_DBCONFIG_DEFENSIVE,1,&on);assert(rc==SQLITE_OK&&on==1);
   int const rcDefended=quiet(db,edit);assert(rcDefended!=SQLITE_OK);
   ops(db,0,400);rc=loadInto(db,imageOf(db));assert(rc==SQLITE_OK);on=-1;rc=sqlite3_db_config(db,SQLITE_DBCONFIG_DEFENSIVE,-1,&on);assert(rc==SQLITE_OK);
   ops(db,400,IMAGE_OPS);Bytes const defended=finish(db);
   FACT("SQLITE_DBCONFIG_DEFENSIVE","editing sqlite_schema: rc="<<rcOpen<<" without it, rc="<<rcDefended<<" with it; after a load into the same connection it reads "<<on
     <<"; workload image with it on versus off: "<<versus(defended,build(1024,true,0))); }
 // sqlite3_txn_state: what the manager can ask before a load.
 { db=fresh(1024,true);int st[4];st[0]=sqlite3_txn_state(db,"main");run(db,"BEGIN; SELECT count(*) FROM WarHistory;");st[1]=sqlite3_txn_state(db,"main");
   run(db,"INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) VALUES (1, 2, 3);");st[2]=sqlite3_txn_state(db,"main");run(db,"COMMIT;");st[3]=sqlite3_txn_state(db,"main");closeDb(db);
   assert(st[0]==SQLITE_TXN_NONE&&st[1]==SQLITE_TXN_READ&&st[2]==SQLITE_TXN_WRITE&&st[3]==SQLITE_TXN_NONE);
   RESULT("E12 sqlite3_txn_state: NONE when idle, READ after a SELECT inside BEGIN, WRITE after an INSERT, NONE after COMMIT"); }
 // The authorizer is told every function a statement calls, when it is prepared.
 { db=fresh(1024,true);const char* const sql="INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) VALUES (abs(random()) % 10, last_insert_rowid(), unixepoch());";
   sqlite3_stmt* st=NULL;g_functions.clear();sqlite3_set_authorizer(db,noteFunctions,NULL);int rc=sqlite3_prepare_v2(db,sql,-1,&st,NULL);sqlite3_finalize(st);assert(rc==SQLITE_OK);
   std::sort(g_functions.begin(),g_functions.end());std::string names; for(size_t i=0;i<g_functions.size();i++) names+=(i?", ":"")+g_functions[i];
   assert(names=="abs, last_insert_rowid, random, unixepoch");
   st=NULL;sqlite3_set_authorizer(db,noteFunctions,&g_functions);int const rcDenied=sqlite3_prepare_v2(db,sql,-1,&st,NULL);std::string const why=sqlite3_errmsg(db);sqlite3_finalize(st);
   assert(rcDenied!=SQLITE_OK&&st==NULL&&why.find("not authorized")!=std::string::npos);
   sqlite3_set_authorizer(db,NULL,NULL);closeDb(db);
   std::cout<<"RESULT E12 authorizer: preparing a statement reports abs, last_insert_rowid, random and unixepoch; refusing two of them makes the prepare fail (rc="<<rcDenied<<", \""<<why<<"\")\n"; }
 // A schema upgrade applied to a loaded save: the same steps, the same bytes.
 { const char* const upgrade="ALTER TABLE WarHistory ADD COLUMN iPeaceTurn INTEGER; ALTER TABLE LeaderNotes RENAME COLUMN szNote TO szText;"
     " ALTER TABLE WarHistory DROP COLUMN iTargetLeaderID; CREATE TABLE Grudges (iLeaderID INTEGER PRIMARY KEY, iWeight INTEGER NOT NULL) STRICT;"
     " INSERT INTO Grudges SELECT iAggressorLeaderID, count(*) FROM WarHistory GROUP BY 1; PRAGMA user_version = 2;";
   Bytes img[2];
   for(int k=0;k<2;k++) { db=fresh(1024,true);ops(db,0,800); if(k) reload(db);
     run(db,upgrade); if(k) reload(db);
     for(int i=0;i<50;i++) { int rc=stepInts(db,"INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iPeaceTurn) VALUES (?1, ?2, ?3);",i,i%12,i+9);assert(rc==SQLITE_DONE); }
     assert(intOf(db,"PRAGMA user_version;")==2);img[k]=finish(db); }
   assert(img[0]==img[1]);
   RESULT("E12 schema upgrade (ADD COLUMN, RENAME COLUMN, DROP COLUMN, a new STRICT table filled from old rows, user_version 2), then 50 rows: byte-identical with a load before and after the upgrade, and with none"); }
}
#else
static void e12() { FACT("E12 (UPSERT, RETURNING, STRICT, window functions, VACUUM INTO, size limit)","not run: needs SQLite 3.44 or newer"); }
#endif

// --- probes: calls that might not come back ------------------------------------------
static bool prepares(sqlite3* db,const char* sql)
{ sqlite3_stmt* s=NULL;bool const ok=sqlite3_prepare_v2(db,sql,-1,&s,NULL)==SQLITE_OK;sqlite3_finalize(s);return ok; }
static int probe(const std::string& which)
{
 if(which=="plain-deserialize") {                                       // the simplest possible use
  sqlite3* db=fresh(1024,false);ops(db,0,50);reload(db);ops(db,50,100);closeDb(db);
 } else if(which=="bulk") {                                               // deep trees: many rows, deletes, VACUUM, a reload
  sqlite3* db=fresh(1024,false,false,tenTables().c_str());fill(db,20000);run(db,"DELETE FROM T0 WHERE a % 3 = 0;");run(db,"VACUUM;");reload(db);fill(db,5000);closeDb(db);
 } else if(which=="features") {
  sqlite3* db=openDb();run(db,"CREATE TABLE t (a INTEGER PRIMARY KEY, b);");
  std::cout<<"PROBE UPSERT="<<yn(prepares(db,"INSERT INTO t VALUES (1, 2) ON CONFLICT (a) DO UPDATE SET b = excluded.b;"))
    <<"; window functions="<<yn(prepares(db,"SELECT row_number() OVER (ORDER BY a) FROM t;"))
    <<"; VACUUM INTO="<<yn(prepares(db,"VACUUM INTO 'unused.db';"))
    <<"; generated columns="<<yn(prepares(db,"CREATE TABLE g (a INTEGER, b INTEGER GENERATED ALWAYS AS (a * 2));"))
    <<"; RETURNING="<<yn(prepares(db,"INSERT INTO t VALUES (2, 3) RETURNING a;"))
    <<"; STRICT tables="<<yn(prepares(db,"CREATE TABLE s (a INTEGER) STRICT;"))
    <<"; JSON="<<yn(prepares(db,"SELECT json('[1]');"))<<"; JSONB="<<yn(prepares(db,"SELECT jsonb('[1]');"))
    <<"; unixepoch()="<<yn(prepares(db,"SELECT unixepoch();"))<<"; math functions="<<yn(prepares(db,"SELECT sqrt(4);"))
    <<"; ORDER BY inside an aggregate="<<yn(prepares(db,"SELECT group_concat(b, ',' ORDER BY a) FROM t;"))
    <<"; UPDATE FROM="<<yn(prepares(db,"UPDATE t SET b = u.b FROM (SELECT 1 AS a, 2 AS b) AS u WHERE t.a = u.a;"))
    <<"; ALTER TABLE DROP COLUMN="<<yn(prepares(db,"ALTER TABLE t DROP COLUMN b;"))
    <<"; FULL JOIN="<<yn(prepares(db,"SELECT * FROM t AS x FULL JOIN t AS y ON x.a = y.b;"))
    <<"; ->> operator="<<yn(prepares(db,"SELECT '{\"a\":1}' ->> 'a';"))
    <<"; IS DISTINCT FROM="<<yn(prepares(db,"SELECT a IS DISTINCT FROM b FROM t;"))
    <<"; generate_series="<<yn(prepares(db,"SELECT value FROM generate_series(1, 3);"))
    <<"; FTS5="<<yn(quiet(db,"CREATE VIRTUAL TABLE f USING fts5(a);")==SQLITE_OK)
    <<"; R-Tree="<<yn(quiet(db,"CREATE VIRTUAL TABLE r USING rtree(id, x0, x1);")==SQLITE_OK)
    <<"; dbstat="<<yn(prepares(db,"SELECT * FROM dbstat;"))
    <<"; PRAGMA trusted_schema="<<yn(quiet(db,"PRAGMA trusted_schema = OFF;")==SQLITE_OK&&intOf(db,"SELECT count(*) FROM pragma_pragma_list WHERE name = 'trusted_schema';")==1)
#ifdef SQLITE_DBCONFIG_DEFENSIVE
    <<"; SQLITE_DBCONFIG_DEFENSIVE=yes"
#else
    <<"; SQLITE_DBCONFIG_DEFENSIVE=no"
#endif
#ifdef SQLITE_DBCONFIG_TRUSTED_SCHEMA
    <<"; SQLITE_DBCONFIG_TRUSTED_SCHEMA=yes"
#else
    <<"; SQLITE_DBCONFIG_TRUSTED_SCHEMA=no"
#endif
#ifdef SQLITE_TXN_NONE
    <<"; sqlite3_txn_state=yes"
#else
    <<"; sqlite3_txn_state=no"
#endif
#ifdef SQLITE_CONFIG_MEMDB_MAXSIZE
    <<"; SQLITE_CONFIG_MEMDB_MAXSIZE=yes"
#else
    <<"; SQLITE_CONFIG_MEMDB_MAXSIZE=no"
#endif
    <<std::endl;closeDb(db);
 } else if(which=="statement-in-mid-step") {
  Bytes const image=build(1024,true,0);
  sqlite3* db=fresh(1024,true);ops(db,0,400);sqlite3_stmt* s=NULL;
  int rc=sqlite3_prepare_v2(db,"SELECT iWarID FROM WarHistory ORDER BY iWarID;",-1,&s,NULL);assert(rc==SQLITE_OK);rc=sqlite3_step(s);assert(rc==SQLITE_ROW);
  int const rcLoad=loadInto(db,image);std::cout<<"PROBE deserialize rc="<<rcLoad<<std::endl;
  rc=sqlite3_step(s);std::cout<<"PROBE next step of that statement rc="<<rc<<std::endl;sqlite3_finalize(s);sqlite3_close(db);
 } else if(which=="open-write-transaction"||which=="open-read-transaction") {
  Bytes const image=build(1024,true,0);
  sqlite3* db=fresh(1024,true);ops(db,0,400);
  run(db,which=="open-write-transaction"?"BEGIN; INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) VALUES (1, 2, 3);":"BEGIN; SELECT count(*) FROM WarHistory;");
  int const rcLoad=loadInto(db,image);std::cout<<"PROBE deserialize rc="<<rcLoad<<std::endl;
  int const rc=sqlite3_exec(db,"COMMIT;",NULL,NULL,NULL);std::string s;bool const ok=textOf(db,"PRAGMA integrity_check;",s);
  std::cout<<"PROBE COMMIT afterwards rc="<<rc<<", integrity_check="<<(ok?s:std::string("error"))<<std::endl;sqlite3_close(db);
 } else if(which=="manager-statement-cache") {
  // The same game twice: statement cache cleared before the load, and kept.
  Bytes img[2];int failed=0,rcLoad=0;
  for(int keep=0;keep<2;keep++) { newGame();commands(0,100);Bytes const save=imageOf(raw());commands(100,200);
    if(!keep) DB.clearStatementPool();
    rcLoad=loadInto(raw(),save); for(int i=100;i<200;i++) failed+=!commandFor(i).execute();
    img[keep]=imageOf(raw());DB.uninit(); }
  std::cout<<"PROBE deserialize rc="<<rcLoad<<std::endl;
  std::cout<<"PROBE 100 commands afterwards: failed="<<failed<<"; images with the cache kept versus cleared "<<versus(img[0],img[1])<<std::endl;
 } else return 2;
 std::cout<<"PROBE finished"<<std::endl;return 0;
}

int main(int argc,char** argv)
{
 std::string const mode=argc>1?argv[1]:"";bool const sanitized=std::getenv("EXPERIMENT_SANITIZED")!=NULL;
 if(mode=="probe"&&argc>2&&std::string(argv[2])=="plain-deserialize") return probe(argv[2]);   // before anything else touches a deserialize
 if(mode.empty()) FACT("SQLite version",sqlite3_libversion()<<" ("<<sqlite3_sourceid()<<")");
 findOutWhoFrees(mode.empty());
 if(mode=="probe") return probe(argc>2?argv[2]:"");
 if(mode=="fuzz") return fuzz(static_cast<unsigned>(std::atoi(argv[2])),std::atoi(argv[3]));
 e1();e3();e4(sanitized);e5();e6();e7();e8();e9(sanitized);e10();e11();e12();
 assert(g_iFailedAsserts==0);
 std::cout<<"SQLite serialization experiments passed; runtime "<<sqlite3_libversion()<<"\n";
 return 0;
}
'''
SOURCE=os.environ.get('SQLITE_TEST_SOURCE')
def need(ok, message):
 """Ends the run as failed. Not an assert statement: python -O must not switch it off."""
 if not ok: sys.exit('FAILED: '+str(message))
def cflags():
 """The defines that the Windows makefile gives to every SQLite source."""
 text=(DLL/'BuildSQLite/Makefile.sqlite').read_text().split('!IF',1)[0]
 defines=[]
 for line in re.findall(r'^SQLITE_CFLAGS = (.*)$',text,re.M):
  defines+=['-D'+m for m in re.findall(r'/D(\w+(?:=\w+)?)',line) if m not in ('WIN32','_WINDOWS')]
 need('-DSQLITE_THREADSAFE=0' in defines,'unexpected SQLITE_CFLAGS: %r'%defines)
 return list(dict.fromkeys(defines))
def units():
 """(name, text) of the SQLite C sources, and the directory of sqlite3.h."""
 if SOURCE:   # another version, as an amalgamation
  return [('sqlite3',(pathlib.Path(SOURCE)/'sqlite3.c').read_text(errors='surrogateescape'))],pathlib.Path(SOURCE)
 manifest=(DLL/'BuildSQLite/Makefile.sqlite').read_text()
 sources=list(dict.fromkeys(re.findall(r'\$\(SQLITE_OBJ_DIR\)\\([a-zA-Z0-9_]+)\.obj',manifest.split('sqlite_dll:',1)[0])))
 need(len(sources)>=80,'only %d SQLite sources found in the makefile'%len(sources))
 return [(n,(DLL/'sqlite'/(n+'.c')).read_text(errors='surrogateescape')) for n in sources],DLL/'sqlite'
# sqlite3_deserialize of SQLite before 3.26.0 passes the literal "x" where
# sqlite3PagerOpen expects a second NUL (attach.c; upstream check-in
# 91a21f4d08 of 2018-11-13 made it "x\0"). An instrumented build stops at
# that read on every load, so the instrumented experiments then use a copy
# with that one change. Not needed for the bundled 3.55.0.
OVERREAD=('sqlite3BtreeOpen(pVfs, "x", db','sqlite3BtreeOpen(pVfs, "x\\0", db')
def library(d, name, extra, corrected=False):
 """Static library of the SQLite sources, compiled with the makefile's defines plus extra."""
 flags=['-std=c89','-w','-O1']+cflags()+extra
 cache=os.environ.get('SQLITE_TEST_OBJECT_DIR');objects=[];sources,include=units()
 # The cache key covers the headers too, so that a changed header is not missed.
 heads=hashlib.sha256(b''.join(p.read_bytes() for p in sorted(include.glob('*.h')))).hexdigest()
 if cache: pathlib.Path(cache).mkdir(parents=True,exist_ok=True)
 for n,text in sources:
  if corrected: text=text.replace(*OVERREAD)
  key=hashlib.sha256((' '.join(flags)+'\0'+heads+'\0'+text).encode('utf-8','surrogateescape')).hexdigest()[:24]
  obj=pathlib.Path(cache)/(n+'-'+key+'.o') if cache else d/(name+'-'+n+'.o')
  if not obj.exists():
   src=d/(name+'-'+n+'.c');src.write_text(text,errors='surrogateescape')
   subprocess.run(['gcc']+flags+['-I',str(include),'-c',str(src),'-o',str(obj)],check=True)
  objects.append(str(obj))
 lib=d/('lib'+name+'.a');subprocess.run(['ar','rcs',str(lib)]+objects,check=True);return str(lib)
def child(cmd, cwd, env):
 r=subprocess.run(cmd,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,universal_newlines=True,errors='replace')
 return r.returncode,r.stdout,r.stderr
def died(rc, err):
 """How a child process ended, in a few words."""
 report=re.search(r'ERROR: \w+: ([\w-]+)',err);where=re.findall(r'#\d+ \S+ in (\w+)',err)
 if report: return 'AddressSanitizer: %s in %s'%(report.group(1),where[0] if where else '?')
 return 'killed by signal %d'%-rc if rc<0 else 'exit %d'%rc
facts=[]
def fact(key, value): facts.append('FACT %s: %s'%(key,value))
with tempfile.TemporaryDirectory(prefix='advciv-sqlser-') as td:
 d=pathlib.Path(td);include=units()[1]
 # The Civ stubs of the net message test, so that there is one copy of them.
 stub=re.search(r"^STUB=r'''(.*?)^'''",(ROOT/'tests/test_sqlite_net_command.py').read_text(),re.S|re.M)
 game=re.search(r"^GAME_H=r'''(.*?)^'''",(ROOT/'tests/test_sqlite_net_command.py').read_text(),re.S|re.M)
 need(stub and 'class FDataStreamBase' in stub.group(1) and 'class CvString' in stub.group(1),'the Civ stubs of tests/test_sqlite_net_command.py were not found')
 need(game and 'class CvGame' in game.group(1) and 'struct TestInitCore' in stub.group(1),'the CvGame and CvInitCore stubs of tests/test_sqlite_net_command.py were not found')
 names=['SQLiteConnection','SQLiteStatement','SQLiteTransaction','CvDatabaseManager','CvSQLCommand']
 for n in names:
  for ext in ['h','cpp']: shutil.copy(DLL/(n+'.'+ext),d)
 for n in ['CvDatabaseFwd.h','CvDatabaseSchema.h','CvGameDatabaseSchema.h','CvArchiveDatabaseSchema.h','SQLiteValue.h','CvSQLStructs.h','CvSeedData.h','BuildSQLite/check35x.c','BuildSQLite/check-image.h','BuildSQLite/check-file.h']: shutil.copy(DLL/n,d)
 (d/'sqlite').mkdir();shutil.copy(include/'sqlite3.h',d/'sqlite')
 manager=d/'CvDatabaseManager.cpp';s=manager.read_text();s=s[:s.index('static CvString toUTF8(CvWString const& szWide)')]+'''extern CvString testDatabasePath; CvString CvDatabaseManager::getLocationForFile(CvString& szFailure, bool) { szFailure = (testDatabasePath.empty() ? "test: no path" : ""); return testDatabasePath; }\n''';manager.write_text(s)
 (d/'CvGameCoreDLL.h').write_text(stub.group(1));(d/'CvGame.h').write_text(game.group(1));(d/'experiments.cpp').write_text(TEST)
 # The image experiment alone, for a SQLite version that check35x.c does not accept.
 (d/'images.c').write_text('#include "check-image.h"\nint main(void) { printf("SQLite runtime %s\\n", sqlite3_libversion()); image_experiment(); puts("SQLite images PASS"); return 0; }\n')
 env=dict(os.environ);env['ASAN_OPTIONS']='detect_leaks=1:abort_on_error=0';env['UBSAN_OPTIONS']='print_stacktrace=0:halt_on_error=1'
 if SANITIZE: env['EXPERIMENT_SANITIZED']='1'
 # SQLite itself gets AddressSanitizer only; its own code under UBSan is step 4.
 san=['-g','-fsanitize=address,undefined','-fno-omit-frame-pointer'] if SANITIZE else []
 libsan=['-g','-fsanitize=address','-fno-omit-frame-pointer'] if SANITIZE else []
 recorded=int(re.search(r'#define IMAGE_HOST_VERSION (\d+)',(d/'check-image.h').read_text()).group(1))
 actual=int(re.search(r'#define SQLITE_VERSION_NUMBER\s+(\d+)',(include/'sqlite3.h').read_text(errors='replace')).group(1))
 # XANA: 12-16-2026 (Claude) The experiments compile the DLL's manager, which needs STRICT and sqlite3_txn_state.
 need(actual>=3037000,'SQLite %d is older than 3.37, which the manager needs; run the test of commit 4f66aa1 for older versions'%actual)
 def build(lib):
  # XANA: 12-21-2026 (Claude) -pedantic-errors (was -pedantic): what C89 does not have ends this build, as it ends the
  # build of MSVC 7.1 with /TC. GCC only said so until then: a declaration after a statement compiled here.
  subprocess.run(['gcc','-std=c89','-pedantic-errors','-Wall','-Wextra','-Wno-long-long','-O1']+cflags()+san+['-I',str(d/'sqlite'),str(d/('images.c' if SOURCE else 'check35x.c')),lib,'-lm','-ldl','-o',str(d/'check35x')],check=True)
  subprocess.run(['g++','-std=c++03','-pedantic-errors','-Wall','-Wextra','-Wno-unknown-pragmas','-Wno-long-long','-Wno-unused-function','-O1','-g','-DSQL_EXAMPLE_COMMANDS']+cflags()+san+['-I',str(d),'-I',str(d/'sqlite')]+[str(d/(n+'.cpp')) for n in names]+[str(d/'experiments.cpp'),lib,'-ldl','-lpthread','-o',str(d/'experiments')],check=True)
 lib=os.environ.get('SQLITE_TEST_LIBRARY') if not SANITIZE and not SOURCE else None
 if not lib: lib=library(d,'sqlite3',libsan)
 build(lib)
 # 0. Does a plain deserialize survive an instrumented build of this SQLite?
 if SANITIZE:
  rc,out,err=child([str(d/'experiments'),'probe','plain-deserialize'],d,env)
  if rc!=0 and 'sqlite3PagerOpen' in err and any(OVERREAD[0] in text for n,text in units()[0]):
   fact('read past the literal "x" in every sqlite3_deserialize (fixed upstream in 3.26.0)','present, '+died(rc,err))
   lib=library(d,'sqlite3corrected',libsan,True);build(lib)
   print('NOTE the instrumented experiments below use a copy of the sources with that one literal corrected')
  else:
   need(rc==0 or SOURCE,'a plain deserialize does not survive an instrumented build: '+died(rc,err))
   fact('read past the literal "x" in every sqlite3_deserialize (fixed upstream in 3.26.0)','absent' if rc==0 else 'a plain deserialize fails differently: '+died(rc,err))
 # 1. The C client of the Windows build, here under GCC.
 rc,out,err=child([str(d/'check35x')],d,env);sys.stdout.write(out)
 need(rc==0 and re.search(r'^SQLite (static check PASS|images PASS)',out,re.M),'the C client failed: '+err[-2000:])
 # XANA: 12-20-2026 (Claude) The file section of the C client (check-file.h).
 # On the Windows builders its lines are findings; here, under GCC and the
 # Linux file layer, every one of them has to be the expected one.
 # XANA: 12-21-2026 The archive file (Claude) Since that day the C client
 # checks each of its lines itself, on the Windows builders as here. This
 # list still expects every line, so that a line which is missing, new or
 # different is noticed on the host. "more" are the lines that are new since
 # Buildkite #46, in the order in which they are printed, then the three old
 # ones that the list below did not have.
 need('SQLite revival check: v3 migration, same-turn loss, one credit' in out,'the schema 4 revival check did not run')
 files=dict(re.findall(r'^file ([^:\n]+): (.*)$',out,re.M))
 more=[('an empty file','rc=0 writable=1, a file that was never made: writable=0 '),('switch triggers and views off','rc=0 triggers=0 views=0 '),
   ('rows changed','rc=0 game=1 wars=2, a copy of no row=0 '),('autocommit around the transaction','rc=0 before=1 inside=0 after=1 '),
   ('the file layer about the file','rc=0 exists=1, a file that was never made: exists=0 '),
   ('the lowest key that another table lacks','rc=0 above -1: 10, above 0: 9 '), # XANA: 12-21-2026 (Claude) a read of the game's connection: NOT IN with a subquery
   ('a row in a range that no later row follows','rc=0 in the range: 16, a turn late: 5, followed: 5 '), # XANA: 12-21-2026 (Claude) another: NOT EXISTS that names the outer row, BETWEEN
   ('first bytes before any statement','rc=0 bytes=12288 magic=yes write/read version=1/1 encoding=1 application_id=1097089910'),
   ('the rows of the LEFT JOIN','rc=0 5 to NULL, 87 to 120 '),('the wait for that answer','rc=0 busy_timeout=200, half of it or more=1 '),
   ('three more tables','rc=0 foreign_keys=1 '),('a UNIQUE column','rc=0 changes=1, the same value again: rc=19 extended=2067 '),
   ('ON CONFLICT DO NOTHING','rc=0 changes=0 rows=1 '),('ON CONFLICT DO UPDATE','rc=0 changes=1 rows=1 rows with the first name=0 '),
   ('a foreign key of two columns','rc=0 a row that breaks it: rc=19 extended=787 '),
   ('a deferred foreign key','rc=0 for a row that breaks it, commit: rc=19 extended=787 autocommit=0 '),
   ('commit once the parent row is there','rc=0 autocommit=1 rows=4 '),('a table WITHOUT ROWID','rc=1 for its rowid, and rc=0 in a table that has one '),
   ('text of 2, 3 and 4 bytes a character','rc=0 bytes=10 characters=4 same bytes=1 '),('second connection adds a trigger and a view','rc=0'),
   ('a row where triggers are off','rc=0 notes=0 '),('a view where views are off','rc=1 known=1 refused as prohibited=1 '),
   ('the same where both are on','rc=0 notes=1 rows in the view=4 '),
   # XANA: 12-21-2026 (Claude) The shape of the game's command for a first contact, where foreign keys are on (file_contact)
   ('two STRICT tables, one with a key of two columns','rc=0 a pair with a holder who is not there: rc=19 extended=787 '),
   ('a row from a SELECT over a join, ON CONFLICT DO NOTHING','rc=0 steps=101 101 101 101 101 19 19 101 rows=1 0 0 0 0 1 kept out by=275 275'),
   ('the pairs in the table','rc=0 2 pairs: 0-2 turn 5 flag 0, 0-3 turn 7 flag 1, autocommit=1 '),
   ('open without CREATE what is not there','rc=14 exists=0 writable=0 afterwards '),
   ('read while the first connection writes','rc=0 wars=4 before its commit, 5 after '),('a write under query_only','rc=8 query_only=1 wars=5 '),
   ('sums by group','rc=0 temp_store=2 rows=3 integers=1, 0: 2 -15 5, 1: 1 25 87, 2: 1 8 5 '),
   ('the file in the end','rc=0 integrity ok, foreign keys "(no row)" '),
   # XANA: 12-21-2026 The archive file (Claude) What the write to the archive and the record hash do (file_record)
   ('a number beyond 32 bits','rc=0 type=1 halves=256 435, 4294967293 4294967291 '),('the bytes of a text','rc=0 bytes=10 0 16 '),
   ('the record hash of three texts','rc=0 cbf29ce484222325 af63dc4c8601ec8c 85944171f73967e8 '),
   ('the columns of a table','rc=0 columns=4: szGameID TEXT 1 1, iWarID INTEGER 1 2, iTurn INTEGER 0 0, iEndTurn INTEGER 0 0'),
   ('the highest key of several tables','rc=0 4 '),('the difference of two counts','rc=0 -1 -2 '),('CASE with EXISTS','rc=0 11 0 '),
   ('a copy with CASE','rc=0 rows=2: 10 5 NULL, 11 87 NULL '),('an UPDATE from a subquery of the image','rc=0 rows=1, the end of war 11=120 '),
   ('rows up to a bound number','rc=0 rows=3 last=2, without the bound: rows=7 last=11 '),
   # XANA: 12-23-2026 The seed and the debug copy (Claude) What the reader of the archive and the debug copy do (file_seed)
   ('a file opened for reading only','rc=0 readonly=1 wars=7, a write: rc=8, wars=7 '),('for reading only what is not there','rc=14 exists=0 afterwards '),
   ('a value beyond the limit on lengths','rc=18 limit=1000, its length=5000, removed again: rc=0, and the limit was 1000000 or more=1 '),
   ('a statement stopped after a count of steps','rc=9 calls=50, without the count: rows=100000 '),('schemas that are not trusted','rc=0 trusted_schema=0 '),
   ('a cell judged by its type and its bytes','rc=0 integer text null real blob, 10 bytes in 4 characters '),
   ('the vote of a game, rounded and limited','rc=0 3 -3 0 0 1 -42 50 -50 0 '),
   ('a strict table without rowid','rc=0 a text for a number: rc=19, rows=3: 11:7 12:-5 21:30 '),   # XANA: 12-23-2026 The reader of the seed (Claude)
   ('an image copied into a file that exists','rc=101 finish=0, rows of the file\'s own table before=2, tables of that name after=0, rows of the image=3 page_size=1024 integrity ok '),
   ('the copy is deleted','rc=0 exists=0 '),
   ('layer','rc=0 "unix", a name beyond ASCII in a folder of '),('clock','rc=0 '),('section finished','every line was checked')]
 # XANA: 12-21-2026 The archive file (Claude)
 lines=[('before','rc=0 exists=0 '),('image','rc=0 bytes=5120'),('open','rc=0 readonly=0 exists=0 '), # XANA: 12-21-2026 The archive file (Claude): the list has a name; 5120, was 4096
   ('first bytes of the new file','rc=0 bytes=0 magic=no '),('attach a memory database','rc=0'),('deserialize into the attached schema','rc=0'),
   ('begin immediate','rc=0'),('create the tables','rc=0'),('copy the rows','rc=0 journal exists=1 '),('commit','rc=0 journal exists=0 '),
   ('second connection','rc=0'),('read back','rc=0 1 game, 2 wars, integrity ok, foreign keys "(no row)", journal delete, UTF-8 '),
   ('first bytes of the file','rc=0 bytes=12288 magic=yes write/read version=1/1 encoding=1 application_id=1097089910'),
   ('first connection takes the write lock','rc=0'),('second connection asks for it','rc=5 '),
   # XANA: 12-21-2026 (Claude) The first bytes read through the second connection's handle while the first holds a lock (three lines)
   ("first bytes under the other's write lock",'rc=0 bytes=12288 magic=yes write/read version=1/1 encoding=1 application_id=1097089910'),
   ('first connection takes the file exclusively','rc=0'),
   ("first bytes under the other's exclusive lock",'rc=0 bytes=12288 magic=yes write/read version=1/1 encoding=1 application_id=1097089910'),
   ('first connection lets go','rc=0'),
   ('second connection asks again','rc=0'),('close the second connection','rc=0'),('close the first connection','rc=0'),
   ('delete','rc=0 exists=0 journal exists=0 ')]+more # XANA: 12-21-2026 The archive file (Claude): +more
 for what,expect in lines: # XANA: 12-21-2026 The archive file (Claude)
  need(files.get(what,'').startswith(expect),'the file section of the C client, "%s": %r'%(what,files.get(what)))
 # XANA: 12-21-2026 The archive file (Claude) No other line, and none twice; what the wait took and the system's number vary.
 printed=re.findall(r'^file ([^:\n]+): ',out,re.M)
 need(sorted(printed)==sorted(what for what,expect in lines),'the file section of the C client printed other lines than the %d expected: %r'%(len(lines),printed))
 need(re.search(r' half of it or more=1 \(expected 200, 1\), \d+ ms$',files['the wait for that answer']),'the wait of the file section: %r'%files['the wait for that answer'])
 need(re.search(r'\), system errno=\d+$',files['open without CREATE what is not there']),'the system\'s number in the file section: %r'%files['open without CREATE what is not there'])
 # XANA: 12-21-2026 The archive file (Claude)
 need(re.match(r'rc=0 \d{4}-\d\d-\d\d \d\d:\d\d:\d\d \(19 characters',files.get('clock','')),'the clock line of the file section: %r'%files.get('clock'))
 need('file section finished' in out and not list(d.glob('check35x-*')),'the file section did not finish, or left its file behind')
 need(not re.search(r'(?i)\b(error|warning|failed)\b',''.join(l for l in out.splitlines(True) if l.startswith('file '))),'a word in the file section that MSBuild reads as a diagnostic')
 # XANA: 12-21-2026 The archive file (Claude)
 # A check that does not hold. A copy of the file section expects the wrong
 # answer at a moment when the first connection is inside a transaction with
 # its journal on disk and the second one is open. The program has to name
 # the check and the line printed before it, end with 1 and without the PASS
 # line, and leave no file behind. (Compiled like the C client in build.)
 bad=d/'broken';bad.mkdir();turned='SQLITE_CONSTRAINT_FOREIGNKEY && state == 0);';text=(d/'check-file.h').read_text()
 need(text.count(turned)==1,'the check to turn around was not found once in check-file.h')
 (bad/'check-file.h').write_text(text.replace(turned,turned.replace('== 0','== 1')))
 for n in ['check35x.c','check-image.h']: shutil.copy(d/n,bad)
 subprocess.run(['gcc','-std=c89','-pedantic-errors','-Wall','-Wextra','-Wno-long-long','-O1']+cflags()+san+['-I',str(d/'sqlite'),str(bad/'check35x.c'),lib,'-lm','-ldl','-o',str(bad/'check35x')],check=True)
 rc,told,err=child([str(bad/'check35x')],bad,env)
 need(rc==1 and 'PASS' not in told and 'file section finished' not in told,'a file check that does not hold did not end the C client as it should: rc=%d\n%s'%(rc,err[-2000:]))
 need(re.search(r'^SQLite check failed at line \d+ of check-file\.h: .* state == 1\n  after the line: file a deferred foreign key: rc=0 .* autocommit=0 ',err,re.M),'a file check that does not hold was not named: '+err[-2000:])
 need(re.search(r'^SQLite check failed at line \d+: file_experiment\(',err,re.M),'the C client\'s own check of the file section said nothing: '+err[-2000:])
 need('file close the first connection: rc=0\nfile delete: rc=0 exists=0 journal exists=0 ' in told and not list(bad.glob('check35x-*')),'after a file check that does not hold, a file was left behind:\n'+told[-600:])
 # The section stops at that check: after its line come the two closes and
 # the delete, no other line, and no second check is named. An instrumented
 # copy also ends with 1 when a sanitizer reports, so none may have reported.
 need(re.findall(r'^file ([^:\n]+): ',told,re.M)[-4:]==['a deferred foreign key','close the second connection','close the first connection','delete'] and err.count(' of check-file.h: ')==1 and not re.search(r'Sanitizer|runtime error',err),'after a file check that does not hold, the file section went on:\n'+told[-600:]+err[-2000:])
 # Two more copies, for the two ways out that the copy above does not take:
 # it left a function that file_experiment calls. A check of file_experiment
 # itself leaves through "finish:" (here inside its first transaction, the
 # journal on disk and the image attached), and a step after "finish:" has a
 # check that goes on (FILE_ALSO; closing and deleting never fail on this
 # machine, and a file that Windows keeps would show there and nowhere else).
 def turn(name,old,new):
  """Runs a copy of the C client with one check of the file section changed: (exit code, stdout, stderr, files left)."""
  need(text.count(old)==1,'the check to turn around was not found once in check-file.h: '+old)
  copy=d/name;copy.mkdir();(copy/'check-file.h').write_text(text.replace(old,new))
  for n in ['check35x.c','check-image.h']: shutil.copy(d/n,copy)
  subprocess.run(['gcc','-std=c89','-pedantic-errors','-Wall','-Wextra','-Wno-long-long','-O1']+cflags()+san+['-I',str(d/'sqlite'),str(copy/'check35x.c'),lib,'-lm','-ldl','-o',str(copy/'check35x')],check=True)
  return child([str(copy/'check35x')],copy,env)+(list(copy.glob('check35x-*')),)
 for name,old,new,check,line,after in [('broken2','changes[1] == 2 && changes[2] == 0);','changes[1] == 2 && changes[2] == 1);',r'changes\[2\] == 1','rows changed: rc=0 game=1 wars=2, a copy of no row=0 ',['rows changed','close the second connection','close the first connection','delete']),
   ('broken3','file_say("close the second connection", rc, "");\n    FILE_ALSO(rc == SQLITE_OK);','file_say("close the second connection", rc, "");\n    FILE_ALSO(rc != SQLITE_OK);','rc != SQLITE_OK','close the second connection: rc=0',['the copy is deleted','close the second connection','close the first connection','delete']),   # XANA: 12-21-2026 (Claude) the last line before the closes is file_record's (XANA: 12-23-2026 (Claude) file_seed's since that day)
   # XANA: 12-21-2026 (Claude) A third way out: through "finish:" while the first connection holds the file exclusively
   # (the last of the three lines that read the first bytes under a lock). The closes let go of the lock, and the file goes.
   ('broken4','file_say("first bytes under the other\'s exclusive lock", rc, said);\n            FILE_CHECK(rc == SQLITE_OK && strcmp(said, FILE_HEAD) == 0);',
    'file_say("first bytes under the other\'s exclusive lock", rc, said);\n            FILE_CHECK(rc != SQLITE_OK && strcmp(said, FILE_HEAD) == 0);',r'rc != SQLITE_OK && strcmp\(said, FILE_HEAD\) == 0',
    "first bytes under the other's exclusive lock: rc=0 bytes=12288 magic=yes ",["first bytes under the other's exclusive lock",'close the second connection','close the first connection','delete'])]:
  rc,told,err,left=turn(name,old,new)
  need(rc==1 and 'PASS' not in told and 'file section finished' not in told and re.search(r'^SQLite check failed at line \d+: file_experiment\(',err,re.M),'%s: a file check that does not hold did not end the C client as it should: rc=%d\n%s'%(name,rc,err[-2000:]))
  need(err.count(' of check-file.h: ')==1 and not re.search(r'Sanitizer|runtime error',err) and re.search(r'^SQLite check failed at line \d+ of check-file\.h: (.* )?'+check+r'\n  after the line: file '+re.escape(line),err,re.M),'%s: a file check that does not hold was not named: %s'%(name,err[-2000:]))
  need(re.findall(r'^file ([^:\n]+): ',told,re.M)[-4:]==after and 'file close the first connection: rc=0\nfile delete: rc=0 exists=0 journal exists=0 ' in told and not left,'%s: after a file check that does not hold, the file section went on or left a file behind:\n%s'%(name,told[-600:]))
 # What only the text of check-file.h can show here: on the Windows builders
 # its checks decide alone, nothing compares the lines there.
 # Between a line and the next one stands a check, and it names the result
 # code and every value that the line printed. Left out on purpose ("unchecked"):
 # the folder's length and the system's number, which are printed and not
 # checked; the result code of "open", which the "if" around that line has
 # tested; "bytes", which "same" decides.
 unchecked={'layer':['folder'],'open':['rc'],'open without CREATE what is not there':['number'],'text of 2, 3 and 4 bytes a character':['bytes']}
 says=[m.start() for m in re.finditer(r'^ +file_say\(',text,re.M)];literal=r'"(?:[^"\\]|\\.)*"';seen=set()
 for at,end in zip(says,says[1:]+[len(text)]):
  call=re.match(r' +file_say\("([^"]*)", ([^,]+), ',text[at:end]);need(call,'a call of file_say in check-file.h that this test cannot read: '+text[at:at+80])
  what,code=call.groups();seen.add(what)
  check=re.search(r'\b(FILE_CHECK|FILE_ALSO|file_failed)\((.*?)\);',text[at:end],re.S)
  need(check,'the file section prints the line "%s" and does not check it'%what)
  made=re.search(r'sprintf\(said, ((?:'+literal+r'|[^;"])*)\);\s*$',text[:at])
  shown=set(re.findall(r'[A-Za-z_]\w*(?:\[\d+\](?!\[))?',re.sub(literal,'',made.group(1)))) if made and 'strcmp(said,' not in check.group(2) else set()
  if code=='rc': shown.add('rc')
  missing=[n for n in sorted(shown-set(['int']+unchecked.get(what,[]))) if check.group(1)!='file_failed' and not re.search(r'(?<!\w)'+re.escape(n)+r'(?!\w)',check.group(2))]
  need(not missing,'the check after the line "%s" of the file section does not name %s'%(what,', '.join(missing)))
 need(set(what for what,expect in lines)-seen==set(['section finished']),'lines of the file section that file_say does not print in check-file.h: %r'%sorted(set(what for what,expect in lines)-seen))
 # The layer of the Windows builders has to stay among the names that the
 # section takes: this run shows "unix" only.
 need('strcmp(vfs->zName, "win32") == 0 || strcmp(vfs->zName, "unix") == 0' in text,'the file section does not take the layers "win32" and "unix", and no other')
 # The first bytes are read before any statement of the second connection,
 # as the archive will read them.
 opening=text[text.index('sqlite3_open_v2(path, &b, '):text.index('file_say("first bytes before any statement"')]
 need('file_header(b, said)' in opening and not re.search(r'sqlite3_exec|sqlite3_prepare|file_text|file_number',opening),'the file section reads the first bytes after a statement of the second connection')
 # XANA: 12-21-2026 (Claude) The first bytes are also read while the first connection holds a lock, as the archive
 # reads them beside a program that is writing: once under its write lock, once when it has the file exclusively,
 # through the second connection's handle, and before the first connection lets go. Between its attempt at the
 # lock and the second of these reads the second connection runs nothing that takes a lock (the busy timeout it is
 # asked for is a number of the connection, not of the file): if it held one, the first could not have the file.
 locked=text[text.index('file_say("second connection asks for it"'):text.index('file_say("first connection lets go"')]
 order=[locked.find(t) for t in ["file_say(\"first bytes under the other's write lock\", rc, said);",'rc = sqlite3_exec(a, "ROLLBACK; BEGIN EXCLUSIVE;", 0, 0, 0);',
  'file_say("first connection takes the file exclusively", rc, "");',"file_say(\"first bytes under the other's exclusive lock\", rc, said);"]]
 need(locked.count('rc = file_header(b, said);')==2 and locked.count('FILE_CHECK(rc == SQLITE_OK && strcmp(said, FILE_HEAD) == 0);')==2
  and -1<order[0]<order[1]<order[2]<order[3] and locked.rstrip().endswith('rc = sqlite3_exec(a, "ROLLBACK;", 0, 0, 0);'),
  'the file section does not read the first bytes under the first connection\'s write lock and under its exclusive lock')
 need(re.findall(r'\b(?:sqlite3_exec|sqlite3_prepare\w*|file_text|file_number)\((\w+), ("(?:[^"\\]|\\.)*")',locked)==[('b','"ROLLBACK;"'),('b','"PRAGMA busy_timeout;"'),('a','"ROLLBACK; BEGIN EXCLUSIVE;"'),('a','"ROLLBACK;"')],
  'the file section runs other statements between the second connection\'s attempt at the lock and the first connection letting go: %r'%re.findall(r'\b(?:sqlite3_exec|sqlite3_prepare\w*|file_text|file_number)\((\w+), ("(?:[^"\\]|\\.)*")',locked))
 # In the end both connections are closed, whatever came before, and only
 # then a file is deleted: Windows keeps a file that is still open.
 closing=text[text.rindex('\nfinish:'):]
 need(-1<closing.find('\n    rc = sqlite3_close(b);\n')<closing.find('\n    rc = sqlite3_close(a);\n')<closing.find('xDelete('),'the file section does not close both connections, whatever came before, ahead of deleting a file')
 # XANA: 12-21-2026 The archive file (Claude)
 images=dict((m.group(1),(m.group(2),m.group(3),m.group(4),m.group(5))) for m in re.finditer(r'^image (\S+)\s+size=(\d+) all=(\w+) body=(\w+) (\S+)$',out,re.M))
 need(len(images)==8,'expected 8 image lines:\n'+out)
 need(images['utf8-1024-loaded'][:3]==images['utf8-1024-loaded-resumed'][:3] and images['utf16-4096-loaded'][:3]==images['utf16-4096-loaded-resumed'][:3],'a reloaded image differs from the one that was never reloaded:\n'+out)
 if actual==recorded:
  need(all(v[3]=='SAME-AS-HOST' for v in images.values()),'the host values in check-image.h are out of date:\n'+out)
  print('RESULT E2 (host half) check35x under GCC: 8 images equal to the recorded values; loaded and loaded-resumed agree in every byte')
 else: print('RESULT E2 (host half) SQLite %d, while check-image.h holds values for %d: loaded and loaded-resumed agree in every byte'%(actual,recorded))
 # 2. The experiments.
 rc,out,err=child([str(d/'experiments')],d,env)
 sys.stdout.write(''.join(l+'\n' for l in out.splitlines() if not l.startswith('FACT ')));facts+=[l for l in out.splitlines() if l.startswith('FACT ')]
 need(rc==0 and 'experiments passed' in out,'the experiments failed: '+err[-4000:])
 # 3. Probes and damaged images, each in a process of its own. For the bundled
 #    SQLite, a probe that should finish and a damaged-image run that dies fail
 #    the run; "statement-in-mid-step" is expected to die and is only reported.
 for which,key in [('statement-in-mid-step','deserialize while a statement is in mid-step'),('open-write-transaction','deserialize inside an open write transaction'),
   ('open-read-transaction','deserialize inside an open read transaction'),('manager-statement-cache','deserialize with reset statements in the manager\'s cache'),('features','features')]:
  rc,out,err=child([str(d/'experiments'),'probe',which],d,env)
  finished=rc==0 and 'PROBE finished' in out
  need(finished or which=='statement-in-mid-step' or SOURCE,'probe %s did not finish: %s'%(which,died(rc,err)))
  lines=[l[6:] for l in out.splitlines() if l.startswith('PROBE ') and l!='PROBE finished']
  if which=='features': fact('features',lines[0] if lines else died(rc,err));continue
  accepted=re.match(r'deserialize rc=(\d+)',lines[0]) if lines else None
  verdict=('not reached' if not accepted else 'refused with rc=%s'%accepted.group(1) if accepted.group(1)!='0' else 'accepted'+(''.join('; '+l for l in lines[1:])))
  if not finished: verdict+='; then the process died: '+died(rc,err)
  fact(key,verdict)
 crashed=0;total=0
 for seed in [1,2,3]:
  rc,out,err=child([str(d/'experiments'),'fuzz',str(seed),str(FUZZ)],d,env)
  for line in out.splitlines():
   if line.startswith('FUZZ '): print('RESULT E7 damaged images, '+line[5:]);total+=int(re.search(r'distinct damaged images=(\d+)',line).group(1))
  if rc!=0:
   crashed+=1;last=re.findall(r'^mutant (\d+ \([^)]*\))$',err,re.M)
   print('RESULT E7 damaged images, seed=%d: the process died at image %s: %s'%(seed,last[-1] if last else '?',died(rc,err)))
 fact('damaged images (%s build)'%('instrumented' if SANITIZE else 'plain'),'%d distinct ones tried in the runs that finished; %d of 3 runs died'%(total,crashed))
 need(crashed==0 or SOURCE,'%d damaged-image run(s) died'%crashed)
 # 4. Is SQLite's own code clean under UBSan in ordinary use (20,000 rows, deletes, VACUUM, a reload)?
 if SANITIZE:
  ub=library(d,'sqlite3ubsan',['-g','-fsanitize=undefined'],True)
  subprocess.run(['g++','-std=c++03','-w','-g','-DSQL_EXAMPLE_COMMANDS']+cflags()+['-fsanitize=undefined','-I',str(d)]+[str(d/(n+'.cpp')) for n in names]+[str(d/'experiments.cpp'),ub,'-ldl','-lpthread','-o',str(d/'experimentsubsan')],check=True)
  quiet=dict(env);quiet['UBSAN_OPTIONS']='print_stacktrace=0:halt_on_error=0'
  rc,out,err=child([str(d/'experimentsubsan'),'probe','bulk'],d,quiet)
  places=sorted(set(re.sub(r'^.*?sqlite3ubsan-([\w.]+\.c:\d+):\d+: runtime error: (.*)$',r'\1 (\2)',l)[:120] for l in err.splitlines() if 'runtime error' in l and 'sqlite3ubsan-' in l))
  fact('SQLite\'s own code under UBSan, ordinary use','clean' if not places and rc==0 and 'PROBE finished' in out else '%d place(s): %s'%(len(places),'; '.join(places[:2])) if places else died(rc,err))
 print('\n'.join(facts))
 print('SQLite serialization experiments finished'+(' (sanitized)' if SANITIZE else ''))
