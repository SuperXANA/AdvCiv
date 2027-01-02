// XANA: 12-14-2026 SQL command opcodes for synchronized database writes (Claude)
#include "CvGameCoreDLL.h"
#include "CvSQLCommand.h"
#include "CvDatabaseManager.h"
#include "SQLiteStatement.h"

namespace
{
	/*	The command table: one row per SQLCommandTypes enumerator, in the same
		order. This is the only place where the SQL of a synchronized write is
		spelled out. A row lists the named parameters in the order in which
		callers add the values and in which they are written to a net message.

		XANA: 12-16-2026 (Claude) The first three rows are the game's own.
		The three rows after them are examples, compiled only where
		SQL_EXAMPLE_COMMANDS is defined (the host tests). They assume

			CREATE TABLE LeaderNotes (
				iPlayerID INTEGER NOT NULL,
				iLeaderID INTEGER NOT NULL,
				iTurn INTEGER NOT NULL,
				szNote TEXT NOT NULL,
				PRIMARY KEY (iPlayerID, iLeaderID));
			CREATE TABLE WarHistory (
				iWarID INTEGER PRIMARY KEY,
				iTurn INTEGER NOT NULL,
				iAggressorLeaderID INTEGER NOT NULL,
				iTargetLeaderID INTEGER NOT NULL);

		(tests/fixtures/sqlite/net_command_example.sql, and the same in
		CvGameDatabaseSchema.h under SQL_EXAMPLE_COMMANDS). */
	const SQLCommandInfo g_aSQLCommands[] =
	{
		// XANA: 12-16-2026 Per-game database in the savegame (Claude)
		/*	Tables Game and Participant (CvGameDatabaseSchema.h). Participants
			may not arrive from the network: every machine reaches the
			calling code by itself. */
		// SQLCOMMAND_GAME_REGISTER
		/*	XANA: 01-02-2027 (Claude) From the network too: all machines need the
			same ID, which the host makes. One of the two commands that may
			travel; CvNetSQLCommand::Execute hands both to CvGame, which looks
			at the sender and at the values (CvGame::registerFromNetwork and
			labelFromNetwork). */
		{
			"GameRegister",
			"INSERT INTO Game (iSingleton, szGameID, szRulesetKey, iStartTurn) "
			"VALUES (1, :szGameID, :szRulesetKey, :iStartTurn);",
			true,
			3,
			{
				{ ":szGameID", SQLPARAM_TEXT },
				{ ":szRulesetKey", SQLPARAM_TEXT },
				{ ":iStartTurn", SQLPARAM_INT }
			}
		},
		// SQLCOMMAND_PARTICIPANT_ADD
		/*	Rows are never deleted, so the number of rows is the next ID:
			0, 1, 2, ... in the order of joining, the same on every machine. */
		{
			"ParticipantAdd",
			"INSERT INTO Participant (iParticipantID, iPlayerID, szLeaderKey, "
			"szCivKey, bHumanAtJoin, iGeneration, iTurnJoined) "
			"VALUES ((SELECT count(*) FROM Participant), :iPlayerID, :szLeaderKey, "
			":szCivKey, :bHumanAtJoin, 0, :iTurnJoined);",
			false,
			5,
			{
				{ ":iPlayerID", SQLPARAM_INT },
				{ ":szLeaderKey", SQLPARAM_TEXT },
				{ ":szCivKey", SQLPARAM_TEXT },
				{ ":bHumanAtJoin", SQLPARAM_INT },
				{ ":iTurnJoined", SQLPARAM_INT }
			}
		},
		// SQLCOMMAND_PARTICIPANT_SET_PARENT
		/*	Both players are given as slots; the participant in a slot is the
			one with the highest ID. Without a participant in the parent's
			slot, iGeneration would become NULL and the statement fails. */
		{
			"ParticipantSetParent",
			"UPDATE Participant SET "
			"iParentParticipantID = (SELECT max(iParticipantID) FROM Participant "
			"WHERE iPlayerID = :iParentPlayerID), "
			"iGeneration = 1 + (SELECT iGeneration FROM Participant "
			"WHERE iPlayerID = :iParentPlayerID ORDER BY iParticipantID DESC LIMIT 1) "
			"WHERE iParticipantID = (SELECT max(iParticipantID) FROM Participant "
			"WHERE iPlayerID = :iPlayerID);",
			false,
			2,
			{
				{ ":iPlayerID", SQLPARAM_INT },
				{ ":iParentPlayerID", SQLPARAM_INT }
			}
		},
		// XANA: 12-16-2026 Per-game database in the savegame (Claude)
		// XANA: 12-20-2026 War history in the game's database (Claude)
		// SQLCOMMAND_WAR_ADD
		/*	The next war ID is the number of wars so far. The two sides and
			the sponsor are given as player slots (the leaders of the
			teams); the participant in a slot is the one with the highest
			ID. Without a participant in the declarer's or the target's
			slot the statement fails (NOT NULL): the caller looks first.
			A sponsor slot without a participant (-1: no sponsor) gives
			NULL. Eight values are the most that a command takes. */
		{
			"WarAdd",
			"INSERT INTO War (iWarID, iStartTurn, iDeclarerParticipantID, "
			"iTargetParticipantID, iDeclarerTeamID, iTargetTeamID, szCauseKey, "
			"szWarPlanKey, iSponsorParticipantID) VALUES ("
			"(SELECT count(*) FROM War), :iTurn, "
			"(SELECT max(iParticipantID) FROM Participant "
			"WHERE iPlayerID = :iDeclarerPlayerID), "
			"(SELECT max(iParticipantID) FROM Participant "
			"WHERE iPlayerID = :iTargetPlayerID), "
			":iDeclarerTeamID, :iTargetTeamID, :szCauseKey, :szWarPlanKey, "
			"(SELECT max(iParticipantID) FROM Participant "
			"WHERE iPlayerID = :iSponsorPlayerID));",
			false,
			8,
			{
				{ ":iTurn", SQLPARAM_INT },
				{ ":iDeclarerPlayerID", SQLPARAM_INT },
				{ ":iTargetPlayerID", SQLPARAM_INT },
				{ ":iDeclarerTeamID", SQLPARAM_INT },
				{ ":iTargetTeamID", SQLPARAM_INT },
				{ ":szCauseKey", SQLPARAM_TEXT },
				{ ":szWarPlanKey", SQLPARAM_TEXT },
				{ ":iSponsorPlayerID", SQLPARAM_INT }
			}
		},
		// SQLCOMMAND_WAR_SET_UTILITY
		/*	What the war was worth to each side when it began. A command
			cannot carry NULL: -2147483648 (MIN_INT) stands for "no value"
			and is stored as NULL. */
		{
			"WarSetUtility",
			"UPDATE War SET "
			"iDeclarerUtility = nullif(:iDeclarerUtility, -2147483648), "
			"iTargetUtility = nullif(:iTargetUtility, -2147483648) "
			"WHERE iWarID = :iWarID;",
			false,
			3,
			{
				{ ":iWarID", SQLPARAM_INT },
				{ ":iDeclarerUtility", SQLPARAM_INT },
				{ ":iTargetUtility", SQLPARAM_INT }
			}
		},
		// SQLCOMMAND_WAR_END
		/*	Closes a war that is still running; one that has its end keeps
			it. The loser is given as a team and stored as that team's
			participant in this row; a team that is neither side (-1: no
			loser) gives NULL. */
		{
			"WarEnd",
			"UPDATE War SET iEndTurn = :iTurn, szEndKey = :szEndKey, "
			// Keep the declaration's evaluation intact. A replaced slot no
			// longer identifies a party to this surrender with certainty.
			"iPersonalitiesBefore = CASE WHEN :szEndKey = 'CAPITULATION' THEN "
			"CASE WHEN EXISTS (SELECT 1 FROM Participant AS p "
			"JOIN Participant AS newer ON newer.iPlayerID = p.iPlayerID "
			"WHERE p.iParticipantID = War.iDeclarerParticipantID "
			"AND newer.iParticipantID > p.iParticipantID) "
			"OR EXISTS (SELECT 1 FROM Participant AS p "
			"JOIN Participant AS newer ON newer.iPlayerID = p.iPlayerID "
			"WHERE p.iParticipantID = War.iTargetParticipantID "
			"AND newer.iParticipantID > p.iParticipantID) "
			"THEN 0 ELSE (SELECT count(*) FROM ParticipantPersonality) END END, "
			"iLoserParticipantID = CASE :iLoserTeamID "
			"WHEN iDeclarerTeamID THEN iDeclarerParticipantID "
			"WHEN iTargetTeamID THEN iTargetParticipantID END "
			"WHERE iWarID = :iWarID AND iEndTurn IS NULL;",
			false,
			4,
			{
				{ ":iWarID", SQLPARAM_INT },
				{ ":iTurn", SQLPARAM_INT },
				{ ":szEndKey", SQLPARAM_TEXT },
				{ ":iLoserTeamID", SQLPARAM_INT }
			}
		},
		// SQLCOMMAND_WAR_SET_LOSER
		/*	Names the loser of a war that has ended without one (a
			capitulation: who capitulated is known only after the peace). */
		{
			"WarSetLoser",
			"UPDATE War SET iLoserParticipantID = CASE :iLoserTeamID "
			"WHEN iDeclarerTeamID THEN iDeclarerParticipantID "
			"WHEN iTargetTeamID THEN iTargetParticipantID END "
			"WHERE iWarID = :iWarID AND iEndTurn IS NOT NULL "
			"AND iLoserParticipantID IS NULL;",
			false,
			2,
			{
				{ ":iWarID", SQLPARAM_INT },
				{ ":iLoserTeamID", SQLPARAM_INT }
			}
		},
		// SQLCOMMAND_GAME_END
		/*	The one row of table GameEnd; a second one fails. An empty text
			for the victory (a command cannot carry NULL) is stored as
			NULL, and so is a winner slot without a participant (-1). */
		{
			"GameEnd",
			"INSERT INTO GameEnd (iSingleton, iEndTurn, szEndKey, szVictoryKey, "
			"iWinnerParticipantID, bExtended, iSessions) VALUES ("
			"1, :iTurn, :szEndKey, nullif(:szVictoryKey, ''), "
			"(SELECT max(iParticipantID) FROM Participant "
			"WHERE iPlayerID = :iWinnerPlayerID), :bExtended, :iSessions);",
			false,
			6,
			{
				{ ":iTurn", SQLPARAM_INT },
				{ ":szEndKey", SQLPARAM_TEXT },
				{ ":szVictoryKey", SQLPARAM_TEXT },
				{ ":iWinnerPlayerID", SQLPARAM_INT },
				{ ":bExtended", SQLPARAM_INT },
				{ ":iSessions", SQLPARAM_INT }
			}
		}
		// XANA: 12-20-2026 War history in the game's database (Claude)
		// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
		/*	(Each row from here on has its comma in the line before it, as the
			example rows have: a row that is added later changes no line.) */
		,
		// SQLCOMMAND_SETTINGS_ADD
		/*	The one row of table GameSettings; a second one fails. Eight
			values are the most that a command takes, and two texts the most
			that always fit its 255 bytes: the labels, bUWAI and the type keys
			follow in commands of their own. An empty text is stored as NULL.
			iMajorCivsAtStart is counted here, from the rows of table
			Participant: those without a parent that joined on the first
			turn on which anyone joined. */
		{
			"SettingsAdd",
			"INSERT INTO GameSettings (iSingleton, iModID, szModName, szMapScriptName, "
			"iMapWidth, iMapHeight, iStartYear, iMaxTurns, bScenario, iMajorCivsAtStart) "
			"VALUES (1, :iModID, nullif(:szModName, ''), nullif(:szMapScriptName, ''), "
			":iMapWidth, :iMapHeight, :iStartYear, :iMaxTurns, :bScenario, "
			"(SELECT count(*) FROM Participant WHERE iParentParticipantID IS NULL "
			"AND iTurnJoined = (SELECT min(iTurnJoined) FROM Participant)));",
			false,
			8,
			{
				{ ":iModID", SQLPARAM_INT },
				{ ":szModName", SQLPARAM_TEXT },
				{ ":szMapScriptName", SQLPARAM_TEXT },
				{ ":iMapWidth", SQLPARAM_INT },
				{ ":iMapHeight", SQLPARAM_INT },
				{ ":iStartYear", SQLPARAM_INT },
				{ ":iMaxTurns", SQLPARAM_INT },
				{ ":bScenario", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SETTINGS_SET_LABELS
		/*	The two labels of the settings row, and whether UWAI was in
			charge. The labels are free text and may have been cut, which a
			type key never is; hence not SQLCOMMAND_SETTINGS_SET_KEY. An
			empty label and the word NONE are stored as NULL.
			XANA: 01-02-2027 (Claude) From the network too: the labels of a
			network game are those of the host's XML. */
		{
			"SettingsSetLabels",
			"UPDATE GameSettings SET "
			"szSeries = nullif(nullif(:szSeries, ''), 'NONE'), "
			"szSeason = nullif(nullif(:szSeason, ''), 'NONE'), "
			"bUWAI = :bUWAI;",
			true,
			3,
			{
				{ ":szSeries", SQLPARAM_TEXT },
				{ ":szSeason", SQLPARAM_TEXT },
				{ ":bUWAI", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SETTINGS_SET_KEY
		/*	One type key of the settings row. :iSetting is a
			SQLSettingKeyTypes (CvSQLStructs.h), in the order of the lines
			below. An empty key is stored as NULL. */
		{
			"SettingsSetKey",
			"UPDATE GameSettings SET "
			"szHandicapKey = CASE :iSetting WHEN 0 THEN nullif(:szKey, '') ELSE szHandicapKey END, "
			"szAIHandicapKey = CASE :iSetting WHEN 1 THEN nullif(:szKey, '') ELSE szAIHandicapKey END, "
			"szWorldSizeKey = CASE :iSetting WHEN 2 THEN nullif(:szKey, '') ELSE szWorldSizeKey END, "
			"szClimateKey = CASE :iSetting WHEN 3 THEN nullif(:szKey, '') ELSE szClimateKey END, "
			"szSeaLevelKey = CASE :iSetting WHEN 4 THEN nullif(:szKey, '') ELSE szSeaLevelKey END, "
			"szStartEraKey = CASE :iSetting WHEN 5 THEN nullif(:szKey, '') ELSE szStartEraKey END, "
			"szGameSpeedKey = CASE :iSetting WHEN 6 THEN nullif(:szKey, '') ELSE szGameSpeedKey END, "
			"szCalendarKey = CASE :iSetting WHEN 7 THEN nullif(:szKey, '') ELSE szCalendarKey END;",
			false,
			2,
			{
				{ ":iSetting", SQLPARAM_INT },
				{ ":szKey", SQLPARAM_TEXT }
			}
		}
		,
		// SQLCOMMAND_GAME_OPTION_ADD
		// The next row of the list: rows are never deleted, so their number is the next ID
		{
			"GameOptionAdd",
			"INSERT INTO GameOption (iOptionID, szOptionKey) "
			"VALUES ((SELECT count(*) FROM GameOption), :szOptionKey);",
			false,
			1,
			{
				{ ":szOptionKey", SQLPARAM_TEXT }
			}
		}
		,
		// SQLCOMMAND_GAME_VICTORY_ADD
		{
			"GameVictoryAdd",
			"INSERT INTO GameVictory (iVictoryID, szVictoryKey) "
			"VALUES ((SELECT count(*) FROM GameVictory), :szVictoryKey);",
			false,
			1,
			{
				{ ":szVictoryKey", SQLPARAM_TEXT }
			}
		}
		,
		// SQLCOMMAND_PARTICIPANT_NAME_ADD
		/*	The participant is named by its ID, not by its slot: a subquery
			that finds nobody would give NULL, and SQLite turns a NULL
			integer primary key into the next free row number. An empty name
			is stored as NULL. */
		{
			"ParticipantNameAdd",
			"INSERT INTO ParticipantName (iParticipantID, szLeaderName, szCivName) "
			"VALUES (:iParticipantID, nullif(:szLeaderName, ''), nullif(:szCivName, ''));",
			false,
			3,
			{
				{ ":iParticipantID", SQLPARAM_INT },
				{ ":szLeaderName", SQLPARAM_TEXT },
				{ ":szCivName", SQLPARAM_TEXT }
			}
		}
		,
		// SQLCOMMAND_PARTICIPANT_PERSONALITY_ADD
		/*	The next row of table ParticipantPersonality: a participant's
			leader head and personality as they are now, with the number of
			wars on record. The participant is given by its ID; whose row a
			slot's newest row is, the caller has found out before
			(CvGame::recordPersonality). An empty key is stored as NULL.
			Whether the row says anything new is the caller's question as
			well (SQLParticipantData::setPersonality): a command that
			changes nothing would still count as a command. */
		{
			"ParticipantPersonalityAdd",
			"INSERT INTO ParticipantPersonality (iPersonalityID, iParticipantID, iTurn, "
			"iWarsBefore, szLeaderKey, szPersonalityKey) VALUES ("
			"(SELECT count(*) FROM ParticipantPersonality), :iParticipantID, :iTurn, "
			"(SELECT count(*) FROM War), nullif(:szLeaderKey, ''), "
			"nullif(:szPersonalityKey, ''));",
			false,
			4,
			{
				{ ":iParticipantID", SQLPARAM_INT },
				{ ":iTurn", SQLPARAM_INT },
				{ ":szLeaderKey", SQLPARAM_TEXT },
				{ ":szPersonalityKey", SQLPARAM_TEXT }
			}
		}
		,
		// SQLCOMMAND_PARTICIPANT_CONTROL_ADD
		/*	The next row of table ParticipantControl, like the row above:
			who plays a participant from now on (HUMAN, AUTOPLAY or AI). The
			caller writes only a change (SQLParticipantData::setControl). */
		{
			"ParticipantControlAdd",
			"INSERT INTO ParticipantControl (iControlID, iParticipantID, iTurn, "
			"iWarsBefore, szControlKey) VALUES ("
			"(SELECT count(*) FROM ParticipantControl), :iParticipantID, :iTurn, "
			"(SELECT count(*) FROM War), :szControlKey);",
			false,
			3,
			{
				{ ":iParticipantID", SQLPARAM_INT },
				{ ":iTurn", SQLPARAM_INT },
				{ ":szControlKey", SQLPARAM_TEXT }
			}
		}
		// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
		// XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)
		,
		// SQLCOMMAND_SCHEMA_UPGRADE_ADD
		// A second upgrade to the same version fails: the caller looks first
		{
			"SchemaUpgradeAdd",
			"INSERT INTO SchemaUpgrade (iFromVersion, iToVersion, iTurn) "
			"VALUES (:iFromVersion, :iToVersion, :iTurn);",
			false,
			3,
			{
				{ ":iFromVersion", SQLPARAM_INT },
				{ ":iToVersion", SQLPARAM_INT },
				{ ":iTurn", SQLPARAM_INT }
			}
		}
		// XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)
		// XANA: 12-21-2026 First contacts in the game's database (Claude)
		,
		// SQLCOMMAND_CONTACT_ADD
		/*	The two sides are given as player slots (the leaders of the two
			teams); the participant in a slot is the one with the highest
			ID, and the lower participant ID is stored first.
			A command that finds nothing to write succeeds and changes
			nothing: a slot without a participant, or one slot given twice,
			selects no row, and a pair that has its row keeps it. The
			conflict clause names the primary key and nothing else, so that
			any other refusal by the table is still an error (INSERT OR
			IGNORE would swallow those too).
			The SELECT reads table Participant only. If it read table
			Contact, SQLite would copy its rows to a temporary table first. */
		{
			"ContactAdd",
			"INSERT INTO Contact (iParticipantID, iOtherParticipantID, iTurn, "
			"bInheritedWar) "
			"SELECT min(a.iParticipantID, b.iParticipantID), "
			"max(a.iParticipantID, b.iParticipantID), :iTurn, :bInheritedWar "
			"FROM Participant AS a, Participant AS b "
			"WHERE a.iParticipantID = (SELECT max(iParticipantID) FROM Participant "
			"WHERE iPlayerID = :iPlayerID) "
			"AND b.iParticipantID = (SELECT max(iParticipantID) FROM Participant "
			"WHERE iPlayerID = :iOtherPlayerID) "
			"AND a.iParticipantID <> b.iParticipantID "
			"ON CONFLICT (iParticipantID, iOtherParticipantID) DO NOTHING;",
			false,
			4,
			{
				{ ":iPlayerID", SQLPARAM_INT },
				{ ":iOtherPlayerID", SQLPARAM_INT },
				{ ":iTurn", SQLPARAM_INT },
				{ ":bInheritedWar", SQLPARAM_INT }
			}
		}
		// XANA: 12-21-2026 First contacts in the game's database (Claude)
		// XANA: 12-21-2026 The evaluation record of a war (Claude)
		,
		// SQLCOMMAND_WAR_EVALUATION_ADD
		/*	Whom the utilities of a war are about, given as a player slot
			(the leader of the team that was evaluated), and the two base
			utilities; -2147483648 (MIN_INT) stands for "no value", as in
			SQLCOMMAND_WAR_SET_UTILITY. Without a participant in the slot
			the statement fails (NOT NULL): the caller looks first.
			The two personalities are rows of table ParticipantPersonality,
			given by their IDs as they were read when the utilities were
			computed. An ID that names no row (-1: none) is stored as NULL,
			so the statement cannot fail over it. */
		{
			"WarEvaluationAdd",
			"INSERT INTO WarEvaluation (iWarID, iAgainstParticipantID, "
			"iDeclarerBaseUtility, iTargetBaseUtility, iDeclarerPersonalityID, "
			"iAgainstPersonalityID) VALUES (:iWarID, "
			"(SELECT max(iParticipantID) FROM Participant "
			"WHERE iPlayerID = :iAgainstPlayerID), "
			"nullif(:iDeclarerBaseUtility, -2147483648), "
			"nullif(:iTargetBaseUtility, -2147483648), "
			"(SELECT iPersonalityID FROM ParticipantPersonality "
			"WHERE iPersonalityID = :iDeclarerPersonalityID), "
			"(SELECT iPersonalityID FROM ParticipantPersonality "
			"WHERE iPersonalityID = :iAgainstPersonalityID));",
			false,
			6,
			{
				{ ":iWarID", SQLPARAM_INT },
				{ ":iAgainstPlayerID", SQLPARAM_INT },
				{ ":iDeclarerBaseUtility", SQLPARAM_INT },
				{ ":iTargetBaseUtility", SQLPARAM_INT },
				{ ":iDeclarerPersonalityID", SQLPARAM_INT },
				{ ":iAgainstPersonalityID", SQLPARAM_INT }
			}
		}
		// XANA: 12-21-2026 The evaluation record of a war (Claude)
		// XANA: 12-21-2026 Eliminations in the game's database (Claude)
		,
		// SQLCOMMAND_LAST_CITY_LOSS_SET
		/*	The note of a participant's last city: when it changed its
			owner, how, and to whom. One row per participant; a newer note
			takes the place of the older one. The participant is given by
			its ID, not by its slot: a subquery that finds nobody would
			give NULL, and SQLite turns a NULL integer primary key into the
			next free row number. The taker is given as a player slot; one
			without a participant (-1, the barbarians, a minor civ) gives
			NULL. */
		{
			// XANA: 12-22-2026 Refresh the next elimination ID even for an identical loss (ChatGPT)
			"LastCityLossSet",
			"INSERT INTO LastCityLoss (iParticipantID, iTurn, szCauseKey, "
			"iTakerParticipantID, iEliminationsBefore, iPersonalitiesBefore) "
			"VALUES (:iParticipantID, :iTurn, :szCauseKey, "
			"(SELECT max(iParticipantID) FROM Participant "
			"WHERE iPlayerID = :iTakerPlayerID), (SELECT count(*) FROM Elimination), "
			"CASE WHEN :szCauseKey = 'CONQUERED' THEN "
			"(SELECT count(*) FROM ParticipantPersonality) END) "
			"ON CONFLICT (iParticipantID) DO UPDATE SET iTurn = excluded.iTurn, "
			"szCauseKey = excluded.szCauseKey, "
			"iTakerParticipantID = excluded.iTakerParticipantID, "
			"iPersonalitiesBefore = excluded.iPersonalitiesBefore, "
			"iEliminationsBefore = excluded.iEliminationsBefore;",
			// XANA: 12-22-2026 Last-city losses across revivals (ChatGPT)
			false,
			4,
			{
				{ ":iParticipantID", SQLPARAM_INT },
				{ ":iTurn", SQLPARAM_INT },
				{ ":szCauseKey", SQLPARAM_TEXT },
				{ ":iTakerPlayerID", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_ELIMINATION_ADD
		/*	The next row of table Elimination: rows are never deleted, so
			their number is the next ID. Plain values: which note of a last
			city the death may take its cause and its taker from, the
			caller has found out before (SQLEliminationData::queryNote).
			The taker is a participant's ID; one that names nobody (-1:
			none) is stored as NULL, so the statement cannot fail over it. */
		{
			"EliminationAdd",
			"INSERT INTO Elimination (iEliminationID, iTurn, iParticipantID, "
			"szCauseKey, iTakerParticipantID, iScore, bConfirmed, iPersonalitiesBefore) VALUES ("
			"(SELECT count(*) FROM Elimination), :iTurn, :iParticipantID, "
			":szCauseKey, (SELECT iParticipantID FROM Participant "
			"WHERE iParticipantID = :iTakerParticipantID), :iScore, :bConfirmed, "
			// Copy only the note consumed by SQLEliminationData::queryNote.
			// A missing note gets zero. Preserve NULL on a real legacy note.
			"CASE WHEN :szCauseKey = 'CONQUERED' THEN "
			"(SELECT CASE WHEN count(*) = 0 THEN 0 ELSE max(iPersonalitiesBefore) END "
			"FROM LastCityLoss WHERE iParticipantID = :iParticipantID "
			"AND szCauseKey = :szCauseKey AND ifnull(iTakerParticipantID, -1) = :iTakerParticipantID "
			"AND iTurn BETWEEN :iTurn - 1 AND :iTurn AND iEliminationsBefore IS NOT NULL "
			"AND NOT EXISTS (SELECT 1 FROM Elimination "
			"WHERE Elimination.iEliminationID >= LastCityLoss.iEliminationsBefore "
			"AND Elimination.iParticipantID = LastCityLoss.iParticipantID)) END);",
			false,
			6,
			{
				{ ":iParticipantID", SQLPARAM_INT },
				{ ":iTurn", SQLPARAM_INT },
				{ ":szCauseKey", SQLPARAM_TEXT },
				{ ":iTakerParticipantID", SQLPARAM_INT },
				{ ":iScore", SQLPARAM_INT },
				{ ":bConfirmed", SQLPARAM_INT }
			}
		}
		// XANA: 12-21-2026 Eliminations in the game's database (Claude)
		// XANA: 12-21-2026 The ending in the game's database (Claude)
		,
		// SQLCOMMAND_PARTICIPANT_END_ADD
		/*	A participant's row of table ParticipantEnd; a second one fails.
			The participant is given by its ID, as in
			SQLCOMMAND_PARTICIPANT_NAME_ADD. The leader of its team is
			given as a player slot; one without a participant (-1: nobody)
			gives NULL. A command cannot carry NULL: -1 for the Auto Play
			flag stands for "no value" and is stored as NULL. */
		{
			"ParticipantEndAdd",
			"INSERT INTO ParticipantEnd (iParticipantID, iScore, bAlive, "
			"iTeamLeaderParticipantID, bAutoPlay) VALUES (:iParticipantID, :iScore, "
			":bAlive, (SELECT max(iParticipantID) FROM Participant "
			"WHERE iPlayerID = :iTeamLeaderPlayerID), nullif(:bAutoPlay, -1));",
			false,
			5,
			{
				{ ":iParticipantID", SQLPARAM_INT },
				{ ":iScore", SQLPARAM_INT },
				{ ":bAlive", SQLPARAM_INT },
				{ ":iTeamLeaderPlayerID", SQLPARAM_INT },
				{ ":bAutoPlay", SQLPARAM_INT }
			}
		}
		// XANA: 12-21-2026 The ending in the game's database (Claude)
		// XANA: 12-23-2026 The seed in the game's database (Claude)
		,
		// SQLCOMMAND_SEED_LABEL_ADD
		/*	A pair of labels that past games were started with. An empty label
			is stored as NULL. */
		{
			"SeedLabelAdd",
			"INSERT INTO SeedLabel (iSeedLabelID, szSeries, szSeason) "
			"VALUES (:iSeedLabelID, nullif(:szSeries, ''), nullif(:szSeason, ''));",
			false,
			3,
			{
				{ ":iSeedLabelID", SQLPARAM_INT },
				{ ":szSeries", SQLPARAM_TEXT },
				{ ":szSeason", SQLPARAM_TEXT }
			}
		}
		,
		// SQLCOMMAND_SEED_LEADER_ADD
		/*	A leader row with its first four numbers. :iPlayed is a
			Seed::PlayedTypes (CvSeedData.h), stored as its key; an empty
			personality key is stored as NULL. */
		{
			"SeedLeaderAdd",
			"INSERT INTO SeedLeader (iSeedLeaderID, szLeaderKey, szPersonalityKey, szPlayedKey, "
			"iAppearances, iWins, iEliminations, iConquests) "
			"VALUES (:iSeedLeaderID, :szLeaderKey, nullif(:szPersonalityKey, ''), "
			"CASE :iPlayed WHEN 0 THEN 'AI' WHEN 1 THEN 'PLAYER' ELSE 'MIXED' END, "
			":iAppearances, :iWins, :iEliminations, :iConquests);",
			false,
			8,
			{
				{ ":iSeedLeaderID", SQLPARAM_INT },
				{ ":szLeaderKey", SQLPARAM_TEXT },
				{ ":szPersonalityKey", SQLPARAM_TEXT },
				{ ":iPlayed", SQLPARAM_INT },
				{ ":iAppearances", SQLPARAM_INT },
				{ ":iWins", SQLPARAM_INT },
				{ ":iEliminations", SQLPARAM_INT },
				{ ":iConquests", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SEED_LEADER_SET_STANDING
		{
			"SeedLeaderSetStanding",
			"UPDATE SeedLeader SET iScoreSum = :iScoreSum, iScoreCount = :iScoreCount, "
			"iTurnsPlayer = :iTurnsPlayer, iTurnsAI = :iTurnsAI, "
			"iWarsWon = :iWarsWon, iWarsLost = :iWarsLost "
			"WHERE iSeedLeaderID = :iSeedLeaderID;",
			false,
			7,
			{
				{ ":iSeedLeaderID", SQLPARAM_INT },
				{ ":iScoreSum", SQLPARAM_INT },
				{ ":iScoreCount", SQLPARAM_INT },
				{ ":iTurnsPlayer", SQLPARAM_INT },
				{ ":iTurnsAI", SQLPARAM_INT },
				{ ":iWarsWon", SQLPARAM_INT },
				{ ":iWarsLost", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SEED_LEADER_SET_WARS
		{
			"SeedLeaderSetWars",
			"UPDATE SeedLeader SET iDeclaredDirect = :iDeclaredDirect, "
			"iDeclaredHired = :iDeclaredHired, iDeclaredOther = :iDeclaredOther, "
			"iReceivedDirect = :iReceivedDirect, iReceivedHired = :iReceivedHired, "
			"iReceivedOther = :iReceivedOther WHERE iSeedLeaderID = :iSeedLeaderID;",
			false,
			7,
			{
				{ ":iSeedLeaderID", SQLPARAM_INT },
				{ ":iDeclaredDirect", SQLPARAM_INT },
				{ ":iDeclaredHired", SQLPARAM_INT },
				{ ":iDeclaredOther", SQLPARAM_INT },
				{ ":iReceivedDirect", SQLPARAM_INT },
				{ ":iReceivedHired", SQLPARAM_INT },
				{ ":iReceivedOther", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SEED_LEADER_SET_UTILITY
		// What the wars that it declared were worth to it
		{
			"SeedLeaderSetUtility",
			"UPDATE SeedLeader SET iDeclarerUtilitySum = :iSum, iDeclarerUtilityCount = :iCount, "
			"iDeclarerBaseSum = :iBaseSum, iDeclarerBaseCount = :iBaseCount "
			"WHERE iSeedLeaderID = :iSeedLeaderID;",
			false,
			5,
			{
				{ ":iSeedLeaderID", SQLPARAM_INT },
				{ ":iSum", SQLPARAM_INT },
				{ ":iCount", SQLPARAM_INT },
				{ ":iBaseSum", SQLPARAM_INT },
				{ ":iBaseCount", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SEED_LEADER_SET_TARGET_UTILITY
		// What the wars in which it was weighed as the target were worth to it
		{
			"SeedLeaderSetTargetUtility",
			"UPDATE SeedLeader SET iTargetUtilitySum = :iSum, iTargetUtilityCount = :iCount, "
			"iTargetBaseSum = :iBaseSum, iTargetBaseCount = :iBaseCount "
			"WHERE iSeedLeaderID = :iSeedLeaderID;",
			false,
			5,
			{
				{ ":iSeedLeaderID", SQLPARAM_INT },
				{ ":iSum", SQLPARAM_INT },
				{ ":iCount", SQLPARAM_INT },
				{ ":iBaseSum", SQLPARAM_INT },
				{ ":iBaseCount", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SEED_PAIR_ADD
		// An ordered pair of leader rows with its first six numbers
		{
			"SeedPairAdd",
			"INSERT INTO SeedPair (iSeedLeaderID, iOtherSeedLeaderID, iGamesTogether, iGamesMet, "
			"iWarsDirect, iWarsHired, iWarsOther, iCapitulations) "
			"VALUES (:iSeedLeaderID, :iOtherSeedLeaderID, :iGamesTogether, :iGamesMet, "
			":iWarsDirect, :iWarsHired, :iWarsOther, :iCapitulations);",
			false,
			8,
			{
				{ ":iSeedLeaderID", SQLPARAM_INT },
				{ ":iOtherSeedLeaderID", SQLPARAM_INT },
				{ ":iGamesTogether", SQLPARAM_INT },
				{ ":iGamesMet", SQLPARAM_INT },
				{ ":iWarsDirect", SQLPARAM_INT },
				{ ":iWarsHired", SQLPARAM_INT },
				{ ":iWarsOther", SQLPARAM_INT },
				{ ":iCapitulations", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SEED_PAIR_SET_VOTE
		{
			"SeedPairSetVote",
			"UPDATE SeedPair SET iConquests = :iConquests, iVoteSum = :iVoteSum, "
			"iVoteCount = :iVoteCount WHERE iSeedLeaderID = :iSeedLeaderID "
			"AND iOtherSeedLeaderID = :iOtherSeedLeaderID;",
			false,
			5,
			{
				{ ":iSeedLeaderID", SQLPARAM_INT },
				{ ":iOtherSeedLeaderID", SQLPARAM_INT },
				{ ":iConquests", SQLPARAM_INT },
				{ ":iVoteSum", SQLPARAM_INT },
				{ ":iVoteCount", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SEED_PAIR_SET_UTILITY
		// What the first one's declarations against the second were worth to the first
		{
			"SeedPairSetUtility",
			"UPDATE SeedPair SET iDeclarerUtilitySum = :iSum, iDeclarerUtilityCount = :iCount, "
			"iDeclarerBaseSum = :iBaseSum, iDeclarerBaseCount = :iBaseCount "
			"WHERE iSeedLeaderID = :iSeedLeaderID AND iOtherSeedLeaderID = :iOtherSeedLeaderID;",
			false,
			6,
			{
				{ ":iSeedLeaderID", SQLPARAM_INT },
				{ ":iOtherSeedLeaderID", SQLPARAM_INT },
				{ ":iSum", SQLPARAM_INT },
				{ ":iCount", SQLPARAM_INT },
				{ ":iBaseSum", SQLPARAM_INT },
				{ ":iBaseCount", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SEED_PAIR_SET_TARGET_UTILITY
		// And what they were worth to the second
		{
			"SeedPairSetTargetUtility",
			"UPDATE SeedPair SET iTargetUtilitySum = :iSum, iTargetUtilityCount = :iCount, "
			"iTargetBaseSum = :iBaseSum, iTargetBaseCount = :iBaseCount "
			"WHERE iSeedLeaderID = :iSeedLeaderID AND iOtherSeedLeaderID = :iOtherSeedLeaderID;",
			false,
			6,
			{
				{ ":iSeedLeaderID", SQLPARAM_INT },
				{ ":iOtherSeedLeaderID", SQLPARAM_INT },
				{ ":iSum", SQLPARAM_INT },
				{ ":iCount", SQLPARAM_INT },
				{ ":iBaseSum", SQLPARAM_INT },
				{ ":iBaseCount", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SEED_VICTORY_ADD
		{
			"SeedVictoryAdd",
			"INSERT INTO SeedVictory (iSeedLeaderID, iSeedLabelID, szCivKey, szVictoryKey, "
			"iGamesEnabled, iGamesRetired, iWins, iWinsUnverified) "
			"VALUES (:iSeedLeaderID, :iSeedLabelID, :szCivKey, :szVictoryKey, "
			":iGamesEnabled, :iGamesRetired, :iWins, :iWinsUnverified);",
			false,
			8,
			{
				{ ":iSeedLeaderID", SQLPARAM_INT },
				{ ":iSeedLabelID", SQLPARAM_INT },
				{ ":szCivKey", SQLPARAM_TEXT },
				{ ":szVictoryKey", SQLPARAM_TEXT },
				{ ":iGamesEnabled", SQLPARAM_INT },
				{ ":iGamesRetired", SQLPARAM_INT },
				{ ":iWins", SQLPARAM_INT },
				{ ":iWinsUnverified", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SEED_ENDING_ADD
		{
			"SeedEndingAdd",
			"INSERT INTO SeedEnding (szEndKey, iGames) VALUES (:szEndKey, :iGames);",
			false,
			2,
			{
				{ ":szEndKey", SQLPARAM_TEXT },
				{ ":iGames", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SEED_INFO_ADD
		/*	The one row of table SeedInfo: what became of the game's request
			for a seed. Written last, so that a row with the state SEEDED says
			that the other rows are there. */
		{
			"SeedInfoAdd",
			"INSERT INTO SeedInfo (iSingleton, szStateKey, iSeedVersion, iGamesAsked, iMinTurns, "
			"iGamesSeen, iGamesInHistory, iGamesUsed, szScopeKey) VALUES (1, :szStateKey, "
			":iSeedVersion, :iGamesAsked, :iMinTurns, :iGamesSeen, :iGamesInHistory, :iGamesUsed, "
			// XANA: 12-23-2026 (Claude) The scope by its number (a Seed::ScopeTypes)
			"CASE :iScope WHEN 0 THEN 'SEASON' WHEN 1 THEN 'SERIES' ELSE 'ALL' END);",
			false,
			8,
			{
				{ ":szStateKey", SQLPARAM_TEXT },
				{ ":iSeedVersion", SQLPARAM_INT },
				{ ":iGamesAsked", SQLPARAM_INT },
				{ ":iMinTurns", SQLPARAM_INT },
				{ ":iGamesSeen", SQLPARAM_INT },
				{ ":iGamesInHistory", SQLPARAM_INT },
				{ ":iGamesUsed", SQLPARAM_INT },
				{ ":iScope", SQLPARAM_INT }
			}
		}
		,
		// SQLCOMMAND_SEED_INFO_SET_LEFT_OUT
		{
			"SeedInfoSetLeftOut",
			"UPDATE SeedInfo SET iGamesChanged = :iGamesChanged, iGamesShort = :iGamesShort, "
			"iGamesOld = :iGamesOld, iGamesBeyond = :iGamesBeyond, "
			"iGamesOutside = :iGamesOutside;", // XANA: 12-23-2026 (Claude) iGamesOutside
			false,
			5,
			{
				{ ":iGamesChanged", SQLPARAM_INT },
				{ ":iGamesShort", SQLPARAM_INT },
				{ ":iGamesOld", SQLPARAM_INT },
				{ ":iGamesBeyond", SQLPARAM_INT },
				{ ":iGamesOutside", SQLPARAM_INT }
			}
		},
		// XANA: 12-23-2026 The seed in the game's database (Claude)

		// SQLCOMMAND_AGREEMENT_COVERAGE
		{
			"AgreementCoverage",
			"INSERT INTO AgreementCoverage (iSingleton, iFromTurn, szSourceKey) "
			"VALUES (1, :iFromTurn, :szSourceKey);",
			false, 2,
			{
				{ ":iFromTurn", SQLPARAM_INT },
				{ ":szSourceKey", SQLPARAM_TEXT }
			}
		},
		// SQLCOMMAND_AGREEMENT_ADD
		{
			"AgreementAdd",
			"INSERT INTO Agreement (iAgreementID, szKindKey, iTeamA, iTeamB, iStartTurn, szOriginKey) "
			"VALUES ((SELECT count(*) FROM Agreement), :szKindKey, :iTeamA, :iTeamB, "
			":iStartTurn, :szOriginKey);",
			false, 5,
			{
				{ ":szKindKey", SQLPARAM_TEXT },
				{ ":iTeamA", SQLPARAM_INT },
				{ ":iTeamB", SQLPARAM_INT },
				{ ":iStartTurn", SQLPARAM_INT },
				{ ":szOriginKey", SQLPARAM_TEXT }
			}
		},
		// SQLCOMMAND_AGREEMENT_IDENTITY
		// Negative participant numbers mean unknown.
		{
			"AgreementIdentity",
			"INSERT INTO AgreementIdentity (iIdentityID, iAgreementID, iTurn, "
			"iParticipantA, iParticipantB, iPersonalitiesBefore) "
			"VALUES ((SELECT count(*) FROM AgreementIdentity), :iAgreementID, :iTurn, "
			"nullif(:iParticipantA, -1), nullif(:iParticipantB, -1), "
			"(SELECT count(*) FROM ParticipantPersonality));",
			false, 4,
			{
				{ ":iAgreementID", SQLPARAM_INT },
				{ ":iTurn", SQLPARAM_INT },
				{ ":iParticipantA", SQLPARAM_INT },
				{ ":iParticipantB", SQLPARAM_INT }
			}
		},
		// SQLCOMMAND_AGREEMENT_END
		{
			"AgreementEnd",
			"INSERT INTO AgreementEnd (iAgreementID, iEndTurn, szEndKey) "
			"VALUES (:iAgreementID, :iEndTurn, :szEndKey);",
			false, 3,
			{
				{ ":iAgreementID", SQLPARAM_INT },
				{ ":iEndTurn", SQLPARAM_INT },
				{ ":szEndKey", SQLPARAM_TEXT }
			}
		}
#ifdef SQL_EXAMPLE_COMMANDS
		,
		// SQLCOMMAND_LEADER_NOTE_SET
		{
			"LeaderNoteSet",
			"INSERT OR REPLACE INTO LeaderNotes (iPlayerID, iLeaderID, iTurn, szNote) "
			"VALUES (:iPlayerID, :iLeaderID, :iTurn, :szNote);",
			true, // A player enters the note; it has to travel to the others
			4,
			{
				{ ":iPlayerID", SQLPARAM_INT },
				{ ":iLeaderID", SQLPARAM_INT },
				{ ":iTurn", SQLPARAM_INT },
				{ ":szNote", SQLPARAM_TEXT }
			}
		},
		// SQLCOMMAND_LEADER_NOTE_CLEAR
		{
			"LeaderNoteClear",
			"DELETE FROM LeaderNotes "
			"WHERE iPlayerID = :iPlayerID AND iLeaderID = :iLeaderID;",
			true,
			2,
			{
				{ ":iPlayerID", SQLPARAM_INT },
				{ ":iLeaderID", SQLPARAM_INT }
			}
		},
		// SQLCOMMAND_WAR_DECLARED
		{
			"WarDeclared",
			"INSERT INTO WarHistory (iTurn, iAggressorLeaderID, iTargetLeaderID) "
			"VALUES (:iTurn, :iAggressorLeaderID, :iTargetLeaderID);",
			false, // Every machine sees the declaration of war by itself
			3,
			{
				{ ":iTurn", SQLPARAM_INT },
				{ ":iAggressorLeaderID", SQLPARAM_INT },
				{ ":iTargetLeaderID", SQLPARAM_INT }
			}
		}
#endif // SQL_EXAMPLE_COMMANDS
	};
	// A new enumerator without a table row (or vice versa) fails to compile
	BOOST_STATIC_ASSERT(sizeof(g_aSQLCommands) / sizeof(g_aSQLCommands[0]) ==
			NUM_SQLCOMMAND_TYPES);

	// 32-bit FNV-1a. Bytes are taken from the value, not from memory.
	inline unsigned int hashByte(unsigned int uiHash, unsigned int uiByte)
	{
		return (uiHash ^ (uiByte & 0xFFu)) * 16777619u;
	}

	unsigned int hashInt(unsigned int uiHash, int iValue)
	{
		unsigned int const uiValue = static_cast<unsigned int>(iValue);
		uiHash = hashByte(uiHash, uiValue);
		uiHash = hashByte(uiHash, uiValue >> 8);
		uiHash = hashByte(uiHash, uiValue >> 16);
		return hashByte(uiHash, uiValue >> 24);
	}
}

CvSQLCommand::CvSQLCommand() : m_eCommand(NO_SQLCOMMAND) {}

CvSQLCommand::CvSQLCommand(SQLCommandTypes eCommand) : m_eCommand(eCommand) {}

const SQLCommandInfo* CvSQLCommand::getInfo(SQLCommandTypes eCommand)
{
	if (eCommand <= NO_SQLCOMMAND || eCommand >= NUM_SQLCOMMAND_TYPES)
		return NULL;
	return &g_aSQLCommands[eCommand];
}

CvSQLCommand& CvSQLCommand::addInt(int iValue)
{
	Value kValue;
	kValue.eType = SQLPARAM_INT;
	kValue.iValue = iValue;
	m_values.push_back(kValue);
	return *this;
}

CvSQLCommand& CvSQLCommand::addText(const CvString& szValue)
{
	Value kValue;
	kValue.eType = SQLPARAM_TEXT;
	kValue.iValue = 0;
	kValue.szValue = szValue;
	m_values.push_back(kValue);
	return *this;
}

// XANA: 01-02-2027 The database in network games (Claude)
int CvSQLCommand::getIntValue(int iParam) const
{
	if (iParam < 0 || iParam >= getNumValues() || m_values[iParam].eType != SQLPARAM_INT)
		return 0;
	return m_values[iParam].iValue;
}

CvString CvSQLCommand::getTextValue(int iParam) const
{
	if (iParam < 0 || iParam >= getNumValues() || m_values[iParam].eType != SQLPARAM_TEXT)
		return CvString();
	return m_values[iParam].szValue;
}
// XANA: 01-02-2027 The database in network games (Claude)

void CvSQLCommand::invalidate()
{
	m_eCommand = NO_SQLCOMMAND;
	m_values.clear();
}

bool CvSQLCommand::isValid() const
{
	const SQLCommandInfo* pInfo = getInfo(m_eCommand);
	if (pInfo == NULL || getNumValues() != pInfo->iNumParams)
		return false;
	int iTotalText = 0;
	for (int i = 0; i < pInfo->iNumParams; i++)
	{
		const Value& kValue = m_values[i];
		if (kValue.eType != pInfo->aParams[i].eType)
			return false;
		if (kValue.eType != SQLPARAM_TEXT)
			continue;
		int const iLength = static_cast<int>(kValue.szValue.length());
		if (iLength > MAX_SQLCOMMAND_TEXT_LENGTH)
			return false;
		/*	The stored text has to be the text that was sent and hashed.
			SQLiteStatement binds text as a C string, so a NUL would cut it
			short. Any other byte is stored as it is, but only well-formed
			UTF-8 is text to the programs that read the archive file (see
			SQLParamTypes in the header). */
		if (!isWellFormedUTF8(kValue.szValue.c_str(), iLength)) // XANA: 12-21-2026 (Claude)
			return false;
		iTotalText += iLength;
	}
	return (iTotalText <= MAX_SQLCOMMAND_TOTAL_TEXT);
}

// XANA: 12-21-2026 UTF-8 text in commands (Claude)
/*	The Unicode Standard, table 3-7. Refused: a NUL, a byte that UTF-8 does
	not have (C0, C1, F5 to FF), a continuation byte without its lead byte, a
	sequence cut short, an overlong form (E0 80..9F, F0 80..8F), a surrogate
	(ED A0..BF) and anything above U+10FFFF (F4 90..BF). */
bool CvSQLCommand::isWellFormedUTF8(const char* szText, int iLength)
{
	/*	XANA: 12-23-2026 (Claude) The work is CvDatabaseManager's since the
		reader of the seed judges the keys of the archive file by the same
		rule, and the manager does not know the commands. */
	return CvDatabaseManager::isWellFormedUTF8(szText, iLength);
}

CvString CvSQLCommand::utf8FromWide(const wchar_t* szWide, int iMaxBytes)
{
	std::string szUTF8;
	if (szWide == NULL)
		return CvString();
	for (int i = 0; szWide[i] != 0; i++)
	{
		unsigned long ulChar = static_cast<unsigned long>(szWide[i]);
		if (ulChar >= 0xD800 && ulChar <= 0xDBFF)
		{
			// (There is a unit after a high surrogate: the terminating NUL at the latest)
			unsigned long const ulLow = static_cast<unsigned long>(szWide[i + 1]);
			if (ulLow >= 0xDC00 && ulLow <= 0xDFFF)
			{
				ulChar = 0x10000 + ((ulChar - 0xD800) << 10) + (ulLow - 0xDC00);
				i++;
			}
			else ulChar = '?';
		}
		else if ((ulChar >= 0xDC00 && ulChar <= 0xDFFF) || ulChar > 0x10FFFF)
			ulChar = '?';
		char aBytes[4];
		int iBytes = 1;
		if (ulChar < 0x80)
			aBytes[0] = static_cast<char>(ulChar);
		else if (ulChar < 0x800)
		{
			aBytes[0] = static_cast<char>(0xC0 | (ulChar >> 6));
			aBytes[1] = static_cast<char>(0x80 | (ulChar & 0x3F));
			iBytes = 2;
		}
		else if (ulChar < 0x10000)
		{
			aBytes[0] = static_cast<char>(0xE0 | (ulChar >> 12));
			aBytes[1] = static_cast<char>(0x80 | ((ulChar >> 6) & 0x3F));
			aBytes[2] = static_cast<char>(0x80 | (ulChar & 0x3F));
			iBytes = 3;
		}
		else
		{
			aBytes[0] = static_cast<char>(0xF0 | (ulChar >> 18));
			aBytes[1] = static_cast<char>(0x80 | ((ulChar >> 12) & 0x3F));
			aBytes[2] = static_cast<char>(0x80 | ((ulChar >> 6) & 0x3F));
			aBytes[3] = static_cast<char>(0x80 | (ulChar & 0x3F));
			iBytes = 4;
		}
		if (static_cast<int>(szUTF8.length()) + iBytes > iMaxBytes)
			break;
		szUTF8.append(aBytes, static_cast<size_t>(iBytes));
	}
	return CvString(szUTF8);
}

CvString CvSQLCommand::asciiFromNarrow(const char* szNarrow, int iMaxBytes)
{
	std::string szASCII;
	if (szNarrow == NULL)
		return CvString();
	for (int i = 0; szNarrow[i] != 0 && i < iMaxBytes; i++)
	{
		unsigned char const ucChar = static_cast<unsigned char>(szNarrow[i]);
		szASCII += ((ucChar >= 32 && ucChar <= 126) ? szNarrow[i] : '?');
	}
	return CvString(szASCII);
}
// XANA: 12-21-2026 UTF-8 text in commands (Claude)

bool CvSQLCommand::isNetworkCommand() const
{
	return (isValid() && getInfo(m_eCommand)->bNetwork);
}

bool CvSQLCommand::execute() const
{
	if (!isValid())
	{
		FErrorMsg("SQL command does not match the command table");
		return false;
	}
	const SQLCommandInfo& kInfo = *getInfo(m_eCommand);
	bool bSuccess = false;
	if (DB.isValid())
	{
		/*	The opcode has selected the cache key and the SQL text. From here
			on, this is what any CvSQLStructs function does by hand. */
		SQLiteStatement kStatement(kInfo.szKey, kInfo.szSQL);
		bSuccess = kStatement.isPrepared();
		for (int i = 0; bSuccess && i < kInfo.iNumParams; i++)
		{
			const char* szName = kInfo.aParams[i].szName;
			if (kInfo.aParams[i].eType == SQLPARAM_INT)
				bSuccess = kStatement.bind(szName, m_values[i].iValue);
			else bSuccess = kStatement.bind(szName, m_values[i].szValue);
			// A failure here means that the table row and its SQL disagree
			FAssertMsg(bSuccess, "SQL command parameter is not in the statement");
		}
		if (bSuccess)
			bSuccess = kStatement.exec();
	}
	/*	Recorded whether or not the write succeeded: a machine whose database
		is missing or full ends up with a different digest than the others. */
	DB.noteCommandExecuted(hash(DB.getCommandDigest()), bSuccess);
	return bSuccess;
}

/*	Wire format (all integers as the stream's 4-byte int):
		opcode, number of values,
		then per value: type, and either the integer
		or the byte length followed by that many bytes (no terminator). */
void CvSQLCommand::write(FDataStreamBase* pStream) const
{
	pStream->Write(static_cast<int>(m_eCommand));
	pStream->Write(getNumValues());
	for (int i = 0; i < getNumValues(); i++)
	{
		const Value& kValue = m_values[i];
		pStream->Write(static_cast<int>(kValue.eType));
		if (kValue.eType == SQLPARAM_INT)
		{
			pStream->Write(kValue.iValue);
			continue;
		}
		int const iLength = static_cast<int>(kValue.szValue.length());
		pStream->Write(iLength);
		if (iLength > 0)
			pStream->Write(iLength, kValue.szValue.c_str());
	}
}

/*	The data comes from another machine: nothing is trusted until isValid()
	has compared it with the command table. Counts and lengths are checked
	before they are used, so that a bad message cannot make this function
	read or keep more than the largest command (see MAX_SQLCOMMAND_PARAMS). */
void CvSQLCommand::read(FDataStreamBase* pStream)
{
	invalidate();
	int iCommand = NO_SQLCOMMAND;
	pStream->Read(&iCommand);
	int iValues = 0;
	pStream->Read(&iValues);
	if (iValues < 0 || iValues > MAX_SQLCOMMAND_PARAMS)
		return;
	int iTotalText = 0;
	for (int i = 0; i < iValues; i++)
	{
		int iType = -1;
		pStream->Read(&iType);
		if (iType == SQLPARAM_INT)
		{
			int iValue = 0;
			pStream->Read(&iValue);
			addInt(iValue);
		}
		else if (iType == SQLPARAM_TEXT)
		{
			int iLength = -1;
			pStream->Read(&iLength);
			if (iLength < 0 || iLength > MAX_SQLCOMMAND_TEXT_LENGTH ||
				iTotalText + iLength > MAX_SQLCOMMAND_TOTAL_TEXT)
			{
				invalidate();
				return;
			}
			iTotalText += iLength;
			/*	Zeroed first: should the stream ever deliver fewer bytes than
				announced, the rest is NUL on every machine, not whatever
				happened to be on this machine's stack. */
			char szBuffer[MAX_SQLCOMMAND_TEXT_LENGTH + 1] = { 0 };
			if (iLength > 0)
				pStream->Read(iLength, szBuffer);
			CvString szValue;
			// Keeps an embedded NUL, which isValid() then rejects
			szValue.assign(szBuffer, static_cast<size_t>(iLength));
			addText(szValue);
		}
		else
		{
			invalidate();
			return;
		}
	}
	if (iCommand > NO_SQLCOMMAND && iCommand < NUM_SQLCOMMAND_TYPES)
		m_eCommand = static_cast<SQLCommandTypes>(iCommand);
	else invalidate();
}

unsigned int CvSQLCommand::hash(unsigned int uiHash) const
{
	uiHash = hashInt(uiHash, m_eCommand);
	uiHash = hashInt(uiHash, getNumValues());
	for (int i = 0; i < getNumValues(); i++)
	{
		const Value& kValue = m_values[i];
		uiHash = hashInt(uiHash, kValue.eType);
		if (kValue.eType == SQLPARAM_INT)
		{
			uiHash = hashInt(uiHash, kValue.iValue);
			continue;
		}
		int const iLength = static_cast<int>(kValue.szValue.length());
		uiHash = hashInt(uiHash, iLength);
		const char* szText = kValue.szValue.c_str();
		for (int j = 0; j < iLength; j++)
			uiHash = hashByte(uiHash, static_cast<unsigned char>(szText[j]));
	}
	return uiHash;
}
// XANA: 12-14-2026 SQL command opcodes for synchronized database writes (Claude)
