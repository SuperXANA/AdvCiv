// XANA: 10-04-2025 Data Storage Interface for Advanced Civ
#include "CvGameCoreDLL.h"
#include "CvSQLStructs.h"
#include "CvDatabaseManager.h"
#include "CvDatabaseQuery.h"
#include "SQLiteTransaction.h"
#include "SQLiteStatement.h"
#include "SQLiteValue.h"
// XANA: 12-14-2026 SQL command net message (Claude)
#include "CvSQLCommand.h"
#include "CvMessageControl.h"
#include "CvGame.h"
// XANA: 12-14-2026 SQL command net message (Claude)

int SQLSchemaData::query()
{
	const CvString szName("SQL Schema Version Check");
	const CvString szSQL("PRAGMA user_version;");	
	SQLiteStatement kStatement(szName, szSQL);
	if (kStatement.exec())
	{
		return kStatement.getInt(0);
	}
	return -1;
}

bool SQLSchemaData::update(const CvString& szSQL)
{
	SQLiteTransaction kTransaction;
	if (kTransaction.isValid())
	{
		if (DB.exec(szSQL))
		{
			return kTransaction.commit();
		}
	}
	return false;
}

// XANA: 12-16-2026 Per-game database in the savegame (Claude)
bool SQLGameData::isRegistered()
{
	SQLiteStatement kStatement("GameIsRegistered", "SELECT count(*) FROM Game;");
	return (kStatement.next() && kStatement.getInt(0) > 0);
}

bool SQLGameData::registerGame(const CvString& szGameID, const CvString& szRulesetKey,
	int iStartTurn)
{
	if (!DB.isValid() || isRegistered())
		return false;
	CvSQLCommand kCommand(SQLCOMMAND_GAME_REGISTER);
	// Same order as the parameters in the command table
	kCommand.addText(szGameID); // :szGameID
	kCommand.addText(szRulesetKey); // :szRulesetKey
	kCommand.addInt(iStartTurn); // :iStartTurn
	return kCommand.execute();
}

CvString SQLGameData::queryGameID()
{
	SQLiteStatement kStatement("GameIDQuery", "SELECT szGameID FROM Game;");
	if (kStatement.next())
		return kStatement.getText(0);
	return CvString();
}

CvString SQLGameData::makeGameID(unsigned int uiClockHigh, unsigned int uiClockLow,
	unsigned int uiMapSeed, unsigned int uiSyncSeed)
{
	/*	Two 32-bit FNV-1a hashes over the four numbers, in two different
		orders, so that each number reaches all 64 bits. */
	unsigned int const aauiInput[2][4] =
	{
		{ uiClockHigh, uiClockLow, uiMapSeed, uiSyncSeed },
		{ uiSyncSeed, uiMapSeed, uiClockLow, uiClockHigh }
	};
	unsigned int auiHash[2];
	for (int i = 0; i < 2; i++)
	{
		auiHash[i] = 2166136261u + static_cast<unsigned int>(i);
		for (int j = 0; j < 4; j++)
		{
			for (int k = 0; k < 4; k++)
			{
				auiHash[i] = (auiHash[i] ^ ((aauiInput[i][j] >> (8 * k)) & 0xFFu)) *
						16777619u;
			}
		}
	}
	char szID[17];
	sprintf(szID, "%08x%08x", auiHash[0], auiHash[1]);
	return CvString(szID);
}

// XANA: 12-20-2026 War history in the game's database (Claude)
bool SQLGameData::isEnded()
{
	SQLiteStatement kStatement("GameIsEnded", "SELECT count(*) FROM GameEnd;");
	return (kStatement.next() && kStatement.getInt(0) > 0);
}

bool SQLGameData::recordEnding(int iTurn, const char* szEndKey, const char* szVictoryKey,
	PlayerTypes eWinner, bool bExtended, int iSessions)
{
	if (!DB.isValid() || !isRegistered() || isEnded())
		return false;
	CvSQLCommand kCommand(SQLCOMMAND_GAME_END);
	kCommand.addInt(iTurn); // :iTurn
	kCommand.addText(szEndKey); // :szEndKey
	kCommand.addText(szVictoryKey); // :szVictoryKey
	kCommand.addInt(eWinner); // :iWinnerPlayerID
	kCommand.addInt(bExtended ? 1 : 0); // :bExtended
	kCommand.addInt(iSessions); // :iSessions
	return kCommand.execute();
}
// XANA: 12-20-2026 War history in the game's database (Claude)

// XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)
// One row: an aggregate without GROUP BY
bool SQLGameData::isUpgradeRecorded(int iToVersion)
{
	SQLiteStatement kStatement("SchemaUpgradeIsRecorded",
			"SELECT count(*) FROM SchemaUpgrade WHERE iToVersion = :iToVersion;");
	return (kStatement.bind(":iToVersion", iToVersion) && kStatement.next() &&
			kStatement.getInt(0) > 0);
}

bool SQLGameData::recordUpgrade(int iFromVersion, int iToVersion, int iTurn)
{
	if (!DB.isValid() || !isRegistered() || iFromVersion < 1 || iFromVersion >= iToVersion)
		return false;
	/*	A read before the write, as in SQLParticipantData::setParent: it
		gives the same answer on every machine. */
	if (isUpgradeRecorded(iToVersion))
		return true;
	CvSQLCommand kCommand(SQLCOMMAND_SCHEMA_UPGRADE_ADD);
	kCommand.addInt(iFromVersion); // :iFromVersion
	kCommand.addInt(iToVersion); // :iToVersion
	kCommand.addInt(iTurn); // :iTurn
	return kCommand.execute();
}
// XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)

bool SQLParticipantData::add(PlayerTypes ePlayer, const char* szLeaderKey,
	const char* szCivKey, bool bHumanAtJoin, int iTurn)
{
	if (!SQLGameData().isRegistered())
		return false;
	CvSQLCommand kCommand(SQLCOMMAND_PARTICIPANT_ADD);
	kCommand.addInt(ePlayer); // :iPlayerID
	kCommand.addText(szLeaderKey); // :szLeaderKey
	kCommand.addText(szCivKey); // :szCivKey
	kCommand.addInt(bHumanAtJoin ? 1 : 0); // :bHumanAtJoin
	kCommand.addInt(iTurn); // :iTurnJoined
	return kCommand.execute();
}

bool SQLParticipantData::setParent(PlayerTypes ePlayer, PlayerTypes eParent, int iTurn)
{
	// XANA: 12-21-2026 (Claude) Nothing is added to the record of a game that has its ending
	if (SQLGameData().isEnded())
		return false;
	/*	Reads before the write. They give the same answers on every machine,
		so every machine issues the command or none does. (Before the game
		is registered, nobody has a row.) */
	int const iChild = query(ePlayer);
	int const iParent = query(eParent);
	if (iChild < 0 || iParent < 0 || iParent >= iChild || queryParent(iChild) >= 0 ||
		iChild != queryNewest() || queryTurnJoined(iChild) != iTurn)
	{
		return false;
	}
	CvSQLCommand kCommand(SQLCOMMAND_PARTICIPANT_SET_PARENT);
	kCommand.addInt(ePlayer); // :iPlayerID
	kCommand.addInt(eParent); // :iParentPlayerID
	return kCommand.execute();
}

/*	A single row or none: an aggregate without GROUP BY. A read that can
	return several rows needs an ORDER BY on a unique key before the game may
	depend on the order of the rows. */
int SQLParticipantData::query(PlayerTypes ePlayer)
{
	SQLiteStatement kStatement("ParticipantOfSlot",
			"SELECT ifnull(max(iParticipantID), -1) FROM Participant "
			"WHERE iPlayerID = :iPlayerID;");
	if (kStatement.bind(":iPlayerID", static_cast<int>(ePlayer)) && kStatement.next())
		return kStatement.getInt(0);
	return -1;
}

// At most one row: the participant ID is the primary key
int SQLParticipantData::queryTurnJoined(int iParticipantID)
{
	SQLiteStatement kStatement("ParticipantTurnJoined",
			"SELECT iTurnJoined FROM Participant "
			"WHERE iParticipantID = :iParticipantID;");
	if (kStatement.bind(":iParticipantID", iParticipantID) && kStatement.next())
		return kStatement.getInt(0);
	return -1;
}

// One row: an aggregate without GROUP BY
int SQLParticipantData::queryNewest()
{
	SQLiteStatement kStatement("ParticipantNewest",
			"SELECT ifnull(max(iParticipantID), -1) FROM Participant;");
	if (kStatement.next())
		return kStatement.getInt(0);
	return -1;
}

// At most one row: the participant ID is the primary key
int SQLParticipantData::queryParent(int iParticipantID)
{
	SQLiteStatement kStatement("ParticipantParent",
			"SELECT ifnull(iParentParticipantID, -1) FROM Participant "
			"WHERE iParticipantID = :iParticipantID;");
	if (kStatement.bind(":iParticipantID", iParticipantID) && kStatement.next())
		return kStatement.getInt(0);
	return -1;
}
// XANA: 12-16-2026 Per-game database in the savegame (Claude)

// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
bool SQLParticipantData::addNames(int iParticipantID, const wchar_t* szLeaderName,
	const wchar_t* szCivName)
{
	CvSQLCommand kCommand(SQLCOMMAND_PARTICIPANT_NAME_ADD);
	kCommand.addInt(iParticipantID); // :iParticipantID
	// Display text: UTF-8, cut between two characters to what a command takes
	kCommand.addText(CvSQLCommand::utf8FromWide(szLeaderName)); // :szLeaderName
	kCommand.addText(CvSQLCommand::utf8FromWide(szCivName)); // :szCivName
	return kCommand.execute();
}

// One row: an aggregate without GROUP BY
int SQLParticipantData::queryUnnamedAfter(int iAfter)
{
	SQLiteStatement kStatement("ParticipantUnnamedAfter",
			"SELECT ifnull(min(iParticipantID), -1) FROM Participant "
			"WHERE iParticipantID > :iAfter AND iParticipantID NOT IN "
			"(SELECT iParticipantID FROM ParticipantName);");
	if (kStatement.bind(":iAfter", iAfter) && kStatement.next())
		return kStatement.getInt(0);
	return -1;
}

// At most one row: the participant ID is the primary key
CvString SQLParticipantData::queryLeaderKey(int iParticipantID)
{
	SQLiteStatement kStatement("ParticipantLeaderKey",
			"SELECT szLeaderKey FROM Participant WHERE iParticipantID = :iParticipantID;");
	if (kStatement.bind(":iParticipantID", iParticipantID) && kStatement.next())
		return kStatement.getText(0);
	return CvString();
}

// At most one row: the participant ID is the primary key
CvString SQLParticipantData::queryCivKey(int iParticipantID)
{
	SQLiteStatement kStatement("ParticipantCivKey",
			"SELECT szCivKey FROM Participant WHERE iParticipantID = :iParticipantID;");
	if (kStatement.bind(":iParticipantID", iParticipantID) && kStatement.next())
		return kStatement.getText(0);
	return CvString();
}

bool SQLParticipantData::setPersonality(int iParticipantID, const char* szLeaderKey,
	const char* szPersonalityKey, int iTurn)
{
	if (queryTurnJoined(iParticipantID) < 0)
		return false; // no such participant
	CvString const szLeader = SQLText::key(szLeaderKey);
	CvString const szKey = SQLText::key(szPersonalityKey);
	/*	A read before the write, as in setParent: it gives the same answer
		on every machine, so every machine issues the command or none does.
		Not left to the statement: a command that changes nothing would
		still be counted and hashed, and a savegame that lacks nothing has
		to load without a command. (XANA: 12-21-2026 (Claude) With one
		exception, a savegame that was written under AI Auto Play: the
		load ends Auto Play, and that is a row of control. See setControl.) */
	if (isPersonality(iParticipantID, szLeader, szKey))
		return true;
	CvSQLCommand kCommand(SQLCOMMAND_PARTICIPANT_PERSONALITY_ADD);
	kCommand.addInt(iParticipantID); // :iParticipantID
	kCommand.addInt(iTurn); // :iTurn
	kCommand.addText(szLeader); // :szLeaderKey
	kCommand.addText(szKey); // :szPersonalityKey
	return kCommand.execute();
}

// One row: an aggregate without GROUP BY
bool SQLParticipantData::isPersonality(int iParticipantID, const CvString& szLeaderKey,
	const CvString& szPersonalityKey)
{
	SQLiteStatement kStatement("ParticipantPersonalityIs",
			"SELECT count(*) FROM ParticipantPersonality WHERE iPersonalityID = "
			"(SELECT max(iPersonalityID) FROM ParticipantPersonality "
			"WHERE iParticipantID = :iParticipantID) "
			"AND ifnull(szLeaderKey, '') = :szLeaderKey "
			"AND ifnull(szPersonalityKey, '') = :szPersonalityKey;");
	return (kStatement.bind(":iParticipantID", iParticipantID) &&
			kStatement.bind(":szLeaderKey", szLeaderKey) &&
			kStatement.bind(":szPersonalityKey", szPersonalityKey) &&
			kStatement.next() && kStatement.getInt(0) > 0);
}

// One row: an aggregate without GROUP BY
int SQLParticipantData::queryPersonality(int iParticipantID)
{
	SQLiteStatement kStatement("ParticipantPersonalityOf",
			"SELECT ifnull(max(iPersonalityID), -1) FROM ParticipantPersonality "
			"WHERE iParticipantID = :iParticipantID;");
	if (kStatement.bind(":iParticipantID", iParticipantID) && kStatement.next())
		return kStatement.getInt(0);
	return -1;
}

// One row: an aggregate without GROUP BY
int SQLParticipantData::queryNewestPersonality()
{
	SQLiteStatement kStatement("ParticipantPersonalityNewest",
			"SELECT ifnull(max(iPersonalityID), -1) FROM ParticipantPersonality;");
	if (kStatement.next())
		return kStatement.getInt(0);
	return -1;
}

bool SQLParticipantData::setControl(int iParticipantID, const char* szControlKey, int iTurn)
{
	if (szControlKey == NULL || queryTurnJoined(iParticipantID) < 0)
		return false; // no such participant
	// A read before the write, as in setPersonality: only a change is a command
	/*	XANA: 12-21-2026 (Claude) CvGame::completeDatabase relies on that: at
		every load it asks about every living major civ, and only a player
		whom the load has changed gets a row (the one that AI Auto Play ran
		when the savegame was written). */
	if (queryControl(iParticipantID).compare(szControlKey) == 0)
		return true;
	CvSQLCommand kCommand(SQLCOMMAND_PARTICIPANT_CONTROL_ADD);
	kCommand.addInt(iParticipantID); // :iParticipantID
	kCommand.addInt(iTurn); // :iTurn
	kCommand.addText(szControlKey); // :szControlKey
	return kCommand.execute();
}

// One row: an aggregate without GROUP BY (over the one newest row, or none)
CvString SQLParticipantData::queryControl(int iParticipantID)
{
	SQLiteStatement kStatement("ParticipantControlOf",
			"SELECT ifnull(max(szControlKey), 'AI') FROM ParticipantControl "
			"WHERE iControlID = (SELECT max(iControlID) FROM ParticipantControl "
			"WHERE iParticipantID = :iParticipantID);");
	if (kStatement.bind(":iParticipantID", iParticipantID) && kStatement.next())
		return kStatement.getText(0);
	return CvString("AI");
}

// One row: an aggregate without GROUP BY
int SQLParticipantData::queryNewestControl()
{
	SQLiteStatement kStatement("ParticipantControlNewest",
			"SELECT ifnull(max(iControlID), -1) FROM ParticipantControl;");
	if (kStatement.next())
		return kStatement.getInt(0);
	return -1;
}

// XANA: 12-21-2026 The ending in the game's database (Claude)
bool SQLParticipantData::addEnd(int iParticipantID, int iScore, bool bAlive,
	PlayerTypes eTeamLeader, bool bAutoPlay)
{
	if (queryTurnJoined(iParticipantID) < 0)
		return false; // no such participant
	CvSQLCommand kCommand(SQLCOMMAND_PARTICIPANT_END_ADD);
	// Same order as the parameters in the command table
	kCommand.addInt(iParticipantID); // :iParticipantID
	kCommand.addInt(iScore); // :iScore
	kCommand.addInt(bAlive ? 1 : 0); // :bAlive
	kCommand.addInt(eTeamLeader); // :iTeamLeaderPlayerID
	kCommand.addInt(bAutoPlay ? 1 : 0); // :bAutoPlay
	return kCommand.execute();
}

bool SQLParticipantData::addEndOfFormer(int iParticipantID)
{
	if (queryTurnJoined(iParticipantID) < 0)
		return false; // no such participant
	CvSQLCommand kCommand(SQLCOMMAND_PARTICIPANT_END_ADD);
	kCommand.addInt(iParticipantID); // :iParticipantID
	kCommand.addInt(0); // :iScore
	kCommand.addInt(0); // :bAlive
	kCommand.addInt(NO_PLAYER); // :iTeamLeaderPlayerID (nobody)
	kCommand.addInt(-1); // :bAutoPlay (no value)
	return kCommand.execute();
}

// One row: an aggregate without GROUP BY
int SQLParticipantData::queryWithoutEndAfter(int iAfter)
{
	SQLiteStatement kStatement("ParticipantWithoutEndAfter",
			"SELECT ifnull(min(iParticipantID), -1) FROM Participant "
			"WHERE iParticipantID > :iAfter AND iParticipantID NOT IN "
			"(SELECT iParticipantID FROM ParticipantEnd);");
	if (kStatement.bind(":iAfter", iAfter) && kStatement.next())
		return kStatement.getInt(0);
	return -1;
}
// XANA: 12-21-2026 The ending in the game's database (Claude)

CvString SQLText::key(const char* szType)
{
	if (szType == NULL)
		return CvString();
	CvString const szKey(szType);
	int const iLength = static_cast<int>(szKey.length());
	if (iLength > MAX_SQLCOMMAND_TEXT_LENGTH ||
		!CvSQLCommand::isWellFormedUTF8(szKey.c_str(), iLength))
	{
		return CvString(); // not a text that a command takes
	}
	return szKey;
}

// One row: an aggregate without GROUP BY
bool SQLSettingsData::isRecorded()
{
	SQLiteStatement kStatement("SettingsIsRecorded",
			"SELECT count(*) FROM GameSettings;");
	return (kStatement.next() && kStatement.getInt(0) > 0);
}

bool SQLSettingsData::add(int iModID, const char* szModName,
	const wchar_t* szMapScriptName, int iMapWidth, int iMapHeight, int iStartYear,
	int iMaxTurns, bool bScenario)
{
	if (!DB.isValid() || !SQLGameData().isRegistered() || isRecorded())
		return false;
	CvSQLCommand kCommand(SQLCOMMAND_SETTINGS_ADD);
	// Same order as the parameters in the command table
	kCommand.addInt(iModID); // :iModID
	/*	The folder's name is a narrow string of the game (ANSI code page):
		what is printable ASCII. The map script's name is wide: UTF-8. */
	kCommand.addText(CvSQLCommand::asciiFromNarrow(szModName)); // :szModName
	kCommand.addText(CvSQLCommand::utf8FromWide(szMapScriptName)); // :szMapScriptName
	kCommand.addInt(iMapWidth); // :iMapWidth
	kCommand.addInt(iMapHeight); // :iMapHeight
	kCommand.addInt(iStartYear); // :iStartYear
	kCommand.addInt(iMaxTurns); // :iMaxTurns
	kCommand.addInt(bScenario ? 1 : 0); // :bScenario
	return kCommand.execute();
}

bool SQLSettingsData::setLabels(const char* szSeries, const char* szSeason, bool bUWAI)
{
	if (!DB.isValid() || !isRecorded())
		return false;
	CvSQLCommand kCommand(SQLCOMMAND_SETTINGS_SET_LABELS);
	/*	Free text from the game's narrow strings (the ANSI code page):
		what is printable ASCII, cut to what a command takes. */
	kCommand.addText(CvSQLCommand::asciiFromNarrow(szSeries)); // :szSeries
	kCommand.addText(CvSQLCommand::asciiFromNarrow(szSeason)); // :szSeason
	kCommand.addInt(bUWAI ? 1 : 0); // :bUWAI
	return kCommand.execute();
}

bool SQLSettingsData::setKey(SQLSettingKeyTypes eSetting, const CvString& szKey)
{
	/*	(The statement would take any number, change nothing for one that it
		does not know, and report success.) */
	int const iSetting = static_cast<int>(eSetting);
	if (iSetting < 0 || iSetting >= NUM_SQLSETTING_KEYS || !DB.isValid() || !isRecorded())
		return false;
	CvSQLCommand kCommand(SQLCOMMAND_SETTINGS_SET_KEY);
	kCommand.addInt(iSetting); // :iSetting
	kCommand.addText(szKey); // :szKey
	return kCommand.execute();
}

bool SQLSettingsData::addOption(const CvString& szOptionKey)
{
	CvSQLCommand kCommand(SQLCOMMAND_GAME_OPTION_ADD);
	kCommand.addText(szOptionKey); // :szOptionKey
	return kCommand.execute();
}

bool SQLSettingsData::addVictory(const CvString& szVictoryKey)
{
	CvSQLCommand kCommand(SQLCOMMAND_GAME_VICTORY_ADD);
	kCommand.addText(szVictoryKey); // :szVictoryKey
	return kCommand.execute();
}
// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)

// XANA: 12-20-2026 War history in the game's database (Claude)
bool SQLWarData::add(int iTurn, PlayerTypes eDeclarer, PlayerTypes eTarget,
	int iDeclarerTeam, int iTargetTeam, const char* szCauseKey,
	const char* szWarPlanKey, PlayerTypes eSponsor)
{
	if (!SQLGameData().isRegistered())
		return false;
	CvSQLCommand kCommand(SQLCOMMAND_WAR_ADD);
	// Same order as the parameters in the command table
	kCommand.addInt(iTurn); // :iTurn
	kCommand.addInt(eDeclarer); // :iDeclarerPlayerID
	kCommand.addInt(eTarget); // :iTargetPlayerID
	kCommand.addInt(iDeclarerTeam); // :iDeclarerTeamID
	kCommand.addInt(iTargetTeam); // :iTargetTeamID
	kCommand.addText(szCauseKey); // :szCauseKey
	kCommand.addText(szWarPlanKey); // :szWarPlanKey
	kCommand.addInt(eSponsor); // :iSponsorPlayerID
	return kCommand.execute();
}

bool SQLWarData::setUtility(int iWarID, int iDeclarerUtility, int iTargetUtility)
{
	CvSQLCommand kCommand(SQLCOMMAND_WAR_SET_UTILITY);
	kCommand.addInt(iWarID); // :iWarID
	kCommand.addInt(iDeclarerUtility); // :iDeclarerUtility
	kCommand.addInt(iTargetUtility); // :iTargetUtility
	return kCommand.execute();
}

// XANA: 12-21-2026 The evaluation record of a war (Claude)
bool SQLWarData::addEvaluation(int iWarID, PlayerTypes eAgainst, int iDeclarerBaseUtility,
	int iTargetBaseUtility, int iDeclarerPersonality, int iAgainstPersonality)
{
	CvSQLCommand kCommand(SQLCOMMAND_WAR_EVALUATION_ADD);
	// Same order as the parameters in the command table
	kCommand.addInt(iWarID); // :iWarID
	kCommand.addInt(eAgainst); // :iAgainstPlayerID
	kCommand.addInt(iDeclarerBaseUtility); // :iDeclarerBaseUtility
	kCommand.addInt(iTargetBaseUtility); // :iTargetBaseUtility
	kCommand.addInt(iDeclarerPersonality); // :iDeclarerPersonalityID
	kCommand.addInt(iAgainstPersonality); // :iAgainstPersonalityID
	return kCommand.execute();
}
// XANA: 12-21-2026 The evaluation record of a war (Claude)

// One row: an aggregate without GROUP BY
int SQLWarData::queryOpen(int iTeamA, int iTeamB)
{
	SQLiteStatement kStatement("WarOpenOfPair",
			"SELECT ifnull(max(iWarID), -1) FROM War WHERE iEndTurn IS NULL AND "
			"((iDeclarerTeamID = :iTeamA AND iTargetTeamID = :iTeamB) OR "
			"(iDeclarerTeamID = :iTeamB AND iTargetTeamID = :iTeamA));");
	if (kStatement.bind(":iTeamA", iTeamA) && kStatement.bind(":iTeamB", iTeamB) &&
		kStatement.next())
	{
		return kStatement.getInt(0);
	}
	return -1;
}

bool SQLWarData::end(int iWarID, int iTurn, const char* szEndKey, int iLoserTeam)
{
	CvSQLCommand kCommand(SQLCOMMAND_WAR_END);
	kCommand.addInt(iWarID); // :iWarID
	kCommand.addInt(iTurn); // :iTurn
	kCommand.addText(szEndKey); // :szEndKey
	kCommand.addInt(iLoserTeam); // :iLoserTeamID
	return kCommand.execute();
}

// One row: an aggregate without GROUP BY
int SQLWarData::queryCapitulated(int iTurn, int iTeamA, int iTeamB)
{
	SQLiteStatement kStatement("WarCapitulatedOfPair",
			"SELECT ifnull(max(iWarID), -1) FROM War WHERE iEndTurn = :iTurn AND "
			"szEndKey = 'CAPITULATION' AND iLoserParticipantID IS NULL AND "
			"((iDeclarerTeamID = :iTeamA AND iTargetTeamID = :iTeamB) OR "
			"(iDeclarerTeamID = :iTeamB AND iTargetTeamID = :iTeamA));");
	if (kStatement.bind(":iTurn", iTurn) && kStatement.bind(":iTeamA", iTeamA) &&
		kStatement.bind(":iTeamB", iTeamB) && kStatement.next())
	{
		return kStatement.getInt(0);
	}
	return -1;
}

bool SQLWarData::setLoser(int iWarID, int iLoserTeam)
{
	CvSQLCommand kCommand(SQLCOMMAND_WAR_SET_LOSER);
	kCommand.addInt(iWarID); // :iWarID
	kCommand.addInt(iLoserTeam); // :iLoserTeamID
	return kCommand.execute();
}

// One row: an aggregate without GROUP BY
int SQLWarData::queryNewest()
{
	SQLiteStatement kStatement("WarNewest",
			"SELECT ifnull(max(iWarID), -1) FROM War;");
	if (kStatement.next())
		return kStatement.getInt(0);
	return -1;
}
// XANA: 12-20-2026 War history in the game's database (Claude)

// XANA: 12-21-2026 First contacts in the game's database (Claude)
bool SQLContactData::add(PlayerTypes ePlayer, PlayerTypes eOther, int iTurn,
	bool bInheritedWar)
{
	if (!SQLGameData().isRegistered())
		return false;
	CvSQLCommand kCommand(SQLCOMMAND_CONTACT_ADD);
	// Same order as the parameters in the command table
	kCommand.addInt(ePlayer); // :iPlayerID
	kCommand.addInt(eOther); // :iOtherPlayerID
	kCommand.addInt(iTurn); // :iTurn
	kCommand.addInt(bInheritedWar ? 1 : 0); // :bInheritedWar
	return kCommand.execute();
}

// One row: an aggregate without GROUP BY
bool SQLContactData::isRecorded(int iParticipantID, int iOtherParticipantID)
{
	SQLiteStatement kStatement("ContactOfPair",
			"SELECT count(*) FROM Contact WHERE "
			"iParticipantID = min(:iParticipantID, :iOtherParticipantID) AND "
			"iOtherParticipantID = max(:iParticipantID, :iOtherParticipantID);");
	return (kStatement.bind(":iParticipantID", iParticipantID) &&
			kStatement.bind(":iOtherParticipantID", iOtherParticipantID) &&
			kStatement.next() && kStatement.getInt(0) > 0);
}
// XANA: 12-21-2026 First contacts in the game's database (Claude)

// XANA: 12-21-2026 Eliminations in the game's database (Claude)
bool SQLEliminationData::setLastCityLoss(int iParticipantID, int iTurn,
	const char* szCauseKey, PlayerTypes eTaker)
{
	if (SQLParticipantData().queryTurnJoined(iParticipantID) < 0)
		return false; // no such participant
	CvSQLCommand kCommand(SQLCOMMAND_LAST_CITY_LOSS_SET);
	// Same order as the parameters in the command table
	kCommand.addInt(iParticipantID); // :iParticipantID
	kCommand.addInt(iTurn); // :iTurn
	kCommand.addText(szCauseKey); // :szCauseKey
	kCommand.addInt(eTaker); // :iTakerPlayerID
	return kCommand.execute();
}

/*	One row: aggregates without GROUP BY (over the participant's one note,
	or over none). */
bool SQLEliminationData::queryNote(int iParticipantID, int iTurn, CvString& szCauseKey,
	int& iTakerParticipantID)
{
	SQLiteStatement kStatement("EliminationNote",
			"SELECT count(*), ifnull(max(szCauseKey), ''), "
			"ifnull(max(iTakerParticipantID), -1) FROM LastCityLoss "
			"WHERE iParticipantID = :iParticipantID "
			"AND iTurn BETWEEN :iTurn - 1 AND :iTurn "
			// XANA: 12-22-2026 Any death ends the life in which the note was made (ChatGPT)
			"AND iEliminationsBefore IS NOT NULL "
			"AND NOT EXISTS (SELECT 1 FROM Elimination "
			"WHERE Elimination.iEliminationID >= LastCityLoss.iEliminationsBefore "
			"AND Elimination.iParticipantID = LastCityLoss.iParticipantID);");
	if (!kStatement.bind(":iParticipantID", iParticipantID) ||
		!kStatement.bind(":iTurn", iTurn) || !kStatement.next() ||
		kStatement.getInt(0) <= 0)
	{
		return false;
	}
	szCauseKey = kStatement.getText(1);
	iTakerParticipantID = kStatement.getInt(2);
	return true;
}

bool SQLEliminationData::add(int iParticipantID, int iTurn, const char* szCauseKey,
	int iTakerParticipantID, int iScore, bool bConfirmed)
{
	if (SQLParticipantData().queryTurnJoined(iParticipantID) < 0)
		return false; // no such participant
	CvSQLCommand kCommand(SQLCOMMAND_ELIMINATION_ADD);
	kCommand.addInt(iParticipantID); // :iParticipantID
	kCommand.addInt(iTurn); // :iTurn
	kCommand.addText(szCauseKey); // :szCauseKey
	kCommand.addInt(iTakerParticipantID); // :iTakerParticipantID
	kCommand.addInt(iScore); // :iScore
	kCommand.addInt(bConfirmed ? 1 : 0); // :bConfirmed
	return kCommand.execute();
}

// One row: an aggregate without GROUP BY
int SQLEliminationData::queryNewest()
{
	SQLiteStatement kStatement("EliminationNewest",
			"SELECT ifnull(max(iEliminationID), -1) FROM Elimination;");
	if (kStatement.next())
		return kStatement.getInt(0);
	return -1;
}
// XANA: 12-21-2026 Eliminations in the game's database (Claude)

#ifdef SQL_EXAMPLE_COMMANDS // XANA: 12-16-2026 Host tests only (Claude)
// XANA: 12-14-2026 SQL command net message (Claude)
/*	UI side of the example. Builds the command from the player's input and
	hands it to the net message system. Nothing is written here: the active
	player's machine receives its own message like every other machine, and
	writes then (CvNetSQLCommand::Execute). */
bool SQLLeaderNoteData::send(LeaderHeadTypes eLeader, const CvString& szNote)
{
	const CvGame& kGame = GC.getGame();
	CvSQLCommand kCommand(SQLCOMMAND_LEADER_NOTE_SET);
	// Same order as the parameters in the command table
	kCommand.addInt(kGame.getActivePlayer()); // :iPlayerID
	kCommand.addInt(eLeader); // :iLeaderID
	kCommand.addInt(kGame.getGameTurn()); // :iTurn
	kCommand.addText(szNote); // :szNote
	return CvMessageControl::getInstance().sendSQLCommand(kCommand);
}

bool SQLLeaderNoteData::sendClear(LeaderHeadTypes eLeader)
{
	CvSQLCommand kCommand(SQLCOMMAND_LEADER_NOTE_CLEAR);
	kCommand.addInt(GC.getGame().getActivePlayer()); // :iPlayerID
	kCommand.addInt(eLeader); // :iLeaderID
	return CvMessageControl::getInstance().sendSQLCommand(kCommand);
}

/*	A read is an ordinary local statement. The primary key makes the result
	a single row; a query that can return several rows needs an ORDER BY
	before the game may depend on the order. */
CvString SQLLeaderNoteData::query(PlayerTypes ePlayer, LeaderHeadTypes eLeader)
{
	const CvString szName("LeaderNoteQuery");
	const CvString szSQL("SELECT szNote FROM LeaderNotes "
			"WHERE iPlayerID = :iPlayerID AND iLeaderID = :iLeaderID;");
	SQLiteStatement kStatement(szName, szSQL);
	if (kStatement.bind(":iPlayerID", static_cast<int>(ePlayer)) &&
		kStatement.bind(":iLeaderID", static_cast<int>(eLeader)) &&
		kStatement.next())
	{
		return kStatement.getText(0);
	}
	return CvString();
}

/*	Simulation side of the example. Every machine reaches the calling code
	by itself, so every machine executes the command directly. Sending
	would be wrong here: every machine with a player at it would send its
	own copy. (For this command the send is refused anyway, because the
	command table does not offer it to the network.) */
bool SQLWarHistoryData::record(LeaderHeadTypes eAggressor, LeaderHeadTypes eTarget)
{
	CvSQLCommand kCommand(SQLCOMMAND_WAR_DECLARED);
	kCommand.addInt(GC.getGame().getGameTurn()); // :iTurn
	kCommand.addInt(eAggressor); // :iAggressorLeaderID
	kCommand.addInt(eTarget); // :iTargetLeaderID
	return kCommand.execute();
}

int SQLWarHistoryData::count(LeaderHeadTypes eAggressor, LeaderHeadTypes eTarget)
{
	const CvString szName("WarHistoryCount");
	const CvString szSQL("SELECT count(*) FROM WarHistory "
			"WHERE iAggressorLeaderID = :iAggressorLeaderID "
			"AND iTargetLeaderID = :iTargetLeaderID;");
	SQLiteStatement kStatement(szName, szSQL);
	if (kStatement.bind(":iAggressorLeaderID", static_cast<int>(eAggressor)) &&
		kStatement.bind(":iTargetLeaderID", static_cast<int>(eTarget)) &&
		kStatement.next())
	{
		return kStatement.getInt(0);
	}
	return 0;
}
// XANA: 12-14-2026 SQL command net message (Claude)
#endif // SQL_EXAMPLE_COMMANDS
