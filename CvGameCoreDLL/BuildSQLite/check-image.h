/* XANA: 12-15-2026 Database image experiment (Claude).
   Included by check35x.c, and on its own by tests/test_sqlite_serialize.py.
   Question: is a serialized database the same sequence of bytes on every
   machine that ran the same statements? SQLite does not promise it, so this
   runs one fixed workload eight ways and prints the size and two hashes of
   each image. The values that GCC on Linux produced with SQLite
   IMAGE_HOST_VERSION are the constants at the end of this file.
   A difference is printed, never fatal, and no line uses the words that
   MSBuild reads as a diagnostic: a difference is a finding about images,
   not a fault of the library. */
#ifndef CHECK_IMAGE_H
#define CHECK_IMAGE_H
#include <stdio.h>
#include <string.h>
#include "sqlite3.h"

/* The SQLite version with which the host values below were recorded. The
   image bytes depend on the version (an earlier form of this workload gave
   four different images between 3.23.1 and 3.55.0), so the values say
   nothing about another one. */
#define IMAGE_HOST_VERSION 3055000
#define IMAGE_OPS 2000    /* statements in the workload */
#define IMAGE_RESUME 1000 /* where the "saved and loaded" variants reload */
/* The example tables of the SQL command draft, plus one index. */
#define IMAGE_SCHEMA \
    "CREATE TABLE LeaderNotes (iPlayerID INTEGER NOT NULL, " \
    "iLeaderID INTEGER NOT NULL, iTurn INTEGER NOT NULL, " \
    "szNote TEXT NOT NULL, PRIMARY KEY (iPlayerID, iLeaderID));" \
    "CREATE TABLE WarHistory (iWarID INTEGER PRIMARY KEY, " \
    "iTurn INTEGER NOT NULL, iAggressorLeaderID INTEGER NOT NULL, " \
    "iTargetLeaderID INTEGER NOT NULL);" \
    "CREATE INDEX WarHistoryAggressor ON WarHistory " \
    "(iAggressorLeaderID, iTurn);" \
    "PRAGMA user_version = 1;"

/* 32-bit FNV-1a. With body set, the three header fields that count write
   transactions or name the writing library are skipped: the file change
   counter (bytes 24-27), version-valid-for (92-95) and the SQLite version
   number (96-99). A plain ":memory:" database leaves them at zero; a
   database that was loaded with sqlite3_deserialize maintains them. */
static unsigned int image_hash(const unsigned char *p, sqlite3_int64 n, int body)
{
    unsigned int h = 2166136261u;
    sqlite3_int64 i;
    for (i = 0; i < n; i++) {
        if (body && ((i >= 24 && i < 28) || (i >= 92 && i < 100)))
            continue;
        h ^= p[i];
        h *= 16777619u;
    }
    return h;
}

/* Statement i depends on i alone, so a run that resumes at IMAGE_RESUME
   issues exactly the statements that an uninterrupted run issues. */
static unsigned int image_mix(unsigned int i)
{
    unsigned int x = i * 2654435761u + 40503u;
    x ^= x >> 15;
    x *= 2246822519u;
    x ^= x >> 13;
    return x;
}

/* Statements from..to-1 of the workload. Besides short rows it writes
   notes that are longer than a 1024-byte page (overflow pages) and deletes
   ranges of rows (pages that become free), so that the image exercises
   more of the file format than plain inserts would. */
static int image_ops(sqlite3 *db, int from, int to)
{
    sqlite3_stmt *set = 0, *del = 0, *war = 0, *old = 0, *stmt;
    char note[1800];
    int i, pad, len, ok;
    ok = sqlite3_prepare_v2(db,
            "INSERT OR REPLACE INTO LeaderNotes (iPlayerID, iLeaderID, iTurn, szNote) "
            "VALUES (:iPlayerID, :iLeaderID, :iTurn, :szNote);", -1, &set, 0) == SQLITE_OK
        && sqlite3_prepare_v2(db,
            "DELETE FROM LeaderNotes "
            "WHERE iPlayerID = :iPlayerID AND iLeaderID = :iLeaderID;", -1, &del, 0) == SQLITE_OK
        && sqlite3_prepare_v2(db,
            "INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) "
            "VALUES (:iTurn, :iAggressorLeaderID, :iTargetLeaderID);", -1, &war, 0) == SQLITE_OK
        && sqlite3_prepare_v2(db,
            "DELETE FROM WarHistory WHERE iTurn < :iTurn;", -1, &old, 0) == SQLITE_OK;
    for (i = from; ok && i < to; i++) {
        unsigned int x = image_mix((unsigned int)i);
        unsigned int kind = x % 100u;
        int player = (int)((x >> 8) % 7u);
        int leader = (int)((x >> 12) % 50u);
        if (kind < 55u) {
            stmt = set;
            sprintf(note, "note %d on leader %d ", i, leader);
            /* Mostly up to 39 more characters; one note in eleven is long. */
            pad = (int)((x >> 4) % 40u);
            if (kind < 5u)
                pad += 1100 + (int)((x >> 16) % 600u);
            len = (int)strlen(note);
            memset(note + len, 'x', (size_t)pad);
            note[len + pad] = 0;
            ok = sqlite3_bind_int(stmt, 1, player) == SQLITE_OK
                && sqlite3_bind_int(stmt, 2, leader) == SQLITE_OK
                && sqlite3_bind_int(stmt, 3, i / 4) == SQLITE_OK
                && sqlite3_bind_text(stmt, 4, note, -1, SQLITE_TRANSIENT) == SQLITE_OK;
        } else if (kind < 73u) {
            stmt = del;
            ok = sqlite3_bind_int(stmt, 1, player) == SQLITE_OK
                && sqlite3_bind_int(stmt, 2, leader) == SQLITE_OK;
        } else if (kind < 98u) {
            stmt = war;
            ok = sqlite3_bind_int(stmt, 1, i / 4) == SQLITE_OK
                && sqlite3_bind_int(stmt, 2, leader) == SQLITE_OK
                && sqlite3_bind_int(stmt, 3, (int)((x >> 20) % 50u)) == SQLITE_OK;
        } else {
            stmt = old; /* forget the older half of the wars so far */
            ok = sqlite3_bind_int(stmt, 1, i / 8) == SQLITE_OK;
        }
        ok = ok && sqlite3_step(stmt) == SQLITE_DONE;
        ok = sqlite3_reset(stmt) == SQLITE_OK && ok;
    }
    sqlite3_finalize(set);
    sqlite3_finalize(del);
    sqlite3_finalize(war);
    sqlite3_finalize(old);
    return ok;
}

static int image_open(sqlite3 **db, int utf16)
{
    /* sqlite3_open16 is what SQLiteConnection::open uses today. */
    static const unsigned short memory16[] = {':','m','e','m','o','r','y',':',0};
    return (utf16 ? sqlite3_open16(memory16, db) : sqlite3_open(":memory:", db)) == SQLITE_OK;
}

/* Fills freed heap blocks with a pattern, so that a page buffer which SQLite
   failed to initialize would show up as different image bytes. */
static void image_dirty_heap(void)
{
    void *blocks[48];
    int i, n;
    for (i = 0; i < 48; i++) {
        n = 256 << (i % 6);
        blocks[i] = sqlite3_malloc(n);
        if (blocks[i])
            memset(blocks[i], 0xA5, (size_t)n);
    }
    for (i = 0; i < 48; i++)
        sqlite3_free(blocks[i]);
}

/* Closes *db and reopens it from its own image, as loading a savegame would.
   Afterwards the database lives in one buffer that SQLite owns. */
static int image_reload(sqlite3 **db, int utf16)
{
    sqlite3_int64 size = 0;
    unsigned char *image = sqlite3_serialize(*db, "main", &size, 0);
    int ok = sqlite3_close(*db) == SQLITE_OK && image != 0;
    *db = 0;
    ok = ok && image_open(db, utf16)
        && sqlite3_deserialize(*db, "main", image, size, size,
            SQLITE_DESERIALIZE_FREEONCLOSE | SQLITE_DESERIALIZE_RESIZEABLE) == SQLITE_OK;
    /* With FREEONCLOSE, SQLite owns the buffer once the call has succeeded.
       After a failure it depends on the version who has to free it: up to
       3.33 the caller, from 3.34 on SQLite. This code does not free it, so
       that it leaks at worst and never frees twice. */
    return ok;
}

/* Runs the workload and returns the image, or 0 if any call failed.
   loaded: reload right after the schema, so that the database is of the
   "loaded from an image" kind from its first statement on.
   resume: reload after IMAGE_RESUME statements, as a savegame would. */
static unsigned char *image_build(int utf16, int pageSize, int loaded, int resume,
    int dirty, sqlite3_int64 *size)
{
    sqlite3 *db = 0;
    unsigned char *image = 0;
    char sql[64];
    int ok;
    if (dirty)
        image_dirty_heap();
    sprintf(sql, "PRAGMA page_size = %d;", pageSize);
    ok = image_open(&db, utf16)
        && sqlite3_exec(db, sql, 0, 0, 0) == SQLITE_OK
        && sqlite3_exec(db, IMAGE_SCHEMA, 0, 0, 0) == SQLITE_OK;
    if (ok && loaded)
        ok = image_reload(&db, utf16);
    if (ok && resume) {
        ok = image_ops(db, 0, IMAGE_RESUME);
        if (ok && dirty)
            image_dirty_heap();
        ok = ok && image_reload(&db, utf16) && image_ops(db, IMAGE_RESUME, IMAGE_OPS);
    } else if (ok) {
        ok = image_ops(db, 0, IMAGE_OPS);
    }
    if (ok)
        image = sqlite3_serialize(db, "main", size, 0);
    sqlite3_close(db);
    return image;
}

static void image_report(const char *name, int utf16, int pageSize, int loaded,
    int resume, int dirty, int hostSize, unsigned int hostHash, unsigned int hostBody)
{
    sqlite3_int64 size = 0;
    unsigned char *image = image_build(utf16, pageSize, loaded, resume, dirty, &size);
    unsigned int hash, body;
    if (image == 0) {
        printf("image %-26s NOT-BUILT (a SQLite call did not succeed)\n", name);
        return;
    }
    hash = image_hash(image, size, 0);
    body = image_hash(image, size, 1);
    printf("image %-26s size=%d all=%08x body=%08x %s\n", name, (int)size, hash, body,
        sqlite3_libversion_number() != IMAGE_HOST_VERSION ? "NO-HOST-VALUES-FOR-THIS-VERSION" :
        ((int)size == hostSize && hash == hostHash && body == hostBody) ?
        "SAME-AS-HOST" : "DIFFERS-FROM-HOST");
    sqlite3_free(image);
}

/* "plain" is an ordinary ":memory:" database, "loaded" one that was reopened
   from its image before the first statement. "-resumed" reloads once more
   after IMAGE_RESUME statements, with freed heap blocks dirtied first.
   Read the output like this: rows of a pair that agree in "all" are
   byte-identical; rows that agree in "body" differ in the header counters only. */
static void image_experiment(void)
{
    /* name, UTF-16?, page size, loaded?, resumed?, dirty heap?,
       then what GCC on Linux produced: size, hash of all bytes, hash of the body */
    image_report("utf8-1024-plain",          0, 1024, 0, 0, 0, 84992, 0x21999b2cu, 0x64871bbcu);
    image_report("utf8-1024-plain-resumed",  0, 1024, 0, 1, 1, 84992, 0x0e42191fu, 0x64871bbcu);
    image_report("utf8-1024-loaded",         0, 1024, 1, 0, 0, 84992, 0x70580873u, 0x64871bbcu);
    image_report("utf8-1024-loaded-resumed", 0, 1024, 1, 1, 1, 84992, 0x70580873u, 0x64871bbcu);
    image_report("utf8-4096-loaded",         0, 4096, 1, 0, 0, 98304, 0x664e3ebfu, 0x6041f2e0u);
    image_report("utf16-4096-plain",         1, 4096, 0, 0, 0, 167936, 0xcdb3cec9u, 0x050dba99u);
    image_report("utf16-4096-loaded",        1, 4096, 1, 0, 0, 167936, 0x633a2ddeu, 0x050dba99u);
    image_report("utf16-4096-loaded-resumed", 1, 4096, 1, 1, 1, 167936, 0x633a2ddeu, 0x050dba99u);
}
#endif /* CHECK_IMAGE_H */
/* XANA: 12-15-2026 Database image experiment (Claude). */
