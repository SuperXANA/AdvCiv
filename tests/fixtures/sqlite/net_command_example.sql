-- XANA: 12-14-2026 Example tables for the SQL command net message draft (Claude)
-- Test fixture only. Nothing installs this file in the game: production keeps
-- SQL_SCHEMA_VERSION at 0 and has no Assets/SQL/CvGameDatabaseSchema.sql.
-- The statements of the command table in CvGameCoreDLL/CvSQLCommand.cpp and
-- the two readers in CvSQLStructs.cpp are written against these tables.

-- A note that a player has attached to a leader. One note per player and leader.
CREATE TABLE LeaderNotes (
	iPlayerID INTEGER NOT NULL,
	iLeaderID INTEGER NOT NULL,
	iTurn INTEGER NOT NULL,
	szNote TEXT NOT NULL,
	PRIMARY KEY (iPlayerID, iLeaderID)
);

-- Who attacked whom, and when.
CREATE TABLE WarHistory (
	iWarID INTEGER PRIMARY KEY,
	iTurn INTEGER NOT NULL,
	iAggressorLeaderID INTEGER NOT NULL,
	iTargetLeaderID INTEGER NOT NULL
);

PRAGMA user_version = 1;
