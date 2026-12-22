/* XANA: 2026-12-15 Check the 3.5x static library outside Civ4 (ChatGPT).
   Use in-memory databases only. Also run with NDEBUG, so no assert().
   XANA: 12-20-2026 (Claude) One exception: check-file.h makes one database
   file beside the executable and deletes it again. */
#include <float.h>
#include <stdio.h>
#include <string.h>
#include "sqlite3.h"

#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr, "SQLite check failed at line %d: %s\n", __LINE__, #x); \
    return 1; \
} } while (0)

#if SQLITE_VERSION_NUMBER < 3050000 || SQLITE_VERSION_NUMBER >= 3060000
# error Expected SQLite 3.50.x through 3.59.x. Check the sqlite3.h include path.
#endif

/* XANA: 12-15-2026 Database image experiment; prints only (Claude). */
#include "check-image.h"
/* XANA: 12-15-2026 Database image experiment; prints only (Claude). */
/* XANA: 12-20-2026 SQLite's file code on this machine (Claude). */
/* XANA: 12-21-2026 The archive file (Claude): it printed only; since Buildkite #46 it checks what it prints. */
#include "check-file.h"
/* XANA: 12-20-2026 SQLite's file code on this machine (Claude). */

/* Both scalar JSON and the eponymous json_each table must be linked.
   Execute the conflicting UPDATE branch and use the result in a window. */
static int checkFeatures(sqlite3 *db)
{
    sqlite3_stmt *s = 0;
    CHECK(sqlite3_exec(db,
        "CREATE TABLE turns(id INTEGER PRIMARY KEY, value INTEGER);"
        "INSERT INTO turns VALUES(1,4);"
        "INSERT INTO turns VALUES(1,380) ON CONFLICT(id) DO UPDATE "
        "SET value=turns.value+excluded.value;", 0, 0, 0) == SQLITE_OK);
    CHECK(sqlite3_prepare_v2(db,
        "SELECT t.value, json_extract('[4,384]','$[1]'), j.value, "
        "row_number() OVER (ORDER BY j.key) "
        "FROM turns t, json_each('[4,384]') j ORDER BY j.key DESC LIMIT 1",
        -1, &s, 0) == SQLITE_OK);
    CHECK(sqlite3_step(s) == SQLITE_ROW);
    CHECK(sqlite3_column_int(s, 0) == 384);
    CHECK(sqlite3_column_int(s, 1) == 384);
    CHECK(sqlite3_column_int(s, 2) == 384);
    CHECK(sqlite3_column_int(s, 3) == 2);
    CHECK(sqlite3_step(s) == SQLITE_DONE);
    CHECK(sqlite3_finalize(s) == SQLITE_OK);
    return 0;
}

#if SQLITE_VERSION_NUMBER >= 3055000
/* Exercise both signbit call sites independently of the definition in
   the forced header. On x86 the two zeros compare equal but differ in bits. */
static int checkSignedZero(sqlite3 *db)
{
    sqlite3_stmt *s = 0;
    /* XANA: 2026-12-15 VC7.1 may store both zero literals as +0.0.
       Build the Win32 x86 negative zero directly, independently of the
       _copysign implementation that the SQLite code is testing. */
    static const unsigned char negativeZero[8] = {
        0, 0, 0, 0, 0, 0, 0, 0x80
    };
    double positive = 0.0, negative;
    double stored, magnitude;
    CHECK(sizeof(negative) == sizeof(negativeZero));
    memcpy(&negative, negativeZero, sizeof(negative));
    CHECK(negative == 0.0);
    /* XANA: END VC7.1 signed-zero input. */
    CHECK(memcmp(&positive, &negative, sizeof(double)) != 0);
    CHECK(sqlite3_exec(db, "CREATE TABLE signs(v NUMERIC);", 0, 0, 0)
          == SQLITE_OK);
    CHECK(sqlite3_prepare_v2(db, "INSERT INTO signs VALUES(?1)", -1, &s, 0)
          == SQLITE_OK);
    CHECK(sqlite3_bind_double(s, 1, negative) == SQLITE_OK);
    CHECK(sqlite3_step(s) == SQLITE_DONE);
    CHECK(sqlite3_finalize(s) == SQLITE_OK);
    CHECK(sqlite3_prepare_v2(db, "SELECT v,abs(v) FROM signs", -1, &s, 0)
          == SQLITE_OK);
    CHECK(sqlite3_step(s) == SQLITE_ROW);
    CHECK(sqlite3_column_type(s, 0) == SQLITE_FLOAT);
    stored = sqlite3_column_double(s, 0);
    magnitude = sqlite3_column_double(s, 1);
    CHECK(memcmp(&stored, &negative, sizeof(double)) == 0);
    CHECK(memcmp(&magnitude, &positive, sizeof(double)) == 0);
    CHECK(sqlite3_finalize(s) == SQLITE_OK);
    return 0;
}
#endif

/* XANA: 12-22-2026 Exercise schema 4 in the Windows static check (ChatGPT).
   A spent v3 note and one still pending. Repeat the first conquest on turn
   40, then check that its new note is good only until the second death.
   The C++03 savegame tests run the production statements and archive path. */
static int checkRevival(sqlite3 *db)
{
    const char *eligible =
        "SELECT count(*) FROM LastCityLoss WHERE iParticipantID = 1 "
        "AND iTurn BETWEEN 40 - 1 AND 40 "
        "AND iEliminationsBefore IS NOT NULL "
        "AND NOT EXISTS (SELECT 1 FROM Elimination "
        "WHERE Elimination.iEliminationID >= LastCityLoss.iEliminationsBefore "
        "AND Elimination.iParticipantID = LastCityLoss.iParticipantID);";
    CHECK(sqlite3_exec(db,
        "CREATE TABLE LastCityLoss (iParticipantID INTEGER PRIMARY KEY, "
        "iTurn INTEGER, iTakerParticipantID INTEGER) STRICT;"
        "CREATE TABLE Elimination (iEliminationID INTEGER PRIMARY KEY, "
        "iTurn INTEGER, iParticipantID INTEGER) STRICT;"
        "INSERT INTO LastCityLoss VALUES (1,40,3),(2,39,3);"
        "INSERT INTO Elimination VALUES (0,40,1);", 0, 0, 0) == SQLITE_OK);
    CHECK(sqlite3_exec(db,
        "ALTER TABLE LastCityLoss ADD COLUMN iEliminationsBefore "
        "INTEGER CHECK (iEliminationsBefore >= 0);"
        "UPDATE LastCityLoss SET iEliminationsBefore = "
        "(SELECT count(*) FROM Elimination) "
        "WHERE NOT EXISTS (SELECT 1 FROM Elimination "
        "WHERE Elimination.iParticipantID = LastCityLoss.iParticipantID "
        "AND Elimination.iTurn >= LastCityLoss.iTurn);", 0, 0, 0) == SQLITE_OK);
    CHECK(file_number(db, eligible) == 0);
    CHECK(file_number(db, "SELECT iEliminationsBefore FROM LastCityLoss "
        "WHERE iParticipantID = 2;") == 1);
    CHECK(sqlite3_exec(db,
        "INSERT INTO LastCityLoss VALUES (1,40,2,(SELECT count(*) FROM Elimination)) "
        "ON CONFLICT (iParticipantID) DO UPDATE SET iTurn = excluded.iTurn, "
        "iTakerParticipantID = excluded.iTakerParticipantID, "
        "iEliminationsBefore = excluded.iEliminationsBefore;"
        "INSERT INTO Elimination VALUES (1,40,2);", 0, 0, 0) == SQLITE_OK);
    CHECK(file_number(db, eligible) == 1);
    CHECK(file_number(db, "SELECT iTakerParticipantID FROM LastCityLoss "
        "WHERE iParticipantID = 1;") == 2);
    CHECK(sqlite3_exec(db, "INSERT INTO Elimination VALUES (2,40,1);",
        0, 0, 0) == SQLITE_OK);
    CHECK(file_number(db, eligible) == 0);
    puts("SQLite revival check: v3 migration, same-turn loss, one credit");
    return 0;
}
/* XANA: 12-22-2026 End schema 4 check (ChatGPT) */

int main(int argc, char **argv) /* XANA: 12-20-2026 (Claude) for check-file.h */
{
    sqlite3 *db = 0, *copy = 0;
    sqlite3_stmt *stmt = 0;
    sqlite3_int64 size = 0;
    unsigned char *image;
    const char *note = "1e999";
    const char *query =
        "SELECT turn, note, CAST(note AS REAL), CAST('-1e999' AS REAL), "
        "CAST('1e-999' AS REAL), CAST('1e308' AS REAL) "
        "FROM notes WHERE turn > 0 ORDER BY turn DESC";
    printf("SQLite runtime %s, threadsafe=%d, source %s\n",
        sqlite3_libversion(), sqlite3_threadsafe(), sqlite3_sourceid());
    CHECK(sqlite3_libversion_number() == SQLITE_VERSION_NUMBER);
    CHECK(strcmp(sqlite3_libversion(), SQLITE_VERSION) == 0);
    CHECK(strcmp(sqlite3_sourceid(), SQLITE_SOURCE_ID) == 0);
    CHECK(sqlite3_threadsafe() == SQLITE_THREADSAFE);
    CHECK(sqlite3_open(":memory:", &db) == SQLITE_OK);
#ifdef _WIN32
    {
        char entropy[8];
        sqlite3_vfs *vfs = sqlite3_vfs_find(0);
        CHECK(vfs != 0 && vfs->xRandomness != 0);
        CHECK(vfs->xRandomness(vfs, 8, entropy) == 8);
    }
#endif
    CHECK(checkFeatures(db) == 0);
    CHECK(checkRevival(db) == 0); /* XANA: 12-22-2026 (ChatGPT) */
#if SQLITE_VERSION_NUMBER >= 3055000
    CHECK(checkSignedZero(db) == 0);
#endif
    CHECK(sqlite3_exec(db, "CREATE TABLE notes(turn INTEGER, note TEXT);"
        "INSERT INTO notes VALUES (4,'first');", 0, 0, 0) == SQLITE_OK);
    CHECK(sqlite3_prepare_v2(db, "INSERT INTO notes VALUES (?1,?2)",
        -1, &stmt, 0) == SQLITE_OK);
    CHECK(sqlite3_bind_int(stmt, 1, 384) == SQLITE_OK);
    CHECK(sqlite3_bind_text(stmt, 2, note, -1, SQLITE_STATIC) == SQLITE_OK);
    CHECK(sqlite3_step(stmt) == SQLITE_DONE);
    CHECK(sqlite3_finalize(stmt) == SQLITE_OK);
    image = sqlite3_serialize(db, "main", &size, 0);
    CHECK(image != 0 && size > 0);
    CHECK(sqlite3_close(db) == SQLITE_OK);
    CHECK(sqlite3_open(":memory:", &copy) == SQLITE_OK);
    CHECK(sqlite3_deserialize(copy, "main", image, size, size,
        SQLITE_DESERIALIZE_READONLY) == SQLITE_OK);
    CHECK(sqlite3_prepare_v2(copy, query, -1, &stmt, 0) == SQLITE_OK);
    CHECK(sqlite3_step(stmt) == SQLITE_ROW);
    CHECK(sqlite3_column_int(stmt, 0) == 384);
    CHECK(sqlite3_column_type(stmt, 1) == SQLITE_TEXT);
    CHECK(strcmp((const char *)sqlite3_column_text(stmt, 1), note) == 0);
    CHECK(sqlite3_column_double(stmt, 2) > DBL_MAX);
    CHECK(sqlite3_column_double(stmt, 3) < -DBL_MAX);
    CHECK(sqlite3_column_double(stmt, 4) == 0.0);
    CHECK(sqlite3_column_double(stmt, 5) > 1.0e307);
    CHECK(sqlite3_column_double(stmt, 5) <= DBL_MAX);
    CHECK(sqlite3_step(stmt) == SQLITE_ROW);
    CHECK(sqlite3_column_int(stmt, 0) == 4);
    CHECK(sqlite3_step(stmt) == SQLITE_DONE);
    CHECK(sqlite3_finalize(stmt) == SQLITE_OK);
    CHECK(sqlite3_close(copy) == SQLITE_OK);
    sqlite3_free(image);
    /* XANA: 12-15-2026 Image lines; a difference does not fail the check (Claude). */
    image_experiment();
    /* XANA: 12-15-2026 Image lines; a difference does not fail the check (Claude). */
    /* XANA: 12-20-2026 File lines (Claude). */
    CHECK(file_experiment(argc > 0 ? argv[0] : 0) == 0); /* XANA: 12-21-2026 The archive file (Claude): every file line is a check now */
    /* XANA: 12-20-2026 File lines (Claude). */
    puts("SQLite static check PASS " SQLITE_VERSION
         " (UPSERT, JSON, window functions, serialization, numeric checks)");
    return 0;
}
/* XANA: END SQLite 3.5x check. */
