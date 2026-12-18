// XANA: 12-18-2026 Round 2 seed check (ChatGPT). No Civ4 symbols or disk I/O.
// Two memory connections stand in for an archive snapshot and a staging
// image. Never run this DDL on a game database. Also run with NDEBUG.
#include "ArchiveSeed.h"
#include <stdio.h>
#include <string.h>

#if defined(_MSC_VER) && _MSC_VER != 1310
#error Run the Windows archive check with the DLL compiler.
#endif

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "Archive check failed at %d: %s\n", \
    __LINE__, #x); return 1; } } while (0)
#define A "LEADERPERSONALITY_AQASHA"
#define N "LEADERPERSONALITY_NERATH"
#define R "LEADERPERSONALITY_RUSA"

namespace
{
    bool bind(sqlite3_stmt* s, int i, const char* text)
    {
        return sqlite3_bind_text(s, i, text, -1, SQLITE_TRANSIENT) == SQLITE_OK;
    }

    int freeze(sqlite3* archive, sqlite3* stage)
    {
        using namespace ArchiveSeed;
        char sql[sizeof(pairSQL) + sizeof(scopeSQL) + sizeof(groupBySQL)];
        sqlite3_snprintf(static_cast<int>(sizeof(sql)), sql, "%s%s%s",
            pairSQL, scopeSQL, groupBySQL);
        sqlite3_stmt* src = 0;
        sqlite3_stmt* dst = 0;
        CHECK(sqlite3_exec(stage, "BEGIN", 0, 0, 0) == SQLITE_OK);
        CHECK(sqlite3_prepare_v2(archive, sql, -1, &src, 0) == SQLITE_OK);
        CHECK(bind(src, sqlite3_bind_parameter_index(src, ":domain"), "play"));
        CHECK(bind(src, sqlite3_bind_parameter_index(src, ":rules"), "test"));
        CHECK(bind(src, sqlite3_bind_parameter_index(src, ":current"), "self"));
        CHECK(bind(src, sqlite3_bind_parameter_index(src, ":series"), "A"));
        CHECK(bind(src, sqlite3_bind_parameter_index(src, ":season"), "1"));
        CHECK(bind(src, sqlite3_bind_parameter_index(src, ":pool"), "shared"));
        CHECK(sqlite3_bind_int(src, sqlite3_bind_parameter_index(src, ":localScope"), 2)
            == SQLITE_OK);
        CHECK(sqlite3_prepare_v2(stage, "INSERT INTO SeedPair VALUES(?,?,?,?)",
            -1, &dst, 0) == SQLITE_OK);
        int rc = 0;
        int pairs = 0;
        while ((rc = sqlite3_step(src)) == SQLITE_ROW)
        {
            CHECK(sqlite3_column_type(src, 2) == SQLITE_INTEGER);
            CHECK(sqlite3_column_type(src, 3) == SQLITE_INTEGER);
            for (int i = 0; i < 4; ++i)
                CHECK(sqlite3_bind_value(dst, i+1, sqlite3_column_value(src, i)) == SQLITE_OK);
            CHECK(sqlite3_step(dst) == SQLITE_DONE);
            CHECK(sqlite3_reset(dst) == SQLITE_OK);
            ++pairs;
        }
        CHECK(rc == SQLITE_DONE && pairs == 2);
        CHECK(sqlite3_finalize(src) == SQLITE_OK);
        CHECK(sqlite3_finalize(dst) == SQLITE_OK);
        CHECK(sqlite3_exec(stage, "COMMIT", 0, 0, 0) == SQLITE_OK);
        return 0;
    }

    int checkPair(sqlite3* db, const char* a, const char* b, int count, int expected)
    {
        sqlite3_stmt* s = 0;
        CHECK(sqlite3_prepare_v2(db, ArchiveSeed::readPairSQL, -1, &s, 0) == SQLITE_OK);
        CHECK(bind(s, 1, a) && bind(s, 2, b));
        if (count != 0)
        {
            int u = 0;
            CHECK(sqlite3_step(s) == SQLITE_ROW);
            CHECK(sqlite3_column_int64(s, 1) == count);
            CHECK(ArchiveSeed::weighted(sqlite3_column_int64(s, 0),
                sqlite3_column_int64(s, 1), 20, u) && u == expected);
        }
        CHECK(sqlite3_step(s) == SQLITE_DONE);
        CHECK(sqlite3_finalize(s) == SQLITE_OK);
        return 0;
    }
}

int main()
{
    using ArchiveSeed::weighted;
    int u = 0;
    CHECK(weighted(-5, 2, 20, u) && u == -1);
    CHECK(weighted(5, 2, 20, u) && u == 1);
    CHECK(weighted(-50, 1, 125, u) && u == -10);
    CHECK(weighted(40, 1, 0, u) && u == 0);
    CHECK(!weighted(0, 0, 20, u) && !weighted(51, 1, 20, u));
    const sqlite3_int64 high = ArchiveSeed::maxSigned;
    CHECK(!weighted(0, high, 20, u) && !weighted(high / 4, high / 100, 100, u));
    CHECK(weighted(-40 * static_cast<sqlite3_int64>(100000000), 100000000, 20, u)
        && u == -8);
    sqlite3* archive = 0;
    sqlite3* stage = 0;
    CHECK(sqlite3_open(":memory:", &archive) == SQLITE_OK);
    CHECK(sqlite3_open(":memory:", &stage) == SQLITE_OK);
    CHECK(sqlite3_exec(archive,
        "CREATE TABLE rc_games(game_id TEXT PRIMARY KEY,domain_id,rules_key,series_id,season_id,pool_id);"
        "CREATE TABLE rc_scores(game_id,agent_type,target_type,score,"
        "PRIMARY KEY(game_id,agent_type,target_type));"
        "INSERT INTO rc_games VALUES('g','play','test','A','1','shared'),"
        "('p','play','test','B','2','shared'),('old','play','test','A','2',NULL),"
        "('self','play','test','A','1','shared'),('bad','other','test','A','1','shared');"
        "INSERT INTO rc_scores VALUES('g','" A "','" N "',40),('g','" N "','" R "',-40),"
        "('p','" N "','" R "',-40),('old','" N "','" R "',50),"
        "('self','" N "','" R "',50),('bad','" N "','" R "',50);", 0, 0, 0) == SQLITE_OK);
    CHECK(sqlite3_exec(stage, "PRAGMA page_size=1024", 0, 0, 0) == SQLITE_OK);
    CHECK(sqlite3_exec(stage, ArchiveSeed::pairDDL, 0, 0, 0) == SQLITE_OK);
    CHECK(freeze(archive, stage) == 0);
    CHECK(checkPair(stage, A, N, 1, 8) == 0);
    CHECK(checkPair(stage, N, R, 2, -8) == 0);
    CHECK(sqlite3_exec(archive, "DELETE FROM rc_scores", 0, 0, 0) == SQLITE_OK);
    CHECK(sqlite3_close(archive) == SQLITE_OK);
    sqlite3_int64 bytes = 0;
    unsigned char* image = sqlite3_serialize(stage, "main", &bytes, 0);
    CHECK(image && bytes > 0 && bytes % 1024 == 0 && bytes <= 16 * 1024 * 1024);
    CHECK(sqlite3_close(stage) == SQLITE_OK);
    sqlite3* loaded = 0;
    CHECK(sqlite3_open(":memory:", &loaded) == SQLITE_OK);
    CHECK(sqlite3_deserialize(loaded, "main", image, bytes, bytes,
        SQLITE_DESERIALIZE_FREEONCLOSE | SQLITE_DESERIALIZE_RESIZEABLE) == SQLITE_OK);
    CHECK(checkPair(loaded, N, R, 2, -8) == 0);
    CHECK(checkPair(loaded, R, N, 0, 0) == 0);
    CHECK(sqlite3_close(loaded) == SQLITE_OK);
    printf("Archive seed C++03 PASS SQLite %s: scoped pairs, frozen reload, signed 64-bit utility\n",
        sqlite3_libversion());
    return 0;
}
// XANA: END Round 2 seed check.
