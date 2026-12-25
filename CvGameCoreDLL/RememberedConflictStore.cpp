#include "CvGameCoreDLL.h"
#include "RememberedConflictStore.h"
#include "sqlite/sqlite3.h"
#include <limits>

namespace RememberedConflictStore
{
namespace
{
	int const SCORE_LIMIT = 50;
	int const UTILITY_LIMIT = 10;

	int clamp(SignedWide value, int low, int high)
	{
		return (value < low ? low : (value > high ? high : static_cast<int>(value)));
	}

	SignedWide roundedRatio(SignedWide numerator, SignedWide denominator)
	{
		// Compare the remainder with its complement; 2 * remainder could overflow.
		SignedWide quotient = numerator / denominator;
		SignedWide remainder = numerator % denominator;
		SignedWide magnitude = (remainder < 0 ? -remainder : remainder);
		if (magnitude < denominator - magnitude)
			return quotient;
		return quotient + (remainder < 0 ? -1 : 1);
	}

	bool weightedUtility(SignedWide sum, SignedWide games, int weight, int& out)
	{
		// SQLite SUM over bounded INTEGER scores reports an error on overflow.
		// Check the remaining operations before multiplying, even for damaged input.
		SignedWide const maxWide = (std::numeric_limits<SignedWide>::max)();
		if (games <= 0 || games > maxWide / 100 ||
				sum > games * SCORE_LIMIT || sum < -games * SCORE_LIMIT)
			return false;
		if (weight == 0)
			out = 0;
		else
		{
			if (sum > maxWide / weight || sum < -maxWide / weight)
				return false;
			out = clamp(roundedRatio(sum * weight, games * 100),
					-UTILITY_LIMIT, UTILITY_LIMIT);
		}
		return true;
	}

	std::string defaultPath()
	{
#ifdef _WIN32
		WCHAR base[MAX_PATH];
		DWORD length = GetEnvironmentVariableW(L"LOCALAPPDATA", base, MAX_PATH);
		if (length == 0 || length >= MAX_PATH)
			length = GetEnvironmentVariableW(L"APPDATA", base, MAX_PATH);
		if (length == 0 || length >= MAX_PATH)
			return std::string();
		std::wstring folder(base, length);
		folder += L"\\MLPCiv";
		if (!CreateDirectoryW(folder.c_str(), NULL) && GetLastError() != ERROR_ALREADY_EXISTS)
			return std::string();
		std::wstring file = folder + L"\\RememberedConflict.sqlite3";
		int bytes = WideCharToMultiByte(CP_UTF8, 0, file.c_str(), -1, NULL, 0, NULL, NULL);
		if (bytes <= 0)
			return std::string();
		std::vector<char> utf8(bytes);
		if (WideCharToMultiByte(CP_UTF8, 0, file.c_str(), -1, &utf8[0], bytes, NULL, NULL) != bytes)
			return std::string();
		return std::string(&utf8[0]);
#else
		return std::string();
#endif
	}

	class Statement
	{
	public:
		Statement() : value(NULL) {}
		~Statement() { sqlite3_finalize(value); }
		bool prepare(sqlite3* db, char const* sql)
		{
			return sqlite3_prepare_v2(db, sql, -1, &value, NULL) == SQLITE_OK;
		}
		bool bindText(int index, std::string const& text)
		{
			return sqlite3_bind_text(value, index, text.c_str(), -1, SQLITE_TRANSIENT) == SQLITE_OK;
		}
		bool bindInt(int index, int number)
		{
			return sqlite3_bind_int(value, index, number) == SQLITE_OK;
		}
		bool bindOptionalInt(int index, bool known, int number)
		{
			return known ? bindInt(index, number) : sqlite3_bind_null(value, index) == SQLITE_OK;
		}
		bool insert()
		{
			return (sqlite3_step(value) == SQLITE_DONE && sqlite3_reset(value) == SQLITE_OK);
		}
		sqlite3_stmt* value;

	private:
		Statement(Statement const&);
		Statement& operator=(Statement const&);
	};

	class Database
	{
	public:
		Database() : handle(NULL) {}
		~Database()
		{
			// Closing also rolls back a transaction abandoned by any early return.
			if (handle != NULL)
				sqlite3_close(handle);
		}
		bool exec(char const* sql)
		{
			return sqlite3_exec(handle, sql, NULL, NULL, NULL) == SQLITE_OK;
		}
		bool open(char const* path)
		{
			std::string file(path == NULL ? defaultPath() : std::string(path));
			if (file.empty() || sqlite3_open(file.c_str(), &handle) != SQLITE_OK)
				return false;
			sqlite3_busy_timeout(handle, 1000);
			// XANA: 12-24-2026 Only bootstrap an empty, unversioned archive.
			int version = -1;
			if (!readVersion(version))
				return false;
			if (version != 0)
				return version == 1;
			// Another process may have installed a schema since the first probe.
			if (!exec("BEGIN IMMEDIATE;") || !readVersion(version))
				return false;
			if (version != 0)
				return version == 1 && exec("COMMIT;");
			{
				Statement objects;
				if (!objects.prepare(handle, "SELECT 1 FROM main.sqlite_master LIMIT 1") ||
						sqlite3_step(objects.value) != SQLITE_DONE)
					return false;
			}
			return exec(
				"CREATE TABLE rc_games(game_id TEXT NOT NULL PRIMARY KEY);"
				"CREATE TABLE rc_scores(game_id TEXT NOT NULL,"
				"agent_type TEXT NOT NULL,target_type TEXT NOT NULL,"
				"score INTEGER NOT NULL CHECK(typeof(score)='integer' AND score BETWEEN -50 AND 50),"
				"PRIMARY KEY(game_id,agent_type,target_type));"
				"CREATE TABLE rc_wars(game_id TEXT NOT NULL,event_index INTEGER NOT NULL,"
				"agent_type TEXT NOT NULL,target_type TEXT NOT NULL,"
				"declaration_turn INTEGER NOT NULL,evaluation_turn INTEGER,war_plan INTEGER,utility INTEGER,"
				"primary_war INTEGER NOT NULL,sponsored INTEGER NOT NULL,random_event INTEGER NOT NULL,"
				"PRIMARY KEY(game_id,event_index));"
				"PRAGMA user_version=1; COMMIT;");
		}
		sqlite3* handle;

	private:
		bool readVersion(int& version)
		{
			Statement query;
			if (!query.prepare(handle, "PRAGMA main.user_version") ||
					sqlite3_step(query.value) != SQLITE_ROW)
				return false;
			version = sqlite3_column_int(query.value, 0);
			return true;
		}
		// XANA: END empty archive bootstrap.

		Database(Database const&);
		Database& operator=(Database const&);
	};

	bool validPair(Pair const& pair)
	{
		return !pair.first.empty() && !pair.second.empty();
	}

	bool insertScores(sqlite3* db, std::string const& id, Snapshot const& scores)
	{
		Statement stmt;
		if (!stmt.prepare(db, "INSERT INTO rc_scores(game_id,agent_type,target_type,score)"
				" VALUES(?,?,?,?)") || !stmt.bindText(1, id))
			return false;
		for (Snapshot::const_iterator it = scores.begin(); it != scores.end(); ++it)
		{
			if (!validPair(it->first) || !stmt.bindText(2, it->first.first) ||
					!stmt.bindText(3, it->first.second) ||
					!stmt.bindInt(4, clamp(it->second, -SCORE_LIMIT, SCORE_LIMIT)) || !stmt.insert())
				return false;
		}
		return true;
	}

	bool insertEvents(sqlite3* db, std::string const& id, std::vector<WarEvent> const& events)
	{
		Statement stmt;
		if (!stmt.prepare(db, "INSERT INTO rc_wars(game_id,event_index,agent_type,target_type,"
				"declaration_turn,evaluation_turn,war_plan,utility,primary_war,sponsored,random_event)"
				" VALUES(?,?,?,?,?,?,?,?,?,?,?)") || !stmt.bindText(1, id))
			return false;
		for (size_t i = 0; i < events.size(); i++)
		{
			WarEvent const& event = events[i];
			if (!validPair(event.personalities) ||
					sqlite3_bind_int64(stmt.value, 2, static_cast<sqlite3_int64>(i)) != SQLITE_OK ||
					!stmt.bindText(3, event.personalities.first) || !stmt.bindText(4, event.personalities.second) ||
					!stmt.bindInt(5, event.declarationTurn) ||
					!stmt.bindOptionalInt(6, event.hasUtility, event.evaluationTurn) ||
					!stmt.bindOptionalInt(7, event.warPlan >= 0, event.warPlan) ||
					!stmt.bindOptionalInt(8, event.hasUtility, event.utility) ||
					!stmt.bindInt(9, event.primary) || !stmt.bindInt(10, event.sponsored) ||
					!stmt.bindInt(11, event.randomEvent) || !stmt.insert())
				return false;
		}
		return true;
	}
}

void newGameID(std::string& out)
{
	// SQLite's OS-seeded PRNG is independent of the synchronized Civ4 RNG.
	out.clear();
	if (sqlite3_initialize() != SQLITE_OK)
		return;
	static char const digits[] = "0123456789abcdef";
	unsigned char random[16];
	sqlite3_randomness(sizeof(random), random);
	out.resize(2 * sizeof(random));
	for (size_t i = 0; i < sizeof(random); i++)
	{
		out[2 * i] = digits[random[i] >> 4];
		out[2 * i + 1] = digits[random[i] & 15];
	}
}

int perGameScore(SignedWide sum, int count)
{
	return count <= 0 ? 0 : clamp(roundedRatio(sum, count), -SCORE_LIMIT, SCORE_LIMIT);
}

bool loadSnapshot(std::string const& currentGameID, int weightPercent, Snapshot& out, char const* path)
{
	out.clear();
	Database db;
	Statement stmt;
	if (currentGameID.empty() || !db.open(path) ||
			!stmt.prepare(db.handle, "SELECT agent_type,target_type,SUM(score),COUNT(*) FROM rc_scores"
				" WHERE game_id <> ? GROUP BY agent_type,target_type") || !stmt.bindText(1, currentGameID))
		return false;
	Snapshot values;
	int const weight = clamp(weightPercent, 0, 100);
	int rc;
	while ((rc = sqlite3_step(stmt.value)) == SQLITE_ROW)
	{
		char const* agent = reinterpret_cast<char const*>(sqlite3_column_text(stmt.value, 0));
		char const* target = reinterpret_cast<char const*>(sqlite3_column_text(stmt.value, 1));
		int utility = 0;
		if (agent == NULL || target == NULL || sqlite3_column_type(stmt.value, 2) != SQLITE_INTEGER ||
				!weightedUtility(sqlite3_column_int64(stmt.value, 2), sqlite3_column_int64(stmt.value, 3),
				weight, utility))
			return false;
		if (utility != 0)
			values[Pair(agent, target)] = utility;
	}
	if (rc != SQLITE_DONE)
		return false;
	out.swap(values);
	return true;
}

bool finishGame(std::string const& gameID, Snapshot const& perGameScores,
		std::vector<WarEvent> const& events, char const* path)
{
	Database db;
	if (gameID.empty() || !db.open(path) || !db.exec("BEGIN IMMEDIATE"))
		return false;
	Statement game;
	if (!game.prepare(db.handle, "INSERT OR IGNORE INTO rc_games(game_id) VALUES(?)") ||
			!game.bindText(1, gameID) || !game.insert())
		return false;
	if (sqlite3_changes(db.handle) > 0 && (!insertScores(db.handle, gameID, perGameScores) ||
			!insertEvents(db.handle, gameID, events)))
		return false;
	return db.exec("COMMIT");
}
}
