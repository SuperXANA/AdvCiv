#pragma once

#ifndef CV_SQL_COMMAND_H
#define CV_SQL_COMMAND_H

// XANA: 12-14-2026 SQL command opcodes for synchronized database writes (Claude)
/*	A CvSQLCommand is one database write, described WITHOUT any SQL text:
	an opcode (SQLCommandTypes) and the values of its named parameters.

	The opcode is an index into a table in CvSQLCommand.cpp. Each row of that
	table holds the statement-cache key, the SQL text and the parameters that
	the statement expects. Every machine has the same DLL and therefore the
	same table, so "opcode N with values (2, 47, 131, 'text')" means exactly
	the same INSERT on every machine. Neither the SQL nor the cache key ever
	has to be sent anywhere.

	There are two ways to run a command, and choosing the right one is the
	whole trick to keeping the players' databases identical:

	1.	kCommand.execute()
		For code that ALREADY runs on every machine at the same point of the
		game: turn processing, combat, events, AI, and the Execute function of
		any net message. No message is sent; every machine performs the write
		on its own.

	2.	CvMessageControl::getInstance().sendSQLCommand(kCommand)
		For code that runs on ONE machine only, i.e. anything started by a
		player's mouse or keyboard (widgets, popups, Python screens). The
		command travels in a CvNetSQLCommand (CvMessageData.h). The EXE hands
		that message to every machine, the sender's included, and
		CvNetSQLCommand::Execute then calls execute() there.

	Calling execute() from UI code writes on one machine only. Calling
	sendSQLCommand from simulation code makes every machine that has a player
	at it send its own copy of the message, so that every database receives
	the write once per copy instead of once.
	XANA: 01-02-2027 (Claude) The one exception: what the host of a network
	game gives to all when the game starts. CvGame::updateNetworkGame runs on
	all machines and lets the host alone send (CvGameNetwork.cpp).
	See docs/SQLiteNetMessage.md and docs/SQLiteMultiplayer.md. */

class FDataStreamBase;

/*	Append new commands after the game's own (before the example block) and
	add the matching row at the same position of the table in
	CvSQLCommand.cpp. The examples come last so that the game's commands have
	the same numbers in the DLL and in the host tests. All players in
	a network game run the same DLL, so the numbers only have to agree within
	one build. */
enum SQLCommandTypes
{
	NO_SQLCOMMAND = -1,
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	/*	The game and who takes part in it (tables Game and Participant in
		CvGameDatabaseSchema.h). All three come from simulation code. */
	SQLCOMMAND_GAME_REGISTER,
	SQLCOMMAND_PARTICIPANT_ADD,
	SQLCOMMAND_PARTICIPANT_SET_PARENT,
	// XANA: 12-16-2026 Per-game database in the savegame (Claude)
	// XANA: 12-20-2026 War history in the game's database (Claude)
	/*	The wars between major civs (table War in CvGameDatabaseSchema.h).
		From simulation code: CvGame::recordWar. */
	SQLCOMMAND_WAR_ADD,
	SQLCOMMAND_WAR_SET_UTILITY,
	SQLCOMMAND_WAR_END,
	SQLCOMMAND_WAR_SET_LOSER,
	// How the game ended (table GameEnd): CvGame::recordEnding
	SQLCOMMAND_GAME_END,
	// XANA: 12-20-2026 War history in the game's database (Claude)
	// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
	/*	How the game was set up (tables GameSettings, GameOption and
		GameVictory): CvGame::recordSettings. One row, written by the first
		of these and completed by the next two. */
	SQLCOMMAND_SETTINGS_ADD,
	SQLCOMMAND_SETTINGS_SET_LABELS,
	SQLCOMMAND_SETTINGS_SET_KEY,
	SQLCOMMAND_GAME_OPTION_ADD,
	SQLCOMMAND_GAME_VICTORY_ADD,
	// What a participant is called (table ParticipantName): CvGame::nameParticipants
	SQLCOMMAND_PARTICIPANT_NAME_ADD,
	// A participant's leader head and personality (table ParticipantPersonality): CvGame::recordPersonality
	SQLCOMMAND_PARTICIPANT_PERSONALITY_ADD,
	// Who plays a participant (table ParticipantControl): CvGame::recordControl
	SQLCOMMAND_PARTICIPANT_CONTROL_ADD,
	// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
	// XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)
	// A savegame of an older schema version has been upgraded (table SchemaUpgrade): CvGame::completeDatabase
	SQLCOMMAND_SCHEMA_UPGRADE_ADD,
	// XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)
	// XANA: 12-21-2026 First contacts in the game's database (Claude)
	// The first contact of two participants (table Contact): CvGame::recordContact
	SQLCOMMAND_CONTACT_ADD,
	// XANA: 12-21-2026 First contacts in the game's database (Claude)
	// XANA: 12-21-2026 The evaluation record of a war (Claude)
	// Whom the utilities of a war are about (table WarEvaluation): CvGame::recordWar
	SQLCOMMAND_WAR_EVALUATION_ADD,
	// XANA: 12-21-2026 The evaluation record of a war (Claude)
	// XANA: 12-21-2026 Eliminations in the game's database (Claude)
	/*	The last city of a participant has changed its owner (table
		LastCityLoss), and a participant has died (table Elimination):
		CvGame::recordLastCityLoss and recordElimination. */
	SQLCOMMAND_LAST_CITY_LOSS_SET,
	SQLCOMMAND_ELIMINATION_ADD,
	// XANA: 12-21-2026 Eliminations in the game's database (Claude)
	// XANA: 12-21-2026 The ending in the game's database (Claude)
	// What a participant has when the game ends (table ParticipantEnd): CvGame::recordFinalStandings
	SQLCOMMAND_PARTICIPANT_END_ADD,
	// XANA: 12-21-2026 The ending in the game's database (Claude)
	// XANA: 12-23-2026 The seed in the game's database (Claude)
	/*	The seed, a summary of past games (the tables of schema version 5):
		SQLSeedData::publish and SQLSeedData::setInfo, once, when a new
		game has been set up. A wide row is written by its first command
		and completed by the ones after it. */
	SQLCOMMAND_SEED_LABEL_ADD,
	SQLCOMMAND_SEED_LEADER_ADD,
	SQLCOMMAND_SEED_LEADER_SET_STANDING,
	SQLCOMMAND_SEED_LEADER_SET_WARS,
	SQLCOMMAND_SEED_LEADER_SET_UTILITY,
	SQLCOMMAND_SEED_LEADER_SET_TARGET_UTILITY,
	SQLCOMMAND_SEED_PAIR_ADD,
	SQLCOMMAND_SEED_PAIR_SET_VOTE,
	SQLCOMMAND_SEED_PAIR_SET_UTILITY,
	SQLCOMMAND_SEED_PAIR_SET_TARGET_UTILITY,
	SQLCOMMAND_SEED_VICTORY_ADD,
	SQLCOMMAND_SEED_ENDING_ADD,
	SQLCOMMAND_SEED_INFO_ADD,
	SQLCOMMAND_SEED_INFO_SET_LEFT_OUT,
	// XANA: 12-23-2026 The seed in the game's database (Claude)
	// Written by every machine for itself. Never accepted from the wire.
	SQLCOMMAND_AGREEMENT_COVERAGE,
	SQLCOMMAND_AGREEMENT_ADD,
	SQLCOMMAND_AGREEMENT_IDENTITY,
	SQLCOMMAND_AGREEMENT_END,
#ifdef SQL_EXAMPLE_COMMANDS
	/*	Example commands. See the table in CvSQLCommand.cpp for the SQL.
		XANA: 12-16-2026 (Claude) Only the host tests define
		SQL_EXAMPLE_COMMANDS; the DLL has neither these commands nor their
		tables. They show a write that a player causes, which the game does
		not have yet. */
	SQLCOMMAND_LEADER_NOTE_SET,		// from the UI, through CvNetSQLCommand
	SQLCOMMAND_LEADER_NOTE_CLEAR,	// from the UI, through CvNetSQLCommand
	SQLCOMMAND_WAR_DECLARED,		// from simulation code; never on the network
#endif // SQL_EXAMPLE_COMMANDS
	NUM_SQLCOMMAND_TYPES
};

/*	Integers and text only. A floating point number can be transmitted
	exactly, but computing one is where machines disagree; store such values
	as integers (e.g. the percent or per-mille value that the game uses).
	XANA: 12-21-2026 (Claude) Text is UTF-8: well-formed and without a NUL
	(isWellFormedUTF8). The limits below count bytes. The database is UTF-8
	and returns every byte as it was bound, but only well-formed UTF-8 is
	text to the programs that read the archive file. The game's narrow
	strings are in the ANSI code page, not UTF-8: type keys are ASCII and go
	in as they are, a wide string goes through utf8FromWide, any other
	narrow string through asciiFromNarrow. (Until 12-21-2026 text had to be
	7-bit ASCII, a rule from the time when the database was UTF-16 inside.) */
enum SQLParamTypes
{
	SQLPARAM_INT,
	SQLPARAM_TEXT,
	NUM_SQLPARAM_TYPES
};

/*	Limits of a single command. They bound the size of a net message: the
	largest command takes 4 + 4 + 8 * 8 + 255 = 327 bytes on the wire, and
	CvNetSQLCommand puts the sending player (4 bytes) in front of it.
	A LAN test has delivered bodies of up to 4,078 bytes
	(docs/SQLiteNetMessage.md; CvNetLoopHistory goes up to 4,000).
	XANA: 12-21-2026 (Claude) A command has at most two text values, so that
	the total can never be what refuses it (2 * 127 <= 255);
	tests/test_sqlite_net_command.py holds this. */
enum
{
	MAX_SQLCOMMAND_PARAMS = 8,
	MAX_SQLCOMMAND_TEXT_LENGTH = 127, // bytes in one text value
	MAX_SQLCOMMAND_TOTAL_TEXT = 255 // bytes in all text values of one command
};

struct SQLCommandParamInfo
{
	const char* szName; // As written in the SQL, including the colon: ":iLeaderID"
	SQLParamTypes eType;
};

struct SQLCommandInfo
{
	const char* szKey; // Key of the statement cache in CvDatabaseManager
	const char* szSQL; // A single statement that uses named parameters only
	/*	Whether this command may arrive in a net message. False for commands
		that only simulation code issues, so that a tampered client cannot
		make the other machines run them. (XANA: 01-02-2027 (Claude) True for
		two: see SQLCOMMAND_GAME_REGISTER in the table.) */
	bool bNetwork;
	int iNumParams;
	SQLCommandParamInfo aParams[MAX_SQLCOMMAND_PARAMS];
};

class CvSQLCommand
{
public:
	CvSQLCommand();
	explicit CvSQLCommand(SQLCommandTypes eCommand);

	/*	Add the values in the order in which the table lists the parameters
		of the command. */
	CvSQLCommand& addInt(int iValue);
	CvSQLCommand& addText(const CvString& szValue);

	SQLCommandTypes getType() const { return m_eCommand; }
	int getNumValues() const { return static_cast<int>(m_values.size()); }
	// XANA: 01-02-2027 The database in network games (Claude)
	/*	The value of a parameter, by its place in the table (0: the first),
		for code that has to look at a command that another machine has sent
		before it runs it. 0 and the empty text if there is no such value or
		if it is of the other type. */
	int getIntValue(int iParam) const;
	CvString getTextValue(int iParam) const;
	// XANA: 01-02-2027 The database in network games (Claude)
	/*	True if the opcode is known, the number and types of the values are
		those that the table demands, and every text is well-formed UTF-8
		without a NUL and within the size limits (bytes). */
	bool isValid() const;
	// True if valid and allowed to arrive in a net message
	bool isNetworkCommand() const;

	// XANA: 12-21-2026 UTF-8 text in commands (Claude)
	/*	Whether the iLength bytes at szText are well-formed UTF-8 and hold
		no NUL. No byte beyond iLength is looked at. */
	static bool isWellFormedUTF8(const char* szText, int iLength);
	/*	szWide as UTF-8, at most iMaxBytes bytes, cut between characters.
		A high surrogate followed by a low one is one character (wchar_t of
		16 bits, Windows); a number up to 0x10FFFF is one character (wchar_t
		of 32 bits, the host tests). A surrogate without its partner and a
		number above 0x10FFFF become '?'. Ends at the first NUL. The result
		always passes isWellFormedUTF8. */
	static CvString utf8FromWide(const wchar_t* szWide,
			int iMaxBytes = MAX_SQLCOMMAND_TEXT_LENGTH);
	/*	For a narrow string of the game (ANSI code page): printable ASCII
		stays, every other byte becomes '?'; at most iMaxBytes bytes. */
	static CvString asciiFromNarrow(const char* szNarrow,
			int iMaxBytes = MAX_SQLCOMMAND_TEXT_LENGTH);
	// XANA: 12-21-2026 UTF-8 text in commands (Claude)

	/*	Performs the write on this machine's database. Call this only where
		every machine calls it at the same point of the game (see above).
		Returns false if the command is invalid, the database is not
		available or SQLite reports an error. */
	bool execute() const;

	// Net message serialization. read() leaves an invalid command on bad input.
	void write(FDataStreamBase* pStream) const;
	void read(FDataStreamBase* pStream);

	// Folds the opcode and the values into a running FNV-1a hash
	unsigned int hash(unsigned int uiHash) const;

	// NULL if eCommand is not in the table
	static const SQLCommandInfo* getInfo(SQLCommandTypes eCommand);

private:
	struct Value
	{
		SQLParamTypes eType;
		int iValue;
		CvString szValue;
	};
	void invalidate();

	SQLCommandTypes m_eCommand;
	std::vector<Value> m_values;
};
// XANA: 12-14-2026 SQL command opcodes for synchronized database writes (Claude)

#endif // CV_SQL_COMMAND_H
