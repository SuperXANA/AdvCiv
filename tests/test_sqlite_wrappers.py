#!/usr/bin/env python3
"""C++03 regression tests of production SQLite wrappers with minimal Civ stubs.
Builds the bundled 3.55.0 engine by default; SQLITE_TEST_LIBRARY can override
the link library. This is not a Civ4 DLL/in-game test. The generated
manager replaces only its Windows path-discovery function with a test path.

XANA: 12-16-2026 (Claude) The manager now creates its database in memory from
the schema in CvGameDatabaseSchema.h. The tests of the schema file, of its
bootstrap installer and of the authorizer that guarded it went with that code.
"""
import os, pathlib, shutil, subprocess, tempfile, re
ROOT=pathlib.Path(__file__).resolve().parents[1]
STUB=r'''
#ifndef TEST_CIV_H
#define TEST_CIV_H
#include <string>
#include <map>
#include <vector>
#include <sstream>
#include <fstream>
#include <algorithm>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <cstdarg>
#include <climits>
#include <cmath>
#include <limits>
namespace boost { class noncopyable { protected: noncopyable() {} ~noncopyable() {} private: noncopyable(const noncopyable&); noncopyable& operator=(const noncopyable&); }; }
namespace stdext { template<class K,class V> class hash_map : public std::map<K,V> {}; }
class CvString : public std::string { public:
 CvString() {} CvString(const char* x):std::string(x ? x : "") {} CvString(const std::string& x):std::string(x) {}
 const char* GetCString() const { return c_str(); } int GetLength()const{return size();}
 static CvString format(const char* x,...) { char b[2048];va_list a;va_start(a,x);vsnprintf(b,sizeof(b),x,a);va_end(a);return b; }
};
// Match the production scaled API: integral ratio constructors, explicit
// floating conversion, and 1/2048 precision. A double ratio stub hid truncation.
class scaled { int i; public:
 enum { MIN=INT_MIN/2048, MAX=INT_MAX/2048 };
 scaled():i(0){} scaled(int n):i(n*2048){} scaled(unsigned n):i(n*2048){}
 scaled(int n,int den):i(n*2048/den){} scaled(unsigned n,unsigned den):i(n*2048/den){}
 static scaled fromDouble(double d) { scaled r;r.i=static_cast<int>(std::floor(d*2048+0.5));return r; }
 double getDouble()const{return i/2048.0;}
};
// XANA: 12-16-2026 Per-game database in the savegame (Claude)
#include <cassert>
#define FAssert(expr) assert(expr)
#define FAssertMsg(expr,msg) assert(expr)
#define FErrorMsg(msg) assert(!msg)
typedef unsigned char byte;
inline unsigned long GetCurrentThreadId() { return 1; }
// XANA: 12-23-2026 (Claude) The archive's write asks the clock (CvDatabaseManager.cpp)
struct FILETIME { unsigned long dwLowDateTime; unsigned long dwHighDateTime; };
inline void GetSystemTimeAsFileTime(FILETIME* pTime) { pTime->dwLowDateTime=0; pTime->dwHighDateTime=0; }
// XANA: 12-18-2026 (Claude) What CvDatabaseManager::logEvent hands to the debugger
inline std::vector<std::string>& debugOutput() { static std::vector<std::string> kLines; return kLines; }
inline void OutputDebugStringA(const char* szText) { debugOutput().push_back(szText); }
// The stream functions that CvDatabaseManager::saveImage and loadImage use
class FDataStreamBase { std::string m_s; size_t m_pos; public:
 FDataStreamBase():m_pos(0) {}
 void Write(int v) { m_s.append(reinterpret_cast<const char*>(&v),sizeof(v)); }
 void Write(unsigned int v) { m_s.append(reinterpret_cast<const char*>(&v),sizeof(v)); }
 void Write(int n,const byte* p) { m_s.append(reinterpret_cast<const char*>(p),static_cast<size_t>(n)); }
 void Read(int n,byte* p) { for(int i=0;i<n;i++) { assert(m_pos<m_s.size());p[i]=static_cast<byte>(m_s[m_pos++]); } }
 void Read(int* v) { Read(static_cast<int>(sizeof(int)),reinterpret_cast<byte*>(v)); }
 void Read(unsigned int* v) { Read(static_cast<int>(sizeof(int)),reinterpret_cast<byte*>(v)); }
};
// The game type that the manager asks for, and the log that it writes
enum GameType { GAME_NONE=-1, GAME_SP_NEW, GAME_SP_SCENARIO, GAME_SP_LOAD, GAME_MP_NEW, GAME_MP_SCENARIO, GAME_MP_LOAD,
 GAME_HOTSEAT_NEW, GAME_HOTSEAT_SCENARIO, GAME_HOTSEAT_LOAD, GAME_PBEM_NEW, GAME_PBEM_SCENARIO, GAME_PBEM_LOAD, GAME_REPLAY, NUM_GAMETYPES };
struct TestInitCore { GameType m_eType; bool m_bPitboss; TestInitCore():m_eType(GAME_SP_NEW),m_bPitboss(false) {} GameType getType()const{return m_eType;} bool getPitboss()const{return m_bPitboss;} };
struct TestDLL { std::vector<std::string> m_log;
 void logMsg(const char* file,const char* line,bool=false,bool=true) { m_log.push_back(std::string(file)+": "+line); } };
extern TestDLL* gDLL;
// XANA: 12-16-2026 Per-game database in the savegame (Claude)
class CvDatabaseManager; extern CvDatabaseManager g_database;
#define DB g_database
#define SAFE_DELETE(x) do { delete (x); (x)=NULL; } while(0)
#define PROFILE_FUNC() ((void)0)
#include "CvDatabaseSchema.h"
struct TestMod { CvString getFullPath()const{return ".";} };
struct TestGlobals { TestMod getModName()const{return TestMod();} TestInitCore& getInitCore()const; }; extern TestGlobals GC;
#endif
'''
TEST=r'''
#include "CvGameCoreDLL.h"
#define private public
#include "CvDatabaseManager.h"
#include "SQLiteConnection.h"
#include "SQLiteStatement.h"
#include "SQLiteTransaction.h"
#include "SQLiteValue.h"
#include "CvDatabaseQuery.h"
#undef private
#include "CvDatabaseFwd.h"
#include <cassert>
#include <iostream>
CvDatabaseManager g_database; TestGlobals GC; CvString testDatabasePath(":memory:");
static TestInitCore g_initCore; TestInitCore& TestGlobals::getInitCore()const { return g_initCore; }
static TestDLL g_dll; TestDLL* gDLL=&g_dll;
static int countRows() { SQLiteStatement s("count","SELECT count(*) AS n FROM t"); assert(s.exec());return s.getInt("n"); }
int main() {
 // XANA: 12-16-2026 Per-game database in the savegame (Claude)
 // A new game gets a database in memory with the schema that is compiled in.
 assert(SQL_SCHEMA_VERSION==8);   // XANA: 01-02-2027 (Claude) 8 since the agreements (7 until then)
 assert(DB.init());assert(DB.isValid());assert(DB.init());
 { SQLiteStatement s("version","PRAGMA user_version");assert(s.exec());assert(s.getInt(0)==SQL_SCHEMA_VERSION); }
 { SQLiteStatement s("page","PRAGMA page_size");assert(s.exec());assert(s.getInt(0)==1024); }
 { SQLiteStatement s("encoding","PRAGMA encoding");assert(s.exec());assert(s.getText(0)=="UTF-8"); }
 { SQLiteStatement s("keys","PRAGMA foreign_keys");assert(s.exec());assert(s.getInt(0)==1); }
 { SQLiteStatement s("objects","SELECT group_concat(name, ',') FROM (SELECT name FROM sqlite_schema ORDER BY name)");
   // The same tables as schema 6 (version 7 added three nullable columns), and
   // XANA: 01-02-2027 (Claude) the four tables and two indexes of version 8.
   assert(s.exec());assert(s.getText(0)=="Agreement,AgreementCoverage,AgreementEnd,AgreementHistory,AgreementIdentity,AgreementPair,"
     "Contact,Elimination,Game,GameEnd,GameOption,GameSettings,GameVictory,LastCityLoss,Participant,ParticipantControl,ParticipantEnd,"
     "ParticipantName,ParticipantPersonality,ParticipantSlot,SchemaUpgrade,SeedEnding,SeedInfo,SeedLabel,SeedLeader,SeedLeaderKey,SeedPair,SeedVictory,War,WarEvaluation,sqlite_autoindex_Contact_1"); }
 // It is of the kind that sqlite3_deserialize produces: one buffer, handed out
 // without a copy. The buffer passes for a file of whole pages.
 { sqlite3_int64 n=0;unsigned char* image=sqlite3_serialize(DB.m_sqlite->m_database,"main",&n,SQLITE_SERIALIZE_NOCOPY);
   assert(image!=NULL);assert(n>=3*1024&&n%1024==0);assert(std::memcmp(image,"SQLite format 3",16)==0);
   // Schema 7 grew by one page compared with schema 6, to 40 pages;
   // XANA: 01-02-2027 (Claude) version 8 by 7: one each for its four tables, two indexes and the longer list of them all.
   assert(n==47*1024); }
 // The size limit is in place (a negative value only asks for it).
 { sqlite3_int64 limit=-1;assert(sqlite3_file_control(DB.m_sqlite->m_database,"main",SQLITE_FCNTL_SIZE_LIMIT,&limit)==SQLITE_OK);
   assert(limit==16*1024*1024); }
 // STRICT tables: a text is not accepted for an INTEGER column; one game row only.
 assert(!DB.exec("INSERT INTO Game VALUES (1, '0123456789abcdef', 'mod', 'zero')"));
 assert(!DB.exec("INSERT INTO Game VALUES (1, '0123456789abcde', 'mod', 0)"));                 // the ID has 16 digits
 assert(!DB.exec("INSERT INTO Game VALUES (1, '0123456789abcdef', '', 0)"));
 assert(DB.exec("INSERT INTO Game VALUES (1, '0123456789abcdef', 'mod', 0)"));
 assert(!DB.exec("INSERT INTO Game VALUES (2, 'fedcba9876543210', 'mod', 0)"));
 assert(!DB.exec("INSERT INTO Participant VALUES (0, 0, 'LEADER_A', 'CIVILIZATION_A', 2, NULL, 0, 0)"));   // bHumanAtJoin is 0 or 1
 assert(!DB.exec("INSERT INTO Participant VALUES (0, -1, 'LEADER_A', 'CIVILIZATION_A', 1, NULL, 0, 0)"));  // no such slot
 assert(!DB.exec("INSERT INTO Participant VALUES (0, 0, 'LEADER_A', 'CIVILIZATION_A', 1, 7, 1, 0)"));      // no such parent
 assert(DB.exec("INSERT INTO Participant VALUES (0, 0, 'LEADER_A', 'CIVILIZATION_A', 1, NULL, 0, 0)"));
 assert(DB.exec("INSERT INTO Participant VALUES (1, 3, 'LEADER_B', 'CIVILIZATION_B', 0, 0, 1, 40)"));
 // The next game starts empty.
 assert(DB.reset());assert(DB.isValid());
 { SQLiteStatement s("rows","SELECT (SELECT count(*) FROM Game) + (SELECT count(*) FROM Participant)");assert(s.exec());assert(s.getInt(0)==0); }
 // A database in the three single-player game types and, XANA: 01-02-2027
 // (Claude) since that day, in the three network types: not in the opening
 // menu, a hotseat or PBEM game, or a replay.
 for(int type=GAME_NONE;type<NUM_GAMETYPES;type++)
 { g_initCore.m_eType=static_cast<GameType>(type);
   bool const yes=(type==GAME_SP_NEW||type==GAME_SP_SCENARIO||type==GAME_SP_LOAD||type==GAME_MP_NEW||type==GAME_MP_SCENARIO||type==GAME_MP_LOAD);
   assert(DB.reset()==yes);assert(DB.isValid()==yes);assert((DB.m_sqlite!=NULL)==yes);assert(DB.init()==yes);
   { SQLiteStatement s("mode","SELECT 1");assert(s.isPrepared()==yes); }
   // The history of past games goes by the type alone; a Pitboss game (a mode, and no type of its own) has no database
   assert(CvDatabaseManager::isLoopMemoryMode()==yes&&CvDatabaseManager::isGameModeSupported()==yes);
   g_initCore.m_bPitboss=true;assert(!DB.isValid()&&!DB.exec("SELECT 1")&&!CvDatabaseManager::isGameModeSupported()&&CvDatabaseManager::isLoopMemoryMode()==yes);
   g_initCore.m_bPitboss=false;assert(DB.isValid()==yes); }
 // A game that turns out to be of another kind (the EXE says so only after
 // a savegame has been read): the database is there, and out of use.
 g_initCore.m_eType=GAME_SP_LOAD;assert(DB.reset());assert(DB.isValid());
 g_initCore.m_eType=GAME_HOTSEAT_LOAD;assert(!DB.isValid());assert(!DB.exec("SELECT 1"));
 { SQLiteStatement s("mode","SELECT 1");assert(!s.isPrepared()); }
 g_initCore.m_eType=GAME_MP_LOAD;assert(DB.isValid());g_initCore.m_eType=GAME_SP_NEW;assert(DB.isValid());
 // One log line per new database.
 // XANA: 12-18-2026 (Claude) And one per refusal: each of the 8 other game
 // types was asked twice above (reset, init).
 assert(g_dll.m_log.size()==2+6+2*8+1);assert(g_dll.m_log[0].find("sqlite.log: new database: thread 1 (database opened by 1), game type 0,")==0);
 assert(g_dll.m_log[0].find("rows Game|Participant|War 0|0|0, SQLite error 0\n")!=std::string::npos);
 // XANA: 12-20-2026 (Claude) Two of them are for "no game at all" (GAME_NONE), which says so.
 { int refusals=0,none=0;
   for(size_t i=0;i<g_dll.m_log.size();i++)
   { if(g_dll.m_log[i].find("sqlite.log: no database in this kind of game: thread 1 (database opened by ")==0) refusals++;
     if(g_dll.m_log[i].find("sqlite.log: no game is set up: no database: thread 1 (database opened by ")==0) { none++;assert(g_dll.m_log[i].find(", game type -1,")!=std::string::npos); } }
   assert(refusals==2*7&&none==2); }
 // The debugger gets every line, with the name of the log in front.
 assert(debugOutput().size()==g_dll.m_log.size());
 for(size_t i=0;i<g_dll.m_log.size();i++) assert(debugOutput()[i]==g_dll.m_log[i]);
 assert(DB.uninit());assert(DB.m_sqlite==NULL);
 // XANA: 12-16-2026 Per-game database in the savegame (Claude)
 // Tests below explicitly provide a ready in-memory DB; no game schema is invented.
 DB.m_sqlite=new SQLiteConnection(CvString(":memory:"));assert(DB.m_sqlite->open());
 assert(DB.configureConnection());
 // Public access stays off until the manager says that the database is ready.
 assert(!DB.isValid());
 DB.m_bActive=DB.m_bSqlLoaded=DB.m_bDoCache=true;
 assert(DB.exec("CREATE TABLE t(v INTEGER UNIQUE, txt TEXT)"));
 // Declared relationships must reject orphans and apply cascades.
 assert(DB.exec("CREATE TABLE parent(id INTEGER PRIMARY KEY); CREATE TABLE child(pid INTEGER REFERENCES parent(id) ON DELETE CASCADE)"));
 assert(!DB.exec("INSERT INTO child VALUES(999)"));
 assert(DB.exec("INSERT INTO parent VALUES(1); INSERT INTO child VALUES(1); DELETE FROM parent WHERE id=1"));
 { SQLiteStatement s("children", "SELECT count(*) FROM child");assert(s.exec());assert(s.getInt(0)==0); }
 { SQLiteStatement s("insert","INSERT INTO t VALUES(:v,:txt)");assert(s.bind(":v",1));assert(s.bind(":txt","one")); assert(s.exec());assert(s.getLastResult()==SQLITE_DONE);assert(!s.exec()); }
 assert(countRows()==1);
 { SQLiteStatement s("insert","INSERT INTO t VALUES(:v,:txt)");assert(s.bind(":v",1));assert(!s.exec());assert(s.getLastResult()==SQLITE_CONSTRAINT); }
 { SQLiteStatement s("select","SELECT v,txt FROM t");assert(s.next());assert(s.getInt("v")==1);assert(s.getText("txt")=="one");assert(!s.hasRow(2));assert(!s.hasRow(-1));assert(!s.next());assert(!s.next()); }
 // Parameter maps are initialized, names expose stable c_str() data.
 { SQLiteStatement s("params","SELECT :p AS result");assert(s.hasBinding(":p"));assert(s.bind(":p",7));assert(s.exec());assert(s.getInt("result")==7);assert(std::string(s.getParameterName(1))==":p");assert(std::string(s.getColumnName(0))=="result");SQLiteValue v=s.getValue(0);assert(int(v)==7); }
 // Invalid database doubles must not overflow the fixed-point conversion.
 { SQLiteStatement s("scaled-range","SELECT 1e100 AS n");assert(s.exec());assert(s.getScaled("n").getDouble()==0); }
 { SQLiteValue v(std::numeric_limits<double>::quiet_NaN());assert(v.operator scaled().getDouble()==0); }
 { SQLiteValue v(std::numeric_limits<double>::infinity());assert(v.operator scaled().getDouble()==0); }
 { SQLiteValue v(double(scaled::MIN));assert(v.operator scaled().getDouble()==scaled::MIN); }
 { SQLiteValue v(double(scaled::MAX));assert(v.operator scaled().getDouble()==scaled::MAX); }
 // Reusing a cache key with new SQL must not execute the old SQL.
 { SQLiteStatement s("collision","SELECT 11 AS n");assert(s.exec());assert(s.getInt(0)==11); }
 { SQLiteStatement s("collision","SELECT 22 AS n");assert(s.exec());assert(s.getInt(0)==22);assert(s.prepare("SELECT 33 AS n"));assert(s.exec());assert(s.getInt(0)==33);s.reset(false);assert(s.prepare("SELECT :newparam AS newcolumn"));assert(s.bind(":newparam",44));assert(s.exec());assert(s.getInt("newcolumn")==44); }
 { SQLiteStatement s("null","SELECT NULL AS n");assert(s.exec());assert(s.getText(0).empty());assert(s.isNull(0)); }
 { SQLiteTransaction t;assert(t.isActive());assert(DB.exec("INSERT INTO t VALUES(2,'rollback')")); }
 assert(countRows()==1);
 { SQLiteTransaction t;assert(t.commit());assert(t.wasCommitted());assert(t.begin());assert(t.isActive());assert(!t.wasCommitted());assert(DB.exec("INSERT INTO t VALUES(2,'committed')"));assert(t.commit()); }
 assert(countRows()==2);
 { SQLiteTransaction outer;SQLiteTransaction nested;assert(!nested.isActive());assert(!nested.commit());assert(outer.rollback()); }


 // Failed reuse must not report the success of an earlier transaction.
 { SQLiteTransaction reused;assert(reused.commit());SQLiteTransaction outer;
   assert(!reused.begin());assert(!reused.wasCommitted());assert(!reused.commit());assert(outer.rollback()); }
 // OR ROLLBACK ends ownership; stale objects cannot act on a newer transaction.
 { SQLiteTransaction old;
   assert(!DB.exec("INSERT OR ROLLBACK INTO t VALUES(1,'duplicate')"));assert(!old.isActive());
   SQLiteTransaction current;assert(current.isActive());
   assert(DB.exec("INSERT INTO t VALUES(91,'current')"));
   assert(!old.commit());assert(!old.rollback());assert(current.rollback()); }
 assert(countRows()==2);
 // The same ownership check is required after a prepared statement fails.
 { SQLiteTransaction old;SQLiteStatement conflict("rollback-conflict", "INSERT OR ROLLBACK INTO t VALUES(1,'duplicate')");
   assert(!conflict.exec());assert(!old.isActive());SQLiteTransaction current;
   assert(!old.commit());assert(current.rollback()); }
 // Transaction boundaries inside one exec string must also invalidate ownership.
 { SQLiteTransaction old;assert(DB.exec("COMMIT; BEGIN;"));assert(!old.isActive());
   assert(!old.commit());assert(!old.rollback());assert(DB.exec("ROLLBACK")); }
 // Destruction of an old wrapper must leave a current transaction active.
 { SQLiteTransaction* old=new SQLiteTransaction;
   assert(DB.exec("ROLLBACK; BEGIN;"));delete old;assert(DB.exec("ROLLBACK")); }

 // Fractional scaled data keeps its value across binding and both read APIs.
 { SQLiteStatement s("scaled", "SELECT :positive AS pos, :negative AS neg");
   assert(s.bind(":positive",scaled(5,4)));assert(s.bind(":negative",scaled(-5,2)));
   assert(s.exec());assert(s.getDouble("pos")==1.25);assert(s.getDouble("neg")==-2.5);
   assert(s.getScaled("pos").getDouble()==1.25);assert(s.getScaled("neg").getDouble()==-2.5);
   scaled pos=s.getValue("pos");scaled neg=s.getValue("neg");
   assert(pos.getDouble()==1.25);assert(neg.getDouble()==-2.5);
 }
 // SQLite v2 statements can recompile on step after a schema change.
 assert(DB.exec("CREATE TABLE metadata(a); INSERT INTO metadata VALUES(3)"));
 { SQLiteStatement s("metadata", "SELECT * FROM metadata");assert(s.exec());assert(s.getInt("a")==3); }
 assert(DB.exec("ALTER TABLE metadata ADD COLUMN b DEFAULT 7"));
 { SQLiteStatement s("metadata", "SELECT * FROM metadata");assert(s.exec());assert(s.hasColumn("b"));assert(s.getInt("b")==7); }
 // An equal-size result can change names too; count-only invalidation is insufficient.
 assert(DB.exec("CREATE VIEW metadata_view AS SELECT a AS before FROM metadata"));
 { SQLiteStatement s("viewmetadata", "SELECT * FROM metadata_view");assert(s.exec());assert(s.getInt("before")==3); }
 assert(DB.exec("DROP VIEW metadata_view; CREATE VIEW metadata_view AS SELECT a AS after FROM metadata"));
 { SQLiteStatement s("viewmetadata", "SELECT * FROM metadata_view");assert(s.exec());assert(!s.hasColumn("before"));assert(s.getInt("after")==3); }

 // Outstanding statement remains usable until returned, close fails safely.
 { SQLiteStatement borrowed("borrowed","SELECT 1");assert(borrowed.isPrepared());assert(!DB.uninit());assert(DB.m_sqlite!=NULL);assert(borrowed.exec());assert(borrowed.getInt(0)==1);borrowed.finalize();assert(DB.uninit()); }
 assert(DB.m_sqlite==NULL);
 { DB.m_sqlite=new SQLiteConnection(CvString(":memory:"));assert(DB.m_sqlite->open());assert(DB.configureConnection());
   DB.m_bActive=DB.m_bSqlLoaded=DB.m_bDoCache=true;SQLiteTransaction old;
   assert(DB.uninit());DB.m_sqlite=new SQLiteConnection(CvString(":memory:"));assert(DB.m_sqlite->open());assert(DB.configureConnection());
   DB.m_bActive=DB.m_bSqlLoaded=DB.m_bDoCache=true;SQLiteTransaction current;
   assert(!old.isActive());assert(!old.commit());assert(!old.rollback());assert(current.rollback());assert(DB.uninit()); }

 // SQLITE_BUSY at COMMIT leaves ownership intact so callers can retry.
 { DB.m_sqlite=new SQLiteConnection(CvString("busy-commit.db"));assert(DB.m_sqlite->open());assert(DB.configureConnection());
   DB.m_bActive=DB.m_bSqlLoaded=DB.m_bDoCache=true;
   assert(DB.exec("CREATE TABLE locked(v); INSERT INTO locked VALUES(1)"));
   sqlite3* reader=NULL;assert(sqlite3_open("busy-commit.db",&reader)==SQLITE_OK);
   assert(sqlite3_exec(reader,"BEGIN; SELECT * FROM locked",NULL,NULL,NULL)==SQLITE_OK);
   SQLiteTransaction writer;assert(writer.isActive());assert(DB.exec("UPDATE locked SET v=2"));
   assert(!writer.commit());assert(sqlite3_errcode(DB.m_sqlite->m_database)==SQLITE_BUSY);
   assert(writer.isActive());assert(!writer.wasCommitted());
   assert(sqlite3_exec(reader,"ROLLBACK",NULL,NULL,NULL)==SQLITE_OK);assert(sqlite3_close(reader)==SQLITE_OK);
   assert(writer.commit());assert(writer.wasCommitted());assert(!writer.isActive());
   { SQLiteStatement saved("busy-commit-result", "SELECT v FROM locked");assert(saved.exec());assert(saved.getInt(0)==2); }
   assert(DB.uninit()); }

 { SQLiteConnection c(CvString("/nonexistent/sqlite-test/file.db"));assert(!c.open());assert(c.m_database==NULL);assert(c.close()); }
 { CvDatabaseQuery q;assert(q.select("'100%' AS text").getSQLString()=="SELECT '100%' AS text"); }
 // XANA: 12-16-2026 UTF-8 database connection (Claude)
 // SQLiteConnection takes a UTF-8 file name and creates a UTF-8 database.
 { // Two-, three- and four-byte sequences. The Python part looks for this file.
   const char* name="J\xC3\xBCrgen \xD0\x94\xD0\xBE\xD0\xBA \xE6\x96\x87 \xF0\x9F\x8E\xB2.db";std::remove(name);
   DB.m_sqlite=new SQLiteConnection(CvString(name));assert(DB.m_sqlite->open());assert(DB.configureConnection());
   DB.m_bActive=DB.m_bSqlLoaded=DB.m_bDoCache=true;
   assert(DB.exec("CREATE TABLE note(id INTEGER PRIMARY KEY, szNote TEXT)"));
   { SQLiteStatement s("utf8-encoding","PRAGMA encoding");assert(s.exec());assert(s.getText(0)=="UTF-8"); }
   // The game's narrow strings are not UTF-8: an accented letter is one byte
   // above 127. Each byte value must come back as it went in, alone and in a row.
   std::string all;for(int c=1;c<256;c++) all+=static_cast<char>(c);
   for(int c=0;c<256;c++)
   { std::string const in=c==0?all:std::string(1,static_cast<char>(c));
     { SQLiteStatement s("utf8-in","INSERT OR REPLACE INTO note VALUES(:id,:txt)");assert(s.bind(":id",c));assert(s.bind(":txt",in));assert(s.exec()); }
     { SQLiteStatement s("utf8-out","SELECT szNote, length(CAST(szNote AS BLOB)) FROM note WHERE id = :id");assert(s.bind(":id",c));assert(s.exec());
       assert(s.getText(0)==in);assert(s.getInt(1)==static_cast<int>(in.size())); } }
   // Two notes that differ in one such byte stay different (in a UTF-16 database they came back equal).
   { SQLiteStatement s("utf8-distinct","SELECT count(DISTINCT szNote) FROM note WHERE id IN (233, 252)");assert(s.exec());assert(s.getInt(0)==2); }
   assert(DB.uninit());
   // The file itself: text encoding 1 (UTF-8) at offset 56 of the header.
   std::ifstream file(name,std::ios::binary);char header[100];assert(file.read(header,100));
   assert(std::string(header,16)==std::string("SQLite format 3\0",16));
   assert(header[56]==0&&header[57]==0&&header[58]==0&&header[59]==1); }
 // XANA: 12-16-2026 UTF-8 database connection (Claude)
 std::cout<<"SQLite wrapper regressions passed; runtime "<<sqlite3_libversion()<<"\n";
}
'''
with tempfile.TemporaryDirectory(prefix='advciv-sqlite-') as td:
 d=pathlib.Path(td)
 names=['SQLiteConnection','SQLiteStatement','SQLiteTransaction','CvDatabaseQuery','CvDatabaseManager']
 for n in names:
  for ext in ['h','cpp']: shutil.copy(ROOT/'CvGameCoreDLL'/(n+'.'+ext),d)
 for n in ['CvDatabaseFwd.h','CvDatabaseSchema.h','CvGameDatabaseSchema.h','CvArchiveDatabaseSchema.h','SQLiteValue.h','CvSeedData.h']:shutil.copy(ROOT/'CvGameCoreDLL'/n,d)   # XANA: 12-21-2026 (Claude) CvArchiveDatabaseSchema.h; 12-23-2026 CvSeedData.h, for the manager's reader of the seed
 (d/'sqlite').mkdir();shutil.copy(ROOT/'CvGameCoreDLL/sqlite/sqlite3.h',d/'sqlite')
 manager=d/'CvDatabaseManager.cpp';s=manager.read_text();s=s[:s.index('static CvString toUTF8(CvWString const& szWide)')]+'''extern CvString testDatabasePath; CvString CvDatabaseManager::getLocationForFile(CvString& szFailure, bool) { szFailure = (testDatabasePath.empty() ? "test: no path" : ""); return testDatabasePath; }\n''';manager.write_text(s)
 (d/'CvGameCoreDLL.h').write_text(STUB);(d/'CvGame.h').write_text('');(d/'test.cpp').write_text(TEST)
 lib=os.environ.get('SQLITE_TEST_LIBRARY')
 if not lib:
  # Use exactly the same upstream core source manifest as the Windows build.
  manifest=(ROOT/'CvGameCoreDLL/BuildSQLite/Makefile.sqlite').read_text()
  sources=re.findall(r'\$\(SQLITE_OBJ_DIR\)\\([a-zA-Z0-9_]+)\.obj',manifest.split('sqlite_dll:',1)[0])
  sources=list(dict.fromkeys(sources));assert len(sources)==87
  objects=[]
  for name in sources:
   obj=d/(name+'.o');objects.append(str(obj))
   subprocess.run(['gcc','-std=c89','-w','-DSQLITE_CORE','-DSQLITE_THREADSAFE=0','-DSQLITE_ENABLE_DESERIALIZE','-DSQLITE_OMIT_LOAD_EXTENSION',
                   '-DSQLITE_DISABLE_INTRINSIC=1','-DSQLITE_HAVE_C99_MATH_FUNCS=0','-I',str(ROOT/'CvGameCoreDLL/sqlite'),'-c',str(ROOT/'CvGameCoreDLL/sqlite'/(name+'.c')),'-o',str(obj)],check=True)
  lib=str(d/'libsqlite3_3550.a');subprocess.run(['ar','rcs',lib]+objects,check=True)
 cmd=['g++','-std=c++03','-pedantic-errors','-Wall','-Wextra','-Wno-unknown-pragmas','-Wno-long-long','-g','-I',str(d)]+[str(d/(n+'.cpp')) for n in names]+[str(d/'test.cpp'),lib,'-ldl','-lpthread','-o',str(d/'test')]
 # XANA: 12-16-2026 (Claude) Any report of UBSan ends the run
 if os.environ.get('SQLITE_TEST_SANITIZE'):cmd[1:1]=['-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer']
 subprocess.run(cmd,check=True);subprocess.run([str(d/'test')],check=True,cwd=d)
 # XANA: 12-16-2026 UTF-8 database connection (Claude)
 # SQLite created the file under the name that the UTF-8 bytes spell.
 assert (d/'J\u00fcrgen \u0414\u043e\u043a \u6587 \U0001F3B2.db').is_file(),sorted(x.name for x in d.glob('*.db'))
 # XANA: 12-16-2026 UTF-8 database connection (Claude)
