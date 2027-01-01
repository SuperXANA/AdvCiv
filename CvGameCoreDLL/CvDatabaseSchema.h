#pragma once

#ifndef CV_SQLITESCHEMA_H
#define CV_SQLITESCHEMA_H

// XANA: 12-22-2026 Last-city losses across revivals (ChatGPT)
// XANA: 12-23-2026 (Claude) 5: the seed in the game's database (it was 4)
// 7 records the personality history boundary at each defeat.
// XANA: 01-01-2027 (Claude) 8: the Match, a third label of the game (GameSettings.szMatch)
#define SQL_SCHEMA_VERSION (8)

/*	XANA: 12-16-2026 (Claude) Stored with every game (table Game). Says how
	the XML type keys in the database are to be read. Raise the number by
	hand when a leader or civilization type key is renamed, or reused for
	something else. Printable ASCII, at most 127 characters. Not taken from
	the mod folder's name, which differs between players and need not be ASCII. */
#define SQL_RULESET_KEY "AdvCiv.types.1"

/*	XANA: 12-18-2026 (Claude) 1: a single-player game tells the human player
	on screen what has become of its database: when a new game has been set
	up, when a savegame has been loaded, at the first save after either, and
	whenever the database is refused or given up
	(CvGame::showDatabaseStatus). 0: nothing on screen. sqlite.log and the
	debugger get every event either way. */
#define SQL_STATUS_MESSAGES (1)

// XANA: 12-21-2026 The archive file (Claude)
/*	The archive file: the version of its tables (CvArchiveDatabaseSchema.h),
	which a file that this DLL makes gets as its user_version, and the
	application_id that marks a file as an archive ("CvGA").
	XANA: 01-01-2027 (Claude) Version 3: the Match of a game (Game.szMatch);
	it was 2. */
#define SQL_ARCHIVE_SCHEMA_VERSION (3)
#define SQL_ARCHIVE_APPLICATION_ID (1131824961)
/*	Which list of tables and columns the record hash covers of a game that
	this DLL archives (CvArchiveDatabaseSchema.h: aRecordHash1 and aRecordHash2Extra). */
#define SQL_RECORD_HASH_VERSION (2)
// XANA: 12-21-2026 The archive file (Claude)

// XANA: 12-23-2026 The seed in the game's database (Claude)
/*	By which rules the rows of a game's seed were summed from the archive
	file (table SeedInfo, iSeedVersion). Raise it when a rule changes: who
	counts as played by a person, what a vote is, which games are passed
	over. A reader of the seed can then tell the rows of an older DLL.
	Defeat evidence is versioned per archive record. Both seed formats
	can contain counts from a mixture of old and new events. */
#define SQL_SEED_VERSION (1)
// Only for WINS_ONLY. Full seeds and failure states keep the original version.
#define SQL_SEED_WINS_VERSION (2)
// XANA: 12-23-2026 The seed in the game's database (Claude)

#endif // CV_SQLITESCHEMA_H
