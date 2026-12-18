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
on the host and compiled with MSVC 7.1
([Buildkite #43](#msvc-71-buildkite-43)); it has not been seen in a game
yet.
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
  `.sql` file is read. Two tables so far: the game, and who takes part in it,
  colonies with their parent and generation. The schema is a list of
  versioned steps, so that a later DLL can load an older save and upgrade
  it.
- **A bad or missing image never fails a load.** The game continues without
  a database.
- **The cross-save file is designed here and not built yet.** Nothing is
  written outside the savegame in Round 1.
- **The savegame format is now `uiFlag` 29**, on top of the flag-28 base of
  AdvCiv 1.14. A branch that is still at flag 27 needs the flag-28 change
  before this one.

## The design

One manager (`DB`), one connection, two databases with different jobs:

| | Per-game database | Cross-save archive (Round 2) |
|---|---|---|
| Where | In memory (`main`); its image is in the savegame | One file, `My Games\<mod>\CvGameDatabase.sqlite` |
| Who reads it | Game rules and AI, at any time | Screens at any time; the game only at the two moments below |
| When written | During play, by `CvSQLCommand` opcodes | Once per game, at its first ending |
| Same on all machines | Yes, by construction | No, and it does not need to be |

The archive touches a game exactly twice, attached to the connection as
schema `archive` and detached again (E10 measured that this leaves the
per-game image untouched):

1. **Game start, seed.** Rows about this game's leaders are copied from the
   archive into the per-game database. From then on the AI reads only the
   per-game database. Memories are fixed when the world is created:
   finishing another game in between does not change a running one.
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
| Lift the ASCII rule for command text | Round 4. Round 1 stores XML type keys and a hexadecimal ID, which are ASCII. |
| Natural keys: game ID plus XML type keys | Yes, in the archive. Inside one game, integer participant IDs. |
| `ATTACH` and UPSERT for the merge; `VACUUM` only outside play | Round 2. |

## Round 1: what the code does

### Tables

[`CvGameDatabaseSchema.h`](../CvGameCoreDLL/CvGameDatabaseSchema.h),
`SQL_SCHEMA_VERSION` 1. Both tables are `STRICT`.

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
  `tests/test_sqlite_savegame.py` holds a hash of the steps of version 1 and
  fails if they change.
- **A change is a new step with a new version**: `CREATE TABLE`,
  `CREATE INDEX`, or `ALTER TABLE ... ADD COLUMN` with a `DEFAULT` or
  allowing `NULL`, because rows of older games have no value for it. For
  example, an `iSeason` stamped at game start does not exist for games begun
  under version 1.
- The root pages of the tables are not compared: an upgraded image can have
  its new table elsewhere than a new database has it.

The test builds a second binary with an invented version 2 (a column and a
table) and checks both directions: a version-1 save loads into it, is
upgraded and can be played on, and the version-1 binary refuses the
version-2 save and reads the rest of the savegame correctly.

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
- **Whether the Dawn of Man screen covers the messages is not known.** They
  are in the Event Log in any case.
- **The messages are saved with the game**, like every event message: news
  for two turns, a problem (and anything shown during Auto Play) for 100.
  The Event Log of a loaded game can therefore list older `SQLite` lines
  that name another DLL. The lines that count are the ones that appear after
  the game has started or loaded.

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

- **Round 2, archive, single player.** Archive schema and version. Merge at
  the first ending, hooked in `CvGame::setWinner`, because AI Auto Play goes
  straight to `GAMESTATE_EXTENDED` and never passes `GAMESTATE_OVER`; also
  where a game ends without a winner. Seed at game start with every archive
  row that involves at least one starting leader, so that the founders know
  a colony's leader. Tables and opcodes for wars and diplomacy between
  participants. `iSeason` stamped on the game from the archive.
  `getLocationForFile` loses the `-MP_` suffix.
- **Round 3, multiplayer.** First, two machines in a real game:
  `CvNetSQLCommand` delivery, order and size. Then the host makes the game ID
  and sends its seed rows as opcodes (`registerInDatabase` makes the ID on
  the local machine today, which is right only for single player); the
  digest goes into `calculateSyncChecksum`; hotseat and PBEM.
- **Round 4, consumers.** AI recollection, Mastery Victory, season scoring,
  screens. Real UTF-8 for player names, and the end of the ASCII rule.

## Verification

| Evidence | What it establishes |
|---|---|
| `python3 tests/test_sqlite_savegame.py` | The DLL's manager, commands and record functions, compiled as C++03 without the example commands. Game row, participants, colonies over three generations, a reused slot, refused parents. Save, quit, load and continue at four points gives the same rows, digest and image as the game that was never saved. 33 kinds of image that must not be used are refused with the expected reason (out of memory and a larger image than this DLL takes among them), the game then has no database, and the stream is read to the right position. 400 damaged images with a matching hash are refused or usable. A second binary with an invented schema version 2 upgrades a version-1 save, and the version-1 binary refuses the version-2 save; a third, whose version-2 step fails on the rows of that save, ends without a database. The values in the `saved` and `loaded` log lines equal the image size, hash, counter and digest. A participant that cannot be recorded makes the game give up its database. The production files also pass a strict compile that imitates a Release build (assertions compiled away; sign comparisons, unused variables and functions as errors). `CvGame::registerInDatabase` and `recordParticipant`, cut out of `CvGame.cpp`, run against stand-ins for players, infos and the clock. Static rules for the schema, the commands and the reads. Since December 18: `CvGame::showDatabaseStatus`, cut out likewise, against a stand-in for the screen. What the player is told for each event, of which kind and in which colour; that news waits eight updates and while the screen cannot show it, the game is not set up, it is not the human's turn, the player is an AI, the game is not single player, or a Rise & Fall game is in Auto Play; that it is a major event during Auto Play; that showing it makes no call to SQLite; SQLite's result code after a schema that does not install; the image's size and hash in `savegame read`. The stand-in records every message: what the real `addMessage` and the EXE do with one is not tested. |
| The same with `SQLITE_TEST_SANITIZE=1` | Clean under AddressSanitizer and UBSan, including every refusal path but `probe failed` (which needs a failing `sqlite3_open_v2` without a memory shortage). Any UBSan report ends the run (`-fno-sanitize-recover=undefined`, now also in the wrappers and net-command tests). |
| `tests/test_sqlite_wrappers.py`, `test_sqlite_net_command.py`, `test_sqlite_serialize.py` | Adapted to the in-memory manager. E5 of the serialization experiments now runs through `saveImage` and `loadImage`. The tests of the schema file, its bootstrap installer and its authorizer went with that code. |
| Deliberate breakages | 34, each in a copy of the code, and each made a test fail at the assertion meant for it: the hash, the encoding and page-count fields of the header, the schema and version comparisons, the upgrade of an older save, the version it starts from and a failed upgrade, `integrity_check`, `foreign_key_check`, consuming a refused image (also when there is no memory for it, and when it is larger than this DLL takes), the size limit after a load, counter and digest, the numbers in the log line, saving inside a transaction, the one-time reload, the page size, the game type (twice), the parent rules, registration order and repetition, giving up the database, the Auto Play human, the start turn, minor civs and barbarians, the generation, a command naming a missing table, and the example code outside its `#ifdef`. Another 72 for the status code of December 18, each failing a test: every kind of event shown as the wrong kind or not at all, each condition of the wait, a save taking the place of news that is waiting, a later save by another thread, news taking the place of a waiting problem, the next game inheriting what was waiting, the two lines, the colour, the thread comparison, the error code and which error wins, the image of a state event, markup in a game ID, the debugger's copy, the build stamp and the assertion flag. Not covered by any assertion, because the host cannot make them fail: a connection that does not open or cannot be configured, an image that cannot be made, a size limit that cannot be set, and a database that gives no image at a save. |
| MSVC 7.1: [Buildkite #40](#msvc-71-buildkite-40), Release and Debug | Every file of Round 1 compiles and links with VC++ 2003, 0 warnings and 0 errors under `/W4 /WX`, without `SQL_EXAMPLE_COMMANDS`. This says nothing about behaviour in the game. The status code of December 18 is not in that build. |
| MSVC 7.1: [Buildkite #43](#msvc-71-buildkite-43), Release and Debug | The status code of December 18 compiles and links with VC++ 2003, 0 warnings and 0 errors under `/W4 /WX`. |
| A running game | [First run](#first-run-in-the-game-december-18-2026), with the DLL of Buildkite #40: new game, saves, load. The status messages of December 18 have not been seen in a game yet. |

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
2. **Save, then load that save.** Seen, for a load from the main menu: the
   `loaded` line has the same image size and hash as the `saved` line, and
   the same row counts. Still to see: a load from inside a running game, and
   a quick save and quick load.
3. **The thread.** Seen so far: one thread for everything. Every line names
   the thread that runs the call and the thread that opened the database. If
   `saved` lines name another thread, an assertion also fires once in a
   debug build. SQLite is built with `SQLITE_THREADSAFE=0`; whether that is
   safe then depends on whether the game keeps running while the EXE writes
   a save.
4. **The messages on screen**, with `NoEventMessages = 0`: two lines after
   a new game has begun (possibly under the Dawn of Man screen; they are in
   the Event Log too), two after a load, and two at the next save after
   those have been shown. AdvCiv's own "Saving Game..." line at a save by
   hand shows that event messages are drawn at all.
5. **A colony.** After `splitEmpire`, the next `saved` line has one more
   participant.
6. **Regenerate Map** on turn 0: `new database` and `game registered` again.
7. **A savegame from before this change:** it loads, with a
   `new database` line, then `loaded a savegame from before the database`,
   and the next `saved` line says `saved without a database`.
8. **A network or hotseat game:** `no database in this kind of game`,
   `saved without a database` and, after a load,
   `loaded without a database`; never `new database`.
9. **A single-player save loaded through Hot Seat or Direct IP:** `loaded`,
   then `saved without a database` with another game type.
10. **AI Auto Play from turn 0** (an AI Survivor game): the human's row still
   has `bHumanAtJoin` 1. This needs a look at the image with a database browser
   after cutting it out of a save; Round 2's export will make that easier.
