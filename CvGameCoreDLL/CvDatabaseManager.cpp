#include "CvGameCoreDLL.h"
#include "CvDatabaseManager.h"
#include "CvGame.h"
#include "SQLiteConnection.h"
#include "CvDatabaseFwd.h"
#include "CvGameDatabaseSchema.h" // XANA: 12-16-2026 Schema compiled into the DLL (Claude)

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

/*	Single player only, for now. In a network game every machine would need
	the same rows from the first statement on, and PBEM and hotseat have not
	been looked at. The three single-player types are named one by one: the
	opening menu (GAME_NONE) and a replay are not games, and
	CvGame::isGameMultiPlayer can be told to feign single player (advc.135c).
	While a savegame is read, the type is the one that the save was made in
	(CvInitCore::write); the EXE sets the type of the session afterwards.
	isValid asks again for that reason. */
bool CvDatabaseManager::isGameModeSupported()
{
	GameType const eType = GC.getInitCore().getType();
	return (eType == GAME_SP_NEW || eType == GAME_SP_SCENARIO || eType == GAME_SP_LOAD);
}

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

/*	The savegame section, written at the end of CvGame::write:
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
	(takeStatus). */
void CvDatabaseManager::logEvent(const char* szEvent, int iImageBytes,
	unsigned int uiImageHash, StatusKind eKind)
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
	sprintf(m_szStatusEvent, "%.60s", szEvent);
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
void CvDatabaseManager::logState(const char* szEvent, StatusKind eKind)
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
	logEvent(szEvent, iImageBytes, uiImageHash, eKind);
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
