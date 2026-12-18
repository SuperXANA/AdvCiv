#ifndef ADV_CIV_ARCHIVE_SEED_LAB_H
#define ADV_CIV_ARCHIVE_SEED_LAB_H

// XANA: 12-18-2026 Round 2 laboratory only (ChatGPT).
// The console probe and the offline lab share the queries below. No game hook.
// The caller validates the scope, binds NULL for a disabled shared pool,
// and selects 0 (no local scope), 1 (series) or 2 (season within series).
#include "sqlite3.h"


namespace ArchiveSeed
{
    // Keep the console probe on the same CRT dependencies as check35x.c.
    const sqlite3_int64 maxSigned = static_cast<sqlite3_int64>(
        static_cast<sqlite3_uint64>(-1) >> 1);
    const char scopeSQL[] =
        " FROM main.rc_scores AS s JOIN main.rc_games AS g ON g.game_id=s.game_id"
        " WHERE g.game_id<>:current AND g.domain_id=:domain AND g.rules_key=:rules"
        " AND ((:localScope IN (1,2) AND g.series_id=:series"
        " AND (:localScope=1 OR g.season_id=:season)) OR g.pool_id=:pool)";

    const char pairDDL[] =
        "CREATE TABLE SeedPair(agent TEXT NOT NULL,target TEXT NOT NULL,"
        "total INTEGER NOT NULL,n INTEGER NOT NULL CHECK(n>0),"
        "PRIMARY KEY(agent,target)) STRICT, WITHOUT ROWID;";

    const char groupBySQL[] =
        " GROUP BY s.agent_type,s.target_type ORDER BY s.agent_type,s.target_type";

    const char pairSQL[] =
        "SELECT s.agent_type,s.target_type,SUM(s.score),COUNT(*)";

    const char readPairSQL[] =
        "SELECT total,n FROM main.SeedPair WHERE agent=? AND target=?";

    // Input is a sum of bounded, per-game scores. No signed abs(INT64_MIN)
    // or multiplication before validation. Round once, ties away from zero.
    inline bool weighted(sqlite3_int64 total, sqlite3_int64 n, int percent, int& out)
    {
        out = 0;
        const sqlite3_int64 high = maxSigned;
        if (n < 1 || n > high / 100 || total < -50 * n || total > 50 * n)
            return false;
        if (percent <= 0)
            return true;
        const int w = (percent > 100 ? 100 : percent);
        const sqlite3_int64 magnitude = (total < 0 ? -total : total);
        if (magnitude > high / w)
            return false;
        const sqlite3_int64 den = n * 100;
        const sqlite3_int64 num = magnitude * w;
        const sqlite3_int64 rem = num % den;
        const int u = static_cast<int>(num / den) + (rem >= den - rem ? 1 : 0);
        out = (total < 0 ? -1 : 1) * (u > 10 ? 10 : u);
        return true;
    }
}
// XANA: END Round 2 laboratory.
#endif
