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
