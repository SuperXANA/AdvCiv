# The game database: in the savegame, with a cross-save archive beside it

XANA: 2026-12-16 (Claude). Design for the database that records games, and
the first round of its implementation. Round 1 is in the DLL sources of this
branch. **It has been tested on the host, compiled with MSVC 7.1
([Buildkite #40](#msvc-71-buildkite-40)), and has run in a game: a new
single-player game, four saves and a load, on December 18, 2026
([first run](#first-run-in-the-game-december-18-2026)).** An attempt before
that ran an older DLL by mistake
([what happened](#first-attempt-in-the-game-december-18-2026)). The code
written since then, which says on screen which DLL is speaking and what its
database is doing
([status](#status-on-screen-for-the-debugger-in-sqlitelog)), has been tested
on the host, compiled with MSVC 7.1
([Buildkite #43](#msvc-71-buildkite-43)) and seen in a game
([second run](#second-run-in-the-game-reported-december-20-2026)).

**Round 2, stage 1** (December 20, 2026) gives the database its first
content beyond the game and its participants: the
[wars of the game and how the game ended](#round-2-stage-1-the-wars-of-a-game-and-its-ending).
It has been tested on the host, compiled with MSVC 7.1
([Buildkite #46](#msvc-71-buildkite-46)), and has run in a game: a whole
AI Auto Play game of 328 turns with 31 wars and a victory, one more war
declared by hand after it, and a Retire after a reload
([third run](#third-run-in-the-game-reported-december-21-2026)).
[What to check in the game](#what-to-check-in-the-game) lists what is still
to be seen there.

Background: [SQLiteSerialization.md](SQLiteSerialization.md) (experiments E1
to E12 and the rules for a save hook) and
[SQLiteNetMessage.md](SQLiteNetMessage.md) (commands and their opcodes).

## Summary

- **Each game has its own database, in memory, and its image is part of the
  savegame.** Loading a save brings back the database as it was at that
  save. There is no per-game file, and no `-MP_<name>` file.
- **Round 1 is single player only.** Network, hotseat and PBEM games have no
  database yet. A savegame from before this change loads as before and gets
  none.
- **The schema is compiled into the DLL**
  ([`CvGameDatabaseSchema.h`](../CvGameCoreDLL/CvGameDatabaseSchema.h)); no
  `.sql` file is read. Four tables so far: the game, who takes part in it
  (colonies with their parent and generation), the wars between them with
  what each war was worth to either side according to UWAI, and how the game
  ended. The schema is a list of versioned steps, so that a later DLL can
  load an older save and upgrade it; it is at version 2.
- **A bad or missing image never fails a load.** The game continues without
  a database.
- **The cross-save file is designed here and partly built.** Since
  December 21, 2026 (Build A, step A13) a single-player game writes its
  record into `My Games\CvGameArchive\CvGameArchive.sqlite` when its ending
  is recorded, unless `SQL_ARCHIVE_WRITE` is 0
  ([the call](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13)),
  and an ended game that is not in the file gets a second chance whenever
  one of its savegames is loaded
  ([step A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14));
  nothing reads the file for the game yet. It is stage 2 of Round 2:
  [decided, not built](#round-2-stage-2-decided-not-built) lists what XANA has settled for it.
- **The savegame format is now `uiFlag` 29**, on top of the flag-28 base of
  AdvCiv 1.14. A branch that is still at flag 27 needs the flag-28 change
  before this one.

## The design

One manager (`DB`), one connection for the game, two databases with
different jobs:

| | Per-game database | Cross-save archive (Round 2, stage 2) |
|---|---|---|
| Where | In memory (`main`); its image is in the savegame | One file, `My Games\CvGameArchive\CvGameArchive.sqlite` |
| Who reads it | Game rules and AI, at any time | Screens at any time; the game only at the two moments below |
| When written | During play, by `CvSQLCommand` opcodes | Once per game, at its first ending |
| Same on all machines | Yes, by construction | No, and it does not need to be |

The archive touches a game twice, and a third time only to repeat a write
that failed (the second chance of stage 2, [decided, not built](#round-2-stage-2-decided-not-built)).
(The first plan attached the
file to the game's connection as schema `archive`. The plan for stage 2
gives the work to a second connection that lives for the length of the copy:
it opens the file and receives a copy of the game's image, so that nothing
that goes wrong with a file can leave the game's own connection inside a
transaction. See [Later rounds](#later-rounds).)

1. **Game start, seed.** Rows about this game's leaders are copied from the
   archive into the per-game database. From then on the AI reads only the
   per-game database. Memories are fixed when the world is created:
   finishing another game in between does not change a running one.
   (As decided for stage 2, the rows are a summary, not copies of past
   games: one row per leader seen in the archive's window, whether or not
   that leader is in this game, and one per pair of leaders observed there:
   [decided, not built](#round-2-stage-2-decided-not-built).)
2. **First ending, merge.** The game's records are copied into the archive
   in one transaction. The game ID is the primary key and a conflict does
   nothing, so a later ending of the same game (reload and win, extended
   play) adds nothing.

Why it is built this way:

| Idea | Decision |
|---|---|
| A file per multiplayer game, named by game name or by seed | No per-game file at all. Seeds are not an identity: advc.027b reuses them to reproduce a game. The game ID is made once and stored in the per-game database, so it is in every save. |
| `m_iNumSessions` as part of row keys | Not a key. A reload restores the database of that save, so the rows of an abandoned branch vanish with it, as units do; no timeline or occurrence IDs are needed. Two branches from one save also have the same count. Round 2 stores it once, at the ending, as `iSessions` for scoring. |
| A second `CvDatabaseManager` in `CvGame` | One manager. `SQLiteStatement` and `SQLiteTransaction` are bound to `DB`, and the merge is one `INSERT ... SELECT` across an attached schema. |
| An unsaved read-only copy of the archive for AI queries | For screens only. It would differ between machines and change under a running game. The AI gets its history from the seed. |
| One `.sqlite` file per finished game | One archive. Aggregating over N files needs N attaches and breaks when a file is moved. `VACUUM INTO` (E12) can export a single game for a database browser. |
| Player slot as the identity of a participant | A human-founded colony can reuse a dead player's slot (`CvPlayer::getSplitEmpirePlayer`). Participants have their own IDs, and each row has its parent and generation. |

This replaces the protocol of
[SQLitePersistencePrototype.md](SQLitePersistencePrototype.md), which was
written for a file that outlives reloads.

### Suggestions from the review by Google's AI mode

| Suggestion | Taken as |
|---|---|
| Schema compiled into the DLL as C string literals | Yes, as an array of statements. MSVC 7.1 limits a quoted piece to about 2000 characters; the test checks it. |
| `PRAGMA user_version` at the top of the schema text | No. The manager sets it from `SQL_SCHEMA_VERSION` after the last step, inside its transaction: one source for the number. |
| `CREATE TABLE IF NOT EXISTS` | No. It would accept an existing table of another shape. |
| A header of parameter-name constants | No. Each row of the command table ties the names to its SQL, and the tests check them. |
| Integers and text only; `STRICT` tables | Yes. |
| `ORDER BY` a unique key on every read of several rows | Yes, as a rule with a test. |
| `sqlite3_malloc64`, `FREEONCLOSE`, `RESIZEABLE`, spare bytes, image hash, read-only validation, size limit | Yes; rules 4 to 9 of the serialization document. |
| The host sends its seed rows as `CvNetSQLCommand`s | Round 3. Not as one large message: the EXE's size limit is unknown. |
| Digest or image hash in `calculateSyncChecksum` | Round 3. |
| Lift the ASCII rule for command text | Round 4 at first; moved to Round 2, stage 2 by the decisions of December 21, 2026. Round 1 stores XML type keys and a hexadecimal ID, which are ASCII. |
| Natural keys: game ID plus XML type keys | Yes, in the archive. Inside one game, integer participant IDs. |
| `ATTACH` and UPSERT for the merge; `VACUUM` only outside play | Round 2. |

## Round 1: what the code does

### Tables

[`CvGameDatabaseSchema.h`](../CvGameCoreDLL/CvGameDatabaseSchema.h). These
are the two tables of schema version 1; version 2 adds
[two more](#tables-of-version-2). All tables are `STRICT`.

| Table | Rows | Columns |
|---|---|---|
| `Game` | Exactly one | `szGameID` (16 hexadecimal digits), `szRulesetKey` (`SQL_RULESET_KEY`), `iStartTurn` |
| `Participant` | One per major civ alive when the game has been set up, one per player that joins later | `iParticipantID` (0, 1, 2, ... in the order of joining), `iPlayerID` (slot), `szLeaderKey`, `szCivKey` (XML type keys), `bHumanAtJoin`, `iParentParticipantID` (colonies), `iGeneration` (0, or the parent's plus 1), `iTurnJoined` |

- **Which players.** The major civs alive at the end of setup, in slot
  order (`PlayerIter<MAJOR_CIV>`): not the barbarians and not minor civs.
  They take no part in diplomacy, and a barbarian row would match every game
  in the archive. A player that joins later always gets a row.
- **Slots and participants.** A human-founded colony can take the slot of a
  dead player, so `iPlayerID` is not unique. The participant that holds a
  slot now is the row with the highest `iParticipantID` for it.
- **`bHumanAtJoin`** is `isHuman() || isHumanDisabled()` when the row is
  written: in AI Auto Play it is still 1 for the human's player. It is not a
  record of who controlled the participant later (Rise and Fall, the debug
  player switch, a human who retires). A later round can add a table of
  control changes, written from `CvPlayer::setIsHuman`.
- **`szRulesetKey`** is the constant `SQL_RULESET_KEY` in
  `CvDatabaseSchema.h`, `AdvCiv.types.1` for now. Raise it by hand when a
  leader or civilization type key is renamed or reused for something else.
  It is not the mod folder's name, which differs between players and need
  not be ASCII.

#### Versions and older savegames

The schema is a list of steps, each one statement tagged with the version
that introduced it. A new database runs all of them.

| Image from a savegame | What `loadImage` does |
|---|---|
| Same version as the DLL | Checks it against the schema that the steps of that version produce. |
| An older version v | Checks it against the schema of version v, loads it, then runs the steps of the later versions and sets the new version. Every machine that loads the same save runs the same steps, so the images stay equal. |
| A newer version, or none | Refused: this DLL does not know its tables. |

Rules that follow, written into the header:

- **A shipped step is never edited**, not even a blank. A savegame holds its
  exact text, and the schema comparison would refuse every older save.
  `tests/test_sqlite_savegame.py` holds a hash of the steps of each shipped
  version (1 and 2) and fails if they change.
- **A change is a new step with a new version**: `CREATE TABLE`,
  `CREATE INDEX`, or `ALTER TABLE ... ADD COLUMN` with a `DEFAULT` or
  allowing `NULL`, because rows of older games have no value for it. For
  example, an `iSeason` stamped at game start does not exist for games begun
  under version 1.
- The root pages of the tables are not compared: an upgraded image can have
  its new table elsewhere than a new database has it.

The test builds a second binary with an invented next version (a column and
a table) and checks both directions: a save of the DLL's version loads into
it, is upgraded and can be played on, and the DLL's own binary refuses that
binary's save and reads the rest of the savegame correctly. Since version 2
it also builds an image from the steps of each earlier version, with a game
and its participants in it, and checks that the DLL loads it, upgrades it,
keeps its rows, counter and digest, and plays on.

### When things happen

| Moment | Code | What happens |
|---|---|---|
| A game is set up or a save is about to be read | `CvGame::reset` → `DB.reset()` | A new, empty database with the schema, if the game is single player (`CvInitCore::getType` is `GAME_SP_NEW`, `GAME_SP_SCENARIO` or `GAME_SP_LOAD`). Page size 1024, UTF-8, foreign keys on, size limit 16 MiB. It is serialized and deserialized once, so that it is of the "loaded" kind from its first statement (rule 3). |
| Setup of a new game is complete | `CvGame::setFinalInitialized(true)` → `registerInDatabase` | The `Game` row, then a `Participant` row for each major civ alive, in slot order. Not earlier: players are initialized after `CvGame::init`, and True Starts and advc.250c can still change leaders, civilizations and the start turn in `setInitialItems`. |
| Regenerate Map | `CvGame::regenerateMap` | The database is reset; the game is registered again at the end, under a new ID. |
| A player joins a running game (a colony, or one added by Python) | `CvPlayer::initInGame` → `CvGame::recordParticipant` | A `Participant` row. |
| A colony gets its parent | `CvPlayer::setParent` | The row gets `iParentParticipantID` and `iGeneration`. |
| Save | `CvGame::write` → `DB.saveImage` | The section below, as the last thing that `CvGame` writes. |
| Load | `CvGame::read` → `DB.loadImage` | The image replaces the empty database, if it passes the checks. A save with `uiFlag` below 29 has no section: no database for that game. |

All writes are `CvSQLCommand`s run with `execute()` from code that every
machine runs (`SQLCOMMAND_GAME_REGISTER`, `PARTICIPANT_ADD`,
`PARTICIPANT_SET_PARENT`). None of the three may arrive from the network.

**If a participant's row cannot be written** after the game has been
registered (the database is full, or a type key is not ASCII), the game gives
up its database for the rest of the game. A slot could otherwise name its
dead former holder, as a colony or as the parent of a later one, and wrong
history would reach the archive. `CvGame::recordParticipant` does this, on
every machine at the same point. `SQLParticipantData::setParent` also
requires that the colony's row is the newest one and joined on the current
turn.

Known gaps: a player that Python adds gets a row but no parent. A player
revived by `CvPlayer::verifyAlive` (WorldBuilder) passes neither hook and
keeps its old row. Changing a living player's civilization or leader (the
debug screen `Assets/Python/Contrib/ChangePlayer.py`) leaves the old keys
in its row.

### The section in the savegame

Written by `CvDatabaseManager::saveImage`, read by `loadImage`:

| Field | Type | |
|---|---|---|
| Size | `int` | Bytes of the image; 0 if the game has no database. Nothing follows a 0. |
| Hash | `unsigned int` | 32-bit FNV-1a of the image |
| Counter | `int` | `DB.getNumCommandsExecuted()` |
| Digest | `unsigned int` | `DB.getCommandDigest()` |
| Image | bytes | As `sqlite3_serialize` returns it |

`loadImage` always consumes the section, so that what follows in the
savegame is read from the right position. It uses the image only if all of
this holds, and otherwise leaves the game without a database:

1. The stored hash equals the hash of the bytes.
2. The header, before SQLite sees anything: size a multiple of 1024 and at
   most 16 MiB, magic string, page size 1024, not marked as WAL, page count
   equal to the size, text encoding UTF-8.
3. On a second connection that cannot write: `user_version` is between 1
   and `SQL_SCHEMA_VERSION`; `sqlite_schema` (without root pages) equals
   what the steps of that version produce; `PRAGMA integrity_check` says
   `ok`; `PRAGMA foreign_key_check` returns nothing. In this order:
   `integrity_check` evaluates the `CHECK` constraints of every row, and only
   after the schema comparison are those the DLL's own.
4. The game's connection accepts the image and can read from it.
5. An older version is upgraded (see above). If that fails, the game has no
   database.

The one case in which the section cannot be consumed is a size that
`saveImage` never writes (negative, or above 16 MiB). Such a savegame is
damaged, and what follows the size in it cannot be located.

These checks stop accidental damage and images that do not fit this DLL.
They cannot tell changed rows from real ones: of the 341 distinct damaged
images with a recomputed hash in the test, 223 were accepted, and then used
without an error. Most of those have damage in bytes that SQLite does not
read: free space inside pages, and on page 1 stale copies of the schema rows
that SQLite moved to later pages once they had grown. See E7.

### Single player only, and how that is decided

`CvDatabaseManager::isGameModeSupported` names the three single-player game
types. `isValid()` asks it every time, because of one case: when a
single-player save is loaded into a hotseat or network game, the type that
`CvGame::read` sees is still the one stored in the save (`CvInitCore::write`
turns it into `GAME_SP_LOAD`); the EXE sets the session's type afterwards.
The image is then loaded, the database goes out of use as soon as the type
changes, and the next save is written without one.

### Status: on screen, for the debugger, in sqlite.log

XANA: 2026-12-18 (Claude). Every event of the database makes one line
(`CvDatabaseManager::logEvent`), and the line goes three ways:

| Where | Which events | What it needs |
|---|---|---|
| `Logs\sqlite.log` | All | `LoggingEnabled = 1` under `[DEBUG]` in `CivilizationIV.ini`. The EXE writes the file (`gDLL->logMsg`), and the DLL cannot ask whether it does: `CvGlobals::isLogging` mirrors `MessageLog`, not `LoggingEnabled` (AdvCiv manual, appendix 007). A quick test from outside: with logging on, `xml.log` in the same folder has hundreds of lines; with logging off it stops after about six (the manual, and forum reports). |
| The debugger (`OutputDebugString`) | All, with `sqlite.log: ` in front | A debugger attached to the game, for example `cdb -g -G -pn Civ4BeyondSword.exe`, or DebugView. Nothing in the INI. |
| The screen, as an event message for the active player | News and problems (table below) | A single-player game, `SQL_STATUS_MESSAGES (1)` in `CvDatabaseSchema.h` (the default), and `NoEventMessages = 0` in the INI. The INI describes 1 as "no on-screen event messages". |

A log line:

```text
saved: thread 3060 (database opened by 3060), game type 0, image 6144 bytes, hash bf569506, commands 19, digest cc24461b, rows Game|Participant 1|18, SQLite error 0
```

(A line of the first run. Since December 20, 2026 the row counts include
the wars, `rows Game|Participant|War 1|18|0`, and the image of a new game
is larger: it has two more tables.)

`image ... bytes, hash ...` is the image that a save wrote, or that a load
read or refused. `new database`, `game registered` and `savegame read` give
the game's image as it is at that moment (`CvDatabaseManager::logState`), so
equal numbers in two lines of a game mean that nothing changed in between.
Other events have 0 there, and so does a state line or a save inside a
transaction.

The messages on screen are meant to stay. They show players, and modders who
build on this, that the game has a database and what it is doing, as BUG
announces itself when it loads. `SQL_STATUS_MESSAGES (0)` removes them.

On screen, an event makes two short messages (`CvDatabaseManager::takeStatus`,
shown by `CvGame::showDatabaseStatus`): what happened and what the database
is like, then the details.

```text
SQLite: game registered. Database on: schema 1, game 01db5a7c3f2e9a11, 18 participants, 19 commands.
SQLite 3.55.0, DLL of Dec 18 2026 05:12:44, assertions on. Image 6144 bytes, hash bf569506. One thread (3060).
```

```text
SQLite: loaded. Database on: schema 1, game 01db5a7c3f2e9a11, 18 participants, 19 commands.
SQLite 3.55.0, DLL of Dec 18 2026 05:12:44, assertions on. Image 6144 bytes, hash bf569506. One thread (3060).
```

| Part | Meaning |
|---|---|
| `game registered`, `loaded` | The event. |
| `Database on: schema 1, game ..., 18 participants, 19 commands` | The game's ID and participants as they were when the event happened, and the number of commands executed so far. Before the registration: `game not registered yet`. If the records could not be read: `game UNREADABLE`, and the event counts as a problem. In the ID, a character that is not printable ASCII, or that the screen takes for markup (`<`, `>`, `&`), appears as `?`: the ID of a loaded savegame is whatever its image holds. |
| `No database (game type N)` | The game has none. N is the EXE's game type; 0 to 2 are single player. |
| `Database out of use now (game type N)` | The game had a database when the event happened and has given it up since (`given up: ...`, `the game could not be registered`). The manager words it the same way when the EXE has announced a kind of game that has none, but such a game shows no status on screen. |
| `SQLite 3.55.0` | The version that the library in the DLL reports (`sqlite3_libversion`). |
| `DLL of Dec 18 2026 05:12:44` | When `CvDatabaseManager.cpp` was last compiled, by the builder's clock. Buildkite builds from scratch, so there it changes with every build. A local incremental build keeps the old stamp unless that file or one of its headers changed (Rebuild renews it). |
| `assertions on` / `off` | Whether assertions are compiled in: the Debug DLL, and a local Assert build. |
| `Image 6144 bytes, hash bf569506` | Size and hash of the image: the one saved, loaded or refused, or for `new database` and `game registered` the image as it is. Equal numbers in two messages mean the same bytes. |
| `SQLite error 1 (SQL logic error)` | SQLite's result code and its own words for it, for a step that failed. `given up: ...` never carries one: the command that failed there does not hand its code on. |
| `One thread (3060)` | The event, the database and the game's updates all ran on this thread. Otherwise `THREADS DIFFER: event A, database B, game C`: the thread on which the event happened (for `saved`: the one that writes savegames), the one that opened the database, and the one that runs the game's updates. Without a database only the first and the last are compared: `THREADS DIFFER: event A, game C`. |

Which events reach the screen:

| Event | On screen |
|---|---|
| `new database` | News. Usually replaced before it is shown: the latest news wins, and `game registered` or `loaded` follows at once. |
| `game registered` | News: a new game has been set up. |
| `loaded`, `loaded and upgraded from version N` | News. |
| `loaded without a database`, `loaded a savegame from before the database` | News: the savegame has no image. |
| `no database in this kind of game`, `refused: no database in this game mode` | News in the manager, but not shown: the screen gets status in single-player games only. |
| `saved`, `saved without a database` | The first save after other news, so once per game started or loaded, and the first save by any other thread than that one: which thread saves is one of the open questions. A problem if the thread is not the database's. A save does not take the place of news that is still waiting (the first update of a new game makes an autosave before `game registered` has been shown); the next save is told instead. Other saves go to the log and the debugger only. |
| `NOT saved: the database was inside a transaction`, `NOT saved: the database gave no image` | Problem, every time: the game has a database and the savegame has none. |
| `refused: hash`, `header`, `version`, `content`, `deserialize`, `upgrade failed`, `size`, `out of memory`, `probe failed`, `no database (it could not be created)` | Problem: the image of the savegame was not used. |
| `no database: the connection did not open`, `... could not be configured`, `the schema could not be installed`, `its image could not be made`, `the size limit could not be set`, `the previous one could not be closed`, `the game could not be registered` | Problem: the database could not be made. |
| `given up: a participant's row could not be written` | Problem (see [When things happen](#when-things-happen)). |
| `savegame read` | Log only. It gives the game type at the end of reading. |

How and when the messages appear:

- **News** is an ordinary event message in white. It stays in the Event Log
  for two turns. **A problem** is a major event in the warning colour and
  stays for 100 turns.
- **The manager only notes the event; `CvGame::update` shows it.** The event
  can happen while the EXE reads or writes a savegame: before the screen
  exists, and possibly on another thread. Showing it runs nothing on the
  database's connection.
- **One event waits at a time.** The latest one takes the place of news that
  has not been shown, with two exceptions: a routine save waits for the next
  save (above), and a problem that is waiting stays, because what follows it
  is mostly its consequence. What is still waiting when the next game begins
  is dropped. The log and the debugger have every event.
- **It waits for eight updates** in which the screen could show a message
  (`STATUS_DELAY_UPDATES`), because the interface is not ready at the very
  start of a game. It also waits while the graphics are not initialized, the
  game is still being set up, WorldBuilder is open (the game is not updated
  then), or it is not the human's turn: in between turns, advc.106b would
  count the message and show it a second time. A defeated human gets no
  turn any more, so nothing is shown after the defeat.
- **During AI Auto Play** both kinds are sent as major events, the only kind
  that `CvDLLInterfaceIFaceBase::addMessage` lets through then. In a Rise &
  Fall game it lets nothing through during Auto Play, so the news waits for
  the human.
- **The Dawn of Man screen does not cover the messages.** In the
  [third run](#third-run-in-the-game-reported-december-21-2026) they stood
  on that screen until they timed out. They are in the Event Log in any
  case.
- **The messages are saved with the game**, like every event message: news
  for two turns, a problem (and anything shown during Auto Play) for 100.
  The Event Log of a loaded game can therefore list older `SQLite` lines
  that name another DLL. The lines that count are the ones that appear after
  the game has started or loaded.

## Round 2, stage 1: the wars of a game and its ending

XANA: 2026-12-20 (Claude). Schema version 2. Everything here is inside the
savegame's database; no file is written yet.

### Tables of version 2

| Table | Rows | Columns |
|---|---|---|
| `War` | One for each time a team becomes at war with another, both major civs | `iWarID` (0, 1, 2, ... in the order of the declarations), `iStartTurn`, `iDeclarerParticipantID`, `iTargetParticipantID` (the leaders of the two teams when the war began), `iDeclarerTeamID`, `iTargetTeamID`, `szCauseKey`, `szWarPlanKey`, `iSponsorParticipantID`, `iDeclarerUtility`, `iTargetUtility`, `iEndTurn`, `szEndKey`, `iLoserParticipantID` |
| `GameEnd` | At most one | `iEndTurn`, `szEndKey`, `szVictoryKey`, `iWinnerParticipantID`, `bExtended`, `iSessions` |

| `szCauseKey` | The war |
|---|---|
| `DIRECT` | was declared by someone: an AI's units, the human player, a diplomacy answer, Always War, Python |
| `HIRED` | was paid for; `iSponsorParticipantID` names the sponsor |
| `EVENT` | came from a random event |
| `QUEUED` | followed from a war vote, a nuke, a voluntary vassal agreement, a colony's birth or a permanent alliance (K-Mod's "primary" declarations that run from the war queue) |
| `FOLLOWER` | pulled the team in through a vassal or a defensive pact |

`szWarPlanKey` is the declarer's war plan once the war had begun: `TOTAL`,
`LIMITED`, `DOGPILE`, `ATTACKED`, `ATTACKED_RECENT`, `PREPARING_LIMITED`,
`PREPARING_TOTAL`, `NONE`, or `UNKNOWN` for a number that is none of them
(Python can pass any).

| `szEndKey` of a war | Meaning | Loser |
|---|---|---|
| (empty) | The war is still running, or was when the game ended | |
| `PEACE` | The two made peace | None |
| `CAPITULATION` | The peace was part of a vassal agreement | The new vassal |
| `ELIMINATION` | One team has no living member any more | That team |
| `MERGED` | One team's last member joined another team (a permanent alliance) | None |

| `szEndKey` of the game | Meaning |
|---|---|
| `VICTORY` | Somebody won; `szVictoryKey` is the XML type key of the victory and `iWinnerParticipantID` the leader of the winning team |
| `RETIRED` | The human player retired |
| `DEFEAT` | No human player was left |
| `TIME` | The turn limit, without a winner |
| `RISE_FALL` | A Rise & Fall game ended by its own rules |
| `OTHER` | The state changed through a caller that the DLL does not know |

`bExtended` is 1 if the game went straight on into extended play, as it does
when it ends during AI Auto Play or under Autorun. `iSessions` is the number
of times the game had been loaded, plus one.

Team numbers are slots of one game, like `Participant.iPlayerID`. They serve
to find the open war of two teams when it ends, and will not go into the
archive. Keys are stored as text and not checked against a list: a key that
this DLL does not know must not cost a game its database.

### What a war was worth: the two utilities

UWAI, AdvCiv's war AI, never declares a war itself. It sets war plans, and
the declaration comes later from unit AI. It keeps no record of the number
that led to a declaration. `WarUtilityAspect::m_iU` is one aspect's share of
that number; the whole is what `WarEvaluator::evaluate` returns ("100 is
very high, 0 is no gain and no pain").

So the DLL asks at the moment of the declaration.
`UWAI::warUtilityNow(eAgent, eTarget, eSponsor)` runs UWAI's own evaluation
for a war that starts now: the call that UWAI makes when it weighs the
immediate switch to a direct war plan
(`UWAI::Team::considerConcludePreparations`), and, with a sponsor, the one it
makes before it lets itself be hired. `CvTeam::declareWar` calls it twice,
directly after its early return and before anything changes:

- `iDeclarerUtility`: the declarer against the target (against its master,
  if the target is a vassal), weighed as a total war if the declarer plans
  one and as a limited war otherwise. For a war that the AI planned itself
  this is normally 0 or more; a small negative number is not an error. A
  hired war is always weighed as a limited war with its sponsor, as UWAI
  weighs it before it lets itself be hired. The payment is not part of the
  number, which can have either sign: the four hired wars of the
  [third run](#third-run-in-the-game-reported-december-21-2026) had -17,
  14, -12 and 5. (UWAI itself takes the number as at most -1 when it
  decides whether it can be hired, `UWAI::Team::declareWarTrade`, and as
  at most -2 when it names its price, `declareWarTradeVal`. The row keeps
  the number as computed.)
- `iTargetUtility`: the same question with the roles swapped. What would
  starting this war have been worth to the target? A negative number means
  that the target did not want this war.

The evaluation has to run before the two are at war. Afterwards the same
call answers another question, whether to continue the war
(`WarEvalParameters`: `m_bConsideringPeace = ...isAtWar(...)`).

**No value is `NULL`, never 0.** A side has no value if it is human (in AI
Auto Play the human's civ counts as an AI and gets one), if UWAI does not
decide in this game (the legacy AI option, or UWAI running in the
background), on the game's first turn, if the side is a vassal, not a major
civ or has no city, or if UWAI would not let it scheme against the other
(not met, for one). Neither side gets a value if the war is not declared
now: a war from the war queue (`QUEUED`, `FOLLOWER`), or one that the Always
War option forces at first contact.

**The evaluation must not change the game.** It asks players for the value
of resources, and in a single-player game `CvPlayerAI::AI_baseBonusVal`
remembers each answer until the player's next turn; later AI decisions read
those values, and the savegame holds them. `warUtilityNow` copies the two
arrays of every player before the evaluation and puts them back after it
(`AI_copyBonusValueMemo`, `AI_restoreBonusValueMemo`). What an evaluation
can still leave behind was audited when this was planned: the cities'
population-rank cache, which is a pure function of the cities' sizes, and
text caches that are not saved. It draws no synchronized random numbers.
With a diplomacy screen open, UWAI may answer from its own short-lived cache
of evaluations.

### When things happen (version 2)

| Moment | Code | What happens |
|---|---|---|
| A team is about to declare war | `CvTeam::declareWar`, after `if (isAtWar(eTarget)) return;` | For a war declared now, while the game is recording: the two utilities are computed. |
| The war has begun | `CvTeam::declareWar`, after `AI().AI_postDeclareWar(eTarget, eWarPlan);` → `CvGame::recordWar` | A `War` row, if both teams are major civs and alive. The plan is final there and nothing is queued yet, so a war is written before the wars that follow from it. |
| Two teams make peace | `CvTeam::makePeace`, after the two `setAtWar(..., false)` lines → `CvGame::recordWarEnd` | The open war of the pair gets its end: `PEACE`, or `CAPITULATION` if the peace is part of a vassal agreement. |
| A team becomes a capitulated vassal | `CvTeam::setVassal`, after its early return → `CvGame::recordCapitulation` | The war that the capitulation has just ended gets its loser. (Who capitulated is not known in `makePeace`.) |
| A team has no living member any more | `CvTeam::changeAliveCount`, before it clears each at-war flag → `CvGame::recordWarEndOfTeam` | Each war of that team ends: `ELIMINATION` with the team as the loser, or `MERGED` if its last member lives on in another team. |
| The game ends for the first time | `CvGame::setGameState`, after `m_eGameState = eNewValue;` → `CvGame::recordEnding` | The `GameEnd` row. |

- **The game is "recording"** (`CvGame::isRecordingHistory`) when it has a
  database, its setup is through and it has its `Game` row. Not during the
  setup: barbarians and minor civs declare their wars then, and a scenario's
  wars are not declarations of this game.
- **Wars begin in one place and end in two.** `declareWar` holds the only
  `setAtWar(..., true)` calls; `makePeace` and `changeAliveCount` hold the
  only `setAtWar(..., false)` calls. The savegame test counts them, so that
  a new place does not go unnoticed.
- **Eliminated or merged?** `changeAliveCount` reaches 0 from
  `CvPlayer::setAlive` (the player's alive flag is cleared already) and from
  `CvPlayer::setTeam` (the player is alive and still on the old team). A
  plain loop over the players tells the two apart. `MemberIter` cannot: the
  cache behind it still lists a player that is dying.
- **A war is found by its two team numbers** when it ends
  (`SQLWarData::queryOpen`). A war that the database does not know ends
  without a command: wars of the barbarians and minor civs, wars of the
  game's setup, wars of a savegame from before version 2.
- **Every ending passes `setGameState`**, and the state never returns to
  `GAMESTATE_ON`: victory (through `setWinner`), no human left, the turn
  limit, Retire, Rise & Fall. A hook in `setWinner` alone would miss four of
  these. (An earlier version of this document named `setWinner`.) The
  first change of state is the ending; what is played afterwards writes
  nothing to `GameEnd`. Loading a savegame does not pass the setter, so a
  savegame that is already over is never recorded.
- **Retiring is known for certain**: `CvGame::retire` sets `m_bRetiring`
  around its call of `setGameState`. The other kinds follow from what the
  game knows at that moment, in this order: a victory type is set; retired;
  the game is over with no human alive (`countHumanPlayersAlive`, which
  counts the human of a game in AI Auto Play; not in Rise & Fall, which has
  turns without a human); the turn limit is reached; Rise & Fall.

All of these writes are `CvSQLCommand`s run with `execute()`
(`SQLCOMMAND_WAR_ADD`, `WAR_SET_UTILITY`, `WAR_END`, `WAR_SET_LOSER`,
`GAME_END`); none may arrive from the network. The functions in `CvGame`
take plain values (slots, team numbers, flags), so that the host test can
run them without a team class.

**If one of these rows cannot be written** although everything it needs is
there (the database is full, or there is no memory), the game gives up its
database, as it does for a participant (`CvGame::giveUpHistory`): a history
with a hole is not carried on, and will not be handed to the archive. The
ordinary cases write nothing and fail nothing: a side without a participant,
a war that the database does not know, a second ending.

### In the log

Wars are lines for `sqlite.log` and the debugger only; the ending is news
for the screen as well.

```text
war 3: slot 2 on 5, turn 87, DIRECT TOTAL, utility 37|none: thread 3376 (...), rows Game|Participant|War 1|18|4, SQLite error 0
war 3 ended: turn 120, CAPITULATION: thread 3376 (...)
war 3: lost by team 5: thread 3376 (...)
war 4 ended: turn 131, ELIMINATION, lost by team 7: thread 3376 (...)
game ended: VICTORY, turn 210: thread 3376 (...)
```

`utility 37|none` is the declarer's and the target's value. The log line
takes 160 characters of an event's text now (the screen's text keeps 60).

The line `no database in this kind of game ... game type -1`, which appeared
just before every load in the second run, comes from the EXE: it resets the
game before it loads another one, with no game type set. It now reads
`no game is set up: no database` and is not shown on screen.

### Known gaps of stage 1

1. Wars against barbarians and minor civs are not recorded.
2. Wars that exist when the game is registered (a scenario's wars, Always
   War contact during the setup) have no row.
3. A game begun under schema version 1: the wars that were running when it
   was upgraded have no row.
4. Teams of several players: the row names the leader of the moment.
5. A declaration that hits a vassal first: the `DIRECT` row and the two
   utilities (computed against the master) are on the vassal's row; the
   master's war follows as `QUEUED` or `FOLLOWER` without a utility.
6. Always War: its rows carry no utility. A declaration at first contact
   that is nested in another declaration can be written first, and as
   `QUEUED`.
7. A permanent alliance: the absorbed team's wars end as `MERGED` and go on
   as new `QUEUED` rows of the surviving team, which is then the declarer
   whoever began the war. Wars that the absorbed team joins at the merge
   start and end on the same turn. (`QUEUED` otherwise holds real
   declarations: war votes, nukes, a voluntary vassal joining.)
8. `assignVassal` called from Python while the two teams are at war: the war
   ends as `CAPITULATION` without a loser, because `setVassal` runs before
   the peace there.
9. Wars between a master and its own vassal carry no utility: UWAI does not
   let vassals scheme.
10. A human player who is conquered: the ending is `DEFEAT` without a
    winner. The conqueror's victory would only be found on the next turn,
    and the first ending is final.
11. On screen, the ending's news needs a turn of the human player. A
    defeated human sees it only in `sqlite.log`.
12. Answered by the
    [third run](#third-run-in-the-game-reported-december-21-2026): the EXE
    does not call the exported `setGameState` when a game is left through
    the menu. Leaving writes no ending, so a game that is left without one
    has none. Seen once. (Before that run this gap read: not known, and if
    it did, leaving would be recorded as an ending of the kind `OTHER`.)

### The console check opens a file

`BuildSQLite/check-file.h`, called by `check35x.c`, which both Windows
builders run. The game's database lives in memory, and so did everything in
the console check: no build of this library has ever opened a file. The
archive of stage 2 will be one. The new section makes a small database file
beside the executable and runs what the archive will need: a file name
beyond ASCII, a memory image deserialized into an attached schema, a
transaction that copies rows from the image into the file, a second
connection that meets the write lock, the clock, and the file's first bytes
read through the connection's own handle. It prints one line per step. In
Buildkite #46 it failed nothing: what SQLite's file code does as MSVC 7.1
built it was a finding for stage 2. On the host,
`tests/test_sqlite_serialize.py` expects every line.

**Found on both Windows builders** ([Buildkite #46](#msvc-71-buildkite-46),
Release and Debug): every line is the expected one. SQLite's Windows file
layer (`win32`) creates the file under a name beyond ASCII in the build's
own folder, takes a memory image into an attached schema, writes it in a
transaction with a journal that is gone after the commit, reads it back
with a second connection (`integrity_check` ok, UTF-8, rollback journal),
gives that connection `SQLITE_BUSY` while the first holds the write lock
and the lock after it lets go, keeps `application_id` in the header, tells
the time in 19 characters, and deletes both files. So the file code that
stage 2 needs works as this compiler built it, on these machines. What it
does in `Documents`, beside other programs, is still to be seen.

**Since December 21, 2026 (Build A, step A1) every line is a check** on the
value that both builders showed in #46. A result other than the expected
one ends the console check, and with it the build, after the connections
are closed and the files deleted; the message names the check and repeats
the line printed before it, because the build shows the program's own
output only when the program passes. What differs between Windows and the
host is checked as far as the two agree (the layer is `win32` or `unix`,
the clock gives a date and a time). The section also runs what stage 2
calls and no build of this library has run on a file: the first 100 bytes
before any statement (the magic, bytes 18 and 19, the encoding in bytes 56
to 59); `xAccess` for a file that exists and one that does not;
`sqlite3_db_config` for triggers and views, with a trigger that then does
not fire and a view that cannot be read; `sqlite3_changes`,
`sqlite3_get_autocommit`, `sqlite3_system_errno`; a foreign key of two
columns and a deferred one, `UNIQUE`, `WITHOUT ROWID`, both forms of
`ON CONFLICT`; `INSERT ... SELECT` with a `LEFT JOIN` out of the attached
image; UTF-8 text of 2, 3 and 4 bytes a character, read back byte for byte;
a reader opened without `CREATE` (a missing file gives 14 and none is made,
it reads while the other connection writes, a write under `query_only`
gives 8); sums by group with `temp_store` in memory; and how long the busy
timeout waits. 54 lines begin with `file ` (23 in #46; 49 with step A1,
one that step A6 added for a read of the game's own connection,
`NOT IN` with a subquery, three that step A8 added for the shape of
the command that writes a first contact: a row taken from a `SELECT` over
a join, with `ON CONFLICT ... DO NOTHING`, into a `STRICT` table with a
key of two columns and two foreign keys, on the connection that enforces
foreign keys, and one that step A10 added for the read before a death is
recorded: `NOT EXISTS` with a subquery that names the outer row, and
`BETWEEN`). Two lines of #46
read differently: `image` has 5120 bytes, not 4096, because the memory
database got a third table for the `LEFT JOIN`, and the closing line no
longer says that none of the lines decides the check. **The new lines have
run on the host only;** MSVC 7.1 has not built them.

Step A12 added ten more, 64 in all, for what the write to the archive and
its record hash do and no earlier line had
([the archive file](#the-archive-file-build-a-step-a12)): a number beyond
32 bits read whole and split into two halves, the bytes of a text, the
hash's arithmetic with three published values of FNV-1a, `PRAGMA table_info`,
and six shapes of statement (the highest key of several tables, the
difference of two counts, `CASE` with `EXISTS`, a copy with `CASE` over a
`CROSS JOIN` and a `LEFT JOIN`, an `UPDATE` from a subquery of the image,
rows up to a bound number). A follow-up added three, 67 in all: the file's
first bytes read through one connection's handle while the other holds the
write lock, that other connection taking the file exclusively, and the
same read under that lock.

## Round 2, stage 2: decided, not built

Stage 2 is the cross-save file. **No game reads that file yet.**
Build A is being built in steps. Of the file's own code the function that
names it is there
([the archive file's path](#the-archive-files-path-build-a-step-a2)), since
step A12 the function that writes a game into it
([the archive file](#the-archive-file-build-a-step-a12)), and since step
A13 the call: a single-player game is written into the file when its
ending is recorded
([the game is archived](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13)),
and since step A14 again when a savegame of an ended game is loaded and the
file does not have the game
([a second chance](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14)).
XANA
settled its design questions on December 21, 2026, after the
[third run](#third-run-in-the-game-reported-december-21-2026); the table
below holds the answers, and the points that a review from outside raised
later that day are decided too
([below](#raised-by-a-review-from-outside-on-december-21-2026-decided)).
The plan that turns all of it into steps was approved the same day; it
begins with a review of its newest parts, so details can still move. A
first plan of that day,
with a seed of whole records and the mod's own folder, was reviewed before
these decisions; what that review found and still applies is listed after
the table. Comments on the design are best made against this table.

Two things from [the design](#the-design) stay as they are. The archive is
opened by a second connection that lives for the length of one copy or one
read, and the game's own connection only hands out a copy of its image.
And whatever the rules or the AI read has to be in the savegame, so that a
reload gives the same game and, later, every machine of a network game
holds the same data: the seed is therefore copied into the per-game
database once, when the game is set up, and the file is not read again
during play.

### Decisions of December 21, 2026

| Question | Decision |
|---|---|
| Where the file is | `Documents\My Games\CvGameArchive\CvGameArchive.sqlite`. A fixed folder that every mod carrying this code shares; the DLL creates it. (The first plan used the mod's own folder.) |
| Telling mods apart in one file | Each game's record carries the mod ID (`SAVE_VERSION` of `GlobalDefines_advc.xml`, the number by which `CvReplayInfo` tells replays of different mods apart; 14223 in AdvCiv), the DLL's ruleset key (`SQL_RULESET_KEY`) and the mod's folder name. The seed takes only games whose mod ID and ruleset key both equal the running game's. |
| Archive tables | Ordinary tables, not `STRICT`: a database browser with an SQLite older than 3.37 cannot open a file that has a `STRICT` table. The values are type-checked in the game's own `STRICT` tables before they are copied. |
| Game settings | Recorded when the game is set up and copied to the archive: what `CvReplayInfo` keeps (difficulty, world size, climate, sea level, start era, game speed, calendar, start year, map script name, map width and height, the enabled game options, the valid victories), plus the AI's difficulty, the turn limit, whether it is a scenario, and the number of major civs at the start. |
| The settings' shape | One row with a column for each single setting, XML type keys for the types; the options and the victories as lists, one row each. |
| Text in commands | UTF-8 from this stage on: well-formed UTF-8 without a NUL, the byte limits (127 per value, 255 per command) unchanged. The map script name and the display names need it. This was a Round 4 item. |
| Display names | Each participant also records the leader's name and the civ's short name, in the game's language at the time. For every slot, the human's included, the leader's name is the leader's XML name, not the name typed at setup. The XML keys stay what SQL and the AI match on. (For Round 3: text in the local language differs between the machines of a network game.) |
| Older savegames | A savegame of schema version 2 gets its settings and names written when it is loaded and upgraded. |
| At the ending | Each participant's score (`CvGame::getPlayerScore`), whether it is alive, and the leader of its team at that moment, so that every member of a winning team can be counted as a winner. For an eliminated participant the score it had when it died, because a dead player's score is 0 afterwards. No other number per participant. |
| Eliminations | One row per death: the turn, who died, and a cause. `CONQUERED`: the last city was taken by conquest, with who took it (empty if not a major civ). `CEDED`: the last city left by culture flip, trade or a peace deal, with to whom. `OTHER`: no city change caused it. A civ that is brought back and dies again has two rows. A civ that has lost its last city but that the game has not yet declared dead when the game ends gets its row with the ending, marked as not confirmed ([second review](#a-second-review-from-outside-of-the-plan-december-21-2026), point 5). |
| AI Auto Play | A flag per participant at the ending: its slot is the human's and AI Auto Play is running it (`CvPlayer::isHumanDisabled`). `bHumanAtJoin` stays what was true at setup; the two together tell a leader that the AI played from one that a person played. The flag is taken just before the victory event is reported, because the Auto Play script switches Auto Play off in that event, before the ending is recorded ([second review](#a-second-review-from-outside-of-the-plan-december-21-2026), point 1). Besides the flag, each change of control gets a row with its turn: human, Auto Play or AI, written when Auto Play is switched on or off and when the human's seat passes to another civ. A reader can then tell how many turns a leader was played by a person. (First decided as "not marked". Changed the same day: the seed would otherwise count the human's slot of an Auto Play game as human-played, and that could not be corrected for games already archived.) |
| After the ending | Nothing more is recorded. (Stage 1 goes on recording in extended play; that changes.) The database then holds the game exactly as it ended. Recording also needs a game whose state is "running", so that a savegame of a game that ended before it had a database records nothing in extended play. |
| Which endings reach the archive | Every ending, `RETIRED` included, when it is recorded. The record says how the game ended. |
| A second ending after a reload | One record per game ID, and the first that reaches the archive stays. A later ending of the same game adds nothing. |
| A write that fails | A second chance only when a savegame of the ended game is loaded. No retry when the game is left or at later saves. |
| The seed | A summary, not whole records. Per-leader rows for every leader seen in the window, with AI-played and human-played participants apart (by who controlled them: `bHumanAtJoin`, the control rows and the Auto Play flag at the ending; Build B's plan says how they are read). Pair rows (leader A against leader B) for every pair observed in the window, so that a leader who joins a game late finds its history (first decided as "only between the leaders who start the new game", changed after the review from outside). Wars are counted separately for `DIRECT`, `HIRED` and the other causes, as declarer and as target; utilities as sums with their counts; wins, eliminations and conquests; the number of games per kind of ending. |
| The seed's window | The newest N archived games of the same mod ID and ruleset key. Every such game counts, whatever its ending and its settings. |
| XML, in `GlobalDefines_advc.xml` | `SQL_ARCHIVE_SEED_GAMES`, the N of the window: default 10, 0 for no seed, at most 1000, -1 for every archived game. `SQL_ARCHIVE_WRITE`: default 1; with 0 no folder is made and no file is written, and the seed still reads a file that exists. A missing entry means the default. |
| Real-world time | None in the savegame. The archive notes when a game reached it. |
| Old games in the file | Never deleted by the DLL. |
| Contact between civs | A row when two participants first meet: who, whom, the turn. A pair that met and stayed at peace can then be told from a pair that never met. A savegame of an older schema gets the contacts of its living civs when it is loaded, with the turns the game itself has kept (`CvTeam::getHasMetTurn`). A contact row that is written from existing state says so when the two are at war and the database has no row for that war (a scenario's wars, the wars of an upgraded savegame): such a pair did not "meet and stay at peace". |
| Total and base utility | Each side of a war gets both. They are equal in this DLL, where nothing reads the archive. A DLL with an aspect that reads it stores the value without that aspect as the base (`UWAI::warUtilityNow` hands out both). |
| A vassal as the target | The war's record names whom the two utilities are about: the leader of the target's master, or the target itself. Rows written by the DLL of #46 have no such record and are not reinterpreted. |
| Leader and personality | Each participant records its personality's XML key when it joins (`CvPlayer::getPersonalityType`), and a row with the turn at each later change. `szLeaderKey` stays the leader head. Each of these rows also holds the leader head of that moment (a leader can be changed in place), and a war's evaluation record names the row that was in effect for each side when the war was weighed, since a turn number cannot order a declaration and a change on the same turn. |
| Upgraded savegames | A row per upgrade: from which schema version, to which, on which turn. A reader can leave such a game out or count only what lies after the upgrade. |
| Series and season | Two text defines in `GlobalDefines_advc.xml`, `SQL_ARCHIVE_SERIES` and `SQL_ARCHIVE_SEASON`, stored with each game. Nothing reads them in stage 2. |
| A record hash | Each archived game carries a hash over its recorded facts; the series and season labels are left out, so they can be edited. A later reader skips a game whose hash does not match. This shows accidents and casual edits; it is not a lock, because the recipe is public. The type and range checks of every reader are what keep the game safe. |
| Delivery | Two builds. Build A is everything that writes: per-game schema version 3 (settings, names, personalities, contacts, the evaluation record, eliminations, scores, upgrade rows, the stop at the ending), the archive file with its record hash, the second chance on load. Build B, after A has run in a game and the file has been looked at in a database browser: the seed, with per-game schema version 4. |

Measured for a game like the one of the third run (18 participants, 32
wars), before these decisions: a per-leader summary adds about 3 KB to a
savegame for any N, and per-leader plus per-pair rows 9 to 10 KB. Whole
records would have added 33 to 60 KB at N = 10 and 280 to 520 KB at
N = 100, which is why the seed is a summary. A game takes 4 to 5 KB in the
archive file without its settings, names and scores.

### What the review of the first plan found

These apply to the decisions above as well.

1. **The autosave of the turn a game ends on is normally written before
   the ending.** The autosave is made in `CvPlayer::setTurnActive` when the
   turn of the human's player begins, also under AI Auto Play.
   `CvGame::doTurn` starts the first living player's turn and calls
   `testVictory` after that, so with the human's player first in line the
   autosave comes before the victory (third run: the autosave of turn 328
   precedes `game ended: VICTORY, turn 328`). Retire comes after that
   turn's autosave. The second chance therefore needs a later save: an
   autosave of extended play or of Auto Play running on, a save by hand, or
   BUG's "Create End Save" (off by default). It is otherwise once the
   human's civ is dead under Auto Play: `doTurn` then autosaves itself,
   after `testVictory`, and that autosave holds the ending.
2. **A second chance should look for the game before it takes the write
   lock.** Otherwise every load of a finished game waits for a file that
   another program holds, and reports a failure for a game that is in the
   archive already.
3. **Savegames of the DLL of #46 that were written in extended play hold
   rows from after the ending.** The copy leaves them out by turn number
   (wars by the turn they began, war ends by the turn they ended,
   participants by the turn they joined), which keeps the archive's foreign
   keys. Rows of the ending's own turn cannot be told apart: a victory is
   found at the start of a turn, before the other players move.
4. **The MSVC 7.1 build of SQLite has never run `ALTER TABLE`,** nor
   several other calls that stage 2 needs. The console check runs each of
   them first, as it did for the file code in #46.
5. **Reading an XML define without the assertion of `getDefineINT`** takes
   `GC.getDefinesVarSystem()->GetValue`, which needs
   `#include "FVariableSystem.h"` in `CvGame.cpp`. No host test would
   notice its absence, so a text assertion has to pin it.
6. **The archive can be edited by hand.** A read has to judge every cell
   by its type, switch views and triggers off, and tell "cannot open" from
   "no file yet". A bad file costs the game its seed, never its database.
7. **With only the newest 10 games, about one leader pair in seven has a
   war on record,** and about one in eleven if the direction counts (who
   declared on whom). AdvCiv's XML has 52 leaders to draw from, a game has
   18, and the 32 wars of the third run were between 21 of its 153 pairs,
   in 25 of the 306 directions. The -1 of `SQL_ARCHIVE_SEED_GAMES` is what
   makes pair rows worth having.
8. **A finished savegame that is loaded long afterwards arrives in the
   archive as its newest game,** since the window goes by the order of
   arrival.
9. **Not seen in a game:** a single-player savegame loaded through Hot
   Seat or Direct IP.
   [Single player only](#single-player-only-and-how-that-is-decided) says
   what the code expects: the game type is still that of a single-player
   load while the savegame is read. If that holds, an ended game is
   archived there too, without a message; that changes nothing in the
   game.

Checked against the code since, by explorers with a skeptic each: the test
for well-formed UTF-8 and a conversion from the game's wide strings that
the host tests can run; where each setting is valid when a game registers
itself, also after Regenerate Map (a scenario's AI difficulty and start
era depend on an order of calls in the EXE that only a game can show); the
hooks for eliminations (a death can be noticed a turn later than the loss
of the last city, with a savegame in between, so the loss is noted in the
database). Being reviewed before any code: contacts, personalities, the
evaluation record, the archive's tables and the record hash.

Smaller points settled with the plan:

- The civ's display name is the XML short description for every slot, as
  for the leader's name.
- The mod's folder name is stored as printable ASCII, with `?` for any
  other byte.
- The settings also say whether UWAI was in charge. AdvCiv switches
  Aggressive AI on whenever it is, so the option list alone does not tell,
  and without UWAI no war has a utility.
- An elimination stores the score the civ had when it died. The scores are
  the ones the game has stored, up to one update old.
- A civ that dies by the City Elimination option still owns cities; its
  cause is `OTHER`.
- `sqlite.log` gets no full path (it would hold the Windows profile name)
  and no name: fixed texts, numbers and keys only.
- No step uses `ALTER TABLE`. New facts go into new tables, so that "no
  row" means "not recorded".

### Raised by a review from outside on December 21, 2026 (decided)

Another assistant, in one of XANA's other chats, reviewed stage 1 for how
it fits two branches of this repository that are developed apart from it:
`CustomUWAIAspectTypes-ChatGPT` (the UWAI aspects `RememberedConflict` and
`MultiversalConflict`) and `SQLiteArchiveSeed-ChatGPT` (a specification of
December 18, 2026 for the seed, `docs/Loop-Archive-Round-2.md` on that
branch). Its statements about those branches were checked against them and
hold. Each concerns what the archive has to hold from its first game on,
since nothing can be added later to games that are already archived.
**XANA decided all of them the same day;** each point ends with its
decision, and the [table](#decisions-of-december-21-2026) has them too.

1. **Contact is not recorded.** That specification counts a pair that met
   and stayed at peace as a score of zero, and a pair that never met not at
   all. Two rows in `Participant` do not say that the two ever met.
   Recording the first contact of each pair would close that
   (`RememberedConflictGame::meet` does it on the other branch).
   *Decided: a row at the first contact of each pair.*
2. **The utilities are totals.** In this branch nothing reads the archive,
   so the total is the base value. A DLL that also has an aspect which
   reads the archive has to store the value without that aspect's
   contribution (`WarEvaluator::getBaseUtility` on the other branch), or
   history feeds on itself. *Decided: a total and a base value for each
   side, from Build A on.*
3. **Who was evaluated.** A declaration on a vassal is weighed against its
   master ([gap 5](#known-gaps-of-stage-1)), and the row names the vassal.
   A reader that joins the row with its participants gives the master's
   assessment to the vassal's leader. The row would have to say whom the
   evaluation was about; rows already recorded cannot be completed.
   *Decided: the record names whom the evaluation was about.*
4. **Writing the archive table by table can mix two lines of play:** an
   `INSERT OR IGNORE` per table lets a second ending add its wars to the
   first ending's record. The plan already avoids this: a game's rows are
   written only if its `Game` row went in, inside one write transaction,
   and nothing is recorded after the ending.

Reading that specification beside the decisions raised three more:

5. **Leader and personality are two identities.** `Participant.szLeaderKey`
   is the leader head (`CvPlayer::getLeaderType`). With Random
   Personalities, or a system of personality variants, the AI's behaviour
   belongs to `CvPlayer::getPersonalityType`. The specification asks for
   both at the time of recording. *Decided: the personality when a
   participant joins, and at each change.*
6. **Leaders who join late.** The specification freezes a sum and a count
   for every observed pair of personalities, so that a leader who arrives
   on turn 65 finds its history. Pair rows only between the leaders who
   start the game, as first decided, would give such a leader none.
   *Decided: every observed pair.*
7. **Histories that are incomplete.** A game upgraded from an older schema
   lacks what that schema did not record (the wars before an upgrade from
   version 1, for one), and nothing in its record says so. *Decided: a
   row per upgrade.*

Open for the plan of Build B: whether the seed's rows are keyed by leader,
by personality or by both; whether they carry that specification's vote
(one per past game and direction) beside the war counts; and what a pair
that met and stayed at peace contributes.

### A second review from outside, of the plan (December 21, 2026)

The same assistant then reviewed the plan for Build A against the branch at
`f75c674`. Its claims were checked in the source and hold; XANA accepted
them. The plan was changed before any of this code was written.

1. **The Auto Play flag would have been read too late.**
   `CvGame::setWinner` reports the victory event before it calls
   `setGameState`, and the Auto Play script's `onVictory` calls
   `setAIAutoPlay(0)`, which clears `CvPlayer::isHumanDisabled`. In every
   Auto Play victory the flag is already off when the ending is recorded.
   *The flag is noted in `setWinner` before the event and used for that
   ending only. And each change of control gets a row (XANA's choice), so
   that a game played by hand and finished on Auto Play can be told from
   an AI game.*
2. **A slot that a colony takes over.** `CvPlayer::initOtherData` sets the
   new player alive and picks its personality before
   `CvGame::recordParticipant` gives it a row, and the slot still finds
   the dead former holder then. *The hooks for personality and control
   write only for a slot whose newest participant is the player's own civ;
   a newcomer's rows are written when it has its participant. The rows of
   the ending are written per participant, and a superseded participant
   gets no live values.*
3. **The personality in effect at a decision.** *The evaluation record
   names the personality row of each evaluated side, looked up when the
   evaluation runs; the personality row also holds the leader head.*
4. **An inherited war is not peace.** *A contact row written from existing
   state is flagged when the two are at war without a war row. A savegame
   that arrives as schema version 2 may have been upgraded from version 1
   by the DLL of #46 without a trace, so a game with an upgrade row has an
   uncertain history before that row's turn.*
5. **Victory can come before a delayed death.** `CvGame::update` runs
   `doTurn`, with its test for victory, before `testAlive`, and the
   conquest test counts cities, not who is alive. If the Auto Play host is
   the last rival, the game ends before its death is processed. *Such a
   civ gets its elimination row with the ending, marked as not confirmed,
   with the cause and the taker from the note of its last city. Whether
   the EXE really orders it so is a check item for the game.*
6. **Identify the file before calling a game a duplicate.** *Only a file
   of 0 bytes is new. The quick look of a second chance answers "archived
   before" only for a file with our application ID, version and tables,
   and both are checked again under the write lock. Before the commit the
   copied rows are counted against the source, and a game born under
   schema version 3 must have its settings, names and end rows, or nothing
   is written.*
7. **The write switch and a crashed write.** *`SQL_ARCHIVE_WRITE` is
   checked before any path is looked up, at the ending and at the retry on
   load. A first write that dies leaves a zeroed header beside a valid
   journal: SQLite is given the chance to recover before the header is
   judged, and a non-empty file with a zeroed header is never treated as
   new.*

Also taken over: a participant whose leader or civ key a command refuses
still makes the game give up its database (no cut key, no invented one);
and the test cases it lists, among them turn 287 of the third run as a
fixture of schema version 3. Its notes for Build B (one read snapshot,
64-bit sums that are checked, the 16 MiB ceiling for the whole image, the
command counter after a failed seed, no peaceful zero from an uncertain
history) go into that plan.

### The archive file's path (Build A, step A2)

<!-- XANA: 12-21-2026 The archive file (Claude) -->
In the code since December 21, 2026, and called by nothing yet:
`CvDatabaseManager::getLocationForFile(CvString& szFailure, bool bMakeFolder)`
returns `<Documents>\My Games\CvGameArchive\CvGameArchive.sqlite` as UTF-8.
Until then the function built `My Games\<the mod's folder>\CvGameDatabase.sqlite`,
with `-MP_<game name>` in a multiplayer game, and a failure gave an empty
string and no reason. It no longer asks for the mod's name or for the game.

- **Documents** is the folder that Windows names for `CSIDL_PERSONAL`
  (`SHGetFolderPathW`, as before), wherever it has been moved to.
- **Two folders, and only on request.** With `bMakeFolder` the function
  asks `CreateDirectoryW` for `My Games` and then for `CvGameArchive` in it;
  a folder that exists already is no failure. Nothing above Documents is
  asked for. (The code before asked for every folder from the drive down:
  for `\\server` when Documents is on a network share, and for `D:\` when
  it is the root of a drive. Windows is expected to refuse both.) Without
  `bMakeFolder` there is no such call, and the path comes back whether or
  not its folders exist.
- **Checked before a folder is made:** the path with the 8 characters of
  SQLite's `-journal` behind it stays below `MAX_PATH` (260), counted in
  UTF-16 units, so the Documents folder may have 207; and the path converts
  to UTF-8. Otherwise nothing is made.
- **A failure has a reason.** The path is then empty, and `szFailure` says
  which step failed and what Windows answered. The reason is short
  printable ASCII without any part of the path: the path holds the name of
  the Windows profile and must not reach a log. After a success it is
  empty.

| `szFailure` | The step | The number |
|---|---|---|
| `shell32, error N` | `LoadLibraryA`, or `GetProcAddress` for `SHGetFolderPathW` | `GetLastError`: 126 no such library, 127 no such function |
| `Documents, error 0xHHHHHHHH` | `SHGetFolderPathW` | Its `HRESULT`: `0x80004005` if there is no Documents folder; `0x00000000` if it succeeded with an empty path |
| `path too long, N characters` | The length test | The file's path in UTF-16 units, 252 or more |
| `UTF-8, error N` | `WideCharToMultiByte` | `GetLastError` |
| `kernel32, error N` | `LoadLibraryA`, or `GetProcAddress` for `CreateDirectoryW` | As for `shell32` |
| `folder 1, error N` | `CreateDirectoryW` for `My Games` | `GetLastError`: 5 access denied, 3 Documents is not there |
| `folder 2, error N` | `CreateDirectoryW` for `CvGameArchive` | `GetLastError`: 5; 3 is expected if `My Games` is a file |

The meaning of each number is taken from the documentation of Windows, not
from a run.

`tests/test_sqlite_windows_path.py` compiles the function as C++03 with the
host compiler's warnings as errors and runs it against imitations of the
Windows calls, which set
error codes, fill the caller's buffer also when `SHGetFolderPathW` fails,
and record every `CreateDirectoryW` call. Its cases: an ordinary Documents
folder; characters of 2, 3 and 4 bytes in UTF-8 (the last as a surrogate
pair), byte for byte in what is returned; a network share and a drive
root, each with exactly the two calls; both folders there already; no call
without `bMakeFolder`, kernel32 not even loaded; the length limit one
below, at and one above, in units and not in bytes or characters; every
row of the table with its text and the number of calls before it; a reason
gone after the next success; an answer above 0 (`S_FALSE`) with a path,
taken as a success; a Documents folder of 259 units, the longest that the
buffer of `MAX_PATH` holds. The run is built with AddressSanitizer and
UBSan, and where the compiler can (GCC 12 and later) a local variable that
has not been set holds bytes of `0xFE`, so that reading one shows.

60 deliberate breakages of the function, each in a copy, each made the test
fail. The review of the step made 35 more. Four got through and are caught
since: the step's text not emptied at the start, the buffer for Documents
shorter than `MAX_PATH` (in two sizes), and only `S_OK` taken as a success.
Three still pass, because a caller cannot see them: that buffer not emptied
before the call, the reason cleared at the end instead of at the start, and
an assignment inside a condition, which is for MSVC's `/W4` to report.

Known and accepted:

1. **A file named `CvGameArchive`** where the folder should be: Windows
   answers "exists already" as for a folder, the path is returned, and
   opening the file is what fails.
2. **`UTF-8, error N`:** if the conversion ever failed without Windows
   setting an error, N would be left over from an earlier call.
3. **A Documents path that is not well-formed UTF-16** (half of a surrogate
   pair): Windows is expected to convert it with a replacement character,
   so that SQLite would look for another folder and fail to open the file.
   Not examined.
4. **Documents on a server that does not answer** is expected to hold up
   the calling thread for as long as Windows waits for the network.
5. **Not compiled by MSVC 7.1 and never run on Windows.** The next
   Buildkite build is its first compiler; its first run is the first
   ending of a game once the archive's write calls it.
<!-- XANA: 12-21-2026 The archive file (Claude) -->

### The archive file (Build A, step A12)

<!-- XANA: 12-21-2026 The archive file (Claude) -->
In the code since December 21, 2026, and called when a game has recorded
its ending
([step A13](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13)):
`CvDatabaseManager::archiveGame(szEvent, bSecondChance, iBusyMilliseconds = 2000)`
copies a game that has its ending into the archive file. The file's tables
and every statement of the copy are in
[`CvArchiveDatabaseSchema.h`](../CvGameCoreDLL/CvArchiveDatabaseSchema.h),
a list of versioned steps like the game's own; the code is in
`CvDatabaseManager.cpp`, above the Windows-specific part, so that the host
tests compile it.

| Mark of the file | Value |
|---|---|
| `application_id` | 1131824961, the bytes `CvGA` (`SQL_ARCHIVE_APPLICATION_ID`) |
| `user_version` | 1 (`SQL_ARCHIVE_SCHEMA_VERSION`), the version of the last step |
| Page size, text, journal | SQLite's own 4096 bytes, UTF-8, a rollback journal that is gone after each write |

#### Tables of archive version 1

Ten tables. `Game` is an ordinary table with a row number, `iArchiveID`,
which is the order of arrival. The nine others are `WITHOUT ROWID` with a
key that begins with `iArchiveID`, so the rows of one game lie together;
every reference to a participant or a personality row is a foreign key of
two columns inside the game. None is `STRICT`, none has a `CHECK`, a
trigger or a view. A program needs SQLite 3.8.2 (2013) or later to open the
file.

| Table | Key after `iArchiveID` | Other columns | From the savegame's |
|---|---|---|---|
| `Game` | (the row number itself) | `szGameID` (unique), `szRulesetKey`, `iStartTurn`; `iEndTurn`, `szEndKey`, `szVictoryKey`, `iWinnerParticipantID`, `bExtended`, `iSessions`; `iModID`, `szModName`, `szSeries`, `szSeason`, the eight type keys of the settings, `iStartYear`, `szMapScriptName`, `iMapWidth`, `iMapHeight`, `iMaxTurns`, `bScenario`, `bUWAI`, `iMajorCivsAtStart`; `iGameSchemaVersion`, `szArchivedUTC`, `szRecordHash`, `iRecordHashVersion` | `Game`, `GameEnd`, `GameSettings` (NULL without a settings row) |
| `GameOption`, `GameVictory` | `iOptionID`, `iVictoryID` | `szOptionKey`, `szVictoryKey` | the same |
| `SchemaUpgrade` | `iToVersion` | `iFromVersion`, `iTurn` | the same |
| `Participant` | `iParticipantID` | `iPlayerID`, `szLeaderKey`, `szCivKey`, `bHumanAtJoin`, `iParentParticipantID`, `iGeneration`, `iTurnJoined`; `szLeaderName`, `szCivName`; `iScore`, `bAlive`, `iTeamLeaderParticipantID`, `bAutoPlay` | `Participant`, `ParticipantName`, `ParticipantEnd` (NULL without such a row) |
| `ParticipantPersonality` | `iPersonalityID` | `iParticipantID`, `iTurn`, `iWarsBefore`, `szLeaderKey`, `szPersonalityKey` | the same |
| `ParticipantControl` | `iControlID` | `iParticipantID`, `iTurn`, `iWarsBefore`, `szControlKey` | the same |
| `Contact` | `iParticipantID`, `iOtherParticipantID` | `iTurn`, `bInheritedWar` | the same |
| `War` | `iWarID` | `iStartTurn`, `iDeclarerParticipantID`, `iTargetParticipantID`, `szCauseKey`, `szWarPlanKey`, `iSponsorParticipantID`, `iDeclarerUtility`, `iTargetUtility`; `iAgainstParticipantID`, `iDeclarerBaseUtility`, `iTargetBaseUtility`, `iDeclarerPersonalityID`, `iAgainstPersonalityID`; `iEndTurn`, `szEndKey`, `iLoserParticipantID` | `War` without its two team numbers, `WarEvaluation` (NULL for a war without one) |
| `Elimination` | `iEliminationID` | `iTurn`, `iParticipantID`, `szCauseKey`, `iTakerParticipantID`, `iScore`, `bConfirmed` | the same |

Not in the file: the savegame's working table `LastCityLoss`, the two team
numbers of a war, and the `iSingleton` keys. `iGameSchemaVersion` is the
schema version of the game's database when it was copied, which is this
DLL's (3); whether the game began under an older one is what `SchemaUpgrade`
says. `szArchivedUTC` is the moment of the write by this machine's clock
(`2026-12-21 17:05:09`). IDs inside a game are the savegame's: `iWarsBefore`
and the two personality columns of a war mean what they mean there.

**Compatibility between archive versions** (decided before the first file
exists): a later version may only add tables, or columns that allow `NULL`
or have a default. It never changes or removes what version 1 has and never
rewrites an archived game. In return this DLL writes into a file of any
later version: it takes a file for an archive if the `application_id` is the
archive's, the `user_version` is 1 or higher, and every table of version 1
is there and begins with the columns of version 1 (name, type, `NOT NULL`
and key, in their order, by `PRAGMA table_info` against the tables that the
steps make). It never lowers the `user_version`. What else the file holds
does not count; a database browser's `ANALYZE` leaves a table
`sqlite_stat1`, for one.

#### What a write does, in this order

1. **Before any file.** The game has a database, the call is on the thread
   that opened it, and the game's connection is not inside a transaction.
   Then the path, with its two folders made if they are missing
   ([step A2](#the-archive-files-path-build-a-step-a2)).
2. **A second connection** opens the file (read-write, create) with the busy
   timeout. It lives for this call and is closed on every way out; closing
   rolls back whatever is open.
3. **`PRAGMA temp_store = MEMORY`** first of all, read back.
4. **The file's first bytes**, through the connection's own file handle,
   before SQLite reads the file as a database. A file of 0 bytes is a new
   archive. Any other has to begin with SQLite's 16 bytes, say "rollback
   journal" (bytes 18 and 19) and UTF-8 or no encoding yet (bytes 56 to
   59), or the file is left alone. One exception: if the first bytes are
   not a database's and a journal lies beside the file, SQLite gets one read
   first, because a write that died half-way leaves exactly that and SQLite
   repairs it; the file is then judged by what it says afterwards.
5. **Foreign keys on** (read back), **triggers and views off.**
6. **The game's image is attached** as schema `game`: `ATTACH` of a memory
   database, which is SQLite's first read of the file (a lock or a damaged
   first page shows here), then `sqlite3_serialize` on the game's connection
   (its only call there: a copy of the buffer) and `sqlite3_deserialize`
   with `FREEONCLOSE`. SQLite owns the copy from that call on, also if the
   call fails; nothing in this code releases it.
7. **A second chance looks first, without a lock:** if the file is an
   archive and has the game, that is the answer (`archived before`), and
   nothing waits for another program. Any other result leaves the decision
   to the next steps.
8. A file that the system only lets this user read stops here (`read-only`).
9. **`BEGIN IMMEDIATE`**, the write lock. From here on nobody else changes
   the file.
10. **Whose file is it?** Asked again under the lock. 0 bytes: a new archive;
    the steps run and the two marks are set, in this same transaction. Any
    other file has to be an archive by the rule above, or it is left alone
    (`not ours`). A database without tables is not a new archive, nor is a
    file whose first bytes are zero.
11. **The game's own row first** (`Game`), under the number above the
    highest that any table of the file holds. It is the gate: if the game ID
    is in the file already, nothing is written (`archived before`); if the
    statement did not write exactly one row, the game has no ending and
    nothing else runs (`no ending`).
12. **The other rows, in the order of the foreign keys:** options,
    victories, upgrades, participants, the winner (an `UPDATE`, now that its
    participant is there), personalities, control, contacts, wars,
    eliminations. A savegame of the DLL of #46 that was played on holds rows
    from after its ending; they are left out by turn: participants that
    joined later, wars that began later, the end of a war that ended later,
    later eliminations, contacts, personalities and changes of control.
    Upgrade rows are not filtered. Rows of the ending's own turn cannot be
    told apart and stay.
13. **Counted before the commit:** each table of the file has as many rows
    of the game as the image has under the same condition. And a game
    without an upgrade row has its settings, and a name and an end row for
    every participant: this DLL recorded it from its start, so anything
    missing means that the recording went wrong, and the `LEFT JOIN`s of
    the copy would hide it. Otherwise nothing is written (`incomplete`).
14. **The record hash** is computed from the file's own rows and stored in
    the game's row. Then `COMMIT`.

The game is never changed: its image, its command counter and its digest
are the same before and after, whatever the call answers.

#### The one event of a call

`<szEvent>; archived`, `<szEvent>; archived before` or
`<szEvent>; NOT archived: <reason>`, with SQLite's result code where SQLite
was the cause, and with the size and hash of the game's image like any state
line. The screen keeps 60 characters of an event; the longest ending has 32
(`game ended: RISE_FALL, turn 1500`), `; NOT archived: ` has 16, and no
reason has more than 12. The line in `sqlite.log` adds in parentheses what
the screen has no room for (`logEvent` takes the screen's text apart from
the log's for this):

```text
game ended: VICTORY, turn 210; archived (game 3 of the file, record hash 5f78c56d9412a3f8): thread 3376 (...), SQLite error 0
loaded an ended game; archived before (game 3 of the file): thread 3376 (...), SQLite error 0
game ended: VICTORY, turn 210; NOT archived: file busy (BEGIN IMMEDIATE): thread 3376 (...), SQLite error 5
game ended: RETIRED, turn 87; NOT archived: no path (folder 2, error 5): thread 3376 (...), SQLite error 0
```

Archived is news. Not archived is a problem. `archived before` is news at
an ending and for the log only at a second chance, where it is the ordinary
case.

#### Every "NOT archived" reason, and what to do about it

The game goes on in every case, and its records stay in its savegames.
"Later" means: at a second chance, when a savegame of the ended game is
loaded
([step A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14)).

| Reason | In parentheses in the log | When | SQLite's code | What to do |
|---|---|---|---|---|
| `no database` | | The game has none (given up earlier, or not single player) | | Nothing: there is no record |
| `wrong thread` | | Not the thread that opened the game's database | | Report it: no caller does this |
| `transaction` | | The game's connection is inside a transaction | | Report it: no caller does this |
| `no path` | what Windows said, as in [step A2](#the-archive-files-path-build-a-step-a2) | The path or its folders could not be had | | See the table there (`folder 2, error 5`: no right to make the folder) |
| `open failed` | | SQLite could not open or create the file | 14 | Is `CvGameArchive.sqlite` a folder, or is its folder gone? |
| `settings` | `temp_store`, `foreign_keys` or `triggers and views` | The connection could not be set up | as SQLite says | Report it |
| `not a file` | `the file's first bytes` | The connection has no file behind it | | Report it (the host tests' `:memory:`) |
| `unreadable` | the step: `the file's first bytes`, `the file's size`, `ATTACH`, `the file's marks and tables`, `the look for the game`, `the highest number in the file`, `check N` | The file layer or SQLite failed while reading | 11 damaged, 10 the disk, 7 no memory | 11: the file is damaged; move it away, a new one is made at the next ending |
| `file busy` | the step: `ATTACH`, `the recovery of a journal`, `BEGIN IMMEDIATE`, `COMMIT` | Another program held the file for longer than the wait | 5 | Close the other program (a database browser with an unsaved change holds the write lock; one that is reading keeps the commit out); later |
| `not SQLite` | `the file's first bytes` | The file is not empty and does not begin as a database does | | It is not the archive; move it away |
| `WAL mode` | `the file's first bytes` | Somebody has switched the file to write-ahead logging | | `PRAGMA journal_mode = DELETE;` in a database browser, or move the file away |
| `UTF-16` | `the file's first bytes` | The database is not UTF-8 | | It is not an archive of this DLL; move it away |
| `no image` | `sqlite3_serialize` or `sqlite3_deserialize` | No memory for the copy of the game's image | 7 | Later |
| `read-only` | | The system lets this user only read the file | | Change the file's rights (a second chance still finds a game that is in it) |
| `no lock` | `BEGIN IMMEDIATE` | The write transaction did not begin, and not because of another program | as SQLite says | Report it |
| `not created` | `the archive's tables` | A new file could not get its tables | as SQLite says (13 disk full) | Free space; later |
| `not ours` | `application_id`, `user_version` or `table <name>` | A database that is no archive by the rule above | | Look at the file; move it away if the archive is to live there |
| `no number` | `the highest number in the file` | A hand has put something that is no number, or 2147483647, into an `iArchiveID` | | Repair the column; no game can be added until then |
| `no ending` | | The game's image has no row in `GameEnd` | | Nothing: no caller archives such a game |
| `write failed` | the step: `the game's row`, `the game's other rows`, `the record hash's place in the game's row`, `COMMIT` | The file's tables or the disk refused a row | 787 a row names a participant that is not copied, 275 or 1299 a rule that somebody added to a table, 13 disk full, 10 the disk | 13: free space, later. 787: a game whose turn number went back; it cannot be archived |
| `incomplete` | `check N`: 0 to 8 are the row counts of `GameOption`, `GameVictory`, `SchemaUpgrade`, `Participant`, `ParticipantPersonality`, `ParticipantControl`, `Contact`, `War`, `Elimination`; 9 is the rule about settings, names and end rows | The file did not get every row, or a game of this DLL lacks what it always records | | Report it with the savegame: the recording went wrong, or a table of the file drops rows |
| `no hash` | why: `a text that is too long`, `too many rows`, `a cell that is neither an integer nor a text` | A row of the game is beyond what a record holds | | Only a savegame that a hand has changed gets here |

A game that is refused for what its own rows are (`incomplete`, `no hash`,
787) is refused at every attempt.

#### The record hash

Each game's row carries `szRecordHash`, 16 hexadecimal digits, and
`iRecordHashVersion`, 1. A reader computes the hash anew from the game's
rows and leaves the game out if it differs
(`CvDatabaseManager::isRecordIntact`, on any connection whose `main` is an
archive; `computeRecordHash` for the hash alone). The recipe of version 1,
complete:

- **The function** is 64-bit FNV-1a (offset basis `cbf29ce484222325`, prime
  `100000001b3`) over a stream of bytes. The DLL computes it in two halves
  with unsigned 32-bit arithmetic only.
- **The stream** begins with the letter `V` and the hash version as four
  bytes, the most significant first.
- **Then each of the ten tables**, in the order of the table above (`Game`,
  `GameOption`, `GameVictory`, `SchemaUpgrade`, `Participant`,
  `ParticipantPersonality`, `ParticipantControl`, `Contact`, `War`,
  `Elimination`): the letter `T` and one byte with the table's place, 0 to
  9, also if the game has no row there.
- **Then each row of the game in that table**, in the order of its key: the
  letter `R`, then the row's cells.
- **The cells** are all columns of the table in the table's own order,
  without `iArchiveID`, and in `Game` also without `szArchivedUTC`,
  `szSeries`, `szSeason`, `szRecordHash` and `iRecordHashVersion`. The two
  labels can therefore be edited, and a game keeps its hash when its number
  in a file changes.
- **A cell** is `N` and four zero bytes for `NULL`; `I`, the number 8 as
  four bytes, and the integer as 8 bytes in two's complement, the most
  significant first; `S`, the number of bytes as four bytes, and the text's
  bytes as the file has them (UTF-8).
- **No hash at all**, and the check fails with the reason: a floating point
  number or a blob in a covered cell, a text of more than 255 bytes, more
  than 100,000 rows of the game in one table, no row in `Game`, a hash
  version other than 1.

Because every cell carries its kind and its length, and every row and table
its mark, two different records never give the same stream. The hash shows
accidents and casual edits. It is not a lock: whoever changes a row can
compute the new hash with this recipe, so a reader still judges every cell
by its type and range. A later DLL that archives more defines a second list
under version 2 and keeps this one, and every game is checked by the list
that its own row names. The test spells out the hashes of two fixed games
(`c923c2e4fca59342`, a stream of 243 bytes, and `1562c61b86b76980`, 2,194
bytes) and computes them three times: with the DLL's routine, with the
test's own 64-bit arithmetic, and in Python with its own SQLite and whole
numbers, from this description.

#### Sizes and times (host, SQLite 3.55.0)

| | Bytes |
|---|---|
| A new file with one game (4 participants, or 18) | 57,344: one page for each of the ten tables, one for the index of game IDs, one for SQLite's own list, and the rows |
| With 2 games of 18 civs (153 contacts, 32 wars, 55 personality rows, 12 eliminations each) | 57,344 |
| With 10 such games | 126,976 |
| With 100 such games | 839,680: about 7.9 KB a game |
| The image of such a game in the savegame, for comparison | 36,864 (28,672 when registered) |

One write took 8 to 10 ms on the host with its file on a local disk, and
100 record hashes were checked in 0.1 s. A write makes about 3,600
allocations inside SQLite for a file that exists (5,300 at a second chance
that does not find the game: the file is identified twice) and about 3,100
for a new one.

#### Tests

[`tests/test_sqlite_archive.py`](../tests/test_sqlite_archive.py) builds
the manager with the functions of `CvGame.cpp` that record a game, as the
savegame test does, and works on real files in its temporary folder: a new
file, a second game, the same game again (not a byte changes), a file of 0
bytes, the same game in two files, a second chance, the first record of a
game stays, the rows that a game writes on the turn of its ending; what the
file holds of a game, column by column, spelled out
and against the test's own reading of the game's tables; every reason of
the table above that a file can cause, each with the file byte for byte as
it was (text, short and zeroed files, WAL, UTF-16, other programs'
databases, a table `Game` with the game's ID that is no archive's, tables
that differ from the archive's in one place, every page of a file damaged
in turn, numbers, a row left behind in each of the ten tables in turn, no
ending, incomplete games, a long text, a foreign-key
conflict that takes the game's row back, rows that a hand-made table
drops); a trigger and a view that do not run, `ANALYZE`, a file of a later
archive version; savegames of schema versions 1 and 2 and rows of every kind
from after an ending; no statement needing temporary storage. **Another
process** holds the write lock, an exclusive lock or a read transaction;
two processes write at once, 40 times (two games into a file that one of
them makes, the same game twice); a writer is killed at the moment before
its write counts, on a new file and on a file with a game, and the next
write recovers; while another process holds such a torn file, the reason is
`file busy` (`the recovery of a journal`) and nothing is touched. In a
process of its own, one call after another runs with a
different allocation of SQLite failing (each of the first 300, then every
second one; about 4,500 calls, and once every single one): no crash, nothing released twice or kept,
SQLite error 7 with the file as it was, or the game archived all the same;
no failure is told as a finding about the file or the game (`incomplete`,
`not ours`, `no number`). The same for a file that has the archive's marks
and the game's ID and is not an archive (about 1,700 calls, and 2,300 more
with every small allocation counted, SQLite's own store of small blocks
switched off): it is never taken for the archive.
The record hash: the two fixed games, every covered cell of every table of
two games changed (1,524 changes of a value, 365 swaps, rows deleted and
added, all noticed and no other game touched), each of the 16 digits of a
stored hash, `NULL` beside 0 beside an
empty text, the bounds. The test also runs with AddressSanitizer and UBSan.

99 deliberate breakages of the header and of the block, each in a copy of
the sources, with the driver's rules for the text switched off: 98 made the
compiled test fail by itself (every turn condition, the gate on the game's
row, each test of the first bytes, the look without a lock, the image
released twice or never, a connection left open, each part of the
identification, the counts, each mark and length of the hash's stream).
The one that passed was a branch that only spared a second wait in a rare
race; the branch is gone. The driver's rules for the text hold what no run
can show: every table named with its schema, the order of the write's
steps, that nothing in the block releases memory, no reason longer than 12
characters, and the frozen texts.

A second round, by a verifier: 104 other single changes to the header, the
block, `CvGame::archiveRecord`, `CvGame::archiveIfEnded` and the console
check. Nine passed every test as it was then. Seven have a test now (they
are in the list above): a recovery that meets a lock reported as
`not SQLite`; a failed read reported as `no number` or as `incomplete`; a
stored hash compared by half its digits; and three ways in which a file was
taken for the archive when memory ran out while it was being identified.
One, views left on, is held by a rule for the text: no run can show it,
because a view cannot stand in for a table of the archive (the
identification compares `NOT NULL` and the key, which the columns of a view
lack). One is left: SQLite's "busy" told by its plain code 5 alone, which
changes nothing for a file with a rollback journal (the longer codes come
with write-ahead logging). The rules for the text also hold what the
compiled test does not show: `temp_store` and the read-back of the foreign
keys, the image attached to a database in memory, the default wait of 2
seconds, the read for a journal only where one lies, and that every
function of SQLite which the block calls is one that the console check
makes in the MSVC build, or that older code of the DLL makes. (For that
rule `sqlite3_close_v2` went. It was called where `sqlite3_close` fails,
which only a statement that was not finalized can cause, and it lets go of
nothing then either.)

`BuildSQLite/check-file.h` runs, as thirteen more checked lines (ten of
this step, three of a follow-up), what this code
asks of SQLite for the first time on the Windows compiler
([above](#the-console-check-opens-a-file)).

Known and accepted:

1. **Not compiled by MSVC 7.1 and never run on Windows.** What Windows'
   file layer does in `Documents`, beside
   a virus scanner or a synchronizing program, is not known; a sharing
   violation is expected to show as `open failed` or `write failed`.
2. **The game's thread waits** for as long as another program holds the
   file, up to the 2 seconds of the busy timeout, at one step; the call
   stops at the first step that fails. (The look of a second chance is no
   such step: if it meets a lock, the write lock is waited for after it.
   See [step A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14).)
3. **A game whose turn number went back** (Python can set it) can hold a
   row with a turn above the ending's that an earlier row needs. The copy
   then fails with 787 at every attempt.
4. **SQLite's own repair is SQLite's.** A file that is not an archive, with
   a journal of its name beside it, gets the one read of step 4 like any
   other; SQLite then deletes a journal that is none and rolls back one
   that is. Every program that opens such a file with SQLite does the same.
5. **A failed first write leaves a file of 0 bytes,** which the next write
   takes for a new archive.
6. **What tells an archive's table is its columns,** not its other rules. A
   table that a hand has rebuilt with a rule that drops or refuses rows
   passes the identification; the counts of step 13 and the file's own
   refusals keep such a game out.
7. **`read-only` comes after the look** of a second chance: a game that is
   in a file which may only be read is reported as `archived before`.
8. **No memory** shows as the reason of the step it hit, with SQLite
   error 7.
9. **The writer sets no limit on the length of a cell;** it reads only its
   own rows from the file's tables. A reader of files that others can edit
   (Build B) should lower `SQLITE_LIMIT_LENGTH` on its connection: the hash
   routine refuses a text beyond 255 bytes, but only after SQLite has loaded
   it.
10. **On the host a file of one byte counts as empty** (the Unix file layer
    of SQLite reports it so); Windows' layer has no such rule.
11. **The steps and hash list 1 are frozen in the test** by a hash of their
    text. Until a DLL with them has been released they can still be
    changed, with the two hashes; afterwards only by a new version.
<!-- XANA: 12-21-2026 The archive file (Claude) -->

### The game is archived when its ending is recorded (Build A, step A13)

<!-- XANA: 12-21-2026 The game is archived when its ending is recorded (Claude) -->
Since December 21, 2026 a single-player game writes its record into the
archive file at the moment it records its ending. `CvGame::setGameState`
has the standings and the ending written the first time the game leaves its
running state (steps A10 and A11); `CvGame::recordEnding` now ends like
this:

| # | What | Where it shows |
|---|---|---|
| 1 | The row of table `GameEnd` is written. If it cannot be, the game gives up its database as before, and nothing below happens. | |
| 2 | `game ended: VICTORY, turn 210` | `sqlite.log` and the debugger only. Until this step it was the news on screen; the line of 4 begins with it. |
| 3 | `CvGame::archiveRecord` asks `SQL_ARCHIVE_WRITE` (`GlobalDefines_advc.xml`). Only 0 means "no archive"; 1, a missing entry and any other number mean "write". It is asked here and nowhere else, before anything looks for a path. | |
| 3a | With 0: `game ended: VICTORY, turn 210; not archived: SQL_ARCHIVE_WRITE is 0` | `sqlite.log` and the debugger only. Nobody asks for the path: no folder is made, no file is made, and a file that is there is not opened. |
| 4 | Otherwise `CvDatabaseManager::archiveGame("game ended: VICTORY, turn 210", false)`, with its [one event](#the-one-event-of-a-call) | On screen, in `sqlite.log`, for the debugger |

What the event of 4 says:

| Event | On screen | Meaning |
|---|---|---|
| `game ended: VICTORY, turn 210; archived` | news | The file has the game now. The log's line adds the game's number in the file and its record hash. |
| `game ended: RETIRED, turn 215; archived before` | news | The file has a record of this game from an earlier ending: a savegame from before that ending was loaded, and the game has ended again. The file keeps its first record, byte for byte; the game's own database, and so its savegames, have the new ending. |
| `game ended: VICTORY, turn 210; NOT archived: <reason>` | a problem (a major event, in the warning colour) | Nothing of the game is in the file. The reasons and what to do about each are in [the table of step A12](#every-not-archived-reason-and-what-to-do-about-it). The game keeps its database and its ending; a savegame written from then on holds the whole record. |

Both lines of an ending give the size and the hash of the game's image, and
they are the same in both: the archive writes nothing on the game's
connection, and it is no command of the game (the command counter and the
digest stay).

The write happens on the game's thread, inside `setGameState`, before the
`GameEnd` event reaches Python. On the host it took 6 to 10 ms. If another
program holds the file, the game waits for up to 2 seconds at a step and
then reports `file busy`.

Nothing is archived, and nobody asks for the path, where nothing is
recorded: a game without a database, a game that is not registered yet or
not finally initialized, and every later change of the game's state (a
second "victory" in extended play, retiring from it), because the first
ending is the ending.

#### What the file gets for each kind of ending

The row of table `Game` carries the row of `GameEnd` unchanged:

| `szEndKey` | When | `szVictoryKey`, `iWinnerParticipantID` |
|---|---|---|
| `VICTORY` | A victory, whatever else is true | The victory's key; the leader of the winning team if it has a participant row, otherwise `NULL` |
| `RETIRED` | The human player retired (also "End game" of Rise & Fall) | `NULL` |
| `DEFEAT` | The game is over and no human is left | `NULL` |
| `TIME` | The turn limit without a winner | `NULL` |
| `RISE_FALL` | A Rise & Fall game that ends otherwise | `NULL` |
| `OTHER` | A caller that the DLL does not know | `NULL` |

`bExtended` is 1 where the game went on in extended play instead of being
over (AI Auto Play after a victory or at the turn limit), and `iSessions`
is the game's count of sessions. With it come the game's settings, its options and victories, every
participant with its two names and with what it had at the end, its
personalities, who played it, the contacts, the wars (one that was running
stays without an end) and the deaths, including one that the game had not
confirmed when it ended.

#### Sizes (host, SQLite 3.55.0)

| | Bytes |
|---|---|
| The archive file after the savegame test's game of 18 civs has ended (153 contacts, 32 wars with an evaluation, 55 personality rows, 12 eliminations) | 57,344 |
| That game's image in the savegame | 36,864 |
| The archive file after a game of 4 without a war | 57,344 (a new file has that size whatever its one game holds; see [step A12](#sizes-and-times-host-sqlite-3550)) |

#### Tests

[`tests/test_sqlite_savegame.py`](../tests/test_sqlite_savegame.py) compiles
`CvGame::recordEnding` and `CvGame::archiveRecord` as `CvGame.cpp` has them,
with the manager, and lets its games write a real file in the test's
folder. All games of the test have one game ID (its clock stands still), so
the file is removed before each game.

- **Every kind of ending** (20 combinations of what `setGameState` knows):
  two lines in the log with the same image, the news on screen, one request
  for the path with its folders, and the file's rows against the game's own
  tables, table by table (the game's row with ending and settings, options,
  victories, upgrades, participants with names and standings, personalities,
  control, contacts, wars with their evaluations, eliminations), the file's
  marks, its integrity and foreign keys, and the stored record hash against
  `CvDatabaseManager::isRecordIntact`.
- **The games of the standings test**, each one that the DLL can produce: a
  victory during AI Auto Play, the turn limit, a defeat with a dead human, a
  civ brought back to life, a team of two that wins, a colony that has taken
  over a slot and wins (with and without a savegame in between), a death
  that the game has not got round to, the game of 18 civs. The file takes
  every one of them.
- **The same game again:** a savegame from before the ending is loaded and
  the game is retired five turns later: `archived before` as news, the file
  byte for byte as it was.
- **The switch:** with 0 the one log line, nothing on screen, no request for
  the path, no file made, and a file that is there (here: one that is no
  database) is left unopened. With -1, 2 and a text in place of the number
  the game is archived.
- **Problems:** no path, a file that is not SQLite (left as it is), a game
  without its standings (`incomplete`, check 9; the new file stays empty),
  a savegame's participants written by hand without a name (`incomplete`).
  Each is a problem on screen, the game keeps its database and its ending,
  and no assertion fails.
- **Nothing to archive:** no database, the setup of a game, before final
  initialization, an ending that cannot be written, a second ending, and
  everything after the ending: no request for the path, no file.
- The driver checks the text: `recordEnding` ends with the log-only line
  and the call; `archiveRecord` is the one place that asks the switch and
  the one caller of `archiveGame`; the stand-in declaration is that of
  `CvGame.h`.

`CvGame::setGameState` itself is compiled by no host test.

17 deliberate breakages of the two functions, each in a copy of the
sources with the driver's rules for the text switched off, were all caught
by the compiled test: the switch not asked, reversed, off by default, off
for a negative number or for anything but 1; its line as news, as a
problem, missing, without the ending's text, or without the return; the
ending's line as news again, missing, or after the archive's; the call
missing, with the second-chance flag, or with another event text.

Known and accepted:

1. **With `SQL_ARCHIVE_WRITE` 0 the screen says nothing about the ending.**
   Until this step `game ended: ...` was news on screen; it is now in the
   log only, because the archive's line begins with it, and with the switch
   off there is no such line for the screen.
2. **Not compiled by MSVC 7.1 and not run in a game.**
3. **The game's thread waits for the file** at the moment of the victory:
   a few milliseconds normally, up to 2 seconds at a step while another
   program holds the file.
4. **A game that ends again under the same game ID** (a savegame from before
   the ending, loaded and played to another ending) keeps its first record
   in the file. That is the rule of the file (one record per game ID, the
   first one stays); the news says `archived before`.
5. **A game whose write failed is not tried again by this step.** Its
   record is in every savegame written after the ending; loading such a
   savegame gives it its second chance
   ([step A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14)).
   The autosave of the turn of the ending is normally older than the
   ending ([above](#what-the-review-of-the-first-plan-found), point 1).
6. **A game that had ended before this DLL** (a savegame of an ended game
   from the DLL of #46) is not archived by this step either: its ending is
   on record, so nothing records one again. Step A14 archives it when it
   is loaded.
7. **A savegame does not say whether its game was archived.** Nothing is
   written on the game's connection; the file is asked.
<!-- XANA: 12-21-2026 The game is archived when its ending is recorded (Claude) -->

### A second chance when an ended game is loaded (Build A, step A14)

<!-- XANA: 12-21-2026 A second chance when an ended game is loaded (Claude) -->
Since December 21, 2026 an ended game whose record is not in the archive
file gets a second chance whenever one of its savegames is loaded.
`CvGame::onAllGameDataRead` calls the new `CvGame::archiveIfEnded()`
directly after `completeDatabase()` (step A7), which comes after the log's
line `savegame read`.

`archiveIfEnded` has a condition of its own, because an ended game is no
longer "recording" (`isRecordingHistory`, `isAwaitingEnding`):

| Asked | If not |
|---|---|
| The game has a database | Nothing happens (not single player, a refused image, or given up by the completion) |
| The game has its row in table `Game` | Nothing |
| The game has its row in table `GameEnd` | Nothing: a game that is running, or one that had ended under schema version 1, which recorded no ending |

The game's state is not asked: the row of the ending tells. Then
`archiveRecord("loaded an ended game", true)` asks `SQL_ARCHIVE_WRITE` as
at an ending, before anything looks for a path, and with 0 writes
`loaded an ended game; not archived: SQL_ARCHIVE_WRITE is 0` into the log
and nothing else. Otherwise `CvDatabaseManager::archiveGame` runs as a
second chance: it looks for the game in the file first, without waiting
for a lock (step 7 of [the write](#what-a-write-does-in-this-order)).

| Event | On screen | When |
|---|---|---|
| `loaded an ended game; archived before` | Nothing: the line is for the log only (it adds the game's number in the file), and the screen keeps the news of the load | The ordinary case: the file has the game, from its ending or from an earlier load. Not a byte of the file changes. |
| `loaded an ended game; archived` | news | The write at the ending had failed, or the game ended where no archive was written (`SQL_ARCHIVE_WRITE` 0, or a DLL from before step A13), and the file takes it now. |
| `loaded an ended game; NOT archived: <reason>` | a problem | As at an ending: [the reasons and what to do](#every-not-archived-reason-and-what-to-do-about-it). The savegame can be loaded again later. |

Nothing is written on the game's connection: the image, the command
counter and the digest stay those of the savegame.

Which savegame gives the chance: any that was written after the ending (an
autosave of extended play or of AI Auto Play running on, a save by hand,
BUG's "Create End Save"). The autosave of the turn of the ending is
normally older than the ending
([above](#what-the-review-of-the-first-plan-found), point 1): loaded, it is
the savegame of a running game, and nothing is asked.

**The first record of a game ID to arrive stays.** A victory that the file
did not get, saved; then a savegame from before the victory is loaded and
the game retired, which is archived. When the savegame of the victory is
loaded afterwards, the answer is `archived before`, and the file keeps the
retirement. The savegame keeps its victory.

**A savegame of an earlier schema version** (the DLL of #46: an ended game,
perhaps played on) is completed first: the note of its upgrade, names,
settings. Then the file takes it, with the rows up to the turn of its
ending; what that DLL recorded in extended play (a colony, its wars) stays
out. Without the completion the file refuses such a record as `incomplete`
(check 9: no settings, and nothing says that it was upgraded). That is why
the call comes after `completeDatabase()`.

#### Sizes and times (host, SQLite 3.55.0)

| | |
|---|---|
| The look for a game that a file of 100 games (839,680 bytes) has | 1.5 to 2.3 ms, and the file is byte for byte as it was |
| A second chance that writes | as a write at an ending: 6 to 10 ms |
| The archive file after the test's savegame of schema version 2 has been archived (4 participants, 2 wars, one upgrade row) | 57,344 bytes |

#### Tests

[`tests/test_sqlite_savegame.py`](../tests/test_sqlite_savegame.py) compiles
`CvGame::archiveIfEnded` as `CvGame.cpp` has it and does what
`onAllGameDataRead` does for the record (the savegame is read, the record
completed, then the chance), on a real file:

- **The retry:** a game ends while another file is in the archive's place
  (`not SQLite`), and is saved. Loaded with that file still there: the same
  problem, one line, one request for the path. Loaded when the file is
  gone: `archived` as news, the file's rows against the game's tables, the
  record hash, and image, counter and digest as in the savegame. Loaded
  twice more: `archived before` for the log only, the screen shows
  `loaded`, the file byte for byte.
- **The switch off:** one log line, no request for the path, for a file
  that is missing (none is made) and for one that is there (not opened).
  The same savegame with the switch on again is archived.
- **A victory that failed to archive, and a retirement of the same game ID
  that arrives first:** `archived before`, the file keeps the retirement.
- **Another game in the file:** the loaded one becomes game 2; both records
  are intact by their hashes.
- **Nothing, and no request for the path:** no database, the setup of a
  game, a running game (also one whose state says "over"), a savegame of a
  running game, a savegame of schema version 1 of a game that had ended.
  Conversely a game with its ending on record and the state "running" is
  archived.
- **A savegame of schema version 2 of an ended game that was played on:**
  refused as `incomplete` before the completion, archived after it without
  the rows from after the ending and with the upgrade's row. A completion
  that gives up the database: nothing is archived.
- The driver checks the text: the function's body, and that
  `onAllGameDataRead` calls it once, directly after `completeDatabase()`
  and after the line `savegame read`, and that nothing else calls it.

`tests/test_sqlite_archive.py` times the look (above); the second chance of
`archiveGame` itself, with other processes holding the file and with memory
running out, is tested there since step A12.

12 deliberate breakages of the function, each in a copy of the sources
with the driver's rules for the text switched off: 10 are caught by the
compiled test (the call as an ending's, another event text, the ending not
asked, only a game without an ending, the game's state asked as well, only
a game that is recording or that awaits its ending, the switch not asked,
no call, no condition). Two change nothing that a test could see, and the
driver's rule for the function's text holds them: without the question for
a database the next question answers "no" where there is none, and
without the question for the game's row the ending's row cannot be there
(an image with an ending and no game is refused when it is loaded). Six
breakages of the hook are caught by the driver's rules for the text: the
call missing, before the completion, before the line `savegame read`,
twice, a second caller, a second place that asks the switch.

Known and accepted:

1. **Every load of an ended game opens the archive file once.** Normally
   that is the look of about 2 ms. A program that holds the write lock
   (a database browser with an unsaved change) does not delay a game that
   the file has; a game that the file lacks waits for that lock for up to
   2 seconds and reports `file busy`, and so does every load while another
   program holds the file exclusively. If another program takes the file
   exclusively in the moment between SQLite's first read and the look, the
   look waits without an answer and the write lock is waited for after it:
   two waits of up to 2 seconds (read from the code; no test times it).
2. **A record that the file refuses for what its rows are** (`incomplete`,
   `no hash`, a foreign-key conflict) is refused at every load of its
   savegames, with the same problem on screen each time.
3. **A game that ended under schema version 1** has no ending on record
   and is never archived.
4. **With `SQL_ARCHIVE_WRITE` 0 every load of an ended game writes one
   line into the log.**
5. **The chance comes only at a load:** not when the game is left and not
   at later saves ([decisions](#decisions-of-december-21-2026), "A write
   that fails").
6. **Not compiled by MSVC 7.1 and not run in a game.**
   `CvGame::onAllGameDataRead` is compiled by no host test; whether the EXE
   has set the game's type by then (the database of a loaded game is valid
   only in single player) is known from the runs of stage 1, where
   `savegame read` shows it.
7. **A savegame of the DLL of #46 goes into the file with the rows of the
   ending's own turn,** including any that were written after the ending
   on that turn: they cannot be told apart.
<!-- XANA: 12-21-2026 A second chance when an ended game is loaded (Claude) -->

## Rules for code that uses the database

1. **Writes that the game depends on go through a `CvSQLCommand`**, with
   `execute()` from code that every machine runs at the same point, or with
   `sendSQLCommand` from code that one player's input starts. See
   [SQLiteNetMessage.md](SQLiteNetMessage.md).
2. **A read that can return several rows has an `ORDER BY` on a unique key**
   before the game may depend on the order. A read of one row by construction
   (an aggregate without `GROUP BY`, a lookup by the whole primary key, the
   `Game` table) needs none. `tests/test_sqlite_savegame.py` checks
   `CvSQLStructs.cpp` for this.
3. **Integers and text only.** No floating point columns, no `random()`, no
   `'now'`, no `last_insert_rowid()`: see "Where byte equality ends" in the
   serialization document.
4. **Never keep a transaction or a statement at a row across the end of a
   function that the EXE can interrupt with a save.** `saveImage` refuses to
   save inside a transaction and writes the game without a database rather
   than with a wrong one.
5. **XML type keys, not enum numbers**, for anything that will reach the
   archive: the numbers change with the order of the XML.

## Later rounds

Each is planned when it is reached.

- **Round 2, stage 2: the archive file, single player.** Its design
  questions are settled and nothing is written yet:
  [decided, not built](#round-2-stage-2-decided-not-built). A plan
  without a seed was reviewed on December 20, 2026. On December 21 the
  seed came into this stage; a first plan for that, with a seed of whole
  records, was reviewed, and the decisions that followed changed the
  folder and widened the stage (settings, names, eliminations, scores, a
  summary as the seed). The plan is being rewritten. What stays from the
  plan of December 20:
  - The file is named `CvGameArchive.sqlite`. Not `CvGameDatabase.sqlite`:
    a DLL of the earlier design opens that name as its game database at
    every game start, and a file that such a DLL left there would block the
    archive.
  - A game is written once, when its ending has been recorded
    (`CvGame::recordEnding`, see stage 1). A game that is already in the
    file is not written again, so an ending after reloading an earlier save
    adds nothing.
  - A second connection, which lives for the length of the copy, opens the
    file; a copy of the game's image is attached to it. It looks at the
    file's first bytes before SQLite reads it as a database, identifies the
    file by `application_id` and `user_version` inside the write
    transaction, and leaves alone whatever is not an archive of this
    version. The game's own connection only hands out the copy.
  - Tables keyed by the game ID. Ordinary tables, not `STRICT`: a database
    browser with an SQLite older than 3.37 cannot open a file that has a
    `STRICT` table.
  - First, the console check's file section becomes a test: no build of
    this library had opened a file before #46.
  - Not in stage 2: seasons, and screens that read the file.
- **Round 3, multiplayer.** First, two machines in a real game:
  `CvNetSQLCommand` delivery, order and size. Then the host makes the game ID
  and sends its seed rows as opcodes (`registerInDatabase` makes the ID on
  the local machine today, which is right only for single player); the
  digest goes into `calculateSyncChecksum`; hotseat and PBEM.
- **Round 4, consumers.** AI recollection, Mastery Victory, season scoring,
  screens. (UTF-8 text in commands, once a Round 4 item, moves to stage 2
  of Round 2.)

## Verification

| Evidence | What it establishes |
|---|---|
| `python3 tests/test_sqlite_savegame.py` | The DLL's manager, commands and record functions, compiled as C++03 without the example commands. Game row, participants, colonies over three generations, a reused slot, refused parents. Save, quit, load and continue at four points gives the same rows, digest and image as the game that was never saved. 33 kinds of image that must not be used are refused with the expected reason (out of memory and a larger image than this DLL takes among them), the game then has no database, and the stream is read to the right position. 400 damaged images with a matching hash are refused or usable. A second binary with an invented schema version 2 upgrades a version-1 save, and the version-1 binary refuses the version-2 save; a third, whose version-2 step fails on the rows of that save, ends without a database. The values in the `saved` and `loaded` log lines equal the image size, hash, counter and digest. A participant that cannot be recorded makes the game give up its database. The production files also pass a strict compile that imitates a Release build (assertions compiled away; sign comparisons, unused variables and functions as errors). `CvGame::registerInDatabase` and `recordParticipant`, cut out of `CvGame.cpp`, run against stand-ins for players, infos and the clock. Static rules for the schema, the commands and the reads. Since December 18: `CvGame::showDatabaseStatus`, cut out likewise, against a stand-in for the screen. What the player is told for each event, of which kind and in which colour; that news waits eight updates and while the screen cannot show it, the game is not set up, it is not the human's turn, the player is an AI, the game is not single player, or a Rise & Fall game is in Auto Play; that it is a major event during Auto Play; that showing it makes no call to SQLite; SQLite's result code after a schema that does not install; the image's size and hash in `savegame read`. The stand-in records every message: what the real `addMessage` and the EXE do with one is not tested. |
| The same with `SQLITE_TEST_SANITIZE=1` | Clean under AddressSanitizer and UBSan, including every refusal path but `probe failed` (which needs a failing `sqlite3_open_v2` without a memory shortage). Any UBSan report ends the run (`-fno-sanitize-recover=undefined`, now also in the wrappers and net-command tests). |
| `tests/test_sqlite_wrappers.py`, `test_sqlite_net_command.py`, `test_sqlite_serialize.py` | Adapted to the in-memory manager. E5 of the serialization experiments now runs through `saveImage` and `loadImage`. The tests of the schema file, its bootstrap installer and its authorizer went with that code. |
| Deliberate breakages | 34, each in a copy of the code, and each made a test fail at the assertion meant for it: the hash, the encoding and page-count fields of the header, the schema and version comparisons, the upgrade of an older save, the version it starts from and a failed upgrade, `integrity_check`, `foreign_key_check`, consuming a refused image (also when there is no memory for it, and when it is larger than this DLL takes), the size limit after a load, counter and digest, the numbers in the log line, saving inside a transaction, the one-time reload, the page size, the game type (twice), the parent rules, registration order and repetition, giving up the database, the Auto Play human, the start turn, minor civs and barbarians, the generation, a command naming a missing table, and the example code outside its `#ifdef`. Another 72 for the status code of December 18, each failing a test: every kind of event shown as the wrong kind or not at all, each condition of the wait, a save taking the place of news that is waiting, a later save by another thread, news taking the place of a waiting problem, the next game inheriting what was waiting, the two lines, the colour, the thread comparison, the error code and which error wins, the image of a state event, markup in a game ID, the debugger's copy, the build stamp and the assertion flag. Not covered by any assertion, because the host cannot make them fail: a connection that does not open or cannot be configured, an image that cannot be made, a size limit that cannot be set, and a database that gives no image at a save. |
| MSVC 7.1: [Buildkite #40](#msvc-71-buildkite-40), Release and Debug | Every file of Round 1 compiles and links with VC++ 2003, 0 warnings and 0 errors under `/W4 /WX`, without `SQL_EXAMPLE_COMMANDS`. This says nothing about behaviour in the game. The status code of December 18 is not in that build. |
| MSVC 7.1: [Buildkite #43](#msvc-71-buildkite-43), Release and Debug | The status code of December 18 compiles and links with VC++ 2003, 0 warnings and 0 errors under `/W4 /WX`. |
| MSVC 7.1: [Buildkite #46](#msvc-71-buildkite-46), Release and Debug | Round 2, stage 1 compiles and links with VC++ 2003, 0 warnings and 0 errors under `/W4 /WX`: the hooks in `CvTeam.cpp`, `setGameState` and `retire`, `UWAI::warUtilityNow` and the copy of the resource values, which no host test compiles. The console check's file section ran on both builders, with every line as expected. |
| A running game | [First run](#first-run-in-the-game-december-18-2026), with the DLL of Buildkite #40: new game, saves, load. [Second run](#second-run-in-the-game-reported-december-20-2026), with the Debug DLL of Buildkite #43: the status messages, loads from inside a game, quick save and quick load, Regenerate Map, a savegame from before the database. [Third run](#third-run-in-the-game-reported-december-21-2026), with the Debug DLL of Buildkite #46: Round 2, stage 1 in a whole AI Auto Play game. The upgrade of a savegame of schema version 1, 32 wars with their utilities (31 under Auto Play, one declared by hand after the victory), 27 war ends, a victory, a Retire after a reload, 530 saves on one thread, no error and no assertion. |
| Round 2, stage 1 on the host (December 20, 2026) | `tests/test_sqlite_savegame.py`: the five new commands prepare against the production schema; `recordWar`, `recordWarEnd`, `recordWarEndOfTeam`, `recordCapitulation` and `recordEnding`, cut out of `CvGame.cpp`, against the stand-ins. Every cause key and war plan key; a sponsor with and without a participant; utilities as numbers, 0, negative and `NULL`; a second war of one pair; a war closed from either side; the loser taken from the row, also after a team number is used again; never two open wars of one pair; 17 combinations of facts and the kind of ending each gives; a second ending, an ending after loading a finished game, wars of extended play. What must write nothing leaves the image, the command counter and the log as they were (no database, the setup, before registration, a side without a participant, a war that the database does not know). A command that fails although everything is in place (a trigger stands in for a full database) makes the game give up its database, with SQLite's code in the log and on screen, for each of the five. Save, play on, load and repeat gives the same image and digest. An image built from the version-1 steps loads, is upgraded and plays on. Text assertions hold the places that no host test compiles: the calls in `CvTeam::declareWar`, `makePeace`, `changeAliveCount` and `setVassal`, in `CvGame::setGameState` and `retire`, and the copy and restore around the evaluation in `UWAI::warUtilityNow`. `tests/test_sqlite_serialize.py` expects every line of the console check's file section. **Not tested on the host: anything in `CvTeam.cpp`, `UWAI.cpp`, `CvPlayerAI.cpp` or `setGameState` as running code.** Buildkite is their first compiler and the game their first run. |
| Round 2, stage 1: deliberate breakages | 132, each in a copy of the code, and each made a test fail: sides, teams, causes, plans, utilities and sponsors stored wrongly; ends of the wrong kind, with the wrong loser, twice, or for wars that ended; the capitulation looked for on another turn or pair; every guard of the record functions; giving up the database for each command; the order of the kinds of ending; each hook line in `CvTeam.cpp`, `setGameState` and `retire`; the copy and the restore of the resource values and what they copy; the guards of `warUtilityNow`, its silent report, the war plan and the sponsor that it passes; the declarations in `CvGame.h`, `CvPlayerAI.h` and `UWAI.h` that the test's stand-ins mirror; the log's length and row count; the file section's cleanup. Also clean under AddressSanitizer and UBSan. |
| Round 2, stage 1: review before the build | Four reviewers read the draft, each with a skeptic for its findings: MSVC 7.1 compile (every changed line against the real declarations: no finding), the game hooks (every way a war begins or ends, the setup, loading and leaving a game, assertions on the way: no finding), the UWAI evaluation (what it may change in the game, assertions, the number: a hired war was weighed as a total war when its declarer planned one, fixed), the SQL and the tests (94 breakages of their own; ten slipped through, and the skeptic found eight more; test assertions added for all eighteen). |

### MSVC 7.1: Buildkite #40

[Buildkite #40](https://buildkite.com/xana/advciv/builds/40) · December 17,
2026 · checkout `3d88e9e`, feature `e187026` · **Passed**

| Configuration | Windows host | MSBuild time | Warnings | Errors | DLL bytes | DLL SHA-256 |
|---|---|---:|---:|---:|---:|---|
| [Release](https://buildkite.com/xana/advciv/builds/40#01a282ec-a540-415f-8737-b7d794d7a8e5) | `CIV4-BUILD-SYS2` | 00:04:32.15 | 0 | 0 | 7,274,496 | `b6360b222bc149b62f4a674a5f0134a0d1c1de5897f7ccfbc263fee7d6873c1a` |
| [Debug](https://buildkite.com/xana/advciv/builds/40#01a282ec-a546-44b7-85ef-49f326a554d4) | `CIV4-BUILD-SYS` | 00:03:57.18 | 0 | 0 | 26,476,544 | `5abeff8943b837b2229efa0351b11438c28b5120dcb080e536ead5a86c9f9e5b` |

Both jobs verified `_MSC_VER == 1310`, printed the
`SQLite static check PASS 3.55.0` line, and compiled `CvDatabaseManager.cpp`,
`CvGame.cpp`, `CvPlayer.cpp`, `CvSQLCommand.cpp`, `CvSQLStructs.cpp`,
`CyMessageControl.cpp` and `CyMessageControlInterface.cpp`: the files that
no host test compiles among them. The warning, error and source-difference
logs are empty in both. The provenance check passed: the checked-out
`CvGameCoreDLL` tree equals base plus feature
(`511edf118a847299800c9462966dad559c883a39`).

### MSVC 7.1: Buildkite #43

[Buildkite #43](https://buildkite.com/xana/advciv/builds/43) · December 18,
2026 · checkout `b6a6c4c`, feature `d132638` · **Passed**

| Configuration | Windows host | MSBuild time | Warnings | Errors | DLL bytes | DLL SHA-256 |
|---|---|---:|---:|---:|---:|---|
| [Release](https://buildkite.com/xana/advciv/builds/43#01a28879-dc00-4d14-a82a-bb8a37fd3ccc) | `CIV4-BUILD-SYS` | 00:04:25.26 | 0 | 0 | 7,278,592 | `3ec7c316281de5fbd93e7cc02622ec95081f4f9d4d37de4e77fa5402a7e3e97f` |
| [Debug](https://buildkite.com/xana/advciv/builds/43#01a28879-dc03-4768-8955-fdd3a25c66b0) | `CIV4-BUILD-SYS2` | 00:03:57.64 | 0 | 0 | 26,484,736 | `5d8e2cb68dcef3a720d60ed4957deb50f5296da14b9bd95dd2c4421c9081ac08` |

Both jobs verified `_MSC_VER == 1310`, printed the
`SQLite static check PASS 3.55.0` line, and compiled `CvDatabaseManager.cpp`,
`CvGame.cpp` and `SQLiteConnection.cpp`. The warning, error and
source-difference logs are empty in both. The provenance check passed: the
checked-out `CvGameCoreDLL` tree equals base plus feature
(`554a3b5ad00c13bce0ca7ac34c839a593cc27d42`). The Debug PDB has 72,666,112
bytes (SHA-256
`b0c1f8ed90b27eb517e0cfad5ceebcc153ddcaf5ec481b76b0e827496bd21851`).

How to recognise the two DLLs, read from the artifacts themselves:

| | Size in memory (the `ModLoad` addresses apart) | PE time stamp (`lm vm`) | On screen |
|---|---|---|---|
| Debug | `0x1965000` | `6B24FD0F` | `DLL of Dec 18 2026 04:26:54, assertions on` |
| Release | `0x6FC000` | `6B24FD4C` | `DLL of Dec 18 2026 04:27:05, assertions off` |

The date and time on screen are by the builder's own clock.

### MSVC 7.1: Buildkite #46

[Buildkite #46](https://buildkite.com/xana/advciv/builds/46) · December 20,
2026 · checkout `402b84a`, feature `3685b4c` · **Passed**

| Configuration | Windows host | MSBuild time | Warnings | Errors | DLL bytes | DLL SHA-256 |
|---|---|---:|---:|---:|---:|---|
| [Release](https://buildkite.com/xana/advciv/builds/46#01a292c6-1630-4a58-9f29-8fc30146b383) | `CIV4-BUILD-SYS2` | 00:04:32.98 | 0 | 0 | 7,294,976 | `23624c74ac564bec3b22551543e88a5b8433420604abcc17df809fe47c879b75` |
| [Debug](https://buildkite.com/xana/advciv/builds/46#01a292c6-1635-432f-963a-e23bcfd8b4be) | `CIV4-BUILD-SYS` | 00:03:45.34 | 0 | 0 | 26,513,408 | `2449a46d2337a27e5226fe2e940bbe961b5a6e1bb931220c77ab0f50a09e296e` |

Both jobs verified `_MSC_VER == 1310` and printed the
`SQLite static check PASS 3.55.0` line, after the console check's file
section ([what it found](#the-console-check-opens-a-file)). The warning,
error and source-difference logs are empty in both. The provenance check
passed: the checked-out `CvGameCoreDLL` tree equals base plus feature
(`30dc8dfc56de0b9f2e0c93c4cbde304f991efc05`). The Debug PDB has 72,674,304
bytes (SHA-256
`0f1f3c30c997ec2b1fa5c30fb74c0a0eb7bc777a8eb5395d87cdafed23e603a8`). Both
DLLs hold the new texts and statements (`war %d: slot ...`,
`game ended: ...`, `INSERT INTO War (`, `CREATE TABLE GameEnd (`).

How to recognise the two DLLs, read from the artifacts themselves:

| | Size in memory (the `ModLoad` addresses apart) | PE time stamp (`lm vm`) | On screen |
|---|---|---|---|
| Debug | `0x196C000` | `6B279FD8` | `DLL of Dec 20 2026 04:26:08, assertions on` |
| Release | `0x700000` | `6B27A080` | `DLL of Dec 20 2026 04:28:04, assertions off` |

The on-screen line also says `schema 2`.

### First attempt in the game (December 18, 2026)

XANA started a single-player game with what was taken to be the Debug DLL of
Buildkite #40, played to turn 4, saved and loaded, with `LoggingEnabled = 1`.
No `sqlite.log`, no assertion, no crash. A second game with `cdb` attached
gave the same picture. **The game was running a DLL from before Round 1**,
so the attempt says nothing about Round 1.

The proof is in the debugger's list of modules:

```text
ModLoad: 03e10000 04508000   ...\Mods\<mod>\Assets\CvGameCoreDLL.dll
```

The two addresses are `0x6F8000` bytes apart: the size of the DLL in memory
(`SizeOfImage` in its header).

| DLL | File, bytes | Size in memory | PE time stamp | Contains the text `sqlite.log` |
|---|---:|---|---|---|
| The one the game had loaded | not known | `0x6F8000` | not known | |
| #40 Debug | 26,476,544 | `0x1963000` | `6B23913D` | Yes |
| #40 Release | 7,274,496 | `0x6FB000` | `6B239184` | Yes |
| #36 Release (UTF-8 connection; no database yet) | 7,262,208 | `0x6F8000` | `6B223EE4` | No |

- **The loaded DLL has the size of the Release builds before Round 1**
  (#33, #34 and #36 all have 7,262,208 bytes). Those have no save hook and
  no line to log, and a Release DLL has no assertions.
- **The PDB beside it had the size of a Debug PDB** (about 71 MB; the one
  of #40 has 72,657,920 bytes). DLL and PDB did not belong together.
- **The INI and the logging were fine**: `LoggingEnabled = 1` under
  `[DEBUG]`, in the INI and in its backup. `xml.log` of that session has 740
  lines that the DLL wrote through the same `gDLL->logMsg` call. A Round 1
  DLL would have written `sqlite.log` beside it.
- **The INI also had `NoEventMessages = 1`**, which the INI describes as "no
  on-screen event messages". The status messages need 0.
- **Where the wrong file came from is not known.** The builder's backup
  folder (`C:\Civ4SDK\Civ4BuildBackups\<key>`) is a copy of the whole build
  workspace. In the folder of a Debug job, the DLL is
  `Project\Debug\CvGameCoreDLL.dll` and its PDB is
  `Project\temp_files\Debug\CvGameCoreDLL.pdb`. The artifacts of the
  Buildkite job are the same two files, with their hashes in
  `output-checksums.txt`.

### First run in the game (December 18, 2026)

With the Debug DLL of Buildkite #40 in the mod's `Assets` folder (the
debugger listed it as `ModLoad: 03f20000 05883000`, which is `0x1963000`
bytes): a new single-player game on a huge map with 18 civilizations, a few
turns by hand, then back to the main menu and the save loaded from there.
`sqlite.log` of that session, complete:

```text
new database: thread 3060 (database opened by 3060), game type 0, image 0 bytes, hash 00000000, commands 0, digest 811c9dc5, rows Game|Participant 0|0
game registered: thread 3060 (database opened by 3060), game type 0, image 0 bytes, hash 00000000, commands 19, digest cc24461b, rows Game|Participant 1|18
saved: thread 3060 (database opened by 3060), game type 0, image 6144 bytes, hash bf569506, commands 19, digest cc24461b, rows Game|Participant 1|18
saved: thread 3060 (database opened by 3060), game type 0, image 6144 bytes, hash bf569506, commands 19, digest cc24461b, rows Game|Participant 1|18
saved: thread 3060 (database opened by 3060), game type 0, image 6144 bytes, hash bf569506, commands 19, digest cc24461b, rows Game|Participant 1|18
saved: thread 3060 (database opened by 3060), game type 0, image 6144 bytes, hash bf569506, commands 19, digest cc24461b, rows Game|Participant 1|18
new database: thread 3060 (database opened by 3060), game type 2, image 0 bytes, hash 00000000, commands 0, digest 811c9dc5, rows Game|Participant 0|0
loaded: thread 3060 (database opened by 3060), game type 2, image 6144 bytes, hash bf569506, commands 19, digest cc24461b, rows Game|Participant 1|18
savegame read: thread 3060 (database opened by 3060), game type 2, image 0 bytes, hash 00000000, commands 19, digest cc24461b, rows Game|Participant 1|18
```

(Lines of that DLL: `new database`, `game registered` and `savegame read`
did not give the image yet, and no line had the SQLite error.)

| Observed | What it establishes |
|---|---|
| The lines exist, and SQLite's first statements ran in the game process | SQLite 3.55.0 as built by MSVC 7.1 opens, installs the schema, serializes and deserializes inside the game. |
| `game registered` follows `new database`, with 1 game row and 18 participants after 19 commands | The EXE calls `setFinalInitialized` where the code expects it, after the players are set up. |
| Thread 3060 in every line, and no assertion in the Debug DLL | The EXE created the game, wrote four savegames (autosaves and a save by hand) and read one, all on the same thread. Not yet seen: a quick save, a load from inside a running game. |
| `saved` four times with the same hash; `loaded` with that hash, the same counter, digest and rows | The image in the savegame is the one that was saved, and the game went on with the same database. |
| Game type 0 for the new game, 2 while the save was read | A save loaded from the main menu is read with the type `GAME_SP_LOAD` already set, so the game has its database from the first statement. |
| The savegame has 105 KB after a couple of turns on a huge map | The image, 6144 bytes, does not weigh on the savegame. |
| No change in speed that the player noticed | |

### Second run in the game (reported December 20, 2026)

XANA ran the Debug DLL of Buildkite #43 under cdb in several single-player
games. The debugger's `ModLoad` line gave an image of `0x1965000` bytes,
which is that build's Debug DLL.

| Seen | What it shows |
|---|---|
| On screen and in the Event Log after a new game: `SQLite: game registered. Database on: schema 1, game 413ae3e4d3406777, 18 participants, 19 commands.` and `SQLite 3.55.0, DLL of Dec 18 2026 04:26:54, assertions on. Image 6144 bytes, hash d94a3b7a. One thread (3376).` | The status messages are drawn, wrap over two lines and name the build: the stamp is that of the Debug DLL of #43. |
| `SQLite: saved. ...` in the Event Log one turn later (3960 BC), once | The first save after news is told, later ones are not. |
| The debugger's output has every line, with `sqlite.log: ` in front | The debugger's copy works without any setting. |
| `new database` with hash `8ee3d53a` in two processes (threads 1120 and 3376) | An empty database is the same bytes in every process on that machine. |
| Load from the main menu, load from inside a running game (back to turn 5), quick save and quick load | `loaded` and `savegame read` have the image size, hash, command count and digest of the save; everything on the game's thread. |
| Regenerate Map | `new database`, then `game registered` with another game ID and hash: the old game's records are gone, as intended. |
| A savegame from before the database | `loaded a savegame from before the database`, then `saved without a database`. |
| One line `no database in this kind of game ... game type -1` just before a quick load | The EXE resets the old game before it loads, with no game type set. Harmless; the line has been reworded (see [In the log](#in-the-log)). |

No assertion fired and no line named a second thread. Not seen yet: a
colony, a network or hotseat game, AI Auto Play, a single-player save loaded
through Hot Seat. What the tables hold could not be looked at: the image
is inside the savegame, and no file is written yet.

### Third run in the game (reported December 21, 2026)

XANA ran the Debug DLL of Buildkite #46 under cdb, in one session of 603
log lines: first a savegame of schema version 1, played on under AI Auto
Play; then a new game on a custom map with 18 major civs, which AI Auto
Play carried from turn 0 to a victory on turn 328; then the autosave of
turn 327 of that game, loaded and retired. The debugger's `ModLoad` line
gave an image of `0x196C000` bytes and the screen said
`DLL of Dec 20 2026 04:26:08, assertions on`: both are that build's Debug
DLL. It is the first run of the hooks in `CvTeam.cpp`, of
`UWAI::warUtilityNow` and of the ending in `CvGame::setGameState`, which no
host test compiles.

Twenty of the 603 lines, in their order (the others are the 530 saves, 25
more wars, 24 more war ends, one more loser, two `new database` lines and
one `savegame read`):

```text
loaded and upgraded from version 1: thread 3648 (database opened by 3648), game type 2, image 6144 bytes, hash dc13b6d8, commands 19, digest 921d142f, rows Game|Participant|War 1|18|0, SQLite error 0
savegame read: thread 3648 (database opened by 3648), game type 2, image 9216 bytes, hash 68a16e18, commands 19, digest 921d142f, rows Game|Participant|War 1|18|0, SQLite error 0
no game is set up: no database: thread 3648 (database opened by 3648), game type -1, image 0 bytes, hash 00000000, commands 0, digest 811c9dc5, rows Game|Participant|War -, SQLite error 0
new database: thread 3648 (database opened by 3648), game type 0, image 9216 bytes, hash f30ce9de, commands 0, digest 811c9dc5, rows Game|Participant|War 0|0|0, SQLite error 0
game registered: thread 3648 (database opened by 3648), game type 0, image 9216 bytes, hash 898112f6, commands 19, digest 20494fd3, rows Game|Participant|War 1|18|0, SQLite error 0
war 0: slot 12 on 0, turn 130, DIRECT LIMITED, utility 6|-211: thread 3648 (database opened by 3648), game type 0, image 9216 bytes, hash a60f7493, commands 21, digest d0beb2bb, rows Game|Participant|War 1|18|1, SQLite error 0
war 0 ended: turn 137, PEACE: thread 3648 (database opened by 3648), game type 0, image 9216 bytes, hash 8a22dfa0, commands 22, digest 2a32f4de, rows Game|Participant|War 1|18|1, SQLite error 0
war 7: slot 5 on 6, turn 217, HIRED DOGPILE, utility -17|-284: thread 3648 (database opened by 3648), game type 0, image 9216 bytes, hash c99ff246, commands 39, digest 5a581db9, rows Game|Participant|War 1|18|8, SQLite error 0
war 3 ended: turn 235, ELIMINATION, lost by team 15: thread 3648 (database opened by 3648), game type 0, image 9216 bytes, hash 2f15a58b, commands 49, digest 03f9d75d, rows Game|Participant|War 1|18|12, SQLite error 0
war 11 ended: turn 246, CAPITULATION: thread 3648 (database opened by 3648), game type 0, image 9216 bytes, hash 6ebbef47, commands 56, digest 13f5fbea, rows Game|Participant|War 1|18|13, SQLite error 0
war 11: lost by team 13: thread 3648 (database opened by 3648), game type 0, image 9216 bytes, hash 9c24ead4, commands 57, digest cc7a39ab, rows Game|Participant|War 1|18|13, SQLite error 0
war 23: slot 4 on 17, turn 287, DIRECT DOGPILE, utility 20|-61: thread 3648 (database opened by 3648), game type 0, image 11264 bytes, hash ce102fa3, commands 84, digest c91e3643, rows Game|Participant|War 1|18|24, SQLite error 0
war 24: slot 4 on 6, turn 287, FOLLOWER DOGPILE, utility none|none: thread 3648 (database opened by 3648), game type 0, image 11264 bytes, hash ad5293ef, commands 85, digest d2f38ee8, rows Game|Participant|War 1|18|25, SQLite error 0
war 25: slot 13 on 17, turn 287, FOLLOWER DOGPILE, utility none|none: thread 3648 (database opened by 3648), game type 0, image 11264 bytes, hash 0756d8b6, commands 86, digest e229f4eb, rows Game|Participant|War 1|18|26, SQLite error 0
war 26: slot 13 on 6, turn 287, FOLLOWER DOGPILE, utility none|none: thread 3648 (database opened by 3648), game type 0, image 11264 bytes, hash 756c0e1c, commands 87, digest 0b363af0, rows Game|Participant|War 1|18|27, SQLite error 0
game ended: VICTORY, turn 328: thread 3648 (database opened by 3648), game type 0, image 11264 bytes, hash 3b4f1078, commands 104, digest d3e36bbc, rows Game|Participant|War 1|18|31, SQLite error 0
war 31: slot 0 on 7, turn 328, DIRECT TOTAL, utility none|-75: thread 3648 (database opened by 3648), game type 0, image 11264 bytes, hash 599292f8, commands 106, digest e668d748, rows Game|Participant|War 1|18|32, SQLite error 0
loaded: thread 3648 (database opened by 3648), game type 2, image 11264 bytes, hash 8dc4990c, commands 103, digest 04cd3fa2, rows Game|Participant|War 1|18|31, SQLite error 0
game ended: RETIRED, turn 327: thread 3648 (database opened by 3648), game type 2, image 11264 bytes, hash d112ae7f, commands 104, digest d0e7a5e4, rows Game|Participant|War 1|18|31, SQLite error 0
no game is set up: no database: thread 3648 (database opened by 3648), game type -1, image 0 bytes, hash 00000000, commands 0, digest 811c9dc5, rows Game|Participant|War -, SQLite error 0
```

In this game every slot is its own team, so the slot numbers of the war
lines and the team numbers of the `lost by team` lines name the same civs.
Slot 0 is the human's.

| Seen | What it shows |
|---|---|
| `loaded and upgraded from version 1` with an image of 6144 bytes, then `savegame read` with 9216 bytes, the same 19 commands and the same digest; the screen said `schema 2` | A savegame of schema version 1 is upgraded in the game. The image grows by the two tables of version 2; the command counter and the digest stay. |
| 201 `saved` lines of that game under AI Auto Play, every one with 0 wars | The upgraded game saves as before. No war was recorded in that stretch; the log cannot say whether one was declared. |
| Exit to the main menu from the upgraded game, which had no ending: one line, `no game is set up: no database`, with game type -1, and no `game ended` line. (The session's second exit followed the Retire, so it shows nothing about this.) | The EXE does not call `setGameState` when a game is left through the menu. Leaving a game is not recorded as an ending. This answers [gap 12](#known-gaps-of-stage-1), from one observation. |
| `new database` three times with 9216 bytes and the hash `f30ce9de` | An empty database of schema version 2 is the same bytes each time. |
| `game registered` with 19 commands and 18 participants while the new game was still loading; the two status messages stood on the Dawn of Man screen until they timed out | The game is registered before the map is shown, so `bHumanAtJoin` is written before AI Auto Play can be switched on. In an AI Survivor game the human's slot is recorded as human. |
| 32 lines `war N: slot ...`, numbered 0 to 31: 21 `DIRECT`, 4 `HIRED`, 6 `FOLLOWER`, 1 `QUEUED`. The first on turn 130 | `CvTeam::declareWar` recorded wars of four of the five causes; no `EVENT` war is in the log. The log holds what was recorded: it cannot say whether a war went unrecorded. |
| The 20 `DIRECT` wars that an AI declared: 6 to 217 for the declarer, -61 to -330 for the target | `UWAI::warUtilityNow` ran in a game without an assertion. Every AI that began a war of its own saw a gain in it, and no target wanted the war. While Auto Play ran slot 0 it had values like any AI, as target (`war 0`) and as declarer (`war 8`). |
| The 4 `HIRED` wars: -17, 14, -12 and 5 for the declarer | A hired war's value can have either sign. This document said "negative" before this run; [the passage](#what-a-war-was-worth-the-two-utilities) is corrected. |
| The 6 `FOLLOWER` wars and the `QUEUED` war: `none` on both sides | A war that is not declared directly carries no value, as designed. |
| Turn 287: `war 23`, slot 4 on 17, `DIRECT DOGPILE`, with 20 and -61; then the `FOLLOWER` wars 24, 25 and 26 (4 on 6, 13 on 17, 13 on 6) | [Gap 5](#known-gaps-of-stage-1) as it looks in a log. Team 17 had capitulated to 6 on turn 275 and team 13 to 4 on turn 246. The declaration hits the vassal and carries the values; the master and the declarer's own vassal follow without any. |
| 27 war ends: 23 `PEACE`; 2 `CAPITULATION`, each followed by `war N: lost by team V` (teams 13 and 17); 2 `ELIMINATION, lost by team V` (team 15 on turn 235, team 12 on turn 274); no `MERGED` | The hooks in `makePeace`, `setVassal` and `changeAliveCount` each end the right war. A capitulation's loser arrives one command after its end, as the code orders it. |
| `game ended: VICTORY, turn 328` with 104 commands, 31 wars (4 of them still running) and an image of 11264 bytes. The image had 9216 bytes until the 22nd war | The ending is recorded from `setGameState` while Auto Play runs. The history of a whole game takes 11 KB. |
| After the ending, a war that XANA declared by hand: `war 31: slot 0 on 7, turn 328, DIRECT TOTAL`, with `none` for the declarer and -75 for the target | Recording goes on in extended play, and a human declarer has no value. |
| The autosave of turn 327, loaded: `loaded` with 11264 bytes, the hash `8dc4990c`, 103 commands and 31 wars, as in the last 11 `saved` lines before the victory (the database did not change in those turns; the last of the 11 is the autosave of turn 328, written before the victory was found). Then Retire: `game ended: RETIRED, turn 327` | Save and load keep the wars. A savegame from before the ending has no ending and can end in another way. `retire` is told apart from a defeat. |
| 530 `saved` lines (201 and 329), thread 3648 in all 603 lines, `SQLite error 0` in all of them, no assertion | One thread for everything, also over a whole game of autosaves. |
| The last autosave of the game has about 1.16 MB. An autosave of a comparable game from before the database has about 1.18 MB | The database does not show in the size of a savegame. |

Not seen yet: a war that ends as `MERGED`, an `EVENT` war, the endings
`TIME`, `DEFEAT`, `RISE_FALL` and `OTHER`, a war in a game that was upgraded
from schema version 1, a colony, a network or hotseat game, a single-player
save loaded through Hot Seat. What the tables hold could still not be
looked at: the image is inside the savegame, and no file is written yet.

### What to check in the game

**First: which DLL is running?** Any one of these settles it.

| Check | Expected for the build under test |
|---|---|
| Size and SHA-256 of `CvGameCoreDLL.dll` in the mod's `Assets` folder (the path that the debugger's `ModLoad` line shows) | The bytes and hash of the build's table in this document. The size alone tells Debug from Release. Another build of the same sources has the same size and another hash. |
| `lm vm CvGameCoreDLL` in cdb | `ImageSize` and `Timestamp` of that build |
| The status messages on screen, those that appear after the game has started or loaded | `DLL of <date and time>` close to the build's time (for a Buildkite DLL); `assertions on` for a Debug DLL |
| The debugger's output after starting a game | Lines that begin with `sqlite.log: ` |

Then set `LoggingEnabled = 1` and `NoEventMessages = 0` in
`CivilizationIV.ini`. The numbered items name the lines of `sqlite.log`; the
debugger gets the same lines, and the screen shows the news and the problems
among them (see [Status](#status-on-screen-for-the-debugger-in-sqlitelog)).

1. **New single-player game.** Seen: a `new database` line, then
   `game registered` with `rows Game|Participant 1|N` for N players.
2. **Save, then load that save.** Seen, for a load from the main menu, a
   load from inside a running game, and a quick save and quick load: the
   `loaded` line has the same image size and hash as the `saved` line, and
   the same row counts.
3. **The thread.** Seen so far: one thread for everything. Every line names
   the thread that runs the call and the thread that opened the database. If
   `saved` lines name another thread, an assertion also fires once in a
   debug build. SQLite is built with `SQLITE_THREADSAFE=0`; whether that is
   safe then depends on whether the game keeps running while the EXE writes
   a save.
4. **The messages on screen**, with `NoEventMessages = 0`. Seen: two lines
   after a new game has begun (they are in the Event Log too), two after a
   load, and two at the next save after those have been shown.
5. **A colony.** After `splitEmpire`, the next `saved` line has one more
   participant.
6. **Regenerate Map** on turn 0. Seen: `new database` and `game registered`
   again, under a new game ID.
7. **A savegame from before this change.** Seen: it loads, with a
   `new database` line, then `loaded a savegame from before the database`,
   and the next `saved` line says `saved without a database`.
8. **A network or hotseat game:** `no database in this kind of game`,
   `saved without a database` and, after a load,
   `loaded without a database`; never `new database`.
9. **A single-player save loaded through Hot Seat or Direct IP:** `loaded`,
   then `saved without a database` with another game type.
10. **AI Auto Play from turn 0** (an AI Survivor game): the human's row still
   has `bHumanAtJoin` 1. Seen as far as the log goes: `game registered`
   comes while the game is still loading, before Auto Play can be switched
   on. The row itself needs a look at the tables, which the archive file of
   stage 2 will allow.

**Round 2, stage 1.** The lines are in `sqlite.log` and the debugger; only
the ending is on screen. "Seen" means in the
[third run](#third-run-in-the-game-reported-december-21-2026), with
the Debug DLL of Buildkite #46.

11. **A savegame of schema version 1** (any save made with the DLL of #40
    or #43). Seen: `loaded and upgraded from version 1`, and the screen
    says `schema 2`. The image has 9216 bytes instead of 6144: it has two
    more tables.
12. **Declare a war as the human player.** Seen, after the game's ending:
    `war 31: slot 0 on 7, turn 328, DIRECT TOTAL, utility none|-75`. The
    human side has no value; the AI target's is usually negative. The
    `rows` field counts the war.
13. **Wait for an AI to declare a war** (or use AI Auto Play). Seen, 20
    times for a `DIRECT` war: the declarer has a number, not `none`, from 6
    to 217. (The 4 `HIRED` wars have one too, from -17 to 14.) Vassals add
    `FOLLOWER` lines without values right after it (seen 6 times, each
    brought about by one of the game's two vassal agreements; a defensive
    pact that pulls a team in has not been seen).
14. **Peace.** Seen, 23 times: `war N ended: turn T, PEACE`.
15. **A capitulation.** Seen, twice: `war N ended: turn T, CAPITULATION`,
    then `war N: lost by team V`.
16. **An elimination.** Seen, twice: `war N ended: ..., ELIMINATION, lost by
    team V`, for the one war that the dead team was in each time. It must
    not say `MERGED`, and did not. A team that dies in several wars at once
    has not been seen.
17. **Save and load with wars recorded.** Seen: the `loaded` line has the
    War count of the save (31), and its size, hash and command count.
18. **Retire.** Seen: `game ended: RETIRED, turn 327`.
19. **Leave a game through the menu without ending it.** Seen, once (the
    upgraded game): no `game ended` line appears, only
    `no game is set up: no database` (gap 12 of stage 1 is answered). The
    session's second exit came after the Retire and shows nothing.
20. **A victory during AI Auto Play.** Seen: `game ended: VICTORY, turn 328`,
    and play goes on; a war after that was still recorded.
21. **No assertion** from the new code in a Debug DLL, in particular none
    from UWAI when a war is declared. Seen: none in a whole game of 32
    wars.
22. **The console check's file lines** in the Buildkite log of both
    builders (search for `file `). Seen in #46: every line as expected.
