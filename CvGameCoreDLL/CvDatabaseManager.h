#pragma once

#include "CvGameCoreDLL.h"

#ifndef CV_DATABASE_H
#define CV_DATABASE_H

struct sqlite3;
struct sqlite3_stmt;
class SQLiteConnection;

class CvDatabaseManager : private boost::noncopyable
{
	friend class SQLiteStatement; // XANA (note): The Statement class is the only one needing access to the sqlite pointer cache. For safety we will hide the cache from the rest of the normal game code.
	friend class SQLiteTransaction; // XANA: 10-27-2026 Validate transaction ownership.
	friend class CvGame; // XANA (note): The CvGame class is the only one needing access to the initializing functions. For safety we will hide the loading methods from the rest of the normal game code.
public:
	CvDatabaseManager();
	~CvDatabaseManager();
	
	bool exec(const CvString& szSQL);
	bool exec(const char* szSQL) { return exec(CvString(szSQL)); }
	bool isValid() const;
	
private:
	// XANA: 10-27-2026 Track transaction boundaries, including raw SQL batches.
	bool configureConnection();
	void installTransactionTracking();
	void refreshTransactionState();
	unsigned long getTransactionGeneration();
	bool isTransactionCurrent(unsigned long iGeneration);
	static void traceTransactionState(void* pManager, const char* szSQL);
	// XANA: END transaction tracking interface.
	sqlite3_stmt* prepareStatementFromCache(const CvString& szKey, const CvString& szSQL);
	void returnStatementToCache(const CvString& szKey, sqlite3_stmt*& kStatement);
	void clearStatementPool();
	bool prepare(sqlite3_stmt*& kStatement, const CvString& szSQL);
	bool testSchemaVersion(int& iVersion);
	bool writeSchemaToDatabase();
	bool migrateDatabaseSchema();
	// XANA: 12-08-2026 Scope the version-zero schema installer to bootstrap (ChatGPT)
	bool runBootstrapSchema(const CvString& szPath);
	// XANA: 12-08-2026 Scope the version-zero schema installer to bootstrap (ChatGPT)
	CvWString getLocationForFile();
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
};
#endif
