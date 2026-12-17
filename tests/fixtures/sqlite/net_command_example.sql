-- XANA: 12-14-2026 Example tables for the SQL command net message draft (Claude)
-- Test fixture only. Nothing installs this file in the game.
-- XANA: 12-16-2026 (Claude) The same two tables are in
-- CvGameCoreDLL/CvGameDatabaseSchema.h under SQL_EXAMPLE_COMMANDS, which only
-- the host tests define; tests/test_sqlite_net_command.py checks that the two
-- agree. The example rows of the command table in CvSQLCommand.cpp and the
-- two example readers in CvSQLStructs.cpp are written against them. The
-- game's own rows use the tables Game and Participant.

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
