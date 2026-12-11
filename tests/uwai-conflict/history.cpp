// Run with tests/uwai-conflict/run.py on a fresh, temporary database.
#include "RememberedConflictStore.h"
#include "sqlite/sqlite3.h"
#include <cassert>
#include <climits>
#include <iostream>

namespace store = RememberedConflictStore;

static int utility(store::Snapshot const& history, store::Pair const& pair)
{
    store::Snapshot::const_iterator it = history.find(pair);
    return it == history.end() ? 0 : it->second;
}

static int scalar(sqlite3* db, const char* sql)
{
    sqlite3_stmt* query = NULL;
    assert(sqlite3_prepare_v2(db, sql, -1, &query, NULL) == SQLITE_OK);
    assert(sqlite3_step(query) == SQLITE_ROW);
    int result = sqlite3_column_int(query, 0);
    assert(sqlite3_step(query) == SQLITE_DONE);
    assert(sqlite3_finalize(query) == SQLITE_OK);
    return result;
}

int main(int argc, char** argv)
{
    assert(argc == 2);
    assert(sqlite3_libversion_number() == 3007005);
    char const* path = argv[1];
    store::Pair const forward("PERSONALITY_A", "PERSONALITY_B");
    store::Pair const reverse("PERSONALITY_B", "PERSONALITY_A");
    store::Pair const sparse("PERSONALITY_C", "PERSONALITY_D");
    store::Pair const mixed("PERSONALITY_C", "PERSONALITY_E");

    assert(store::perGameScore(120, 3) == 40);
    assert(store::perGameScore(1, 2) == 1);
    assert(store::perGameScore(-1, 2) == -1);
    assert(store::perGameScore(INT_MAX, 1) == 50);
    assert(store::perGameScore(INT_MIN, 1) == -50);
    store::SignedWide const large = static_cast<store::SignedWide>(INT_MAX) * 40;
    assert(store::perGameScore(large, INT_MAX) == 40);
    assert(store::perGameScore(-large, INT_MAX) == -40);

    std::string games[4];
    for (int i = 0; i < 4; i++)
    {
        store::newGameID(games[i]);
        assert(!games[i].empty());
        for (int j = 0; j < i; j++)
            assert(games[j] != games[i]);
    }

    store::Snapshot scores;
    scores[forward] = 40;
    scores[reverse] = -40;
    scores[sparse] = 50;
    scores[mixed] = 40;
    std::vector<store::WarEvent> wars;
    store::WarEvent war;
    war.personalities = forward;
    war.declarationTurn = 23;
    war.evaluationTurn = 17;
    war.warPlan = 4;
    war.utility = 40;
    war.hasUtility = true;
    war.primary = true;
    wars.push_back(war);
    war.personalities = reverse;
    war.hasUtility = false;
    wars.push_back(war);
    assert(store::finishGame(games[0], scores, wars, path));

    store::Snapshot history;
    assert(store::loadSnapshot(games[1], 20, history, path));
    assert(utility(history, forward) == 8 && utility(history, reverse) == -8);
    assert(utility(history, sparse) == 10);
    store::Snapshot const frozen = history;
    assert(store::loadSnapshot(games[0], 20, history, path));
    assert(utility(history, forward) == 0); // Current game never teaches itself.

    scores.clear();
    scores[forward] = -50;
    assert(store::finishGame(games[0], scores, wars, path)); // Same save played again.
    wars.clear();
    scores[forward] = 0;
    scores[reverse] = 0;
    for (int i = 1; i < 4; i++)
    {
        scores[mixed] = (i == 1 ? 40 : -40);
        assert(store::finishGame(games[i], scores, wars, path));
    }
    assert(store::loadSnapshot("next-game", 20, history, path));
    assert(utility(history, forward) == 2 && utility(history, reverse) == -2);
    assert(utility(history, mixed) == 0); // Opposite judgments cancel.
    assert(utility(history, sparse) == 10); // Absent pairs do not dilute the denominator.
    assert(utility(frozen, forward) == 8);
    assert(store::loadSnapshot("next-game", 5, history, path));
    assert(utility(history, forward) == 1 && utility(history, reverse) == -1);
    assert(store::loadSnapshot("next-game", 100, history, path));
    assert(utility(history, sparse) == 10);
    assert(store::loadSnapshot("next-game", 0, history, path));
    assert(utility(history, sparse) == 0);

    // A failed detail write must also roll back the game ID and preceding scores.
    wars.push_back(store::WarEvent());
    assert(!store::finishGame("failed-game", scores, wars, path));

    sqlite3* db = NULL;
    assert(sqlite3_open(path, &db) == SQLITE_OK);
    assert(scalar(db, "SELECT COUNT(*) FROM rc_games") == 4);
    assert(scalar(db, "SELECT COUNT(*) FROM rc_scores") == 13);
    assert(scalar(db, "SELECT COUNT(*) FROM rc_wars") == 2);
    assert(scalar(db, "SELECT COUNT(*) FROM rc_wars WHERE utility IS NULL") == 1);
    assert(scalar(db, "SELECT utility FROM rc_wars WHERE utility IS NOT NULL") == 40);
    assert(sqlite3_close(db) == SQLITE_OK);

    history[forward] = 7;
    std::string invalidPath = std::string(path) + "/no-directory.db";
    assert(!store::loadSnapshot("next-game", 20, history, invalidPath.c_str()));
    assert(history.empty());
    std::cout << "Passed signed game averages, stable snapshots, and idempotent history on SQLite "
              << sqlite3_libversion() << std::endl;
    return 0;
}
