#!/usr/bin/env python3
"""C++03 regression tests of production SQLite wrappers with minimal Civ stubs.
Builds the bundled 3.55.0 engine by default; SQLITE_TEST_LIBRARY can override
the link library. This is not a Civ4 DLL/in-game test. The generated
manager replaces only its Windows path-discovery function with a test path.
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
// XANA: 12-24-2026 Model Win32 UTF-16 paths on this host. Use iconv to
// exercise sizing, termination and error paths without using the system locale.
#include <iconv.h>
class CvWString : public std::basic_string<unsigned short> { public:
 CvWString() {} CvWString(const char* x) { while(*x) push_back(static_cast<unsigned short>(*x++)); }
 const unsigned short* GetCString()const{return c_str();}
};
#define CP_UTF8 65001
extern int conversionFault;
inline int WideCharToMultiByte(unsigned page, unsigned flags, const unsigned short* text,
 int n, char* dst, int capacity, const char* fallback, int* substituted) {
 if(page!=CP_UTF8 || flags!=0 || n!=-1 || fallback || substituted || (!dst && capacity)) return 0;
 if(conversionFault==(dst ? 2 : 1)) { conversionFault=0; return 0; }
 size_t units=0;
 while(text[units]) ++units;
 size_t left=(units+1)*sizeof(*text);
 std::vector<char> buffer(4*(units+1));
 char* src=reinterpret_cast<char*>(const_cast<unsigned short*>(text));
 char* out=&buffer[0];size_t space=buffer.size();
 unsigned short one=1;
 iconv_t converter=iconv_open("UTF-8", *reinterpret_cast<char*>(&one) ? "UTF-16LE" : "UTF-16BE");
 if(converter==(iconv_t)-1) return 0;
 size_t rc=iconv(converter,&src,&left,&out,&space);
 iconv_close(converter);
 if(rc==size_t(-1) || left) return 0;
 int bytes=static_cast<int>(buffer.size()-space);
 if(dst) { if(capacity<bytes) return 0; std::memcpy(dst,&buffer[0],bytes); }
 return bytes;
}
// XANA: END Win32 UTF-16 path stub.
// Match the production scaled API: integral ratio constructors, explicit
// floating conversion, and 1/2048 precision. A double ratio stub hid truncation.
class scaled { int i; public:
 enum { MIN=INT_MIN/2048, MAX=INT_MAX/2048 };
 scaled():i(0){} scaled(int n):i(n*2048){} scaled(unsigned n):i(n*2048){}
 scaled(int n,int den):i(n*2048/den){} scaled(unsigned n,unsigned den):i(n*2048/den){}
 static scaled fromDouble(double d) { scaled r;r.i=static_cast<int>(std::floor(d*2048+0.5));return r; }
 double getDouble()const{return i/2048.0;}
};
class CvDatabaseManager; extern CvDatabaseManager g_database;
#define DB g_database
#define SAFE_DELETE(x) do { delete (x); (x)=NULL; } while(0)
#define PROFILE_FUNC() ((void)0)
#include "CvDatabaseSchema.h"
struct TestMod { CvString getFullPath()const{return ".";} };
struct TestGlobals { TestMod getModName()const{return TestMod();} }; extern TestGlobals GC;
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
static int countRows() { SQLiteStatement s("count","SELECT count(*) AS n FROM t"); assert(s.exec());return s.getInt("n"); }
#ifdef SQLITE_TEST_AUTHORIZER_FAULTS
// The 3.55.0 implementation returns OK on a valid connection. Inject failure
// at each call site to exercise cleanup paths without changing vendor code.
typedef int (*TestAuthorizer)(void*,int,const char*,const char*,const char*,const char*);
static int authorizerFault=0;
extern "C" int __real_sqlite3_set_authorizer(sqlite3*,TestAuthorizer,void*);
extern "C" int __wrap_sqlite3_set_authorizer(sqlite3* db,TestAuthorizer callback,void* context)
{
 if (authorizerFault == (callback != NULL ? 1 : 2))
 { authorizerFault=0; return SQLITE_ERROR; }
 return __real_sqlite3_set_authorizer(db,callback,context);
}
#endif
// XANA: 12-24-2026 UTF-8 SQLite open, failed conversions and file identity.
int conversionFault=0;
static void checkOpenPath() {
 CvWString name("test-");
 name.push_back(0x00E9);name.push_back(0x6587);name.push_back(0xD83C);name.push_back(0xDFB2);
 for(int stage=1;stage<=2;stage++) {
  conversionFault=stage; SQLiteConnection broken(name);
  assert(!broken.open() && !broken.isValid() && conversionFault==0);
 }
 const unsigned short invalid[]={0,0xDC00,0xD800};
 for(int i=0;i<3;i++) {
  CvWString bad(name);bad.push_back(invalid[i]);bad.push_back('x');
  SQLiteConnection broken(bad);assert(!broken.open() && !broken.isValid());
 }
 SQLiteConnection writer(name);assert(writer.open() && writer.open());
 assert(writer.exec("CREATE TABLE t(v); INSERT INTO t VALUES(73)"));
 assert(writer.close());
 const char* filename="test-\xC3\xA9\xE6\x96\x87\xF0\x9F\x8E\xB2";
 sqlite3* db=NULL;
 assert(sqlite3_open_v2(filename,&db,SQLITE_OPEN_READONLY,NULL)==SQLITE_OK);
 sqlite3_stmt* query=NULL;
 assert(sqlite3_prepare_v2(db,"SELECT v FROM t",-1,&query,NULL)==SQLITE_OK);
 assert(sqlite3_step(query)==SQLITE_ROW && sqlite3_column_int(query,0)==73);
 assert(sqlite3_finalize(query)==SQLITE_OK);
 assert(sqlite3_prepare_v2(db,"PRAGMA encoding",-1,&query,NULL)==SQLITE_OK);
 assert(sqlite3_step(query)==SQLITE_ROW);
 assert(std::strcmp(reinterpret_cast<const char*>(sqlite3_column_text(query,0)),"UTF-8")==0);
 assert(sqlite3_finalize(query)==SQLITE_OK && sqlite3_close(db)==SQLITE_OK);
}
// XANA: END UTF-8 SQLite open regression.
int main() {
 checkOpenPath();
 // Missing schema/version zero remains disabled, and init failure is retryable.
 assert(!DB.init());assert(!DB.isValid());assert(DB.m_sqlite==NULL);assert(!DB.init());
#if SQL_SCHEMA_VERSION > 0
 sqlite3* disk=NULL;assert(sqlite3_open("newer.db",&disk)==SQLITE_OK);
 assert(sqlite3_exec(disk,"CREATE TABLE sentinel(v); INSERT INTO sentinel VALUES(73); PRAGMA user_version=2",NULL,NULL,NULL)==SQLITE_OK);sqlite3_close(disk);
 testDatabasePath="newer.db";assert(!DB.init());assert(DB.m_sqlite==NULL);
 assert(sqlite3_open("newer.db",&disk)==SQLITE_OK);sqlite3_stmt* saved=NULL;
 assert(sqlite3_prepare_v2(disk,"SELECT v FROM sentinel",-1,&saved,NULL)==SQLITE_OK);assert(sqlite3_step(saved)==SQLITE_ROW);assert(sqlite3_column_int(saved,0)==73);sqlite3_finalize(saved);
 assert(sqlite3_prepare_v2(disk,"PRAGMA user_version",-1,&saved,NULL)==SQLITE_OK);assert(sqlite3_step(saved)==SQLITE_ROW);assert(sqlite3_column_int(saved,0)==2);sqlite3_finalize(saved);sqlite3_close(disk);testDatabasePath=":memory:";
 // XANA: 12-06-2026 Reject NUL-containing schema files before bootstrap.
 const char* schemaFile=".\\Assets\\SQL\\CvGameDatabaseSchema.sql";
 const char* nulSuffixes[]={" CREATE TABLE intended(v);", " THIS IS INVALID;", ""};
 testDatabasePath="nul-schema.db";
 for (int i=0;i<3;i++) {
  { std::ofstream script(schemaFile,std::ios::binary);
    script<<"CREATE TABLE partial(v); PRAGMA user_version=1;";
    script.put('\0');
    script<<nulSuffixes[i]; }
  assert(!DB.init());assert(!DB.isValid());assert(DB.m_sqlite==NULL);
  assert(sqlite3_open("nul-schema.db",&disk)==SQLITE_OK);
  assert(sqlite3_prepare_v2(disk,"SELECT * FROM partial",-1,&saved,NULL)!=SQLITE_OK);assert(saved==NULL);
  assert(sqlite3_prepare_v2(disk,"PRAGMA user_version",-1,&saved,NULL)==SQLITE_OK);
  assert(sqlite3_step(saved)==SQLITE_ROW);assert(sqlite3_column_int(saved,0)==0);
  sqlite3_finalize(saved);sqlite3_close(disk);
 }
 { std::ofstream script(schemaFile,std::ios::binary);
   script<<"CREATE TABLE intended(v); INSERT INTO intended VALUES(73); PRAGMA user_version=1;"; }
 assert(DB.init());assert(DB.isValid());
 { SQLiteStatement complete("after-nul-schema","SELECT v FROM intended");
   assert(complete.exec());assert(complete.getInt(0)==73); }
 assert(DB.uninit());
 assert(std::remove(schemaFile)==0);testDatabasePath=":memory:";
 // XANA: END verification for NUL-containing schema files.
 // XANA: 12-08-2026 Recheck SQLite bootstrap version under the write lock (ChatGPT)
 {
  std::ofstream script("stale-bootstrap.sql");
  script<<"DELETE FROM sentinel; INSERT INTO sentinel VALUES(0); PRAGMA user_version=1;";
 }
 for (int installedVersion=1; installedVersion<=2; ++installedVersion) {
  const char* path = installedVersion==1 ? "ready-bootstrap.db" : "newer-bootstrap.db";
  DB.m_sqlite=new SQLiteConnection(CvWString(path));
  assert(DB.m_sqlite->open());
  assert(DB.configureConnection());
  int observedVersion=-1;
  assert(!DB.testSchemaVersion(observedVersion) && observedVersion==0);

  // Another process initializes this file after the initial version probe.
  assert(sqlite3_open(path,&disk)==SQLITE_OK);
  std::ostringstream schema;
  schema<<"BEGIN IMMEDIATE; CREATE TABLE sentinel(v); INSERT INTO sentinel VALUES(73); "
        <<"PRAGMA user_version="<<installedVersion<<"; COMMIT;";
  assert(sqlite3_exec(disk,schema.str().c_str(),NULL,NULL,NULL)==SQLITE_OK);
  assert(sqlite3_close(disk)==SQLITE_OK);

  const bool supported=installedVersion==1;
  assert(DB.runBootstrapSchema("stale-bootstrap.sql")==supported);
  assert(DB.testSchemaVersion(observedVersion)==supported && observedVersion==installedVersion);
  assert(DB.m_sqlite->prepare(saved,"SELECT v FROM sentinel"));
  assert(sqlite3_step(saved)==SQLITE_ROW && sqlite3_column_int(saved,0)==73);
  sqlite3_finalize(saved);
  assert(DB.m_sqlite->exec("BEGIN IMMEDIATE; ROLLBACK;"));
  assert(DB.uninit());
 }
 // XANA: 12-08-2026 Recheck SQLite bootstrap version under the write lock (ChatGPT)
#endif
 // Tests below explicitly provide a ready in-memory DB; no game schema is invented.
 DB.m_sqlite=new SQLiteConnection(CvWString(":memory:"));assert(DB.m_sqlite->open());
 assert(DB.configureConnection());
 // Bootstrap runs while public gameplay access remains disabled.
 assert(!DB.isValid());
 { std::ofstream script("bad.sql");script<<"CREATE TABLE partial(v); THIS IS INVALID;"; }
 // XANA: 12-08-2026 Exercise the bootstrap-only schema installer (ChatGPT)
 assert(!DB.runBootstrapSchema("bad.sql"));
 // XANA: 12-08-2026 Exercise the bootstrap-only schema installer (ChatGPT)
 sqlite3_stmt* probe=NULL;assert(!DB.m_sqlite->prepare(probe,"SELECT * FROM partial"));
 // Manager rollback must still work after denial, including transaction aliases
 // and savepoints, and a rejected version marker must not become visible.
 const char* atomicityCases[]={
  "CREATE TABLE partial(v); INSERT INTO partial VALUES(73); PRAGMA user_version=1; END TRANSACTION; THIS IS INVALID;",
  "CREATE TABLE partial(v); PRAGMA user_version=1; sAvEpOiNt imported_schema; RELEASE imported_schema;"
 };
 for (int i=0;i<2;i++) {
  { std::ofstream script("self_owned.sql");script<<atomicityCases[i]; }
  // XANA: 12-08-2026 Exercise the bootstrap-only schema installer (ChatGPT)
  assert(!DB.runBootstrapSchema("self_owned.sql"));
  // XANA: 12-08-2026 Exercise the bootstrap-only schema installer (ChatGPT)
  assert(!DB.m_sqlite->prepare(probe,"SELECT * FROM partial"));
  int untouchedVersion=-1;assert(!DB.testSchemaVersion(untouchedVersion));assert(untouchedVersion==0);
  assert(DB.m_sqlite->exec("BEGIN; ROLLBACK;"));
 }
#if SQL_SCHEMA_VERSION > 0
 { std::ofstream script("schema.sql");script<<"CREATE TABLE fixture(v); CREATE TABLE fixture_log(v); "
  "CREATE TRIGGER fixture_copy AFTER INSERT ON fixture BEGIN INSERT INTO fixture_log VALUES(NEW.v); END; "
  "INSERT INTO fixture VALUES(73); PRAGMA user_version=1;"; }
 // XANA: 12-08-2026 Exercise the bootstrap-only schema installer (ChatGPT)
 assert(DB.runBootstrapSchema("schema.sql"));int version=-1;assert(DB.testSchemaVersion(version));assert(version==1);
 // XANA: 12-08-2026 Exercise the bootstrap-only schema installer (ChatGPT)
 assert(DB.m_sqlite->exec("PRAGMA user_version=2"));assert(!DB.testSchemaVersion(version));assert(version==2);
 assert(DB.m_sqlite->prepare(probe,"SELECT v FROM fixture_log"));assert(sqlite3_step(probe)==SQLITE_ROW);
 assert(sqlite3_column_int(probe,0)==73);sqlite3_finalize(probe);
#endif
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
 { DB.m_sqlite=new SQLiteConnection(CvWString(":memory:"));assert(DB.m_sqlite->open());assert(DB.configureConnection());
   DB.m_bActive=DB.m_bSqlLoaded=DB.m_bDoCache=true;SQLiteTransaction old;
   assert(DB.uninit());DB.m_sqlite=new SQLiteConnection(CvWString(":memory:"));assert(DB.m_sqlite->open());assert(DB.configureConnection());
   DB.m_bActive=DB.m_bSqlLoaded=DB.m_bDoCache=true;SQLiteTransaction current;
   assert(!old.isActive());assert(!old.commit());assert(!old.rollback());assert(current.rollback());assert(DB.uninit()); }

 // SQLITE_BUSY at COMMIT leaves ownership intact so callers can retry.
 { DB.m_sqlite=new SQLiteConnection(CvWString("busy-commit.db"));assert(DB.m_sqlite->open());assert(DB.configureConnection());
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

 { SQLiteConnection c(CvWString("/nonexistent/sqlite-test/file.db"));assert(!c.open());assert(c.m_database==NULL);assert(c.close()); }
 { CvDatabaseQuery q;assert(q.select("'100%' AS text").getSQLString()=="SELECT '100%' AS text"); }
#ifdef SQLITE_TEST_AUTHORIZER_FAULTS
 { std::ofstream script("authorizer_fault.sql");script<<"CREATE TABLE partial(v); PRAGMA user_version=1;"; }
 for (int i=1;i<=2;i++) {
  DB.m_sqlite=new SQLiteConnection(CvWString("authorizer-fault.db"));assert(DB.m_sqlite->open());assert(DB.configureConnection());
  authorizerFault=i;
  // XANA: 12-08-2026 Exercise the bootstrap-only schema installer (ChatGPT)
  assert(!DB.runBootstrapSchema("authorizer_fault.sql"));assert(authorizerFault==0);
  // XANA: 12-08-2026 Exercise the bootstrap-only schema installer (ChatGPT)
  assert(DB.m_sqlite==NULL);assert(!DB.isValid());
  DB.m_sqlite=new SQLiteConnection(CvWString("authorizer-fault.db"));assert(DB.m_sqlite->open());assert(DB.configureConnection());
  assert(!DB.m_sqlite->prepare(probe,"SELECT * FROM partial"));
  int untouchedVersion=-1;assert(!DB.testSchemaVersion(untouchedVersion));assert(untouchedVersion==0);
  assert(DB.m_sqlite->exec("BEGIN; ROLLBACK;"));assert(DB.uninit());
 }
#endif
 std::cout<<"SQLite wrapper regressions passed; runtime "<<sqlite3_libversion()<<"\n";
}
'''
with tempfile.TemporaryDirectory(prefix='advciv-sqlite-') as td:
 d=pathlib.Path(td)
 names=['SQLiteConnection','SQLiteStatement','SQLiteTransaction','CvDatabaseQuery','CvDatabaseManager']
 for n in names:
  for ext in ['h','cpp']: shutil.copy(ROOT/'CvGameCoreDLL'/(n+'.'+ext),d)
 for n in ['CvDatabaseFwd.h','CvDatabaseSchema.h','SQLiteValue.h']:shutil.copy(ROOT/'CvGameCoreDLL'/n,d)
 if os.environ.get('SQLITE_TEST_SCHEMA_FIXTURE'):
  header=d/'CvDatabaseSchema.h';header.write_text(header.read_text().replace('SQL_SCHEMA_VERSION (0)','SQL_SCHEMA_VERSION (1)'))
 (d/'sqlite').mkdir();shutil.copy(ROOT/'CvGameCoreDLL/sqlite/sqlite3.h',d/'sqlite')
 manager=d/'CvDatabaseManager.cpp';s=manager.read_text();s=s[:s.index('CvWString CvDatabaseManager::getLocationForFile()')]+'''extern CvString testDatabasePath; CvWString CvDatabaseManager::getLocationForFile() { return CvWString(testDatabasePath.c_str()); }\n''';manager.write_text(s)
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
 if os.environ.get('SQLITE_TEST_AUTHORIZER_FAULTS'):cmd[1:1]=['-DSQLITE_TEST_AUTHORIZER_FAULTS','-Wl,--wrap=sqlite3_set_authorizer']
 if os.environ.get('SQLITE_TEST_SANITIZE'):cmd[1:1]=['-fsanitize=address,undefined','-fno-omit-frame-pointer']
 subprocess.run(cmd,check=True);subprocess.run([str(d/'test')],check=True,cwd=d)
