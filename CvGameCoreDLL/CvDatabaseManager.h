#pragma once

#include "CvGameCoreDLL.h"

#ifndef CV_DATABASE_H
#define CV_DATABASE_H

struct sqlite3;
struct sqlite3_stmt;
class SQLiteConnection;
class CvSQLCommand; // XANA: 12-14-2026 SQL command net message (Claude)
class FDataStreamBase; // XANA: 12-16-2026 Per-game database in the savegame (Claude)
namespace Seed { struct Request; struct Stage; } // XANA: 12-23-2026 The reader of the seed (Claude)

class CvDatabaseManager : private boost::noncopyable
{
	friend class SQLiteStatement; // XANA (note): The Statement class is the only one needing access to the sqlite pointer cache. For safety we will hide the cache from the rest of the normal game code.
	friend class SQLiteTransaction; // XANA: 10-27-2026 Validate transaction ownership.
	friend class CvGame; // XANA (note): The CvGame class is the only one needing access to the initializing functions. For safety we will hide the loading methods from the rest of the normal game code.
	friend class CvSQLCommand; // XANA: 12-14-2026 SQL command net message (Claude)
	friend struct SQLSeedData; // XANA: 12-23-2026 (Claude) The seed's rows are written in a transaction: SQLite's code of the command that failed has to be noted before the transaction is rolled back (noteError)
public:
	CvDatabaseManager();
	~CvDatabaseManager();
	
	bool exec(const CvString& szSQL);
	bool exec(const char* szSQL) { return exec(CvString(szSQL)); }
	bool isValid() const;
	// XANA: 12-14-2026 SQL command net message (Claude)
	/*	How many CvSQLCommands this machine has executed since the database
		was last (re)initialized, and a running hash of them and their results.
		(XANA: 12-16-2026 (Claude) A loaded image brings back the two numbers
		of its savegame.)
		Two machines that have executed the same commands in the same order,
		with the same outcomes, report the same two numbers. */
	int getNumCommandsExecuted() const { return m_iCommandsExecuted; }
	unsigned int getCommandDigest() const { return m_uiCommandDigest; }
	// XANA: 12-14-2026 SQL command net message (Claude)
	// XANA: 12-23-2026 The reader of the seed (Claude)
	/*	Whether the iLength bytes at szText are well-formed UTF-8 without
		a NUL: what a text value of a command has to be, and a key that
		the reader of the seed takes from the archive file. It touches
		nothing of the manager. */
	static bool isWellFormedUTF8(const char* szText, int iLength);
	// XANA: 12-23-2026 The reader of the seed (Claude)
	
private:
	// XANA: 10-27-2026 Track transaction boundaries, including raw SQL batches.
	bool configureConnection();
	void installTransactionTracking();
	void refreshTransactionState();
	unsigned long getTransactionGeneration();
	bool isTransactionCurrent(unsigned long iGeneration);
	static void traceTransactionState(void* pManager, const char* szSQL);
	// XANA: END transaction tracking interface.
	// XANA: 12-14-2026 SQL command net message (Claude)
	void noteCommandExecuted(unsigned int uiDigest, bool bSuccess);
	void resetCommandDigest();
	// XANA: 12-14-2026 SQL command net message (Claude)
	sqlite3_stmt* prepareStatementFromCache(const CvString& szKey, const CvString& szSQL);
	void returnStatementToCache(const CvString& szKey, sqlite3_stmt*& kStatement);
	void clearStatementPool();
	bool prepare(sqlite3_stmt*& kStatement, const CvString& szSQL);
	bool testSchemaVersion(int& iVersion);
	/*	XANA: 12-16-2026 (Claude) Runs the schema steps of the versions after
		iFromVersion (0: all of them) and sets SQL_SCHEMA_VERSION. */
	bool writeSchemaToDatabase(int iFromVersion);
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	/*	The database of a game lives in memory, and CvGame::write and read put
		its image into the savegame. See docs/SQLiteGameDatabase.md. */
	static bool isGameModeSupported();
	bool makeLoaded();
	bool applySizeLimit();
	bool isImageAcceptable(unsigned char* pBuffer, int iSize, int& iVersion,
			const char*& szRefused);
	/*	saveImage always writes its section and loadImage consumes it, with or
		without a database (all but an impossible size, which only a damaged
		savegame has). loadImage returns whether the game has
		a database afterwards. */
	void saveImage(FDataStreamBase* pStream);
	bool loadImage(FDataStreamBase* pStream);
	// XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)
	/*	The schema version of the image that loadImage put in place, as
		its savegame had it: lower than SQL_SCHEMA_VERSION if the image
		has been upgraded since. 0 for a database that no savegame
		brought (a new game), and when there is none. */
	int getLoadedVersion() const { return m_iLoadedVersion; }
	// XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	// XANA: 01-02-2027 Game labels changed in the running game (Claude)
	/*	Whether this call is on the thread that opened the database: the
		test that archiveGame, readSeed and exportDebugCopy make before
		they touch a file. SQLite is built without mutexes, so a caller
		that is about to run statements of the game's connection from a
		call of the EXE whose thread is not known asks this first
		(CvGame::relabelInDatabase, for the OK of the popup "Game
		Details"). It asks nothing of SQLite, and it means nothing
		without a database (isValid). */
	bool isOwnerThread() const;
	// XANA: 01-02-2027 Game labels changed in the running game (Claude)
	// XANA: 12-18-2026 Database status on screen (Claude)
	/*	What logEvent does with an event besides writing its line to
		sqlite.log: nothing, or keep it for the screen, as news or as a
		problem. CvGame::showDatabaseStatus fetches it with takeStatus, once
		isStatusDue says that it has waited long enough. */
	enum StatusKind { STATUS_LOG_ONLY, STATUS_NEWS, STATUS_PROBLEM };
	/*	XANA: 12-21-2026 (Claude) szScreen: what the screen keeps of the
		event, if not the first 90 characters of szEvent (XANA: 01-01-2027
		(Claude) 60 until then). */
	void logEvent(const char* szEvent, int iImageBytes, unsigned int uiImageHash,
			StatusKind eKind, const char* szScreen = NULL);
	/*	For an event that is not about one particular image: logEvent with
		the size and hash of the game's image as it is at that moment. */
	void logState(const char* szEvent, StatusKind eKind, const char* szScreen = NULL);
	bool isStatusPending() const { return m_bStatusPending; }
	bool isStatusDue();
	bool takeStatus(CvString& szEvent, CvString& szDetails, bool& bProblem);
	/*	SQLite's result code of a step that has failed, for the event that
		reports the failure (logEvent). lastError: of the connection. */
	void noteError(int iResult);
	int lastError() const;
	// XANA: 12-18-2026 Database status on screen (Claude)
	// XANA: 12-21-2026 The archive file (Claude)
	/*	The path of the archive file as UTF-8:
		<Documents>\My Games\CvGameArchive\CvGameArchive.sqlite
		The two folders are made only if bMakeFolder. Empty if there is no
		path; szFailure then says which step failed and what Windows answered
		("folder 2, error 5"), without any part of the path.
		(archiveGame calls it.) */
	CvString getLocationForFile(CvString& szFailure, bool bMakeFolder);
	/*	Copies the game's records into the archive file, once the game has
		its ending: one event says what became of it (szEvent, then
		"; archived", "; archived before" or "; NOT archived: " and why).
		True if the game is in the file afterwards. bSecondChance: the
		game's ending was recorded earlier (an ended game has been loaded);
		the file is then asked for the game before anything waits for a
		lock. iBusyMilliseconds: how long to wait for another program
		that holds the file. See CvDatabaseManager.cpp. */
	bool archiveGame(const char* szEvent, bool bSecondChance, int iBusyMilliseconds = 2000);
	/*	The record hash of an archived game (17 characters for szHash), and
		whether the game still has the rows that it was archived with. On
		any connection whose "main" is an archive file: the archive's
		connection lives for one write or one read and is not the game's.
		If false, szFailure says why. */
	static bool computeRecordHash(sqlite3* pArchive, int iArchiveID, int iHashVersion,
			char* szHash, const char*& szFailure);
	static bool isRecordIntact(sqlite3* pArchive, int iArchiveID, const char*& szFailure);
	// XANA: 12-23-2026 The archive's time stamp without floating point (Claude)
	/*	The moment that a FILETIME names, as "YYYY-MM-DD HH:MM:SS" in UTC
		(20 characters for szOut). See CvDatabaseManager.cpp. */
	static void formatUTC(unsigned long uiHigh, unsigned long uiLow, char* szOut);
	// XANA: 12-23-2026 The archive's time stamp without floating point (Claude)
	// XANA: 12-21-2026 The archive file (Claude)
	// XANA: 12-23-2026 The reader of the seed (Claude)
	/*	Sums the seed of a new game from the archive into the ordered
		rows owned by CvGame (docs/SQLiteGameHistory.md). A connection of its
		own opens the file, without creating it or a folder, reads in one
		transaction and writes nothing; the game's own connection is not
		touched. See CvDatabaseManager.cpp.
		SEED_READ: kStage has the rows (none if no game of the file
		counts) and the numbers for table SeedInfo.
		SEED_NO_FILE: there is no archive file; kStage has only what was
		asked.
		SEED_REFUSED: the file could not be used. szReason says why, in at
		most 12 characters, and SQLite's code, if SQLite was the cause, is
		noted for the event that reports it (noteError). Never a part of
		a seed: kStage has no rows then. */
	enum SeedRead { SEED_READ, SEED_NO_FILE, SEED_REFUSED };
	SeedRead readSeed(Seed::Request const& kRequest, Seed::Stage& kStage,
			const char*& szReason);
	// XANA: 12-23-2026 The reader of the seed (Claude)
	// XANA: 12-23-2026 The debug copy of the game's database (Claude)
	/*	Writes the game's database, as it is at this moment, into the file
		CvGameDebug.sqlite beside the archive file, for a database browser:
		the game's own database is in memory and in savegames only. The
		file is replaced as a whole, in one transaction, by a connection of
		its own; the game's connection is only asked for its image. Only a
		file that is empty or an earlier copy (by a mark in its header) is
		replaced. One line in the log says "debug copy written" or, as a
		problem, why not. True if the file has the copy. Nothing reads the
		file. For a game with a history state, populate the Seed tables
		only in the copy, from the frozen history that CvGame supplies.
		iBusyMilliseconds: how long to wait for another program that
		holds the file. See CvDatabaseManager.cpp. */
	bool exportDebugCopy(int iBusyMilliseconds = 500,
			Seed::Stage const* pHistory = NULL, const char* szState = NULL);
	// XANA: 12-23-2026 The debug copy of the game's database (Claude)
	bool init();
	bool uninit();
	bool reset()
	{
		/*	XANA: 12-18-2026 (Claude) init is called also when the database
			could not be closed: it tries again, and it is init that reports
			the failure. */
		uninit();
		return init();
	}
	
	typedef stdext::hash_map<std::string, std::vector<sqlite3_stmt*> > StatementPool;
	StatementPool m_statementPool;
	
	SQLiteConnection* m_sqlite;
	bool m_bDoCache;
	bool m_bSqlLoaded;
	bool m_bActive;
	// XANA: 10-27-2026 Invalidate wrappers across transaction/connection changes.
	unsigned long m_iTransactionGeneration;
	bool m_bTransactionOpen;
	// XANA: END transaction identity state.
	// XANA: 12-14-2026 SQL command net message (Claude)
	int m_iCommandsExecuted;
	unsigned int m_uiCommandDigest;
	// XANA: 12-14-2026 SQL command net message (Claude)
	unsigned long m_uiOwnerThread; // XANA: 12-16-2026 The thread that opened the database (Claude)
	int m_iLoadedVersion; // XANA: 12-21-2026 (Claude) See getLoadedVersion
	// XANA: 12-18-2026 Database status on screen (Claude)
	/*	The latest event that the player has not been told about yet. Not
		part of the savegame and not part of the database. */
	char m_szStatusEvent[96]; // XANA: 01-01-2027 (Claude) 90 characters of an event (64 bytes for 60 until then)
	char m_szStatusGame[64]; // the game's ID and its participants when the event happened
	int m_iStatusImageBytes;
	unsigned int m_uiStatusImageHash;
	int m_iStatusError; // SQLite's result code, if SQLite was the cause; else 0
	int m_iNotedError; // noted by noteError, not reported yet
	unsigned long m_uiStatusThread; // the thread on which the event happened
	int m_iStatusUpdates; // updates of the game that the news has waited for
	bool m_bStatusDatabase; // whether the game had a database when the event happened
	bool m_bStatusProblem;
	bool m_bStatusPending;
	bool m_bSaveAnnounced; // whether a save has been announced since the last other news
	unsigned long m_uiSaveThread; // the thread of that save
	// XANA: 12-18-2026 Database status on screen (Claude)
};
#endif
