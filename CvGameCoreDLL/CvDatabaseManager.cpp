#include "CvGameCoreDLL.h"
#include "CvDatabaseManager.h"
#include "CvGame.h"
#include "SQLiteConnection.h"
#include "CvDatabaseFwd.h"
#include "CvGameDatabaseSchema.h" // XANA: 12-16-2026 Schema compiled into the DLL (Claude)
#include "CvArchiveDatabaseSchema.h" // XANA: 12-21-2026 The archive file's tables (Claude)
// XANA: 12-23-2026 The reader of the seed (Claude)
#include "CvSeedData.h"
#include <algorithm>
#include <map>
#include <set>
// XANA: 12-23-2026 The reader of the seed (Claude)

// XANA: 12-16-2026 Per-game database in the savegame (Claude)
namespace
{
	/*	A new database gets this page size (docs/SQLiteSerialization.md, E3),
		and an image from a savegame must have it. */
	const int DATABASE_PAGE_SIZE = 1024;
	/*	Upper bound of an image, enforced by SQLite while the game writes
		(applySizeLimit) and checked when loading. A later DLL may raise it up
		to MAX_SECTION_IMAGE_BYTES without a new savegame flag: this DLL then
		skips a larger image and reads the rest of the savegame on. */
	const int MAX_DATABASE_IMAGE_BYTES = 16 * 1024 * 1024;
	/*	The largest block that FDataStreamBase writes: it refuses 32 MiB and
		more (SANITIZE_WRITE_COUNT). A larger size cannot have been written,
		so the savegame is damaged. */
	const int MAX_SECTION_IMAGE_BYTES = 32 * 1024 * 1024 - 1;
	/*	sqlite3.h advises a buffer some 20 bytes longer than an image of
		uncertain origin: a malformed image can make SQLite read that far
		beyond its end. */
	const int IMAGE_SPARE_BYTES = 20;
	/*	XANA: 12-18-2026 (Claude) News about the database is shown on screen
		only after this many updates of the game: at the start of a game, the
		interface is not ready for a message at once (the mod itself waits
		until turn slice 7 before it switches the resource layer on). */
	const int STATUS_DELAY_UPDATES = 8;

	// 32-bit FNV-1a, as in CvSQLCommand.cpp
	unsigned int hashBytes(const unsigned char* pBytes, int iSize)
	{
		unsigned int uiHash = 2166136261u;
		for (int i = 0; i < iSize; i++)
			uiHash = (uiHash ^ pBytes[i]) * 16777619u;
		return uiHash;
	}

	unsigned int bigEndian(const unsigned char* pBytes, int iBytes)
	{
		unsigned int uiValue = 0;
		for (int i = 0; i < iBytes; i++)
			uiValue = (uiValue << 8) | pBytes[i];
		return uiValue;
	}

	/*	What the first 100 bytes say, before SQLite sees any of them. An
		image that sqlite3_serialize has made of a database of this manager
		passes, so the comparisons are exact. */
	bool isImageHeaderPlausible(const unsigned char* pImage, int iSize)
	{
		if (iSize < DATABASE_PAGE_SIZE || iSize > MAX_DATABASE_IMAGE_BYTES ||
			iSize % DATABASE_PAGE_SIZE != 0)
		{
			return false;
		}
		if (std::memcmp(pImage, "SQLite format 3\0", 16) != 0)
			return false;
		if (bigEndian(pImage + 16, 2) != static_cast<unsigned int>(DATABASE_PAGE_SIZE))
			return false;
		// Write and read version 1 (rollback journal). An image marked as WAL cannot be opened.
		if (pImage[18] != 1 || pImage[19] != 1)
			return false;
		if (bigEndian(pImage + 28, 4) != static_cast<unsigned int>(iSize / DATABASE_PAGE_SIZE))
			return false;
		return (bigEndian(pImage + 56, 4) == 1); // Text encoding: UTF-8
	}

	/*	All rows of a query as one string: a line per row, the columns
		separated by '|'. False if SQLite reports an error. */
	bool queryText(sqlite3* pDatabase, const char* szSQL, std::string& szOut)
	{
		szOut.clear();
		sqlite3_stmt* pStatement = NULL;
		if (sqlite3_prepare_v2(pDatabase, szSQL, -1, &pStatement, NULL) != SQLITE_OK)
			return false;
		int iResult = sqlite3_step(pStatement);
		for (; iResult == SQLITE_ROW; iResult = sqlite3_step(pStatement))
		{
			int const iColumns = sqlite3_column_count(pStatement);
			for (int i = 0; i < iColumns; i++)
			{
				const unsigned char* szText = sqlite3_column_text(pStatement, i);
				if (i > 0)
					szOut += '|';
				if (szText != NULL)
					szOut += reinterpret_cast<const char*>(szText);
			}
			szOut += '\n';
		}
		sqlite3_finalize(pStatement);
		return (iResult == SQLITE_DONE);
	}

	// XANA: 12-18-2026 (Claude) For the status line: the Debug DLL (and an Assert build) has assertions
#ifdef FASSERT_ENABLE
	const char* const ASSERTIONS = "on";
#else
	const char* const ASSERTIONS = "off";
#endif

	// Without the root pages: where a table starts is not part of its definition
	const char* const SCHEMA_QUERY =
			"SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY type, name;";

	/*	Runs those of the iNumSteps steps at pSteps that belong to the
		versions after iFromVersion, up to iToVersion. No transaction of its
		own.
		XANA: 12-21-2026 (Claude) The steps are a parameter, so that the
		archive file's steps (stage 2) can be run by the same code. */
	bool runSchemaSteps(sqlite3* pDatabase, GameDatabaseSchema::Step const* pSteps,
		int iNumSteps, int iFromVersion, int iToVersion)
	{
		for (int i = 0; i < iNumSteps; i++)
		{
			GameDatabaseSchema::Step const& kStep = pSteps[i];
			if (kStep.iVersion > iFromVersion && kStep.iVersion <= iToVersion &&
				sqlite3_exec(pDatabase, kStep.szSQL, NULL, NULL, NULL) != SQLITE_OK)
			{
				return false;
			}
		}
		return true;
	}

	/*	The tables of schema version iVersion, as SCHEMA_QUERY lists them:
		built from the steps on a database of its own. An image of that
		version has to have exactly these. */
	bool schemaOfVersion(int iVersion, std::string& szSchema)
	{
		sqlite3* pDatabase = NULL;
		bool const bBuilt = (sqlite3_open_v2(":memory:", &pDatabase,
				SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, NULL) == SQLITE_OK &&
				runSchemaSteps(pDatabase, GameDatabaseSchema::aSteps,
				GameDatabaseSchema::iNumSteps, 0, iVersion) &&
				queryText(pDatabase, SCHEMA_QUERY, szSchema));
		// (sqlite3_open_v2 can return a handle even on failure)
		if (pDatabase != NULL && sqlite3_close(pDatabase) != SQLITE_OK)
			return false;
		return bBuilt;
	}
}
// XANA: 12-16-2026 Per-game database in the savegame (Claude)

CvDatabaseManager::CvDatabaseManager() : m_sqlite(NULL), m_bDoCache(false), m_bSqlLoaded(false), m_bActive(false), m_iTransactionGeneration(0), m_bTransactionOpen(false), m_uiOwnerThread(0),
	// XANA: 12-18-2026 Database status on screen (Claude)
	m_iStatusImageBytes(0), m_uiStatusImageHash(0), m_iStatusError(0), m_iNotedError(0),
	m_uiStatusThread(0), m_iStatusUpdates(0), m_bStatusDatabase(false),
	m_bStatusProblem(false), m_bStatusPending(false), m_bSaveAnnounced(false),
	m_uiSaveThread(0)
{
	m_szStatusEvent[0] = m_szStatusGame[0] = '\0'; // XANA: 12-18-2026 (Claude)
	m_iLoadedVersion = 0; // XANA: 12-21-2026 (Claude)
	// XANA: 12-14-2026 SQL command net message (Claude)
	resetCommandDigest();
	// XANA: 12-14-2026 SQL command net message (Claude)
}

CvDatabaseManager::~CvDatabaseManager()
{
	uninit();
}

bool CvDatabaseManager::exec(const CvString& szSQL)
{
	if (!isValid() || !szSQL.GetCString())
	{
		return false;
	}
	bool bOK = m_sqlite->exec(szSQL);
	refreshTransactionState();
	return bOK;
}

// XANA: 10-27-2026 Configure connection-wide integrity before schema transactions.
bool CvDatabaseManager::configureConnection()
{
	if (m_sqlite == NULL || !m_sqlite->isValid())
		return false;
	installTransactionTracking();
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	// Takes effect only before the first table exists (E8)
	char szPageSize[48];
	sprintf(szPageSize, "PRAGMA page_size = %d;", DATABASE_PAGE_SIZE);
	if (!m_sqlite->exec(szPageSize))
		return false;
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	if (!m_sqlite->exec("PRAGMA foreign_keys = ON;"))
		return false;
	sqlite3_stmt* pStatement = NULL;
	if (!m_sqlite->prepare(pStatement, "PRAGMA foreign_keys;"))
		return false;
	bool bEnabled = sqlite3_step(pStatement) == SQLITE_ROW &&
		sqlite3_column_int(pStatement, 0) == 1;
	sqlite3_finalize(pStatement);
	return bEnabled;
}
// XANA: END connection integrity configuration.

// XANA: 10-27-2026 Observe boundaries before each statement and after execution.
// The trace callback catches intermediate COMMIT; BEGIN; boundaries in a batch,
// including read-only transactions that do not invoke SQLite's commit hook.
void CvDatabaseManager::installTransactionTracking()
{
	m_bTransactionOpen = sqlite3_get_autocommit(m_sqlite->m_database) == 0;
	sqlite3_trace(m_sqlite->m_database, traceTransactionState, this);
}

void CvDatabaseManager::traceTransactionState(void* pManager, const char*)
{
	static_cast<CvDatabaseManager*>(pManager)->refreshTransactionState();
}

void CvDatabaseManager::refreshTransactionState()
{
	bool bOpen = m_sqlite != NULL && m_sqlite->isValid() &&
		sqlite3_get_autocommit(m_sqlite->m_database) == 0;
	if (bOpen != m_bTransactionOpen)
	{
		++m_iTransactionGeneration;
		m_bTransactionOpen = bOpen;
	}
}

unsigned long CvDatabaseManager::getTransactionGeneration()
{
	refreshTransactionState();
	return m_iTransactionGeneration;
}

bool CvDatabaseManager::isTransactionCurrent(unsigned long iGeneration)
{
	refreshTransactionState();
	return isValid() && m_bTransactionOpen &&
		iGeneration == m_iTransactionGeneration;
}
// XANA: END transaction generation tracking.

bool CvDatabaseManager::isValid() const
{
	/*	XANA: 12-16-2026 (Claude) Also asks for the game mode: when a
		single-player savegame is loaded into another kind of game, the EXE
		announces that kind only after the game has been read. */
	return ((m_sqlite && m_bActive && m_bSqlLoaded && isGameModeSupported()) ?
			m_sqlite->isValid() : false);
}

// XANA: 01-02-2027 The database in network games (Claude)
// See CvDatabaseManager.h. (init notes the thread, for each database anew.)
bool CvDatabaseManager::isOwnerThread() const
{
	return (GetCurrentThreadId() == m_uiOwnerThread);
}
// XANA: 01-02-2027 The database in network games (Claude)

bool CvDatabaseManager::init()
{
	if (isValid())
		return true;
	// XANA: 12-18-2026 (Claude) What the screen has not shown of the game before is not for this one
	m_bStatusPending = false;
	if (!uninit())
	{
		// XANA: 12-18-2026 (Claude) Statements of the previous database are still in use
		logEvent("no database: the previous one could not be closed", 0, 0, STATUS_PROBLEM);
		return false;
	}
	if (SQL_SCHEMA_VERSION <= 0) // (no schema; not the case since 12-16-2026)
		return false;
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	if (!isGameModeSupported())
	{
		/*	XANA: 12-18-2026 (Claude) Said, so that a game without a
			database can be told from a DLL that does nothing at all */
		/*	XANA: 12-20-2026 (Claude) No game at all: the EXE resets the
			game before it loads another one, and when it returns to the
			menu. Seen in the first runs just before every load, where it
			read like a fault. For the log only. */
		if (GC.getInitCore().getType() == GAME_NONE)
			logEvent("no game is set up: no database", 0, 0, STATUS_LOG_ONLY);
		else logEvent("no database in this kind of game", 0, 0, STATUS_NEWS);
		return false;
	}
	/*	Always a new, empty database in memory. A savegame replaces it with
		its image (loadImage); nothing is read from a file. */
	m_sqlite = new SQLiteConnection(":memory:");
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	if (!m_sqlite->open())
	{
		noteError(m_sqlite->m_iOpenResult); // XANA: 12-18-2026 (Claude)
		uninit();
		logEvent("no database: the connection did not open", 0, 0, STATUS_PROBLEM); // XANA: 12-16-2026 (Claude)
		return false;
	}
	if (!configureConnection())
	{
		noteError(lastError()); // XANA: 12-18-2026 (Claude)
		uninit();
		logEvent("no database: the connection could not be configured", 0, 0, STATUS_PROBLEM); // XANA: 12-16-2026 (Claude)
		return false;
	}

	// XANA: 10-27-2026 Bootstrap through the private connection. Public queries
	// stay unavailable until the schema has been successfully verified.
	int iVersion = -1;
	bool bReady = testSchemaVersion(iVersion);
	if (!bReady && iVersion == 0)
		bReady = writeSchemaToDatabase(0); // XANA: 12-16-2026 All steps (Claude)
	if (bReady)
		bReady = testSchemaVersion(iVersion);
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	// XANA: 12-18-2026 (Claude) Which of the steps failed
	const char* szFailed = NULL;
	if (!bReady)
	{
		szFailed = "no database: the schema could not be installed";
		noteError(lastError()); // (a statement failed; the next two note their own results)
	}
	else if (!makeLoaded())
		szFailed = "no database: its image could not be made";
	else if (!applySizeLimit())
		szFailed = "no database: the size limit could not be set";
	if (szFailed != NULL)
	{
		uninit();
		logEvent(szFailed, 0, 0, STATUS_PROBLEM);
		return false;
	}
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	m_bActive = true;
	m_bSqlLoaded = true;
	m_bDoCache = true;
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	m_uiOwnerThread = GetCurrentThreadId();
	logState("new database", STATUS_NEWS);
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	return true;
}

bool CvDatabaseManager::uninit()
{
	// XANA: 12-14-2026 SQL command net message (Claude)
	/*	CvGame resets the database whenever a game is started or loaded, so
		the digest starts over there.
		XANA: 12-16-2026 (Claude) loadImage then puts back the counter and
		digest that were saved with the image, so a loaded game continues
		with the numbers of its save. */
	resetCommandDigest();
	m_iLoadedVersion = 0; // XANA: 12-21-2026 (Claude) Whatever comes next is not that savegame's image
	// XANA: 12-14-2026 SQL command net message (Claude)
	++m_iTransactionGeneration;
	m_bTransactionOpen = false;
	m_bDoCache = false;
	clearStatementPool();
	m_bActive = false;
	m_bSqlLoaded = false;
	if (m_sqlite != NULL && m_sqlite->close())
		SAFE_DELETE(m_sqlite);
	// Outstanding borrowed statements can return safely, then close can retry.
	return m_sqlite == NULL;
}

// XANA: 12-14-2026 SQL command net message (Claude)
void CvDatabaseManager::resetCommandDigest()
{
	m_iCommandsExecuted = 0;
	m_uiCommandDigest = 2166136261u; // FNV-1a offset basis
}

/*	Called by CvSQLCommand::execute, also when the write has failed.
	uiDigest is the current digest with the command already folded in
	(CvSQLCommand::hash); the outcome is added here. */
void CvDatabaseManager::noteCommandExecuted(unsigned int uiDigest, bool bSuccess)
{
	m_iCommandsExecuted++;
	m_uiCommandDigest = (uiDigest ^ (bSuccess ? 1u : 0u)) * 16777619u;
}
// XANA: 12-14-2026 SQL command net message (Claude)

sqlite3_stmt* CvDatabaseManager::prepareStatementFromCache(const CvString& szKey, const CvString& szSQL)
{
	if (!isValid() || !szKey.GetCString())
	{
		return NULL;
	}
	StatementPool::iterator it = m_statementPool.find(szKey);
	if (it != m_statementPool.end())
	{
		std::vector<sqlite3_stmt*>& vPool = it->second;
		// XANA (note): If we have cached a statement like this before, meaning the vector pool wasn't empty, give what we found back to the caller now so it can be processed immediately.
		if (!vPool.empty())
		{
			sqlite3_stmt* pStatement = vPool.back();
			vPool.pop_back();
			const char* szCachedSQL = sqlite3_sql(pStatement);
			if (szCachedSQL != NULL && szSQL == szCachedSQL)
				return pStatement;
			sqlite3_finalize(pStatement);
		}
	}
	/* XANA (note): If we fell through when checking against szKey's vector storage, there's clearly nothing to use here from our memory.
	We'll get a new statement ready now, using the query text for szSQL, and the caller will automatically add it back to the cache once it's finished processing. */
	sqlite3_stmt* pStatement = NULL;
	if (prepare(pStatement, szSQL))
	{
		return pStatement;
	}
	else
	{
		pStatement = NULL;
	}
	return NULL;
}

void CvDatabaseManager::returnStatementToCache(const CvString& szKey, sqlite3_stmt*& kStatement)
{
	if (!kStatement) // XANA (note): Don't push NULL pointers to the cache, just return to keep things operating normally
	{
		return;
	}
	if (isValid() && m_bDoCache && szKey.GetCString())
	{
		sqlite3_reset(kStatement);
		sqlite3_clear_bindings(kStatement);
		m_statementPool[szKey].push_back(kStatement);
	}
	// XANA (note): If the database isn't ready, for example when the game shutdown process has started, or if we aren't in a position to perform caching, we shouldn't keep anything to save on memory space.
	else
	{
		sqlite3_finalize(kStatement);
	}
	kStatement = NULL; // XANA (note): Clear the caller's statement pointer that it was holding, since we have taken ownership of it in the cache or deleted it if the game is closing, to guard against problems with the game memory
}

void CvDatabaseManager::clearStatementPool()
{
	for (StatementPool::iterator it = m_statementPool.begin(); it != m_statementPool.end(); ++it)
	{
		std::vector<sqlite3_stmt*>& vPool = it->second;
		for (int j = 0; j < (int)vPool.size(); ++j)
		{
			if (vPool[j] != NULL)
			{
				sqlite3_finalize(vPool[j]);
				vPool[j] = NULL;
			}
		}
		vPool.clear();
	}
	m_statementPool.clear();
}

bool CvDatabaseManager::prepare(sqlite3_stmt*& kStatement, const CvString& szSQL)
{
	if (!isValid() || !szSQL.GetCString())
	{
		return false;
	}
	return m_sqlite->prepare(kStatement, szSQL);
}

bool CvDatabaseManager::testSchemaVersion(int& iVersion)
{
	iVersion = -1;
	if (m_sqlite == NULL || !m_sqlite->isValid())
		return false;
	sqlite3_stmt* pStatement = NULL;
	if (!m_sqlite->prepare(pStatement, "PRAGMA user_version;"))
		return false;
	if (sqlite3_step(pStatement) == SQLITE_ROW)
		iVersion = sqlite3_column_int(pStatement, 0);
	sqlite3_finalize(pStatement);
	// Version zero denotes an uninitialized schema, not a supported version.
	return SQL_SCHEMA_VERSION > 0 && iVersion == SQL_SCHEMA_VERSION;
}

// XANA: 12-16-2026 Per-game database in the savegame (Claude)
/*	Runs the schema steps of the versions after iFromVersion: all of them
	for a new database, the later ones for an image from an older DLL. Then
	stamps the database with SQL_SCHEMA_VERSION. All or nothing. */
bool CvDatabaseManager::writeSchemaToDatabase(int iFromVersion)
{
	if (m_sqlite == NULL || !m_sqlite->isValid() ||
		!m_sqlite->exec("BEGIN IMMEDIATE;"))
	{
		return false;
	}
	bool bInstalled = runSchemaSteps(m_sqlite->m_database, GameDatabaseSchema::aSteps,
			GameDatabaseSchema::iNumSteps, iFromVersion, SQL_SCHEMA_VERSION);
	if (bInstalled)
	{
		// user_version is transactional: it is set only if all of the above succeeded
		char szVersion[48];
		sprintf(szVersion, "PRAGMA user_version = %d;", SQL_SCHEMA_VERSION);
		bInstalled = m_sqlite->exec(szVersion);
	}
	int iVersion = -1;
	if (bInstalled && testSchemaVersion(iVersion) && m_sqlite->exec("COMMIT;"))
		return true;
	noteError(lastError()); // XANA: 12-18-2026 (Claude) Before ROLLBACK replaces it
	m_sqlite->exec("ROLLBACK;");
	return false;
}

/*	Whether a game of this kind has a database. (Single player only until
	January 2, 2027.) In a network game every machine has a database of its
	own, and the host's messages make the rows that need one source
	(CvGameNetwork.cpp). PBEM and hotseat have not been looked at, and the
	server of a Pitboss game has no player who could send. The types are named
	one by one: the opening menu (GAME_NONE) and a replay are not games, and
	CvGame::isGameMultiPlayer can be told to feign single player (advc.135c).
	While a savegame is read, the type is the one that the save was made in
	(CvInitCore::write); the EXE sets the type of the session afterwards.
	isValid asks again for that reason. */
bool CvDatabaseManager::isGameModeSupported()
{
	return (isLoopMemoryMode() && !GC.getInitCore().getPitboss());
}

// XANA: 01-02-2027 The database in network games (Claude)
/*	Whether the AI of a game of this kind may have the history of past games
	(CvGame::getLoopHistory). By the type alone: all machines of a network
	game have to agree on it in every update, and nothing in the DLL shows
	that the players of a Pitboss game know its mode. A savegame with a
	history can be played on as a Pitboss game; nobody gives such a game a
	history that it does not bring along. */
bool CvDatabaseManager::isLoopMemoryMode()
{
	switch (GC.getInitCore().getType())
	{
	case GAME_SP_NEW:
	case GAME_SP_SCENARIO:
	case GAME_SP_LOAD:
	case GAME_MP_NEW:
	case GAME_MP_SCENARIO:
	case GAME_MP_LOAD:
		return true;
	default:
		return false;
	}
}
// XANA: 01-02-2027 The database in network games (Claude)

/*	Turns the new database into one that lives in a single buffer, which is
	what sqlite3_deserialize produces. Only two databases of that kind can be
	compared byte for byte, and only such a database hands out its image
	without a copy (docs/SQLiteSerialization.md, rule 3). */
bool CvDatabaseManager::makeLoaded()
{
	sqlite3* pDatabase = m_sqlite->m_database;
	sqlite3_int64 iBytes = 0;
	unsigned char* pImage = sqlite3_serialize(pDatabase, "main", &iBytes, 0);
	if (pImage == NULL)
	{
		noteError(SQLITE_NOMEM); // XANA: 12-18-2026 (Claude)
		return false;
	}
	// The new database has to pass the checks that loadImage applies to a save
	if (iBytes > MAX_DATABASE_IMAGE_BYTES ||
		!isImageHeaderPlausible(pImage, static_cast<int>(iBytes)))
	{
		sqlite3_free(pImage);
		return false;
	}
	/*	pImage is from sqlite3_malloc64. With FREEONCLOSE, SQLite owns it from
		this call on and releases it, also when the call fails. */
	// XANA: 12-18-2026 (Claude) The result is kept for the status line
	int const iResult = sqlite3_deserialize(pDatabase, "main", pImage, iBytes, iBytes,
			SQLITE_DESERIALIZE_FREEONCLOSE | SQLITE_DESERIALIZE_RESIZEABLE);
	noteError(iResult);
	return (iResult == SQLITE_OK);
}

/*	A write that would make the image larger fails with SQLITE_FULL, at the
	same statement on every machine. sqlite3_deserialize resets the limit to
	SQLite's default, so this follows every load. */
bool CvDatabaseManager::applySizeLimit()
{
	sqlite3_int64 iLimit = MAX_DATABASE_IMAGE_BYTES;
	// XANA: 12-18-2026 (Claude) The result is kept for the status line
	int const iResult = sqlite3_file_control(m_sqlite->m_database, "main",
			SQLITE_FCNTL_SIZE_LIMIT, &iLimit);
	noteError(iResult);
	return (iResult == SQLITE_OK);
}

/*	Current-game section, followed by the CvGame history from flag 30:
		int   size of the image in bytes; 0 if the game has no database
	and, only if the size is not 0,
		uint  FNV-1a hash of the image
		int   number of commands executed (getNumCommandsExecuted)
		uint  command digest (getCommandDigest)
		byte  the image, as sqlite3_serialize returns it
	The two command numbers live in this object, not in the database. */
void CvDatabaseManager::saveImage(FDataStreamBase* pStream)
{
	int iSize = 0;
	const unsigned char* pImage = NULL;
	unsigned char* pCopy = NULL;
	// XANA: 12-18-2026 Database status on screen (Claude)
	bool const bDatabase = isValid();
	bool bOtherThread = false;
	bool bIdle = true;
	// XANA: 12-18-2026 Database status on screen (Claude)
	if (bDatabase)
	{
		/*	Whether the EXE writes savegames from the thread that runs the
			game: in the first run in a game (December 18, 2026) it did, for
			autosaves and a save by hand; a quick save has not been seen yet.
			SQLite is built without mutexes (SQLITE_THREADSAFE=0), which is
			safe as long as the two never run at the same time. Every line of
			sqlite.log names both threads; the assertion speaks up once. */
		static bool bThreadReported = false;
		bOtherThread = (GetCurrentThreadId() != m_uiOwnerThread); // XANA: 12-18-2026 (Claude)
		if (bOtherThread && !bThreadReported)
		{
			bThreadReported = true;
			FErrorMsg("The database is saved by another thread than the one that opened it");
		}
		sqlite3* pDatabase = m_sqlite->m_database;
		/*	Inside a transaction, the image would lack the uncommitted rows
			or be a damaged database (E6). */
		bIdle = (sqlite3_txn_state(pDatabase, "main") == SQLITE_TXN_NONE);
		FAssertMsg(bIdle, "The game is being saved inside a database transaction");
		if (bIdle)
		{
			sqlite3_int64 iBytes = 0;
			// The live buffer; nothing to release
			pImage = sqlite3_serialize(pDatabase, "main", &iBytes, SQLITE_SERIALIZE_NOCOPY);
			if (pImage == NULL)
			{
				pCopy = sqlite3_serialize(pDatabase, "main", &iBytes, 0);
				pImage = pCopy;
			}
			if (pImage != NULL && iBytes > 0 && iBytes <= MAX_DATABASE_IMAGE_BYTES)
				iSize = static_cast<int>(iBytes);
		}
	}
	pStream->Write(iSize);
	unsigned int uiHash = 0;
	if (iSize > 0)
	{
		uiHash = hashBytes(pImage, iSize);
		pStream->Write(uiHash);
		pStream->Write(m_iCommandsExecuted);
		pStream->Write(m_uiCommandDigest);
		pStream->Write(iSize, pImage);
	}
	if (pCopy != NULL)
		sqlite3_free(pCopy);
	// XANA: 12-18-2026 Database status on screen (Claude)
	/*	On screen: the first save after a game has been started or loaded,
		the first save by any other thread than that one (which thread saves
		is one of the things to find out), and every save that leaves out a
		database that the game has. */
	const char* szEvent = "saved";
	bool const bLeftOut = (iSize <= 0 && bDatabase);
	unsigned long const uiThread = static_cast<unsigned long>(GetCurrentThreadId());
	bool const bTold = (m_bSaveAnnounced && uiThread == m_uiSaveThread);
	/*	A save does not take the place of news that the screen has not shown
		yet: the first update of a new game makes an autosave before
		"game registered" has been shown, and each turn of the human begins
		with one. The next save is told instead. (A save that leaves the
		database out is told at once, below.) */
	bool const bLater = m_bStatusPending;
	StatusKind eKind = ((bTold || bLater) ? STATUS_LOG_ONLY :
			bOtherThread ? STATUS_PROBLEM : STATUS_NEWS);
	if (bLeftOut)
	{
		szEvent = (bIdle ? "NOT saved: the database gave no image" :
				"NOT saved: the database was inside a transaction");
		eKind = STATUS_PROBLEM;
	}
	else if (iSize <= 0)
		szEvent = "saved without a database";
	logEvent(szEvent, iSize, uiHash, eKind);
	// (After a save that left the database out, the next good one is news.)
	if (!bLater)
	{
		m_bSaveAnnounced = !bLeftOut;
		m_uiSaveThread = uiThread;
	}
	// XANA: 12-18-2026 Database status on screen (Claude)
}

/*	Reads the section that saveImage wrote. Whatever happens, the bytes of
	the section are consumed (unless its size is impossible, see below) and
	the game goes on: a missing or refused
	image leaves the game without a database, not without a savegame.
	CvGame::read has reset the manager before, so a valid manager holds a
	new, empty database with the schema of this DLL. */
bool CvDatabaseManager::loadImage(FDataStreamBase* pStream)
{
	int iSize = 0;
	pStream->Read(&iSize);
	if (iSize == 0)
	{
		// The game was saved without a database and does not get one now
		uninit();
		logEvent("loaded without a database", 0, 0, STATUS_NEWS);
		return false;
	}
	unsigned int uiHash = 0;
	int iCommands = 0;
	unsigned int uiDigest = 0;
	pStream->Read(&uiHash);
	pStream->Read(&iCommands);
	pStream->Read(&uiDigest);
	if (iSize < 0 || iSize > MAX_SECTION_IMAGE_BYTES)
	{
		/*	A size that no savegame can hold: the savegame is damaged, and
			how many bytes belong to the section is unknown. */
		FErrorMsg("Impossible size of the database image in the savegame");
		uninit();
		logEvent("refused: size", iSize, uiHash, STATUS_PROBLEM);
		return false;
	}
	unsigned char* pBuffer = NULL;
	if (iSize <= MAX_DATABASE_IMAGE_BYTES)
	{
		pBuffer = static_cast<unsigned char*>(sqlite3_malloc64(
				static_cast<sqlite3_uint64>(iSize) + IMAGE_SPARE_BYTES));
	}
	if (pBuffer == NULL)
	{
		/*	Larger than this DLL allows (a later DLL's), or no memory for it:
			skip the image in small pieces and read the savegame on. */
		int const iPiece = 1024;
		unsigned char aSkipped[iPiece];
		for (int iLeft = iSize; iLeft > 0; iLeft -= iPiece)
			pStream->Read(std::min(iLeft, iPiece), aSkipped);
		uninit();
		logEvent(iSize > MAX_DATABASE_IMAGE_BYTES ? "refused: size" :
				"refused: out of memory", iSize, uiHash, STATUS_PROBLEM);
		return false;
	}
	std::memset(pBuffer, 0, static_cast<size_t>(iSize) + IMAGE_SPARE_BYTES);
	pStream->Read(iSize, pBuffer);

	const char* szRefused = NULL;
	int iVersion = -1;
	bool const bGameMode = isGameModeSupported(); // XANA: 12-18-2026 (Claude)
	if (!bGameMode)
		szRefused = "refused: no database in this game mode";
	else if (!isValid())
		szRefused = "refused: no database (it could not be created)";
	else if (hashBytes(pBuffer, iSize) != uiHash)
		szRefused = "refused: hash";
	else if (!isImageHeaderPlausible(pBuffer, iSize))
		szRefused = "refused: header";
	else isImageAcceptable(pBuffer, iSize, iVersion, szRefused);
	if (szRefused != NULL)
	{
		sqlite3_free(pBuffer);
		uninit();
		// XANA: 12-18-2026 (Claude) The game mode is not a fault of the savegame
		logEvent(szRefused, iSize, uiHash, bGameMode ? STATUS_PROBLEM : STATUS_NEWS);
		return false;
	}
	// Statements of the empty database must not outlive it
	clearStatementPool();
	/*	SQLite owns pBuffer from this call on, also when the call fails.
		It refuses (SQLITE_BUSY) inside a transaction or a running statement. */
	std::string szRows;
	// XANA: 12-18-2026 (Claude) The result is kept for the status line
	int const iResult = sqlite3_deserialize(m_sqlite->m_database, "main", pBuffer, iSize,
			static_cast<sqlite3_int64>(iSize) + IMAGE_SPARE_BYTES,
			SQLITE_DESERIALIZE_FREEONCLOSE | SQLITE_DESERIALIZE_RESIZEABLE);
	if (iResult != SQLITE_OK ||
		!applySizeLimit() ||
		// The return code alone does not say that the game's connection can use the image
		!queryText(m_sqlite->m_database, "SELECT count(*) FROM Game;", szRows))
	{
		noteError(iResult != SQLITE_OK ? iResult : lastError()); // XANA: 12-18-2026 (Claude)
		uninit();
		logEvent("refused: deserialize", iSize, uiHash, STATUS_PROBLEM);
		return false;
	}
	/*	A savegame of an older DLL: run the steps of the later versions. The
		same steps on every machine that loads the same save, so the images
		stay equal. */
	if (iVersion < SQL_SCHEMA_VERSION && !writeSchemaToDatabase(iVersion))
	{
		uninit();
		logEvent("refused: upgrade failed", iSize, uiHash, STATUS_PROBLEM);
		return false;
	}
	m_iCommandsExecuted = iCommands;
	m_uiCommandDigest = uiDigest;
	m_iLoadedVersion = iVersion; // XANA: 12-21-2026 (Claude) For CvGame::completeDatabase
	refreshTransactionState();
	char szLoaded[48];
	if (iVersion < SQL_SCHEMA_VERSION)
		sprintf(szLoaded, "loaded and upgraded from version %d", iVersion);
	else sprintf(szLoaded, "loaded");
	logEvent(szLoaded, iSize, uiHash, STATUS_NEWS);
	return true;
}

/*	The checks that need SQLite, on a connection of its own that cannot
	write, so that a refused image never touches the game's connection.
	pBuffer has IMAGE_SPARE_BYTES more than iSize and stays the caller's.
	Sets iVersion to the schema version of the image, and szRefused to the
	reason if the image cannot be used. */
bool CvDatabaseManager::isImageAcceptable(unsigned char* pBuffer, int iSize,
	int& iVersion, const char*& szRefused)
{
	szRefused = "refused: probe failed"; // until the image has been opened and read
	bool bOutOfMemory = false;
	sqlite3* pProbe = NULL;
	int iResult = sqlite3_open_v2(":memory:", &pProbe,
			SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, NULL);
	if (iResult == SQLITE_OK)
	{
		// Without FREEONCLOSE: the buffer is still needed after the probe is closed
		iResult = sqlite3_deserialize(pProbe, "main", pBuffer, iSize,
				static_cast<sqlite3_int64>(iSize) + IMAGE_SPARE_BYTES,
				SQLITE_DESERIALIZE_READONLY);
	}
	bOutOfMemory = (iResult == SQLITE_NOMEM);
	if (iResult == SQLITE_OK)
	{
		sqlite3_stmt* pStatement = NULL;
		if (sqlite3_prepare_v2(pProbe, "PRAGMA user_version;", -1, &pStatement, NULL) == SQLITE_OK &&
			sqlite3_step(pStatement) == SQLITE_ROW)
		{
			iVersion = sqlite3_column_int(pStatement, 0);
		}
		sqlite3_finalize(pStatement);
		std::string szFound;
		szRefused = "refused: content";
		std::string szExpectedSchema;
		if (iVersion < 1 || iVersion > SQL_SCHEMA_VERSION)
		{
			/*	0: not a game database. Above: a savegame of a newer DLL, whose
				tables this one does not know. */
			szRefused = "refused: version";
		}
		/*	The schema first. integrity_check evaluates the CHECK constraints
			of every row, and only once the schema is known to be the DLL's own
			are those constraints the DLL's own. integrity_check does not look
			at foreign keys; the last step does. */
		else if (!schemaOfVersion(iVersion, szExpectedSchema))
			bOutOfMemory = true; // (the steps themselves cannot fail)
		else if (queryText(pProbe, SCHEMA_QUERY, szFound) &&
			szFound == szExpectedSchema &&
			queryText(pProbe, "PRAGMA integrity_check;", szFound) &&
			szFound == "ok\n" &&
			queryText(pProbe, "PRAGMA foreign_key_check;", szFound) &&
			szFound.empty())
		{
			szRefused = NULL;
		}
		/*	A query that failed for want of memory says nothing about the
			image. (A damaged image makes them fail with SQLITE_CORRUPT.) */
		if (szRefused != NULL && sqlite3_errcode(pProbe) == SQLITE_NOMEM)
			bOutOfMemory = true;
	}
	// (sqlite3_open_v2 can return a handle even on failure)
	if (pProbe != NULL && sqlite3_close(pProbe) != SQLITE_OK && szRefused == NULL)
		szRefused = "refused: content";
	if (bOutOfMemory)
		szRefused = "refused: out of memory";
	return (szRefused == NULL);
}

/*	One line per event in sqlite.log, for the first runs in the game: which
	thread, how large the image, its hash, and how many rows the game has.
	XANA: 12-18-2026 (Claude) The EXE writes that file only if its logging is
	on, and the DLL cannot tell whether it is. The line therefore also goes
	to the debugger (OutputDebugString; DebugView shows it without one), and
	an event of a kind other than STATUS_LOG_ONLY is kept for the screen
	(takeStatus).
	XANA: 12-21-2026 (Claude) szScreen: what the screen keeps of the event,
	if that is not to be the first 60 characters of szEvent (the log's line
	can say more than the screen has room for). */
void CvDatabaseManager::logEvent(const char* szEvent, int iImageBytes,
	unsigned int uiImageHash, StatusKind eKind, const char* szScreen)
{
	// XANA: 12-18-2026 Database status on screen (Claude)
	int const iError = m_iNotedError;
	m_iNotedError = 0;
	// XANA: 12-18-2026 Database status on screen (Claude)
	std::string szRows("-");
	if (isValid())
	{
		// XANA: 12-20-2026 (Claude) The wars too
		queryText(m_sqlite->m_database, "SELECT (SELECT count(*) FROM Game), "
				"(SELECT count(*) FROM Participant), (SELECT count(*) FROM War);",
				szRows);
		if (!szRows.empty()) // drop the line break
			szRows.erase(szRows.length() - 1);
	}
	// XANA: 12-18-2026 (Claude) The prefix is for the debugger's output only
	/*	XANA: 12-20-2026 (Claude) Up to 160 characters of the event reach
		the log (a war's line names its row); the screen's text keeps 60. */
	char szLine[480];
	int const iPrefix = sprintf(szLine, "sqlite.log: ");
	unsigned long const uiThread = static_cast<unsigned long>(GetCurrentThreadId());
	sprintf(szLine + iPrefix, "%.160s: thread %lu (database opened by %lu), game type %d, "
			"image %d bytes, hash %08x, commands %d, digest %08x, "
			"rows Game|Participant|War %.40s, SQLite error %d\n",
			szEvent, uiThread, m_uiOwnerThread,
			static_cast<int>(GC.getInitCore().getType()),
			iImageBytes, uiImageHash, m_iCommandsExecuted, m_uiCommandDigest,
			szRows.c_str(), iError);
	gDLL->logMsg("sqlite.log", szLine + iPrefix, false, false);
	// XANA: 12-18-2026 Database status on screen (Claude)
	OutputDebugStringA(szLine);
	if (eKind == STATUS_LOG_ONLY)
		return;
	/*	A problem that the screen has not shown yet stays: what follows it
		is mostly its consequence ("loaded without a database" after a
		database that could not be made), and would hide the cause. */
	if (m_bStatusPending && m_bStatusProblem)
		return;
	/*	Otherwise the latest event wins; CvGame::showDatabaseStatus fetches
		it. What the game's records are like is read here, by the thread of
		the event, so that showing the news needs no call to SQLite. */
	bool const bDatabase = isValid();
	std::string szGame("unknown\n");
	if (bDatabase && (!queryText(m_sqlite->m_database,
		"SELECT ifnull((SELECT szGameID FROM Game), 'not registered yet') || ', ' || "
		"(SELECT count(*) FROM Participant) || ' participants';", szGame) ||
		szGame.empty()))
	{
		szGame = "UNREADABLE\n";
		eKind = STATUS_PROBLEM;
	}
	szGame.erase(szGame.length() - 1); // the line break
	/*	The ID of a loaded image is whatever 16 characters the savegame had.
		The screen gets printable ASCII only, and none of the characters that
		it takes for markup. */
	for (size_t i = 0; i < szGame.length(); i++)
	{
		char const c = szGame[i];
		if (c < 32 || c > 126 || c == '<' || c == '>' || c == '&')
			szGame[i] = '?';
	}
	sprintf(m_szStatusGame, "%.60s", szGame.c_str());
	sprintf(m_szStatusEvent, "%.60s", szScreen != NULL ? szScreen : szEvent); // XANA: 12-21-2026 (Claude) szScreen
	m_iStatusImageBytes = iImageBytes;
	m_uiStatusImageHash = uiImageHash;
	m_iStatusError = iError;
	m_uiStatusThread = uiThread;
	m_iStatusUpdates = 0;
	m_bStatusDatabase = bDatabase;
	m_bStatusProblem = (eKind == STATUS_PROBLEM);
	m_bSaveAnnounced = false; // (saveImage sets it after its own event)
	/*	No lock: as the SQLite calls of saveImage do, this relies on the
		game's thread waiting while a savegame is written, should the EXE
		write it on another thread. If that proved false, a message could mix
		two events; no buffer could overrun (every read is bounded). */
	m_bStatusPending = true;
}

/*	A save or a load logs the image that it wrote or read. Any other event
	can use this function to log the image as it is: equal numbers in two
	lines of a game then mean that nothing has changed in between. Without a
	database, and inside a transaction (the image is not whole then), the
	numbers are 0. */
void CvDatabaseManager::logState(const char* szEvent, StatusKind eKind,
	const char* szScreen) // XANA: 12-21-2026 (Claude) szScreen: see logEvent
{
	int iImageBytes = 0;
	unsigned int uiImageHash = 0;
	if (isValid() &&
		sqlite3_txn_state(m_sqlite->m_database, "main") == SQLITE_TXN_NONE)
	{
		sqlite3_int64 iBytes = 0;
		// The live buffer, as in saveImage; nothing to release
		const unsigned char* pImage = sqlite3_serialize(m_sqlite->m_database,
				"main", &iBytes, SQLITE_SERIALIZE_NOCOPY);
		if (pImage != NULL && iBytes > 0 && iBytes <= MAX_DATABASE_IMAGE_BYTES)
		{
			iImageBytes = static_cast<int>(iBytes);
			uiImageHash = hashBytes(pImage, iImageBytes);
		}
	}
	logEvent(szEvent, iImageBytes, uiImageHash, eKind, szScreen);
}

/*	Whether the news has waited for STATUS_DELAY_UPDATES updates of the game.
	CvGame::showDatabaseStatus asks once per update in which the screen could
	show a message, and that is what is counted. */
bool CvDatabaseManager::isStatusDue()
{
	if (!m_bStatusPending)
		return false;
	if (m_iStatusUpdates >= STATUS_DELAY_UPDATES)
		return true;
	m_iStatusUpdates++;
	return false;
}

/*	The latest event that logEvent has kept for the screen, as two lines of
	plain ASCII (no line is long, in case the screen cuts lines off):
	szEvent says what happened and what the database is like, szDetails which
	DLL is speaking, the image of a save or load, SQLite's error code and the
	threads. False if there is nothing that has not been fetched before.
	Makes no call on the connection: the records were read when the event
	happened.
	Only whether the database is in use is asked now, because the EXE can
	announce another kind of game after a savegame has been read (isValid). */
bool CvDatabaseManager::takeStatus(CvString& szEvent, CvString& szDetails, bool& bProblem)
{
	if (!m_bStatusPending)
		return false;
	m_bStatusPending = false;
	bProblem = m_bStatusProblem;
	char szPart[200];
	sprintf(szPart, "SQLite: %.60s.", m_szStatusEvent);
	std::string szLine(szPart);
	bool const bDatabase = isValid();
	if (bDatabase)
	{
		sprintf(szPart, " Database on: schema %d, game %.60s, %d commands.",
				SQL_SCHEMA_VERSION, m_szStatusGame, m_iCommandsExecuted);
	}
	else
	{
		/*	"Out of use": the game had a database when the event happened.
			It has been given up since, or the EXE has announced a kind of
			game that has none (see isValid). */
		sprintf(szPart, " %s (game type %d).",
				m_bStatusDatabase ? "Database out of use now" : "No database",
				static_cast<int>(GC.getInitCore().getType()));
	}
	szLine += szPart;
	szEvent = szLine;
	/*	Which DLL is speaking: when this file was last compiled (a build
		from scratch, as Buildkite's, compiles it every time), and whether
		assertions are compiled in, so that the line can be matched with the
		build that it is supposed to come from. */
	sprintf(szPart, "SQLite %.20s, DLL of " __DATE__ " " __TIME__ ", assertions %s.",
			sqlite3_libversion(), ASSERTIONS);
	szLine = szPart;
	if (m_iStatusImageBytes != 0)
	{
		sprintf(szPart, " Image %d bytes, hash %08x.", m_iStatusImageBytes,
				m_uiStatusImageHash);
		szLine += szPart;
	}
	if (m_iStatusError != 0)
	{
		// (sqlite3_errstr: SQLite's own words for the code, plain English)
		sprintf(szPart, " SQLite error %d (%.60s).", m_iStatusError,
				sqlite3_errstr(m_iStatusError));
		szLine += szPart;
	}
	/*	The thread of the event (for "saved": the thread that writes
		savegames), the thread that opened the database, and this one. */
	unsigned long const uiThread = static_cast<unsigned long>(GetCurrentThreadId());
	if (m_uiStatusThread == uiThread && (!bDatabase || m_uiOwnerThread == uiThread))
		sprintf(szPart, " One thread (%lu).", uiThread);
	else if (bDatabase)
	{
		sprintf(szPart, " THREADS DIFFER: event %lu, database %lu, game %lu.",
				m_uiStatusThread, m_uiOwnerThread, uiThread);
	}
	else sprintf(szPart, " THREADS DIFFER: event %lu, game %lu.", m_uiStatusThread, uiThread);
	szLine += szPart;
	szDetails = szLine;
	return true;
}

/*	Only the first code since the last event: a later one is a consequence
	(ROLLBACK after a failed step, for example). */
void CvDatabaseManager::noteError(int iResult)
{
	if (m_iNotedError == 0)
		m_iNotedError = iResult;
}

int CvDatabaseManager::lastError() const
{
	return ((m_sqlite != NULL && m_sqlite->isValid()) ?
			sqlite3_extended_errcode(m_sqlite->m_database) : 0);
}
// XANA: 12-18-2026 Database status on screen (Claude)
// XANA: 12-16-2026 Per-game database in the savegame (Claude)

// XANA: 12-21-2026 The archive file (Claude)
/*	The archive file (docs/SQLiteGameDatabase.md): one file beside the
	savegames that receives every game when its ending has been recorded.
	Its tables and the statements of the copy are in
	CvArchiveDatabaseSchema.h. A connection of its own, which lives for the
	length of one call of archiveGame, opens the file and gets a copy of
	the game's image as schema "game". Nothing here writes on the game's
	connection, and whatever happens to the file, the game keeps its
	database. */
namespace
{
	/*	The most rows of one game that one table of the archive may hold,
		and the longest text of a cell in bytes (a whole CvSQLCommand
		carries no more text than that). A game beyond either is not
		archived, and none is accepted from a file. */
	const int MAX_RECORD_ROWS = 100000;
	const int MAX_RECORD_TEXT_BYTES = 255;

	/*	The record hash is the 64-bit FNV-1a of a byte stream (hashBytes at
		the top of this file is the 32-bit function of the same family). It
		is kept in two halves and computed with unsigned 32-bit arithmetic
		only, which every compiler does alike. Written as 16 hexadecimal
		digits, the high half first. */
	struct RecordHash
	{
		unsigned int uiHigh;
		unsigned int uiLow;
	};

	void startRecordHash(RecordHash& kHash)
	{
		// The offset basis of the 64-bit function, cbf29ce484222325
		kHash.uiHigh = 0xcbf29ce4u;
		kHash.uiLow = 0x84222325u;
	}

	/*	hash = (hash XOR byte) * 00000100000001b3, modulo 2^64. The prime
		is 2^40 + 0x1b3. With hash = H * 2^32 + L, the low half of the
		product is that of L * 0x1b3, put together from the two 16-bit halves
		of L so that nothing exceeds 32 bits (uiA and uiB stay below 2^26);
		the high half is H * 0x1b3, plus the carry of the low half, plus
		L * 2^8 for the 2^40. The masks do nothing where unsigned int has 32
		bits. Only the low 8 bits of uiByte count. */
	void feedByte(RecordHash& kHash, unsigned int uiByte)
	{
		unsigned int const uiLow = (kHash.uiLow ^ (uiByte & 0xffu)) & 0xffffffffu;
		unsigned int const uiA = (uiLow & 0xffffu) * 0x1b3u;
		unsigned int const uiB = ((uiLow >> 16) & 0xffffu) * 0x1b3u + (uiA >> 16);
		kHash.uiLow = ((uiB & 0xffffu) << 16) | (uiA & 0xffffu);
		kHash.uiHigh = (kHash.uiHigh * 0x1b3u + (uiB >> 16) + (uiLow << 8)) & 0xffffffffu;
	}

	// Four bytes, the most significant first
	void feedWord(RecordHash& kHash, unsigned int uiWord)
	{
		feedByte(kHash, uiWord >> 24);
		feedByte(kHash, uiWord >> 16);
		feedByte(kHash, uiWord >> 8);
		feedByte(kHash, uiWord);
	}

	/*	The marks of the byte stream: the letters V, T, R, N, I and S. They
		make the stream say where a table, a row and a cell begin and what
		kind of value a cell holds, so that no two different records give
		the same bytes: a value that moves to the next cell or row, a NULL
		that becomes 0 or an empty text, a row that is missing. */
	const unsigned int RECORD_MARK_VERSION = 0x56;
	const unsigned int RECORD_MARK_TABLE = 0x54;
	const unsigned int RECORD_MARK_ROW = 0x52;
	const unsigned int RECORD_MARK_NULL = 0x4e;
	const unsigned int RECORD_MARK_INTEGER = 0x49;
	const unsigned int RECORD_MARK_TEXT = 0x53;

	const char* const RECORD_UNREADABLE = "the record cannot be read";

	/*	One cell of the row that pStatement is at: its mark, the number of
		its bytes as a word, its bytes. NULL has none. An integer has 8, in
		two's complement, the most significant first. A text has the bytes
		that the file stores (UTF-8), whatever they are.
		NULL if the cell has been taken, otherwise the reason: no game
		writes a floating point number or a blob (only an edit by hand puts
		one there), and no text is that long. The type is asked first and
		nothing here converts a value, so 5, 5.0 and '5' stay three things. */
	const char* feedCell(RecordHash& kHash, sqlite3_stmt* pStatement, int iColumn)
	{
		switch (sqlite3_column_type(pStatement, iColumn))
		{
		case SQLITE_NULL:
			feedByte(kHash, RECORD_MARK_NULL);
			feedWord(kHash, 0);
			return NULL;
		case SQLITE_INTEGER:
		{
			sqlite3_uint64 const uiValue = static_cast<sqlite3_uint64>(
					sqlite3_column_int64(pStatement, iColumn));
			feedByte(kHash, RECORD_MARK_INTEGER);
			feedWord(kHash, 8);
			feedWord(kHash, static_cast<unsigned int>(uiValue >> 32));
			feedWord(kHash, static_cast<unsigned int>(uiValue & 0xffffffffu));
			return NULL;
		}
		case SQLITE_TEXT:
		{
			const unsigned char* pText = sqlite3_column_text(pStatement, iColumn);
			int const iBytes = sqlite3_column_bytes(pStatement, iColumn);
			if (pText == NULL)
				return "out of memory";
			if (iBytes < 0 || iBytes > MAX_RECORD_TEXT_BYTES)
				return "a text that is too long";
			feedByte(kHash, RECORD_MARK_TEXT);
			feedWord(kHash, static_cast<unsigned int>(iBytes));
			for (int i = 0; i < iBytes; i++)
				feedByte(kHash, pText[i]);
			return NULL;
		}
		}
		return "a cell that is neither an integer nor a text";
	}

	/*	One table of a game's record: the table's mark and its place in the
		list, then each row's mark and cells. szSQL is a statement of
		ArchiveDatabaseSchema::aRecordHash1. NULL, or the reason why the
		table could not be taken. No more than MAX_RECORD_ROWS rows are
		read, and one more to see that there are more. */
	const char* feedTable(RecordHash& kHash, sqlite3* pArchive, const char* szSQL,
		int iTable, int iArchiveID, int& iRows)
	{
		iRows = 0;
		sqlite3_stmt* pStatement = NULL;
		if (sqlite3_prepare_v2(pArchive, szSQL, -1, &pStatement, NULL) != SQLITE_OK ||
			sqlite3_bind_int(pStatement, 1, iArchiveID) != SQLITE_OK ||
			sqlite3_bind_int(pStatement, 2, MAX_RECORD_ROWS + 1) != SQLITE_OK)
		{
			sqlite3_finalize(pStatement);
			return RECORD_UNREADABLE;
		}
		feedByte(kHash, RECORD_MARK_TABLE);
		feedByte(kHash, static_cast<unsigned int>(iTable));
		const char* szFailure = NULL;
		int const iColumns = sqlite3_column_count(pStatement);
		int iResult = sqlite3_step(pStatement);
		while (iResult == SQLITE_ROW && szFailure == NULL)
		{
			iRows++;
			if (iRows > MAX_RECORD_ROWS)
				szFailure = "too many rows";
			else
			{
				feedByte(kHash, RECORD_MARK_ROW);
				for (int i = 0; i < iColumns && szFailure == NULL; i++)
					szFailure = feedCell(kHash, pStatement, i);
			}
			if (szFailure == NULL)
				iResult = sqlite3_step(pStatement);
		}
		if (szFailure == NULL && iResult != SQLITE_DONE)
			szFailure = RECORD_UNREADABLE;
		sqlite3_finalize(pStatement);
		return szFailure;
	}

	// Keep the v1 and v2 projections intact. v3 adds agreement evidence.
	#if SQL_RECORD_HASH_VERSION != 3
	#error hashRecord has no list of tables for this record hash version
	#endif

	/*	The record hash of the game iArchiveID, as 16 lowercase hexadecimal
		digits and a NUL in szHash (17 characters), from the rows that
		pArchive sees in the tables of the archive: the mark V and the hash
		version as a word, then the tables of that version's list.
		False, with the reason, if there is no hash to be had. */
	bool hashRecord(sqlite3* pArchive, int iArchiveID, int iHashVersion,
		char* szHash, const char*& szFailure)
	{
		szHash[0] = '\0';
		szFailure = NULL;
		if (iHashVersion < 1 || iHashVersion > SQL_RECORD_HASH_VERSION)
		{
			szFailure = "a record hash version that this DLL does not know";
			return false;
		}
		RecordHash kHash;
		startRecordHash(kHash);
		feedByte(kHash, RECORD_MARK_VERSION);
		feedWord(kHash, static_cast<unsigned int>(iHashVersion));
		for (int i = 0; i < ArchiveDatabaseSchema::iNumRecordHash1 && szFailure == NULL; i++)
		{
			int iRows = 0;
			szFailure = feedTable(kHash, pArchive,
					ArchiveDatabaseSchema::aRecordHash1[i], i, iArchiveID, iRows);
			// The first table is Game, which has the game's one row
			if (i == 0 && szFailure == NULL && iRows != 1)
				szFailure = "no such game";
		}
		if (iHashVersion >= 2)
		{
			for (int j = 0; j < ArchiveDatabaseSchema::iNumRecordHash2Extra && szFailure == NULL; j++)
			{
				int iRows = 0;
				szFailure = feedTable(kHash, pArchive,
						ArchiveDatabaseSchema::aRecordHash2Extra[j],
						ArchiveDatabaseSchema::iNumRecordHash1 + j, iArchiveID, iRows);
			}
		}
		if (iHashVersion >= 3)
		{
			for (int k = 0; k < ArchiveDatabaseSchema::iNumRecordHash3Extra && szFailure == NULL; k++)
			{
				int iRows = 0;
				szFailure = feedTable(kHash, pArchive,
						ArchiveDatabaseSchema::aRecordHash3Extra[k],
						ArchiveDatabaseSchema::iNumRecordHash1 +
						ArchiveDatabaseSchema::iNumRecordHash2Extra + k, iArchiveID, iRows);
			}
		}
		if (szFailure != NULL)
			return false;
		sprintf(szHash, "%08x%08x", kHash.uiHigh, kHash.uiLow);
		return true;
	}

	/*	Runs a statement that returns no row. It takes iFirst as ?1 and, if
		it has a second parameter, iSecond as ?2.
		SQLITE_OK if it ran; otherwise a code other than that, and the
		connection keeps SQLite's own for sqlite3_extended_errcode. */
	int execWithInts(sqlite3* pDatabase, const char* szSQL, int iFirst, int iSecond)
	{
		sqlite3_stmt* pStatement = NULL;
		int iResult = sqlite3_prepare_v2(pDatabase, szSQL, -1, &pStatement, NULL);
		if (iResult == SQLITE_OK)
			iResult = sqlite3_bind_int(pStatement, 1, iFirst);
		if (iResult == SQLITE_OK && sqlite3_bind_parameter_count(pStatement) >= 2)
			iResult = sqlite3_bind_int(pStatement, 2, iSecond);
		if (iResult == SQLITE_OK)
		{
			iResult = sqlite3_step(pStatement);
			if (iResult == SQLITE_DONE)
				iResult = SQLITE_OK;
			else if (iResult == SQLITE_ROW)
				iResult = SQLITE_MISUSE; // (not a statement for this function)
		}
		sqlite3_finalize(pStatement); // (repeats the code of a failed step)
		return iResult;
	}

	// XANA: 12-23-2026 The archive's time stamp without floating point (Claude)
	/*	The moment that a FILETIME names (steps of 100 nanoseconds since
		January 1, 1601, UTC; its two halves as GetSystemTimeAsFileTime gives
		them), as "YYYY-MM-DD HH:MM:SS" and a NUL in szOut: 20 characters.
		Whole numbers only. SQLite's datetime('now') goes through a Julian day
		as a floating point number, and the game can run with the processor set
		to single precision, where such a number is days off.
		The days are counted in eras of 400 years of the Gregorian calendar,
		each of 146097 days, from March 1 of the year 0: a leap day is then the
		last day of its year. 584694 days lie between that day and January 1,
		1601. A moment beyond the year 9999 is given as that year's last second,
		so that the text keeps its length. */
	void formatMomentUTC(unsigned long uiHigh, unsigned long uiLow, char* szOut)
	{
		sqlite3_uint64 const uiTicks = (static_cast<sqlite3_uint64>(uiHigh & 0xffffffffu) << 32) |
				static_cast<sqlite3_uint64>(uiLow & 0xffffffffu);
		sqlite3_uint64 const uiSeconds = uiTicks / 10000000u;
		sqlite3_uint64 const uiDays = uiSeconds / 86400u;
		int const iSecondOfDay = static_cast<int>(uiSeconds % 86400u);
		// (the year 9999 ends 3067671 days after January 1, 1601)
		if (uiDays >= 3067671u)
		{
			sprintf(szOut, "9999-12-31 23:59:59");
			return;
		}
		int const iDay = static_cast<int>(uiDays) + 584694;
		int const iEra = iDay / 146097;
		int const iDayOfEra = iDay - iEra * 146097;
		int const iYearOfEra = (iDayOfEra - iDayOfEra / 1460 + iDayOfEra / 36524 -
				iDayOfEra / 146096) / 365;
		int const iDayOfYear = iDayOfEra - (365 * iYearOfEra + iYearOfEra / 4 - iYearOfEra / 100);
		int const iMonthFromMarch = (5 * iDayOfYear + 2) / 153;
		int const iDayOfMonth = iDayOfYear - (153 * iMonthFromMarch + 2) / 5 + 1;
		int const iMonth = (iMonthFromMarch < 10 ? iMonthFromMarch + 3 : iMonthFromMarch - 9);
		int const iYear = iYearOfEra + iEra * 400 + (iMonth <= 2 ? 1 : 0);
		sprintf(szOut, "%04d-%02d-%02d %02d:%02d:%02d", iYear, iMonth, iDayOfMonth,
				iSecondOfDay / 3600, (iSecondOfDay / 60) % 60, iSecondOfDay % 60);
	}

	/*	Runs the statement that writes the game's row
		(ArchiveDatabaseSchema::szCopyGame): ?1 and ?2 as execWithInts takes
		them, and ?3 the moment of the write as a text. SQLITE_OK if it ran. */
	int execCopyGame(sqlite3* pDatabase, int iArchiveID, int iGameSchemaVersion,
		const char* szNowUTC)
	{
		sqlite3_stmt* pStatement = NULL;
		int iResult = sqlite3_prepare_v2(pDatabase, ArchiveDatabaseSchema::szCopyGame,
				-1, &pStatement, NULL);
		if (iResult == SQLITE_OK)
			iResult = sqlite3_bind_int(pStatement, 1, iArchiveID);
		if (iResult == SQLITE_OK)
			iResult = sqlite3_bind_int(pStatement, 2, iGameSchemaVersion);
		if (iResult == SQLITE_OK)
			iResult = sqlite3_bind_text(pStatement, 3, szNowUTC, -1, SQLITE_TRANSIENT);
		if (iResult == SQLITE_OK)
		{
			iResult = sqlite3_step(pStatement);
			if (iResult == SQLITE_DONE)
				iResult = SQLITE_OK;
			else if (iResult == SQLITE_ROW)
				iResult = SQLITE_MISUSE;
		}
		sqlite3_finalize(pStatement); // (repeats the code of a failed step)
		return iResult;
	}
	// XANA: 12-23-2026 The archive's time stamp without floating point (Claude)

	/*	Runs a statement that returns exactly one row with one integer,
		which goes to iAnswer. The statement gets iValue as ?1 if it has a
		parameter. False if SQLite fails (the connection then has its code),
		if there is no row, or if the answer is not an integer. */
	bool readInteger(sqlite3* pDatabase, const char* szSQL, int iValue,
		sqlite3_int64& iAnswer)
	{
		iAnswer = 0;
		sqlite3_stmt* pStatement = NULL;
		bool bRead = false;
		if (sqlite3_prepare_v2(pDatabase, szSQL, -1, &pStatement, NULL) == SQLITE_OK &&
			(sqlite3_bind_parameter_count(pStatement) < 1 ||
			sqlite3_bind_int(pStatement, 1, iValue) == SQLITE_OK) &&
			sqlite3_step(pStatement) == SQLITE_ROW &&
			sqlite3_column_type(pStatement, 0) == SQLITE_INTEGER)
		{
			iAnswer = sqlite3_column_int64(pStatement, 0);
			bRead = (sqlite3_step(pStatement) == SQLITE_DONE);
		}
		sqlite3_finalize(pStatement);
		return bRead;
	}

	/*	Whether the file has the game whose image is attached as "game",
		and if so, its iArchiveID: 0 if that is no number that an int holds
		(the DLL gives no game such a number, nor 0; a hand has been at the
		file). False if SQLite fails. The file's tables have to be the
		archive's (identifyArchive). */
	bool findArchivedGame(sqlite3* pArchive, bool& bFound, int& iArchiveID)
	{
		bFound = false;
		iArchiveID = 0;
		sqlite3_stmt* pStatement = NULL;
		if (sqlite3_prepare_v2(pArchive, ArchiveDatabaseSchema::szFindGame, -1,
			&pStatement, NULL) != SQLITE_OK)
		{
			sqlite3_finalize(pStatement);
			return false;
		}
		int const iResult = sqlite3_step(pStatement);
		if (iResult == SQLITE_ROW)
		{
			bFound = true;
			if (sqlite3_column_type(pStatement, 0) == SQLITE_INTEGER)
			{
				sqlite3_int64 const iID = sqlite3_column_int64(pStatement, 0);
				if (iID >= -0x7fffffff && iID <= 0x7fffffff)
					iArchiveID = static_cast<int>(iID);
			}
		}
		sqlite3_finalize(pStatement);
		return (iResult == SQLITE_ROW || iResult == SQLITE_DONE);
	}

	/*	How a call of archiveGame went, for the one event that reports it. */
	struct ArchiveOutcome
	{
		/*	NULL: the game is in the file. Otherwise why it is not, in at
			most 12 characters: the screen shows the reason after the event
			and has no room for more. */
		const char* szReason;
		bool bBefore; // (no reason) The game was in the file already; nothing was written.
		int iError; // SQLite's code, if SQLite was the cause; otherwise 0
		int iArchiveID; // The game's number in the file; 0 if that is not known
		char szHash[17]; // Its record hash, if this call has made it
		/*	For the log: the step that failed, or what Windows said about
			the path. A fixed text or numbers; no name and no path. */
		char szDetail[64];
	};

	void startOutcome(ArchiveOutcome& kOutcome)
	{
		kOutcome.szReason = NULL;
		kOutcome.bBefore = false;
		kOutcome.iError = SQLITE_OK;
		kOutcome.iArchiveID = 0;
		kOutcome.szHash[0] = '\0';
		kOutcome.szDetail[0] = '\0';
	}

	/*	The game is not in the file: why, SQLite's code if SQLite was the
		cause, and what the log can add (NULL: nothing). Always false, so
		that a function which returns "commit?" can return this call. */
	bool notArchived(ArchiveOutcome& kOutcome, const char* szReason, int iError,
		const char* szDetail)
	{
		kOutcome.szReason = szReason;
		kOutcome.bBefore = false;
		kOutcome.iError = iError;
		kOutcome.szHash[0] = '\0';
		sprintf(kOutcome.szDetail, "%.60s", szDetail != NULL ? szDetail : "");
		return false;
	}

	/*	What a failed step is called if SQLite says that another connection
		holds the file (after the busy timeout), and otherwise. */
	const char* busyOr(int iError, const char* szOtherwise)
	{
		return ((iError & 0xFF) == SQLITE_BUSY ? "file busy" : szOtherwise);
	}

	/*	Copies the game whose image is attached to pArchive as "game" into
		the tables of the archive, which are "main" there, and gives it its
		record hash. The caller has switched foreign keys on, holds the
		write transaction (BEGIN IMMEDIATE) and has made sure that the
		tables are the archive's.
		True: the game's rows are written, and the caller is to commit.
		False: the caller is to roll back. Either the game was there
		already (kOutcome.bBefore; nothing was written), or it is not
		archived, and kOutcome says why:
		"no ending": the image has no row in GameEnd; nothing was written.
		"incomplete": the file did not get every row of the game, or a game
		that this DLL recorded from its start lacks its settings, a name or
		an end row (ArchiveDatabaseSchema::aCheckRows; the detail names the
		check by its place in that list).
		iGameSchemaVersion: the schema version of the image. */
	bool copyGameToArchive(sqlite3* pArchive, int iGameSchemaVersion,
		ArchiveOutcome& kOutcome)
	{
		bool bFound = false;
		if (!findArchivedGame(pArchive, bFound, kOutcome.iArchiveID))
		{
			int const iError = sqlite3_extended_errcode(pArchive);
			return notArchived(kOutcome, busyOr(iError, "unreadable"), iError,
					"the look for the game");
		}
		if (bFound)
		{
			kOutcome.bBefore = true; // the first record of a game stays
			return false;
		}
		/*	Above every number that any table of the file holds, so that rows
			left behind by a hand cannot meet this game. */
		sqlite3_int64 iHighest = 0;
		if (!readInteger(pArchive, ArchiveDatabaseSchema::szHighestArchiveID, 0, iHighest))
		{
			// (Without a code from SQLite, the answer is no integer.)
			int const iError = sqlite3_extended_errcode(pArchive);
			return notArchived(kOutcome, iError != SQLITE_OK ? busyOr(iError, "unreadable") :
					"no number", iError, "the highest number in the file");
		}
		if (iHighest < 0 || iHighest >= 0x7fffffff)
		{
			return notArchived(kOutcome, "no number", SQLITE_OK,
					"the highest number in the file");
		}
		int const iNewID = static_cast<int>(iHighest) + 1;
		// XANA: 12-23-2026 The archive's time stamp without floating point (Claude)
		/*	The moment of the write by this machine's clock, put together
			here from whole numbers. (Until that day the statement asked
			SQLite's datetime('now'), which computes with floating point.) */
		FILETIME kNow;
		GetSystemTimeAsFileTime(&kNow);
		char szNowUTC[20];
		formatMomentUTC(kNow.dwHighDateTime, kNow.dwLowDateTime, szNowUTC);
		if (execCopyGame(pArchive, iNewID, iGameSchemaVersion, szNowUTC) != SQLITE_OK)
		// XANA: 12-23-2026 The archive's time stamp without floating point (Claude)
		{
			return notArchived(kOutcome, "write failed", sqlite3_extended_errcode(pArchive),
					"the game's row");
		}
		/*	The gate: one row for a game that has its ending, none otherwise.
			Nothing else is copied unless that one row has gone in. A second
			line of play can then never add its rows to the record of the
			first: the statements below would not refuse them all. */
		if (sqlite3_changes(pArchive) != 1)
			return notArchived(kOutcome, "no ending", SQLITE_OK, NULL);
		kOutcome.iArchiveID = iNewID;
		for (int i = 0; i < ArchiveDatabaseSchema::iNumCopyRows; i++)
		{
			if (execWithInts(pArchive, ArchiveDatabaseSchema::aCopyRows[i],
				iNewID, 0) != SQLITE_OK)
			{
				return notArchived(kOutcome, "write failed",
						sqlite3_extended_errcode(pArchive), "the game's other rows");
			}
		}
		// Every row has arrived, and a game of this DLL lacks nothing
		for (int i = 0; i < ArchiveDatabaseSchema::iNumCheckRows; i++)
		{
			sqlite3_int64 iWrong = 0;
			char szCheck[32];
			sprintf(szCheck, "check %d", i);
			if (!readInteger(pArchive, ArchiveDatabaseSchema::aCheckRows[i], iNewID, iWrong))
			{
				int const iError = sqlite3_extended_errcode(pArchive);
				return notArchived(kOutcome, busyOr(iError, "unreadable"), iError, szCheck);
			}
			if (iWrong != 0)
				return notArchived(kOutcome, "incomplete", SQLITE_OK, szCheck);
		}
		/*	The hash is made from what the file's own tables now hold, as a
			reader will make it, not from the image. */
		const char* szHashFailure = NULL;
		char szHash[17];
		if (!hashRecord(pArchive, iNewID, SQL_RECORD_HASH_VERSION, szHash, szHashFailure))
		{
			return notArchived(kOutcome, "no hash", sqlite3_extended_errcode(pArchive),
					szHashFailure);
		}
		sqlite3_stmt* pStatement = NULL;
		bool const bStored = (sqlite3_prepare_v2(pArchive, ArchiveDatabaseSchema::szStoreHash,
				-1, &pStatement, NULL) == SQLITE_OK &&
				sqlite3_bind_int(pStatement, 1, iNewID) == SQLITE_OK &&
				// (szHash outlives the statement)
				sqlite3_bind_text(pStatement, 2, szHash, 16, SQLITE_STATIC) == SQLITE_OK &&
				sqlite3_bind_int(pStatement, 3, SQL_RECORD_HASH_VERSION) == SQLITE_OK &&
				sqlite3_step(pStatement) == SQLITE_DONE);
		sqlite3_finalize(pStatement);
		if (!bStored || sqlite3_changes(pArchive) != 1)
		{
			return notArchived(kOutcome, "write failed", sqlite3_extended_errcode(pArchive),
					"the record hash's place in the game's row");
		}
		std::memcpy(kOutcome.szHash, szHash, sizeof(szHash));
		return true;
	}

	/*	How many bytes of a database file are looked at before SQLite may
		read the file as a database: its header. */
	const int ARCHIVE_HEADER_BYTES = 100;

	/*	The size of the file behind "main" of pArchive and, if it has that
		many, its first ARCHIVE_HEADER_BYTES bytes (pHeader has room for
		them), through the connection's own file handle. No statement runs:
		SQLite does not read the file as a database for this.
		NULL, or why the file cannot be looked at: the connection has none
		(a database in memory), or the file layer failed (iError). */
	const char* lookAtArchiveFile(sqlite3* pArchive, sqlite3_int64& iFileBytes,
		unsigned char* pHeader, int& iError)
	{
		iFileBytes = 0;
		std::memset(pHeader, 0, static_cast<size_t>(ARCHIVE_HEADER_BYTES));
		sqlite3_file* pFile = NULL;
		iError = sqlite3_file_control(pArchive, "main", SQLITE_FCNTL_FILE_POINTER, &pFile);
		if (iError != SQLITE_OK || pFile == NULL || pFile->pMethods == NULL)
			return "not a file";
		iError = pFile->pMethods->xFileSize(pFile, &iFileBytes);
		if (iError == SQLITE_OK && iFileBytes >= ARCHIVE_HEADER_BYTES)
			iError = pFile->pMethods->xRead(pFile, pHeader, ARCHIVE_HEADER_BYTES, 0);
		return (iError == SQLITE_OK ? NULL : "unreadable");
	}

	/*	What the first bytes say of a file that is not empty: NULL if
		SQLite may read it as a database of the archive's kind, otherwise
		why not. Three of the questions that isImageHeaderPlausible asks of
		an image. */
	const char* judgeArchiveHeader(sqlite3_int64 iFileBytes, const unsigned char* pHeader)
	{
		if (iFileBytes < ARCHIVE_HEADER_BYTES ||
			std::memcmp(pHeader, "SQLite format 3\0", 16) != 0)
		{
			return "not SQLite";
		}
		// Write and read version 1 (rollback journal), as for an image
		if (pHeader[18] != 1 || pHeader[19] != 1)
			return "WAL mode";
		/*	Text encoding: UTF-8, or none yet (a database that never had a
			table). With another one every later statement would fail: the
			image is UTF-8, and one connection has one encoding. */
		if (bigEndian(pHeader + 56, 4) > 1u)
			return "UTF-16";
		return NULL;
	}

	/*	Whether SQLite's file layer finds a file of this name (UTF-8) that
		is not empty. False also if the layer cannot tell. */
	bool isFileThere(const char* szName)
	{
		sqlite3_vfs* const pVfs = sqlite3_vfs_find(NULL);
		int iFound = 0;
		return (pVfs != NULL && pVfs->xAccess != NULL &&
				pVfs->xAccess(pVfs, szName, SQLITE_ACCESS_EXISTS, &iFound) == SQLITE_OK &&
				iFound != 0);
	}

	enum ArchiveIdentity { ARCHIVE_IS_OURS, ARCHIVE_IS_NOT_OURS, ARCHIVE_IS_UNREADABLE };

	/*	Whose file "main" of pArchive is; for a file that is not empty (a
		file of 0 bytes is a new archive, and nothing else is).
		Ours: the application_id is the archive's and the version is at
		least 1. Check the prefix for the file's version up to the latest
		one known to this DLL. Each required table must be there as the steps of
		ArchiveDatabaseSchema make them on a database of their own (name,
		type, NOT NULL and key of each column, in their order). What a
		later version has added does not count: more tables, more columns
		behind these, a higher user_version. Nor does anything else in the
		file (a database browser's ANALYZE leaves a table sqlite_stat1).
		Not ours: szWhich (64 characters) says which of the three it was.
		Unreadable: SQLite failed, on the file or on the database that
		holds the steps' tables for the comparison; iError is its code. */
	ArchiveIdentity identifyArchive(sqlite3* pArchive, char* szWhich, int& iError)
	{
		szWhich[0] = '\0';
		iError = SQLITE_OK;
		sqlite3_int64 iApplication = 0;
		sqlite3_int64 iVersion = 0;
		if (!readInteger(pArchive, "PRAGMA main.application_id;", 0, iApplication) ||
			!readInteger(pArchive, "PRAGMA main.user_version;", 0, iVersion))
		{
			iError = sqlite3_extended_errcode(pArchive);
			return ARCHIVE_IS_UNREADABLE;
		}
		if (iApplication != SQL_ARCHIVE_APPLICATION_ID)
		{
			sprintf(szWhich, "application_id");
			return ARCHIVE_IS_NOT_OURS;
		}
		// Reads, including the check on load of an ended game, never migrate.
		if (iVersion < 1)
		{
			sprintf(szWhich, "user_version");
			return ARCHIVE_IS_NOT_OURS;
		}
		int const iExpected = (iVersion < SQL_ARCHIVE_SCHEMA_VERSION ?
				static_cast<int>(iVersion) : SQL_ARCHIVE_SCHEMA_VERSION);
		sqlite3* pModel = NULL;
		std::string szTables;
		ArchiveIdentity eIdentity = ARCHIVE_IS_UNREADABLE;
		if (sqlite3_open_v2(":memory:", &pModel,
			SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, NULL) == SQLITE_OK &&
			runSchemaSteps(pModel, ArchiveDatabaseSchema::aSteps,
			ArchiveDatabaseSchema::iNumSteps, 0, iExpected) &&
			queryText(pModel, "SELECT name FROM main.sqlite_schema "
			"WHERE type = 'table' ORDER BY name;", szTables) && !szTables.empty())
		{
			eIdentity = ARCHIVE_IS_OURS;
		}
		// (queryText ends every row with a line break)
		size_t iStart = 0;
		while (eIdentity == ARCHIVE_IS_OURS)
		{
			size_t const iEnd = szTables.find('\n', iStart);
			if (iEnd == std::string::npos)
				break; // no table is left
			std::string const szTable(szTables, iStart, iEnd - iStart);
			iStart = iEnd + 1;
			std::string const szSQL("PRAGMA main.table_info(" + szTable + ");");
			std::string szExpected;
			std::string szFound;
			if (!queryText(pModel, szSQL.c_str(), szExpected) || szExpected.empty())
				eIdentity = ARCHIVE_IS_UNREADABLE; // (iError follows below)
			else if (!queryText(pArchive, szSQL.c_str(), szFound))
			{
				iError = sqlite3_extended_errcode(pArchive);
				eIdentity = ARCHIVE_IS_UNREADABLE;
			}
			// The file's table begins with the columns of this DLL's
			else if (szFound.compare(0, szExpected.length(), szExpected) != 0)
			{
				sprintf(szWhich, "table %.40s", szTable.c_str());
				eIdentity = ARCHIVE_IS_NOT_OURS;
			}
		}
		// (sqlite3_open_v2 can return a handle even on failure)
		if (pModel != NULL)
		{
			if (eIdentity == ARCHIVE_IS_UNREADABLE && iError == SQLITE_OK)
				iError = sqlite3_extended_errcode(pModel);
			sqlite3_close(pModel);
		}
		// (no handle: there was no memory for one)
		if (eIdentity == ARCHIVE_IS_UNREADABLE && iError == SQLITE_OK)
			iError = SQLITE_NOMEM;
		return eIdentity;
	}

	/*	The part of archiveGame that runs inside the write transaction,
		when no other connection can change the file any more: whose file
		it is, its tables if it is new, and the copy.
		True: the caller is to commit. False: it is to roll back, and
		kOutcome says what happened (see copyGameToArchive). */
	bool archiveUnderLock(sqlite3* pArchive, ArchiveOutcome& kOutcome)
	{
		sqlite3_int64 iFileBytes = 0;
		unsigned char aHeader[ARCHIVE_HEADER_BYTES];
		int iError = SQLITE_OK;
		const char* const szRefused = lookAtArchiveFile(pArchive, iFileBytes, aHeader, iError);
		if (szRefused != NULL)
			return notArchived(kOutcome, szRefused, iError, "the file's size");
		/*	A new archive is a file of 0 bytes, and nothing else is: not a
			database without tables, which another program has made, and
			not a file whose first bytes are gone. (Nothing of this
			transaction has reached the file yet.) */
		if (iFileBytes == 0)
		{
			char szMarks[112];
			sprintf(szMarks, "PRAGMA main.application_id = %d; PRAGMA main.user_version = %d;",
					SQL_ARCHIVE_APPLICATION_ID, SQL_ARCHIVE_SCHEMA_VERSION);
			if (!runSchemaSteps(pArchive, ArchiveDatabaseSchema::aSteps,
				ArchiveDatabaseSchema::iNumSteps, 0, SQL_ARCHIVE_SCHEMA_VERSION) ||
				sqlite3_exec(pArchive, szMarks, NULL, NULL, NULL) != SQLITE_OK)
			{
				return notArchived(kOutcome, "not created",
						sqlite3_extended_errcode(pArchive), "the archive's tables");
			}
		}
		else
		{
			char szWhich[64];
			ArchiveIdentity const eIdentity = identifyArchive(pArchive, szWhich, iError);
			if (eIdentity == ARCHIVE_IS_UNREADABLE)
			{
				return notArchived(kOutcome, busyOr(iError, "unreadable"), iError,
						"the file's marks and tables");
			}
			if (eIdentity != ARCHIVE_IS_OURS)
				return notArchived(kOutcome, "not ours", SQLITE_OK, szWhich);
			// Upgrade an identified older archive in the same transaction
			// as the copy. A failed write or duplicate game rolls it back.
			sqlite3_int64 iVersion = 0;
			if (!readInteger(pArchive, "PRAGMA main.user_version;", 0, iVersion))
			{
				return notArchived(kOutcome, "unreadable",
						sqlite3_extended_errcode(pArchive), "archive version");
			}
			if (iVersion < SQL_ARCHIVE_SCHEMA_VERSION)
			{
				char szVersion[64];
				sprintf(szVersion, "PRAGMA main.user_version = %d;", SQL_ARCHIVE_SCHEMA_VERSION);
				if (!runSchemaSteps(pArchive, ArchiveDatabaseSchema::aSteps,
					ArchiveDatabaseSchema::iNumSteps, static_cast<int>(iVersion),
					SQL_ARCHIVE_SCHEMA_VERSION) ||
					sqlite3_exec(pArchive, szVersion, NULL, NULL, NULL) != SQLITE_OK ||
					identifyArchive(pArchive, szWhich, iError) != ARCHIVE_IS_OURS)
				{
					return notArchived(kOutcome, "write failed",
							sqlite3_extended_errcode(pArchive), "archive upgrade");
				}
			}
		}
		/*	(The game's connection is at this DLL's schema version: a savegame
			of an older one was upgraded when it was loaded.) */
		return copyGameToArchive(pArchive, SQL_SCHEMA_VERSION, kOutcome);
	}

	/*	The work of CvDatabaseManager::archiveGame on its two connections:
		pArchive, which the caller has opened on the file and closes
		afterwards, whatever happens here, and pGame, the game's own, which
		is read once and never written. szJournal: the name of the file with
		"-journal" behind it. kOutcome says how it went.
		The order matters at every step; see the comments. Nothing is
		released here: the copy of the image belongs to pArchive from the
		call that takes it, and closing pArchive rolls back what is open. */
	void writeGameToArchive(sqlite3* pArchive, sqlite3* pGame, const char* szJournal,
		bool bSecondChance, ArchiveOutcome& kOutcome)
	{
		/*	First of all: whatever a statement needs beside the tables (a
			statement journal, should a copy grow large) stays in memory.
			SQLite's file layer for temporary files has never run in this
			build, and a folder for them need not exist. */
		sqlite3_int64 iAnswer = 0;
		if (sqlite3_exec(pArchive, "PRAGMA temp_store = MEMORY;", NULL, NULL, NULL) != SQLITE_OK ||
			!readInteger(pArchive, "PRAGMA temp_store;", 0, iAnswer) || iAnswer != 2)
		{
			notArchived(kOutcome, "settings", sqlite3_extended_errcode(pArchive), "temp_store");
			return;
		}
		/*	The file's first bytes, before SQLite reads the file as a
			database: an empty file is a new archive; any other has to begin
			as a database of the archive's kind does, or it is left alone. */
		int iError = SQLITE_OK;
		sqlite3_int64 iFileBytes = 0;
		unsigned char aHeader[ARCHIVE_HEADER_BYTES];
		const char* szRefused = lookAtArchiveFile(pArchive, iFileBytes, aHeader, iError);
		if (szRefused == NULL && iFileBytes > 0 &&
			judgeArchiveHeader(iFileBytes, aHeader) != NULL && isFileThere(szJournal))
		{
			/*	Not a database by its first bytes, but a journal lies beside
				it: a write that died half-way can leave that (a first write
				leaves a file whose bytes are not there yet). SQLite puts
				such a file right at its first read, so it gets one, whatever
				it answers, and the file is judged by what it says then. */
			sqlite3_exec(pArchive, "SELECT count(*) FROM main.sqlite_schema;", NULL, NULL, NULL);
			int const iRead = sqlite3_extended_errcode(pArchive);
			if ((iRead & 0xFF) == SQLITE_BUSY)
			{
				notArchived(kOutcome, "file busy", iRead, "the recovery of a journal");
				return;
			}
			szRefused = lookAtArchiveFile(pArchive, iFileBytes, aHeader, iError);
		}
		if (szRefused == NULL && iFileBytes > 0)
			szRefused = judgeArchiveHeader(iFileBytes, aHeader);
		if (szRefused != NULL)
		{
			notArchived(kOutcome, szRefused, iError, "the file's first bytes");
			return;
		}
		/*	Foreign keys have to be switched on before the transaction
			begins (inside one, the statement does nothing). A trigger or a
			view that somebody has put into the file must not run in the
			game. */
		if (sqlite3_exec(pArchive, "PRAGMA foreign_keys = ON;", NULL, NULL, NULL) != SQLITE_OK ||
			!readInteger(pArchive, "PRAGMA foreign_keys;", 0, iAnswer) || iAnswer != 1)
		{
			notArchived(kOutcome, "settings", sqlite3_extended_errcode(pArchive), "foreign_keys");
			return;
		}
		int iTriggers = -1;
		int iViews = -1;
		if (sqlite3_db_config(pArchive, SQLITE_DBCONFIG_ENABLE_TRIGGER, 0, &iTriggers) != SQLITE_OK ||
			sqlite3_db_config(pArchive, SQLITE_DBCONFIG_ENABLE_VIEW, 0, &iViews) != SQLITE_OK ||
			iTriggers != 0 || iViews != 0)
		{
			notArchived(kOutcome, "settings", sqlite3_extended_errcode(pArchive),
					"triggers and views");
			return;
		}
		/*	SQLite reads the file as a database here for the first time (the
			tables of every database of the connection): another program's
			lock or a damaged first page shows at this call. */
		if (sqlite3_exec(pArchive, "ATTACH DATABASE ':memory:' AS game;", NULL, NULL, NULL) != SQLITE_OK)
		{
			iError = sqlite3_extended_errcode(pArchive);
			notArchived(kOutcome, busyOr(iError, "unreadable"), iError, "ATTACH");
			return;
		}
		sqlite3_int64 iBytes = 0;
		// The only call on the game's connection: a copy of its buffer
		unsigned char* const pImage = sqlite3_serialize(pGame, "main", &iBytes, 0);
		if (pImage == NULL) // (sqlite3_deserialize would take NULL for an empty database)
		{
			notArchived(kOutcome, "no image", SQLITE_NOMEM, "sqlite3_serialize");
			return;
		}
		/*	pImage is from sqlite3_malloc64. With FREEONCLOSE, SQLite owns it
			from this call on and releases it, also when the call fails: it
			is never released here. Not READONLY: BEGIN IMMEDIATE takes a
			write lock on "game" too, and would fail. */
		iError = sqlite3_deserialize(pArchive, "game", pImage, iBytes, iBytes,
				SQLITE_DESERIALIZE_FREEONCLOSE);
		if (iError != SQLITE_OK)
		{
			notArchived(kOutcome, "no image", iError, "sqlite3_deserialize");
			return;
		}
		/*	A second chance looks for the game before it asks for the write
			lock: when a savegame of an ended game is loaded, the game is in
			the file already as a rule, and the load should neither wait for
			a program that holds the file nor report a failure then. The
			answer counts only for a file that is the archive's. Any other
			answer, and a failed look, leave the decision to the locked
			part below. */
		if (bSecondChance && iFileBytes > 0)
		{
			char szWhich[64];
			bool bFound = false;
			int iArchiveID = 0;
			int iLookError = SQLITE_OK;
			if (identifyArchive(pArchive, szWhich, iLookError) == ARCHIVE_IS_OURS &&
				findArchivedGame(pArchive, bFound, iArchiveID) && bFound)
			{
				kOutcome.bBefore = true;
				kOutcome.iArchiveID = iArchiveID;
				return;
			}
		}
		/*	SQLite has the file for reading only. (A second chance has had
			its look by now: that a game is in the file can be said of such a
			file too.)
			XANA: 12-21-2026 (Claude) There are two ways to get here. The
			system does not let this user write the file (the file's rights,
			its read-only attribute). Or, on Windows, another program had the
			file open at that moment and let others read it but not write
			it, as a program that copies or synchronizes the folder may.
			SQLite's Windows layer does not wait for such a program: when a
			file that is there cannot be opened for writing, it opens it for
			reading at once and does not try again (sqlite/os_win.c, winOpen;
			read there, not seen on Windows). So this refusal need not say
			anything about the file, and it can be over a moment later: the
			next load of a savegame of the ended game tries again. */
		if (sqlite3_db_readonly(pArchive, "main") != 0)
		{
			notArchived(kOutcome, "read-only", SQLITE_OK, NULL);
			return;
		}
		// (After a BEGIN that failed, statements would write at once.)
		if (sqlite3_exec(pArchive, "BEGIN IMMEDIATE;", NULL, NULL, NULL) != SQLITE_OK ||
			sqlite3_get_autocommit(pArchive) != 0)
		{
			iError = sqlite3_extended_errcode(pArchive);
			notArchived(kOutcome, busyOr(iError, "no lock"), iError, "BEGIN IMMEDIATE");
			return;
		}
		if (archiveUnderLock(pArchive, kOutcome))
		{
			if (sqlite3_exec(pArchive, "COMMIT;", NULL, NULL, NULL) == SQLITE_OK)
				return;
			// (A program that is reading the file keeps the commit out.)
			iError = sqlite3_extended_errcode(pArchive);
			notArchived(kOutcome, busyOr(iError, "write failed"), iError, "COMMIT");
		}
		/*	Nothing of this transaction stays: the game was there already,
			or it is not archived. (After some failures SQLite has rolled
			back by itself.) */
		if (sqlite3_get_autocommit(pArchive) == 0)
			sqlite3_exec(pArchive, "ROLLBACK;", NULL, NULL, NULL);
	}
}

/*	Copies the game's records into the archive file. For a game that has its
	ending: CvGame::recordEnding calls this, through CvGame::archiveRecord,
	when it has recorded the ending. bSecondChance: the ending was recorded
	earlier, and a savegame of the ended game has been loaded
	(CvGame::archiveIfEnded).
	A second connection, which lives for the length of this call, opens the
	file and gets a copy of the game's image as schema "game". Nothing is
	written on the game's connection, and a failure leaves the game as it
	was: its records stay in the savegame.
	One game ID, one record: the first ending of a game that reaches the
	file stays, and a later call for the same game writes nothing.
	One event says what became of it: szEvent, then "; archived",
	"; archived before" or "; NOT archived: " and the reason in at most 12
	characters, with SQLite's code if SQLite was the cause. The line in the
	log adds, in parentheses, the game's number in the file and its record
	hash, or the step that failed. News; a problem if the game is not in
	the file; for the log only if a second chance finds the game there.
	True if the game is in the file afterwards.
	iBusyMilliseconds: how long a step waits for another program that holds
	the file. The game's thread waits that long. */
bool CvDatabaseManager::archiveGame(const char* szEvent, bool bSecondChance,
	int iBusyMilliseconds)
{
	ArchiveOutcome kOutcome;
	startOutcome(kOutcome);
	if (!isValid())
		notArchived(kOutcome, "no database", SQLITE_OK, NULL);
	else if (GetCurrentThreadId() != m_uiOwnerThread)
		notArchived(kOutcome, "wrong thread", SQLITE_OK, NULL);
	// (inside a transaction the image is not whole; cf. saveImage)
	else if (sqlite3_txn_state(m_sqlite->m_database, "main") != SQLITE_TXN_NONE)
		notArchived(kOutcome, "transaction", SQLITE_OK, NULL);
	else
	{
		// The path, and its two folders if they are not there yet
		CvString szFailure;
		CvString const szPath = getLocationForFile(szFailure, true);
		if (szPath.empty())
			notArchived(kOutcome, "no path", SQLITE_OK, szFailure.GetCString());
		else
		{
			sqlite3* pArchive = NULL;
			int const iOpened = sqlite3_open_v2(szPath.GetCString(), &pArchive,
					SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, NULL);
			if (iOpened != SQLITE_OK)
			{
				notArchived(kOutcome, "open failed", pArchive != NULL ?
						sqlite3_extended_errcode(pArchive) : iOpened, NULL);
			}
			else
			{
				sqlite3_busy_timeout(pArchive, iBusyMilliseconds);
				std::string szJournal(szPath.GetCString());
				szJournal += "-journal";
				writeGameToArchive(pArchive, m_sqlite->m_database, szJournal.c_str(),
						bSecondChance, kOutcome);
			}
			/*	On every path: closing rolls back what is open and releases
				the copy of the image.
				(sqlite3_open_v2 can return a handle even on failure) */
			if (pArchive != NULL && sqlite3_close(pArchive) != SQLITE_OK)
			{
				/*	(Only a statement that was not finalized keeps a connection
					from closing, and this call leaves none.) */
				FErrorMsg("The archive's connection did not close");
			}
		}
	}
	noteError(kOutcome.iError);
	/*	What the screen gets, and what the log's line adds to it. The
		screen keeps 60 characters of an event: the longest ending has 32
		("game ended: RISE_FALL, turn 1500"), "; NOT archived: " has 16,
		and a reason has at most 12. */
	char szScreen[96];
	char szLog[192];
	if (kOutcome.szReason != NULL)
	{
		sprintf(szScreen, "%.60s; NOT archived: %.12s", szEvent, kOutcome.szReason);
		if (kOutcome.szDetail[0] != '\0')
			sprintf(szLog, "%s (%.60s)", szScreen, kOutcome.szDetail);
		else sprintf(szLog, "%s", szScreen);
	}
	else
	{
		sprintf(szScreen, "%.60s; %s", szEvent, kOutcome.bBefore ? "archived before" : "archived");
		if (kOutcome.szHash[0] != '\0')
		{
			sprintf(szLog, "%s (game %d of the file, record hash %.16s)", szScreen,
					kOutcome.iArchiveID, kOutcome.szHash);
		}
		else if (kOutcome.iArchiveID != 0)
			sprintf(szLog, "%s (game %d of the file)", szScreen, kOutcome.iArchiveID);
		else sprintf(szLog, "%s", szScreen);
	}
	logState(szLog, kOutcome.szReason != NULL ? STATUS_PROBLEM :
			((kOutcome.bBefore && bSecondChance) ? STATUS_LOG_ONLY : STATUS_NEWS), szScreen);
	return (kOutcome.szReason == NULL);
}

/*	The record hash of the archived game iArchiveID: see hashRecord. Works
	on any connection whose "main" is an archive file, inside or outside a
	transaction, and writes nothing. */
bool CvDatabaseManager::computeRecordHash(sqlite3* pArchive, int iArchiveID,
	int iHashVersion, char* szHash, const char*& szFailure)
{
	return hashRecord(pArchive, iArchiveID, iHashVersion, szHash, szFailure);
}

// XANA: 12-23-2026 The reader of the seed (Claude)
/*	The work of CvDatabaseManager::isRecordIntact, as a function that the
	reader of the seed can call as well (the member is the manager's own):
	see there. */
namespace
{
	bool isStoredRecordIntact(sqlite3* pArchive, int iArchiveID, const char*& szFailure,
		int* piVerifiedVersion = NULL)
	{
		szFailure = RECORD_UNREADABLE;
		char szStored[17];
		szStored[0] = '\0';
		int iHashVersion = 0;
		bool bStored = false;
		sqlite3_stmt* pStatement = NULL;
		if (sqlite3_prepare_v2(pArchive, ArchiveDatabaseSchema::szStoredHash, -1,
			&pStatement, NULL) == SQLITE_OK &&
			sqlite3_bind_int(pStatement, 1, iArchiveID) == SQLITE_OK)
		{
			int const iResult = sqlite3_step(pStatement);
			if (iResult == SQLITE_DONE)
				szFailure = "no such game";
			else if (iResult == SQLITE_ROW)
			{
				szFailure = "no record hash";
				if (sqlite3_column_type(pStatement, 0) == SQLITE_TEXT &&
					sqlite3_column_type(pStatement, 1) == SQLITE_INTEGER)
				{
					const unsigned char* pText = sqlite3_column_text(pStatement, 0);
					sqlite3_int64 const iVersion = sqlite3_column_int64(pStatement, 1);
					if (pText != NULL && sqlite3_column_bytes(pStatement, 0) == 16 &&
						iVersion >= 1 && iVersion <= 0x7fffffff)
					{
						std::memcpy(szStored, pText, 16);
						szStored[16] = '\0';
						iHashVersion = static_cast<int>(iVersion);
						bStored = true;
					}
				}
			}
		}
		sqlite3_finalize(pStatement);
		if (!bStored)
			return false;
		char szNow[17];
		if (!hashRecord(pArchive, iArchiveID, iHashVersion, szNow, szFailure))
			return false;
		if (std::memcmp(szNow, szStored, 17) != 0)
		{
			szFailure = "the record hash does not match";
			return false;
		}
		if (piVerifiedVersion != NULL)
			*piVerifiedVersion = iHashVersion;
		szFailure = NULL;
		return true;
	}
}
// XANA: 12-23-2026 The reader of the seed (Claude)

/*	Whether the archived game iArchiveID still has the rows that it was
	archived with: its hash is computed anew, by the list that the game's own
	row names, and compared with the one in that row. If not, szFailure says
	why; a reader leaves such a game out.
	This tells of accidents and of casual edits. It is no lock: the recipe is
	public, and whoever changes a row can compute the new hash as well. A
	reader therefore still judges every cell by its type and its range.
	Call it inside a transaction if the file may change meanwhile. A reader
	of a file that others can edit should also lower its connection's
	SQLITE_LIMIT_LENGTH first: a text beyond MAX_RECORD_TEXT_BYTES is
	refused here, but only after SQLite has loaded it. */
bool CvDatabaseManager::isRecordIntact(sqlite3* pArchive, int iArchiveID,
	const char*& szFailure)
{
	return isStoredRecordIntact(pArchive, iArchiveID, szFailure); // XANA: 12-23-2026 (Claude) the body is the function above
}
// XANA: 12-23-2026 The reader of the seed (Claude)
/*	Whether the iLength bytes at szText are well-formed UTF-8 that a text
	value can be: the Unicode Standard, table 3-7. Refused: a NUL, a byte
	that UTF-8 does not have (C0, C1, F5 to FF), a continuation byte without
	its lead byte, a sequence cut short, an overlong form (E0 80..9F,
	F0 80..8F), a surrogate (ED A0..BF) and anything above U+10FFFF
	(F4 90..BF). No byte beyond the length is looked at.
	(Moved here, unchanged, from CvSQLCommand::isWellFormedUTF8, which calls
	it: XANA: 12-21-2026 UTF-8 text in commands (Claude).) */
bool CvDatabaseManager::isWellFormedUTF8(const char* szText, int iLength)
{
	if (szText == NULL || iLength < 0)
		return false;
	const unsigned char* const pText = reinterpret_cast<const unsigned char*>(szText);
	int i = 0;
	while (i < iLength)
	{
		unsigned int const uiLead = pText[i];
		int iMore = 0; // continuation bytes that follow the lead byte
		// The range of the first continuation byte; the others: 80 to BF
		unsigned int uiMin = 0x80;
		unsigned int uiMax = 0xBF;
		if (uiLead == 0)
			return false;
		if (uiLead >= 0x80)
		{
			if (uiLead >= 0xC2 && uiLead <= 0xDF)
				iMore = 1;
			else if (uiLead >= 0xE0 && uiLead <= 0xEF)
			{
				iMore = 2;
				if (uiLead == 0xE0)
					uiMin = 0xA0; // below: an overlong form
				else if (uiLead == 0xED)
					uiMax = 0x9F; // above: a surrogate
			}
			else if (uiLead >= 0xF0 && uiLead <= 0xF4)
			{
				iMore = 3;
				if (uiLead == 0xF0)
					uiMin = 0x90; // below: an overlong form
				else if (uiLead == 0xF4)
					uiMax = 0x8F; // above: beyond U+10FFFF
			}
			else return false; // 80 to C1, F5 to FF
		}
		if (iMore > iLength - i - 1)
			return false; // cut short
		for (int j = 1; j <= iMore; j++)
		{
			unsigned int const uiNext = pText[i + j];
			if (uiNext < uiMin || uiNext > uiMax)
				return false;
			uiMin = 0x80;
			uiMax = 0xBF;
		}
		i += iMore + 1;
	}
	return true;
}
// XANA: 12-23-2026 The reader of the seed (Claude)

// XANA: 12-23-2026 The reader of the seed (Claude)
/*	The seed of a new game: sums over the games of the cross-save file, by
	the rules that XANA settled on December 23, 2026
	(docs/SQLiteGameDatabase.md, "What waits for Build B"; SQL_SEED_VERSION
	names them).

	Which games count. Those of the new game's mod and ruleset, the newest
	first. A game is passed over if it lasted iMinTurns turns or fewer
	("short"), or if an upgrade row says that it began under a schema
	version below 3 ("old": no contacts, evaluations or control rows).
	Every other game is checked: its record hash (isRecordIntact), and then
	every cell that is read here, by its type and its range, and every
	reference by whether it leads somewhere. A game that fails is left out
	("changed"); it takes no place among the newest N. The games that pass
	are the victory history; the newest N of them are the window.

	XANA: 12-23-2026 (Claude) The window is of the new game's own labels,
	its series and its season, as far as the request's scope says
	(Seed::ScopeTypes): by default only the games that have both labels as
	the new game has them, and a game without labels then gets the games
	without labels. A label that a game does not have is equal only to one
	that the other does not have either; a text is compared byte for byte.
	A game with other labels takes no place among the newest N; it is in
	the victory history all the same, where the labels keep the games apart
	in any case.

	Who a row is about. A participant counts under the leader head and the
	personality of its newest personality row (its own leader key and no
	personality if it has none), and under one of three kinds by the turns
	that a person played it: its turns run from its joining to its last
	elimination (if it was not alive at the ending), to the joining of the
	next participant of its slot, or to the game's end, whichever is first;
	a person's turns are the spans that begin with a control row HUMAN.
	PLAYER: at least nine tenths; AI: at most one tenth; else MIXED. (A
	participant without a turn: by its last control row.) In the facts of
	a war, the two sides of its evaluation count under the personality rows
	that the evaluation names, so a row can be without an appearance: a
	leader that went to war under one personality and ended the game under
	another. Conquest and capitulation credits use each side's recorded
	personality at the last-city loss or surrender when available (schema
	7, archive hash 2). Legacy events retain the earlier attribution.

	What is summed is said with each table of schema version 5
	(CvGameDatabaseSchema.h). The window feeds the leader rows, the pair
	rows and the endings; the whole victory history feeds the victory rows.

	Everything is first read into plain structures and judged; only a game
	that passed is added to the sums. The sums are kept in 64 bits and have
	to fit into 32 in the end, the rows have to be within the limits of
	CvSeedData.h, and the reader's own work is counted (MAX_SEED_WORK):
	otherwise the file gives no seed ("too large"), never a part of one. */
namespace
{
	const int MAX_SEED_CANDIDATES = 5000; // games of one mod and ruleset that are looked at
	/*	What one game may have before it is left out: participants (a
		game of 18 slots has as many, and one more for each colony or
		other new holder of a slot), contacts (each pair of them once),
		victories that were enabled, and rows of any other table. Far more
		than a game writes, and few enough that a game made to be slow
		costs little. */
	const int MAX_SEED_PARTICIPANTS = 128;
	const int MAX_SEED_CONTACTS = MAX_SEED_PARTICIPANTS * (MAX_SEED_PARTICIPANTS - 1) / 2;
	const int MAX_SEED_VICTORY_ROWS = 64;
	const int MAX_SEED_ROWS = 20000;
	/*	Steps of the reader's own loops, of which a game of 18 civs in the
		window takes about a thousand, and one of 128 participants, as
		many as a game may have, some seventeen thousand: seconds of work
		at most. */
	const sqlite3_int64 MAX_SEED_WORK = 20000000;
	/*	SQLite's own steps: a call of the progress handler every 1000 steps
		of a statement, and at most this many calls for the whole read. A
		count and not a clock, so the same file gives the same outcome on
		every computer: a hundred million steps, which is seconds of work,
		and twenty times what five thousand games of 18 civs need. (A
		statement of fewer steps is never counted; of those there are no
		more than some twenty for each game.) */
	const int SEED_PROGRESS_STEPS = 1000;
	const int MAX_SEED_PROGRESS_CALLS = 100000;
	const int MAX_SEED_LENGTH = 1000000; // bytes of one value or row that SQLite may load

	enum SeedCauseTypes { SEED_CAUSE_DIRECT, SEED_CAUSE_HIRED, SEED_CAUSE_OTHER };

	// One archived game as the reader takes it: only what the sums need
	struct SeedParticipant
	{
		int iSlot;
		std::string szLeaderKey;
		std::string szCivKey;
		int iTurnJoined;
		bool bAlive;
		int iScore;
		int iTeamLeader; // -1: none on record
		// Worked out from the other tables (judgeSeedGame):
		int iTurns;
		int iPlayerTurns;
		int iPlayed; // a Seed::PlayedTypes
		int iIdentity; // its place in SeedSums::identities
		bool bCredited; // the winner, or a living member of the winner's team
		int iLastPersonality; // -1: no row
		std::vector<int> aiPersonalityIDs; // ascending, for event-time lookups
		int iLastElimination; // the turn of its last death; -1: none
		bool bLastControlHuman;
	};
	struct SeedPersonality
	{
		int iParticipant;
		std::string szLeaderKey; // empty: none on record
		std::string szPersonalityKey;
	};
	struct SeedControl
	{
		int iParticipant;
		int iTurn;
		bool bHuman;
	};
	struct SeedContact
	{
		int iFirst;
		int iSecond;
		bool bInheritedWar;
	};
	struct SeedWar
	{
		int iDeclarer;
		int iTarget;
		int iCause; // a SeedCauseTypes
		bool bPlanned; // the war plan was LIMITED or TOTAL
		bool abValue[4]; // whether the war has: declarer utility, its base, target utility, its base
		int aiValue[4];
		int iAgainst; // -1: no evaluation record
		int iDeclarerPersonality; // -1: none named
		int iAgainstPersonality;
		bool bCapitulation;
		int iPersonalitiesBefore; // -1: legacy, 0: unresolved
		int iLoser; // -1: none
	};
	struct SeedElimination
	{
		int iParticipant;
		int iTurn;
		bool bConquered;
		int iPersonalitiesBefore; // at capture, even if death came later
		int iTaker; // -1: nobody is named
	};
	struct SeedGame
	{
		int iHashVersion; // selected by the verified record, not the file version
		int iStartTurn;
		int iEndTurn;
		int iWinner; // -1: none
		bool bRetired;
		std::string szEndKey;
		std::string szVictoryKey; // empty: none
		std::string szSeries;
		std::string szSeason;
		std::vector<std::string> victories; // enabled, each once
		std::vector<SeedParticipant> participants; // by iParticipantID, from 0 on
		std::vector<SeedPersonality> personalities; // by iPersonalityID, from 0 on
		std::vector<SeedControl> controls;
		std::vector<SeedContact> contacts;
		std::vector<SeedWar> wars;
		std::vector<SeedElimination> eliminations;
	};

	// Whom a row is about: the key of a row of table SeedLeader
	struct SeedIdentity
	{
		std::string szLeaderKey;
		std::string szPersonalityKey;
		int iPlayed;
		bool operator<(SeedIdentity const& kOther) const
		{
			int iOrder = szLeaderKey.compare(kOther.szLeaderKey);
			if (iOrder == 0)
				iOrder = szPersonalityKey.compare(kOther.szPersonalityKey);
			if (iOrder != 0)
				return (iOrder < 0);
			return (iPlayed < kOther.iPlayed);
		}
	};
	struct SeedLeaderSums
	{
		SeedLeaderSums() { std::memset(aiValue, 0, sizeof(aiValue)); }
		sqlite3_int64 aiValue[Seed::NUM_LEADER_VALUES];
	};
	struct SeedPairSums
	{
		SeedPairSums() : bLinked(false) { std::memset(aiValue, 0, sizeof(aiValue)); }
		sqlite3_int64 aiValue[Seed::NUM_PAIR_VALUES];
		bool bLinked; // more than "took part in the same game"
	};
	struct SeedVictoryKey
	{
		int iIdentity;
		int iLabel;
		std::string szCivKey;
		std::string szVictoryKey;
		bool operator<(SeedVictoryKey const& kOther) const
		{
			if (iIdentity != kOther.iIdentity)
				return (iIdentity < kOther.iIdentity);
			if (iLabel != kOther.iLabel)
				return (iLabel < kOther.iLabel);
			int const iOrder = szCivKey.compare(kOther.szCivKey);
			if (iOrder != 0)
				return (iOrder < 0);
			return (szVictoryKey.compare(kOther.szVictoryKey) < 0);
		}
	};
	struct SeedVictorySums
	{
		SeedVictorySums() { std::memset(aiValue, 0, sizeof(aiValue)); }
		sqlite3_int64 aiValue[4]; // enabled, retired, wins, wins not verified
	};
	typedef std::pair<int, int> SeedPairKey;
	typedef std::pair<std::string, std::string> SeedLabelKey;

	// The sums over the games read so far. Identities and labels are numbered as they come.
	struct SeedSums
	{
		SeedSums() : iWork(0), bWinsOnly(false) {}
		std::map<SeedIdentity, int> identityNumbers;
		std::vector<SeedIdentity> identities;
		std::vector<SeedLeaderSums> leaders;
		std::map<SeedPairKey, SeedPairSums> pairs;
		std::map<SeedLabelKey, int> labelNumbers;
		std::map<SeedVictoryKey, SeedVictorySums> victories;
		std::map<std::string, sqlite3_int64> endings;
		sqlite3_int64 iWork;
		bool bWinsOnly;
	};

	/* A full key never disappears as older games are read. Once the
	   victory row limit is crossed, keep only the two win counters for
	   every credited key, including keys first credited later. Do not
	   restart the read or spend a second work budget. */
	bool fitSeedVictories(SeedSums& kSums)
	{
		if (kSums.victories.size() <= static_cast<size_t>(Seed::MAX_VICTORIES))
			return true;
		if (kSums.bWinsOnly)
			return false;
		kSums.bWinsOnly = true;
		typedef std::map<SeedVictoryKey, SeedVictorySums> VictoryMap;
		VictoryMap::iterator it = kSums.victories.begin();
		while (it != kSums.victories.end())
		{
			VictoryMap::iterator const here = it++;
			if (here->second.aiValue[2] == 0 && here->second.aiValue[3] == 0)
				kSums.victories.erase(here);
		}
		return kSums.victories.size() <= static_cast<size_t>(Seed::MAX_VICTORIES);
	}

	// How the reading of a game, or of the file, went
	enum SeedStep
	{
		SEED_STEP_DONE,
		SEED_STEP_CHANGED, // the game is not as it was written: left out
		SEED_STEP_FAILED // SQLite failed, or a limit was reached: no seed
	};

	// The number of a cell, if it is a whole number that an int holds
	bool seedInt(sqlite3_stmt* pStatement, int iColumn, int& iValue)
	{
		if (sqlite3_column_type(pStatement, iColumn) != SQLITE_INTEGER)
			return false;
		sqlite3_int64 const iCell = sqlite3_column_int64(pStatement, iColumn);
		if (iCell < -0x7fffffff || iCell > 0x7fffffff)
			return false;
		iValue = static_cast<int>(iCell);
		return true;
	}

	// The same, with iNone for NULL
	bool seedIntOrNull(sqlite3_stmt* pStatement, int iColumn, int iNone, int& iValue)
	{
		if (sqlite3_column_type(pStatement, iColumn) == SQLITE_NULL)
		{
			iValue = iNone;
			return true;
		}
		return seedInt(pStatement, iColumn, iValue);
	}

	// 0 or 1
	bool seedFlag(sqlite3_stmt* pStatement, int iColumn, bool& bValue)
	{
		int iValue = 0;
		if (!seedInt(pStatement, iColumn, iValue) || (iValue != 0 && iValue != 1))
			return false;
		bValue = (iValue == 1);
		return true;
	}

	/*	The text of a cell, if a command of the game takes it as a text
		value: well-formed UTF-8 without a NUL, 1 to 127 bytes
		(Seed::MAX_KEY_BYTES). NULL gives
		an empty text, if bMayBeNull. (The file never holds an empty text
		where the game recorded none: it holds NULL.) */
	bool seedText(sqlite3_stmt* pStatement, int iColumn, bool bMayBeNull, std::string& szText)
	{
		szText.clear();
		int const iType = sqlite3_column_type(pStatement, iColumn);
		if (iType == SQLITE_NULL)
			return bMayBeNull;
		if (iType != SQLITE_TEXT)
			return false;
		const unsigned char* const pText = sqlite3_column_text(pStatement, iColumn);
		int const iBytes = sqlite3_column_bytes(pStatement, iColumn);
		if (pText == NULL || iBytes < 1 || iBytes > Seed::MAX_KEY_BYTES ||
			!CvDatabaseManager::isWellFormedUTF8(reinterpret_cast<const char*>(pText), iBytes))
		{
			return false;
		}
		szText.assign(reinterpret_cast<const char*>(pText), static_cast<size_t>(iBytes));
		return true;
	}

	/*	Whether a code of SQLite says that one game of the file cannot be
		read, as opposed to the file: a value beyond the limit on lengths
		that the reader's connection has (SQLITE_TOOBIG; the value is not
		loaded). Such a game is left out like one with a wrong cell. */
	bool isSeedGameFailure(int iError)
	{
		return ((iError & 0xFF) == SQLITE_TOOBIG);
	}

	/*	A label of a game (its series, its season): a text as seedText
		takes it, or none. An empty text is none as well: the labels are
		not under the record hash and may be edited, and that is what a
		database browser leaves in a cell that has been cleared. */
	bool seedLabel(sqlite3_stmt* pStatement, int iColumn, std::string& szText)
	{
		if (sqlite3_column_type(pStatement, iColumn) == SQLITE_TEXT &&
			sqlite3_column_bytes(pStatement, iColumn) == 0)
		{
			szText.clear();
			return true;
		}
		return seedText(pStatement, iColumn, true, szText);
	}

	/*	Runs one of the reads of a game (ArchiveDatabaseSchema::szSeed...)
		and hands each row to pTakeRow, which says whether the row is as
		the game wrote it. No more than iMaxRows rows.
		DONE; CHANGED if a row was not taken, there are too many or a value
		is too long to be loaded; FAILED if SQLite failed otherwise (its
		code is in iError). */
	SeedStep readSeedRows(sqlite3* pArchive, const char* szSQL, int iArchiveID, int iMaxRows,
		bool (*pTakeRow)(sqlite3_stmt*, SeedGame&), SeedGame& kGame, int& iError)
	{
		sqlite3_stmt* pStatement = NULL;
		if (sqlite3_prepare_v2(pArchive, szSQL, -1, &pStatement, NULL) != SQLITE_OK ||
			sqlite3_bind_int(pStatement, 1, iArchiveID) != SQLITE_OK)
		{
			iError = sqlite3_extended_errcode(pArchive);
			sqlite3_finalize(pStatement);
			return SEED_STEP_FAILED;
		}
		SeedStep eStep = SEED_STEP_DONE;
		int iRows = 0;
		int iResult = sqlite3_step(pStatement);
		while (iResult == SQLITE_ROW && eStep == SEED_STEP_DONE)
		{
			iRows++;
			if (iRows > iMaxRows || !pTakeRow(pStatement, kGame))
				eStep = SEED_STEP_CHANGED;
			else iResult = sqlite3_step(pStatement);
		}
		if (eStep == SEED_STEP_DONE && iResult != SQLITE_DONE)
		{
			int const iStepError = sqlite3_extended_errcode(pArchive);
			if (isSeedGameFailure(iStepError))
				eStep = SEED_STEP_CHANGED;
			else
			{
				iError = iStepError;
				eStep = SEED_STEP_FAILED;
			}
		}
		sqlite3_finalize(pStatement);
		return eStep;
	}

	// The rows of the reads, one function for each table. False: not as a game writes it.
	bool takeSeedGame(sqlite3_stmt* pStatement, SeedGame& kGame)
	{
		return (seedInt(pStatement, 0, kGame.iStartTurn) && kGame.iStartTurn >= 0 &&
				seedInt(pStatement, 1, kGame.iEndTurn) && kGame.iEndTurn >= kGame.iStartTurn &&
				seedText(pStatement, 2, false, kGame.szEndKey) &&
				seedText(pStatement, 3, true, kGame.szVictoryKey) &&
				seedIntOrNull(pStatement, 4, -1, kGame.iWinner) && kGame.iWinner >= -1 &&
				seedLabel(pStatement, 5, kGame.szSeries) &&
				seedLabel(pStatement, 6, kGame.szSeason));
	}

	bool takeSeedVictory(sqlite3_stmt* pStatement, SeedGame& kGame)
	{
		std::string szKey;
		if (!seedText(pStatement, 0, false, szKey))
			return false;
		// (each once, whatever the file's list has)
		if (std::find(kGame.victories.begin(), kGame.victories.end(), szKey) == kGame.victories.end())
			kGame.victories.push_back(szKey);
		return true;
	}

	bool takeSeedParticipant(sqlite3_stmt* pStatement, SeedGame& kGame)
	{
		SeedParticipant kRow;
		int iID = -1;
		// (the IDs count from 0 in the order of joining)
		if (!seedInt(pStatement, 0, iID) || iID != static_cast<int>(kGame.participants.size()) ||
			!seedInt(pStatement, 1, kRow.iSlot) || kRow.iSlot < 0 ||
			!seedText(pStatement, 2, false, kRow.szLeaderKey) ||
			!seedText(pStatement, 3, false, kRow.szCivKey) ||
			!seedInt(pStatement, 4, kRow.iTurnJoined) || kRow.iTurnJoined < 0 ||
			!seedFlag(pStatement, 5, kRow.bAlive) ||
			!seedInt(pStatement, 6, kRow.iScore) || kRow.iScore < 0 ||
			!seedIntOrNull(pStatement, 7, -1, kRow.iTeamLeader) || kRow.iTeamLeader < -1)
		{
			return false;
		}
		kRow.iTurns = kRow.iPlayerTurns = 0;
		kRow.iPlayed = Seed::PLAYED_AI;
		kRow.iIdentity = kRow.iLastPersonality = kRow.iLastElimination = -1;
		kRow.bCredited = kRow.bLastControlHuman = false;
		kGame.participants.push_back(kRow);
		return true;
	}

	bool takeSeedPersonality(sqlite3_stmt* pStatement, SeedGame& kGame)
	{
		SeedPersonality kRow;
		int iID = -1;
		if (!seedInt(pStatement, 0, iID) || iID != static_cast<int>(kGame.personalities.size()) ||
			!seedInt(pStatement, 1, kRow.iParticipant) ||
			!seedText(pStatement, 2, true, kRow.szLeaderKey) ||
			!seedText(pStatement, 3, true, kRow.szPersonalityKey))
		{
			return false;
		}
		kGame.personalities.push_back(kRow);
		return true;
	}

	bool takeSeedControl(sqlite3_stmt* pStatement, SeedGame& kGame)
	{
		SeedControl kRow;
		std::string szKey;
		if (!seedInt(pStatement, 0, kRow.iParticipant) ||
			!seedInt(pStatement, 1, kRow.iTurn) || kRow.iTurn < 0 ||
			!seedText(pStatement, 2, false, szKey))
		{
			return false;
		}
		kRow.bHuman = (szKey == "HUMAN");
		kGame.controls.push_back(kRow);
		return true;
	}

	bool takeSeedContact(sqlite3_stmt* pStatement, SeedGame& kGame)
	{
		SeedContact kRow;
		if (!seedInt(pStatement, 0, kRow.iFirst) || !seedInt(pStatement, 1, kRow.iSecond) ||
			!seedFlag(pStatement, 2, kRow.bInheritedWar))
		{
			return false;
		}
		kGame.contacts.push_back(kRow);
		return true;
	}

	// An explicit zero is different from a missing (pre-upgrade) marker.
	// Columns added to a v1 record are outside its hash and never consulted.
	bool seedPersonalityBoundary(sqlite3_stmt* pStatement, int iColumn,
		SeedGame const& kGame, int& iBefore)
	{
		iBefore = -1;
		if (kGame.iHashVersion == 1 || sqlite3_column_type(pStatement, iColumn) == SQLITE_NULL)
			return true;
		return seedInt(pStatement, iColumn, iBefore) && iBefore >= 0 &&
				iBefore <= static_cast<int>(kGame.personalities.size());
	}

	bool takeSeedWar(sqlite3_stmt* pStatement, SeedGame& kGame)
	{
		SeedWar kRow;
		std::string szCause;
		std::string szPlan;
		std::string szEnd;
		if (!seedInt(pStatement, 0, kRow.iDeclarer) || !seedInt(pStatement, 1, kRow.iTarget) ||
			!seedText(pStatement, 2, false, szCause) || !seedText(pStatement, 3, true, szPlan) ||
			!seedIntOrNull(pStatement, 8, -1, kRow.iAgainst) || kRow.iAgainst < -1 ||
			!seedIntOrNull(pStatement, 9, -1, kRow.iDeclarerPersonality) ||
			kRow.iDeclarerPersonality < -1 ||
			!seedIntOrNull(pStatement, 10, -1, kRow.iAgainstPersonality) ||
			kRow.iAgainstPersonality < -1 ||
			!seedText(pStatement, 11, true, szEnd) ||
			!seedIntOrNull(pStatement, 12, -1, kRow.iLoser) || kRow.iLoser < -1)
		{
			return false;
		}
		// The four utilities, columns 4 to 7; NULL where no AI weighed the war
		for (int i = 0; i < 4; i++)
		{
			kRow.abValue[i] = (sqlite3_column_type(pStatement, 4 + i) != SQLITE_NULL);
			kRow.aiValue[i] = 0;
			if (kRow.abValue[i] && !seedInt(pStatement, 4 + i, kRow.aiValue[i]))
				return false;
		}
		kRow.iCause = (szCause == "DIRECT" ? SEED_CAUSE_DIRECT :
				(szCause == "HIRED" ? SEED_CAUSE_HIRED : SEED_CAUSE_OTHER));
		kRow.bPlanned = (szPlan == "LIMITED" || szPlan == "TOTAL");
		kRow.bCapitulation = (szEnd == "CAPITULATION");
		if (!seedPersonalityBoundary(pStatement, 13, kGame, kRow.iPersonalitiesBefore) ||
			(kRow.iPersonalitiesBefore >= 0 && (!kRow.bCapitulation ||
			(kRow.iLoser >= 0 && kRow.iLoser != kRow.iDeclarer && kRow.iLoser != kRow.iTarget))))
		{
			return false;
		}
		kGame.wars.push_back(kRow);
		return true;
	}

	bool takeSeedElimination(sqlite3_stmt* pStatement, SeedGame& kGame)
	{
		SeedElimination kRow;
		std::string szCause;
		if (!seedInt(pStatement, 0, kRow.iParticipant) ||
			!seedInt(pStatement, 1, kRow.iTurn) || kRow.iTurn < 0 ||
			!seedText(pStatement, 2, false, szCause) ||
			!seedIntOrNull(pStatement, 3, -1, kRow.iTaker) || kRow.iTaker < -1)
		{
			return false;
		}
		kRow.bConquered = (szCause == "CONQUERED");
		if (!seedPersonalityBoundary(pStatement, 4, kGame, kRow.iPersonalitiesBefore) ||
			(kRow.iPersonalitiesBefore >= 0 && (!kRow.bConquered || kRow.iParticipant == kRow.iTaker)))
		{
			return false;
		}
		kGame.eliminations.push_back(kRow);
		return true;
	}

	// The game's own row: exactly one. (The other tables are read by readSeedGame.)
	SeedStep readSeedGameRow(sqlite3* pArchive, int iArchiveID, SeedGame& kGame, int& iError)
	{
		// (a row count of 0 is told apart by the end key, which no game lacks)
		kGame.szEndKey.clear();
		SeedStep const eStep = readSeedRows(pArchive, ArchiveDatabaseSchema::szSeedGame,
				iArchiveID, 1, takeSeedGame, kGame, iError);
		if (eStep == SEED_STEP_DONE && kGame.szEndKey.empty())
			return SEED_STEP_CHANGED;
		return eStep;
	}

	// The rows of the game's other tables, each judged as it is read
	SeedStep readSeedGame(sqlite3* pArchive, int iArchiveID, SeedGame& kGame, int& iError)
	{
		struct Read
		{
			const char* szSQL;
			int iMaxRows;
			bool (*pTakeRow)(sqlite3_stmt*, SeedGame&);
		};
		Read const aReads[] =
		{
			{ ArchiveDatabaseSchema::szSeedVictories, MAX_SEED_VICTORY_ROWS, takeSeedVictory },
			{ ArchiveDatabaseSchema::szSeedParticipants, MAX_SEED_PARTICIPANTS, takeSeedParticipant },
			{ ArchiveDatabaseSchema::szSeedPersonalities, MAX_SEED_ROWS, takeSeedPersonality },
			{ ArchiveDatabaseSchema::szSeedControls, MAX_SEED_ROWS, takeSeedControl },
			{ ArchiveDatabaseSchema::szSeedContacts, MAX_SEED_CONTACTS, takeSeedContact },
			{ kGame.iHashVersion == 1 ? ArchiveDatabaseSchema::szSeedWars :
					ArchiveDatabaseSchema::szSeedWars2, MAX_SEED_ROWS, takeSeedWar },
			{ kGame.iHashVersion == 1 ? ArchiveDatabaseSchema::szSeedEliminations :
					ArchiveDatabaseSchema::szSeedEliminations2, MAX_SEED_ROWS, takeSeedElimination }
		};
		for (int i = 0; i < static_cast<int>(sizeof(aReads) / sizeof(aReads[0])); i++)
		{
			SeedStep const eStep = readSeedRows(pArchive, aReads[i].szSQL, iArchiveID,
					aReads[i].iMaxRows, aReads[i].pTakeRow, kGame, iError);
			if (eStep != SEED_STEP_DONE)
				return eStep;
		}
		return SEED_STEP_DONE;
	}

	/*	Whether every row of the game names participants and personality
		rows that the game has, and works out for each participant what the
		sums need of it: its turns, the turns that a person played it, its
		kind, whether it won. False: the game is not as it was written. */
	bool judgeSeedGame(SeedGame& kGame)
	{
		int const iParticipants = static_cast<int>(kGame.participants.size());
		int const iPersonalities = static_cast<int>(kGame.personalities.size());
		if (iParticipants < 1 || kGame.iWinner >= iParticipants)
			return false;
		kGame.bRetired = (kGame.szEndKey == "RETIRED");
		for (int i = 0; i < iPersonalities; i++)
		{
			int const iParticipant = kGame.personalities[i].iParticipant;
			if (iParticipant < 0 || iParticipant >= iParticipants)
				return false;
			kGame.participants[iParticipant].iLastPersonality = i;
			if (kGame.iHashVersion >= 2)
				kGame.participants[iParticipant].aiPersonalityIDs.push_back(i);
		}
		for (size_t i = 0; i < kGame.eliminations.size(); i++)
		{
			SeedElimination const& kRow = kGame.eliminations[i];
			if (kRow.iParticipant < 0 || kRow.iParticipant >= iParticipants ||
				kRow.iTaker >= iParticipants)
			{
				return false;
			}
			kGame.participants[kRow.iParticipant].iLastElimination = kRow.iTurn;
		}
		for (size_t i = 0; i < kGame.contacts.size(); i++)
		{
			SeedContact const& kRow = kGame.contacts[i];
			// (the lower ID first, as the game writes a contact)
			if (kRow.iFirst < 0 || kRow.iSecond <= kRow.iFirst || kRow.iSecond >= iParticipants)
				return false;
		}
		for (size_t i = 0; i < kGame.wars.size(); i++)
		{
			SeedWar const& kRow = kGame.wars[i];
			if (kRow.iDeclarer < 0 || kRow.iDeclarer >= iParticipants ||
				kRow.iTarget < 0 || kRow.iTarget >= iParticipants ||
				kRow.iAgainst >= iParticipants || kRow.iLoser >= iParticipants ||
				kRow.iDeclarerPersonality >= iPersonalities ||
				kRow.iAgainstPersonality >= iPersonalities)
			{
				return false;
			}
		}
		// The end of each participant's time in the game
		std::vector<int> aiEnd(static_cast<size_t>(iParticipants), kGame.iEndTurn);
		for (int i = 0; i < iParticipants; i++)
		{
			SeedParticipant& kRow = kGame.participants[i];
			if (kRow.iTeamLeader >= iParticipants)
				return false;
			int iEnd = kGame.iEndTurn;
			if (!kRow.bAlive && kRow.iLastElimination >= 0)
				iEnd = std::min(iEnd, kRow.iLastElimination);
			// The next participant of its slot: it took the slot over, or the civilization was changed
			for (int j = i + 1; j < iParticipants; j++)
			{
				if (kGame.participants[j].iSlot == kRow.iSlot)
				{
					iEnd = std::min(iEnd, kGame.participants[j].iTurnJoined);
					break;
				}
			}
			aiEnd[i] = std::max(iEnd, kRow.iTurnJoined);
			kRow.iTurns = aiEnd[i] - kRow.iTurnJoined;
			kRow.bCredited = (kGame.iWinner >= 0 && (i == kGame.iWinner ||
					(kRow.iTeamLeader == kGame.iWinner && kRow.bAlive)));
		}
		/*	A person's turns: from each control row HUMAN to the next row of
			that participant, or to its end. The rows are in the order in
			which they were written, and so a participant's rows are in
			the order of their turns: the spans do not overlap, and their
			sum is no more than the participant's turns. */
		std::vector<int> aiOpen(static_cast<size_t>(iParticipants), -1); // the turn of a span HUMAN that is open
		std::vector<int> aiLatest(static_cast<size_t>(iParticipants), 0); // the turn of its latest control row
		for (size_t i = 0; i < kGame.controls.size(); i++)
		{
			SeedControl const& kRow = kGame.controls[i];
			if (kRow.iParticipant < 0 || kRow.iParticipant >= iParticipants ||
				kRow.iTurn < aiLatest[kRow.iParticipant])
			{
				return false;
			}
			aiLatest[kRow.iParticipant] = kRow.iTurn;
			SeedParticipant& kWho = kGame.participants[kRow.iParticipant];
			int const iTurn = std::min(std::max(kRow.iTurn, kWho.iTurnJoined), aiEnd[kRow.iParticipant]);
			if (aiOpen[kRow.iParticipant] >= 0)
				kWho.iPlayerTurns += std::max(0, iTurn - aiOpen[kRow.iParticipant]);
			aiOpen[kRow.iParticipant] = (kRow.bHuman ? iTurn : -1);
			kWho.bLastControlHuman = kRow.bHuman;
		}
		for (int i = 0; i < iParticipants; i++)
		{
			SeedParticipant& kRow = kGame.participants[i];
			if (aiOpen[i] >= 0)
				kRow.iPlayerTurns += std::max(0, aiEnd[i] - aiOpen[i]);
			if (kRow.iPlayerTurns > kRow.iTurns)
				kRow.iPlayerTurns = kRow.iTurns;
			// Whole numbers only: nine tenths and one tenth of its turns
			sqlite3_int64 const iTen = static_cast<sqlite3_int64>(10) * kRow.iPlayerTurns;
			if (kRow.iTurns <= 0)
				kRow.iPlayed = (kRow.bLastControlHuman ? Seed::PLAYED_PLAYER : Seed::PLAYED_AI);
			else if (iTen >= static_cast<sqlite3_int64>(9) * kRow.iTurns)
				kRow.iPlayed = Seed::PLAYED_PLAYER;
			else if (iTen <= kRow.iTurns)
				kRow.iPlayed = Seed::PLAYED_AI;
			else kRow.iPlayed = Seed::PLAYED_MIXED;
		}
		return true;
	}

	/*	The number of an identity in kSums, new if it has none yet. -1 if
		there would be more than a seed may have. */
	int seedIdentity(SeedSums& kSums, std::string const& szLeaderKey,
		std::string const& szPersonalityKey, int iPlayed)
	{
		SeedIdentity kKey;
		kKey.szLeaderKey = szLeaderKey;
		kKey.szPersonalityKey = szPersonalityKey;
		kKey.iPlayed = iPlayed;
		std::map<SeedIdentity, int>::const_iterator const it = kSums.identityNumbers.find(kKey);
		if (it != kSums.identityNumbers.end())
			return it->second;
		if (static_cast<int>(kSums.identities.size()) >= Seed::MAX_LEADERS)
			return -1;
		int const iNumber = static_cast<int>(kSums.identities.size());
		kSums.identityNumbers[kKey] = iNumber;
		kSums.identities.push_back(kKey);
		kSums.leaders.push_back(SeedLeaderSums());
		return iNumber;
	}

	/*	Under whom a participant counts in the row of a war: by the
		personality row that the war's evaluation names (iPersonality), if
		it names one of this participant; else as the participant counts
		everywhere (its newest row). */
	int seedIdentityAtWar(SeedSums& kSums, SeedGame const& kGame, int iParticipant,
		int iPersonality)
	{
		SeedParticipant const& kWho = kGame.participants[iParticipant];
		if (iPersonality < 0 || kGame.personalities[iPersonality].iParticipant != iParticipant)
			return kWho.iIdentity;
		SeedPersonality const& kRow = kGame.personalities[iPersonality];
		std::string const& szLeaderKey = (kRow.szLeaderKey.empty() ? kWho.szLeaderKey :
				kRow.szLeaderKey);
		return seedIdentity(kSums, szLeaderKey, kRow.szPersonalityKey, kWho.iPlayed);
	}

	// The sums of an ordered pair of identities, new if the pair has none yet
	SeedPairSums& seedPair(SeedSums& kSums, int iFirst, int iSecond)
	{
		return kSums.pairs[SeedPairKey(iFirst, iSecond)];
	}

	/*	Whether there are more pairs than a seed can come of: twice its
		rows, since a pair that gets no row of its own (the two only took
		part in the same games) is counted here too. Asked while a game is
		added, so that the pairs of one game cannot take much memory. */
	bool isSeedPairsFull(SeedSums const& kSums)
	{
		return (kSums.pairs.size() > static_cast<size_t>(2 * Seed::MAX_PAIRS));
	}

	// Each ID names a row of the append-only personality history. The
	// last ID below the boundary is the participant at the event, even
	// if both sides changed again during that turn.
	int personalityAtDefeat(SeedGame const& kGame, int iParticipant, int iBefore)
	{
		std::vector<int> const& ids = kGame.participants[iParticipant].aiPersonalityIDs;
		std::vector<int>::const_iterator it = std::lower_bound(ids.begin(), ids.end(), iBefore);
		if (it == ids.begin())
			return -1;
		int const iID = *--it;
		SeedPersonality const& kRow = kGame.personalities[iID];
		if (kRow.szLeaderKey.empty() || kRow.szPersonalityKey.empty())
			return -1;
		return iID;
	}

	// Credit exactly one ordered pair. Only a legacy NULL may use the
	// caller's old identities. Never substitute a later identity for a
	// missing event-time row. False means the seed exceeded its budget.
	bool creditDefeat(SeedSums& kSums, SeedGame const& kGame, int iBefore,
		int iWinnerParticipant, int iLoserParticipant, int iWinner, int iLoser,
		Seed::PairValueTypes eKind)
	{
		if (iBefore >= 0)
		{
			int const iW = personalityAtDefeat(kGame, iWinnerParticipant, iBefore);
			int const iL = personalityAtDefeat(kGame, iLoserParticipant, iBefore);
			if (iW < 0 || iL < 0)
				return true;
			iWinner = seedIdentityAtWar(kSums, kGame, iWinnerParticipant, iW);
			iLoser = seedIdentityAtWar(kSums, kGame, iLoserParticipant, iL);
			if (iWinner < 0 || iLoser < 0)
				return false;
		}
		if (eKind == Seed::PAIR_CONQUESTS)
			kSums.leaders[iWinner].aiValue[Seed::LEADER_CONQUESTS]++;
		SeedPairSums& kPair = seedPair(kSums, iWinner, iLoser);
		kPair.aiValue[eKind]++;
		kPair.bLinked = true;
		return !isSeedPairsFull(kSums);
	}

	/*	Rounds iSum / iCount to the nearest whole number, a half away from
		zero, and limits it to 50 either way: the vote of one game. (No
		negative operand in the division: every compiler divides alike.) */
	int seedVote(sqlite3_int64 iSum, int iCount)
	{
		sqlite3_int64 const iSize = (iSum < 0 ? -iSum : iSum);
		sqlite3_int64 iMean = (2 * iSize + iCount) / (2 * static_cast<sqlite3_int64>(iCount));
		if (iMean > 50)
			iMean = 50;
		return static_cast<int>(iSum < 0 ? -iMean : iMean);
	}

	/*	Adds a game that has passed judgeSeedGame to the sums: to the
		victory rows always, and to the leader rows, the pair rows and the
		endings if it is in the window. False if a limit was reached. */
	bool addSeedGame(SeedSums& kSums, SeedGame& kGame, bool bWindow)
	{
		int const iParticipants = static_cast<int>(kGame.participants.size());
		/*	The work that follows, counted before it is done: for the
			victory rows, each participant with each victory; for a game of
			the window also each pair of participants and each row. */
		kSums.iWork += static_cast<sqlite3_int64>(iParticipants) *
				static_cast<sqlite3_int64>(1 + kGame.victories.size()) +
				static_cast<sqlite3_int64>(kGame.personalities.size());
		if (bWindow)
		{
			kSums.iWork += static_cast<sqlite3_int64>(iParticipants) * iParticipants +
					static_cast<sqlite3_int64>(kGame.wars.size() + kGame.contacts.size() +
					kGame.controls.size() + kGame.eliminations.size());
		}
		if (kSums.iWork > MAX_SEED_WORK)
			return false;
		// Under whom each participant counts
		for (int i = 0; i < iParticipants; i++)
		{
			SeedParticipant& kWho = kGame.participants[i];
			if (kWho.iLastPersonality >= 0)
			{
				SeedPersonality const& kRow = kGame.personalities[kWho.iLastPersonality];
				std::string const& szOwnKey = kWho.szLeaderKey;
				std::string const& szLeaderKey = (kRow.szLeaderKey.empty() ? szOwnKey :
						kRow.szLeaderKey);
				kWho.iIdentity = seedIdentity(kSums, szLeaderKey, kRow.szPersonalityKey,
						kWho.iPlayed);
			}
			else kWho.iIdentity = seedIdentity(kSums, kWho.szLeaderKey, std::string(), kWho.iPlayed);
			if (kWho.iIdentity < 0)
				return false;
		}
		/*	The victory rows: for each leader of a civilization once per
			game, whatever the number of participants that are it. */
		{
			SeedLabelKey const kLabel(kGame.szSeries, kGame.szSeason);
			std::map<SeedLabelKey, int>::const_iterator const itLabel = kSums.labelNumbers.find(kLabel);
			int iLabel = (itLabel != kSums.labelNumbers.end() ? itLabel->second : -1);
			if (iLabel < 0)
			{
				if (static_cast<int>(kSums.labelNumbers.size()) >= Seed::MAX_LABELS)
					return false;
				iLabel = static_cast<int>(kSums.labelNumbers.size());
				kSums.labelNumbers[kLabel] = iLabel;
			}
			bool const bListed = (!kGame.szVictoryKey.empty() && std::find(kGame.victories.begin(),
					kGame.victories.end(), kGame.szVictoryKey) != kGame.victories.end());
			// (identity, civilization) of the game, and whether one of its participants won
			std::map<std::pair<int, std::string>, bool> leadersOfCivs;
			for (int i = 0; i < iParticipants; i++)
			{
				SeedParticipant const& kWho = kGame.participants[i];
				bool& bWon = leadersOfCivs[std::make_pair(kWho.iIdentity, kWho.szCivKey)];
				bWon = (bWon || kWho.bCredited);
			}
			for (std::map<std::pair<int, std::string>, bool>::const_iterator it = leadersOfCivs.begin();
				it != leadersOfCivs.end(); ++it)
			{
				SeedVictoryKey kKey;
				kKey.iIdentity = it->first.first;
				kKey.iLabel = iLabel;
				kKey.szCivKey = it->first.second;
				if (kSums.bWinsOnly)
				{
					if (it->second && !kGame.szVictoryKey.empty())
					{
						kKey.szVictoryKey = kGame.szVictoryKey;
						kSums.victories[kKey].aiValue[bListed ? 2 : 3]++;
						if (!fitSeedVictories(kSums))
							return false;
					}
					continue;
				}
				for (size_t i = 0; i < kGame.victories.size(); i++)
				{
					kKey.szVictoryKey = kGame.victories[i];
					SeedVictorySums& kRow = kSums.victories[kKey];
					kRow.aiValue[0]++;
					if (kGame.bRetired)
						kRow.aiValue[1]++;
					if (it->second && bListed && kGame.victories[i] == kGame.szVictoryKey)
						kRow.aiValue[2]++;
				}
				if (it->second && !bListed && !kGame.szVictoryKey.empty())
				{
					kKey.szVictoryKey = kGame.szVictoryKey;
					kSums.victories[kKey].aiValue[3]++;
				}
				if (!fitSeedVictories(kSums))
					return false;
			}
		}
		if (!bWindow)
			return true;
		kSums.endings[kGame.szEndKey]++;
		// The leader rows
		for (int i = 0; i < iParticipants; i++)
		{
			SeedParticipant const& kWho = kGame.participants[i];
			sqlite3_int64* const piValue = kSums.leaders[kWho.iIdentity].aiValue;
			piValue[Seed::LEADER_APPEARANCES]++;
			if (kWho.bCredited)
				piValue[Seed::LEADER_WINS]++;
			if (kWho.bAlive)
			{
				piValue[Seed::LEADER_SCORE_SUM] += kWho.iScore;
				piValue[Seed::LEADER_SCORE_COUNT]++;
			}
			piValue[Seed::LEADER_TURNS_PLAYER] += kWho.iPlayerTurns;
			piValue[Seed::LEADER_TURNS_AI] += kWho.iTurns - kWho.iPlayerTurns;
		}
		// What is true of two participants, by their numbers, the lower first
		std::set<SeedPairKey> met;
		std::set<SeedPairKey> fought;
		// The pairs of identities that met in this game
		std::set<SeedPairKey> metIdentities;
		/*	The identities of this game, each with the number of its
			participants: any two of them took part together, and one with
			itself if it has two participants. */
		std::map<int, int> present;
		for (int i = 0; i < iParticipants; i++)
			present[kGame.participants[i].iIdentity]++;
		for (size_t i = 0; i < kGame.contacts.size(); i++)
		{
			SeedContact const& kRow = kGame.contacts[i];
			met.insert(SeedPairKey(kRow.iFirst, kRow.iSecond));
			if (kRow.bInheritedWar)
				fought.insert(SeedPairKey(kRow.iFirst, kRow.iSecond));
			int const iFirst = kGame.participants[kRow.iFirst].iIdentity;
			int const iSecond = kGame.participants[kRow.iSecond].iIdentity;
			metIdentities.insert(SeedPairKey(iFirst, iSecond));
			metIdentities.insert(SeedPairKey(iSecond, iFirst));
		}
		for (size_t i = 0; i < kGame.eliminations.size(); i++)
		{
			SeedElimination const& kRow = kGame.eliminations[i];
			int const iWho = kGame.participants[kRow.iParticipant].iIdentity;
			kSums.leaders[iWho].aiValue[Seed::LEADER_ELIMINATIONS]++;
			if (kRow.bConquered && kRow.iTaker >= 0)
			{
				int const iTaker = kGame.participants[kRow.iTaker].iIdentity;
				if (!creditDefeat(kSums, kGame, kRow.iPersonalitiesBefore, kRow.iTaker,
					kRow.iParticipant, iTaker, iWho, Seed::PAIR_CONQUESTS))
				{
					return false;
				}
			}
		}
		/*	The votes of this game: for an ordered pair of identities the
			base utilities of the first one's own declarations against the
			second (their sum and number), and whether a participant of the
			first met one of the second and was never at war with it. */
		std::map<SeedPairKey, std::pair<sqlite3_int64, int> > scored;
		for (size_t i = 0; i < kGame.wars.size(); i++)
		{
			SeedWar const& kRow = kGame.wars[i];
			if (isSeedPairsFull(kSums))
				return false;
			int const iDeclarer = seedIdentityAtWar(kSums, kGame, kRow.iDeclarer,
					kRow.iDeclarerPersonality);
			// (the target too, if it is the side that the evaluation is about)
			int const iTarget = (kRow.iAgainst == kRow.iTarget ? seedIdentityAtWar(kSums, kGame,
					kRow.iTarget, kRow.iAgainstPersonality) :
					kGame.participants[kRow.iTarget].iIdentity);
			if (iDeclarer < 0 || iTarget < 0)
				return false;
			/*	The side that the declarer was weighed against: the target,
				or its master. (Every leader row that this war is about is
				found, or made, before any of them is written to: a new row
				can move the others in memory.) */
			int const iAgainst = (kRow.iAgainst < 0 ? -1 : (kRow.iAgainst == kRow.iTarget ?
					iTarget : seedIdentityAtWar(kSums, kGame, kRow.iAgainst,
					kRow.iAgainstPersonality)));
			if (kRow.iAgainst >= 0 && iAgainst < 0)
				return false;
			fought.insert(SeedPairKey(std::min(kRow.iDeclarer, kRow.iTarget),
					std::max(kRow.iDeclarer, kRow.iTarget)));
			sqlite3_int64* const piDeclarer = kSums.leaders[iDeclarer].aiValue;
			piDeclarer[Seed::LEADER_DECLARED_DIRECT + kRow.iCause]++;
			kSums.leaders[iTarget].aiValue[Seed::LEADER_RECEIVED_DIRECT + kRow.iCause]++;
			{
				SeedPairSums& kPair = seedPair(kSums, iDeclarer, iTarget);
				kPair.aiValue[Seed::PAIR_WARS_DIRECT + kRow.iCause]++;
				kPair.bLinked = true;
			}
			// What the war was worth to its declarer
			for (int j = 0; j < 2; j++)
			{
				if (kRow.abValue[j])
				{
					piDeclarer[Seed::LEADER_DECLARER_UTILITY_SUM + 2 * j] += kRow.aiValue[j];
					piDeclarer[Seed::LEADER_DECLARER_UTILITY_COUNT + 2 * j]++;
				}
			}
			// And to the side that the declarer was weighed against
			if (kRow.iAgainst >= 0)
			{
				fought.insert(SeedPairKey(std::min(kRow.iDeclarer, kRow.iAgainst),
						std::max(kRow.iDeclarer, kRow.iAgainst)));
				sqlite3_int64* const piAgainst = kSums.leaders[iAgainst].aiValue;
				SeedPairSums& kPair = seedPair(kSums, iDeclarer, iAgainst);
				for (int j = 0; j < 2; j++)
				{
					if (kRow.abValue[j])
					{
						kPair.aiValue[Seed::PAIR_DECLARER_UTILITY_SUM + 2 * j] += kRow.aiValue[j];
						kPair.aiValue[Seed::PAIR_DECLARER_UTILITY_COUNT + 2 * j]++;
						kPair.bLinked = true;
					}
					if (kRow.abValue[2 + j])
					{
						piAgainst[Seed::LEADER_TARGET_UTILITY_SUM + 2 * j] += kRow.aiValue[2 + j];
						piAgainst[Seed::LEADER_TARGET_UTILITY_COUNT + 2 * j]++;
						kPair.aiValue[Seed::PAIR_TARGET_UTILITY_SUM + 2 * j] += kRow.aiValue[2 + j];
						kPair.aiValue[Seed::PAIR_TARGET_UTILITY_COUNT + 2 * j]++;
						kPair.bLinked = true;
					}
				}
				// A declaration of its own that the AI weighed: it counts for the vote
				if (kRow.iCause == SEED_CAUSE_DIRECT && kRow.bPlanned && kRow.abValue[1] &&
					kGame.participants[kRow.iDeclarer].iPlayed == Seed::PLAYED_AI)
				{
					std::pair<sqlite3_int64, int>& kVote = scored[SeedPairKey(iDeclarer, iAgainst)];
					kVote.first += kRow.aiValue[1];
					kVote.second++;
				}
			}
			// A war with a loser: lost by one side, won by the other; a capitulation to the winner
			if (kRow.iLoser >= 0)
			{
				bool const bDeclarerLost = (kRow.iLoser == kRow.iDeclarer);
				int const iLoser = (bDeclarerLost ? iDeclarer : (kRow.iLoser == kRow.iTarget ?
						iTarget : kGame.participants[kRow.iLoser].iIdentity));
				int const iWinner = (bDeclarerLost ? iTarget : iDeclarer);
				kSums.leaders[iLoser].aiValue[Seed::LEADER_WARS_LOST]++;
				kSums.leaders[iWinner].aiValue[Seed::LEADER_WARS_WON]++;
				if (kRow.bCapitulation)
				{
					// The actual target may differ from the evaluated master.
					// Finish using all leader pointers before adding identities.
					if (!creditDefeat(kSums, kGame, kRow.iPersonalitiesBefore,
						bDeclarerLost ? kRow.iTarget : kRow.iDeclarer, kRow.iLoser,
						iWinner, iLoser, Seed::PAIR_CAPITULATIONS))
					{
						return false;
					}
				}
			}
		}
		for (std::map<int, int>::const_iterator itFirst = present.begin();
			itFirst != present.end(); ++itFirst)
		{
			for (std::map<int, int>::const_iterator itSecond = present.begin();
				itSecond != present.end(); ++itSecond)
			{
				if (itFirst->first != itSecond->first || itFirst->second >= 2)
				{
					seedPair(kSums, itFirst->first, itSecond->first).aiValue[
							Seed::PAIR_GAMES_TOGETHER]++;
				}
			}
			if (isSeedPairsFull(kSums))
				return false;
		}
		for (std::set<SeedPairKey>::const_iterator it = metIdentities.begin();
			it != metIdentities.end(); ++it)
		{
			SeedPairSums& kPair = seedPair(kSums, it->first, it->second);
			kPair.aiValue[Seed::PAIR_GAMES_MET]++;
			kPair.bLinked = true;
		}
		// Peace after contact: a vote of 0, unless the pair has a scored declaration in this game
		std::set<SeedPairKey> peaceful;
		for (std::set<SeedPairKey>::const_iterator it = met.begin(); it != met.end(); ++it)
		{
			if (fought.find(*it) != fought.end())
				continue;
			SeedParticipant const& kFirst = kGame.participants[it->first];
			SeedParticipant const& kSecond = kGame.participants[it->second];
			if (kFirst.iPlayed == Seed::PLAYED_AI)
				peaceful.insert(SeedPairKey(kFirst.iIdentity, kSecond.iIdentity));
			if (kSecond.iPlayed == Seed::PLAYED_AI)
				peaceful.insert(SeedPairKey(kSecond.iIdentity, kFirst.iIdentity));
		}
		for (std::map<SeedPairKey, std::pair<sqlite3_int64, int> >::const_iterator it = scored.begin();
			it != scored.end(); ++it)
		{
			SeedPairSums& kPair = seedPair(kSums, it->first.first, it->first.second);
			kPair.aiValue[Seed::PAIR_VOTE_SUM] += seedVote(it->second.first, it->second.second);
			kPair.aiValue[Seed::PAIR_VOTE_COUNT]++;
			kPair.bLinked = true;
			peaceful.erase(it->first);
		}
		for (std::set<SeedPairKey>::const_iterator it = peaceful.begin(); it != peaceful.end(); ++it)
		{
			SeedPairSums& kPair = seedPair(kSums, it->first, it->second);
			kPair.aiValue[Seed::PAIR_VOTE_COUNT]++;
			kPair.bLinked = true;
		}
		return !isSeedPairsFull(kSums);
	}

	// A sum as a number of a row; false if an int does not hold it
	bool seedNumber(sqlite3_int64 iSum, int& iValue)
	{
		if (iSum < -0x7fffffff || iSum > 0x7fffffff)
			return false;
		iValue = static_cast<int>(iSum);
		return true;
	}

	/*	The sums as the rows of a seed, in the order of their keys: every
		identity gets its place by its key, and the pairs and victory rows
		name those places. A pair gets a row only if the two met, were at
		war or one took the other's last city, in either order; then both
		orders have a row. False if a sum is beyond what a row holds or
		there are more rows than a seed may have. (SQLSeedData::validate
		judges the rows once more before they are written.) */
	bool stageSeed(SeedSums const& kSums, Seed::Stage& kStage)
	{
		std::vector<int> aiPlace(kSums.identities.size(), -1);
		for (std::map<SeedIdentity, int>::const_iterator it = kSums.identityNumbers.begin();
			it != kSums.identityNumbers.end(); ++it)
		{
			Seed::Leader kRow;
			kRow.szLeaderKey = it->first.szLeaderKey;
			kRow.szPersonalityKey = it->first.szPersonalityKey;
			kRow.iPlayed = it->first.iPlayed;
			for (int i = 0; i < Seed::NUM_LEADER_VALUES; i++)
			{
				if (!seedNumber(kSums.leaders[it->second].aiValue[i], kRow.aiValue[i]))
					return false;
			}
			aiPlace[it->second] = static_cast<int>(kStage.leaders.size());
			kStage.leaders.push_back(kRow);
		}
		std::vector<int> aiLabelPlace(kSums.labelNumbers.size(), -1);
		for (std::map<SeedLabelKey, int>::const_iterator it = kSums.labelNumbers.begin();
			it != kSums.labelNumbers.end(); ++it)
		{
			Seed::Label kRow;
			kRow.szSeries = it->first.first;
			kRow.szSeason = it->first.second;
			aiLabelPlace[it->second] = static_cast<int>(kStage.labels.size());
			kStage.labels.push_back(kRow);
		}
		/*	The pairs by the places of their two rows. A pair that has a
			row has one in the other order as well, with nothing but 0 if
			nothing is known of that order. */
		SeedPairSums const kNothing;
		std::map<SeedPairKey, SeedPairSums const*> pairsByPlace;
		for (std::map<SeedPairKey, SeedPairSums>::const_iterator it = kSums.pairs.begin();
			it != kSums.pairs.end(); ++it)
		{
			if (!it->second.bLinked)
				continue;
			pairsByPlace[SeedPairKey(aiPlace[it->first.first], aiPlace[it->first.second])] =
					&it->second;
			std::map<SeedPairKey, SeedPairSums>::const_iterator const itBack =
					kSums.pairs.find(SeedPairKey(it->first.second, it->first.first));
			if (itBack == kSums.pairs.end() || !itBack->second.bLinked)
			{
				pairsByPlace[SeedPairKey(aiPlace[it->first.second], aiPlace[it->first.first])] =
						(itBack == kSums.pairs.end() ? &kNothing : &itBack->second);
			}
		}
		if (static_cast<int>(pairsByPlace.size()) > Seed::MAX_PAIRS ||
			static_cast<int>(kSums.endings.size()) > Seed::MAX_ENDINGS)
		{
			return false;
		}
		for (std::map<SeedPairKey, SeedPairSums const*>::const_iterator it = pairsByPlace.begin();
			it != pairsByPlace.end(); ++it)
		{
			Seed::Pair kRow;
			kRow.iLeader = it->first.first;
			kRow.iOther = it->first.second;
			for (int i = 0; i < Seed::NUM_PAIR_VALUES; i++)
			{
				if (!seedNumber(it->second->aiValue[i], kRow.aiValue[i]))
					return false;
			}
			kStage.pairs.push_back(kRow);
		}
		std::map<SeedVictoryKey, SeedVictorySums const*> victoriesByPlace;
		for (std::map<SeedVictoryKey, SeedVictorySums>::const_iterator it = kSums.victories.begin();
			it != kSums.victories.end(); ++it)
		{
			SeedVictoryKey kKey = it->first;
			kKey.iIdentity = aiPlace[it->first.iIdentity];
			kKey.iLabel = aiLabelPlace[it->first.iLabel];
			victoriesByPlace[kKey] = &it->second;
		}
		kStage.victories.reserve(victoriesByPlace.size());
		for (std::map<SeedVictoryKey, SeedVictorySums const*>::const_iterator it =
			victoriesByPlace.begin(); it != victoriesByPlace.end(); ++it)
		{
			Seed::Victory kRow;
			kRow.iLeader = it->first.iIdentity;
			kRow.iLabel = it->first.iLabel;
			kRow.szCivKey = it->first.szCivKey;
			kRow.szVictoryKey = it->first.szVictoryKey;
			if (!seedNumber(it->second->aiValue[0], kRow.iGamesEnabled) ||
				!seedNumber(it->second->aiValue[1], kRow.iGamesRetired) ||
				!seedNumber(it->second->aiValue[2], kRow.iWins) ||
				!seedNumber(it->second->aiValue[3], kRow.iWinsUnverified))
			{
				return false;
			}
			kStage.victories.push_back(kRow);
		}
		for (std::map<std::string, sqlite3_int64>::const_iterator it = kSums.endings.begin();
			it != kSums.endings.end(); ++it)
		{
			Seed::Ending kRow;
			kRow.szEndKey = it->first;
			if (!seedNumber(it->second, kRow.iGames))
				return false;
			kStage.endings.push_back(kRow);
		}
		/* The other path to the same projection is the byte limit.
		   Filter in place, preserving key order, labels and identity IDs.
		   No denominator in this representation, even for earlier wins.
		   The normal validator still enforces all limits before publish. */
		if (kSums.bWinsOnly || Seed::rowBytes(kStage) > Seed::MAX_BYTES)
		{
			kStage.bWinsOnly = true;
			size_t iWrite = 0;
			for (size_t i = 0; i < kStage.victories.size(); i++)
			{
				Seed::Victory& kRow = kStage.victories[i];
				if (kRow.iWins == 0 && kRow.iWinsUnverified == 0)
					continue;
				kRow.iGamesEnabled = kRow.iGamesRetired = -1;
				if (iWrite != i)
					kStage.victories[iWrite] = kRow;
				iWrite++;
			}
			kStage.victories.resize(iWrite);
			// The vector now lives for the entire game. Release unused
			// full-detail capacity when the projection is much smaller.
			if (iWrite * 2 < kStage.victories.capacity())
			{
				std::vector<Seed::Victory> kept(kStage.victories);
				kept.swap(kStage.victories);
			}
			if (Seed::rowBytes(kStage) > Seed::MAX_BYTES)
				return false;
		}
		return true;
	}

	// For sqlite3_progress_handler: counts its calls and stops the statement after too many
	int countSeedProgress(void* pCalls)
	{
		int* const piCalls = static_cast<int*>(pCalls);
		(*piCalls)++;
		return (*piCalls > MAX_SEED_PROGRESS_CALLS ? 1 : 0);
	}

	// What a failed step is called: by SQLite's code
	const char* seedFailure(int iError, const char* szOtherwise)
	{
		int const iPrimary = (iError & 0xFF);
		if (iPrimary == SQLITE_BUSY)
			return "file busy";
		if (iPrimary == SQLITE_INTERRUPT) // (the count of steps ran out)
			return "too large";
		return szOtherwise;
	}

	/*	The work of CvDatabaseManager::readSeed on a connection that the
		caller has opened on the file and closes afterwards. NULL if
		kStage has the seed; otherwise why the file gives none, with
		SQLite's code in iError if SQLite was the cause.
		The order matters, as in writeGameToArchive: nothing of the file is
		read as a database before its first bytes have been looked at and
		the connection has been told what it must not do. */
	const char* readSeedFromArchive(sqlite3* pArchive, const char* szJournal,
		Seed::Request const& kRequest, Seed::Stage& kStage, int& iProgressCalls, int& iError)
	{
		iError = SQLITE_OK;
		sqlite3_int64 iAnswer = 0;
		if (sqlite3_exec(pArchive, "PRAGMA temp_store = MEMORY;", NULL, NULL, NULL) != SQLITE_OK ||
			!readInteger(pArchive, "PRAGMA temp_store;", 0, iAnswer) || iAnswer != 2)
		{
			iError = sqlite3_extended_errcode(pArchive);
			return "settings";
		}
		// No value and no row beyond this is loaded, whatever a hand has put into the file
		sqlite3_limit(pArchive, SQLITE_LIMIT_LENGTH, MAX_SEED_LENGTH);
		if (sqlite3_limit(pArchive, SQLITE_LIMIT_LENGTH, -1) != MAX_SEED_LENGTH)
			return "settings";
		sqlite3_int64 iFileBytes = 0;
		unsigned char aHeader[ARCHIVE_HEADER_BYTES];
		const char* szRefused = lookAtArchiveFile(pArchive, iFileBytes, aHeader, iError);
		if (szRefused == NULL && iFileBytes > 0 && judgeArchiveHeader(iFileBytes, aHeader) != NULL &&
			isFileThere(szJournal) && sqlite3_db_readonly(pArchive, "main") == 0)
		{
			/*	Not a database by its first bytes, but a journal lies beside
				it: what a first write that died leaves. SQLite puts the
				file right at its first read, if the connection may write. */
			sqlite3_exec(pArchive, "SELECT count(*) FROM main.sqlite_schema;", NULL, NULL, NULL);
			int const iRead = sqlite3_extended_errcode(pArchive);
			if ((iRead & 0xFF) == SQLITE_BUSY)
			{
				iError = iRead;
				return "file busy";
			}
			szRefused = lookAtArchiveFile(pArchive, iFileBytes, aHeader, iError);
		}
		if (szRefused != NULL)
			return szRefused;
		// A file of 0 bytes is an archive that has no game yet
		if (iFileBytes == 0)
			return NULL;
		szRefused = judgeArchiveHeader(iFileBytes, aHeader);
		if (szRefused != NULL)
			return szRefused;
		/*	A trigger or a view that somebody has put into the file must not
			run in the game, nothing that the file's schema says is trusted,
			and no statement of this connection writes. */
		int iTriggers = -1;
		int iViews = -1;
		if (sqlite3_db_config(pArchive, SQLITE_DBCONFIG_ENABLE_TRIGGER, 0, &iTriggers) != SQLITE_OK ||
			sqlite3_db_config(pArchive, SQLITE_DBCONFIG_ENABLE_VIEW, 0, &iViews) != SQLITE_OK ||
			iTriggers != 0 || iViews != 0 ||
			sqlite3_exec(pArchive, "PRAGMA trusted_schema = OFF; PRAGMA query_only = ON;",
			NULL, NULL, NULL) != SQLITE_OK ||
			!readInteger(pArchive, "PRAGMA trusted_schema;", 0, iAnswer) || iAnswer != 0 ||
			!readInteger(pArchive, "PRAGMA query_only;", 0, iAnswer) || iAnswer != 1)
		{
			iError = sqlite3_extended_errcode(pArchive);
			return "settings";
		}
		// (the count is the caller's, who takes the handler off again: it has to outlast this function)
		iProgressCalls = 0;
		sqlite3_progress_handler(pArchive, SEED_PROGRESS_STEPS, countSeedProgress, &iProgressCalls);
		/*	One transaction for everything that follows: what another
			program commits meanwhile is not seen, so the games, their
			hashes and their rows are of one moment. (The first read takes
			the lock; a file that needs a journal put right and may not be
			written fails here.) */
		if (sqlite3_exec(pArchive, "BEGIN;", NULL, NULL, NULL) != SQLITE_OK)
		{
			iError = sqlite3_extended_errcode(pArchive);
			return seedFailure(iError, "no lock");
		}
		char szWhich[64];
		ArchiveIdentity const eIdentity = identifyArchive(pArchive, szWhich, iError);
		if (eIdentity == ARCHIVE_IS_UNREADABLE)
			return seedFailure(iError, "unreadable");
		if (eIdentity != ARCHIVE_IS_OURS)
			return "not ours";
		/*	The games that can count, the newest first, and how many of
			them the file has in all */
		std::vector<int> candidates;
		sqlite3_int64 iCompatible = 0;
		for (int iPass = 0; iPass < 2; iPass++)
		{
			sqlite3_stmt* pStatement = NULL;
			int iResult = sqlite3_prepare_v2(pArchive, iPass == 0 ?
					ArchiveDatabaseSchema::szSeedCandidates :
					ArchiveDatabaseSchema::szSeedCount, -1, &pStatement, NULL);
			if (iResult == SQLITE_OK)
				iResult = sqlite3_bind_int(pStatement, 1, kRequest.iModID);
			if (iResult == SQLITE_OK)
			{
				iResult = sqlite3_bind_text(pStatement, 2, kRequest.szRulesetKey.c_str(), -1,
						SQLITE_TRANSIENT);
			}
			if (iResult == SQLITE_OK)
			{
				iResult = sqlite3_bind_text(pStatement, 3, kRequest.szGameID.c_str(), -1,
						SQLITE_TRANSIENT);
			}
			if (iResult == SQLITE_OK && iPass == 0)
				iResult = sqlite3_bind_int(pStatement, 4, MAX_SEED_CANDIDATES);
			while (iResult == SQLITE_OK && (iResult = sqlite3_step(pStatement)) == SQLITE_ROW)
			{
				if (iPass == 0)
				{
					int iArchiveID = 0;
					if (seedInt(pStatement, 0, iArchiveID) && iArchiveID > 0)
						candidates.push_back(iArchiveID);
				}
				else iCompatible = sqlite3_column_int64(pStatement, 0);
				iResult = SQLITE_OK;
			}
			sqlite3_finalize(pStatement);
			if (iResult != SQLITE_DONE)
			{
				iError = sqlite3_extended_errcode(pArchive);
				return seedFailure(iError, "unreadable");
			}
		}
		Seed::Counts& kCounts = kStage.kCounts;
		// (a game whose key is not a positive number that an int holds is among these too)
		iCompatible -= static_cast<sqlite3_int64>(candidates.size());
		kCounts.iGamesBeyond = static_cast<int>(std::min<sqlite3_int64>(0x7fffffff,
				std::max<sqlite3_int64>(0, iCompatible)));
		SeedSums kSums;
		for (size_t i = 0; i < candidates.size(); i++)
		{
			int const iArchiveID = candidates[i];
			kCounts.iGamesSeen++;
			SeedGame kGame;
			SeedStep eStep = readSeedGameRow(pArchive, iArchiveID, kGame, iError);
			if (eStep == SEED_STEP_FAILED)
				return seedFailure(iError, "unreadable");
			if (eStep == SEED_STEP_DONE && kRequest.iMinTurns > 0 &&
				kGame.iEndTurn - kGame.iStartTurn <= kRequest.iMinTurns)
			{
				kCounts.iGamesShort++;
				continue;
			}
			if (eStep == SEED_STEP_DONE)
			{
				sqlite3_int64 iOld = 0;
				if (!readInteger(pArchive, ArchiveDatabaseSchema::szSeedOld, iArchiveID, iOld))
				{
					int const iOldError = sqlite3_extended_errcode(pArchive);
					// (without a code from SQLite, the answer is no integer)
					if (iOldError != SQLITE_OK && iOldError != SQLITE_ROW &&
						iOldError != SQLITE_DONE)
					{
						iError = iOldError;
						return seedFailure(iError, "unreadable");
					}
					eStep = SEED_STEP_CHANGED;
				}
				else if (iOld != 0)
				{
					kCounts.iGamesOld++;
					continue;
				}
			}
			if (eStep == SEED_STEP_DONE)
			{
				const char* szFailure = NULL;
				if (!isStoredRecordIntact(pArchive, iArchiveID, szFailure, &kGame.iHashVersion))
				{
					/*	The record is not as it was archived, or it could not
						be read. The second is the file's failure, and the end
						of the seed, only if SQLite says so with a code that is
						not about this game's values. */
					int const iHashError = sqlite3_extended_errcode(pArchive);
					int const iPrimary = (iHashError & 0xFF);
					if (iPrimary == SQLITE_BUSY || iPrimary == SQLITE_LOCKED ||
						iPrimary == SQLITE_INTERRUPT || iPrimary == SQLITE_NOMEM ||
						iPrimary == SQLITE_IOERR || iPrimary == SQLITE_CORRUPT ||
						iPrimary == SQLITE_NOTADB || iPrimary == SQLITE_FULL ||
						iPrimary == SQLITE_CANTOPEN || iPrimary == SQLITE_PROTOCOL)
					{
						iError = iHashError;
						return seedFailure(iError, "unreadable");
					}
					eStep = SEED_STEP_CHANGED;
				}
			}
			if (eStep == SEED_STEP_DONE)
			{
				eStep = readSeedGame(pArchive, iArchiveID, kGame, iError);
				if (eStep == SEED_STEP_FAILED)
					return seedFailure(iError, "unreadable");
			}
			if (eStep == SEED_STEP_DONE && !judgeSeedGame(kGame))
				eStep = SEED_STEP_CHANGED;
			if (eStep != SEED_STEP_DONE)
			{
				kCounts.iGamesChanged++;
				continue;
			}
			// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
			/*	Whether the game has the labels that the window is of (an
				empty text is "no label", here and there) */
			bool const bInScope = (kCounts.iScope == Seed::SCOPE_ALL ||
					(kGame.szSeries == kRequest.szSeries &&
					(kCounts.iScope == Seed::SCOPE_SERIES || kGame.szSeason == kRequest.szSeason)));
			bool const bWindow = (bInScope &&
					(kRequest.iGames < 0 || kCounts.iGamesUsed < kRequest.iGames));
			// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
			if (!addSeedGame(kSums, kGame, bWindow))
				return "too large";
			kCounts.iGamesInHistory++;
			if (bWindow)
				kCounts.iGamesUsed++;
			if (!bInScope) // XANA: 12-23-2026 (Claude)
				kCounts.iGamesOutside++;
		}
		if (!stageSeed(kSums, kStage))
			return "too large";
		return NULL;
	}
}

/*	Sums the seed of a new game out of the archive file: see the comment
	above the reader's functions for the rules, and CvDatabaseManager.h for
	what comes back. A connection of its own, which lives for the length
	of this call, opens the file: for writing too if kRequest allows it,
	so that SQLite can put right what a write that died has left, and for
	reading only otherwise. Neither creates the file, and no folder is
	made. Nothing is written to the file's tables, and nothing on the
	game's connection: the caller hands the rows to SQLSeedData::publish.
	iBusyMilliseconds of kRequest: how long a step waits for another program
	that holds the file. The game's thread waits that long. */
CvDatabaseManager::SeedRead CvDatabaseManager::readSeed(Seed::Request const& kRequest,
	Seed::Stage& kStage, const char*& szReason)
{
	szReason = NULL;
	kStage = Seed::Stage();
	kStage.kCounts.iGamesAsked = kRequest.iGames;
	kStage.kCounts.iMinTurns = kRequest.iMinTurns;
	// XANA: 12-23-2026 (Claude) (a number that is no scope counts as the narrowest)
	kStage.kCounts.iScope = ((kRequest.iScope == Seed::SCOPE_SERIES ||
			kRequest.iScope == Seed::SCOPE_ALL) ? kRequest.iScope : Seed::SCOPE_SEASON);
	int iError = SQLITE_OK;
	SeedRead eRead = SEED_REFUSED;
	CvString szFailure;
	CvString const szPath = getLocationForFile(szFailure, false);
	if (GetCurrentThreadId() != m_uiOwnerThread)
		szReason = "wrong thread";
	else if (szPath.empty())
		szReason = "no path";
	else if (!isFileThere(szPath.GetCString()))
		eRead = SEED_NO_FILE;
	else
	{
		sqlite3* pArchive = NULL;
		int const iOpened = sqlite3_open_v2(szPath.GetCString(), &pArchive,
				kRequest.bWritable ? SQLITE_OPEN_READWRITE : SQLITE_OPEN_READONLY, NULL);
		if (iOpened != SQLITE_OK)
		{
			iError = (pArchive != NULL ? sqlite3_extended_errcode(pArchive) : iOpened);
			szReason = "open failed";
		}
		else
		{
			sqlite3_busy_timeout(pArchive, kRequest.iBusyMilliseconds);
			std::string szJournal(szPath.GetCString());
			szJournal += "-journal";
			int iProgressCalls = 0; // (SQLite's steps, by the thousand: see countSeedProgress)
			szReason = readSeedFromArchive(pArchive, szJournal.c_str(), kRequest, kStage,
					iProgressCalls, iError);
			if (szReason == NULL)
				eRead = SEED_READ;
			// Whatever is open is let go; nothing was written
			if (sqlite3_get_autocommit(pArchive) == 0)
				sqlite3_exec(pArchive, "ROLLBACK;", NULL, NULL, NULL);
			sqlite3_progress_handler(pArchive, 0, NULL, NULL);
		}
		// (sqlite3_open_v2 can return a handle even on failure)
		if (pArchive != NULL && sqlite3_close(pArchive) != SQLITE_OK)
			FErrorMsg("The connection of the seed's reader did not close");
	}
	if (eRead != SEED_READ)
	{
		// Never a part of a seed
		Seed::Counts const kAsked = kStage.kCounts;
		kStage = Seed::Stage();
		kStage.kCounts.iGamesAsked = kAsked.iGamesAsked;
		kStage.kCounts.iMinTurns = kAsked.iMinTurns;
		kStage.kCounts.iScope = kAsked.iScope; // XANA: 12-23-2026 (Claude)
	}
	noteError(eRead == SEED_REFUSED ? iError : SQLITE_OK);
	return eRead;
}
// XANA: 12-23-2026 The reader of the seed (Claude)

// XANA: 12-23-2026 The debug copy of the game's database (Claude)
/*	The debug copy: the game's database as a file that a database browser
	can open while the game runs. CvGame::exportDebugCopy asks for it when
	a game has been set up, when a savegame has been read and when the
	game's ending has been recorded, and only if the XML says so
	(SQL_DEBUG_EXPORT). Nothing in the DLL reads the file. */
namespace
{
	// The file's name; it lies in the archive file's folder
	const char* const DEBUG_FILE_NAME = "CvGameDebug.sqlite";
	/*	What marks a file as a debug copy, in its header (application_id,
		"CvGD"): the game's own image has 0 there, and the archive file has
		its own number. A file without this mark is not replaced. */
	const int DEBUG_APPLICATION_ID = 0x43764744;

	/*	One prepared INSERT per table on the private copy. Keep the first
		error, including errors while binding. Every row must supply every
		parameter, so no previous binding can leak into the next row. */
	class DebugSeedWriter
	{
	public:
		explicit DebugSeedWriter(sqlite3* pCopy) :
			m_pCopy(pCopy), m_pStmt(NULL), m_iNext(1), m_iResult(SQLITE_OK) {}
		~DebugSeedWriter() { finish(); }
		bool good() const { return m_iResult == SQLITE_OK; }
		void prepare(const char* szSQL)
		{
			if (finish() == SQLITE_OK)
				m_iResult = sqlite3_prepare_v2(m_pCopy, szSQL, -1, &m_pStmt, NULL);
		}
		void number(int iValue)
		{
			if (good())
				m_iResult = sqlite3_bind_int(m_pStmt, m_iNext++, iValue);
		}
		void text(const char* szValue)
		{
			if (good())
				m_iResult = sqlite3_bind_text(m_pStmt, m_iNext++, szValue, -1, SQLITE_TRANSIENT);
		}
		void insert()
		{
			if (!good())
				return;
			if (m_iNext != sqlite3_bind_parameter_count(m_pStmt) + 1)
				m_iResult = SQLITE_RANGE;
			else
			{
				m_iResult = sqlite3_step(m_pStmt);
				if (m_iResult == SQLITE_DONE)
					m_iResult = sqlite3_reset(m_pStmt);
			}
			m_iNext = 1;
		}
		int finish()
		{
			int const iResult = sqlite3_finalize(m_pStmt);
			m_pStmt = NULL;
			if (good())
				m_iResult = iResult;
			return m_iResult;
		}
	private:
		sqlite3* m_pCopy;
		sqlite3_stmt* m_pStmt;
		int m_iNext;
		int m_iResult;
		DebugSeedWriter(DebugSeedWriter const&);
		DebugSeedWriter& operator=(DebugSeedWriter const&);
	};

	// The game has already validated the frozen rows. Preserve their IDs,
	// optional keys and the full set of counters, even on a status-only seed.
	int insertDebugHistory(sqlite3* pCopy, Seed::Stage const& kHistory, const char* szState)
	{
		static const char* const aszScope[] = { "SEASON", "SERIES", "ALL" };
		static const char* const aszPlayed[] = { "AI", "PLAYER", "MIXED" };
		Seed::Counts const& c = kHistory.kCounts;
		if (c.iScope < 0 || c.iScope >= Seed::NUM_SCOPE_TYPES)
			return SQLITE_RANGE;
		DebugSeedWriter w(pCopy);
		w.prepare("INSERT INTO main.SeedInfo (iSingleton, szStateKey, iSeedVersion, "
				"iGamesAsked, iMinTurns, iGamesSeen, iGamesInHistory, iGamesUsed, "
				"iGamesChanged, iGamesShort, iGamesOld, iGamesBeyond, szScopeKey, "
				"iGamesOutside) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);");
		w.text(szState);
		w.number(kHistory.bWinsOnly ? SQL_SEED_WINS_VERSION : SQL_SEED_VERSION);
		w.number(c.iGamesAsked);
		w.number(c.iMinTurns);
		w.number(c.iGamesSeen);
		w.number(c.iGamesInHistory);
		w.number(c.iGamesUsed);
		w.number(c.iGamesChanged);
		w.number(c.iGamesShort);
		w.number(c.iGamesOld);
		w.number(c.iGamesBeyond);
		w.text(aszScope[c.iScope]);
		w.number(c.iGamesOutside);
		w.insert();
		w.prepare("INSERT INTO main.SeedLabel VALUES (?, NULLIF(?, ''), NULLIF(?, ''));");
		for (size_t i = 0; w.good() && i < kHistory.labels.size(); i++)
		{
			w.number(static_cast<int>(i));
			w.text(kHistory.labels[i].szSeries.c_str());
			w.text(kHistory.labels[i].szSeason.c_str());
			w.insert();
		}
		// The value enums in CvSeedData.h follow the schema's column order.
		w.prepare("INSERT INTO main.SeedLeader VALUES (?, ?, NULLIF(?, ''), ?, "
				"?,?,?,?,?,?,?,?, ?,?,?,?,?,?,?,?, ?,?,?,?,?,?,?,?);");
		for (size_t i = 0; w.good() && i < kHistory.leaders.size(); i++)
		{
			Seed::Leader const& r = kHistory.leaders[i];
			if (r.iPlayed < 0 || r.iPlayed >= Seed::NUM_PLAYED_TYPES)
				return SQLITE_RANGE;
			w.number(static_cast<int>(i));
			w.text(r.szLeaderKey.c_str());
			w.text(r.szPersonalityKey.c_str());
			w.text(aszPlayed[r.iPlayed]);
			for (int j = 0; j < Seed::NUM_LEADER_VALUES; j++)
				w.number(r.aiValue[j]);
			w.insert();
		}
		w.prepare("INSERT INTO main.SeedPair VALUES (?, ?, ?,?,?,?,?,?,?,?, ?,?,?,?,?,?,?,?, ?);");
		for (size_t i = 0; w.good() && i < kHistory.pairs.size(); i++)
		{
			Seed::Pair const& r = kHistory.pairs[i];
			w.number(r.iLeader);
			w.number(r.iOther);
			for (int j = 0; j < Seed::NUM_PAIR_VALUES; j++)
				w.number(r.aiValue[j]);
			w.insert();
		}
		w.prepare("INSERT INTO main.SeedVictory VALUES (?, ?, ?, ?, ?, ?, ?, ?);");
		for (size_t i = 0; w.good() && i < kHistory.victories.size(); i++)
		{
			Seed::Victory const& r = kHistory.victories[i];
			w.number(r.iLeader);
			w.number(r.iLabel);
			w.text(r.szCivKey.c_str());
			w.text(r.szVictoryKey.c_str());
			w.number(r.iGamesEnabled);
			w.number(r.iGamesRetired);
			w.number(r.iWins);
			w.number(r.iWinsUnverified);
			w.insert();
		}
		w.prepare("INSERT INTO main.SeedEnding VALUES (?, ?);");
		for (size_t i = 0; w.good() && i < kHistory.endings.size(); i++)
		{
			w.text(kHistory.endings[i].szEndKey.c_str());
			w.number(kHistory.endings[i].iGames);
			w.insert();
		}
		return w.finish();
	}

	// Complete the copy before opening the destination. A failed insert
	// leaves an earlier debug file untouched and never affects the game.
	int addDebugHistory(sqlite3* pCopy, Seed::Stage const& kHistory, const char* szState)
	{
		int iResult = sqlite3_exec(pCopy, "PRAGMA trusted_schema = OFF; "
				"PRAGMA foreign_keys = ON; BEGIN;", NULL, NULL, NULL);
		if (iResult == SQLITE_OK)
			iResult = insertDebugHistory(pCopy, kHistory, szState);
		if (iResult == SQLITE_OK)
			iResult = sqlite3_exec(pCopy, "COMMIT;", NULL, NULL, NULL);
		if (iResult != SQLITE_OK && !sqlite3_get_autocommit(pCopy))
			sqlite3_exec(pCopy, "ROLLBACK;", NULL, NULL, NULL);
		return iResult;
	}

	/*	Replaces the database of the file that pFile has opened by the one
		that pCopy holds in memory (a copy of the game's image, which this
		function marks). NULL, or why the file was not written; SQLite's
		code is then in iError, if SQLite was the cause.
		As for the archive file, the file's first bytes are looked at
		before SQLite reads it as a database, and no statement runs on it:
		SQLite's backup copies the pages, in one transaction of the file. A
		program that has the file open sees the copy before or the new one,
		never a part. */
	const char* copyImageToFile(sqlite3* pCopy, sqlite3* pFile, int& iError)
	{
		iError = SQLITE_OK;
		char szMark[64];
		sprintf(szMark, "PRAGMA main.application_id = %d;", DEBUG_APPLICATION_ID);
		if (sqlite3_exec(pCopy, szMark, NULL, NULL, NULL) != SQLITE_OK)
		{
			iError = sqlite3_extended_errcode(pCopy);
			return "no copy";
		}
		sqlite3_int64 iFileBytes = 0;
		unsigned char aHeader[ARCHIVE_HEADER_BYTES];
		const char* szRefused = lookAtArchiveFile(pFile, iFileBytes, aHeader, iError);
		if (szRefused != NULL)
			return szRefused;
		// A file of 0 bytes is a new one; any other has to be an earlier copy
		if (iFileBytes > 0)
		{
			szRefused = judgeArchiveHeader(iFileBytes, aHeader);
			if (szRefused != NULL)
				return szRefused;
			if (bigEndian(aHeader + 68, 4) != static_cast<unsigned int>(DEBUG_APPLICATION_ID))
				return "not ours";
		}
		sqlite3_backup* const pBackup = sqlite3_backup_init(pFile, "main", pCopy, "main");
		if (pBackup == NULL)
		{
			iError = sqlite3_extended_errcode(pFile);
			return busyOr(iError, "write failed");
		}
		// Every page in one step; the file's lock is waited for as long as the busy timeout says
		int const iStep = sqlite3_backup_step(pBackup, -1);
		int const iFinish = sqlite3_backup_finish(pBackup);
		if (iStep != SQLITE_DONE || iFinish != SQLITE_OK)
		{
			iError = (iStep != SQLITE_DONE ? iStep : iFinish);
			return (((iError & 0xFF) == SQLITE_BUSY || (iError & 0xFF) == SQLITE_LOCKED) ?
					"file busy" : "write failed");
		}
		return NULL;
	}
}

/*	See CvDatabaseManager.h. The game's connection is asked for a copy of
	its image and for nothing else: its records, its command counter and
	its digest stay as they are. The copy is opened as a database in memory
	by a second connection, which SQLite's backup reads, and a third one
	writes the file. Both live for the length of this call.
	The folder is made if it is not there (the player has asked for the
	file). Without a database there is nothing to copy, and no line. */
bool CvDatabaseManager::exportDebugCopy(int iBusyMilliseconds,
		Seed::Stage const* pHistory, const char* szState)
{
	if (!isValid())
		return false;
	const char* szReason = NULL;
	int iError = SQLITE_OK;
	CvString szFailure; // (of the path: which step failed)
	if (GetCurrentThreadId() != m_uiOwnerThread)
		szReason = "wrong thread";
	// (inside a transaction the image is not whole)
	else if (sqlite3_txn_state(m_sqlite->m_database, "main") != SQLITE_TXN_NONE)
		szReason = "in transaction";
	else
	{
		CvString const szPath = getLocationForFile(szFailure, true);
		if (szPath.empty())
			szReason = "no path";
		else
		{
			// The archive file's folder, and this file's own name
			std::string szFile(szPath.GetCString());
			size_t const iSeparator = szFile.find_last_of("\\/");
			szFile.erase(iSeparator == std::string::npos ? 0 : iSeparator + 1);
			szFile += DEBUG_FILE_NAME;
			sqlite3* pCopy = NULL;
			sqlite3* pFile = NULL;
			sqlite3_int64 iBytes = 0;
			unsigned char* pImage = NULL;
			/*	The second connection first: the copy of the image is
				memory of SQLite's own, and belongs to that connection from
				the call that takes it, also if the call fails. Nothing here
				releases it. */
			if (sqlite3_open_v2(":memory:", &pCopy, SQLITE_OPEN_READWRITE |
				SQLITE_OPEN_CREATE, NULL) != SQLITE_OK)
			{
				szReason = "no memory";
			}
			else if ((pImage = sqlite3_serialize(m_sqlite->m_database, "main", &iBytes, 0)) == NULL)
				szReason = "no image";
			else if (sqlite3_deserialize(pCopy, "main", pImage, iBytes, iBytes,
				SQLITE_DESERIALIZE_FREEONCLOSE | SQLITE_DESERIALIZE_RESIZEABLE) != SQLITE_OK)
			{
				iError = sqlite3_extended_errcode(pCopy);
				szReason = "no copy";
			}
			else if (pHistory != NULL && szState != NULL && szState[0] != '\0' &&
				(iError = addDebugHistory(pCopy, *pHistory, szState)) != SQLITE_OK)
			{
				szReason = "history copy failed";
			}
			else
			{
				int const iOpened = sqlite3_open_v2(szFile.c_str(), &pFile,
						SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, NULL);
				if (iOpened != SQLITE_OK)
				{
					iError = (pFile != NULL ? sqlite3_extended_errcode(pFile) : iOpened);
					szReason = "open failed";
				}
				else
				{
					sqlite3_busy_timeout(pFile, iBusyMilliseconds);
					szReason = copyImageToFile(pCopy, pFile, iError);
				}
			}
			// (sqlite3_open_v2 can return a handle even on failure)
			if (pFile != NULL && sqlite3_close(pFile) != SQLITE_OK)
				FErrorMsg("The connection of the debug copy's file did not close");
			if (pCopy != NULL && sqlite3_close(pCopy) != SQLITE_OK)
				FErrorMsg("The connection of the debug copy's image did not close");
		}
	}
	noteError(iError);
	if (szReason == NULL)
	{
		logState("debug copy written", STATUS_LOG_ONLY);
		return true;
	}
	// (which step of the path failed: numbers only, as in the archive's line)
	char szEvent[160];
	if (!szFailure.empty())
		sprintf(szEvent, "debug copy NOT written: %.20s (%.60s)", szReason, szFailure.GetCString());
	else sprintf(szEvent, "debug copy NOT written: %.20s", szReason);
	logState(szEvent, STATUS_PROBLEM);
	return false;
}
// XANA: 12-23-2026 The debug copy of the game's database (Claude)

// XANA: 12-23-2026 The archive's time stamp without floating point (Claude)
/*	The moment that a FILETIME names, as text: see formatMomentUTC. (A member
	so that a test can ask.) */
void CvDatabaseManager::formatUTC(unsigned long uiHigh, unsigned long uiLow, char* szOut)
{
	formatMomentUTC(uiHigh, uiLow, szOut);
}
// XANA: 12-23-2026 The archive's time stamp without floating point (Claude)
// XANA: 12-21-2026 The archive file (Claude)

// XANA: 12-16-2026 UTF-8 database connection (Claude)
/*	SQLite takes the name of the database file as UTF-8. Windows takes and
	returns paths as UTF-16; its narrow functions use the ANSI code page, which
	agrees with UTF-8 only for ASCII. getLocationForFile therefore puts the path
	together as UTF-16 and converts it once, at the end. SQLite converts it back
	with the reverse call before it opens the file.
	Empty if the conversion fails. */
static CvString toUTF8(CvWString const& szWide)
{
	CvString szUTF8;
	int iSize = WideCharToMultiByte(CP_UTF8, 0, szWide.c_str(), -1, NULL, 0, NULL, NULL);
	if (iSize > 1) // includes the terminating NUL
	{
		std::vector<char> aBuffer(static_cast<size_t>(iSize));
		if (WideCharToMultiByte(CP_UTF8, 0, szWide.c_str(), -1, &aBuffer[0], iSize, NULL, NULL) == iSize)
			szUTF8 = &aBuffer[0];
	}
	return szUTF8;
}
// XANA: 12-16-2026 UTF-8 database connection (Claude)

// XANA: 12-21-2026 The archive file (Claude)
/*	The archive file with its path, as UTF-8:
	<Documents>\My Games\CvGameArchive\CvGameArchive.sqlite
	The folder is a fixed one, shared by every mod that carries this code:
	neither the name of the mod's folder nor the game's name is part of it.
	bMakeFolder: "My Games" and "CvGameArchive" in it are made if they do not
	exist. Windows has just named the Documents folder, so nothing above
	"My Games" is asked for or made. Without bMakeFolder no folder is asked
	for, and the path is returned whether or not its folders exist.
	Empty if there is no path that can be used. szFailure then says which step
	failed and what Windows answered:
	"shell32, error 126", "kernel32, error 127": the library, or the function
		in it, could not be loaded (GetLastError)
	"Documents, error 0x80004005": the HRESULT of SHGetFolderPathW
	"path too long, 252 characters": with "-journal" behind it, the path
		would not stay below MAX_PATH
	"UTF-8, error 1113": the conversion (GetLastError)
	"folder 1, error 5", "folder 2, error 5": CreateDirectoryW for "My Games"
		and for "CvGameArchive" (GetLastError)
	szFailure is printable ASCII and holds no part of the path: the path has
	the name of the Windows profile in it and must not reach a log. It is
	empty after a success.
	The length and the conversion are tested before the first folder is made,
	so that nothing is made for a path that cannot be used. */
CvString CvDatabaseManager::getLocationForFile(CvString& szFailure, bool bMakeFolder)
{
	szFailure.clear();
	char szStep[64]; // the step that has failed, for szFailure; empty while none has
	szStep[0] = '\0';
	CvWString szDocuments; // XANA: 12-16-2026 UTF-16 until the return (Claude)
	{
		typedef HRESULT (__stdcall *FN_SHGetFolderPathW)(HWND, int, HANDLE, DWORD, wchar_t*);
		HMODULE hShell = LoadLibraryA("shell32.dll");
		if (!hShell) // If we can't load "shell32.lib" Windows library dynamically, fail early to avoid loading sqlite3 data from an invalid location.
		{
			sprintf(szStep, "shell32, error %lu", GetLastError());
			szFailure = szStep;
			return CvString();
		}
		FN_SHGetFolderPathW pGetOSFilePath = reinterpret_cast<FN_SHGetFolderPathW>(GetProcAddress(hShell, "SHGetFolderPathW"));
		if (pGetOSFilePath)
		{
			wchar_t szPath[MAX_PATH];
			szPath[0] = 0;
			// CSIDL_PERSONAL refers to the "My Documents" folder.
			// SHGFP_TYPE_CURRENT ensures we get the current path even if redirected (e.g., OneDrive).
			HRESULT const hResult = pGetOSFilePath(NULL, /* CSIDL_PERSONAL: 0x0005 */ 0x0005, NULL, /* SHGFP_TYPE_CURRENT: 0 */ 0, szPath);
			// (What the buffer holds after a call that has failed is not a path to use)
			if (SUCCEEDED(hResult) && szPath[0])
				szDocuments.assign(szPath);
			else sprintf(szStep, "Documents, error 0x%08lX", static_cast<unsigned long>(hResult) & 0xFFFFFFFFUL);
		}
		else sprintf(szStep, "shell32, error %lu", GetLastError());
		FreeLibrary(hShell);
	}
	if (szDocuments.empty())
	{
		szFailure = szStep;
		return CvString();
	}
	// (A Documents folder that is the root of a drive ends with its separator)
	if (szDocuments.find_last_of(L"\\/") == szDocuments.length() - 1)
		szDocuments.erase(szDocuments.length() - 1);
	CvWString const szGames(szDocuments + L"\\My Games"); // XANA (note): We'll put the game database inside the usual My Games folder to keep it nominally safe from modification or deletion
	CvWString const szFolder(szGames + L"\\CvGameArchive");
	CvWString const szFile(szFolder + L"\\CvGameArchive.sqlite"); // XANA (note): If the file somehow gets removed, that's fine for Civ4, it won't affect actual gameplay much since the game doesn't depend on SQL to function
	/*	Windows takes a path of fewer than MAX_PATH characters (UTF-16 units),
		and SQLite puts "-journal", 8 more, behind the file's name while it
		writes. */
	if (szFile.length() + 8 >= static_cast<size_t>(MAX_PATH))
	{
		sprintf(szStep, "path too long, %lu characters", static_cast<unsigned long>(szFile.length()));
		szFailure = szStep;
		return CvString();
	}
	CvString const szUTF8(toUTF8(szFile)); // XANA: 12-16-2026 UTF-8 database connection (Claude)
	if (szUTF8.empty())
	{
		sprintf(szStep, "UTF-8, error %lu", GetLastError());
		szFailure = szStep;
		return CvString();
	}
	if (bMakeFolder)
	{
		typedef BOOL (WINAPI *PFN_CreateDirectoryW)(LPCWSTR, LPSECURITY_ATTRIBUTES);
		HMODULE hKernel = LoadLibraryA("kernel32.dll");
		if (!hKernel) // If we can't load "kernel32.lib" Windows library dynamically, fail early to avoid loading sqlite3 data from an invalid location.
		{
			sprintf(szStep, "kernel32, error %lu", GetLastError());
			szFailure = szStep;
			return CvString();
		}
		PFN_CreateDirectoryW pCreateOSDir = reinterpret_cast<PFN_CreateDirectoryW>(GetProcAddress(hKernel, "CreateDirectoryW"));
		if (pCreateOSDir)
		{
			// XANA (note): Create the location for the database file if needed (otherwise verify that the directory structure already exists)
			// Folder 1 is "My Games", folder 2 is "CvGameArchive" in it. No other folder is made.
			for (int i = 0; i < 2; i++)
			{
				if (!pCreateOSDir((i == 0 ? szGames : szFolder).c_str(), NULL))
				{
					DWORD error = GetLastError();
					// If it already exists, we are good to keep going, however if there was some other error then that is a problem and it means we should stop immediately
					if (error != ERROR_ALREADY_EXISTS)
					{
						sprintf(szStep, "folder %d, error %lu", i + 1, error);
						break;
					}
				}
			}
		}
		else sprintf(szStep, "kernel32, error %lu", GetLastError());
		FreeLibrary(hKernel);
		if (szStep[0] != '\0')
		{
			szFailure = szStep;
			return CvString();
		}
	}
	return szUTF8;
}
// XANA: 12-21-2026 The archive file (Claude)
