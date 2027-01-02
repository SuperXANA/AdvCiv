// XANA: 10-04-2025 Data Storage Interface for Advanced Civ
#include "CvGameCoreDLL.h"
#include "CvSQLStructs.h"
#include "CvDatabaseManager.h"
#include "CvDatabaseFwd.h"
#include "CvDatabaseQuery.h"
#include "SQLiteTransaction.h"
#include "SQLiteStatement.h"
#include "SQLiteValue.h"
// XANA: 12-14-2026 SQL command net message (Claude)
#include "CvSQLCommand.h"
#include "CvMessageControl.h"
#include "CvGame.h"
// XANA: 12-14-2026 SQL command net message (Claude)
#include "CvSeedData.h" // XANA: 12-23-2026 The seed in the game's database (Claude)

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

// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
/*	The two labels as the settings row has them; empty for a label that
	the game does not have. False if there is no such row. */
bool SQLSettingsData::queryLabels(CvString& szSeries, CvString& szSeason)
{
	szSeries.clear();
	szSeason.clear();
	if (!DB.isValid())
		return false;
	SQLiteStatement kStatement("SettingsLabelsQuery",
			"SELECT ifnull(szSeries, ''), ifnull(szSeason, '') FROM GameSettings;");
	if (!kStatement.next())
		return false;
	szSeries = kStatement.getText(0);
	szSeason = kStatement.getText(1);
	return true;
}
// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)

// XANA: 01-02-2027 Game labels changed in the running game (Claude)
/*	Whether UWAI was in charge, as the settings row has it. False, and bUWAI
	false, if there is no such row or the row has no value. */
bool SQLSettingsData::queryUWAI(bool& bUWAI)
{
	bUWAI = false;
	if (!DB.isValid())
		return false;
	SQLiteStatement kStatement("SettingsUWAIQuery",
			"SELECT bUWAI FROM GameSettings;");
	if (!kStatement.next() || kStatement.isNull(0))
		return false;
	bUWAI = (kStatement.getInt(0) != 0);
	return true;
}
// XANA: 01-02-2027 Game labels changed in the running game (Claude)

// XANA: 01-01-2027 Game labels typed in the game (Claude)
bool SQLSettingsData::setMatch(const char* szMatch)
{
	if (!DB.isValid() || !isRecorded())
		return false;
	CvSQLCommand kCommand(SQLCOMMAND_SETTINGS_SET_MATCH);
	// Free text like the two other labels: what is printable ASCII, cut to what a command takes
	kCommand.addText(CvSQLCommand::asciiFromNarrow(szMatch)); // :szMatch
	return kCommand.execute();
}

/*	The Match as the settings row has it; empty for a game that has none.
	False if there is no such row. */
bool SQLSettingsData::queryMatch(CvString& szMatch)
{
	szMatch.clear();
	if (!DB.isValid())
		return false;
	SQLiteStatement kStatement("SettingsMatchQuery",
			"SELECT ifnull(szMatch, '') FROM GameSettings;");
	if (!kStatement.next())
		return false;
	szMatch = kStatement.getText(0);
	return true;
}
// XANA: 01-01-2027 Game labels typed in the game (Claude)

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

// XANA: 12-23-2026 The seed in the game's database (Claude)
namespace
{
	/*	XANA: 12-23-2026 The reader of the seed (Claude): a key that the
		reader takes from the archive file is one that a command takes. (An
		array of -1 elements does not compile.) */
	typedef char SeedKeyIsCommandText[
			Seed::MAX_KEY_BYTES == MAX_SQLCOMMAND_TEXT_LENGTH ? 1 : -1];

	/*	Whether a command takes szText as a text value: well-formed UTF-8
		without a NUL, of at most 127 bytes; and not empty, unless it may be. */
	bool isSeedText(std::string const& szText, bool bMayBeEmpty)
	{
		if (szText.empty())
			return bMayBeEmpty;
		return (szText.length() <= static_cast<size_t>(MAX_SQLCOMMAND_TEXT_LENGTH) &&
				CvSQLCommand::isWellFormedUTF8(szText.c_str(), static_cast<int>(szText.length())));
	}

	// The numbers of a leader row and of a pair row that are sums of utilities or votes: they can be negative
	bool isSignedLeaderValue(int iValue)
	{
		return (iValue == Seed::LEADER_DECLARER_UTILITY_SUM || iValue == Seed::LEADER_DECLARER_BASE_SUM ||
				iValue == Seed::LEADER_TARGET_UTILITY_SUM || iValue == Seed::LEADER_TARGET_BASE_SUM);
	}
	bool isSignedPairValue(int iValue)
	{
		return (iValue == Seed::PAIR_VOTE_SUM ||
				iValue == Seed::PAIR_DECLARER_UTILITY_SUM || iValue == Seed::PAIR_DECLARER_BASE_SUM ||
				iValue == Seed::PAIR_TARGET_UTILITY_SUM || iValue == Seed::PAIR_TARGET_BASE_SUM);
	}

	// -1, 0 or 1: the order of two texts by their bytes, as std::string has it
	int compareText(std::string const& szFirst, std::string const& szSecond)
	{
		int const iOrder = szFirst.compare(szSecond);
		return (iOrder < 0 ? -1 : (iOrder > 0 ? 1 : 0));
	}

	// Whether one of iCount numbers from piValues on is not 0
	bool isAnySet(const int* piValues, int iCount)
	{
		for (int i = 0; i < iCount; i++)
		{
			if (piValues[i] != 0)
				return true;
		}
		return false;
	}

	/*	The two commands of table SeedInfo. The second only if one of its
		numbers is not 0. */
	bool writeSeedInfo(const char* szStateKey, Seed::Counts const& kCounts, bool bWinsOnly = false)
	{
		CvSQLCommand kCommand(SQLCOMMAND_SEED_INFO_ADD);
		kCommand.addText(CvString(szStateKey)); // :szStateKey
		kCommand.addInt(bWinsOnly ? SQL_SEED_WINS_VERSION : SQL_SEED_VERSION); // :iSeedVersion
		kCommand.addInt(kCounts.iGamesAsked); // :iGamesAsked
		kCommand.addInt(kCounts.iMinTurns); // :iMinTurns
		kCommand.addInt(kCounts.iGamesSeen); // :iGamesSeen
		kCommand.addInt(kCounts.iGamesInHistory); // :iGamesInHistory
		kCommand.addInt(kCounts.iGamesUsed); // :iGamesUsed
		kCommand.addInt(kCounts.iScope); // :iScope  XANA: 12-23-2026 (Claude)
		if (!kCommand.execute())
			return false;
		if (kCounts.iGamesChanged == 0 && kCounts.iGamesShort == 0 &&
			kCounts.iGamesOld == 0 && kCounts.iGamesBeyond == 0 &&
			kCounts.iGamesOutside == 0) // XANA: 12-23-2026 (Claude) iGamesOutside
		{
			return true;
		}
		CvSQLCommand kLeftOut(SQLCOMMAND_SEED_INFO_SET_LEFT_OUT);
		kLeftOut.addInt(kCounts.iGamesChanged); // :iGamesChanged
		kLeftOut.addInt(kCounts.iGamesShort); // :iGamesShort
		kLeftOut.addInt(kCounts.iGamesOld); // :iGamesOld
		kLeftOut.addInt(kCounts.iGamesBeyond); // :iGamesBeyond
		kLeftOut.addInt(kCounts.iGamesOutside); // :iGamesOutside  XANA: 12-23-2026 (Claude)
		return kLeftOut.execute();
	}

	// Whether the numbers of table SeedInfo are such as a command writes
	bool isSeedCounts(Seed::Counts const& kCounts)
	{
		return (kCounts.iGamesAsked >= -1 && kCounts.iMinTurns >= 0 &&
				kCounts.iGamesSeen >= 0 && kCounts.iGamesInHistory >= 0 &&
				kCounts.iGamesUsed >= 0 && kCounts.iGamesChanged >= 0 &&
				kCounts.iGamesShort >= 0 && kCounts.iGamesOld >= 0 &&
				kCounts.iGamesBeyond >= 0 &&
				// XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
				kCounts.iScope >= 0 && kCounts.iScope < Seed::NUM_SCOPE_TYPES &&
				kCounts.iGamesOutside >= 0);
	}

	// One row of four numbers behind a key of one or two IDs (the utility commands)
	bool writeSeedUtility(SQLCommandTypes eCommand, int iLeader, int iOther,
		const int* piValues)
	{
		CvSQLCommand kCommand(eCommand);
		kCommand.addInt(iLeader); // :iSeedLeaderID
		if (iOther >= 0)
			kCommand.addInt(iOther); // :iOtherSeedLeaderID
		for (int i = 0; i < 4; i++)
			kCommand.addInt(piValues[i]); // :iSum, :iCount, :iBaseSum, :iBaseCount
		return kCommand.execute();
	}
}

bool SQLSeedData::isRecorded()
{
	SQLiteStatement kStatement("SeedIsRecorded", "SELECT count(*) FROM SeedInfo;");
	return (kStatement.next() && kStatement.getInt(0) > 0);
}

CvString SQLSeedData::queryState()
{
	// (an aggregate: one row, also for an empty table)
	SQLiteStatement kStatement("SeedState", "SELECT ifnull(max(szStateKey), '') FROM SeedInfo;");
	if (!kStatement.next())
		return CvString();
	return kStatement.getText(0);
}

int SQLSeedData::queryLeaders()
{
	SQLiteStatement kStatement("SeedLeaders", "SELECT count(*) FROM SeedLeader;");
	return (kStatement.next() ? kStatement.getInt(0) : -1);
}

int SQLSeedData::queryPairs()
{
	SQLiteStatement kStatement("SeedPairs", "SELECT count(*) FROM SeedPair;");
	return (kStatement.next() ? kStatement.getInt(0) : -1);
}

int SQLSeedData::queryVictories()
{
	SQLiteStatement kStatement("SeedVictories", "SELECT count(*) FROM SeedVictory;");
	return (kStatement.next() ? kStatement.getInt(0) : -1);
}

int SQLSeedData::rowBytes(Seed::Stage const& kStage)
{
	return Seed::rowBytes(kStage);
}

const char* SQLSeedData::validate(Seed::Stage const& kStage)
{
	if (kStage.labels.size() > static_cast<size_t>(Seed::MAX_LABELS) ||
		kStage.leaders.size() > static_cast<size_t>(Seed::MAX_LEADERS) ||
		kStage.pairs.size() > static_cast<size_t>(Seed::MAX_PAIRS) ||
		kStage.victories.size() > static_cast<size_t>(Seed::MAX_VICTORIES) ||
		kStage.endings.size() > static_cast<size_t>(Seed::MAX_ENDINGS) ||
		rowBytes(kStage) > Seed::MAX_BYTES)
	{
		return "too large";
	}
	if (!isSeedCounts(kStage.kCounts))
		return "bad counts";
	int const iLabels = static_cast<int>(kStage.labels.size());
	int const iLeaders = static_cast<int>(kStage.leaders.size());
	for (int i = 0; i < iLabels; i++)
	{
		Seed::Label const& kLabel = kStage.labels[i];
		if (!isSeedText(kLabel.szSeries, true) || !isSeedText(kLabel.szSeason, true))
			return "bad label";
		if (i > 0)
		{
			Seed::Label const& kBefore = kStage.labels[i - 1];
			int iOrder = compareText(kBefore.szSeries, kLabel.szSeries);
			if (iOrder == 0)
				iOrder = compareText(kBefore.szSeason, kLabel.szSeason);
			if (iOrder >= 0)
				return "bad order";
		}
	}
	for (int i = 0; i < iLeaders; i++)
	{
		Seed::Leader const& kLeader = kStage.leaders[i];
		if (!isSeedText(kLeader.szLeaderKey, false) || !isSeedText(kLeader.szPersonalityKey, true) ||
			kLeader.iPlayed < 0 || kLeader.iPlayed >= Seed::NUM_PLAYED_TYPES)
		{
			return "bad leader";
		}
		for (int j = 0; j < Seed::NUM_LEADER_VALUES; j++)
		{
			if (kLeader.aiValue[j] < 0 && !isSignedLeaderValue(j))
				return "bad leader";
		}
		if (i > 0)
		{
			Seed::Leader const& kBefore = kStage.leaders[i - 1];
			int iOrder = compareText(kBefore.szLeaderKey, kLeader.szLeaderKey);
			if (iOrder == 0)
				iOrder = compareText(kBefore.szPersonalityKey, kLeader.szPersonalityKey);
			if (iOrder == 0)
				iOrder = (kBefore.iPlayed < kLeader.iPlayed ? -1 : (kBefore.iPlayed > kLeader.iPlayed ? 1 : 0));
			if (iOrder >= 0)
				return "bad order";
		}
	}
	for (size_t i = 0; i < kStage.pairs.size(); i++)
	{
		Seed::Pair const& kPair = kStage.pairs[i];
		if (kPair.iLeader < 0 || kPair.iLeader >= iLeaders ||
			kPair.iOther < 0 || kPair.iOther >= iLeaders)
		{
			return "bad pair";
		}
		for (int j = 0; j < Seed::NUM_PAIR_VALUES; j++)
		{
			if (kPair.aiValue[j] < 0 && !isSignedPairValue(j))
				return "bad pair";
		}
		if (i > 0)
		{
			Seed::Pair const& kBefore = kStage.pairs[i - 1];
			if (kBefore.iLeader > kPair.iLeader ||
				(kBefore.iLeader == kPair.iLeader && kBefore.iOther >= kPair.iOther))
			{
				return "bad order";
			}
		}
	}
	for (size_t i = 0; i < kStage.victories.size(); i++)
	{
		Seed::Victory const& kVictory = kStage.victories[i];
		if (kVictory.iLeader < 0 || kVictory.iLeader >= iLeaders ||
			kVictory.iLabel < 0 || kVictory.iLabel >= iLabels ||
			!isSeedText(kVictory.szCivKey, false) || !isSeedText(kVictory.szVictoryKey, false) ||
			(kStage.bWinsOnly ?
				(kVictory.iGamesEnabled != -1 || kVictory.iGamesRetired != -1 ||
				(kVictory.iWins == 0 && kVictory.iWinsUnverified == 0)) :
				(kVictory.iGamesEnabled < 0 || kVictory.iGamesRetired < 0)) ||
			kVictory.iWins < 0 || kVictory.iWinsUnverified < 0)
		{
			return "bad victory";
		}
		if (i > 0)
		{
			Seed::Victory const& kBefore = kStage.victories[i - 1];
			int iOrder = (kBefore.iLeader < kVictory.iLeader ? -1 : (kBefore.iLeader > kVictory.iLeader ? 1 : 0));
			if (iOrder == 0)
				iOrder = (kBefore.iLabel < kVictory.iLabel ? -1 : (kBefore.iLabel > kVictory.iLabel ? 1 : 0));
			if (iOrder == 0)
				iOrder = compareText(kBefore.szCivKey, kVictory.szCivKey);
			if (iOrder == 0)
				iOrder = compareText(kBefore.szVictoryKey, kVictory.szVictoryKey);
			if (iOrder >= 0)
				return "bad order";
		}
	}
	for (size_t i = 0; i < kStage.endings.size(); i++)
	{
		Seed::Ending const& kEnding = kStage.endings[i];
		if (!isSeedText(kEnding.szEndKey, false) || kEnding.iGames <= 0)
			return "bad ending";
		if (i > 0 && compareText(kStage.endings[i - 1].szEndKey, kEnding.szEndKey) >= 0)
			return "bad order";
	}
	return NULL;
}

bool SQLSeedData::publish(Seed::Stage const& kStage)
{
	if (!DB.isValid() || isRecorded() || validate(kStage) != NULL)
		return false;
	SQLiteTransaction kTransaction;
	if (!kTransaction.isValid())
		return false;
	bool bWritten = true;
	for (size_t i = 0; bWritten && i < kStage.labels.size(); i++)
	{
		CvSQLCommand kCommand(SQLCOMMAND_SEED_LABEL_ADD);
		kCommand.addInt(static_cast<int>(i)); // :iSeedLabelID
		kCommand.addText(CvString(kStage.labels[i].szSeries.c_str())); // :szSeries
		kCommand.addText(CvString(kStage.labels[i].szSeason.c_str())); // :szSeason
		bWritten = kCommand.execute();
	}
	for (size_t i = 0; bWritten && i < kStage.leaders.size(); i++)
	{
		Seed::Leader const& kLeader = kStage.leaders[i];
		int const iLeader = static_cast<int>(i);
		const int* const piValue = kLeader.aiValue;
		CvSQLCommand kCommand(SQLCOMMAND_SEED_LEADER_ADD);
		kCommand.addInt(iLeader); // :iSeedLeaderID
		kCommand.addText(CvString(kLeader.szLeaderKey.c_str())); // :szLeaderKey
		kCommand.addText(CvString(kLeader.szPersonalityKey.c_str())); // :szPersonalityKey
		kCommand.addInt(kLeader.iPlayed); // :iPlayed
		kCommand.addInt(piValue[Seed::LEADER_APPEARANCES]); // :iAppearances
		kCommand.addInt(piValue[Seed::LEADER_WINS]); // :iWins
		kCommand.addInt(piValue[Seed::LEADER_ELIMINATIONS]); // :iEliminations
		kCommand.addInt(piValue[Seed::LEADER_CONQUESTS]); // :iConquests
		bWritten = kCommand.execute();
		// The other columns are 0 unless a command says otherwise
		if (bWritten && (isAnySet(piValue + Seed::LEADER_SCORE_SUM, 4) ||
			isAnySet(piValue + Seed::LEADER_WARS_WON, 2)))
		{
			CvSQLCommand kStanding(SQLCOMMAND_SEED_LEADER_SET_STANDING);
			kStanding.addInt(iLeader); // :iSeedLeaderID
			kStanding.addInt(piValue[Seed::LEADER_SCORE_SUM]); // :iScoreSum
			kStanding.addInt(piValue[Seed::LEADER_SCORE_COUNT]); // :iScoreCount
			kStanding.addInt(piValue[Seed::LEADER_TURNS_PLAYER]); // :iTurnsPlayer
			kStanding.addInt(piValue[Seed::LEADER_TURNS_AI]); // :iTurnsAI
			kStanding.addInt(piValue[Seed::LEADER_WARS_WON]); // :iWarsWon
			kStanding.addInt(piValue[Seed::LEADER_WARS_LOST]); // :iWarsLost
			bWritten = kStanding.execute();
		}
		if (bWritten && isAnySet(piValue + Seed::LEADER_DECLARED_DIRECT, 6))
		{
			CvSQLCommand kWars(SQLCOMMAND_SEED_LEADER_SET_WARS);
			kWars.addInt(iLeader); // :iSeedLeaderID
			for (int j = 0; j < 6; j++) // :iDeclaredDirect to :iReceivedOther
				kWars.addInt(piValue[Seed::LEADER_DECLARED_DIRECT + j]);
			bWritten = kWars.execute();
		}
		if (bWritten && isAnySet(piValue + Seed::LEADER_DECLARER_UTILITY_SUM, 4))
		{
			bWritten = writeSeedUtility(SQLCOMMAND_SEED_LEADER_SET_UTILITY, iLeader, -1,
					piValue + Seed::LEADER_DECLARER_UTILITY_SUM);
		}
		if (bWritten && isAnySet(piValue + Seed::LEADER_TARGET_UTILITY_SUM, 4))
		{
			bWritten = writeSeedUtility(SQLCOMMAND_SEED_LEADER_SET_TARGET_UTILITY, iLeader, -1,
					piValue + Seed::LEADER_TARGET_UTILITY_SUM);
		}
	}
	for (size_t i = 0; bWritten && i < kStage.pairs.size(); i++)
	{
		Seed::Pair const& kPair = kStage.pairs[i];
		const int* const piValue = kPair.aiValue;
		CvSQLCommand kCommand(SQLCOMMAND_SEED_PAIR_ADD);
		kCommand.addInt(kPair.iLeader); // :iSeedLeaderID
		kCommand.addInt(kPair.iOther); // :iOtherSeedLeaderID
		for (int j = 0; j < 6; j++) // :iGamesTogether to :iCapitulations
			kCommand.addInt(piValue[Seed::PAIR_GAMES_TOGETHER + j]);
		bWritten = kCommand.execute();
		if (bWritten && isAnySet(piValue + Seed::PAIR_CONQUESTS, 3))
		{
			CvSQLCommand kVote(SQLCOMMAND_SEED_PAIR_SET_VOTE);
			kVote.addInt(kPair.iLeader); // :iSeedLeaderID
			kVote.addInt(kPair.iOther); // :iOtherSeedLeaderID
			kVote.addInt(piValue[Seed::PAIR_CONQUESTS]); // :iConquests
			kVote.addInt(piValue[Seed::PAIR_VOTE_SUM]); // :iVoteSum
			kVote.addInt(piValue[Seed::PAIR_VOTE_COUNT]); // :iVoteCount
			bWritten = kVote.execute();
		}
		if (bWritten && isAnySet(piValue + Seed::PAIR_DECLARER_UTILITY_SUM, 4))
		{
			bWritten = writeSeedUtility(SQLCOMMAND_SEED_PAIR_SET_UTILITY, kPair.iLeader,
					kPair.iOther, piValue + Seed::PAIR_DECLARER_UTILITY_SUM);
		}
		if (bWritten && isAnySet(piValue + Seed::PAIR_TARGET_UTILITY_SUM, 4))
		{
			bWritten = writeSeedUtility(SQLCOMMAND_SEED_PAIR_SET_TARGET_UTILITY, kPair.iLeader,
					kPair.iOther, piValue + Seed::PAIR_TARGET_UTILITY_SUM);
		}
	}
	for (size_t i = 0; bWritten && i < kStage.victories.size(); i++)
	{
		Seed::Victory const& kVictory = kStage.victories[i];
		CvSQLCommand kCommand(SQLCOMMAND_SEED_VICTORY_ADD);
		kCommand.addInt(kVictory.iLeader); // :iSeedLeaderID
		kCommand.addInt(kVictory.iLabel); // :iSeedLabelID
		kCommand.addText(CvString(kVictory.szCivKey.c_str())); // :szCivKey
		kCommand.addText(CvString(kVictory.szVictoryKey.c_str())); // :szVictoryKey
		kCommand.addInt(kVictory.iGamesEnabled); // :iGamesEnabled
		kCommand.addInt(kVictory.iGamesRetired); // :iGamesRetired
		kCommand.addInt(kVictory.iWins); // :iWins
		kCommand.addInt(kVictory.iWinsUnverified); // :iWinsUnverified
		bWritten = kCommand.execute();
	}
	for (size_t i = 0; bWritten && i < kStage.endings.size(); i++)
	{
		CvSQLCommand kCommand(SQLCOMMAND_SEED_ENDING_ADD);
		kCommand.addText(CvString(kStage.endings[i].szEndKey.c_str())); // :szEndKey
		kCommand.addInt(kStage.endings[i].iGames); // :iGames
		bWritten = kCommand.execute();
	}
	// Last: with this row the seed is whole
	if (bWritten)
		bWritten = writeSeedInfo(kStage.bWinsOnly ? "WINS_ONLY" : "SEEDED",
				kStage.kCounts, kStage.bWinsOnly);
	if (bWritten && kTransaction.commit())
		return true;
	/*	XANA: 12-23-2026 The seed of a new game (Claude): SQLite's code of
		what has failed, for the line that reports it (CvGame::
		seedFromArchive); after the rollback the connection no longer has
		it. */
	DB.noteError(DB.lastError());
	kTransaction.rollback();
	return false;
}

bool SQLSeedData::setInfo(const char* szStateKey, Seed::Counts const& kCounts)
{
	if (!DB.isValid() || szStateKey == NULL || szStateKey[0] == '\0' ||
		!isSeedCounts(kCounts) || isRecorded() || std::string(szStateKey) == "WINS_ONLY")
	{
		return false;
	}
	SQLiteTransaction kTransaction;
	if (!kTransaction.isValid())
		return false;
	if (writeSeedInfo(szStateKey, kCounts) && kTransaction.commit())
		return true;
	kTransaction.rollback();
	return false;
}
// XANA: 12-23-2026 The seed in the game's database (Claude)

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

// Build B used the per-game SQLite image for history (save flag 29).
// After the normal schema upgrades, a schema-5 seed has scope ALL and
// zero games outside scope. Never consult the external archive on load.
namespace
{
	// The old keys are byte strings and old integers must fit in an int.
	// Reject invalid encodings, embedded NULs and truncation before copying.
	struct LegacySeedRows : private boost::noncopyable
	{
		sqlite3_stmt* p;
		int iResult;
		LegacySeedRows() : p(NULL), iResult(SQLITE_OK) {}
		~LegacySeedRows() { sqlite3_finalize(p); }
		bool next()
		{
			iResult = sqlite3_step(p);
			return iResult == SQLITE_ROW;
		}
		bool done() const { return iResult == SQLITE_DONE; }
		bool number(int iColumn, int& iOut) const
		{
			if (sqlite3_column_type(p, iColumn) != SQLITE_INTEGER)
				return false;
			sqlite3_int64 const iValue = sqlite3_column_int64(p, iColumn);
			if (iValue < INT_MIN || iValue > INT_MAX)
				return false;
			iOut = static_cast<int>(iValue);
			return true;
		}
		bool numbers(int iFirst, int* piOut, int iCount) const
		{
			if (iFirst + iCount != sqlite3_column_count(p))
				return false;
			for (int i = 0; i < iCount; i++)
			{
				if (!number(iFirst + i, piOut[i]))
					return false;
			}
			return true;
		}
		bool key(int iColumn, std::string& szOut, bool bOptional = false) const
		{
			int const iType = sqlite3_column_type(p, iColumn);
			if (bOptional && iType == SQLITE_NULL)
			{
				szOut.clear();
				return true;
			}
			if (iType != SQLITE_TEXT)
				return false;
			const char* const sz = reinterpret_cast<const char*>(sqlite3_column_text(p, iColumn));
			int const iSize = sqlite3_column_bytes(p, iColumn);
			if (sz == NULL || iSize < 0 || iSize > Seed::MAX_KEY_BYTES ||
				(!bOptional && iSize == 0) || !CvDatabaseManager::isWellFormedUTF8(sz, iSize))
			{
				return false;
			}
			szOut.assign(sz, static_cast<size_t>(iSize));
			return true;
		}
	};
}

bool SQLSeedData::readLegacy(Seed::Stage& kStage, std::string& szState) const
{
	Seed::Stage kCopy;
	std::string szSaved;
	{
		LegacySeedRows r;
		if (!DB.prepare(r.p, "SELECT iSingleton, szStateKey, iSeedVersion, iGamesAsked, "
				"iMinTurns, iGamesSeen, iGamesInHistory, iGamesUsed, iGamesChanged, "
				"iGamesShort, iGamesOld, iGamesBeyond, szScopeKey, iGamesOutside "
				"FROM main.SeedInfo ORDER BY iSingleton;"))
		{
			return false;
		}
		if (r.next())
		{
			Seed::Counts& c = kCopy.kCounts;
			int iID, iVersion;
			std::string szScope;
			if (!r.number(0, iID) || iID != 1 || !r.key(1, szSaved) || !r.number(2, iVersion) ||
				!r.number(3, c.iGamesAsked) || !r.number(4, c.iMinTurns) ||
				!r.number(5, c.iGamesSeen) || !r.number(6, c.iGamesInHistory) ||
				!r.number(7, c.iGamesUsed) || !r.number(8, c.iGamesChanged) ||
				!r.number(9, c.iGamesShort) || !r.number(10, c.iGamesOld) ||
				!r.number(11, c.iGamesBeyond) || !r.key(12, szScope) ||
				!r.number(13, c.iGamesOutside) || r.next())
			{
				return false;
			}
			if (szScope == "SEASON") c.iScope = Seed::SCOPE_SEASON;
			else if (szScope == "SERIES") c.iScope = Seed::SCOPE_SERIES;
			else if (szScope == "ALL") c.iScope = Seed::SCOPE_ALL;
			else return false;
			kCopy.bWinsOnly = (szSaved == "WINS_ONLY");
			if (!kCopy.bWinsOnly && szSaved != "SEEDED" && szSaved != "OFF" &&
				szSaved != "NO_FILE" && szSaved != "EMPTY" &&
				szSaved != "REFUSED" && szSaved != "FAILED")
			{
				return false;
			}
			if (iVersion != (kCopy.bWinsOnly ? SQL_SEED_WINS_VERSION : SQL_SEED_VERSION))
				return false;
		}
		if (!r.done())
			return false;
	}
	bool const bHasRows = (szSaved == "SEEDED" || kCopy.bWinsOnly);
	{
		LegacySeedRows r;
		if (!DB.prepare(r.p, "SELECT iSeedLabelID, szSeries, szSeason "
				"FROM main.SeedLabel ORDER BY iSeedLabelID;"))
			return false;
		while (r.next())
		{
			Seed::Label kRow;
			int iID;
			if (!bHasRows || kCopy.labels.size() >= static_cast<size_t>(Seed::MAX_LABELS) ||
				!r.number(0, iID) || iID != static_cast<int>(kCopy.labels.size()) ||
				!r.key(1, kRow.szSeries, true) || !r.key(2, kRow.szSeason, true))
			{
				return false;
			}
			kCopy.labels.push_back(kRow);
		}
		if (!r.done())
			return false;
	}
	{
		LegacySeedRows r;
		if (!DB.prepare(r.p, "SELECT iSeedLeaderID, szLeaderKey, szPersonalityKey, szPlayedKey, "
				"iAppearances, iWins, iEliminations, iConquests, iScoreSum, iScoreCount, "
				"iTurnsPlayer, iTurnsAI, iDeclaredDirect, iDeclaredHired, iDeclaredOther, "
				"iReceivedDirect, iReceivedHired, iReceivedOther, iWarsWon, iWarsLost, "
				"iDeclarerUtilitySum, iDeclarerUtilityCount, iDeclarerBaseSum, iDeclarerBaseCount, "
				"iTargetUtilitySum, iTargetUtilityCount, iTargetBaseSum, iTargetBaseCount "
				"FROM main.SeedLeader ORDER BY iSeedLeaderID;"))
		{
			return false;
		}
		while (r.next())
		{
			Seed::Leader kRow;
			int iID;
			std::string szPlayed;
			if (!bHasRows || kCopy.leaders.size() >= static_cast<size_t>(Seed::MAX_LEADERS) ||
				!r.number(0, iID) || iID != static_cast<int>(kCopy.leaders.size()) ||
				!r.key(1, kRow.szLeaderKey) || !r.key(2, kRow.szPersonalityKey, true) ||
				!r.key(3, szPlayed) || !r.numbers(4, kRow.aiValue, Seed::NUM_LEADER_VALUES))
			{
				return false;
			}
			if (szPlayed == "AI") kRow.iPlayed = Seed::PLAYED_AI;
			else if (szPlayed == "PLAYER") kRow.iPlayed = Seed::PLAYED_PLAYER;
			else if (szPlayed == "MIXED") kRow.iPlayed = Seed::PLAYED_MIXED;
			else return false;
			kCopy.leaders.push_back(kRow);
		}
		if (!r.done())
			return false;
	}
	{
		LegacySeedRows r;
		if (!DB.prepare(r.p, "SELECT iSeedLeaderID, iOtherSeedLeaderID, iGamesTogether, iGamesMet, "
				"iWarsDirect, iWarsHired, iWarsOther, iCapitulations, iConquests, iVoteSum, iVoteCount, "
				"iDeclarerUtilitySum, iDeclarerUtilityCount, iDeclarerBaseSum, iDeclarerBaseCount, "
				"iTargetUtilitySum, iTargetUtilityCount, iTargetBaseSum, iTargetBaseCount "
				"FROM main.SeedPair ORDER BY iSeedLeaderID, iOtherSeedLeaderID;"))
		{
			return false;
		}
		while (r.next())
		{
			Seed::Pair kRow;
			if (!bHasRows || kCopy.pairs.size() >= static_cast<size_t>(Seed::MAX_PAIRS) ||
				!r.number(0, kRow.iLeader) || !r.number(1, kRow.iOther) ||
				!r.numbers(2, kRow.aiValue, Seed::NUM_PAIR_VALUES))
			{
				return false;
			}
			kCopy.pairs.push_back(kRow);
		}
		if (!r.done())
			return false;
	}
	{
		LegacySeedRows r;
		if (!DB.prepare(r.p, "SELECT iSeedLeaderID, iSeedLabelID, szCivKey, szVictoryKey, "
				"iGamesEnabled, iGamesRetired, iWins, iWinsUnverified FROM main.SeedVictory "
				"ORDER BY iSeedLeaderID, iSeedLabelID, szCivKey, szVictoryKey;"))
		{
			return false;
		}
		while (r.next())
		{
			Seed::Victory kRow;
			if (!bHasRows || kCopy.victories.size() >= static_cast<size_t>(Seed::MAX_VICTORIES) ||
				!r.number(0, kRow.iLeader) || !r.number(1, kRow.iLabel) ||
				!r.key(2, kRow.szCivKey) || !r.key(3, kRow.szVictoryKey) ||
				!r.number(4, kRow.iGamesEnabled) || !r.number(5, kRow.iGamesRetired) ||
				!r.number(6, kRow.iWins) || !r.number(7, kRow.iWinsUnverified))
			{
				return false;
			}
			kCopy.victories.push_back(kRow);
		}
		if (!r.done())
			return false;
	}
	{
		LegacySeedRows r;
		if (!DB.prepare(r.p, "SELECT szEndKey, iGames FROM main.SeedEnding ORDER BY szEndKey;"))
			return false;
		while (r.next())
		{
			Seed::Ending kRow;
			if (!bHasRows || kCopy.endings.size() >= static_cast<size_t>(Seed::MAX_ENDINGS) ||
				!r.key(0, kRow.szEndKey) || !r.number(1, kRow.iGames))
			{
				return false;
			}
			kCopy.endings.push_back(kRow);
		}
		if (!r.done())
			return false;
	}
	// Do not expose a partially read summary, even if the last key is bad.
	if (validate(kCopy) != NULL)
		return false;
	kStage.kCounts = kCopy.kCounts;
	kStage.bWinsOnly = kCopy.bWinsOnly;
	kStage.labels.swap(kCopy.labels);
	kStage.leaders.swap(kCopy.leaders);
	kStage.pairs.swap(kCopy.pairs);
	kStage.victories.swap(kCopy.victories);
	kStage.endings.swap(kCopy.endings);
	szState.swap(szSaved);
	return true;
}

// Only the in-memory copy of a flag-29 save is changed. Leave its game,
// command history, contacts, victories, wars and ending alone.
bool SQLSeedData::removeLegacy() const
{
	if (!DB.exec("BEGIN IMMEDIATE;"))
		return false;
	if (!DB.exec("DELETE FROM main.SeedVictory; DELETE FROM main.SeedPair; "
			"DELETE FROM main.SeedEnding; DELETE FROM main.SeedLabel; "
			"DELETE FROM main.SeedLeader; DELETE FROM main.SeedInfo;") ||
		!DB.exec("COMMIT;"))
	{
		DB.exec("ROLLBACK;");
		return false;
	}
	// Reclaim the old seed's pages before serializing main again. Lack of
	// working space for VACUUM is harmless once the deletes have committed.
	if (!DB.exec("VACUUM main;"))
		DB.logState("seed: could not reclaim unused pages", CvDatabaseManager::STATUS_LOG_ONLY);
	return true;
}

// XANA: 01-01-2027 Game labels typed in the game (Claude)
SQLGameLabelValues::SQLGameLabelValues() : iScope(Seed::SCOPE_SEASON) {}

namespace
{
	/*	The one store of SQLGameLabels. It lives as long as the process and
		belongs to no game: a game that is set up takes from it. */
	/*	One set of values as the store keeps it: in buffers of its own, so
		that the store owns no memory of the heap. It is an object of this
		file that lives until the DLL is unloaded; a text that it owned
		would be allocated in a game, through the EXE in the Debug build
		(CvMemoryManager.cpp), and freed when nothing of the game is left.
		A label has at most as many bytes as a command takes. */
	struct GameLabelSlot
	{
		char szSeries[MAX_SQLCOMMAND_TEXT_LENGTH + 1];
		char szSeason[MAX_SQLCOMMAND_TEXT_LENGTH + 1];
		char szMatch[MAX_SQLCOMMAND_TEXT_LENGTH + 1];
		int iScope;
	};

	// szFrom as a label of a slot: what fits, and the NUL
	void setSlotText(char* szTo, CvString const& szFrom)
	{
		size_t uiBytes = szFrom.length();
		if (uiBytes > static_cast<size_t>(MAX_SQLCOMMAND_TEXT_LENGTH))
			uiBytes = static_cast<size_t>(MAX_SQLCOMMAND_TEXT_LENGTH);
		memcpy(szTo, szFrom.c_str(), uiBytes);
		szTo[uiBytes] = 0;
	}

	void setSlot(GameLabelSlot& kSlot, SQLGameLabelValues const& kValues)
	{
		setSlotText(kSlot.szSeries, kValues.szSeries);
		setSlotText(kSlot.szSeason, kValues.szSeason);
		setSlotText(kSlot.szMatch, kValues.szMatch);
		kSlot.iScope = kValues.iScope;
	}

	void getSlot(GameLabelSlot const& kSlot, SQLGameLabelValues& kValues)
	{
		kValues.szSeries = kSlot.szSeries;
		kValues.szSeason = kSlot.szSeason;
		kValues.szMatch = kSlot.szMatch;
		kValues.iScope = kSlot.iScope;
	}

	struct GameLabelStore
	{
		GameLabelStore() : bTyped(false), bLastUsed(false), bKept(false),
				bKeptAsXML(false), eOutcome(SQLGameLabels::OUTCOME_NONE)
		{
			SQLGameLabelValues const kNone;
			setSlot(kTyped, kNone);
			setSlot(kLastUsed, kNone);
			setSlot(kKept, kNone);
		}
		bool bTyped; // kTyped waits for the next new game
		bool bLastUsed; // kLastUsed is what was applied last
		bool bKept; // The kept slot is armed ...
		bool bKeptAsXML; // ... with the mark "as XML"; otherwise with kKept
		SQLGameLabels::OutcomeTypes eOutcome;
		GameLabelSlot kTyped;
		GameLabelSlot kLastUsed;
		GameLabelSlot kKept;
	};
	GameLabelStore g_gameLabels;

	// A character of a box as a byte of a label
	char labelByte(wchar_t wcTyped)
	{
		return ((wcTyped >= 32 && wcTyped <= 126) ? static_cast<char>(wcTyped) : '?');
	}

	// iScope if it is a Seed::ScopeTypes; otherwise the scope of a game that names none
	int labelScope(int iScope)
	{
		if (iScope < 0 || iScope >= Seed::NUM_SCOPE_TYPES)
			return Seed::SCOPE_SEASON;
		return iScope;
	}
}

CvString SQLGameLabels::normalize(const wchar_t* szTyped, const char* szXML)
{
	if (szTyped == NULL)
		szTyped = L"";
	std::string szBox; // The box as it is, as far as a command takes it
	for (int i = 0; i < MAX_SQLCOMMAND_TEXT_LENGTH && szTyped[i] != 0; i++)
		szBox += labelByte(szTyped[i]);
	// A box that nobody has touched shows the XML text, which stays as it is written
	if (szBox.compare(CvSQLCommand::asciiFromNarrow(szXML).c_str()) == 0)
		return CvString(szBox);
	/*	Typed text: the blanks in front go before the cut and those at the
		end after it, so that the cut cannot leave a blank at the end. */
	while (*szTyped == L' ')
		szTyped++;
	std::string szLabel;
	for (int i = 0; i < MAX_SQLCOMMAND_TEXT_LENGTH && szTyped[i] != 0; i++)
		szLabel += labelByte(szTyped[i]);
	std::string::size_type const uiLast = szLabel.find_last_not_of(' ');
	if (uiLast == std::string::npos)
		szLabel.clear(); // blanks only
	else szLabel.erase(uiLast + 1);
	return CvString(szLabel);
}

void SQLGameLabels::apply(const wchar_t* szSeries, const wchar_t* szSeason,
	const wchar_t* szMatch, int iScope, const char* szXMLSeries,
	const char* szXMLSeason, const char* szXMLMatch)
{
	SQLGameLabelValues kValues;
	kValues.szSeries = normalize(szSeries, szXMLSeries);
	kValues.szSeason = normalize(szSeason, szXMLSeason);
	kValues.szMatch = normalize(szMatch, szXMLMatch);
	kValues.iScope = labelScope(iScope);
	setSlot(g_gameLabels.kTyped, kValues);
	g_gameLabels.bTyped = true;
	setSlot(g_gameLabels.kLastUsed, kValues);
	g_gameLabels.bLastUsed = true;
	g_gameLabels.eOutcome = OUTCOME_NONE;
}

void SQLGameLabels::clearTyped()
{
	g_gameLabels.bTyped = false;
	setSlot(g_gameLabels.kTyped, SQLGameLabelValues());
}

bool SQLGameLabels::isTypedWaiting()
{
	return g_gameLabels.bTyped;
}

bool SQLGameLabels::getTyped(SQLGameLabelValues& kValues)
{
	if (!g_gameLabels.bTyped)
		return false;
	getSlot(g_gameLabels.kTyped, kValues);
	return true;
}

bool SQLGameLabels::getLastUsed(SQLGameLabelValues& kValues)
{
	if (!g_gameLabels.bLastUsed)
		return false;
	getSlot(g_gameLabels.kLastUsed, kValues);
	return true;
}

void SQLGameLabels::keep(SQLGameLabelValues const& kValues)
{
	if (g_gameLabels.bKept)
		return; // The first one stays until it is taken or dropped
	/*	(The labels that a game has on record are such texts already. This
		keeps the store's word for any other caller.) */
	SQLGameLabelValues kKept;
	kKept.szSeries = CvSQLCommand::asciiFromNarrow(kValues.szSeries.c_str());
	kKept.szSeason = CvSQLCommand::asciiFromNarrow(kValues.szSeason.c_str());
	kKept.szMatch = CvSQLCommand::asciiFromNarrow(kValues.szMatch.c_str());
	kKept.iScope = labelScope(kValues.iScope);
	setSlot(g_gameLabels.kKept, kKept);
	g_gameLabels.bKept = true;
	g_gameLabels.bKeptAsXML = false;
}

void SQLGameLabels::keepAsXML()
{
	if (g_gameLabels.bKept)
		return;
	g_gameLabels.bKept = true;
	g_gameLabels.bKeptAsXML = true;
}

void SQLGameLabels::dropKept()
{
	g_gameLabels.bKept = false;
	g_gameLabels.bKeptAsXML = false;
	setSlot(g_gameLabels.kKept, SQLGameLabelValues());
}

bool SQLGameLabels::isKeptArmed()
{
	return g_gameLabels.bKept;
}

SQLGameLabels::SourceTypes SQLGameLabels::take(SQLGameLabelValues& kValues)
{
	if (g_gameLabels.bKept)
	{
		// Whatever is typed keeps waiting: it is for the next new game
		bool const bAsXML = g_gameLabels.bKeptAsXML;
		if (!bAsXML)
			getSlot(g_gameLabels.kKept, kValues);
		dropKept();
		return (bAsXML ? SOURCE_XML : SOURCE_KEPT);
	}
	if (!g_gameLabels.bTyped)
		return SOURCE_XML;
	getSlot(g_gameLabels.kTyped, kValues);
	clearTyped();
	return SOURCE_TYPED;
}

void SQLGameLabels::noteOutcome(OutcomeTypes eOutcome)
{
	g_gameLabels.eOutcome = eOutcome;
}

SQLGameLabels::OutcomeTypes SQLGameLabels::getLastOutcome()
{
	return g_gameLabels.eOutcome;
}

void SQLGameLabels::reset()
{
	g_gameLabels = GameLabelStore();
}
// XANA: 01-01-2027 Game labels typed in the game (Claude)
