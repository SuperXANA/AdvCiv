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


#endif	// CVSQLSTRUCTS_H