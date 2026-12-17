#pragma once

#include "CvGameCoreDLL.h"

#ifndef CV_DATABASE_H
#define CV_DATABASE_H

struct sqlite3;
struct sqlite3_stmt;
class SQLiteConnection;
class CvSQLCommand; // XANA: 12-14-2026 SQL command net message (Claude)
class FDataStreamBase; // XANA: 12-16-2026 Per-game database in the savegame (Claude)

class CvDatabaseManager : private boost::noncopyable
{
	friend class SQLiteStatement; // XANA (note): The Statement class is the only one needing access to the sqlite pointer cache. For safety we will hide the cache from the rest of the normal game code.
	friend class SQLiteTransaction; // XANA: 10-27-2026 Validate transaction ownership.
	friend class CvGame; // XANA (note): The CvGame class is the only one needing access to the initializing functions. For safety we will hide the loading methods from the rest of the normal game code.
	friend class CvSQLCommand; // XANA: 12-14-2026 SQL command net message (Claude)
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
	void logEvent(const char* szEvent, int iImageBytes, unsigned int uiImageHash);
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	CvString getLocationForFile(); // (not called at present; the cross-save file will use it)
	bool init();
	bool uninit();
	bool reset()
	{
		if (uninit())
		{
			if (init())
			{
				return true;
			}
		}
		return false;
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
};
#endif
