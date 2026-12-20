#pragma once

#include "CvDatabaseSchema.h"

#ifndef CVSQLSTRUCTS_H
#define CVSQLSTRUCTS_H

class CvDatabaseManager;
class CvDatabaseQuery;
class SQLiteTransaction;
class SQLiteStatement;
class SQLiteValue;

struct SQLSchemaData
{
	int query();
	bool update(const CvString& szSQL);
};

// XANA: 12-16-2026 Per-game database in the savegame (Claude)
/*	The game's own row and the rows of those who take part in it (tables
	Game and Participant, CvGameDatabaseSchema.h). All writes here are
	CvSQLCommands run with execute(), so call them only from code that every
	machine runs at the same point of the game. The functions take plain
	values; CvGame gathers them from the game (CvGame::registerInDatabase). */
struct SQLGameData
{
	// Whether the game has its row: written by registerGame or loaded with a savegame
	bool isRegistered();
	/*	Writes the one row of table Game. False if the game has no database,
		has its row already, or a value is refused. */
	bool registerGame(const CvString& szGameID, const CvString& szRulesetKey, int iStartTurn);
	// Empty if the game has no database or no row yet
	CvString queryGameID();
	/*	16 hexadecimal digits from four numbers: the two halves of the system
		time at which the game was set up, and the two initial seeds. Not
		random and not a secret: it only has to tell apart the games that
		one player starts. */
	static CvString makeGameID(unsigned int uiClockHigh, unsigned int uiClockLow,
			unsigned int uiMapSeed, unsigned int uiSyncSeed);
	// XANA: 12-20-2026 War history in the game's database (Claude)
	// Whether the game has its ending recorded (table GameEnd)
	bool isEnded();
	/*	Writes the one row of table GameEnd. szVictoryKey: empty for no
		victory. eWinner: the leader of the winning team, NO_PLAYER for
		none. False if the game has no database, is not registered, has
		its ending already, or a value is refused. */
	bool recordEnding(int iTurn, const char* szEndKey, const char* szVictoryKey,
			PlayerTypes eWinner, bool bExtended, int iSessions);
	// XANA: 12-20-2026 War history in the game's database (Claude)
};

struct SQLParticipantData
{
	/*	A new row for the player in slot ePlayer; the row gets the next
		participant ID. Does nothing (and returns false) while the game is
		not registered: registerGame's caller adds every major civ alive then. */
	bool add(PlayerTypes ePlayer, const char* szLeaderKey, const char* szCivKey,
			bool bHumanAtJoin, int iTurn);
	/*	ePlayer's participant becomes a colony of eParent's participant and
		takes the generation after it. False, and nothing is written, unless
		both have a row, the parent joined first, ePlayer's participant has no
		parent yet (the game never changes a parent), and it is the newest
		participant and joined on iTurn. The last two make sure that the row
		is the colony's own: if its row could not be added, the slot's newest
		row belongs to a dead former holder, which must not become a colony.
		(Not caught: a former holder that joined on this same turn and is
		still the newest participant.) */
	bool setParent(PlayerTypes ePlayer, PlayerTypes eParent, int iTurn);
	// The participant that holds the slot now; -1 if none
	int query(PlayerTypes ePlayer);
	// The parent of a participant; -1 if it has none or does not exist
	int queryParent(int iParticipantID);
	// The turn on which a participant joined; -1 if it does not exist
	int queryTurnJoined(int iParticipantID);
	// The participant that joined last; -1 if there is none
	int queryNewest();
};
// XANA: 12-16-2026 Per-game database in the savegame (Claude)

// XANA: 12-20-2026 War history in the game's database (Claude)
/*	The wars between major civs (table War). The writes are CvSQLCommands
	run with execute(), like those above: call them only from code that
	every machine runs at the same point of the game. Plain values;
	CvGame::recordWar gathers them from the game. */
struct SQLWarData
{
	/*	A new row for a war that has just begun. The two sides and the
		sponsor (NO_PLAYER for none) are player slots: the leaders of the
		teams. False if the game is not registered or the row is refused
		(for one, because a side has no participant). */
	bool add(int iTurn, PlayerTypes eDeclarer, PlayerTypes eTarget,
			int iDeclarerTeam, int iTargetTeam, const char* szCauseKey,
			const char* szWarPlanKey, PlayerTypes eSponsor);
	/*	What war iWarID was worth to each side when it began; MIN_INT
		for a side without a value (stored as NULL). */
	bool setUtility(int iWarID, int iDeclarerUtility, int iTargetUtility);
	/*	The war between the two teams that is still running, whichever of
		them declared it (the newest, should there be several); -1 if the
		database knows none: a war of the barbarians, of the game's setup,
		or from before this table. */
	int queryOpen(int iTeamA, int iTeamB);
	/*	Closes war iWarID on iTurn. iLoserTeam: the team that lost, or -1
		if nobody is named. */
	bool end(int iWarID, int iTurn, const char* szEndKey, int iLoserTeam);
	/*	The war between the two teams that ended on iTurn by capitulation
		and has no loser yet; -1 if there is none. */
	int queryCapitulated(int iTurn, int iTeamA, int iTeamB);
	bool setLoser(int iWarID, int iLoserTeam);
	// The war that was recorded last; -1 if there is none
	int queryNewest();
};
// XANA: 12-20-2026 War history in the game's database (Claude)

#ifdef SQL_EXAMPLE_COMMANDS // XANA: 12-16-2026 Host tests only (Claude)
// XANA: 12-14-2026 SQL command net message (Claude)
/*	Example of a write that a PLAYER causes (see CvSQLCommand.h).
	send and sendClear only send a CvNetSQLCommand; the row changes later,
	on every machine, when CvNetSQLCommand::Execute runs the command. */
struct SQLLeaderNoteData
{
	// UI code only. Return whether a message was sent.
	bool send(LeaderHeadTypes eLeader, const CvString& szNote);
	bool sendClear(LeaderHeadTypes eLeader);
	/*	Reading needs no message. If game rules or the AI use the result,
		read it in code that every machine runs. An empty string is returned
		for an empty note, for no note and when the database is unavailable. */
	CvString query(PlayerTypes ePlayer, LeaderHeadTypes eLeader);
};

/*	Example of a write that the GAME causes. Call record from code that
	every machine runs at the same point (for example where a team declares
	war). Each machine writes its own row; no message is involved. */
struct SQLWarHistoryData
{
	bool record(LeaderHeadTypes eAggressor, LeaderHeadTypes eTarget);
	int count(LeaderHeadTypes eAggressor, LeaderHeadTypes eTarget);
};
// XANA: 12-14-2026 SQL command net message (Claude)
#endif // SQL_EXAMPLE_COMMANDS


#endif	// CVSQLSTRUCTS_H