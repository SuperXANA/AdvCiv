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
