#include "CvGameCoreDLL.h"
#include "SQLiteConnection.h"
#include "CvDatabaseFwd.h"

SQLiteConnection::SQLiteConnection(const CvWString& szFilename) : m_database(NULL), m_szFilename(szFilename)
{}

SQLiteConnection::~SQLiteConnection()
{
	close();
}

bool SQLiteConnection::open()
{
	if (isValid())
	{
		return true;
	}
	// XANA: 12-24-2026 Keep Win32 paths wide through directory creation.
	// Only the SQLite open call expects UTF-8, independent of the ANSI code page.
	// Older Windows versions lack WC_ERR_INVALID_CHARS for CP_UTF8.
	if (m_szFilename.empty())
		return false;
	for (size_t i = 0; i < m_szFilename.size(); i++)
	{
		unsigned int const c = m_szFilename[i];
		if (c == 0 || (c >= 0xDC00 && c <= 0xDFFF))
			return false;
		if (c >= 0xD800 && c <= 0xDBFF)
		{
			if (++i == m_szFilename.size() ||
					m_szFilename[i] < 0xDC00 || m_szFilename[i] > 0xDFFF)
				return false;
		}
	}
	int const iBytes = WideCharToMultiByte(CP_UTF8, 0, m_szFilename.GetCString(),
			-1, NULL, 0, NULL, NULL);
	if (iBytes <= 1)
		return false;
	std::vector<char> aName(iBytes);
	if (WideCharToMultiByte(CP_UTF8, 0, m_szFilename.GetCString(),
			-1, &aName[0], iBytes, NULL, NULL) != iBytes)
		return false;
	if (sqlite3_open_v2(&aName[0], &m_database,
			SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, NULL) == SQLITE_OK)
	{
		return true;
	}
	else
	{
		// sqlite3_open_v2 can return a handle even on failure.
		if (m_database != NULL)
			sqlite3_close(m_database);
		m_database = NULL;
	}
	return false;
	// XANA: END UTF-8 SQLite open.
}

bool SQLiteConnection::close()
{
	if (m_database == NULL)
		return true;
	// XANA: 10-27-2026 Do not finalize statements still owned by callers.
	// SQLITE_BUSY preserves the handle so shutdown can be retried safely.
	if (sqlite3_close(m_database) != SQLITE_OK)
		return false;
	m_database = NULL;
	return true;
}

bool SQLiteConnection::isValid() const
{
	return (m_database != NULL);
}

bool SQLiteConnection::exec(const CvString& szSQL)
{
	return (sqlite3_exec(m_database, szSQL.GetCString(), NULL, NULL, NULL) == SQLITE_OK);
}

bool SQLiteConnection::prepare(sqlite3_stmt*& kStatement, const CvString& szSQL)
{
	return (sqlite3_prepare_v2(m_database, szSQL.GetCString(), ((int)szSQL.GetLength() + 1) /* XANA (note): automatically calculates extra length to include the NULL terminator, since we know how long the string is */, &kStatement, NULL) == SQLITE_OK);
}
