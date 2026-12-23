/* XANA: 12-20-2026 SQLite's file code, as this compiler built it (Claude).
   Included by check35x.c.
   The game's database lives in memory, and so did everything else in the
   console check until Buildkite #46: no build of this library had opened a
   file before. The cross-save archive is one (XANA: 12-23-2026 (Claude)
   these three lines said "until now" and "will be"). This section runs, on
   a small database file beside the executable, the calls that the archive needs:
   a file name beyond ASCII, a memory image deserialized into an attached
   schema, a transaction that copies rows from the image into the file, a
   second connection that meets a lock, the clock, and the file's first
   bytes read through the connection's own handle.
   Every line begins with "file ", and no line uses the words that MSBuild
   reads as a diagnostic.
   C89, no Windows header: GCC compiles it too (tests/test_sqlite_serialize.py).
   The file and its journal are deleted before and after, through SQLite's
   own file layer, which knows the name's encoding. */
/* XANA: 12-21-2026 The archive file (Claude)
   Until Buildkite #46 a result other than the expected one was printed and
   never fatal. Both Windows builders showed every line as expected there,
   so each line is now followed by a check of what it printed (FILE_CHECK):
   a result other than the expected one ends the section and, through CHECK
   in check35x.c, the program, after the connections are closed and the
   files deleted. What differs between Windows and the host is checked
   only as far as the two agree: the layer's name is one of two, the clock
   gives a date and a time, the wait is half the timeout or more. The
   length of the folder's name and the system's own number for a failed
   open are printed and not checked.
   New since #46 are the calls that the archive and its reader make and no
   build of this library has run on a file: the first bytes before any
   statement, the file layer asked what exists, triggers and views switched
   off, the rows a statement changed, autocommit, keys of two columns and a
   deferred one, UNIQUE, ON CONFLICT, a LEFT JOIN out of the image, text of
   2, 3 and 4 bytes a character, a reader that opens without CREATE and
   reads while the other connection writes, query_only, sums by group, and
   how long the busy timeout waits. */
/* XANA: 12-21-2026 The archive file (Claude) */
/* XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
   One line more, for a read that the game's own connection makes since
   that day and no build of this library has run: NOT IN with a subquery
   ("the lowest key that another table lacks"). */
/* XANA: 12-21-2026 First contacts in the game's database (Claude)
   Three lines more (file_contact), for the shape of the command that writes
   the first contact of two participants: a row taken from a SELECT over a
   join, with a conflict clause that does nothing, into a STRICT table with
   a key of two columns and two foreign keys, where foreign keys are on. */
/* XANA: 12-21-2026 Eliminations in the game's database (Claude)
   One line more, for the read that the game makes before it records a
   death: NOT EXISTS with a subquery that names the outer row, and BETWEEN
   ("a row in a range that no later row follows"). */
/* XANA: 12-21-2026 The archive file (Claude)
   Ten lines more (file_record), for what the write to the archive and its
   record hash do and no line above has: sqlite3_column_int64 for a number
   beyond 32 bits, split into two halves by a shift, as the hash takes an
   integer; sqlite3_column_bytes; the hash's arithmetic, 64-bit FNV-1a in two
   halves of 32 bits; PRAGMA table_info, by which the DLL tells an archive's
   tables from other tables; and six shapes of statement: the highest key
   of several tables, the difference of two counts with a bound number, CASE
   with EXISTS, a copy with CASE over a CROSS JOIN and a LEFT JOIN, an UPDATE
   from a subquery of the image, and rows read in the order of their key up
   to a bound number. */
/* XANA: 12-21-2026 The first bytes under another connection's lock (Claude)
   Three lines more, in file_experiment where the second connection has met
   the first one's lock: the file's first bytes read through the second
   connection's handle while the first holds the write lock, the first then
   taking the file exclusively, and the same read under that lock. The lines
   above read the first bytes only while nobody holds a lock; the archive
   reads them beside whatever program has the file open. */
/* XANA: 12-23-2026 The seed and the debug copy (Claude)
   Nine lines more (file_seed), for the reader of the archive and for the
   debug copy of a game's database, which Build B brings: see there. */
#ifndef CHECK_FILE_H
#define CHECK_FILE_H
#include <stdio.h>
#include <string.h>
#include "sqlite3.h"

/* "check35x-" e-acute, a CJK character, ".sqlite", as UTF-8 */
#define FILE_NAME "check35x-\xC3\xA9\xE6\x96\x87.sqlite"
#define FILE_APPLICATION_ID 1097089910
#define FILE_WAIT_MS 200
/* XANA: 12-21-2026 The archive file (Claude) */
/* A second name of that kind, for a file that is never made */
#define FILE_NAME_NONE "check35x-none-\xC3\xA9\xE6\x96\x87.sqlite"
/* XANA: 12-23-2026 (Claude) A third, for the copy of an image (file_seed) */
#define FILE_NAME_COPY "check35x-copy-\xC3\xA9\xE6\x96\x87.sqlite"
/* e-acute, the euro sign, U+10348 and "z" as UTF-8: 2, 3, 4 bytes and 1 */
#define FILE_TEXT "\xC3\xA9\xE2\x82\xAC\xF0\x90\x8D\x88z"
#define FILE_TEXT_BYTES 10
#define FILE_TEXT_CHARACTERS 4
/* The game of the image, as SQL */
#define FILE_GAME "'0123456789abcdef'"
/* What file_header says about this section's file once the image's rows are
   in it: three pages of 4096 bytes, SQLite's magic, a rollback journal (1/1;
   WAL would be 2/2), UTF-8 (bytes 56 to 59 are 0, 0, 0, 1), and the number */
#define FILE_HEAD "bytes=12288 magic=yes write/read version=1/1 encoding=1 " \
    "application_id=1097089910"

/* The line printed last, without "file ", for file_failed. */
static char file_last[512];

/* Says which check did not hold, as CHECK of check35x.c does. It names this
   file, because the line numbers of the two files overlap, and repeats the
   line printed last: the Windows build shows what the program printed only
   if the program passes. Returns 1. */
static int file_failed(int line, const char *check)
{
    fprintf(stderr, "SQLite check failed at line %d of check-file.h: %s\n"
        "  after the line: file %s\n", line, check, file_last);
    return 1;
}

/* For a function that has "int failed = 0;" and ends with "finish:", where
   it gives back what it took and returns failed. */
#define FILE_CHECK(x) do { if (!(x)) { \
    failed = file_failed(__LINE__, #x); \
    goto finish; \
} } while (0)
/* The same after "finish:", for the steps that run in any case. It does not
   leave, and it keeps quiet once a check has not held. */
#define FILE_ALSO(x) do { if (!failed && !(x)) \
    failed = file_failed(__LINE__, #x); \
} while (0)
/* XANA: 12-21-2026 The archive file (Claude) */

static void file_say(const char *what, int rc, const char *more)
{
    sprintf(file_last, "%.80s: rc=%d %.400s", what, rc, more); /* XANA: 12-21-2026 The archive file (Claude) */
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

/* XANA: 12-21-2026 The archive file (Claude) */
/* The same for "can be read and written". An empty file can, though
   file_exists says 0 for it: this is what tells an empty file from none. */
static int file_writable(sqlite3_vfs *vfs, const char *path)
{
    int found = 0;
    if (vfs->xAccess(vfs, path, SQLITE_ACCESS_READWRITE, &found) != SQLITE_OK)
        return -1;
    return found ? 1 : 0;
}

/* Milliseconds by the file layer's clock, the one behind datetime('now');
   0 if the layer has none. */
static sqlite3_int64 file_now(sqlite3_vfs *vfs)
{
    sqlite3_int64 now = 0;
    if (vfs->iVersion >= 2 && vfs->xCurrentTimeInt64 != 0)
        vfs->xCurrentTimeInt64(vfs, &now);
    return now;
}

/* Switches one of the connection's settings off and asks what it is then:
   0, or -1 if SQLite does not answer. */
static int file_off(sqlite3 *db, int setting)
{
    int set = -1, now = -1;
    if (sqlite3_db_config(db, setting, 0, &set) != SQLITE_OK
        || sqlite3_db_config(db, setting, -1, &now) != SQLITE_OK)
        return -1;
    return now;
}

/* The first column of the first row, as a number; -1 if there is no row or
   the statement does not run. */
static int file_number(sqlite3 *db, const char *sql)
{
    sqlite3_stmt *s = 0;
    int number = -1;
    if (sqlite3_prepare_v2(db, sql, -1, &s, 0) == SQLITE_OK
        && sqlite3_step(s) == SQLITE_ROW)
        number = sqlite3_column_int(s, 0);
    sqlite3_finalize(s);
    return number;
}
/* XANA: 12-21-2026 The archive file (Claude) */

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
        /* XANA: 12-21-2026 The archive file (Claude) The encoding is all of
           bytes 56 to 59 now, as the archive tests it; it was byte 59. */
        (int)head[18], (int)head[19],
        (int)(((unsigned long)head[56] << 24) | ((unsigned long)head[57] << 16) |
        ((unsigned long)head[58] << 8) | (unsigned long)head[59]),
        /* XANA: 12-21-2026 The archive file (Claude) */
        (int)(((unsigned long)head[68] << 24) | ((unsigned long)head[69] << 16) |
        ((unsigned long)head[70] << 8) | (unsigned long)head[71]));
    return rc;
}

/* XANA: 12-21-2026 The archive file (Claude) */
/* Writes a participant's name. A second name for the same participant takes
   the place of the first (ON CONFLICT with the two columns of the key). */
static int file_name(sqlite3 *db, int id, const char *name)
{
    sqlite3_stmt *s = 0;
    int rc = sqlite3_prepare_v2(db,
        "INSERT INTO main.Participant (szGameID, iParticipantID, szName) "
        "VALUES (" FILE_GAME ", ?1, ?2) "
        "ON CONFLICT (szGameID, iParticipantID) DO UPDATE "
        "SET szName = excluded.szName;", -1, &s, 0);
    if (rc == SQLITE_OK)
        rc = sqlite3_bind_int(s, 1, id);
    if (rc == SQLITE_OK)
        rc = sqlite3_bind_text(s, 2, name, -1, SQLITE_STATIC);
    if (rc == SQLITE_OK)
        rc = sqlite3_step(s);
    sqlite3_finalize(s);
    return rc == SQLITE_DONE ? SQLITE_OK : rc;
}

/* What the archive's tables rely on, in the file, on the connection that has
   foreign keys on: a UNIQUE column, both forms of ON CONFLICT, the number of
   rows a statement changed, a key of two columns that is checked with the
   statement and one that waits for the COMMIT, a table WITHOUT ROWID. */
static int file_keys(sqlite3 *a)
{
    char said[400];
    int rc, more, extended, changes, rows, state, failed = 0;
    rc = sqlite3_exec(a,
        "CREATE TABLE main.Arrival (iArchiveID INTEGER PRIMARY KEY, "
        "szGameID TEXT NOT NULL UNIQUE REFERENCES Game (szGameID));"
        "CREATE TABLE main.Participant (szGameID TEXT NOT NULL "
        "REFERENCES Game (szGameID), iParticipantID INTEGER NOT NULL, "
        "szName TEXT, PRIMARY KEY (szGameID, iParticipantID)) WITHOUT ROWID;",
        0, 0, 0);
    if (rc == SQLITE_OK)
        rc = sqlite3_exec(a,
            "CREATE TABLE main.WarSide (szGameID TEXT NOT NULL, "
            "iWarID INTEGER NOT NULL, iParticipantID INTEGER NOT NULL, "
            "iUtility INTEGER, PRIMARY KEY (szGameID, iWarID, iParticipantID), "
            "FOREIGN KEY (szGameID, iWarID) REFERENCES War (szGameID, iWarID), "
            "FOREIGN KEY (szGameID, iParticipantID) REFERENCES Participant "
            "(szGameID, iParticipantID) DEFERRABLE INITIALLY DEFERRED) "
            "WITHOUT ROWID;", 0, 0, 0);
    state = file_number(a, "PRAGMA foreign_keys;");
    sprintf(said, "foreign_keys=%d (expected 1)", state);
    file_say("three more tables", rc, said);
    FILE_CHECK(rc == SQLITE_OK && state == 1);
    /* The order in which games arrive, and no game twice */
    rc = sqlite3_exec(a, "INSERT INTO main.Arrival (szGameID) "
        "VALUES (" FILE_GAME ");", 0, 0, 0);
    changes = sqlite3_changes(a);
    more = sqlite3_exec(a, "INSERT INTO main.Arrival (szGameID) "
        "VALUES (" FILE_GAME ");", 0, 0, 0);
    extended = sqlite3_extended_errcode(a);
    sprintf(said, "changes=%d, the same value again: rc=%d extended=%d "
        "(expected 1, 19, 2067)", changes, more, extended);
    file_say("a UNIQUE column", rc, said);
    FILE_CHECK(rc == SQLITE_OK && changes == 1 && more == SQLITE_CONSTRAINT
        && extended == SQLITE_CONSTRAINT_UNIQUE);
    rc = sqlite3_exec(a, "INSERT INTO main.Arrival (szGameID) "
        "VALUES (" FILE_GAME ") ON CONFLICT DO NOTHING;", 0, 0, 0);
    changes = sqlite3_changes(a);
    rows = file_number(a, "SELECT count(*) FROM main.Arrival;");
    sprintf(said, "changes=%d rows=%d (expected 0, 1)", changes, rows);
    file_say("ON CONFLICT DO NOTHING", rc, said);
    FILE_CHECK(rc == SQLITE_OK && changes == 0 && rows == 1);
    /* Two names for participant 0, the second one beyond ASCII */
    rc = file_name(a, 0, "first");
    if (rc == SQLITE_OK)
        rc = file_name(a, 0, FILE_TEXT);
    changes = sqlite3_changes(a);
    rows = file_number(a, "SELECT count(*) FROM main.Participant;");
    more = file_number(a, "SELECT count(*) FROM main.Participant "
        "WHERE szName = 'first';");
    sprintf(said, "changes=%d rows=%d rows with the first name=%d "
        "(expected 1, 1, 0)", changes, rows, more);
    file_say("ON CONFLICT DO UPDATE", rc, said);
    FILE_CHECK(rc == SQLITE_OK && changes == 1 && rows == 1 && more == 0);
    /* A second participant, and what a war was worth to a side. Then, inside
       a transaction: war 7 is not there, and that key is checked with the
       statement. */
    rc = file_name(a, 1, "second");
    if (rc == SQLITE_OK)
        rc = sqlite3_exec(a, "INSERT INTO main.WarSide VALUES "
            "(" FILE_GAME ", 0, 0, 40), (" FILE_GAME ", 1, 0, -55), "
            "(" FILE_GAME ", 1, 1, 25); BEGIN IMMEDIATE;", 0, 0, 0);
    more = sqlite3_exec(a, "INSERT INTO main.WarSide VALUES "
        "(" FILE_GAME ", 7, 0, 1);", 0, 0, 0);
    extended = sqlite3_extended_errcode(a);
    sprintf(said, "a row that breaks it: rc=%d extended=%d "
        "(expected 19, 787)", more, extended);
    file_say("a foreign key of two columns", rc, said);
    FILE_CHECK(rc == SQLITE_OK && more == SQLITE_CONSTRAINT
        && extended == SQLITE_CONSTRAINT_FOREIGNKEY);
    /* Participant 2 is not there either, but that key waits */
    rc = sqlite3_exec(a, "INSERT INTO main.WarSide VALUES "
        "(" FILE_GAME ", 0, 2, 8);", 0, 0, 0);
    more = sqlite3_exec(a, "COMMIT;", 0, 0, 0);
    extended = sqlite3_extended_errcode(a);
    state = sqlite3_get_autocommit(a);
    sprintf(said, "for a row that breaks it, commit: rc=%d extended=%d "
        "autocommit=%d (expected 0, 19, 787, 0)", more, extended, state);
    file_say("a deferred foreign key", rc, said);
    FILE_CHECK(rc == SQLITE_OK && more == SQLITE_CONSTRAINT
        && extended == SQLITE_CONSTRAINT_FOREIGNKEY && state == 0);
    rc = file_name(a, 2, "third");
    if (rc == SQLITE_OK)
        rc = sqlite3_exec(a, "COMMIT;", 0, 0, 0);
    state = sqlite3_get_autocommit(a);
    rows = file_number(a, "SELECT count(*) FROM main.WarSide;");
    sprintf(said, "autocommit=%d rows=%d (expected 1, 4)", state, rows);
    file_say("commit once the parent row is there", rc, said);
    FILE_CHECK(rc == SQLITE_OK && state == 1 && rows == 4);
    rc = sqlite3_exec(a, "SELECT rowid FROM main.Participant;", 0, 0, 0);
    more = sqlite3_exec(a, "SELECT rowid FROM main.Arrival;", 0, 0, 0);
    sprintf(said, "for its rowid, and rc=%d in a table that has one "
        "(expected 1, 0)", more);
    file_say("a table WITHOUT ROWID", rc, said);
    FILE_CHECK(rc == SQLITE_ERROR && more == SQLITE_OK);
finish:
    return failed;
}

/* The name that file_keys bound as UTF-8, read by the other connection. */
static int file_utf8(sqlite3 *b)
{
    sqlite3_stmt *s = 0;
    const unsigned char *text;
    char said[400];
    int rc, bytes = -1, characters = -1, same = 0, failed = 0;
    rc = sqlite3_prepare_v2(b, "SELECT szName, length(szName) FROM Participant "
        "WHERE iParticipantID = 0 AND typeof(szName) = 'text';", -1, &s, 0);
    if (rc == SQLITE_OK)
        rc = sqlite3_step(s);
    if (rc == SQLITE_ROW) {
        text = sqlite3_column_text(s, 0);
        bytes = sqlite3_column_bytes(s, 0);
        characters = sqlite3_column_int(s, 1);
        same = text != 0 && bytes == FILE_TEXT_BYTES
            && memcmp(text, FILE_TEXT, FILE_TEXT_BYTES) == 0;
        rc = SQLITE_OK;
    }
    sqlite3_finalize(s);
    sprintf(said, "bytes=%d characters=%d same bytes=%d (expected %d, %d, 1)",
        bytes, characters, same, FILE_TEXT_BYTES, FILE_TEXT_CHARACTERS);
    file_say("text of 2, 3 and 4 bytes a character", rc, said);
    FILE_CHECK(rc == SQLITE_OK && same == 1
        && characters == FILE_TEXT_CHARACTERS
        && (int)sizeof(FILE_TEXT) == FILE_TEXT_BYTES + 1);
finish:
    return failed;
}

/* A trigger and a view that another program put into the file. The first
   connection has both switched off (file_off) and runs neither; the second
   one, which has not, shows that they are there and work. */
static int file_switches(sqlite3 *a, sqlite3 *b)
{
    char said[400];
    int rc, notes, rows, known, refused, failed = 0;
    rc = sqlite3_exec(b,
        "CREATE TABLE main.Note (szText TEXT);"
        "CREATE TRIGGER main.NoteWar AFTER INSERT ON War BEGIN "
        "INSERT INTO Note VALUES ('war ' || new.iWarID); END;"
        "CREATE VIEW main.WarView AS SELECT iWarID FROM War;", 0, 0, 0);
    file_say("second connection adds a trigger and a view", rc, "");
    FILE_CHECK(rc == SQLITE_OK);
    rc = sqlite3_exec(a, "INSERT INTO main.War (szGameID, iWarID, iTurn) "
        "VALUES (" FILE_GAME ", 2, 130);", 0, 0, 0);
    notes = file_number(a, "SELECT count(*) FROM main.Note;");
    sprintf(said, "notes=%d (expected 0)", notes);
    file_say("a row where triggers are off", rc, said);
    FILE_CHECK(rc == SQLITE_OK && notes == 0);
    known = file_number(a, "SELECT count(*) FROM main.sqlite_schema "
        "WHERE type = 'view' AND name = 'WarView';");
    rc = sqlite3_exec(a, "SELECT iWarID FROM main.WarView;", 0, 0, 0);
    refused = strstr(sqlite3_errmsg(a), "prohibited") != 0;
    sprintf(said, "known=%d refused as prohibited=%d (expected 1, 1, 1)",
        known, refused);
    file_say("a view where views are off", rc, said);
    FILE_CHECK(rc == SQLITE_ERROR && known == 1 && refused == 1);
    rc = sqlite3_exec(b, "INSERT INTO main.War (szGameID, iWarID, iTurn) "
        "VALUES (" FILE_GAME ", 3, 140);", 0, 0, 0);
    notes = file_number(b, "SELECT count(*) FROM Note WHERE szText = 'war 3';");
    rows = file_number(b, "SELECT count(*) FROM WarView;");
    sprintf(said, "notes=%d rows in the view=%d (expected 1, 4)", notes, rows);
    file_say("the same where both are on", rc, said);
    FILE_CHECK(rc == SQLITE_OK && notes == 1 && rows == 4);
finish:
    return failed;
}

/* XANA: 12-21-2026 First contacts in the game's database (Claude) */
/* The shape of the game's command for the first contact of two participants
   (CvSQLCommand.cpp, SQLCOMMAND_CONTACT_ADD), which no statement of this
   check or of the game has had so far: an INSERT that takes its row from a
   SELECT over a join, with a conflict clause that does nothing, into a
   STRICT table with a primary key of two columns and two foreign keys, on
   the connection that enforces foreign keys. The two sides are given as
   slots; who holds a slot is the highest id with that slot: 0 holds slot 0,
   2 holds slot 1, 3 holds slot 3, and nobody holds slot 7. The game's
   database is in memory and this one is a file; the statement is compiled
   to the same steps for both. */
static int file_contact(sqlite3 *a)
{
    static const char add[] =
        "INSERT INTO main.Met (iLowID, iHighID, iTurn, bFlag) "
        "SELECT min(x.iHolderID, y.iHolderID), max(x.iHolderID, y.iHolderID), "
        "?3, ?4 FROM main.Holder AS x, main.Holder AS y "
        "WHERE x.iHolderID = (SELECT max(iHolderID) FROM main.Holder "
        "WHERE iSlot = ?1) "
        "AND y.iHolderID = (SELECT max(iHolderID) FROM main.Holder "
        "WHERE iSlot = ?2) "
        "AND x.iHolderID <> y.iHolderID "
        "ON CONFLICT (iLowID, iHighID) DO NOTHING;";
    /* Slot, slot, turn, flag: a pair; the same pair again, in either order;
       a slot that nobody holds; one slot twice; a turn and a flag that the
       table does not take; another pair, the higher slot first. */
    static const int sides[8][4] = {
        {0, 1, 5, 0}, {0, 1, 9, 1}, {1, 0, 9, 1}, {0, 7, 9, 0},
        {1, 1, 9, 0}, {0, 1, -1, 0}, {0, 3, 7, 2}, {3, 0, 7, 1}
    };
    sqlite3_stmt *s = 0;
    char said[400], value[80];
    int step[8], changed[8], extended[8];
    int rc, more, i, j, failed = 0;
    rc = sqlite3_exec(a,
        "CREATE TABLE main.Holder (iHolderID INTEGER NOT NULL PRIMARY KEY, "
        "iSlot INTEGER NOT NULL) STRICT;"
        "CREATE INDEX main.HolderSlot ON Holder (iSlot, iHolderID);"
        "CREATE TABLE main.Met ("
        "iLowID INTEGER NOT NULL REFERENCES Holder (iHolderID), "
        "iHighID INTEGER NOT NULL REFERENCES Holder (iHolderID) "
        "CHECK (iHighID > iLowID), "
        "iTurn INTEGER NOT NULL CHECK (iTurn >= 0), "
        "bFlag INTEGER NOT NULL CHECK (bFlag IN (0, 1)), "
        "PRIMARY KEY (iLowID, iHighID)) STRICT;"
        "INSERT INTO main.Holder VALUES (0, 0), (1, 1), (2, 1), (3, 3);",
        0, 0, 0);
    /* The foreign keys are enforced: holder 9 is not there */
    more = sqlite3_exec(a, "INSERT INTO main.Met VALUES (0, 9, 1, 0);", 0, 0, 0);
    extended[0] = sqlite3_extended_errcode(a);
    sprintf(said, "a pair with a holder who is not there: rc=%d extended=%d "
        "(expected 19, 787)", more, extended[0]);
    file_say("two STRICT tables, one with a key of two columns", rc, said);
    FILE_CHECK(rc == SQLITE_OK && more == SQLITE_CONSTRAINT
        && extended[0] == SQLITE_CONSTRAINT_FOREIGNKEY);
    /* Each of the eight: what the step says (101: done; 19: refused), how
       many rows it wrote, and for a refusal which rule of the table it was
       (275: a CHECK). The conflict clause covers the key alone. */
    rc = sqlite3_prepare_v2(a, add, -1, &s, 0);
    for (i = 0; i < 8; i++) {
        step[i] = changed[i] = extended[i] = -1;
        if (rc != SQLITE_OK)
            continue;
        for (j = 0; j < 4; j++)
            sqlite3_bind_int(s, j + 1, sides[i][j]);
        step[i] = sqlite3_step(s);
        if (step[i] == SQLITE_DONE)
            changed[i] = sqlite3_changes(a);
        else extended[i] = sqlite3_extended_errcode(a);
        sqlite3_reset(s);
    }
    more = sqlite3_finalize(s); /* (what the last step said, if not "done") */
    sprintf(said, "steps=%d %d %d %d %d %d %d %d rows=%d %d %d %d %d %d "
        "kept out by=%d %d", step[0], step[1], step[2], step[3], step[4],
        step[5], step[6], step[7], changed[0], changed[1], changed[2],
        changed[3], changed[4], changed[7], extended[5], extended[6]);
    file_say("a row from a SELECT over a join, ON CONFLICT DO NOTHING", rc, said);
    FILE_CHECK(rc == SQLITE_OK && more == SQLITE_OK
        && strcmp(said, "steps=101 101 101 101 101 19 19 101 "
        "rows=1 0 0 0 0 1 kept out by=275 275") == 0);
    file_text(a, "SELECT count(*) || ' pairs: ' || group_concat(iLowID || '-' "
        "|| iHighID || ' turn ' || iTurn || ' flag ' || bFlag, ', ') "
        "FROM (SELECT * FROM main.Met ORDER BY iLowID, iHighID);", value, 80);
    more = sqlite3_get_autocommit(a);
    sprintf(said, "%.60s, autocommit=%d (expected 2 pairs: 0-2 turn 5 flag 0, "
        "0-3 turn 7 flag 1, and 1)", value, more);
    file_say("the pairs in the table", 0, said);
    FILE_CHECK(strcmp(value, "2 pairs: 0-2 turn 5 flag 0, 0-3 turn 7 flag 1") == 0
        && more == 1);
finish:
    return failed;
}
/* XANA: 12-21-2026 First contacts in the game's database (Claude) */

/* What the archive's reader does, with the second connection, which was
   opened without CREATE: opening a file that is not there fails and makes
   none; it reads while the first connection writes; under query_only it
   cannot write; it keeps what a sort needs in memory and sums by group. */
static int file_reader(sqlite3_vfs *vfs, const char *none, sqlite3 *a, sqlite3 *b)
{
    static const int expected[3][4] = {
        {0, 2, -15, 5}, {1, 1, 25, 87}, {2, 1, 8, 5}
    };
    sqlite3 *c = 0;
    sqlite3_stmt *s = 0;
    char said[400], value[2][80];
    int got[3][4];
    int rc, i, number, exists, writable, during, after, only, store;
    int rows = 0, integers = 1, failed = 0;
    /* The system's own number is whatever its last call left by the time
       SQLite asks (on Windows that follows a look for the message's text),
       so it is printed and not checked. */
    rc = sqlite3_open_v2(none, &c, SQLITE_OPEN_READWRITE, 0);
    number = c != 0 ? sqlite3_system_errno(c) : 0;
    sqlite3_close(c);
    exists = file_exists(vfs, none);
    writable = file_writable(vfs, none);
    sprintf(said, "exists=%d writable=%d afterwards (expected 14, 0, 0), "
        "system errno=%d", exists, writable, number);
    file_say("open without CREATE what is not there", rc, said);
    FILE_CHECK(rc == SQLITE_CANTOPEN && exists == 0 && writable == 0);
    rc = sqlite3_exec(a, "BEGIN IMMEDIATE;"
        "INSERT INTO main.War (szGameID, iWarID, iTurn) "
        "VALUES (" FILE_GAME ", 4, 150);", 0, 0, 0);
    during = file_number(b, "SELECT count(*) FROM War;");
    if (rc == SQLITE_OK)
        rc = sqlite3_exec(a, "COMMIT;", 0, 0, 0);
    after = file_number(b, "SELECT count(*) FROM War;");
    sprintf(said, "wars=%d before its commit, %d after (expected 4, 5)",
        during, after);
    file_say("read while the first connection writes", rc, said);
    FILE_CHECK(rc == SQLITE_OK && during == 4 && after == 5);
    rc = sqlite3_exec(b, "PRAGMA query_only = ON;", 0, 0, 0);
    if (rc == SQLITE_OK)
        rc = sqlite3_exec(b, "INSERT INTO main.War (szGameID, iWarID, iTurn) "
            "VALUES (" FILE_GAME ", 5, 160);", 0, 0, 0);
    only = file_number(b, "PRAGMA query_only;");
    after = file_number(b, "SELECT count(*) FROM War;");
    sprintf(said, "query_only=%d wars=%d (expected 8, 1, 5)", only, after);
    file_say("a write under query_only", rc, said);
    FILE_CHECK(rc == SQLITE_READONLY && only == 1 && after == 5);
    /* The sums of the seed: per participant the number of sides, what they
       were worth, and the first turn of a war. */
    memset(got, 0, sizeof(got));
    rc = sqlite3_exec(b, "PRAGMA temp_store = MEMORY;", 0, 0, 0);
    store = file_number(b, "PRAGMA temp_store;");
    if (rc == SQLITE_OK)
        rc = sqlite3_prepare_v2(b,
            "SELECT s.iParticipantID, count(*), sum(s.iUtility), min(w.iTurn) "
            "FROM WarSide AS s JOIN War AS w "
            "ON w.szGameID = s.szGameID AND w.iWarID = s.iWarID "
            "GROUP BY s.iParticipantID ORDER BY s.iParticipantID;", -1, &s, 0);
    while (rc == SQLITE_OK && sqlite3_step(s) == SQLITE_ROW) {
        for (i = 0; i < 4 && rows < 3; i++) {
            if (sqlite3_column_type(s, i) != SQLITE_INTEGER)
                integers = 0;
            got[rows][i] = sqlite3_column_int(s, i);
        }
        rows++;
    }
    i = sqlite3_finalize(s); /* (what the last step said, if not "done") */
    if (rc == SQLITE_OK)
        rc = i;
    sprintf(said, "temp_store=%d rows=%d integers=%d, %d: %d %d %d, "
        "%d: %d %d %d, %d: %d %d %d (expected 2, 3, 1, 0: 2 -15 5, "
        "1: 1 25 87, 2: 1 8 5)", store, rows, integers,
        got[0][0], got[0][1], got[0][2], got[0][3],
        got[1][0], got[1][1], got[1][2], got[1][3],
        got[2][0], got[2][1], got[2][2], got[2][3]);
    file_say("sums by group", rc, said);
    FILE_CHECK(rc == SQLITE_OK && store == 2 && rows == 3 && integers == 1
        && memcmp(&got[0][0], &expected[0][0], sizeof(expected)) == 0);
    file_text(b, "PRAGMA integrity_check;", value[0], 80);
    file_text(b, "PRAGMA foreign_key_check;", value[1], 80);
    sprintf(said, "integrity %.40s, foreign keys \"%.40s\" "
        "(expected ok, \"(no row)\")", value[0], value[1]);
    file_say("the file in the end", 0, said);
    FILE_CHECK(strcmp(value[0], "ok") == 0 && strcmp(value[1], "(no row)") == 0);
finish:
    return failed;
}
/* XANA: 12-21-2026 The archive file (Claude) */

/* XANA: 12-21-2026 The archive file (Claude) */
/* 64-bit FNV-1a of a text, in two halves of 32 bits, as CvDatabaseManager.cpp
   computes the record hash of an archived game (feedByte): 16 hexadecimal
   digits. unsigned long has 32 bits or more; the masks cut it to 32. */
static void file_fnv64(const char *text, char *out)
{
    unsigned long high = 0xcbf29ce4UL, low = 0x84222325UL, x, a, b;
    size_t i;
    for (i = 0; text[i] != 0; i++) {
        x = (low ^ (unsigned long)(unsigned char)text[i]) & 0xffffffffUL;
        a = (x & 0xffffUL) * 0x1b3UL;
        b = ((x >> 16) & 0xffffUL) * 0x1b3UL + (a >> 16);
        low = ((b & 0xffffUL) << 16) | (a & 0xffffUL);
        high = (high * 0x1b3UL + (b >> 16) + (x << 8)) & 0xffffffffUL;
    }
    sprintf(out, "%08lx%08lx", high, low);
}

/* The first column of the first row for one bound number; -99 if there is
   no row or the statement does not run. */
static int file_number_for(sqlite3 *db, const char *sql, int bound)
{
    sqlite3_stmt *s = 0;
    int number = -99;
    if (sqlite3_prepare_v2(db, sql, -1, &s, 0) == SQLITE_OK
        && sqlite3_bind_int(s, 1, bound) == SQLITE_OK
        && sqlite3_step(s) == SQLITE_ROW)
        number = sqlite3_column_int(s, 0);
    sqlite3_finalize(s);
    return number;
}

/* What the write to the archive and the record hash of an archived game do
   (CvDatabaseManager.cpp, CvArchiveDatabaseSchema.h) and no line above has.
   The first connection, with the image attached as "game". By now the
   file's table War has wars 0 to 4 and Participant has 0 to 2; in the image
   war 0 is of turn 5 and has no end, war 1 is of turn 87 and ended on turn
   120, and the game is on turn 210. */
static int file_record(sqlite3 *a)
{
    sqlite3_stmt *s = 0;
    sqlite3_int64 wide;
    const unsigned char *text;
    char said[400], hash[3][20], value[200];
    unsigned long half[4];
    int rc, i, more, type = -1, bytes[3], number[4], rows = 0, last = -1;
    int failed = 0;
    /* A number beyond 32 bits, as the hash takes an integer: all 64 bits, in
       two halves. 1099511628211 is 2^40 + 435; -8589934597 is -(2^33) - 5,
       whose two halves are 2^32 - 3 and 2^32 - 5. */
    half[0] = half[1] = half[2] = half[3] = 0;
    rc = sqlite3_prepare_v2(a, "SELECT 1099511628211, -8589934597;", -1, &s, 0);
    if (rc == SQLITE_OK && sqlite3_step(s) == SQLITE_ROW) {
        type = sqlite3_column_type(s, 0);
        for (i = 0; i < 2; i++) {
            wide = sqlite3_column_int64(s, i);
            half[2 * i] = (unsigned long)(((sqlite3_uint64)wide >> 32) & 0xffffffffUL);
            half[2 * i + 1] = (unsigned long)((sqlite3_uint64)wide & 0xffffffffUL);
        }
    }
    more = sqlite3_finalize(s);
    s = 0;
    sprintf(said, "type=%d halves=%lu %lu, %lu %lu "
        "(expected 1, 256 435, 4294967293 4294967291)", type,
        half[0], half[1], half[2], half[3]);
    file_say("a number beyond 32 bits", rc, said);
    FILE_CHECK(rc == SQLITE_OK && more == SQLITE_OK && strcmp(said,
        "type=1 halves=256 435, 4294967293 4294967291 "
        "(expected 1, 256 435, 4294967293 4294967291)") == 0);
    /* How many bytes a text has: the name beyond ASCII that file_keys
       stored, an empty text, and 16 digits. */
    bytes[0] = bytes[1] = bytes[2] = -1;
    rc = sqlite3_prepare_v2(a, "SELECT szName, '', '0123456789abcdef' "
        "FROM main.Participant WHERE iParticipantID = 0;", -1, &s, 0);
    if (rc == SQLITE_OK && sqlite3_step(s) == SQLITE_ROW) {
        for (i = 0; i < 3; i++) {
            text = sqlite3_column_text(s, i);
            if (text != 0 && sqlite3_column_type(s, i) == SQLITE_TEXT)
                bytes[i] = sqlite3_column_bytes(s, i);
        }
    }
    more = sqlite3_finalize(s);
    s = 0;
    sprintf(said, "bytes=%d %d %d (expected %d, 0, 16)", bytes[0], bytes[1],
        bytes[2], FILE_TEXT_BYTES);
    file_say("the bytes of a text", rc, said);
    FILE_CHECK(rc == SQLITE_OK && more == SQLITE_OK
        && bytes[0] == FILE_TEXT_BYTES && bytes[1] == 0 && bytes[2] == 16);
    /* The hash's arithmetic, with the published values of FNV-1a for an
       empty text, "a" and "foobar". */
    file_fnv64("", hash[0]);
    file_fnv64("a", hash[1]);
    file_fnv64("foobar", hash[2]);
    sprintf(said, "%.16s %.16s %.16s (expected cbf29ce484222325 "
        "af63dc4c8601ec8c 85944171f73967e8)", hash[0], hash[1], hash[2]);
    file_say("the record hash of three texts", 0, said);
    FILE_CHECK(strcmp(hash[0], "cbf29ce484222325") == 0
        && strcmp(hash[1], "af63dc4c8601ec8c") == 0
        && strcmp(hash[2], "85944171f73967e8") == 0);
    /* The columns of a table, by which the DLL knows an archive's tables:
       name, type, whether NULL is refused, and the place in the key. */
    value[0] = 0;
    rc = sqlite3_prepare_v2(a, "PRAGMA main.table_info(War);", -1, &s, 0);
    while (rc == SQLITE_OK && sqlite3_step(s) == SQLITE_ROW) {
        text = sqlite3_column_text(s, 1);
        sprintf(value + strlen(value), "%s%.20s %.10s %d %d", rows ? ", " : "",
            text != 0 ? (const char *)text : "?",
            (const char *)sqlite3_column_text(s, 2),
            sqlite3_column_int(s, 3), sqlite3_column_int(s, 5));
        rows++;
    }
    more = sqlite3_finalize(s);
    s = 0;
    sprintf(said, "columns=%d: %.150s", rows, value);
    file_say("the columns of a table", rc, said);
    FILE_CHECK(rc == SQLITE_OK && more == SQLITE_OK && strcmp(said,
        "columns=4: szGameID TEXT 1 1, iWarID INTEGER 1 2, iTurn INTEGER 0 0, "
        "iEndTurn INTEGER 0 0") == 0);
    /* The highest key that any of several tables holds, or 0: the number
       above it is a new game's. (No row of Arrival has a key below 0.) */
    number[0] = file_number(a, "SELECT max(0, "
        "ifnull((SELECT max(iWarID) FROM main.War), 0), "
        "ifnull((SELECT max(iParticipantID) FROM main.Participant), 0), "
        "ifnull((SELECT max(iArchiveID) FROM main.Arrival "
        "WHERE iArchiveID < 0), 0));");
    sprintf(said, "%d (expected 4)", number[0]);
    file_say("the highest key of several tables", 0, said);
    FILE_CHECK(number[0] == 4);
    /* The rows that the file has for a number against the rows that the
       image has under a condition: 1 and 0 against the image's 2 wars. */
    for (i = 0; i < 2; i++)
        number[i] = file_number_for(a, "SELECT "
            "(SELECT count(*) FROM main.Arrival WHERE iArchiveID = ?1) - "
            "(SELECT count(*) FROM game.Game AS g "
            "CROSS JOIN game.War AS w ON w.iTurn <= g.iTurn);", i == 0 ? 1 : 9);
    sprintf(said, "%d %d (expected -1, -2)", number[0], number[1]);
    file_say("the difference of two counts", 0, said);
    FILE_CHECK(number[0] == -1 && number[1] == -2);
    /* "0 if there is such a row, else how many rows lack one": war 7 has no
       end, so the wars without an end are counted (one), plus 10; war 1
       has an end. */
    for (i = 0; i < 2; i++)
        number[i] = file_number_for(a, "SELECT CASE WHEN EXISTS "
            "(SELECT 1 FROM game.WarEnd WHERE iWarID = ?1) THEN 0 ELSE "
            "(SELECT count(*) FROM game.War AS w WHERE NOT EXISTS "
            "(SELECT 1 FROM game.WarEnd AS e WHERE e.iWarID = w.iWarID)) "
            "+ 10 END;", i == 0 ? 7 : 1);
    sprintf(said, "%d %d (expected 11, 0)", number[0], number[1]);
    file_say("CASE with EXISTS", 0, said);
    FILE_CHECK(number[0] == 11 && number[1] == 0);
    /* The copy of the wars as the archive makes it: the image's wars up to
       the game's turn, as wars 10 and 11, with the end of a war only if it
       is not later than a bound turn (100: the end of turn 120 stays out).
       Then one of the two gets its end by an UPDATE from the image. */
    rc = sqlite3_prepare_v2(a,
        "INSERT INTO main.War (szGameID, iWarID, iTurn, iEndTurn) "
        "SELECT g.szGameID, w.iWarID + 10, w.iTurn, "
        "CASE WHEN e.iTurn <= ?1 THEN e.iTurn END "
        "FROM game.Game AS g "
        "CROSS JOIN game.War AS w ON w.iTurn <= g.iTurn "
        "LEFT JOIN game.WarEnd AS e ON e.iWarID = w.iWarID;", -1, &s, 0);
    if (rc == SQLITE_OK)
        rc = sqlite3_bind_int(s, 1, 100);
    if (rc == SQLITE_OK)
        rc = sqlite3_step(s);
    number[0] = sqlite3_changes(a);
    more = sqlite3_finalize(s);
    s = 0;
    file_text(a, "SELECT group_concat(iWarID || ' ' || iTurn || ' ' || "
        "quote(iEndTurn), ', ') FROM (SELECT * FROM main.War "
        "WHERE iWarID >= 10 ORDER BY iWarID);", value, 200);
    sprintf(said, "rows=%d: %.80s (expected 2: 10 5 NULL, 11 87 NULL)",
        number[0], value);
    file_say("a copy with CASE", rc == SQLITE_DONE ? 0 : rc, said);
    FILE_CHECK(rc == SQLITE_DONE && more == SQLITE_OK && number[0] == 2
        && strcmp(value, "10 5 NULL, 11 87 NULL") == 0);
    rc = sqlite3_prepare_v2(a, "UPDATE main.War SET iEndTurn = "
        "(SELECT e.iTurn FROM game.WarEnd AS e WHERE e.iWarID = 1) "
        "WHERE szGameID = " FILE_GAME " AND iWarID = ?1;", -1, &s, 0);
    if (rc == SQLITE_OK)
        rc = sqlite3_bind_int(s, 1, 11);
    if (rc == SQLITE_OK)
        rc = sqlite3_step(s);
    number[0] = sqlite3_changes(a);
    more = sqlite3_finalize(s);
    s = 0;
    number[1] = file_number(a, "SELECT iEndTurn FROM main.War WHERE iWarID = 11;");
    sprintf(said, "rows=%d, the end of war 11=%d (expected 1, 120)",
        number[0], number[1]);
    file_say("an UPDATE from a subquery of the image", rc == SQLITE_DONE ? 0 : rc, said);
    FILE_CHECK(rc == SQLITE_DONE && more == SQLITE_OK && number[0] == 1
        && number[1] == 120);
    /* The rows of a game in the order of their key, and no more of them
       than a bound number: 3 of the 7 wars, then all of them. */
    rows = 0;
    rc = sqlite3_prepare_v2(a, "SELECT iWarID FROM main.War "
        "WHERE szGameID = " FILE_GAME " ORDER BY iWarID LIMIT ?1;", -1, &s, 0);
    if (rc == SQLITE_OK)
        rc = sqlite3_bind_int(s, 1, 3);
    while (rc == SQLITE_OK && sqlite3_step(s) == SQLITE_ROW) {
        last = sqlite3_column_int(s, 0);
        rows++;
    }
    number[0] = rows;
    number[1] = last;
    rows = 0;
    if (rc == SQLITE_OK)
        rc = sqlite3_reset(s);
    if (rc == SQLITE_OK)
        rc = sqlite3_bind_int(s, 1, 100001);
    while (rc == SQLITE_OK && sqlite3_step(s) == SQLITE_ROW) {
        last = sqlite3_column_int(s, 0);
        rows++;
    }
    more = sqlite3_finalize(s);
    s = 0;
    sprintf(said, "rows=%d last=%d, without the bound: rows=%d last=%d "
        "(expected 3, 2, 7, 11)", number[0], number[1], rows, last);
    file_say("rows up to a bound number", rc, said);
    FILE_CHECK(rc == SQLITE_OK && more == SQLITE_OK && number[0] == 3
        && number[1] == 2 && rows == 7 && last == 11);
finish:
    sqlite3_finalize(s);
    return failed;
}
/* XANA: 12-21-2026 The archive file (Claude) */

/* XANA: 12-23-2026 The seed and the debug copy (Claude) */
/* What the reader of the archive and the debug copy of a game's database do
   and no line above has. The reader: a file opened for reading only, one
   that is not there opened so, a limit on the length of a value met by a
   value in the file, a statement stopped after a count of steps, schemas
   that are not trusted, a cell judged by its type and by its bytes, and the
   vote of a game as the DLL rounds it. The debug copy: an image copied into
   a file that exists already, by SQLite's backup calls. */
/* Stops the statement at its 50th call. */
static int file_stop_after(void *count)
{
    int *calls = (int *)count;
    (*calls)++;
    return *calls >= 50;
}

/* The vote of one game: the mean of sum over count, rounded to the nearest
   whole number, a half away from zero, and limited to 50 either way. The
   division has no negative operand, so that every compiler divides alike. */
static int file_vote(int sum, int count)
{
    int size = sum < 0 ? -sum : sum;
    int mean = (2 * size + count) / (2 * count);
    if (mean > 50)
        mean = 50;
    return sum < 0 ? -mean : mean;
}

static int file_seed(sqlite3_vfs *vfs, const char *path, const char *none,
    const char *copy, sqlite3 *a)
{
    static const int sums[9] = {5, -5, 1, -1, 2, -125, 120, -301, 0};
    static const int counts[9] = {2, 2, 3, 3, 3, 3, 2, 3, 4};
    sqlite3 *c = 0, *m = 0, *d = 0;
    sqlite3_backup *backup = 0;
    unsigned char *bytes = 0;
    sqlite3_int64 size = 0;
    char said[400], value[80], journal[740];
    int votes[9];
    int rc, i, only, wars, wrote, exists, before, now, rows, again, old, page;
    int calls = 0, done = -1, failed = 0;
    strcpy(journal, copy);
    strcat(journal, "-journal");
    vfs->xDelete(vfs, copy, 0);
    vfs->xDelete(vfs, journal, 0);
    rc = sqlite3_open_v2(path, &c, SQLITE_OPEN_READONLY, 0);
    only = c != 0 ? sqlite3_db_readonly(c, "main") : -1;
    wars = rc == SQLITE_OK ? file_number(c, "SELECT count(*) FROM War;") : -1;
    wrote = rc == SQLITE_OK ? sqlite3_exec(c, "DELETE FROM War;", 0, 0, 0) : -1;
    again = rc == SQLITE_OK ? file_number(c, "SELECT count(*) FROM War;") : -1;
    sprintf(said, "readonly=%d wars=%d, a write: rc=%d, wars=%d "
        "(expected 1, 7, 8, 7)", only, wars, wrote, again);
    file_say("a file opened for reading only", rc, said);
    FILE_CHECK(rc == SQLITE_OK && only == 1 && wars == 7
        && wrote == SQLITE_READONLY && again == 7);
    rc = sqlite3_open_v2(none, &m, SQLITE_OPEN_READONLY, 0);
    sqlite3_close(m);
    m = 0;
    exists = file_exists(vfs, none);
    sprintf(said, "exists=%d afterwards (expected 14, 0)", exists);
    file_say("for reading only what is not there", rc, said);
    FILE_CHECK(rc == SQLITE_CANTOPEN && exists == 0);
    /* A value of 5000 bytes in the file, written by the first connection,
       and a limit of 1000 on the reader: SQLite refuses to load it. Its
       length can still be asked, which loads nothing. */
    rc = sqlite3_exec(a, "CREATE TABLE main.Long (xValue BLOB);"
        "INSERT INTO main.Long VALUES (zeroblob(5000));", 0, 0, 0);
    before = sqlite3_limit(c, SQLITE_LIMIT_LENGTH, 1000);
    now = sqlite3_limit(c, SQLITE_LIMIT_LENGTH, -1);
    rows = file_number(c, "SELECT length(xValue) FROM Long;");
    if (rc == SQLITE_OK)
        rc = sqlite3_exec(c, "SELECT xValue FROM Long;", 0, 0, 0);
    i = sqlite3_exec(a, "DROP TABLE main.Long;", 0, 0, 0);
    sprintf(said, "limit=%d, its length=%d, removed again: rc=%d, and the "
        "limit was 1000000 or more=%d (expected 18, 1000, 5000, 0, 1)",
        now, rows, i, before >= 1000000);
    file_say("a value beyond the limit on lengths", rc, said);
    FILE_CHECK(rc == SQLITE_TOOBIG && now == 1000 && rows == 5000
        && i == SQLITE_OK && before >= 1000000);
    /* A statement that counts to 100000, stopped at the 50th call of a
       function that SQLite calls every 1000 steps; then without it. */
    sqlite3_progress_handler(c, 1000, file_stop_after, &calls);
    rc = sqlite3_exec(c, "WITH RECURSIVE Step (i) AS (SELECT 1 UNION ALL "
        "SELECT i + 1 FROM Step WHERE i < 100000) SELECT count(*) FROM Step;",
        0, 0, 0);
    sqlite3_progress_handler(c, 0, 0, 0);
    rows = file_number(c, "WITH RECURSIVE Step (i) AS (SELECT 1 UNION ALL "
        "SELECT i + 1 FROM Step WHERE i < 100000) SELECT count(*) FROM Step;");
    sprintf(said, "calls=%d, without the count: rows=%d "
        "(expected 9, 50, 100000)", calls, rows);
    file_say("a statement stopped after a count of steps", rc, said);
    FILE_CHECK(rc == SQLITE_INTERRUPT && calls == 50 && rows == 100000);
    rc = sqlite3_exec(c, "PRAGMA trusted_schema = OFF;", 0, 0, 0);
    now = file_number(c, "PRAGMA trusted_schema;");
    sprintf(said, "trusted_schema=%d (expected 0)", now);
    file_say("schemas that are not trusted", rc, said);
    FILE_CHECK(rc == SQLITE_OK && now == 0);
    file_text(c, "SELECT typeof(7) || ' ' || typeof('7') || ' ' || "
        "typeof(NULL) || ' ' || typeof(7.5) || ' ' || typeof(x'07') || ', ' || "
        "length(CAST('" FILE_TEXT "' AS BLOB)) || ' bytes in ' || "
        "length('" FILE_TEXT "') || ' characters';", value, 80);
    sprintf(said, "%.70s (expected integer text null real blob, "
        "10 bytes in 4 characters)", value);
    file_say("a cell judged by its type and its bytes", 0, said);
    FILE_CHECK(strcmp(value, "integer text null real blob, "
        "10 bytes in 4 characters") == 0);
    for (i = 0; i < 9; i++)
        votes[i] = file_vote(sums[i], counts[i]);
    sprintf(said, "%d %d %d %d %d %d %d %d %d "
        "(expected 3 -3 0 0 1 -42 50 -50 0)", votes[0], votes[1], votes[2],
        votes[3], votes[4], votes[5], votes[6], votes[7], votes[8]);
    file_say("the vote of a game, rounded and limited", 0, said);
    FILE_CHECK(votes[0] == 3 && votes[1] == -3 && votes[2] == 0 && votes[3] == 0
        && votes[4] == 1 && votes[5] == -42 && votes[6] == 50
        && votes[7] == -50 && votes[8] == 0);
    /* XANA: 12-23-2026 The reader of the seed (Claude) */
    /* The shape of the seed's pair table in the game's own database: a
       table that is STRICT and has no rowid, read back in the order of its
       key; a text where a number belongs is refused. */
    rc = sqlite3_exec(c, "CREATE TABLE temp.Pair (iA INTEGER NOT NULL, "
        "iB INTEGER NOT NULL, iSum INTEGER NOT NULL, PRIMARY KEY (iA, iB)) "
        "STRICT, WITHOUT ROWID; INSERT INTO temp.Pair VALUES (2, 1, 30), "
        "(1, 2, -5), (1, 1, 7);", 0, 0, 0);
    now = sqlite3_exec(c, "INSERT INTO temp.Pair VALUES (3, 3, 'many');",
        0, 0, 0);
    file_text(c, "SELECT group_concat(iA || iB || ':' || iSum, ' ') FROM "
        "(SELECT * FROM temp.Pair ORDER BY iA, iB);", value, 80);
    rows = file_number(c, "SELECT count(*) FROM temp.Pair;");
    sprintf(said, "a text for a number: rc=%d, rows=%d: %.40s "
        "(expected 19, 3: 11:7 12:-5 21:30)", now, rows, value);
    file_say("a strict table without rowid", rc, said);
    FILE_CHECK(rc == SQLITE_OK && now == SQLITE_CONSTRAINT && rows == 3
        && strcmp(value, "11:7 12:-5 21:30") == 0);
    /* XANA: 12-23-2026 The reader of the seed (Claude) */
    rc = sqlite3_close(c);
    c = 0;
    FILE_CHECK(rc == SQLITE_OK);
    /* The debug copy: an image, as a game carries one, in a connection of
       its own, and a file that holds another database already. */
    rc = sqlite3_open(":memory:", &m);
    if (rc == SQLITE_OK)
        rc = sqlite3_exec(m, "PRAGMA page_size = 1024;"
            "CREATE TABLE Seed (iID INTEGER PRIMARY KEY, szKey TEXT);"
            "INSERT INTO Seed VALUES (1, 'a'), (2, 'b'), (3, 'c');", 0, 0, 0);
    if (rc == SQLITE_OK)
        bytes = sqlite3_serialize(m, "main", &size, 0);
    sqlite3_close(m);
    m = 0;
    if (rc == SQLITE_OK && bytes != 0)
        rc = sqlite3_open(":memory:", &m);
    if (rc == SQLITE_OK && bytes != 0) {
        /* (SQLite owns the bytes from this call on, also if it fails) */
        rc = sqlite3_deserialize(m, "main", bytes, size, size,
            SQLITE_DESERIALIZE_FREEONCLOSE);
        bytes = 0;
    }
    if (rc == SQLITE_OK)
        rc = sqlite3_open_v2(copy, &d,
            SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, 0);
    if (rc == SQLITE_OK)
        rc = sqlite3_exec(d, "CREATE TABLE Old (iID INTEGER);"
            "INSERT INTO Old VALUES (1), (2);", 0, 0, 0);
    old = d != 0 ? file_number(d, "SELECT count(*) FROM Old;") : -1;
    if (rc == SQLITE_OK && m != 0) {
        backup = sqlite3_backup_init(d, "main", m, "main");
        rc = backup != 0 ? sqlite3_backup_step(backup, -1) : sqlite3_errcode(d);
        done = backup != 0 ? sqlite3_backup_finish(backup) : -1;
    }
    rows = d != 0 ? file_number(d, "SELECT count(*) FROM Seed;") : -1;
    again = d != 0 ? file_number(d,
        "SELECT count(*) FROM sqlite_schema WHERE name = 'Old';") : -1;
    page = d != 0 ? file_number(d, "PRAGMA page_size;") : -1;
    value[0] = 0;
    if (d != 0)
        file_text(d, "PRAGMA integrity_check;", value, 80);
    sprintf(said, "finish=%d, rows of the file's own table before=%d, "
        "tables of that name after=%d, rows of the image=%d page_size=%d "
        "integrity %.40s (expected 101, 0, 2, 0, 3, 1024, ok)",
        done, old, again, rows, page, value);
    file_say("an image copied into a file that exists", rc, said);
    FILE_CHECK(rc == SQLITE_DONE && done == SQLITE_OK && old == 2 && again == 0
        && rows == 3 && page == 1024 && strcmp(value, "ok") == 0);
finish:
    sqlite3_free(bytes); /* (only if no connection took it) */
    sqlite3_close(c);
    sqlite3_close(m);
    rc = sqlite3_close(d);
    FILE_ALSO(rc == SQLITE_OK);
    rc = vfs->xDelete(vfs, copy, 0);
    vfs->xDelete(vfs, journal, 0);
    sprintf(said, "exists=%d (expected 0)", file_exists(vfs, copy));
    file_say("the copy is deleted", rc, said);
    FILE_ALSO(rc == SQLITE_OK && file_exists(vfs, copy) == 0);
    return failed;
}
/* XANA: 12-23-2026 The seed and the debug copy (Claude) */

static int file_experiment(const char *exe) /* XANA: 12-21-2026 The archive file (Claude): returns 1 if a check did not hold */
{
    char path[700], journal[720], said[400];
    sqlite3_vfs *vfs = sqlite3_vfs_find(0);
    sqlite3 *memory = 0, *a = 0, *b = 0;
    unsigned char *image = 0;
    sqlite3_int64 size = 0;
    size_t folder = 0, i;
    int rc;
    /* XANA: 12-21-2026 The archive file (Claude) */
    char none[720];
    char copy[720]; /* XANA: 12-23-2026 The seed and the debug copy (Claude) */
    sqlite3_int64 start;
    int failed = 0, triggers, views, waited, timeout;
    int here, there; /* what the file layer says of the file, and of "none" */
    int changes[3], autocommit[3];
    /* XANA: 12-21-2026 The archive file (Claude) */
    int lowest[2]; /* XANA: 12-21-2026 (Claude) for the line about the lowest key */
    int usable[3]; /* XANA: 12-21-2026 (Claude) for the line about a row in a range */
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
    /* XANA: 12-21-2026 The archive file (Claude) */
    memcpy(none, path, folder);
    strcpy(none + folder, FILE_NAME_NONE);
    /* XANA: 12-21-2026 The archive file (Claude) */
    /* XANA: 12-23-2026 The seed and the debug copy (Claude) */
    memcpy(copy, path, folder);
    strcpy(copy + folder, FILE_NAME_COPY);
    if (vfs == 0 || vfs->xAccess == 0 || vfs->xDelete == 0) {
        file_say("layer", -1, "no default file layer");
        return file_failed(__LINE__, "a default file layer"); /* XANA: 12-21-2026 The archive file (Claude) */
    }
    sprintf(said, "\"%s\", a name beyond ASCII in a folder of %d bytes",
        vfs->zName, (int)folder);
    file_say("layer", 0, said);
    /* XANA: 12-21-2026 The archive file (Claude) "win32" on the Windows
       builders, "unix" on the host */
    FILE_CHECK(strcmp(vfs->zName, "win32") == 0 || strcmp(vfs->zName, "unix") == 0);
    /* XANA: 12-21-2026 The archive file (Claude) */
    /* What an earlier run may have left */
    vfs->xDelete(vfs, path, 0);
    vfs->xDelete(vfs, journal, 0);
    vfs->xDelete(vfs, none, 0); /* XANA: 12-21-2026 The archive file (Claude) */
    sprintf(said, "exists=%d (expected 0)", file_exists(vfs, path));
    file_say("before", 0, said);
    FILE_CHECK(strcmp(said, "exists=0 (expected 0)") == 0); /* XANA: 12-21-2026 The archive file (Claude) */
    /* An image, as a game carries one */
    rc = sqlite3_open(":memory:", &memory);
    if (rc == SQLITE_OK) {
        rc = sqlite3_exec(memory, "PRAGMA page_size = 1024;"
            "CREATE TABLE Game (szGameID TEXT PRIMARY KEY, iTurn INTEGER);"
            "INSERT INTO Game VALUES ('0123456789abcdef', 210);"
            "CREATE TABLE War (iWarID INTEGER PRIMARY KEY, iTurn INTEGER);"
            "INSERT INTO War VALUES (0, 5), (1, 87);"
            /* XANA: 12-21-2026 The archive file (Claude) A table that has a
               row for one war only: what a LEFT JOIN is for. With it the
               image has five pages; it had four. */
            "CREATE TABLE WarEnd (iWarID INTEGER PRIMARY KEY, iTurn INTEGER);"
            "INSERT INTO WarEnd VALUES (1, 120);", 0, 0, 0);
        /* XANA: 12-21-2026 The archive file (Claude) */
    }
    if (rc == SQLITE_OK)
        image = sqlite3_serialize(memory, "main", &size, 0);
    sprintf(said, "bytes=%d", (int)size);
    file_say("image", rc, said);
    sqlite3_close(memory);
    FILE_CHECK(rc == SQLITE_OK && image != 0 && size == 5120); /* XANA: 12-21-2026 The archive file (Claude) */
    /* The file, and the image attached to its connection */
    rc = sqlite3_open_v2(path, &a, SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, 0);
    if (rc == SQLITE_OK && a != 0 && image != 0) {
        /* (SQLite's file layer takes an empty file for none) */
        sprintf(said, "readonly=%d exists=%d (expected 0, 0)",
            sqlite3_db_readonly(a, "main"), file_exists(vfs, path));
        file_say("open", rc, said);
        /* XANA: 12-21-2026 The archive file (Claude) */
        FILE_CHECK(strcmp(said, "readonly=0 exists=0 (expected 0, 0)") == 0);
        /* (but the empty file is there: it can be written, and no file cannot) */
        here = file_writable(vfs, path);
        there = file_writable(vfs, none);
        sprintf(said, "writable=%d, a file that was never made: writable=%d "
            "(expected 1, 0)", here, there);
        file_say("an empty file", 0, said);
        FILE_CHECK(here == 1 && there == 0);
        /* XANA: 12-21-2026 The archive file (Claude) */
        rc = file_header(a, said);
        file_say("first bytes of the new file", rc, said);
        /* XANA: 12-21-2026 The archive file (Claude) */
        FILE_CHECK(rc == SQLITE_OK && strcmp(said, "bytes=0 magic=no "
            "write/read version=0/0 encoding=0 application_id=0") == 0);
        /* What the archive's connection switches off: a trigger or a view
           that somebody put into the file would otherwise run in the game. */
        triggers = file_off(a, SQLITE_DBCONFIG_ENABLE_TRIGGER);
        views = file_off(a, SQLITE_DBCONFIG_ENABLE_VIEW);
        sprintf(said, "triggers=%d views=%d (expected 0, 0)", triggers, views);
        file_say("switch triggers and views off", 0, said);
        FILE_CHECK(triggers == 0 && views == 0);
        /* XANA: 12-21-2026 The archive file (Claude) */
        sqlite3_busy_timeout(a, FILE_WAIT_MS);
        rc = sqlite3_exec(a, "PRAGMA foreign_keys = ON;"
            "ATTACH DATABASE ':memory:' AS game;", 0, 0, 0);
        file_say("attach a memory database", rc, "");
        FILE_CHECK(rc == SQLITE_OK); /* XANA: 12-21-2026 The archive file (Claude) */
        /* SQLite owns the image from this call on, also if the call fails */
        rc = sqlite3_deserialize(a, "game", image, size, size,
            SQLITE_DESERIALIZE_FREEONCLOSE);
        image = 0;
        file_say("deserialize into the attached schema", rc, "");
        /* XANA: 12-21-2026 The archive file (Claude) */
        FILE_CHECK(rc == SQLITE_OK);
        autocommit[0] = sqlite3_get_autocommit(a);
        /* XANA: 12-21-2026 The archive file (Claude) */
        rc = sqlite3_exec(a, "BEGIN IMMEDIATE;", 0, 0, 0);
        file_say("begin immediate", rc, "");
        /* XANA: 12-21-2026 The archive file (Claude) */
        FILE_CHECK(rc == SQLITE_OK);
        autocommit[1] = sqlite3_get_autocommit(a);
        /* XANA: 12-21-2026 The archive file (Claude) */
        rc = sqlite3_exec(a,
            "CREATE TABLE main.Game (szGameID TEXT NOT NULL PRIMARY KEY, "
            "iTurn INTEGER, szArchivedUTC TEXT) WITHOUT ROWID;"
            "CREATE TABLE main.War (szGameID TEXT NOT NULL "
            "REFERENCES Game (szGameID), iWarID INTEGER NOT NULL, "
            "iTurn INTEGER, iEndTurn INTEGER, " /* XANA: 12-21-2026 The archive file (Claude): iEndTurn */
            "PRIMARY KEY (szGameID, iWarID)) WITHOUT ROWID;"
            "PRAGMA main.application_id = 1097089910;"
            "PRAGMA main.user_version = 1;", 0, 0, 0);
        file_say("create the tables", rc, "");
        FILE_CHECK(rc == SQLITE_OK); /* XANA: 12-21-2026 The archive file (Claude) */
        rc = sqlite3_exec(a,
            "INSERT INTO main.Game SELECT szGameID, iTurn, datetime('now') "
            "FROM game.Game;", 0, 0, 0);
        /* XANA: 12-21-2026 The archive file (Claude) The game's row first and
           by itself: the archive goes on only if that changed one row. The
           wars with what a LEFT JOIN adds, NULL where WarEnd has no row.
           And a copy that finds no row. */
        changes[0] = sqlite3_changes(a);
        changes[1] = changes[2] = -1;
        if (rc == SQLITE_OK) {
            rc = sqlite3_exec(a,
                "INSERT INTO main.War (szGameID, iWarID, iTurn, iEndTurn) "
                "SELECT g.szGameID, w.iWarID, w.iTurn, e.iTurn "
                "FROM game.War AS w CROSS JOIN game.Game AS g "
                "LEFT JOIN game.WarEnd AS e ON e.iWarID = w.iWarID;", 0, 0, 0);
            changes[1] = sqlite3_changes(a);
        }
        if (rc == SQLITE_OK) {
            rc = sqlite3_exec(a,
                "INSERT INTO main.Game SELECT szGameID, iTurn, datetime('now') "
                "FROM game.Game WHERE iTurn < 0;", 0, 0, 0);
            changes[2] = sqlite3_changes(a);
        }
        /* XANA: 12-21-2026 The archive file (Claude) */
        sprintf(said, "journal exists=%d (expected 1)", file_exists(vfs, journal));
        file_say("copy the rows", rc, said);
        /* XANA: 12-21-2026 The archive file (Claude) */
        FILE_CHECK(rc == SQLITE_OK && strcmp(said, "journal exists=1 (expected 1)") == 0);
        sprintf(said, "game=%d wars=%d, a copy of no row=%d (expected 1, 2, 0)",
            changes[0], changes[1], changes[2]);
        file_say("rows changed", 0, said);
        FILE_CHECK(changes[0] == 1 && changes[1] == 2 && changes[2] == 0);
        /* XANA: 12-21-2026 The archive file (Claude) */
        rc = sqlite3_exec(a, "COMMIT;", 0, 0, 0);
        sprintf(said, "journal exists=%d (expected 0)", file_exists(vfs, journal));
        file_say("commit", rc, said);
        /* XANA: 12-21-2026 The archive file (Claude) */
        FILE_CHECK(rc == SQLITE_OK && strcmp(said, "journal exists=0 (expected 0)") == 0);
        autocommit[2] = sqlite3_get_autocommit(a);
        sprintf(said, "before=%d inside=%d after=%d (expected 1, 0, 1)",
            autocommit[0], autocommit[1], autocommit[2]);
        file_say("autocommit around the transaction", 0, said);
        FILE_CHECK(autocommit[0] == 1 && autocommit[1] == 0 && autocommit[2] == 1);
        here = file_exists(vfs, path);
        there = file_exists(vfs, none);
        sprintf(said, "exists=%d, a file that was never made: exists=%d "
            "(expected 1, 0)", here, there);
        file_say("the file layer about the file", 0, said);
        FILE_CHECK(here == 1 && there == 0);
        /* XANA: 12-21-2026 The archive file (Claude) */
        /* XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude) */
        /* What the game asks when it gives its participants their names
           (CvSQLStructs.cpp, queryUnnamedAfter): the lowest key above a
           number that another table does not have. Both keys are INTEGER
           PRIMARY KEYs, as there. In the image, war 0 has no end and war 1
           has one. 10 is added so that no answer looks like the -1 that
           file_number gives for a statement that does not run. */
        lowest[0] = file_number(a, "SELECT 10 + ifnull(min(iWarID), -1) "
            "FROM game.War WHERE iWarID > -1 AND iWarID NOT IN "
            "(SELECT iWarID FROM game.WarEnd);");
        lowest[1] = file_number(a, "SELECT 10 + ifnull(min(iWarID), -1) "
            "FROM game.War WHERE iWarID > 0 AND iWarID NOT IN "
            "(SELECT iWarID FROM game.WarEnd);");
        sprintf(said, "above -1: %d, above 0: %d (expected 10, 9)",
            lowest[0], lowest[1]);
        file_say("the lowest key that another table lacks", 0, said);
        FILE_CHECK(lowest[0] == 10 && lowest[1] == 9);
        /* XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude) */
        /* XANA: 12-21-2026 Eliminations in the game's database (Claude) */
        /* What the game asks before it records a death (CvSQLStructs.cpp,
           queryNote): is there a row for this key whose turn is the given
           one or the one before, and which no row of another table follows?
           Aggregates over that one row or over none. In the image, war 0
           is of turn 5 and has no end; war 1 is of turn 87 and has an end
           on turn 120. Asked for war 0 on turn 6, for war 0 on turn 7, and
           for war 1 on turn 87; the answer is 10 plus the number of rows
           plus the row's turn, or less 5 if there is none. */
        usable[0] = file_number(a, "SELECT 10 + count(*) + ifnull(max(iTurn), -5) "
            "FROM game.War WHERE iWarID = 0 AND iTurn BETWEEN 6 - 1 AND 6 "
            "AND NOT EXISTS (SELECT 1 FROM game.WarEnd "
            "WHERE WarEnd.iWarID = War.iWarID AND WarEnd.iTurn >= War.iTurn);");
        usable[1] = file_number(a, "SELECT 10 + count(*) + ifnull(max(iTurn), -5) "
            "FROM game.War WHERE iWarID = 0 AND iTurn BETWEEN 7 - 1 AND 7 "
            "AND NOT EXISTS (SELECT 1 FROM game.WarEnd "
            "WHERE WarEnd.iWarID = War.iWarID AND WarEnd.iTurn >= War.iTurn);");
        usable[2] = file_number(a, "SELECT 10 + count(*) + ifnull(max(iTurn), -5) "
            "FROM game.War WHERE iWarID = 1 AND iTurn BETWEEN 87 - 1 AND 87 "
            "AND NOT EXISTS (SELECT 1 FROM game.WarEnd "
            "WHERE WarEnd.iWarID = War.iWarID AND WarEnd.iTurn >= War.iTurn);");
        sprintf(said, "in the range: %d, a turn late: %d, followed: %d "
            "(expected 16, 5, 5)", usable[0], usable[1], usable[2]);
        file_say("a row in a range that no later row follows", 0, said);
        FILE_CHECK(usable[0] == 16 && usable[1] == 5 && usable[2] == 5);
        /* XANA: 12-21-2026 Eliminations in the game's database (Claude) */
        /* A second connection reads what the first one wrote */
        rc = sqlite3_open_v2(path, &b, SQLITE_OPEN_READWRITE, 0);
        file_say("second connection", rc, "");
        FILE_CHECK(rc == SQLITE_OK && b != 0); /* XANA: 12-21-2026 The archive file (Claude) */
        if (rc == SQLITE_OK && b != 0) {
            char value[5][80];
            /* XANA: 12-21-2026 The archive file (Claude) As the archive
               looks at a file: before SQLite has read it as a database. */
            rc = file_header(b, said);
            file_say("first bytes before any statement", rc, said);
            FILE_CHECK(rc == SQLITE_OK && strcmp(said, FILE_HEAD) == 0);
            /* XANA: 12-21-2026 The archive file (Claude) */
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
            /* XANA: 12-21-2026 The archive file (Claude) */
            FILE_CHECK(strcmp(value[0], "1 game, 2 wars") == 0
                && strcmp(value[1], "ok") == 0
                && strcmp(value[2], "(no row)") == 0
                && strcmp(value[3], "delete") == 0
                && strcmp(value[4], "UTF-8") == 0);
            file_text(b, "SELECT (SELECT iTurn || ' to ' || quote(iEndTurn) "
                "FROM War WHERE iWarID = 0) || ', ' || (SELECT iTurn || ' to ' "
                "|| quote(iEndTurn) FROM War WHERE iWarID = 1);", value[0], 80);
            sprintf(said, "%.40s (expected 5 to NULL, 87 to 120)", value[0]);
            file_say("the rows of the LEFT JOIN", 0, said);
            FILE_CHECK(strcmp(value[0], "5 to NULL, 87 to 120") == 0);
            /* XANA: 12-21-2026 The archive file (Claude) */
            file_text(b, "SELECT szArchivedUTC || ' (' || length(szArchivedUTC) "
                "|| ' characters, expected 19)' FROM Game;", value[0], 80);
            file_say("clock", 0, value[0]);
            /* XANA: 12-21-2026 The archive file (Claude) A date and a time
               of day, whichever */
            FILE_CHECK(strlen(value[0]) > 19 && value[0][4] == '-'
                && value[0][10] == ' ' && value[0][13] == ':'
                && strcmp(value[0] + 19, " (19 characters, expected 19)") == 0);
            /* XANA: 12-21-2026 The archive file (Claude) */
            rc = file_header(b, said);
            file_say("first bytes of the file", rc, said);
            FILE_CHECK(rc == SQLITE_OK && strcmp(said, FILE_HEAD) == 0); /* XANA: 12-21-2026 The archive file (Claude) */
            /* One connection holds the write lock; the other one waits and gives up */
            rc = sqlite3_exec(a, "BEGIN IMMEDIATE;", 0, 0, 0);
            file_say("first connection takes the write lock", rc, "");
            /* XANA: 12-21-2026 The archive file (Claude) */
            FILE_CHECK(rc == SQLITE_OK);
            start = file_now(vfs);
            /* XANA: 12-21-2026 The archive file (Claude) */
            rc = sqlite3_exec(b, "BEGIN IMMEDIATE;", 0, 0, 0);
            waited = (int)(file_now(vfs) - start); /* XANA: 12-21-2026 The archive file (Claude) */
            file_say("second connection asks for it", rc, "(expected 5, busy)");
            if (rc == SQLITE_OK)
                sqlite3_exec(b, "ROLLBACK;", 0, 0, 0);
            /* XANA: 12-21-2026 The archive file (Claude) The answer came
               after the busy timeout and not at once. How long the layer's
               sleeps really take is the builder's business: half of the
               timeout is asked for, and the number is printed last. */
            FILE_CHECK(rc == SQLITE_BUSY);
            timeout = file_number(b, "PRAGMA busy_timeout;");
            sprintf(said, "busy_timeout=%d, half of it or more=%d "
                "(expected %d, 1), %d ms", timeout,
                waited >= FILE_WAIT_MS / 2, FILE_WAIT_MS, waited);
            file_say("the wait for that answer", 0, said);
            FILE_CHECK(timeout == FILE_WAIT_MS && waited >= FILE_WAIT_MS / 2);
            /* XANA: 12-21-2026 The archive file (Claude) */
            /* XANA: 12-21-2026 The first bytes under another connection's lock (Claude) */
            /* The archive looks at the file's first bytes before it asks for
               any lock, through its connection's own file handle
               (CvDatabaseManager.cpp, lookAtArchiveFile). Another connection's
               write lock, and its exclusive lock, must not keep that read out:
               the archive would call the file unreadable where it means to
               wait for a program that is writing. SQLite's lock bytes lie at
               1 GiB (os.h: PENDING_BYTE and the bytes after it), far from
               bytes 0 to 99, and Windows refuses a read only for bytes that
               another handle has locked. Two connections of one process are
               two handles there, as two programs are.
               The second connection holds no lock here: its BEGIN IMMEDIATE
               did not succeed, and autocommit is on. So the first one can take
               the file exclusively, on any file layer. Neither BEGIN writes to
               the file: the first bytes say what they said before. */
            rc = file_header(b, said);
            file_say("first bytes under the other's write lock", rc, said);
            FILE_CHECK(rc == SQLITE_OK && strcmp(said, FILE_HEAD) == 0);
            rc = sqlite3_exec(a, "ROLLBACK; BEGIN EXCLUSIVE;", 0, 0, 0);
            file_say("first connection takes the file exclusively", rc, "");
            FILE_CHECK(rc == SQLITE_OK);
            rc = file_header(b, said);
            file_say("first bytes under the other's exclusive lock", rc, said);
            FILE_CHECK(rc == SQLITE_OK && strcmp(said, FILE_HEAD) == 0);
            /* XANA: 12-21-2026 The first bytes under another connection's lock (Claude) */
            rc = sqlite3_exec(a, "ROLLBACK;", 0, 0, 0);
            file_say("first connection lets go", rc, "");
            FILE_CHECK(rc == SQLITE_OK); /* XANA: 12-21-2026 The archive file (Claude) */
            rc = sqlite3_exec(b, "BEGIN IMMEDIATE; ROLLBACK;", 0, 0, 0);
            file_say("second connection asks again", rc, "");
            /* XANA: 12-21-2026 The archive file (Claude) */
            FILE_CHECK(rc == SQLITE_OK);
            /* What is new since Buildkite #46, until one of them returns 1;
               it has said by then which of its checks did not hold. */
            failed = file_keys(a) || file_utf8(b) || file_switches(a, b)
                || file_contact(a) /* XANA: 12-21-2026 (Claude) First contacts */
                || file_reader(vfs, none, a, b)
                || file_record(a) /* XANA: 12-21-2026 The archive file (Claude) */
                || file_seed(vfs, path, none, copy, a); /* XANA: 12-23-2026 The seed and the debug copy (Claude) */
            /* XANA: 12-21-2026 The archive file (Claude) */
        }
    /* XANA: 12-21-2026 The archive file (Claude) */
    } else {
        sprintf(said, "the file section stops here, system errno=%d",
            a != 0 ? sqlite3_system_errno(a) : 0);
        file_say("open", rc, said);
        failed = file_failed(__LINE__, "sqlite3_open_v2 makes the file");
    }
    /* Every connection is closed before the files are deleted, also after a
       check that did not hold: Windows keeps a file that is still open. */
finish:
    /* XANA: 12-21-2026 The archive file (Claude) */
    rc = sqlite3_close(b);
    file_say("close the second connection", rc, "");
    FILE_ALSO(rc == SQLITE_OK); /* XANA: 12-21-2026 The archive file (Claude) */
    rc = sqlite3_close(a);
    file_say("close the first connection", rc, "");
    FILE_ALSO(rc == SQLITE_OK); /* XANA: 12-21-2026 The archive file (Claude) */
    sqlite3_free(image); /* (only if no connection took it) */
    rc = vfs->xDelete(vfs, path, 0);
    vfs->xDelete(vfs, journal, 0);
    vfs->xDelete(vfs, none, 0); /* XANA: 12-21-2026 The archive file (Claude) */
    sprintf(said, "exists=%d journal exists=%d (expected 0, 0)",
        file_exists(vfs, path), file_exists(vfs, journal));
    file_say("delete", rc, said);
    /* XANA: 12-21-2026 The archive file (Claude) */
    FILE_ALSO(rc == SQLITE_OK
        && strcmp(said, "exists=0 journal exists=0 (expected 0, 0)") == 0);
    if (!failed)
        puts("file section finished: every line was checked");
    fflush(stdout);
    return failed;
    /* XANA: 12-21-2026 The archive file (Claude) */
}
#endif
