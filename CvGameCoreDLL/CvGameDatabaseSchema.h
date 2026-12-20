#pragma once

#ifndef CV_GAME_DATABASE_SCHEMA_H
#define CV_GAME_DATABASE_SCHEMA_H

// XANA: 12-16-2026 Schema of the per-game database, compiled into the DLL (Claude)
/*	The tables of the database that a game carries in its savegame
	(docs/SQLiteGameDatabase.md), as a list of steps. Each step is one
	statement and belongs to the schema version that it introduced.

	-	A new game runs every step, in this order, and the database gets
		SQL_SCHEMA_VERSION (CvDatabaseSchema.h) as its user_version.
	-	A savegame from an older version v is accepted if its tables are
		exactly those that the steps of versions 1 to v produce. The steps of
		the later versions are then run on it.

	The schema is part of the DLL so that every machine in a game has the same
	one; a file in the mod folder could be edited or out of date.

	Rules for this file:
	-	Append only. A step that has been in a released DLL is never edited,
		not even a blank: savegames carry its exact text, and
		tests/test_sqlite_savegame.py holds a hash of each shipped version.
		A change is a new step with a new version: CREATE TABLE, CREATE INDEX,
		or ALTER TABLE ... ADD COLUMN with a DEFAULT or allowing NULL (rows of
		older games have no value for it). Then raise SQL_SCHEMA_VERSION.
	-	One statement per step. Keep each quoted piece short (one line):
		MSVC 7.1 refuses a quoted piece of more than about 2000 characters.
		Pieces that follow one another are joined by the compiler.
	-	No PRAGMA and no BEGIN or COMMIT: the manager owns the transaction
		and the version number.
	-	No IF NOT EXISTS: a table of another shape must not be accepted.
	-	STRICT tables with INTEGER and TEXT columns only. A value of the
		wrong type then fails in the same way on every machine, and floating
		point numbers stay out (docs/SQLiteSerialization.md).
	Include this header in CvDatabaseManager.cpp only. */
namespace GameDatabaseSchema
{
	struct Step
	{
		int iVersion; // The schema version that this statement belongs to
		const char* szSQL;
	};
	const Step aSteps[] =
	{
		/*	Version 1, December 2026.

			The game itself: exactly one row, written once when the game has
			been set up (SQLCOMMAND_GAME_REGISTER).
			szGameID (16 hexadecimal digits) identifies the game in every
			savegame made from it and, later, in the cross-save file.
			szRulesetKey (SQL_RULESET_KEY) says how the type keys in the other
			tables are to be read. */
		{ 1, "CREATE TABLE Game ("
				"iSingleton INTEGER NOT NULL PRIMARY KEY CHECK (iSingleton = 1), "
				"szGameID TEXT NOT NULL CHECK (length(szGameID) = 16), "
				"szRulesetKey TEXT NOT NULL CHECK (length(szRulesetKey) > 0), "
				"iStartTurn INTEGER NOT NULL CHECK (iStartTurn >= 0)"
			") STRICT;" },

		/*	Everyone who takes part in the game: one row for each major civ
			that is alive when the game has been set up, and one for each
			player that joins later (a colony).
			iParticipantID counts from 0 in the order of joining. iPlayerID is
			the player slot; a slot can be used again by a later colony, so the
			participant that holds a slot now is the one with the highest ID.
			The leader and the civilization are stored as their XML type keys,
			which keep their meaning when the order of the XML changes.
			bHumanAtJoin: human (or the human's player in AI Auto Play) when the
			row was written. It is not a record of who controlled it later.
			A colony points to the participant that it split from, which has
			always joined before it, and iGeneration is one more than its
			parent's (0 for the others). */
		{ 1, "CREATE TABLE Participant ("
				"iParticipantID INTEGER NOT NULL PRIMARY KEY, "
				"iPlayerID INTEGER NOT NULL CHECK (iPlayerID >= 0), "
				"szLeaderKey TEXT NOT NULL CHECK (length(szLeaderKey) > 0), "
				"szCivKey TEXT NOT NULL CHECK (length(szCivKey) > 0), "
				"bHumanAtJoin INTEGER NOT NULL CHECK (bHumanAtJoin IN (0, 1)), "
				"iParentParticipantID INTEGER REFERENCES Participant (iParticipantID) "
					"CHECK (iParentParticipantID < iParticipantID), "
				"iGeneration INTEGER NOT NULL CHECK (iGeneration >= 0), "
				"iTurnJoined INTEGER NOT NULL CHECK (iTurnJoined >= 0), "
				"CHECK ((iParentParticipantID IS NULL) = (iGeneration = 0))"
			") STRICT;" },

		{ 1, "CREATE INDEX ParticipantSlot ON Participant (iPlayerID, iParticipantID);" },

#ifdef SQL_EXAMPLE_COMMANDS
		/*	Tables of the three example commands (CvSQLCommand.h). Only the
			host tests define SQL_EXAMPLE_COMMANDS; the DLL has neither the
			commands nor these tables.
			(tests/fixtures/sqlite/net_command_example.sql holds the same.) */
		{ 1, "CREATE TABLE LeaderNotes ("
				"iPlayerID INTEGER NOT NULL, "
				"iLeaderID INTEGER NOT NULL, "
				"iTurn INTEGER NOT NULL, "
				"szNote TEXT NOT NULL, "
				"PRIMARY KEY (iPlayerID, iLeaderID)"
			");" },
		{ 1, "CREATE TABLE WarHistory ("
				"iWarID INTEGER PRIMARY KEY, "
				"iTurn INTEGER NOT NULL, "
				"iAggressorLeaderID INTEGER NOT NULL, "
				"iTargetLeaderID INTEGER NOT NULL"
			");" },
#endif // SQL_EXAMPLE_COMMANDS

		// XANA: 12-20-2026 War history in the game's database (Claude)
		/*	Version 2, December 2026.

			The wars between major civs: one row for each time one team
			becomes at war with another (CvTeam::declareWar), written when
			the war begins and completed when it ends.
			iWarID counts from 0 in the order of the declarations. The two
			sides are named by the participants that led the teams when the
			war began. The team numbers are slots of this game, like
			Participant.iPlayerID: a war that ends is found by them.
			szCauseKey says how the war came about: DIRECT (someone declared
			it), HIRED (a sponsor paid for it; iSponsorParticipantID),
			EVENT (a random event), QUEUED (it followed from a vote, a nuke,
			a vassal agreement or a merge), FOLLOWER (a vassal or a
			defensive pact pulled the team in). szWarPlanKey is the
			declarer's war plan once the war had begun.
			The two utilities are what UWAI computed for each side just
			before the declaration: for the declarer, the value of starting
			this war; for the target, what starting it would have been worth
			to the target. NULL where no AI weighed the war: a human side,
			UWAI not in charge, a war that was not declared directly.
			A war that is still running has no end. szEndKey: PEACE,
			CAPITULATION, ELIMINATION or MERGED (the team was absorbed by a
			permanent alliance); the loser is named where there is one.
			No list of allowed keys in a CHECK: a key that this DLL does not
			know must not cost a game its database. */
		{ 2, "CREATE TABLE War ("
				"iWarID INTEGER NOT NULL PRIMARY KEY, "
				"iStartTurn INTEGER NOT NULL CHECK (iStartTurn >= 0), "
				"iDeclarerParticipantID INTEGER NOT NULL REFERENCES Participant (iParticipantID), "
				"iTargetParticipantID INTEGER NOT NULL REFERENCES Participant (iParticipantID) "
					"CHECK (iTargetParticipantID <> iDeclarerParticipantID), "
				"iDeclarerTeamID INTEGER NOT NULL CHECK (iDeclarerTeamID >= 0), "
				"iTargetTeamID INTEGER NOT NULL CHECK (iTargetTeamID >= 0 AND iTargetTeamID <> iDeclarerTeamID), "
				"szCauseKey TEXT NOT NULL CHECK (length(szCauseKey) > 0), "
				"szWarPlanKey TEXT NOT NULL CHECK (length(szWarPlanKey) > 0), "
				"iSponsorParticipantID INTEGER REFERENCES Participant (iParticipantID), "
				"iDeclarerUtility INTEGER, "
				"iTargetUtility INTEGER, "
				"iEndTurn INTEGER CHECK (iEndTurn >= 0), "
				"szEndKey TEXT CHECK (length(szEndKey) > 0), "
				"iLoserParticipantID INTEGER REFERENCES Participant (iParticipantID), "
				"CHECK ((iEndTurn IS NULL) = (szEndKey IS NULL)), "
				"CHECK (iLoserParticipantID IS NULL OR (iEndTurn IS NOT NULL AND "
					"iLoserParticipantID IN (iDeclarerParticipantID, iTargetParticipantID)))"
			") STRICT;" },

		/*	How the game ended: at most one row, written the first time the
			game leaves its running state (CvGame::setGameState). What is
			played after that changes nothing here.
			szEndKey: VICTORY (szVictoryKey holds the XML type key of the
			victory and iWinnerParticipantID the leader of the winning team),
			DEFEAT (no human player was left), TIME (the turn limit, without
			a winner), RETIRED, RISE_FALL (a Rise and Fall game ending by its
			own rules), OTHER.
			bExtended: the game went straight on into extended play, as it
			does when it ends during AI Auto Play.
			iSessions: how many times the game had been loaded, plus one. */
		{ 2, "CREATE TABLE GameEnd ("
				"iSingleton INTEGER NOT NULL PRIMARY KEY CHECK (iSingleton = 1) "
					"REFERENCES Game (iSingleton), "
				"iEndTurn INTEGER NOT NULL CHECK (iEndTurn >= 0), "
				"szEndKey TEXT NOT NULL CHECK (length(szEndKey) > 0), "
				"szVictoryKey TEXT CHECK (length(szVictoryKey) > 0), "
				"iWinnerParticipantID INTEGER REFERENCES Participant (iParticipantID), "
				"bExtended INTEGER NOT NULL CHECK (bExtended IN (0, 1)), "
				"iSessions INTEGER NOT NULL CHECK (iSessions >= 0)"
			") STRICT;" },
		// XANA: 12-20-2026 War history in the game's database (Claude)

		// Steps of later versions go here, after the examples.
	};
	const int iNumSteps = static_cast<int>(sizeof(aSteps) / sizeof(aSteps[0]));
}
// XANA: 12-16-2026 Schema of the per-game database, compiled into the DLL (Claude)

#endif // CV_GAME_DATABASE_SCHEMA_H
