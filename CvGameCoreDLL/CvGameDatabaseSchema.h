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
			does at the turn limit under AI Auto Play, or under Autorun.
			XANA: 12-21-2026 (Claude) A victory under AI Auto Play is 0: the
			Auto Play script ends Auto Play in the victory event, before
			CvGame::setWinner chooses the game's new state. The column does
			not mark games of Auto Play; ParticipantEnd.bAutoPlay does.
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

		// XANA: 12-21-2026 Schema version 3 of the game's database (Claude)
		/*	Version 3, December 2026. Twelve tables for what the cross-save
			file is to hold of a game (docs/SQLiteGameDatabase.md, Round 2,
			stage 2). No ALTER TABLE: what is new has tables of its own, so
			that a missing row means "not recorded".

			How the game was set up: exactly one row, written when the game
			has been registered (CvGame::recordSettings). A savegame from
			before version 3 gets it when it is loaded, with the settings as
			they are then.
			iModID is the XML define SAVE_VERSION, by which replays tell mods
			apart; szModName is the mod's folder on this machine (printable
			ASCII, a question mark for any other byte).
			szSeries and szSeason are the XML defines SQL_ARCHIVE_SERIES and
			SQL_ARCHIVE_SEASON: two labels for whoever reads the cross-save
			file, NULL for none. The DLL reads neither.
			The keys are XML type keys; NULL where the game has no such type
			or its key is not one that a command takes.
			szMapScriptName: the file name of the map script or scenario.
			iMaxTurns: 0 for no turn limit.
			bUWAI: whether UWAI was in charge of the AI's wars
			(UWAI::isEnabled). Without it no war has a utility. The option
			list does not tell: the DLL switches GAMEOPTION_AGGRESSIVE_AI on
			whenever UWAI is in charge. (It allows NULL because a second
			command sets it: the first has its eight values.)
			iMajorCivsAtStart: the participants without a parent that joined
			on the first turn on which anyone joined.
			No CHECK on the texts: the commands store an empty text as NULL. */
		{ 3, "CREATE TABLE GameSettings ("
				"iSingleton INTEGER NOT NULL PRIMARY KEY CHECK (iSingleton = 1) "
					"REFERENCES Game (iSingleton), "
				"iModID INTEGER NOT NULL, "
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
				"iStartYear INTEGER NOT NULL, "
				"szMapScriptName TEXT, "
				"iMapWidth INTEGER NOT NULL, "
				"iMapHeight INTEGER NOT NULL, "
				"iMaxTurns INTEGER NOT NULL, "
				"bScenario INTEGER NOT NULL CHECK (bScenario IN (0, 1)), "
				"bUWAI INTEGER CHECK (bUWAI IN (0, 1)), "
				"iMajorCivsAtStart INTEGER NOT NULL CHECK (iMajorCivsAtStart >= 0)"
			") STRICT;" },

		/*	The game options that were on and the victories that were valid
			when the settings were written: one row each, in the order of
			the XML (the IDs count from 0). GAMEOPTION_AGGRESSIVE_AI is in
			the list whenever UWAI is in charge: the DLL switches it on then. */
		{ 3, "CREATE TABLE GameOption ("
				"iOptionID INTEGER NOT NULL PRIMARY KEY, "
				"szOptionKey TEXT NOT NULL CHECK (length(szOptionKey) > 0)"
			") STRICT;" },
		{ 3, "CREATE TABLE GameVictory ("
				"iVictoryID INTEGER NOT NULL PRIMARY KEY, "
				"szVictoryKey TEXT NOT NULL CHECK (length(szVictoryKey) > 0)"
			") STRICT;" },

		/*	What a participant's leader and civilization are called: the
			XML description of the leader and the short description of the
			civilization, in the language of the game when the row was
			written, as UTF-8. Not a name that a player typed. For display
			only: SQL and the AI match on the keys in table Participant.
			NULL for a key that the XML did not know when the row was written. */
		{ 3, "CREATE TABLE ParticipantName ("
				"iParticipantID INTEGER NOT NULL PRIMARY KEY "
					"REFERENCES Participant (iParticipantID), "
				"szLeaderName TEXT, "
				"szCivName TEXT"
			") STRICT;" },

		/*	Whose face and whose personality a participant has, and since
			when: one row when the participant joins, with the turn of
			joining, and one at each later change of either, with the turn
			of the change. iPersonalityID counts from 0 in the order of
			writing: the row of a participant with the highest ID is what
			holds now, and two changes on one turn keep their order. Table
			WarEvaluation names the row that held when a war was weighed.
			iWarsBefore: the number of rows in table War when this row was
			written. A war with an iWarID below it was recorded before this
			row, any other war after it; a turn number alone cannot order a
			change and a declaration of the same turn.
			szLeaderKey: the XML type key of the leader head at that moment
			(CvPlayer::getLeaderType). Table Participant keeps the leader
			that the participant joined with; code can change the leader
			in place later (CvPlayer::changeLeader).
			szPersonalityKey: the XML type key of the leader whose
			personality the AI has (CvPlayer::getPersonalityType). The same
			leader, unless the Random Personalities option or code that
			sets a personality says otherwise.
			NULL: no type key that a command takes.
			A participant of a savegame from before version 3 has its first
			row from the turn on which that savegame was loaded (table
			SchemaUpgrade has that turn), and none if its slot had passed
			to another participant by then or the game had ended. */
		{ 3, "CREATE TABLE ParticipantPersonality ("
				"iPersonalityID INTEGER NOT NULL PRIMARY KEY, "
				"iParticipantID INTEGER NOT NULL REFERENCES Participant (iParticipantID), "
				"iTurn INTEGER NOT NULL CHECK (iTurn >= 0), "
				"iWarsBefore INTEGER NOT NULL CHECK (iWarsBefore >= 0), "
				"szLeaderKey TEXT CHECK (length(szLeaderKey) > 0), "
				"szPersonalityKey TEXT CHECK (length(szPersonalityKey) > 0)"
			") STRICT;" },

		/*	Who plays a participant, and since when. szControlKey: HUMAN (a
			person), AUTOPLAY (the human's player while AI Auto Play runs
			it, CvPlayer::isHumanDisabled) or AI.
			One row when the participant joins, unless the AI plays it, and
			one at each change, with the turn of the change: a participant
			without a row has been played by the AI all along.
			iControlID counts from 0 in the order of writing; the row of a
			participant with the highest ID is what holds now. Two rows of
			one participant on one turn are a span of no turns (Auto Play
			that was started on the game's first turn).
			iWarsBefore: as in table ParticipantPersonality.
			A participant of a savegame from before version 3 has its first
			row, if it was alive and the AI did not play it then, from the
			turn on which that savegame was loaded (none if the game had
			ended by then);
			Participant.bHumanAtJoin is all that is known of the time before.
			XANA: 12-21-2026 (Claude) A load can be a change: a savegame
			that was written while AI Auto Play ran is loaded with Auto
			Play off (the game does not save that flag). That change has
			its row, HUMAN with the savegame's turn, written when the
			savegame has been read (CvGame::completeDatabase). It is the
			one command that a load adds to a savegame of this version
			which lacks nothing. (A Rise & Fall game that is loaded into a
			retirement goes on under Auto Play: no change, no row.)
			(ParticipantEnd.bAutoPlay has what held when the game ended.) */
		{ 3, "CREATE TABLE ParticipantControl ("
				"iControlID INTEGER NOT NULL PRIMARY KEY, "
				"iParticipantID INTEGER NOT NULL REFERENCES Participant (iParticipantID), "
				"iTurn INTEGER NOT NULL CHECK (iTurn >= 0), "
				"iWarsBefore INTEGER NOT NULL CHECK (iWarsBefore >= 0), "
				"szControlKey TEXT NOT NULL CHECK (length(szControlKey) > 0)"
			") STRICT;" },

		/*	The first contact of two participants: one row per pair, written
			when their teams meet (CvTeam::meet), for the leaders of the two
			teams at that moment. Major civs only. The participant with the
			lower ID comes first, so that a pair has one spelling and its
			primary key allows one row.
			iTurn is the turn that the game itself keeps for the contact
			(CvTeam::getHasMetTurn). Contacts that were made while nothing
			recorded (the game's setup, a savegame from before this table) are
			written later with that turn; for a contact of the setup it can lie
			before Game.iStartTurn and before the two iTurnJoined.
			bInheritedWar is 1 only on a row that was written later in that
			way, if the two teams were at war then and table War had no open
			row for the war (a scenario's war, a war of the setup, a war from
			before table War): that pair did not "meet and stay at peace",
			and nothing else is known about its war. 0 on every row that was
			written when the two met. */
		{ 3, "CREATE TABLE Contact ("
				"iParticipantID INTEGER NOT NULL REFERENCES Participant (iParticipantID), "
				"iOtherParticipantID INTEGER NOT NULL REFERENCES Participant (iParticipantID) "
					"CHECK (iOtherParticipantID > iParticipantID), "
				"iTurn INTEGER NOT NULL CHECK (iTurn >= 0), "
				"bInheritedWar INTEGER NOT NULL CHECK (bInheritedWar IN (0, 1)), "
				"PRIMARY KEY (iParticipantID, iOtherParticipantID)"
			") STRICT;" },

		/*	Whom the two utilities of a war are about (table War,
			iDeclarerUtility and iTargetUtility), for each war that has one:
			the participant that led the team which the declarer was weighed
			against, and whose own value the target's column holds. That is
			the leader of the target's master if the target was a vassal,
			and else the target's leader, as in the war's own row.
			The two base utilities are the same two values without what an
			aspect that reads the cross-save file adds to them. No aspect of
			this DLL reads it, so they equal the two in table War; NULL
			where a side has no value.
			iDeclarerPersonalityID and iAgainstPersonalityID: the rows of
			table ParticipantPersonality that held, when the two values were
			computed, for the leader of the declaring team and for the
			participant named here. That is before the declaration: a
			personality that changes later on the same turn has a row with
			a higher ID. NULL: no row at that moment.
			A war without a row here has no utility, or was recorded before
			version 3: its utilities were weighed against the target's
			master as well, but the record does not say who that was. */
		{ 3, "CREATE TABLE WarEvaluation ("
				"iWarID INTEGER NOT NULL PRIMARY KEY REFERENCES War (iWarID), "
				"iAgainstParticipantID INTEGER NOT NULL REFERENCES Participant (iParticipantID), "
				"iDeclarerBaseUtility INTEGER, "
				"iTargetBaseUtility INTEGER, "
				"iDeclarerPersonalityID INTEGER "
					"REFERENCES ParticipantPersonality (iPersonalityID), "
				"iAgainstPersonalityID INTEGER "
					"REFERENCES ParticipantPersonality (iPersonalityID)"
			") STRICT;" },

		/*	A working table, not for the cross-save file: the last time a
			participant lost its last city through a change of owner. One
			row per participant; a newer loss replaces the older one. The
			death that follows takes its cause and its taker from here
			(table Elimination). It can be noticed a turn later, with a
			savegame in between; hence a table and not a variable.
			szCauseKey: CONQUERED or CEDED. iTakerParticipantID: who got the
			city; NULL if not a participant (the barbarians, a minor civ). */
		{ 3, "CREATE TABLE LastCityLoss ("
				"iParticipantID INTEGER NOT NULL PRIMARY KEY REFERENCES Participant (iParticipantID), "
				"iTurn INTEGER NOT NULL CHECK (iTurn >= 0), "
				"szCauseKey TEXT NOT NULL CHECK (length(szCauseKey) > 0), "
				"iTakerParticipantID INTEGER REFERENCES Participant (iParticipantID) "
					"CHECK (iTakerParticipantID <> iParticipantID)"
			") STRICT;" },

		/*	One row per death of a participant; one that is brought back to
			life and dies again has two. iEliminationID counts from 0 in the
			order of writing.
			szCauseKey: CONQUERED (its last city was taken by conquest),
			CEDED (its last city left by a culture flip, a trade or a peace
			deal), both with iTakerParticipantID if a participant got that
			city; OTHER (no change of owner caused the death, or the
			participant still had a city).
			iScore: the score that the game had stored for it at that
			moment (CvGame::getPlayerScore); a dead player's score is 0
			afterwards.
			bConfirmed: 1 for a death that the game has declared
			(CvPlayer::setAlive). 0 for a row that was written with the
			game's ending, for a participant without a city that the game
			had not declared dead by then. */
		{ 3, "CREATE TABLE Elimination ("
				"iEliminationID INTEGER NOT NULL PRIMARY KEY, "
				"iTurn INTEGER NOT NULL CHECK (iTurn >= 0), "
				"iParticipantID INTEGER NOT NULL REFERENCES Participant (iParticipantID), "
				"szCauseKey TEXT NOT NULL CHECK (length(szCauseKey) > 0), "
				"iTakerParticipantID INTEGER REFERENCES Participant (iParticipantID) "
					"CHECK (iTakerParticipantID <> iParticipantID), "
				"iScore INTEGER, "
				"bConfirmed INTEGER NOT NULL CHECK (bConfirmed IN (0, 1))"
			") STRICT;" },

		/*	What each participant had when the game ended: one row per row
			of table Participant, written with the ending (table GameEnd).
			iScore: the score that the game had stored (CvGame::getPlayerScore),
			0 for a dead player. bAlive: whether its player was alive.
			iTeamLeaderParticipantID: the leader of its team at that moment,
			so that every member of a winning team can be counted.
			bAutoPlay: its slot was the human's and AI Auto Play was running
			it (CvPlayer::isHumanDisabled), as noted just before the victory
			was reported.
			A participant whose slot had passed to a later participant has
			score 0, bAlive 0 and NULL in the last two columns. */
		{ 3, "CREATE TABLE ParticipantEnd ("
				"iParticipantID INTEGER NOT NULL PRIMARY KEY REFERENCES Participant (iParticipantID), "
				"iScore INTEGER NOT NULL, "
				"bAlive INTEGER NOT NULL CHECK (bAlive IN (0, 1)), "
				"iTeamLeaderParticipantID INTEGER REFERENCES Participant (iParticipantID), "
				"bAutoPlay INTEGER CHECK (bAutoPlay IN (0, 1))"
			") STRICT;" },

		/*	One row for each time a savegame of an older schema version was
			loaded and upgraded: from which version, to which, and the turn
			of that savegame. What the older version did not record is
			missing in this game up to that turn. A game without a row has
			been recorded under one schema version from its start. A row
			does not say that the game began under iFromVersion: a DLL from
			before version 3 upgraded savegames without a note.
			At most one upgrade leads to a version: iToVersion is the key. */
		{ 3, "CREATE TABLE SchemaUpgrade ("
				"iFromVersion INTEGER NOT NULL "
					"CHECK (iFromVersion >= 1 AND iFromVersion < iToVersion), "
				"iToVersion INTEGER NOT NULL PRIMARY KEY, "
				"iTurn INTEGER NOT NULL CHECK (iTurn >= 0)"
			") STRICT;" },
		// XANA: 12-21-2026 Schema version 3 of the game's database (Claude)

		// XANA: 12-22-2026 Last-city losses across revivals (ChatGPT)
		/*	Elimination IDs start at zero and are never reused. A loss
			remembers the next ID at the moment it happened. A death
			of that participant at or above this ID closes that life.
			For version 3, carry forward only notes with no death of
			that participant on or after the loss turn. With equal
			turns there is no way to tell which happened first. Leave
			ambiguous or spent notes NULL until a new loss replaces them. */
		{ 4, "ALTER TABLE LastCityLoss ADD COLUMN iEliminationsBefore "
				"INTEGER CHECK (iEliminationsBefore >= 0);" },
		{ 4, "UPDATE LastCityLoss SET iEliminationsBefore = "
				"(SELECT count(*) FROM Elimination) "
				"WHERE NOT EXISTS (SELECT 1 FROM Elimination "
				"WHERE Elimination.iParticipantID = LastCityLoss.iParticipantID "
				"AND Elimination.iTurn >= LastCityLoss.iTurn);" },
		// XANA: 12-22-2026 Last-city losses across revivals (ChatGPT)

		// XANA: 12-23-2026 The seed in the game's database (Claude)
		/*	Version 5, December 2026: the seed.

			A summary of past games, which a new single-player game copies
			out of the cross-save file once, when it has been set up
			(CvGame::seedFromArchive; docs/SQLiteGameDatabase.md). From then
			on it is part of the savegame, and the file is not asked again
			for this game: a reload gives the same game, whatever has been
			archived meanwhile. Nothing here is ever copied into the file.
			A savegame from before version 5 has these tables empty.

			SeedInfo: one row once the game has asked for its seed, also if
			it got none. szStateKey: SEEDED; OFF (the XML asks for no
			seed); NO_FILE; EMPTY (the file has no game that counts);
			REFUSED (the file could not be used; the log says why); FAILED
			(the rows could not be written). No row: the game was set up
			before version 5. iSeedVersion says by which rules the rows were
			summed (SQL_SEED_VERSION). iGamesAsked is the N of the window
			(-1: every game), iMinTurns the length up to which a game is
			passed over. Of the games of this mod and ruleset in the file,
			iGamesSeen were looked at, iGamesInHistory passed every check,
			iGamesUsed of those are the window (the newest N), and the
			others were left out: iGamesChanged (their record hash or a
			cell is not as it was written), iGamesShort, iGamesOld (begun
			under a schema version that recorded too little). iGamesBeyond
			more games of this mod and ruleset are in the file and were
			not looked at, being older than the newest five thousand. */
		{ 5, "CREATE TABLE SeedInfo ("
				"iSingleton INTEGER NOT NULL PRIMARY KEY CHECK (iSingleton = 1), "
				"szStateKey TEXT NOT NULL CHECK (length(szStateKey) > 0), "
				"iSeedVersion INTEGER NOT NULL CHECK (iSeedVersion >= 1), "
				"iGamesAsked INTEGER NOT NULL CHECK (iGamesAsked >= -1), "
				"iMinTurns INTEGER NOT NULL CHECK (iMinTurns >= 0), "
				"iGamesSeen INTEGER NOT NULL DEFAULT 0, "
				"iGamesInHistory INTEGER NOT NULL DEFAULT 0, "
				"iGamesUsed INTEGER NOT NULL DEFAULT 0, "
				"iGamesChanged INTEGER NOT NULL DEFAULT 0, "
				"iGamesShort INTEGER NOT NULL DEFAULT 0, "
				"iGamesOld INTEGER NOT NULL DEFAULT 0, "
				"iGamesBeyond INTEGER NOT NULL DEFAULT 0"
			") STRICT;" },

		/*	The series and season labels that past games were started with
			(GameSettings.szSeries and szSeason of those games), one row for
			each pair of labels that table SeedVictory names. NULL: the
			game had no such label. */
		{ 5, "CREATE TABLE SeedLabel ("
				"iSeedLabelID INTEGER NOT NULL PRIMARY KEY CHECK (iSeedLabelID >= 0), "
				"szSeries TEXT, "
				"szSeason TEXT"
			") STRICT;" },

		/*	Whom the rows of the seed are about: a leader head with a
			personality, played in one of three ways. One row for each that
			the games of the window or of the victory history have.
			szLeaderKey and szPersonalityKey are XML type keys, as table
			ParticipantPersonality of the past games had them (NULL: that
			game recorded no personality). szPlayedKey says who played the
			participants that the row counts: PLAYER (a person, for at
			least nine tenths of the turns that the participant was in its
			game), AI (a person for at most one tenth), MIXED (between).
			The numbers are sums over the games of the window, as the
			docs' query "leaders" defines them: participants, wins, deaths,
			last cities taken by conquest, the scores of those alive at the
			ending with their number, the turns that a person played them
			and that the AI did, wars declared and received by cause, wars
			won and lost, and the four utility sums with the numbers of
			wars that had a value. A sum means something only where its
			count is above 0. A row can have no appearance: a leader head
			or personality that a participant had when it declared a war
			and no longer had at the ending. */
		{ 5, "CREATE TABLE SeedLeader ("
				"iSeedLeaderID INTEGER NOT NULL PRIMARY KEY CHECK (iSeedLeaderID >= 0), "
				"szLeaderKey TEXT NOT NULL CHECK (length(szLeaderKey) > 0), "
				"szPersonalityKey TEXT CHECK (length(szPersonalityKey) > 0), "
				"szPlayedKey TEXT NOT NULL CHECK (length(szPlayedKey) > 0), "
				"iAppearances INTEGER NOT NULL DEFAULT 0, "
				"iWins INTEGER NOT NULL DEFAULT 0, "
				"iEliminations INTEGER NOT NULL DEFAULT 0, "
				"iConquests INTEGER NOT NULL DEFAULT 0, "
				"iScoreSum INTEGER NOT NULL DEFAULT 0, "
				"iScoreCount INTEGER NOT NULL DEFAULT 0, "
				"iTurnsPlayer INTEGER NOT NULL DEFAULT 0, "
				"iTurnsAI INTEGER NOT NULL DEFAULT 0, "
				"iDeclaredDirect INTEGER NOT NULL DEFAULT 0, "
				"iDeclaredHired INTEGER NOT NULL DEFAULT 0, "
				"iDeclaredOther INTEGER NOT NULL DEFAULT 0, "
				"iReceivedDirect INTEGER NOT NULL DEFAULT 0, "
				"iReceivedHired INTEGER NOT NULL DEFAULT 0, "
				"iReceivedOther INTEGER NOT NULL DEFAULT 0, "
				"iWarsWon INTEGER NOT NULL DEFAULT 0, "
				"iWarsLost INTEGER NOT NULL DEFAULT 0, "
				"iDeclarerUtilitySum INTEGER NOT NULL DEFAULT 0, "
				"iDeclarerUtilityCount INTEGER NOT NULL DEFAULT 0, "
				"iDeclarerBaseSum INTEGER NOT NULL DEFAULT 0, "
				"iDeclarerBaseCount INTEGER NOT NULL DEFAULT 0, "
				"iTargetUtilitySum INTEGER NOT NULL DEFAULT 0, "
				"iTargetUtilityCount INTEGER NOT NULL DEFAULT 0, "
				"iTargetBaseSum INTEGER NOT NULL DEFAULT 0, "
				"iTargetBaseCount INTEGER NOT NULL DEFAULT 0"
			") STRICT;" },
		// (for a reader that knows the keys and wants the row)
		{ 5, "CREATE INDEX SeedLeaderKey ON SeedLeader "
				"(szLeaderKey, szPersonalityKey, szPlayedKey);" },

		/*	What the first of two rows of SeedLeader did to the second, and
			with it, in the games of the window: one row for each ordered
			pair that met or was at war in at least one of them. The games
			that both took part in, and those in which they met; the wars
			that the first declared on the second, by cause; the wars that
			ended with the second capitulating to the first; the deaths of
			the second whose last city the first took by conquest; and the
			utility sums of the first one's declarations that were weighed
			against the second (the target, or the target's master).
			iVoteSum and iVoteCount: one vote of the first about the second
			for each game in which the first was played by the AI. The vote
			is the mean base utility of its own DIRECT declarations with the
			war plan LIMITED or TOTAL that were weighed against the second,
			rounded to a whole number, a half away from zero, and limited
			to 50 either way; 0 if the two met and were never at war; and
			no vote if they were at war without such a declaration or never
			met. */
		{ 5, "CREATE TABLE SeedPair ("
				"iSeedLeaderID INTEGER NOT NULL REFERENCES SeedLeader (iSeedLeaderID), "
				"iOtherSeedLeaderID INTEGER NOT NULL REFERENCES SeedLeader (iSeedLeaderID), "
				"iGamesTogether INTEGER NOT NULL DEFAULT 0, "
				"iGamesMet INTEGER NOT NULL DEFAULT 0, "
				"iWarsDirect INTEGER NOT NULL DEFAULT 0, "
				"iWarsHired INTEGER NOT NULL DEFAULT 0, "
				"iWarsOther INTEGER NOT NULL DEFAULT 0, "
				"iCapitulations INTEGER NOT NULL DEFAULT 0, "
				"iConquests INTEGER NOT NULL DEFAULT 0, "
				"iVoteSum INTEGER NOT NULL DEFAULT 0, "
				"iVoteCount INTEGER NOT NULL DEFAULT 0, "
				"iDeclarerUtilitySum INTEGER NOT NULL DEFAULT 0, "
				"iDeclarerUtilityCount INTEGER NOT NULL DEFAULT 0, "
				"iDeclarerBaseSum INTEGER NOT NULL DEFAULT 0, "
				"iDeclarerBaseCount INTEGER NOT NULL DEFAULT 0, "
				"iTargetUtilitySum INTEGER NOT NULL DEFAULT 0, "
				"iTargetUtilityCount INTEGER NOT NULL DEFAULT 0, "
				"iTargetBaseSum INTEGER NOT NULL DEFAULT 0, "
				"iTargetBaseCount INTEGER NOT NULL DEFAULT 0, "
				"PRIMARY KEY (iSeedLeaderID, iOtherSeedLeaderID)"
			") STRICT, WITHOUT ROWID;" },

		/*	The victories of past games: for a row of SeedLeader as the
			leader of a civilization (szCivKey), in the games that were
			started with one pair of labels, and for one kind of victory
			(szVictoryKey, an XML type key): in how many games that victory
			was enabled while it took part, how many of those games were
			retired, and how many it won by that victory (as the winner or
			as a living member of the winner's team). iWinsUnverified: games
			that it won by a victory which the game had not listed as
			enabled. Over every game of the file that passed the checks,
			not only the window: a win does not drop out because newer
			games exist. */
		{ 5, "CREATE TABLE SeedVictory ("
				"iSeedLeaderID INTEGER NOT NULL REFERENCES SeedLeader (iSeedLeaderID), "
				"iSeedLabelID INTEGER NOT NULL REFERENCES SeedLabel (iSeedLabelID), "
				"szCivKey TEXT NOT NULL CHECK (length(szCivKey) > 0), "
				"szVictoryKey TEXT NOT NULL CHECK (length(szVictoryKey) > 0), "
				"iGamesEnabled INTEGER NOT NULL DEFAULT 0, "
				"iGamesRetired INTEGER NOT NULL DEFAULT 0, "
				"iWins INTEGER NOT NULL DEFAULT 0, "
				"iWinsUnverified INTEGER NOT NULL DEFAULT 0, "
				"PRIMARY KEY (iSeedLeaderID, iSeedLabelID, szCivKey, szVictoryKey)"
			") STRICT, WITHOUT ROWID;" },

		// How the games of the window ended: the number of games per kind of ending
		{ 5, "CREATE TABLE SeedEnding ("
				"szEndKey TEXT NOT NULL PRIMARY KEY CHECK (length(szEndKey) > 0), "
				"iGames INTEGER NOT NULL CHECK (iGames > 0)"
			") STRICT, WITHOUT ROWID;" },
		// XANA: 12-23-2026 The seed in the game's database (Claude)

		// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
		/*	Version 6. The games that the leader rows, the pairs and the
			endings of a seed are about are those of the new game's own
			labels: szScopeKey says how far that was taken. SEASON: the
			games with its series and its season (a game without labels:
			the games without labels). SERIES: the games with its series,
			of any season. ALL: every game of the mod and ruleset, which
			is what a seed of version 5 was summed from; hence the
			default. iGamesOutside: the games that passed every check, and
			are in the victory history, but have other labels. (The
			victory rows are of every game, apart by their labels, in any
			case.) */
		{ 6, "ALTER TABLE SeedInfo ADD COLUMN szScopeKey TEXT NOT NULL DEFAULT 'ALL' "
				"CHECK (length(szScopeKey) > 0);" },
		{ 6, "ALTER TABLE SeedInfo ADD COLUMN iGamesOutside INTEGER NOT NULL DEFAULT 0;" },
		// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)

		/*	Version 7. Both sides have the personality that their newest row
			with iPersonalityID < iPersonalitiesBefore records. The count
			is taken at surrender or capture, even when the loser or the
			death is recorded later. NULL leaves old events and pending
			losses on their original attribution rules. Zero means there
			is no usable evidence, including a war with a replaced party. */
		{ 7, "ALTER TABLE War ADD COLUMN iPersonalitiesBefore "
				"INTEGER CHECK (iPersonalitiesBefore >= 0);" },
		{ 7, "ALTER TABLE LastCityLoss ADD COLUMN iPersonalitiesBefore "
				"INTEGER CHECK (iPersonalitiesBefore >= 0);" },
		{ 7, "ALTER TABLE Elimination ADD COLUMN iPersonalitiesBefore "
				"INTEGER CHECK (iPersonalitiesBefore >= 0);" },

		// v8. No coverage row means no observation. A resumed older game
		// starts here, never at its original start or first contact.
		{ 8, "CREATE TABLE AgreementCoverage ("
				"iSingleton INTEGER NOT NULL PRIMARY KEY REFERENCES Game (iSingleton), "
				"iFromTurn INTEGER NOT NULL CHECK (iFromTurn >= 0), "
				"szSourceKey TEXT NOT NULL CHECK (szSourceKey IN ('NEW_GAME', 'UPGRADE'))"
			") STRICT;" },

		// One interval per mutual team state, independent of deal count.
		{ 8, "CREATE TABLE Agreement ("
				"iAgreementID INTEGER NOT NULL PRIMARY KEY, "
				"szKindKey TEXT NOT NULL CHECK (szKindKey IN ('OPEN_BORDERS', 'DEFENSIVE_PACT')), "
				"iTeamA INTEGER NOT NULL CHECK (iTeamA >= 0), "
				"iTeamB INTEGER NOT NULL CHECK (iTeamB > iTeamA), "
				"iStartTurn INTEGER NOT NULL CHECK (iStartTurn >= 0), "
				"szOriginKey TEXT NOT NULL CHECK (szOriginKey = 'TRANSITION' "
					"OR szOriginKey = 'VOTE' OR szOriginKey = 'SETUP' "
					"OR szOriginKey = 'UPGRADE' OR szOriginKey = 'MERGER')"
			") STRICT;" },
		{ 8, "CREATE INDEX AgreementPair ON Agreement (iTeamA, iTeamB, szKindKey);" },

		// The first row and each subsequent change of representation.
		// Resolve each participant below the exclusive personality boundary.
		{ 8, "CREATE TABLE AgreementIdentity ("
				"iIdentityID INTEGER NOT NULL PRIMARY KEY, "
				"iAgreementID INTEGER NOT NULL REFERENCES Agreement (iAgreementID), "
				"iTurn INTEGER NOT NULL CHECK (iTurn >= 0), "
				"iParticipantA INTEGER REFERENCES Participant (iParticipantID), "
				"iParticipantB INTEGER REFERENCES Participant (iParticipantID), "
				"iPersonalitiesBefore INTEGER NOT NULL CHECK (iPersonalitiesBefore >= 0), "
				"CHECK (iParticipantA <> iParticipantB)"
			") STRICT;" },
		{ 8, "CREATE INDEX AgreementHistory ON AgreementIdentity (iAgreementID);" },

		// Missing end on a completed game means active at GameEnd.iEndTurn.
		{ 8, "CREATE TABLE AgreementEnd ("
				"iAgreementID INTEGER NOT NULL PRIMARY KEY REFERENCES Agreement (iAgreementID), "
				"iEndTurn INTEGER NOT NULL CHECK (iEndTurn >= 0), "
				"szEndKey TEXT NOT NULL CHECK (szEndKey = 'UNKNOWN' OR szEndKey = 'WAR' "
					"OR szEndKey = 'WAR_CASCADE' OR szEndKey = 'VASSALAGE' "
					"OR szEndKey = 'VOTE' OR szEndKey = 'MERGER' OR szEndKey = 'ELIMINATION')"
			") STRICT;" },

		// Steps of later versions go here, after the examples.
	};
	const int iNumSteps = static_cast<int>(sizeof(aSteps) / sizeof(aSteps[0]));
}
// XANA: 12-16-2026 Schema of the per-game database, compiled into the DLL (Claude)

#endif // CV_GAME_DATABASE_SCHEMA_H
