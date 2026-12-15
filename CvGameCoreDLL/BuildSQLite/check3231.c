/* XANA: 12-14-2026 Check the exact static library outside Civ4 (ChatGPT).
   Use in-memory databases only. Also run with NDEBUG, so no assert(). */
#include <float.h>
#include <stdio.h>
#include <string.h>
#include "sqlite3.h"

#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr, "SQLite check failed at line %d: %s\n", __LINE__, #x); \
    return 1; \
} } while (0)

int main(void)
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
    CHECK(sqlite3_libversion_number() == 3023001);
    CHECK(strcmp(sqlite3_sourceid(), SQLITE_SOURCE_ID) == 0);
    CHECK(sqlite3_threadsafe() == SQLITE_THREADSAFE);
    CHECK(sqlite3_open(":memory:", &db) == SQLITE_OK);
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
    puts("SQLite 3.23.1 PASS: binds, WHERE, sort, serialize/deserialize, "
         "preserved text, signed infinities, underflow and finite 1e308.");
    return 0;
}
