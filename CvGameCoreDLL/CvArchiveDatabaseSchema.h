#pragma once

#ifndef CV_ARCHIVE_DATABASE_SCHEMA_H
#define CV_ARCHIVE_DATABASE_SCHEMA_H

// XANA: 12-21-2026 The archive file: its tables, the copy of a game, the record hash (Claude)
/*	The tables of the archive file (docs/SQLiteGameDatabase.md), as a list of
	steps like those of CvGameDatabaseSchema.h, and the statements that copy
	one finished game from its image (attached as "game") into them.
	SQL_ARCHIVE_SCHEMA_VERSION (CvDatabaseSchema.h) is the version of the
	last step and the user_version of a file that this DLL makes.

	Rules for this file:
	-	Append only, as in CvGameDatabaseSchema.h. A step that has been in a
		released DLL is never edited: files on players' disks carry its text.
	-	Compatibility between archive versions. A later version may only add
		tables, or columns that allow NULL or have a default (ALTER TABLE
		... ADD COLUMN puts them behind the columns that are there). It never
		changes or removes a table or a column of an earlier version, and it
		never rewrites the rows of a game that is archived. In return, a DLL
		of this version writes into the file of any later version: it takes
		a file for an archive if the application_id is the archive's, the
		user_version is 1 or higher, and every table of version 1 is there
		with every column of version 1 (CvDatabaseManager.cpp:
		identifyArchive). It never lowers the user_version.
	-	Every table is named with "main.". The game's image has tables of
		the same names, and a temporary table would be found before either.
		(A REFERENCES clause takes no schema name: it means the table's own
		schema.)
	-	Ordinary tables, not STRICT: a database browser with an SQLite older
		than 3.37 could not open the file. Every value has been type-checked
		by the game's own STRICT tables before it is copied. A reader still
		judges every cell by its type: the file can be edited by hand.
	-	No CHECK, no trigger, no view, no default that computes anything.
	-	The copy statements read the image only, never a table of the file,
		and have no ORDER BY: SQLite then needs no temporary table, no
		automatic index and no sorter (tests/test_sqlite_archive.py looks at
		the compiled statements). The statements that read the file
		(szFindGame, szHighestArchiveID, aCheckRows, the hash lists) write
		nothing.
	Include this header in CvDatabaseManager.cpp only, after
	CvGameDatabaseSchema.h. */
namespace ArchiveDatabaseSchema
{
	typedef GameDatabaseSchema::Step Step;
	const Step aSteps[] =
	{
		/*	Version 1, December 2026.

			One row per archived game. iArchiveID is the order of arrival:
			the DLL gives a game the number above the highest that any table
			of the file holds (szHighestArchiveID), so a number is not used
			again while rows of its former game are left in the file.
			Nothing else in the file has a meaning outside its game.
			szGameID to iStartTurn are the game's row of table Game in the
			savegame, iEndTurn to iSessions its row of GameEnd, iModID to
			iMajorCivsAtStart its row of GameSettings (NULL for a game whose
			settings were never recorded). iGameSchemaVersion is the schema
			version of the savegame's database when it was copied; table
			SchemaUpgrade says whether it began under an older one.
			szArchivedUTC is when the row was written, by this machine's
			clock. szSeries and szSeason are labels for people.
			szRecordHash is the record hash of the game's rows in all tables
			of this file, and iRecordHashVersion says which list of tables
			and columns it covers (CvDatabaseManager::computeRecordHash).
			The hash does not cover iArchiveID, szArchivedUTC, the two labels
			and itself.
			Table Participant refers back to this table, so the winner is
			written by an UPDATE once the participants are there. */
		{ 1, "CREATE TABLE main.Game ("
				"iArchiveID INTEGER PRIMARY KEY, "
				"szGameID TEXT NOT NULL UNIQUE, "
				"szRulesetKey TEXT NOT NULL, "
				"iStartTurn INTEGER NOT NULL, "
				"iEndTurn INTEGER NOT NULL, "
				"szEndKey TEXT NOT NULL, "
				"szVictoryKey TEXT, "
				"iWinnerParticipantID INTEGER, "
				"bExtended INTEGER NOT NULL, "
				"iSessions INTEGER NOT NULL, "
				"iModID INTEGER, "
				"szModName TEXT, "
				"szSeries TEXT, "
				"szSeason TEXT, "
				"szHandicapKey TEXT, "
				"szAIHandicapKey TEXT, "
				"szWorldSizeKey TEXT, "
				"szClimateKey TEXT, "
				"szSeaLevelKey TEXT, "
				"szStartEraKey TEXT, "
				"szGameSpeedKey TEXT, "
				"szCalendarKey TEXT, "
				"iStartYear INTEGER, "
				"szMapScriptName TEXT, "
				"iMapWidth INTEGER, "
				"iMapHeight INTEGER, "
				"iMaxTurns INTEGER, "
				"bScenario INTEGER, "
				"bUWAI INTEGER, "
				"iMajorCivsAtStart INTEGER, "
				"iGameSchemaVersion INTEGER NOT NULL, "
				"szArchivedUTC TEXT NOT NULL, "
				"szRecordHash TEXT, "
				"iRecordHashVersion INTEGER, "
				"FOREIGN KEY (iArchiveID, iWinnerParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID)"
			");" },

		/*	The other tables hold the rows of one game together, in the
			order of their own IDs: their key begins with iArchiveID, and
			WITHOUT ROWID makes that key the table itself (no second index).
			A program with an SQLite older than 3.8.2 (December 2013) cannot
			open a file that has such a table. */

		/*	The game options that were on and the victories that were
			valid, with the IDs that the savegame gave them (the order of
			the XML). */
		{ 1, "CREATE TABLE main.GameOption ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iOptionID INTEGER NOT NULL, "
				"szOptionKey TEXT NOT NULL, "
				"PRIMARY KEY (iArchiveID, iOptionID)"
			") WITHOUT ROWID;" },
		{ 1, "CREATE TABLE main.GameVictory ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iVictoryID INTEGER NOT NULL, "
				"szVictoryKey TEXT NOT NULL, "
				"PRIMARY KEY (iArchiveID, iVictoryID)"
			") WITHOUT ROWID;" },

		/*	Each time the savegame's database was upgraded from an older
			schema version: at most one upgrade leads to a version. A game
			with a row here lacks what the older version did not record
			before iTurn, and its history before that turn is uncertain. */
		{ 1, "CREATE TABLE main.SchemaUpgrade ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iToVersion INTEGER NOT NULL, "
				"iFromVersion INTEGER NOT NULL, "
				"iTurn INTEGER NOT NULL, "
				"PRIMARY KEY (iArchiveID, iToVersion)"
			") WITHOUT ROWID;" },

		/*	The savegame's table Participant, with the two display names
			(ParticipantName) and what the participant had when the game
			ended (ParticipantEnd): its score, whether it was alive, the
			leader of its team, and whether its slot was the human's with
			AI Auto Play running. Those six are NULL where the savegame had
			no such row; the last two also for a participant whose slot had
			passed to a later one. */
		{ 1, "CREATE TABLE main.Participant ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iParticipantID INTEGER NOT NULL, "
				"iPlayerID INTEGER NOT NULL, "
				"szLeaderKey TEXT NOT NULL, "
				"szCivKey TEXT NOT NULL, "
				"bHumanAtJoin INTEGER NOT NULL, "
				"iParentParticipantID INTEGER, "
				"iGeneration INTEGER NOT NULL, "
				"iTurnJoined INTEGER NOT NULL, "
				"szLeaderName TEXT, "
				"szCivName TEXT, "
				"iScore INTEGER, "
				"bAlive INTEGER, "
				"iTeamLeaderParticipantID INTEGER, "
				"bAutoPlay INTEGER, "
				"PRIMARY KEY (iArchiveID, iParticipantID), "
				"FOREIGN KEY (iArchiveID, iParentParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID), "
				"FOREIGN KEY (iArchiveID, iTeamLeaderParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID)"
			") WITHOUT ROWID;" },

		/*	A participant's leader head and personality when it joined and
			at each later change, with the IDs of the savegame (the order
			of writing). iWarsBefore: how many wars the savegame had
			recorded when the row was written; a war of this game with an
			iWarID below it was recorded before the row, any other war after
			it. Table War names the rows that were in effect when a war was
			weighed. */
		{ 1, "CREATE TABLE main.ParticipantPersonality ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iPersonalityID INTEGER NOT NULL, "
				"iParticipantID INTEGER NOT NULL, "
				"iTurn INTEGER NOT NULL, "
				"iWarsBefore INTEGER NOT NULL, "
				"szLeaderKey TEXT, "
				"szPersonalityKey TEXT, "
				"PRIMARY KEY (iArchiveID, iPersonalityID), "
				"FOREIGN KEY (iArchiveID, iParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID)"
			") WITHOUT ROWID;" },

		/*	Who played a participant: a row when it joined, unless the AI
			played it, and one at each change. szControlKey: HUMAN,
			AUTOPLAY or AI. iWarsBefore: as in ParticipantPersonality. */
		{ 1, "CREATE TABLE main.ParticipantControl ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iControlID INTEGER NOT NULL, "
				"iParticipantID INTEGER NOT NULL, "
				"iTurn INTEGER NOT NULL, "
				"iWarsBefore INTEGER NOT NULL, "
				"szControlKey TEXT NOT NULL, "
				"PRIMARY KEY (iArchiveID, iControlID), "
				"FOREIGN KEY (iArchiveID, iParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID)"
			") WITHOUT ROWID;" },

		/*	The first contact of two participants; the lower participant ID
			first, as in the savegame. iTurn can lie before the game's start
			turn (a contact of the setup).
			bInheritedWar 1: the row was written from existing state while
			the two were at war and the savegame had no row for that war.
			Such a pair did not meet and stay at peace. */
		{ 1, "CREATE TABLE main.Contact ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iParticipantID INTEGER NOT NULL, "
				"iOtherParticipantID INTEGER NOT NULL, "
				"iTurn INTEGER NOT NULL, "
				"bInheritedWar INTEGER NOT NULL, "
				"PRIMARY KEY (iArchiveID, iParticipantID, iOtherParticipantID), "
				"FOREIGN KEY (iArchiveID, iParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID), "
				"FOREIGN KEY (iArchiveID, iOtherParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID)"
			") WITHOUT ROWID;" },

		/*	The savegame's table War without the two team numbers, which
			are slots of the game, and with the five columns of
			WarEvaluation (NULL for a war without such a row): whom the two
			utilities are about, each side's utility without what the
			archive itself contributed, and the rows of
			ParticipantPersonality that were in effect for the declarer and
			for the one it was weighed against. */
		{ 1, "CREATE TABLE main.War ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iWarID INTEGER NOT NULL, "
				"iStartTurn INTEGER NOT NULL, "
				"iDeclarerParticipantID INTEGER NOT NULL, "
				"iTargetParticipantID INTEGER NOT NULL, "
				"szCauseKey TEXT NOT NULL, "
				"szWarPlanKey TEXT NOT NULL, "
				"iSponsorParticipantID INTEGER, "
				"iDeclarerUtility INTEGER, "
				"iTargetUtility INTEGER, "
				"iAgainstParticipantID INTEGER, "
				"iDeclarerBaseUtility INTEGER, "
				"iTargetBaseUtility INTEGER, "
				"iDeclarerPersonalityID INTEGER, "
				"iAgainstPersonalityID INTEGER, "
				"iEndTurn INTEGER, "
				"szEndKey TEXT, "
				"iLoserParticipantID INTEGER, "
				"PRIMARY KEY (iArchiveID, iWarID), "
				"FOREIGN KEY (iArchiveID, iDeclarerParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID), "
				"FOREIGN KEY (iArchiveID, iTargetParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID), "
				"FOREIGN KEY (iArchiveID, iSponsorParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID), "
				"FOREIGN KEY (iArchiveID, iAgainstParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID), "
				"FOREIGN KEY (iArchiveID, iLoserParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID), "
				"FOREIGN KEY (iArchiveID, iDeclarerPersonalityID) "
					"REFERENCES ParticipantPersonality (iArchiveID, iPersonalityID), "
				"FOREIGN KEY (iArchiveID, iAgainstPersonalityID) "
					"REFERENCES ParticipantPersonality (iArchiveID, iPersonalityID)"
			") WITHOUT ROWID;" },

		/*	One row per death of a participant. szCauseKey: CONQUERED,
			CEDED or OTHER; iScore: the score that it had then.
			bConfirmed 0: the game ended before it had declared this
			participant dead; it had lost its last city. */
		{ 1, "CREATE TABLE main.Elimination ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iEliminationID INTEGER NOT NULL, "
				"iTurn INTEGER NOT NULL, "
				"iParticipantID INTEGER NOT NULL, "
				"szCauseKey TEXT NOT NULL, "
				"iTakerParticipantID INTEGER, "
				"iScore INTEGER, "
				"bConfirmed INTEGER NOT NULL, "
				"PRIMARY KEY (iArchiveID, iEliminationID), "
				"FOREIGN KEY (iArchiveID, iParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID), "
				"FOREIGN KEY (iArchiveID, iTakerParticipantID) "
					"REFERENCES Participant (iArchiveID, iParticipantID)"
			") WITHOUT ROWID;" },

		// v2. Exclusive upper bound on personality IDs at surrender or
		// last-city capture. NULL preserves the original attribution.
		{ 2, "ALTER TABLE main.War ADD COLUMN iPersonalitiesBefore INTEGER;" },
		{ 2, "ALTER TABLE main.Elimination ADD COLUMN iPersonalitiesBefore INTEGER;" },

		// v3. Optional, per-game evidence. Never backfill an older game.
		{ 3, "CREATE TABLE main.AgreementCoverage ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iFromTurn INTEGER NOT NULL, "
				"szSourceKey TEXT NOT NULL, "
				"PRIMARY KEY (iArchiveID)"
			") WITHOUT ROWID;" },

		{ 3, "CREATE TABLE main.Agreement ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iAgreementID INTEGER NOT NULL, "
				"szKindKey TEXT NOT NULL, "
				"iTeamA INTEGER NOT NULL, "
				"iTeamB INTEGER NOT NULL, "
				"iStartTurn INTEGER NOT NULL, "
				"szOriginKey TEXT NOT NULL, "
				"PRIMARY KEY (iArchiveID, iAgreementID)"
			") WITHOUT ROWID;" },

		{ 3, "CREATE TABLE main.AgreementIdentity ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iIdentityID INTEGER NOT NULL, "
				"iAgreementID INTEGER NOT NULL, "
				"iTurn INTEGER NOT NULL, "
				"iParticipantA INTEGER, "
				"iParticipantB INTEGER, "
				"iPersonalitiesBefore INTEGER NOT NULL, "
				"PRIMARY KEY (iArchiveID, iIdentityID), "
				"FOREIGN KEY (iArchiveID, iAgreementID) REFERENCES Agreement (iArchiveID, iAgreementID), "
				"FOREIGN KEY (iArchiveID, iParticipantA) REFERENCES Participant (iArchiveID, iParticipantID), "
				"FOREIGN KEY (iArchiveID, iParticipantB) REFERENCES Participant (iArchiveID, iParticipantID)"
			") WITHOUT ROWID;" },

		{ 3, "CREATE TABLE main.AgreementEnd ("
				"iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
				"iAgreementID INTEGER NOT NULL, "
				"iEndTurn INTEGER NOT NULL, "
				"szEndKey TEXT NOT NULL, "
				"PRIMARY KEY (iArchiveID, iAgreementID), "
				"FOREIGN KEY (iArchiveID, iAgreementID) REFERENCES Agreement (iArchiveID, iAgreementID)"
			") WITHOUT ROWID;" },

		// Steps of later archive versions go here.
	};
	const int iNumSteps = static_cast<int>(sizeof(aSteps) / sizeof(aSteps[0]));

	/*	The copy of one game. All of it runs inside one write transaction on
		the archive's connection, with the game's image attached as "game"
		and foreign keys on (CvDatabaseManager.cpp: copyGameToArchive).

		The row of the game in the file, if it has one: at most one row. */
	const char* const szFindGame =
			"SELECT a.iArchiveID FROM game.Game AS g "
			"CROSS JOIN main.Game AS a ON a.szGameID = g.szGameID;";

	/*	The highest iArchiveID that any table of the file holds, or 0: one
		row with one value. A new game gets the number above it. Every
		table is asked, not only Game: rows that a hand has left behind
		under the number of a deleted game (a program without foreign keys
		allows that) would otherwise meet the next game with a conflict, at
		every later write. The answer is an integer unless a hand has put
		something else into one of these columns; then no game is added. */
	const char* const szHighestArchiveID =
			"SELECT max(0, "
			"ifnull((SELECT max(iArchiveID) FROM main.Game), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.GameOption), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.GameVictory), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.SchemaUpgrade), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.Participant), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.ParticipantPersonality), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.ParticipantControl), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.Contact), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.War), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.Elimination), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.AgreementCoverage), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.Agreement), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.AgreementIdentity), 0), "
			"ifnull((SELECT max(iArchiveID) FROM main.AgreementEnd), 0));";

	/*	The game's row. ?1 is the game's iArchiveID, ?2 the schema version
		of the image, ?3 the moment of the write (XANA: 12-23-2026 (Claude)
		a text that the DLL makes, CvDatabaseManager::formatUTC; it was
		datetime('now')). It writes exactly one row for a game that has its
		ending and none for any other: nothing else of a game may be copied
		unless this statement has changed one row. A game ID that the file
		has already is refused by the UNIQUE column. The winner follows
		below. */
	const char* const szCopyGame =
			"INSERT INTO main.Game (iArchiveID, szGameID, szRulesetKey, iStartTurn, "
			"iEndTurn, szEndKey, szVictoryKey, bExtended, iSessions, "
			"iModID, szModName, szSeries, szSeason, szHandicapKey, "
			"szAIHandicapKey, szWorldSizeKey, szClimateKey, szSeaLevelKey, "
			"szStartEraKey, szGameSpeedKey, szCalendarKey, iStartYear, "
			"szMapScriptName, iMapWidth, iMapHeight, iMaxTurns, bScenario, "
			"bUWAI, iMajorCivsAtStart, iGameSchemaVersion, szArchivedUTC) "
			"SELECT ?1, g.szGameID, g.szRulesetKey, g.iStartTurn, "
			"e.iEndTurn, e.szEndKey, e.szVictoryKey, e.bExtended, e.iSessions, "
			"s.iModID, s.szModName, s.szSeries, s.szSeason, s.szHandicapKey, "
			"s.szAIHandicapKey, s.szWorldSizeKey, s.szClimateKey, s.szSeaLevelKey, "
			"s.szStartEraKey, s.szGameSpeedKey, s.szCalendarKey, s.iStartYear, "
			"s.szMapScriptName, s.iMapWidth, s.iMapHeight, s.iMaxTurns, s.bScenario, "
			"s.bUWAI, s.iMajorCivsAtStart, ?2, ?3 "
			"FROM game.Game AS g "
			"CROSS JOIN game.GameEnd AS e ON e.iSingleton = g.iSingleton "
			"LEFT JOIN game.GameSettings AS s ON s.iSingleton = g.iSingleton;";

	/*	The game's other rows, in the order of the foreign keys. ?1 is the
		game's iArchiveID in every statement.
		A savegame of the DLL that went on recording in extended play holds
		rows from after the ending. They are left out by their turn:
		participants that joined later, wars that began later, the end of a
		war that ended later, and later eliminations, contacts,
		personalities and changes of control. What a kept row refers to is
		older than the row, so it is kept as well. (Rows of the ending's
		own turn cannot be told apart and stay.) Since the DLL records
		nothing after the ending, the conditions change nothing for its own
		games, as long as the game's turn number never went back (Python
		can set it): a row with a turn above the ending's is then left out
		although it is older, and if a kept row needs it, the copy fails.
		Every statement begins at game.GameEnd: none writes a row for a game
		without its ending. */
	const char* const aCopyRows[] =
	{
		"INSERT INTO main.GameOption (iArchiveID, iOptionID, szOptionKey) "
		"SELECT ?1, o.iOptionID, o.szOptionKey "
		"FROM game.GameEnd AS e CROSS JOIN game.GameOption AS o;",

		"INSERT INTO main.GameVictory (iArchiveID, iVictoryID, szVictoryKey) "
		"SELECT ?1, v.iVictoryID, v.szVictoryKey "
		"FROM game.GameEnd AS e CROSS JOIN game.GameVictory AS v;",

		// (not filtered: an upgrade after the ending says when the settings and names were written)
		"INSERT INTO main.SchemaUpgrade (iArchiveID, iToVersion, iFromVersion, "
		"iTurn) "
		"SELECT ?1, u.iToVersion, u.iFromVersion, u.iTurn "
		"FROM game.GameEnd AS e CROSS JOIN game.SchemaUpgrade AS u;",

		"INSERT INTO main.Participant (iArchiveID, iParticipantID, iPlayerID, "
		"szLeaderKey, szCivKey, bHumanAtJoin, iParentParticipantID, iGeneration, "
		"iTurnJoined, szLeaderName, szCivName, iScore, bAlive, "
		"iTeamLeaderParticipantID, bAutoPlay) "
		"SELECT ?1, p.iParticipantID, p.iPlayerID, "
		"p.szLeaderKey, p.szCivKey, p.bHumanAtJoin, p.iParentParticipantID, p.iGeneration, "
		"p.iTurnJoined, n.szLeaderName, n.szCivName, c.iScore, c.bAlive, "
		"c.iTeamLeaderParticipantID, c.bAutoPlay "
		"FROM game.GameEnd AS e "
		"CROSS JOIN game.Participant AS p ON p.iTurnJoined <= e.iEndTurn "
		"LEFT JOIN game.ParticipantName AS n ON n.iParticipantID = p.iParticipantID "
		"LEFT JOIN game.ParticipantEnd AS c ON c.iParticipantID = p.iParticipantID;",

		// The winner, now that its participant is there
		"UPDATE main.Game SET iWinnerParticipantID = "
		"(SELECT e.iWinnerParticipantID FROM game.GameEnd AS e) "
		"WHERE iArchiveID = ?1;",

		"INSERT INTO main.ParticipantPersonality (iArchiveID, iPersonalityID, "
		"iParticipantID, iTurn, iWarsBefore, szLeaderKey, szPersonalityKey) "
		"SELECT ?1, y.iPersonalityID, y.iParticipantID, y.iTurn, y.iWarsBefore, "
		"y.szLeaderKey, y.szPersonalityKey "
		"FROM game.GameEnd AS e "
		"CROSS JOIN game.ParticipantPersonality AS y ON y.iTurn <= e.iEndTurn;",

		"INSERT INTO main.ParticipantControl (iArchiveID, iControlID, "
		"iParticipantID, iTurn, iWarsBefore, szControlKey) "
		"SELECT ?1, k.iControlID, k.iParticipantID, k.iTurn, k.iWarsBefore, "
		"k.szControlKey "
		"FROM game.GameEnd AS e "
		"CROSS JOIN game.ParticipantControl AS k ON k.iTurn <= e.iEndTurn;",

		"INSERT INTO main.Contact (iArchiveID, iParticipantID, "
		"iOtherParticipantID, iTurn, bInheritedWar) "
		"SELECT ?1, c.iParticipantID, c.iOtherParticipantID, c.iTurn, c.bInheritedWar "
		"FROM game.GameEnd AS e "
		"CROSS JOIN game.Contact AS c ON c.iTurn <= e.iEndTurn;",

		"INSERT INTO main.War (iArchiveID, iWarID, iStartTurn, "
		"iDeclarerParticipantID, iTargetParticipantID, szCauseKey, szWarPlanKey, "
		"iSponsorParticipantID, iDeclarerUtility, iTargetUtility, "
		"iAgainstParticipantID, iDeclarerBaseUtility, iTargetBaseUtility, "
		"iDeclarerPersonalityID, iAgainstPersonalityID, "
		"iEndTurn, szEndKey, iLoserParticipantID, iPersonalitiesBefore) "
		"SELECT ?1, w.iWarID, w.iStartTurn, "
		"w.iDeclarerParticipantID, w.iTargetParticipantID, w.szCauseKey, w.szWarPlanKey, "
		"w.iSponsorParticipantID, w.iDeclarerUtility, w.iTargetUtility, "
		"v.iAgainstParticipantID, v.iDeclarerBaseUtility, v.iTargetBaseUtility, "
		"v.iDeclarerPersonalityID, v.iAgainstPersonalityID, "
		"CASE WHEN w.iEndTurn <= e.iEndTurn THEN w.iEndTurn END, "
		"CASE WHEN w.iEndTurn <= e.iEndTurn THEN w.szEndKey END, "
		"CASE WHEN w.iEndTurn <= e.iEndTurn THEN w.iLoserParticipantID END, "
		"CASE WHEN w.iEndTurn <= e.iEndTurn THEN w.iPersonalitiesBefore END "
		"FROM game.GameEnd AS e "
		"CROSS JOIN game.War AS w ON w.iStartTurn <= e.iEndTurn "
		"LEFT JOIN game.WarEvaluation AS v ON v.iWarID = w.iWarID;",

		"INSERT INTO main.Elimination (iArchiveID, iEliminationID, iTurn, "
		"iParticipantID, szCauseKey, iTakerParticipantID, iScore, bConfirmed, iPersonalitiesBefore) "
		"SELECT ?1, x.iEliminationID, x.iTurn, "
		"x.iParticipantID, x.szCauseKey, x.iTakerParticipantID, x.iScore, x.bConfirmed, "
		"x.iPersonalitiesBefore "
		"FROM game.GameEnd AS e "
		"CROSS JOIN game.Elimination AS x ON x.iTurn <= e.iEndTurn;",

		"INSERT INTO main.AgreementCoverage (iArchiveID, iFromTurn, szSourceKey) "
		"SELECT ?1, b.iFromTurn, b.szSourceKey "
		"FROM game.GameEnd AS e "
		"CROSS JOIN game.AgreementCoverage AS b ON b.iFromTurn <= e.iEndTurn;",

		"INSERT INTO main.Agreement (iArchiveID, iAgreementID, szKindKey, iTeamA, iTeamB, "
		"iStartTurn, szOriginKey) "
		"SELECT ?1, a.iAgreementID, a.szKindKey, a.iTeamA, a.iTeamB, a.iStartTurn, "
		"a.szOriginKey "
		"FROM game.GameEnd AS e "
		"CROSS JOIN game.Agreement AS a ON a.iStartTurn <= e.iEndTurn;",

		"INSERT INTO main.AgreementIdentity (iArchiveID, iIdentityID, iAgreementID, iTurn, "
		"iParticipantA, iParticipantB, iPersonalitiesBefore) "
		"SELECT ?1, d.iIdentityID, d.iAgreementID, d.iTurn, d.iParticipantA, d.iParticipantB, "
		"d.iPersonalitiesBefore "
		"FROM game.GameEnd AS e "
		"CROSS JOIN game.AgreementIdentity AS d ON d.iTurn <= e.iEndTurn;",

		"INSERT INTO main.AgreementEnd (iArchiveID, iAgreementID, iEndTurn, szEndKey) "
		"SELECT ?1, f.iAgreementID, f.iEndTurn, f.szEndKey "
		"FROM game.GameEnd AS e "
		"CROSS JOIN game.AgreementEnd AS f ON f.iEndTurn <= e.iEndTurn;"
	};
	const int iNumCopyRows = static_cast<int>(sizeof(aCopyRows) / sizeof(aCopyRows[0]));

	/*	Asked after the copy and before its commit. ?1 is the game's
		iArchiveID. Each statement gives one row with one integer, and 0
		is the only good answer; with any other the copy is rolled back as
		"incomplete".
		The per-table checks: the file has as many rows of the game as the image
		has under the condition that the copy used; counted without the
		copy's other joins, so that a row which a join has lost is noticed.
		XANA: 12-22-2026 (ChatGPT) The last check requires settings, names
		and standings unless an upgrade from before version 3 could explain
		their absence. Upgrading only the last-city notes cannot explain
		missing standings. (?1 is not used here.) */
	const char* const aCheckRows[] =
	{
		"SELECT (SELECT count(*) FROM main.GameOption WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e CROSS JOIN game.GameOption AS o);",

		"SELECT (SELECT count(*) FROM main.GameVictory WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e CROSS JOIN game.GameVictory AS v);",

		"SELECT (SELECT count(*) FROM main.SchemaUpgrade WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e CROSS JOIN game.SchemaUpgrade AS u);",

		"SELECT (SELECT count(*) FROM main.Participant WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e "
		"CROSS JOIN game.Participant AS p ON p.iTurnJoined <= e.iEndTurn);",

		"SELECT (SELECT count(*) FROM main.ParticipantPersonality WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e "
		"CROSS JOIN game.ParticipantPersonality AS y ON y.iTurn <= e.iEndTurn);",

		"SELECT (SELECT count(*) FROM main.ParticipantControl WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e "
		"CROSS JOIN game.ParticipantControl AS k ON k.iTurn <= e.iEndTurn);",

		"SELECT (SELECT count(*) FROM main.Contact WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e "
		"CROSS JOIN game.Contact AS c ON c.iTurn <= e.iEndTurn);",

		"SELECT (SELECT count(*) FROM main.War WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e "
		"CROSS JOIN game.War AS w ON w.iStartTurn <= e.iEndTurn);",

		"SELECT (SELECT count(*) FROM main.Elimination WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e "
		"CROSS JOIN game.Elimination AS x ON x.iTurn <= e.iEndTurn);",

		"SELECT (SELECT count(*) FROM main.AgreementCoverage WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e "
		"CROSS JOIN game.AgreementCoverage AS b ON b.iFromTurn <= e.iEndTurn);",

		"SELECT (SELECT count(*) FROM main.Agreement WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e "
		"CROSS JOIN game.Agreement AS a ON a.iStartTurn <= e.iEndTurn);",

		"SELECT (SELECT count(*) FROM main.AgreementIdentity WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e "
		"CROSS JOIN game.AgreementIdentity AS d ON d.iTurn <= e.iEndTurn);",

		"SELECT (SELECT count(*) FROM main.AgreementEnd WHERE iArchiveID = ?1) - "
		"(SELECT count(*) FROM game.GameEnd AS e "
		"CROSS JOIN game.AgreementEnd AS f ON f.iEndTurn <= e.iEndTurn);",

		"SELECT CASE WHEN EXISTS (SELECT 1 FROM game.SchemaUpgrade WHERE iFromVersion < 3) THEN 0 ELSE "
		"(SELECT count(*) FROM game.GameEnd AS e "
		"WHERE NOT EXISTS (SELECT 1 FROM game.GameSettings)) + "
		"(SELECT count(*) FROM game.GameEnd AS e "
		"CROSS JOIN game.Participant AS p ON p.iTurnJoined <= e.iEndTurn "
		"WHERE NOT EXISTS (SELECT 1 FROM game.ParticipantName AS n "
		"WHERE n.iParticipantID = p.iParticipantID) "
		"OR NOT EXISTS (SELECT 1 FROM game.ParticipantEnd AS c "
		"WHERE c.iParticipantID = p.iParticipantID)) END;"
	};
	const int iNumCheckRows = static_cast<int>(sizeof(aCheckRows) / sizeof(aCheckRows[0]));

	/*	The last statement of a copy. ?1 is the game's iArchiveID, ?2 the
		record hash, ?3 its version. */
	const char* const szStoreHash =
			"UPDATE main.Game SET szRecordHash = ?2, iRecordHashVersion = ?3 "
			"WHERE iArchiveID = ?1;";

	/*	What a reader needs to check a game: one row, or none. */
	const char* const szStoredHash =
			"SELECT szRecordHash, iRecordHashVersion FROM main.Game "
			"WHERE iArchiveID = ?1;";

	/*	Record hash version 1: these tables in this order, these columns in
		this order, the rows of the game in the order of their key. ?1 is
		the game's iArchiveID, ?2 the largest number of rows that is read.
		XANA: 12-21-2026 (Claude) The recipe, complete, so that this header
		is enough to compute a game's hash anew (the DLL's routine is in
		CvDatabaseManager.cpp: hashRecord, feedTable, feedCell):
		-	The function is 64-bit FNV-1a over a stream of bytes. The hash
			starts as cbf29ce484222325 (hexadecimal), and each byte of the
			stream in turn makes it (hash XOR byte) times 100000001b3,
			modulo 2 to the power of 64.
		-	The hash is written as 16 hexadecimal digits, the most
			significant first, with the letters a to f in lowercase.
			szRecordHash holds exactly these 16 bytes, and a reader compares
			them as bytes.
		-	The stream begins with the letter V and the hash version, 1, as
			four bytes, the most significant first.
		-	Then, for each statement of this list in the list's order, also
			for one that gives no row: the letter T and one byte with the
			statement's place in the list, from 0 for Game to 9 for
			Elimination.
		-	Then, for each row that the statement gives, in the order in
			which it gives them: the letter R, and the cells of the row in
			the order of the statement's columns.
		-	A cell, by the kind of value that the file stores (nothing is
			converted). NULL: the letter N and four zero bytes. An integer:
			the letter I, the number 8 as four bytes, and the value as eight
			bytes in two's complement. A text: the letter S, the number of
			its bytes as four bytes, and the bytes as the file has them
			(UTF-8, nothing after them). Each number of four or eight bytes
			has its most significant byte first.
		-	The letters are single bytes, their ASCII codes: V 56, T 54,
			R 52, N 4e, I 49, S 53 (hexadecimal).
		-	There is no hash, and the check of the game fails, if a cell
			holds another kind of value (a floating point number, a blob),
			if a text has more than 255 bytes, if a statement gives more
			than 100,000 rows (the DLL binds 100,001 as ?2 and so sees that
			there are more), if the first statement does not give exactly
			one row, or if the game's row names a hash version other than 1.
		FROZEN, the list and the recipe: games in players' files carry
		hashes made from exactly these. A later DLL that archives more gets
		a new list under a new version number and keeps this one, so that
		older games can still be checked. Not covered: iArchiveID,
		szArchivedUTC, szSeries, szSeason, szRecordHash, iRecordHashVersion. */
	const char* const aRecordHash1[] =
	{
		"SELECT szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, "
		"szVictoryKey, iWinnerParticipantID, bExtended, iSessions, iModID, "
		"szModName, szHandicapKey, szAIHandicapKey, szWorldSizeKey, "
		"szClimateKey, szSeaLevelKey, szStartEraKey, szGameSpeedKey, "
		"szCalendarKey, iStartYear, szMapScriptName, iMapWidth, iMapHeight, "
		"iMaxTurns, bScenario, bUWAI, iMajorCivsAtStart, iGameSchemaVersion "
		"FROM main.Game WHERE iArchiveID = ?1 LIMIT ?2;",

		"SELECT iOptionID, szOptionKey FROM main.GameOption "
		"WHERE iArchiveID = ?1 ORDER BY iOptionID LIMIT ?2;",

		"SELECT iVictoryID, szVictoryKey FROM main.GameVictory "
		"WHERE iArchiveID = ?1 ORDER BY iVictoryID LIMIT ?2;",

		"SELECT iToVersion, iFromVersion, iTurn "
		"FROM main.SchemaUpgrade "
		"WHERE iArchiveID = ?1 ORDER BY iToVersion LIMIT ?2;",

		"SELECT iParticipantID, iPlayerID, szLeaderKey, szCivKey, "
		"bHumanAtJoin, iParentParticipantID, iGeneration, iTurnJoined, "
		"szLeaderName, szCivName, iScore, bAlive, iTeamLeaderParticipantID, "
		"bAutoPlay FROM main.Participant "
		"WHERE iArchiveID = ?1 ORDER BY iParticipantID LIMIT ?2;",

		"SELECT iPersonalityID, iParticipantID, iTurn, iWarsBefore, "
		"szLeaderKey, szPersonalityKey FROM main.ParticipantPersonality "
		"WHERE iArchiveID = ?1 ORDER BY iPersonalityID LIMIT ?2;",

		"SELECT iControlID, iParticipantID, iTurn, iWarsBefore, szControlKey "
		"FROM main.ParticipantControl "
		"WHERE iArchiveID = ?1 ORDER BY iControlID LIMIT ?2;",

		"SELECT iParticipantID, iOtherParticipantID, iTurn, bInheritedWar "
		"FROM main.Contact "
		"WHERE iArchiveID = ?1 ORDER BY iParticipantID, iOtherParticipantID "
		"LIMIT ?2;",

		"SELECT iWarID, iStartTurn, iDeclarerParticipantID, "
		"iTargetParticipantID, szCauseKey, szWarPlanKey, iSponsorParticipantID, "
		"iDeclarerUtility, iTargetUtility, iAgainstParticipantID, "
		"iDeclarerBaseUtility, iTargetBaseUtility, iDeclarerPersonalityID, "
		"iAgainstPersonalityID, iEndTurn, szEndKey, "
		"iLoserParticipantID FROM main.War "
		"WHERE iArchiveID = ?1 ORDER BY iWarID LIMIT ?2;",

		"SELECT iEliminationID, iTurn, iParticipantID, szCauseKey, "
		"iTakerParticipantID, iScore, bConfirmed FROM main.Elimination "
		"WHERE iArchiveID = ?1 ORDER BY iEliminationID LIMIT ?2;"
	};
	const int iNumRecordHash1 = static_cast<int>(sizeof(aRecordHash1) / sizeof(aRecordHash1[0]));

	// v2 adds two ordered projections after the frozen v1 columns. Only
	// records written with v2 or higher can supply the new attribution to the seed.
	const char* const aRecordHash2Extra[] =
	{
		"SELECT iWarID, iPersonalitiesBefore FROM main.War "
		"WHERE iArchiveID = ?1 ORDER BY iWarID LIMIT ?2;",

		"SELECT iEliminationID, iPersonalitiesBefore FROM main.Elimination "
		"WHERE iArchiveID = ?1 ORDER BY iEliminationID LIMIT ?2;"
	};
	const int iNumRecordHash2Extra = static_cast<int>(sizeof(aRecordHash2Extra) /
			sizeof(aRecordHash2Extra[0]));

	// v3 includes coverage even for a game with no agreements.
	const char* const aRecordHash3Extra[] =
	{
		"SELECT iFromTurn, szSourceKey FROM main.AgreementCoverage "
		"WHERE iArchiveID = ?1 ORDER BY iFromTurn LIMIT ?2;",

		"SELECT iAgreementID, szKindKey, iTeamA, iTeamB, iStartTurn, szOriginKey FROM "
		"main.Agreement "
		"WHERE iArchiveID = ?1 ORDER BY iAgreementID LIMIT ?2;",

		"SELECT iIdentityID, iAgreementID, iTurn, iParticipantA, iParticipantB, "
		"iPersonalitiesBefore FROM main.AgreementIdentity "
		"WHERE iArchiveID = ?1 ORDER BY iIdentityID LIMIT ?2;",

		"SELECT iAgreementID, iEndTurn, szEndKey FROM main.AgreementEnd "
		"WHERE iArchiveID = ?1 ORDER BY iAgreementID LIMIT ?2;"
	};
	const int iNumRecordHash3Extra = static_cast<int>(sizeof(aRecordHash3Extra) /
			sizeof(aRecordHash3Extra[0]));

	// XANA: 12-23-2026 The reader of the seed (Claude)
	/*	What CvDatabaseManager::readSeed asks of the file, for the seed of
		a new game. Plain reads in the order of a key, each of one game
		(?1 is its iArchiveID) but for the first two: the sums and the rules
		are in the DLL's own code, where every cell is judged before it
		counts. No statement here writes, and none needs a temporary table.

		The games that can count: those of the mod (?1, iModID) and the
		ruleset (?2) of the new game, the newest first, without the new
		game itself (?3: its game ID; a game is not in the file before its
		ending, but a regenerated map must not meet its own past), and no
		more than ?4. A game without settings has no mod ID and is not
		among them.
		Each of the three cells is compared only once its type is known
		and, for a text, its length in bytes: CASE takes its conditions in
		their order, and neither typeof nor octet_length loads the value.
		A cell too long to load then costs the reader that game and not
		the file. (A game ID that cannot be compared leaves the game among
		the others; its record hash settles it.) */
	const char* const szSeedCandidates =
			"SELECT iArchiveID FROM main.Game "
			"WHERE CASE WHEN typeof(iModID) = 'integer' THEN iModID = ?1 ELSE 0 END "
			"AND CASE WHEN typeof(szRulesetKey) = 'text' "
			"AND octet_length(szRulesetKey) <= 255 THEN szRulesetKey = ?2 ELSE 0 END "
			"AND CASE WHEN typeof(szGameID) = 'text' "
			"AND octet_length(szGameID) <= 255 THEN szGameID IS NOT ?3 ELSE 1 END "
			"ORDER BY iArchiveID DESC LIMIT ?4;";
	// How many such games the file has, whatever their number
	const char* const szSeedCount =
			"SELECT count(*) FROM main.Game "
			"WHERE CASE WHEN typeof(iModID) = 'integer' THEN iModID = ?1 ELSE 0 END "
			"AND CASE WHEN typeof(szRulesetKey) = 'text' "
			"AND octet_length(szRulesetKey) <= 255 THEN szRulesetKey = ?2 ELSE 0 END "
			"AND CASE WHEN typeof(szGameID) = 'text' "
			"AND octet_length(szGameID) <= 255 THEN szGameID IS NOT ?3 ELSE 1 END;";
	// The game's row
	const char* const szSeedGame =
			"SELECT iStartTurn, iEndTurn, szEndKey, szVictoryKey, "
			"iWinnerParticipantID, szSeries, szSeason FROM main.Game "
			"WHERE iArchiveID = ?1;";
	/*	How many of its upgrade rows say that it began under a schema
		version that recorded too little (below 3), or say nothing that can
		be read */
	const char* const szSeedOld =
			"SELECT count(*) FROM main.SchemaUpgrade WHERE iArchiveID = ?1 "
			"AND (typeof(iFromVersion) <> 'integer' OR iFromVersion < 3);";
	// The victories that were enabled
	const char* const szSeedVictories =
			"SELECT szVictoryKey FROM main.GameVictory "
			"WHERE iArchiveID = ?1 ORDER BY iVictoryID;";
	const char* const szSeedParticipants =
			"SELECT iParticipantID, iPlayerID, szLeaderKey, szCivKey, iTurnJoined, "
			"bAlive, iScore, iTeamLeaderParticipantID FROM main.Participant "
			"WHERE iArchiveID = ?1 ORDER BY iParticipantID;";
	const char* const szSeedPersonalities =
			"SELECT iPersonalityID, iParticipantID, szLeaderKey, szPersonalityKey "
			"FROM main.ParticipantPersonality "
			"WHERE iArchiveID = ?1 ORDER BY iPersonalityID;";
	const char* const szSeedControls =
			"SELECT iParticipantID, iTurn, szControlKey FROM main.ParticipantControl "
			"WHERE iArchiveID = ?1 ORDER BY iControlID;";
	const char* const szSeedContacts =
			"SELECT iParticipantID, iOtherParticipantID, bInheritedWar "
			"FROM main.Contact "
			"WHERE iArchiveID = ?1 ORDER BY iParticipantID, iOtherParticipantID;";
	const char* const szSeedWars =
			"SELECT iDeclarerParticipantID, iTargetParticipantID, szCauseKey, "
			"szWarPlanKey, iDeclarerUtility, iDeclarerBaseUtility, iTargetUtility, "
			"iTargetBaseUtility, iAgainstParticipantID, iDeclarerPersonalityID, "
			"iAgainstPersonalityID, szEndKey, iLoserParticipantID FROM main.War "
			"WHERE iArchiveID = ?1 ORDER BY iWarID;";
	const char* const szSeedEliminations =
			"SELECT iParticipantID, iTurn, szCauseKey, iTakerParticipantID "
			"FROM main.Elimination "
			"WHERE iArchiveID = ?1 ORDER BY iEliminationID;";
	// Read the extra column only when covered by the stored record hash.
	const char* const szSeedWars2 =
			"SELECT iDeclarerParticipantID, iTargetParticipantID, szCauseKey, "
			"szWarPlanKey, iDeclarerUtility, iDeclarerBaseUtility, iTargetUtility, "
			"iTargetBaseUtility, iAgainstParticipantID, iDeclarerPersonalityID, "
			"iAgainstPersonalityID, szEndKey, iLoserParticipantID, "
			"iPersonalitiesBefore FROM main.War "
			"WHERE iArchiveID = ?1 ORDER BY iWarID;";
	const char* const szSeedEliminations2 =
			"SELECT iParticipantID, iTurn, szCauseKey, iTakerParticipantID, iPersonalitiesBefore "
			"FROM main.Elimination "
			"WHERE iArchiveID = ?1 ORDER BY iEliminationID;";
	// XANA: 12-23-2026 The reader of the seed (Claude)
}
// XANA: 12-21-2026 The archive file: its tables, the copy of a game, the record hash (Claude)

#endif // CV_ARCHIVE_DATABASE_SCHEMA_H
