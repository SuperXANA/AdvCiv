/* XANA: 12-20-2026 SQLite's file code, as this compiler built it (Claude).
   Included by check35x.c.
   The game's database lives in memory, and so does everything else in the
   console check: until now, no build of this library has opened a file.
   The cross-save archive will be one. This section runs, on a small
   database file beside the executable, the calls that the archive needs:
   a file name beyond ASCII, a memory image deserialized into an attached
   schema, a transaction that copies rows from the image into the file, a
   second connection that meets a lock, the clock, and the file's first
   bytes read through the connection's own handle.
   Every line begins with "file ". A result other than the expected one is
   printed, never fatal, and no line uses the words that MSBuild reads as a
   diagnostic: what the file code does on the builders is a finding for the
   archive's design, not a fault of this build. (A crash in here would stop
   the build all the same; the section is then taken out again.)
   C89, no Windows header: GCC compiles it too (tests/test_sqlite_serialize.py).
   The file and its journal are deleted before and after, through SQLite's
   own file layer, which knows the name's encoding. */
#ifndef CHECK_FILE_H
#define CHECK_FILE_H
#include <stdio.h>
#include <string.h>
#include "sqlite3.h"

/* "check35x-" e-acute, a CJK character, ".sqlite", as UTF-8 */
#define FILE_NAME "check35x-\xC3\xA9\xE6\x96\x87.sqlite"
#define FILE_APPLICATION_ID 1097089910
#define FILE_WAIT_MS 200

static void file_say(const char *what, int rc, const char *more)
{
    printf("file %s: rc=%d%s%s\n", what, rc, more[0] ? " " : "", more);
    fflush(stdout); /* so that the log shows how far it came */
}

/* 1: the file exists; 0: it does not; -1: SQLite cannot tell. */
static int file_exists(sqlite3_vfs *vfs, const char *path)
{
    int found = 0;
    if (vfs->xAccess(vfs, path, SQLITE_ACCESS_EXISTS, &found) != SQLITE_OK)
        return -1;
    return found ? 1 : 0;
}

/* The first column of the first row, as text; "(no row)"; or the result code. */
static void file_text(sqlite3 *db, const char *sql, char *out, size_t n)
{
    sqlite3_stmt *s = 0;
    const unsigned char *text;
    out[0] = 0;
    if (sqlite3_prepare_v2(db, sql, -1, &s, 0) != SQLITE_OK) {
        sprintf(out, "(rc=%d)", sqlite3_errcode(db));
        sqlite3_finalize(s);
        return;
    }
    if (sqlite3_step(s) == SQLITE_ROW) {
        text = sqlite3_column_text(s, 0);
        if (text != 0) {
            strncpy(out, (const char *)text, n - 1);
            out[n - 1] = 0;
        }
    } else if (sqlite3_errcode(db) == SQLITE_DONE || sqlite3_errcode(db) == SQLITE_OK)
        strcpy(out, "(no row)");
    else sprintf(out, "(rc=%d)", sqlite3_errcode(db));
    sqlite3_finalize(s);
}

/* What the file's first 100 bytes say, read without any SQL. */
static int file_header(sqlite3 *db, char *out)
{
    sqlite3_file *file = 0;
    sqlite3_int64 bytes = -1;
    unsigned char head[100];
    int rc = sqlite3_file_control(db, "main", SQLITE_FCNTL_FILE_POINTER, &file);
    memset(head, 0, sizeof(head));
    if (rc != SQLITE_OK || file == 0 || file->pMethods == 0) {
        strcpy(out, "no handle");
        return rc;
    }
    rc = file->pMethods->xFileSize(file, &bytes);
    if (rc == SQLITE_OK && bytes >= (sqlite3_int64)sizeof(head))
        rc = file->pMethods->xRead(file, head, (int)sizeof(head), 0);
    sprintf(out, "bytes=%d magic=%s write/read version=%d/%d encoding=%d "
        "application_id=%d", (int)bytes,
        memcmp(head, "SQLite format 3", 16) == 0 ? "yes" : "no",
        (int)head[18], (int)head[19], (int)head[59],
        (int)(((unsigned long)head[68] << 24) | ((unsigned long)head[69] << 16) |
        ((unsigned long)head[70] << 8) | (unsigned long)head[71]));
    return rc;
}

static void file_experiment(const char *exe)
{
    char path[700], journal[720], said[400];
    sqlite3_vfs *vfs = sqlite3_vfs_find(0);
    sqlite3 *memory = 0, *a = 0, *b = 0;
    unsigned char *image = 0;
    sqlite3_int64 size = 0;
    size_t folder = 0, i;
    int rc;
    /* The folder of the executable; the current folder if it has none. */
    if (exe != 0 && strlen(exe) < 600) {
        for (i = 0; exe[i] != 0; i++) {
            if (exe[i] == '/' || exe[i] == '\\')
                folder = i + 1;
        }
        memcpy(path, exe, folder);
    }
    strcpy(path + folder, FILE_NAME);
    strcpy(journal, path);
    strcat(journal, "-journal");
    if (vfs == 0 || vfs->xAccess == 0 || vfs->xDelete == 0) {
        file_say("layer", -1, "no default file layer");
        return;
    }
    sprintf(said, "\"%s\", a name beyond ASCII in a folder of %d bytes",
        vfs->zName, (int)folder);
    file_say("layer", 0, said);
    /* What an earlier run may have left */
    vfs->xDelete(vfs, path, 0);
    vfs->xDelete(vfs, journal, 0);
    sprintf(said, "exists=%d (expected 0)", file_exists(vfs, path));
    file_say("before", 0, said);
    /* An image, as a game carries one */
    rc = sqlite3_open(":memory:", &memory);
    if (rc == SQLITE_OK) {
        rc = sqlite3_exec(memory, "PRAGMA page_size = 1024;"
            "CREATE TABLE Game (szGameID TEXT PRIMARY KEY, iTurn INTEGER);"
            "INSERT INTO Game VALUES ('0123456789abcdef', 210);"
            "CREATE TABLE War (iWarID INTEGER PRIMARY KEY, iTurn INTEGER);"
            "INSERT INTO War VALUES (0, 5), (1, 87);", 0, 0, 0);
    }
    if (rc == SQLITE_OK)
        image = sqlite3_serialize(memory, "main", &size, 0);
    sprintf(said, "bytes=%d", (int)size);
    file_say("image", rc, said);
    sqlite3_close(memory);
    /* The file, and the image attached to its connection */
    rc = sqlite3_open_v2(path, &a, SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, 0);
    if (rc == SQLITE_OK && a != 0 && image != 0) {
        /* (SQLite's file layer takes an empty file for none) */
        sprintf(said, "readonly=%d exists=%d (expected 0, 0)",
            sqlite3_db_readonly(a, "main"), file_exists(vfs, path));
        file_say("open", rc, said);
        rc = file_header(a, said);
        file_say("first bytes of the new file", rc, said);
        sqlite3_busy_timeout(a, FILE_WAIT_MS);
        rc = sqlite3_exec(a, "PRAGMA foreign_keys = ON;"
            "ATTACH DATABASE ':memory:' AS game;", 0, 0, 0);
        file_say("attach a memory database", rc, "");
        /* SQLite owns the image from this call on, also if the call fails */
        rc = sqlite3_deserialize(a, "game", image, size, size,
            SQLITE_DESERIALIZE_FREEONCLOSE);
        image = 0;
        file_say("deserialize into the attached schema", rc, "");
        rc = sqlite3_exec(a, "BEGIN IMMEDIATE;", 0, 0, 0);
        file_say("begin immediate", rc, "");
        rc = sqlite3_exec(a,
            "CREATE TABLE main.Game (szGameID TEXT NOT NULL PRIMARY KEY, "
            "iTurn INTEGER, szArchivedUTC TEXT) WITHOUT ROWID;"
            "CREATE TABLE main.War (szGameID TEXT NOT NULL "
            "REFERENCES Game (szGameID), iWarID INTEGER NOT NULL, "
            "iTurn INTEGER, PRIMARY KEY (szGameID, iWarID)) WITHOUT ROWID;"
            "PRAGMA main.application_id = 1097089910;"
            "PRAGMA main.user_version = 1;", 0, 0, 0);
        file_say("create the tables", rc, "");
        rc = sqlite3_exec(a,
            "INSERT INTO main.Game SELECT szGameID, iTurn, datetime('now') "
            "FROM game.Game;"
            "INSERT INTO main.War SELECT g.szGameID, w.iWarID, w.iTurn "
            "FROM game.War AS w, game.Game AS g;", 0, 0, 0);
        sprintf(said, "journal exists=%d (expected 1)", file_exists(vfs, journal));
        file_say("copy the rows", rc, said);
        rc = sqlite3_exec(a, "COMMIT;", 0, 0, 0);
        sprintf(said, "journal exists=%d (expected 0)", file_exists(vfs, journal));
        file_say("commit", rc, said);
        /* A second connection reads what the first one wrote */
        rc = sqlite3_open_v2(path, &b, SQLITE_OPEN_READWRITE, 0);
        file_say("second connection", rc, "");
        if (rc == SQLITE_OK && b != 0) {
            char value[5][80];
            sqlite3_busy_timeout(b, FILE_WAIT_MS);
            file_text(b, "SELECT (SELECT count(*) FROM Game) || ' game, ' || "
                "(SELECT count(*) FROM War) || ' wars';", value[0], 80);
            file_text(b, "PRAGMA integrity_check;", value[1], 80);
            file_text(b, "PRAGMA foreign_key_check;", value[2], 80);
            file_text(b, "PRAGMA journal_mode;", value[3], 80);
            file_text(b, "PRAGMA encoding;", value[4], 80);
            sprintf(said, "%.40s, integrity %.40s, foreign keys \"%.40s\", "
                "journal %.20s, %.20s "
                "(expected 1 game, 2 wars, ok, \"(no row)\", delete, UTF-8)",
                value[0], value[1], value[2], value[3], value[4]);
            file_say("read back", 0, said);
            file_text(b, "SELECT szArchivedUTC || ' (' || length(szArchivedUTC) "
                "|| ' characters, expected 19)' FROM Game;", value[0], 80);
            file_say("clock", 0, value[0]);
            rc = file_header(b, said);
            file_say("first bytes of the file", rc, said);
            /* One connection holds the write lock; the other one waits and gives up */
            rc = sqlite3_exec(a, "BEGIN IMMEDIATE;", 0, 0, 0);
            file_say("first connection takes the write lock", rc, "");
            rc = sqlite3_exec(b, "BEGIN IMMEDIATE;", 0, 0, 0);
            file_say("second connection asks for it", rc, "(expected 5, busy)");
            if (rc == SQLITE_OK)
                sqlite3_exec(b, "ROLLBACK;", 0, 0, 0);
            rc = sqlite3_exec(a, "ROLLBACK;", 0, 0, 0);
            file_say("first connection lets go", rc, "");
            rc = sqlite3_exec(b, "BEGIN IMMEDIATE; ROLLBACK;", 0, 0, 0);
            file_say("second connection asks again", rc, "");
        }
    } else file_say("open", rc, "the file section stops here");
    rc = sqlite3_close(b);
    file_say("close the second connection", rc, "");
    rc = sqlite3_close(a);
    file_say("close the first connection", rc, "");
    sqlite3_free(image); /* (only if no connection took it) */
    rc = vfs->xDelete(vfs, path, 0);
    vfs->xDelete(vfs, journal, 0);
    sprintf(said, "exists=%d journal exists=%d (expected 0, 0)",
        file_exists(vfs, path), file_exists(vfs, journal));
    file_say("delete", rc, said);
    puts("file section finished: its lines are findings, none of them "
        "decides the check");
    fflush(stdout);
}
#endif
