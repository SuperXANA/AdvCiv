#pragma once

#include "CvDatabaseSchema.h"

#ifndef CVSQLSTRUCTS_H
#define CVSQLSTRUCTS_H

class CvDatabaseManager;
class CvDatabaseQuery;
class SQLiteTransaction;
class SQLiteStatement;
class SQLiteValue;
// XANA: 12-23-2026 The seed in the game's database (Claude)
namespace Seed { struct Stage; struct Counts; } // (CvSeedData.h)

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
	// XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)
	/*	Notes that a savegame of schema version iFromVersion has been
		upgraded to version iToVersion, on iTurn (table SchemaUpgrade).
		Nothing is written, and the result is true, if the upgrade to that
		version is on record already. False if the game has no database or
		is not registered, the versions are not an upgrade, or the row is
		refused. */
	bool recordUpgrade(int iFromVersion, int iToVersion, int iTurn);
	// Whether an upgrade to schema version iToVersion is on record
	bool isUpgradeRecorded(int iToVersion);
	// XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude)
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
	// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
	/*	What a participant is called (table ParticipantName): the names of
		its leader and of its civilization as the game has them, wide. They
		are stored as UTF-8, cut between two characters to what a command
		takes; NULL or an empty text is stored as NULL. False if the
		participant has its names already or does not exist. */
	bool addNames(int iParticipantID, const wchar_t* szLeaderName,
			const wchar_t* szCivName);
	/*	The lowest participant ID above iAfter that has no names yet; -1
		if there is none. */
	int queryUnnamedAfter(int iAfter);
	// The XML type keys in a participant's row; empty if it does not exist
	CvString queryLeaderKey(int iParticipantID);
	CvString queryCivKey(int iParticipantID);
	/*	The leader head and the personality of a participant (table
		ParticipantPersonality): a new row with iTurn, unless the newest
		row of that participant has both keys already. Then nothing is
		written, no command is issued, and the result is true.
		szLeaderKey: the XML type key of the leader head;
		szPersonalityKey: that of the leader whose personality it is.
		NULL, an empty text or a text that a command does not take is
		stored as NULL (a key is never cut).
		False if there is no such participant or the row is refused. */
	bool setPersonality(int iParticipantID, const char* szLeaderKey,
			const char* szPersonalityKey, int iTurn);
	// Whether the newest row of a participant has these two keys (empty: no key)
	bool isPersonality(int iParticipantID, const CvString& szLeaderKey,
			const CvString& szPersonalityKey);
	// The newest personality row of a participant; -1 if it has none
	int queryPersonality(int iParticipantID);
	// The personality row that was written last; -1 if there is none
	int queryNewestPersonality();
	/*	Who plays a participant (table ParticipantControl): a new row with
		iTurn, unless szControlKey is what holds for that participant
		already. Then nothing is written, no command is issued, and the
		result is true. A participant without a row is played by the AI.
		szControlKey: HUMAN, AUTOPLAY or AI.
		False if there is no such participant or the row is refused. */
	bool setControl(int iParticipantID, const char* szControlKey, int iTurn);
	// What holds for a participant: the key of its newest row, or AI if it has none
	CvString queryControl(int iParticipantID);
	// The control row that was written last; -1 if there is none
	int queryNewestControl();
	// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
	// XANA: 12-21-2026 The ending in the game's database (Claude)
	/*	What a participant has when the game ends (table ParticipantEnd):
		the score that the game has stored for it, whether its player is
		alive, the leader of its team (a player slot; NO_PLAYER, or a slot
		without a participant, names nobody), and whether AI Auto Play was
		running its player in the human's place. For the participant that
		holds its slot. False if it has its row already, there is no such
		participant, or the row is refused. */
	bool addEnd(int iParticipantID, int iScore, bool bAlive, PlayerTypes eTeamLeader,
			bool bAutoPlay);
	/*	The same for a participant whose slot has passed to another one:
		score 0, not alive, and no value in the last two columns. */
	bool addEndOfFormer(int iParticipantID);
	/*	The lowest participant ID above iAfter that has no row in table
		ParticipantEnd; -1 if there is none. */
	int queryWithoutEndAfter(int iAfter);
	// XANA: 12-21-2026 The ending in the game's database (Claude)
};
// XANA: 12-16-2026 Per-game database in the savegame (Claude)

// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)
struct SQLText
{
	/*	An XML type key as it is, or empty if there is none or a command
		would refuse it: more bytes than a text of a command has, or not
		well-formed UTF-8. A key is never cut: half a key names nothing. */
	static CvString key(const char* szType);
};

// The type keys of the settings row; the numbers are those in SQLCOMMAND_SETTINGS_SET_KEY
enum SQLSettingKeyTypes
{
	SQLSETTING_HANDICAP,
	SQLSETTING_AI_HANDICAP,
	SQLSETTING_WORLD_SIZE,
	SQLSETTING_CLIMATE,
	SQLSETTING_SEA_LEVEL,
	SQLSETTING_START_ERA,
	SQLSETTING_GAME_SPEED,
	SQLSETTING_CALENDAR,
	NUM_SQLSETTING_KEYS
};

/*	How the game was set up (tables GameSettings, GameOption and
	GameVictory). The writes are CvSQLCommands run with execute(), like those
	above: call them only from code that every machine runs at the same
	point of the game. Plain values; CvGame::recordSettings gathers them. */
struct SQLSettingsData
{
	// Whether the game has its settings row
	bool isRecorded();
	/*	Writes the one row of table GameSettings, without its labels, bUWAI
		and its type keys. szModName: a narrow string of the game; printable
		ASCII is kept, any other byte becomes '?'. szMapScriptName: wide,
		stored as UTF-8. Both are cut to what a command takes, and NULL or
		an empty text is stored as NULL. False if the game has no database,
		is not registered, has the row already, or a value is refused. */
	bool add(int iModID, const char* szModName, const wchar_t* szMapScriptName,
			int iMapWidth, int iMapHeight, int iStartYear, int iMaxTurns, bool bScenario);
	/*	Two labels of the settings row, its series and its season (the XML
		defines SQL_ARCHIVE_SERIES and SQL_ARCHIVE_SEASON or what was typed
		in the game, as the game's narrow strings; NULL for none), and
		whether UWAI was in charge. Of a label, printable ASCII is kept,
		any other byte becomes '?', and it is cut to what a command takes.
		An empty label and the word NONE are stored as NULL. False unless
		the settings row exists.
		XANA: 01-01-2027 (Claude) The row has a third label, the Match,
		which setMatch writes: this function leaves it as it is. */
	bool setLabels(const char* szSeries, const char* szSeason, bool bUWAI);
	// XANA: 12-23-2026 (Claude) The two labels as they are stored; empty: none
	bool queryLabels(CvString& szSeries, CvString& szSeason);
	// XANA: 01-02-2027 Game labels changed in the running game (Claude)
	/*	Whether UWAI was in charge, as the settings row has it. setLabels
		writes that value anew with every call, and it is under the record
		hash of the cross-save file: whoever changes the labels of a game
		that has its row hands setLabels what this function gives, never
		what the game's options say by then. False, and bUWAI false, if the
		game has no database or no settings row, or if the row has no value
		(NULL: its labels' command never ran). */
	bool queryUWAI(bool& bUWAI);
	// XANA: 01-02-2027 Game labels changed in the running game (Claude)
	// XANA: 01-01-2027 Game labels typed in the game (Claude)
	/*	The Match of the settings row, a third label: the match inside a
		season (the XML define SQL_ARCHIVE_MATCH or what was typed in the
		game, as a narrow string; NULL for none). It is treated as setLabels
		treats a label, and an empty Match and the word NONE are stored as
		NULL. False unless the settings row exists. (A game without a Match
		needs no call: the column is NULL until this function sets it.) */
	bool setMatch(const char* szMatch);
	// The Match as it is stored; empty: none. False if there is no settings row.
	bool queryMatch(CvString& szMatch);
	// XANA: 01-01-2027 Game labels typed in the game (Claude)
	/*	One type key of the settings row; an empty key is stored as NULL.
		False unless the settings row exists and eSetting is one of the
		eight. */
	bool setKey(SQLSettingKeyTypes eSetting, const CvString& szKey);
	// The next row of table GameOption or GameVictory; an empty key is refused
	bool addOption(const CvString& szOptionKey);
	bool addVictory(const CvString& szVictoryKey);
};
// XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude)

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
	// XANA: 12-21-2026 The evaluation record of a war (Claude)
	/*	Whom the two utilities of war iWarID are about (table
		WarEvaluation): eAgainst, a player slot, the leader of the team
		that the declarer was weighed against. With it, each utility
		without what an aspect that reads the cross-save file adds to it;
		MIN_INT for a side without a value (stored as NULL).
		iDeclarerPersonality, iAgainstPersonality: the rows of table
		ParticipantPersonality that held for the declarer and for eAgainst
		when the utilities were computed (queryPersonality at that moment);
		an ID that names no row is stored as NULL.
		False if the row is refused: no such war, a second row for it,
		nobody in the slot. */
	bool addEvaluation(int iWarID, PlayerTypes eAgainst, int iDeclarerBaseUtility,
			int iTargetBaseUtility, int iDeclarerPersonality, int iAgainstPersonality);
	// XANA: 12-21-2026 The evaluation record of a war (Claude)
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

// XANA: 12-21-2026 First contacts in the game's database (Claude)
/*	The first contacts between participants (table Contact). The write is a
	CvSQLCommand run with execute(), like those above: call it only from code
	that every machine runs at the same point of the game. Plain values;
	CvGame::recordContact gathers them from the game. */
struct SQLContactData
{
	/*	A row for the two participants that hold the slots ePlayer and eOther
		now (the leaders of two teams), the lower participant ID first.
		Writes nothing, and still returns true, if the two have their row
		already, if a slot has no participant, or if both slots are the
		same. False if the game is not registered or SQLite reports an
		error.
		bInheritedWar: the row is written from existing state, the two
		teams are at war and table War has no open row for that war. */
	bool add(PlayerTypes ePlayer, PlayerTypes eOther, int iTurn, bool bInheritedWar);
	// Whether two participants (their IDs, in either order) have their row
	bool isRecorded(int iParticipantID, int iOtherParticipantID);
};
// XANA: 12-21-2026 First contacts in the game's database (Claude)

// XANA: 12-21-2026 Eliminations in the game's database (Claude)
/*	The deaths of participants (table Elimination), and the note of a last
	city that has changed its owner (table LastCityLoss), from which a death
	takes its cause. The writes are CvSQLCommands run with execute(), like
	those above: call them only from code that every machine runs at the
	same point of the game. Plain values; CvGame::recordLastCityLoss and
	recordElimination gather them from the game. Participants are given by
	their IDs. */
struct SQLEliminationData
{
	/*	Notes that a participant has lost its last city on iTurn through a
		change of owner: how (szCauseKey: CONQUERED or CEDED) and to whom,
		a player slot; a slot without a participant (NO_PLAYER, the
		barbarians, a minor civ) names nobody. A newer note takes the
		place of the older one.
		False if there is no such participant, or the row is refused (for
		one, because the taker is the participant itself). */
	bool setLastCityLoss(int iParticipantID, int iTurn, const char* szCauseKey,
			PlayerTypes eTaker);
	/*	The note that a death of a participant on iTurn can take its cause
		and its taker from: the participant's note, if it is of iTurn or of
		the turn before, and the participant has not died since this loss.
		XANA: 12-22-2026 Compare elimination IDs within one turn (ChatGPT).
		An ambiguous note from schema 3 cannot establish a cause.
		True if there is such a note; szCauseKey and iTakerParticipantID
		(-1: nobody is named) are set then, and left as they are otherwise. */
	bool queryNote(int iParticipantID, int iTurn, CvString& szCauseKey,
			int& iTakerParticipantID);
	/*	A new row for the death of a participant on iTurn. szCauseKey:
		CONQUERED or CEDED with the taker of the note (a participant's ID;
		-1 for nobody), or OTHER. iScore: the score that the game had
		stored for it. bConfirmed: the game has declared it dead.
		False if there is no such participant or the row is refused. */
	bool add(int iParticipantID, int iTurn, const char* szCauseKey,
			int iTakerParticipantID, int iScore, bool bConfirmed);
	// The elimination that was recorded last; -1 if there is none
	int queryNewest();
};
// XANA: 12-21-2026 Eliminations in the game's database (Claude)

// XANA: 12-23-2026 The seed in the game's database (Claude)
/*	The validator is shared by the archive reader and the savegame codec.
	The old table accessors and publisher remain for flag-29 compatibility
	and fixture construction. Gameplay reads CvGame::getLoopHistory(). */
struct SQLSeedData
{
	// Old saves only. The new-game path never writes seed commands.
	bool readLegacy(Seed::Stage& kStage, std::string& szState) const;
	bool removeLegacy() const;
	// Whether the game has asked for its seed: table SeedInfo has its row
	bool isRecorded();
	// The state in that row (SEEDED, OFF, NO_FILE, ...); empty if there is no row
	CvString queryState();
	// How many rows a table of the seed has; -1 if it cannot be asked
	int queryLeaders();
	int queryPairs();
	int queryVictories();
	/*	NULL if the rows of kStage can be written as they are; otherwise
		what is wrong with them, as a fixed text of at most 12 characters.
		The rows have to be what a command takes and what the tables' keys
		demand, so that no command can fail for what the cross-save file
		holds: every key well-formed UTF-8 of at most 127 bytes and not
		empty (a personality key and a label may be empty: none), every
		count nonnegative (except the two unavailable counts of WINS_ONLY), the lists in the strict order of their keys
		(which makes each key unique), every place that a pair or a victory
		names within its list, and the whole within the limits of
		CvSeedData.h ("too large"). Uses no database. */
	static const char* validate(Seed::Stage const& kStage);
	/*	What the rows of kStage are reckoned to take in the game's
		database, in bytes: 4 for a number, the bytes of a key, and 12 for
		a row. A measure for Seed::MAX_BYTES, on the safe side. */
	static int rowBytes(Seed::Stage const& kStage);
	/*	Writes the rows of kStage, and then the row of SeedInfo with the
		state SEEDED or WINS_ONLY, in one transaction. True if all of it is in the
		database. False if the game has no database, has asked for its seed
		before, kStage does not pass validate, or a command failed: then
		the transaction has been rolled back and no row of the seed is
		there. (The commands that ran still count in the manager's command
		counter and digest; this is not done in a network game.) */
	bool publish(Seed::Stage const& kStage);
	/*	The row of SeedInfo alone, for a game that gets no seed: szStateKey
		says why (OFF, NO_FILE, EMPTY, REFUSED, FAILED). False if the game
		has no database, has the row already, or the row is refused. */
	bool setInfo(const char* szStateKey, Seed::Counts const& kCounts);
};
// XANA: 12-23-2026 The seed in the game's database (Claude)

// XANA: 01-01-2027 Game labels typed in the game (Claude)
/*	The labels of a game and the scope of its seed, as plain values. A text
	is printable ASCII of at most MAX_SQLCOMMAND_TEXT_LENGTH bytes; an empty
	text says that the game has no such label. iScope: a Seed::ScopeTypes
	(CvSeedData.h). */
struct SQLGameLabelValues
{
	SQLGameLabelValues(); // no label, Seed::SCOPE_SEASON
	CvString szSeries;
	CvString szSeason;
	CvString szMatch;
	int iScope;
};

/*	Where labels that are typed in the game wait for the game that takes
	them. One store for the process, in memory only: it is not saved, reads
	no XML define and touches no database. Its slots:
	typed - what apply was given last. The next new game takes it, once.
	kept - what a game that is set up anew hands to its successor: values,
		or the mark "as XML" (the game had no labels on record). It is taken
		before anything typed, and whichever comes first stays until it is
		taken or dropped.
	last used - a copy of what apply was given last. No game takes it.
	The last outcome says what became of typed or kept values, for the
	screen. A game gets all of its values from one slot or all of them from
	the XML defines (which the caller reads), never some of each. */
struct SQLGameLabels
{
	// Where take found the values of a game
	enum SourceTypes
	{
		SOURCE_XML,	// in no slot: the caller reads the XML defines
		SOURCE_TYPED,
		SOURCE_KEPT
	};
	// What became of the values that a game was to get
	enum OutcomeTypes
	{
		OUTCOME_NONE,	// nothing to tell: at the start, and after every apply
		OUTCOME_USED_TYPED,
		OUTCOME_USED_KEPT,
		// Given up, because the game ...
		OUTCOME_DISCARDED_NO_DATABASE,	// has no database (hotseat, PBEM, network)
		/*	is not running (it has ended; a safeguard that Regenerate Map,
			which keeps the game's own values first, does not reach) */
		OUTCOME_DISCARDED_NOT_RUNNING,
		// could not be given its row, or gave up its database before its labels were written
		OUTCOME_DISCARDED_NOT_REGISTERED
	};
	/*	One box as it is stored. szTyped: what the box holds, up to its
		first NUL; NULL is an empty box. Each character from 32 to 126 is
		that byte, any other is '?'. If that, cut to what a command takes,
		is what CvSQLCommand::asciiFromNarrow makes of szXML (the define's
		text; NULL for none), it is the result: a box that nobody has
		touched never changes a label, so XML text keeps its blanks.
		Otherwise the text loses the blanks at both ends and is cut then,
		and loses the blanks that the cut has left at its end. */
	static CvString normalize(const wchar_t* szTyped, const char* szXML);
	/*	Puts the three boxes, each through normalize with its XML text, and
		the scope into the typed slot and into last used; whatever the
		typed slot held is replaced. A scope that is no Seed::ScopeTypes
		counts as SCOPE_SEASON. An empty box is a value of its own (no
		label), not a wish for the XML text. Sets the last outcome to
		OUTCOME_NONE. */
	static void apply(const wchar_t* szSeries, const wchar_t* szSeason,
			const wchar_t* szMatch, int iScope, const char* szXMLSeries,
			const char* szXMLSeason, const char* szXMLMatch);
	// Empties the typed slot. Last used and kept stay as they are.
	static void clearTyped();
	static bool isTypedWaiting();
	// False, and kValues as it was, if nothing is waiting or was ever applied
	static bool getTyped(SQLGameLabelValues& kValues);
	static bool getLastUsed(SQLGameLabelValues& kValues);
	/*	Arm the kept slot: with values (their texts as asciiFromNarrow has
		them, their scope as apply counts it), or with the mark "as XML".
		Neither does anything while the slot is armed. */
	static void keep(SQLGameLabelValues const& kValues);
	static void keepAsXML();
	static void dropKept();
	static bool isKeptArmed();
	/*	The values for a game that is being set up. Kept values come first:
		SOURCE_KEPT, and the kept slot is disarmed. A kept mark "as XML":
		SOURCE_XML, and the slot is disarmed; typed values stay waiting.
		Otherwise typed values, if any wait: SOURCE_TYPED, and the typed
		slot is emptied. Otherwise SOURCE_XML. kValues is set only when the
		result is not SOURCE_XML. Last used is never changed. */
	static SourceTypes take(SQLGameLabelValues& kValues);
	// What became of the values, as the caller of take tells it
	static void noteOutcome(OutcomeTypes eOutcome);
	static OutcomeTypes getLastOutcome();
	// Everything as it is when the process starts. For the host tests only.
	static void reset();
};
// XANA: 01-01-2027 Game labels typed in the game (Claude)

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