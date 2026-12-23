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

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
**Round 2, stage 2, Build A** (December 21, 2026) is everything that writes
the cross-save file: per-game schema version 3, which records what the file
is to hold of a game, and
[the archive file](#round-2-stage-2-the-archive-file-build-a-and-build-b)
itself, `Documents\My Games\CvGameArchive\CvGameArchive.sqlite`, into which
a single-player game is written when its ending is recorded. **It has been
tested on the host** (eight test drivers, five of them also with
AddressSanitizer and UBSan, and more than 1,100 deliberate breakages:
[verification](#verification)) **and compiled with MSVC 7.1
([Buildkite #47](#msvc-71-buildkite-47)), and has run in the game: two
games, one retired and one won under AI Auto Play, went into the archive
file that the DLL made on Windows, and their record hashes were computed
anew from an export of the file and match
([fourth run](#fourth-run-in-the-game-reported-december-22-2026)). Two more games
followed; a write that another program hindered was refused without harm,
and a game that ended twice kept one record
([fifth run](#fifth-run-in-the-game-reported-december-23-2026)).
A death was recorded, a game was archived when its savegame was loaded, and
the record hashes of all five games in the file match
([sixth run](#sixth-run-in-the-game-reported-december-23-2026)).
A sixth game, archived on a 29 February, showed that the game's thread
computes with single precision
([seventh run](#seventh-run-in-the-game-reported-december-23-2026)).**
[What to check in the game: Build A](#what-to-check-in-the-game-build-a)
lists what has been seen there and what has not, a savegame of the DLL of
#46 among the latter. Build B, the seed that a new game takes
from the file, is planned and not built; its open points were
[decided on December 23, 2026](#what-waits-for-build-b).
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

Background: [SQLiteSerialization.md](SQLiteSerialization.md) (experiments E1
to E12 and the rules for a save hook) and
[SQLiteNetMessage.md](SQLiteNetMessage.md) (commands and their opcodes).

## Summary

**December 22, 2026 · SQLiteSerialize-ChatGPT.** [Schema 4 and revival](SQLiteRevival.md)
supersede the Build A behavior in gaps 13 and 23. The Build A sections
below describe the original version 3 implementation and its tests.
The [session fix for gap 24](SQLiteRegeneratedSessions.md) also applies
to newly regenerated maps on this branch, without a format change.

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
- **Each game has its own database, in memory, and its image is part of the
  savegame.** Loading a save brings back the database as it was at that
  save. There is no per-game file, and no `-MP_<name>` file.
- **Single player only.** Network, hotseat and PBEM games have no database
  yet. A savegame from before this change loads as before and gets none.
- **The schema is compiled into the DLL**
  ([`CvGameDatabaseSchema.h`](../CvGameCoreDLL/CvGameDatabaseSchema.h)); no
  `.sql` file is read. It is a list of versioned steps, so that a later DLL
  can load an older save and upgrade it. Version 4 keeps all sixteen
  tables and adds `LastCityLoss.iEliminationsBefore`. Versions 1 and 2 have
  the game, who takes part in it (colonies
  with their parent and generation), the wars between them with what each
  war was worth to either side according to UWAI, and how the game ended.
  [Version 3](#per-game-schema-version-3-the-twelve-tables-build-a-step-a5)
  adds how the game was set up (settings, options, victories), what each
  participant is called, its leader head and personality and who plays it,
  with every change of these, the first contact of each pair of
  participants, whom the two utilities of a war are about, each death with
  its cause, what each participant had when the game ended, and each upgrade
  of the savegame from an older version.
- **Text in a command is UTF-8** since December 21, 2026: well-formed,
  without a NUL, at most 127 bytes a value and 255 a command, and at most
  two text values a command
  ([step A4](#utf-8-text-in-commands-build-a-step-a4)). Until then it had to
  be ASCII.
- **A bad or missing image never fails a load.** The game continues without
  a database.
- **The cross-save file is written** (and, since Build B, read once by
  each new game). Since December 21, 2026 (Build A) a single-player game writes its
  record into `Documents\My Games\CvGameArchive\CvGameArchive.sqlite` when
  its ending is recorded, unless `SQL_ARCHIVE_WRITE` is 0
  ([the call](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13)),
  and an ended game that is not in the file gets a second chance whenever
  one of its savegames is loaded
  ([step A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14)).
  The file keeps one record per game, the first that reaches it, and each
  record carries a hash of its rows. A database browser opens the file.
  After its ending a game records nothing more. This is stage 2 of Round 2:
  [the archive file](#round-2-stage-2-the-archive-file-build-a-and-build-b)
  has what XANA decided, what Build A has built of it, and what waits for
  Build B (the seed that a new game takes from the file).
- **A new game takes a seed from the file** since December 23, 2026
  (Build B): a summary of past games, copied into its own database when it
  is set up and kept in its savegames
  ([the tables](#per-game-schema-version-5-the-tables-of-the-seed-build-b-step-b4),
  [the reader](#the-reader-of-the-seed-build-b-step-b6),
  [the call](#a-new-game-asks-for-its-seed-build-b-step-b7)). Its rows
  about leaders and pairs come from the games with the new game's own
  series and season
  ([the scope](#the-seed-is-of-the-games-own-series-and-season-build-b-step-b10)).
  Per-game schema version 6. Nothing acts on it yet. With
  `SQL_DEBUG_EXPORT` the game's database can be looked at in a file
  ([the debug copy](#the-debug-copy-build-b-step-b8)). Tested on the host;
  compiled with MSVC 7.1
  ([Buildkite #52](#msvc-71-buildkite-52) and
  [#53](#msvc-71-buildkite-53)); not seen in a game.
- **Build A is tested on the host, compiled with MSVC 7.1**
  ([Buildkite #47](#msvc-71-buildkite-47)) **and has run in the game**
  ([fourth run](#fourth-run-in-the-game-reported-december-22-2026)), as
  Round 1 and stage 1 of Round 2 have.
- **The savegame format is `uiFlag` 29**, on top of the flag-28 base of
  AdvCiv 1.14; Build A does not change it (the schema version is inside the
  image). A branch that is still at flag 27 needs the flag-28 change
  before this one.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

## The design

One manager (`DB`), one connection for the game, two databases with
different jobs:

| | Per-game database | Cross-save archive (Round 2, stage 2) |
|---|---|---|
| Where | In memory (`main`); its image is in the savegame | One file, `My Games\CvGameArchive\CvGameArchive.sqlite` |
| Who reads it | Game rules and AI, at any time | Screens at any time; the game only at the two moments below |
| When written | During play, by `CvSQLCommand` opcodes | Once per game, at its first ending |
| Same on all machines | Yes, by construction | No, and it does not need to be |

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
The archive touches a game twice, and a third time only to repeat a write
that failed
([the second chance](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14)).
Of the two moments below, the second is built (Build A) and the first is
planned (Build B).
(The first plan attached the file to the game's connection as schema
`archive`. As built, the work is done by a second connection that lives for
the length of the copy: it opens the file and receives a copy of the game's
image, so that nothing that goes wrong with a file can leave the game's own
connection inside a transaction. See
[the archive file](#the-archive-file-build-a-step-a12).)

1. **Game start, seed (Build B, not built).** Rows about past games are
   copied from the archive into the per-game database. From then on the AI
   reads only the per-game database. Memories are fixed when the world is
   created: finishing another game in between does not change a running
   one. (As decided for stage 2, the rows are a summary, not copies of past
   games: one row per leader seen in the archive's window, whether or not
   that leader is in this game, and one per pair of leaders observed there:
   [the decisions](#decisions-of-december-21-2026).)
2. **First ending, merge (Build A).** The game's records are copied into
   the archive in one transaction. The game's own row goes first, and its
   game ID is unique in the file: if the file has the ID already, nothing is
   written, so a later ending of the same game (a reload and another
   ending) adds nothing. After its ending a game records nothing more, so
   extended play adds nothing either.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

Why it is built this way:

| Idea | Decision |
|---|---|
| A file per multiplayer game, named by game name or by seed | No per-game file at all. Seeds are not an identity: advc.027b reuses them to reproduce a game. The game ID is made once and stored in the per-game database, so it is in every save. |
| `m_iNumSessions` as part of row keys | Not a key. A reload restores the database of that save, so the rows of an abandoned branch vanish with it, as units do; no timeline or occurrence IDs are needed. Two branches from one save also have the same count. Round 2 stores it once, at the ending, as `iSessions` for scoring. |
| A second `CvDatabaseManager` in `CvGame` | One manager. `SQLiteStatement` and `SQLiteTransaction` are bound to `DB`, and the merge is one `INSERT ... SELECT` across an attached schema. (As built in stage 2: the manager opens a second connection for the file, attaches a copy of the game's image to it, and copies with one `INSERT ... SELECT` per table.) |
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
| Lift the ASCII rule for command text | Round 4 at first; moved to Round 2, stage 2 by the decisions of December 21, 2026, and done there ([step A4](#utf-8-text-in-commands-build-a-step-a4)). Round 1 stores XML type keys and a hexadecimal ID, which are ASCII. |
| Natural keys: game ID plus XML type keys | Yes, in the archive: the game ID is unique there, and leaders and civilizations are type keys. Inside one game, integer participant IDs; the archive keeps them beside its own number of the game. |
| `ATTACH` and UPSERT for the merge; `VACUUM` only outside play | Round 2, stage 2: the game's image is attached to the archive's connection. No UPSERT: the game's row is written first, and a game that the file has is left as it is. No `VACUUM`. |

## Round 1: what the code does

### Tables

[`CvGameDatabaseSchema.h`](../CvGameCoreDLL/CvGameDatabaseSchema.h). These
are the two tables of schema version 1; version 2 adds
[two more](#tables-of-version-2), and version 3
[twelve](#per-game-schema-version-3-the-twelve-tables-build-a-step-a5). All
tables are `STRICT`.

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
  player switch, a human who retires). Since schema version 3 table
  `ParticipantControl` has a row for each change of who plays a participant
  ([step A6](#settings-names-personality-and-control-build-a-step-a6)), and
  `ParticipantEnd.bAutoPlay` says whether AI Auto Play ran it when the game
  ended.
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
  `tests/test_sqlite_savegame.py` holds a hash of the steps of each
  version (1, 2 and 3) and fails if they change.
- **A change is a new step with a new version**: `CREATE TABLE`,
  `CREATE INDEX`, or `ALTER TABLE ... ADD COLUMN` with a `DEFAULT` or
  allowing `NULL`, because rows of older games have no value for it. For
  example, an `iSeason` stamped at game start does not exist for games begun
  under version 1. (Version 3 is twelve `CREATE TABLE` steps and no
  `ALTER TABLE`: what is new has tables of its own, so that a missing row
  means "not recorded".)
- The root pages of the tables are not compared: an upgraded image can have
  its new table elsewhere than a new database has it.

The test builds a second binary with an invented next version (a column and
a table) and checks both directions: a save of the DLL's version loads into
it, is upgraded and can be played on, and the DLL's own binary refuses that
binary's save and reads the rest of the savegame correctly. Since version 2
it also builds an image from the steps of each earlier version, with a game
and its participants in it, and checks that the DLL loads it, upgrades it,
keeps its rows, counter and digest, and plays on. Since version 3 one of
these images is a game of version 2 that has ended and was played on (a war
that is over, one that was running at the ending, a colony of extended play
with a war of its own).

### When things happen

| Moment | Code | What happens |
|---|---|---|
| A game is set up or a save is about to be read | `CvGame::reset` → `DB.reset()` | A new, empty database with the schema, if the game is single player (`CvInitCore::getType` is `GAME_SP_NEW`, `GAME_SP_SCENARIO` or `GAME_SP_LOAD`). Page size 1024, UTF-8, foreign keys on, size limit 16 MiB. It is serialized and deserialized once, so that it is of the "loaded" kind from its first statement (rule 3). |
| Setup of a new game is complete | `CvGame::setFinalInitialized(true)` → `registerInDatabase` | The `Game` row, then a `Participant` row for each major civ alive, in slot order. Not earlier: players are initialized after `CvGame::init`, and True Starts and advc.250c can still change leaders, civilizations and the start turn in `setInitialItems`. Since schema version 3 each participant also gets its names, its first personality row and, unless the AI plays it, its first control row; then come the settings and the contacts that the setup has made ([step A6](#settings-names-personality-and-control-build-a-step-a6), [step A8](#first-contacts-build-a-step-a8)). Only a game that is running is registered (next row). |
| Regenerate Map | `CvGame::regenerateMap` | The database is reset; the game is registered again at the end, under a new ID. Not in a game that has ended and is played on: `regenerateMap` leaves the game's state as it is, a game that is not running records nothing, and so it is not registered either. The database stays valid and empty for the rest of that game, and the log has one line, `not registered: the game is not running`. |
| A player joins a running game (a colony, or one added by Python) | `CvPlayer::initInGame` → `CvGame::recordParticipant` | A `Participant` row, since schema version 3 with its names and first rows as above. Only while the game is recording: a colony of extended play gets no row ([step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11)). |
| A colony gets its parent | `CvPlayer::setParent` | The row gets `iParentParticipantID` and `iGeneration`. |
| Save | `CvGame::write` → `DB.saveImage` | The section below, as the last thing that `CvGame` writes. |
| Load | `CvGame::read` → `DB.loadImage` | The image replaces the empty database, if it passes the checks. A save with `uiFlag` below 29 has no section: no database for that game. |
| A savegame has been read | `CvGame::onAllGameDataRead`, after its line `savegame read` → `completeDatabase`, then `archiveIfEnded` | Since schema version 3: a savegame of an older version gets what it lacks ([step A7](#an-older-savegame-is-completed-when-it-is-loaded-build-a-step-a7)), and an ended game that the archive file lacks is written into it ([step A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14)). |

All writes are `CvSQLCommand`s run with `execute()` from code that every
machine runs (`SQLCOMMAND_GAME_REGISTER`, `PARTICIPANT_ADD`,
`PARTICIPANT_SET_PARENT`). None of the three may arrive from the network.

**If a participant's row cannot be written** after the game has been
registered (the database is full, or a leader or civilization key is not
well-formed UTF-8 or has more than 127 bytes), the game gives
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
in its row. (Since schema version 3 a changed leader has a row in
`ParticipantPersonality`; a changed civilization stops that player's
personality and control rows: [known gaps of Build A](#known-gaps-of-build-a).)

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
They cannot tell changed rows from real ones: of the 321 distinct damaged
images with a recomputed hash in the test, 195 are accepted, and then used
without an error (as the test counts them with the sixteen tables of schema
version 3; with the two tables of Round 1 they were 341 and 223). Most of
those have damage in bytes that SQLite does not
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
is larger: it has two more tables. Since schema version 3 it has twelve
more and 28672 bytes; the row counts in the line stay these three.)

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

(Messages of the DLL of Round 1. With the DLL of Build A the first line
says `schema 3`, and a registration of 18 civs takes 66 commands or more:
[step A6](#settings-names-personality-and-control-build-a-step-a6).)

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
| `given up:` and one of fifteen more texts. Four end in `could not be written`: `the game's settings`, `a participant's names`, `a participant's personality`, `a participant's control`. Eleven end in `could not be recorded`: `the upgrade of the savegame`, `a war`, `a war's utility`, `a war's evaluation`, `a war's end`, `a war's loser`, `the game's ending`, `a contact`, `the loss of a last city`, `an elimination`, `a participant's end` | Problem: a command that writes the game's history failed although everything it needs was there, and the game has given up its database (`CvGame::giveUpHistory`). With SQLite's code. |
| `savegame read` | Log only. It gives the game type at the end of reading. |
| `not registered: the game is not running` | Log only: Regenerate Map in a game that has ended. The screen keeps the news of the reset, `new database`, whose line says `game not registered yet, 0 participants`. |
| `savegame of schema version N completed` | Log only: a savegame of an older schema version has got what it lacked ([step A7](#an-older-savegame-is-completed-when-it-is-loaded-build-a-step-a7)). |
| `war N: ...`, `war N ended: ...`, `war N: lost by team V`, `contact: ...`, `personality N: ...`, `control N: ...`, `last city: ...`, `elimination N: ...` | Log only: the game's history as it is recorded, one line per row. |
| `game ended: KIND, turn T` | Log only since Build A (in stage 1 it was news). The line that follows begins with it and is the one for the screen. |
| `game ended: KIND, turn T; archived`, `...; archived before`, `loaded an ended game; archived` | News: the archive file has the game ([step A13](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13), [step A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14)). |
| `loaded an ended game; archived before` | Log only: the ordinary case at the load of an ended game. |
| `game ended: KIND, turn T; NOT archived: REASON`, `loaded an ended game; NOT archived: REASON` | Problem, with SQLite's code where SQLite was the cause ([the reasons](#every-not-archived-reason-and-what-to-do-about-it)). |
| `game ended: KIND, turn T; not archived: SQL_ARCHIVE_WRITE is 0`, `loaded an ended game; not archived: SQL_ARCHIVE_WRITE is 0` | Log only: this installation writes no archive. |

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

XANA: 2026-12-20 (Claude). Schema version 2. Everything in this stage is
inside the savegame's database; stage 1 writes no file.

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
Build A of stage 2 (December 21, 2026) changed four things that this
section describes, and each passage says so where it stands. The game
records only while it is running and stops at its ending; stage 1 went on
recording in extended play. A war's line in the log names whom its two
utilities are about. The ending's own line is for the log only, and the
line of the archive takes its place on screen. And a game is written to a
file when it ends. The record of the
[third run](#third-run-in-the-game-reported-december-21-2026) and the check
items 11 to 22 are of the DLL of #46 and stay as they were written.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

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

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
`bExtended` is 1 if the game's first new state was `GAMESTATE_EXTENDED`: the
turn limit without a winner while AI Auto Play runs, or Autorun. **A victory
under AI Auto Play is 0.** The Auto Play script switches Auto Play off in
the victory event, before `CvGame::setWinner` chooses the state, so the game
is over and the player gets the victory screen. `bExtended` does not mark
games of Auto Play; `ParticipantEnd.bAutoPlay` does. (Until December 21,
2026 this paragraph said 1 for any ending during AI Auto Play. The final
review of Build A read the order of the calls, and the third run fits it:
the war that was declared by hand right after its victory had no value for
the human's side.) `iSessions` is one plus the number of loads along the
game's save history. In Build A a regenerated map inherited the discarded
map's count ([item 24](#known-gaps-of-build-a)). On this branch a new
single-player game [restarts at one](SQLiteRegeneratedSessions.md).
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

Team numbers are slots of one game, like `Participant.iPlayerID`. They serve
to find the open war of two teams when it ends, and do not go into the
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
| The game ends for the first time | `CvGame::setGameState`, after `m_eGameState = eNewValue;` → `CvGame::recordEnding` | The `GameEnd` row. Since Build A `CvGame::recordFinalStandings` comes first (the deaths that the game has not confirmed, and a row of `ParticipantEnd` for each participant: [step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11)), and the write to the archive file follows ([step A13](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13)). |

- **The game is "recording"** (`CvGame::isRecordingHistory`) when it has a
  database, its setup is through (final initialized), it has its `Game`
  row, it has no ending on record, and it is running
  (`getGameState() == GAMESTATE_ON`). Not during the setup: barbarians and
  minor civs declare their wars then, and a scenario's wars are not
  declarations of this game. And not after the ending: the last two
  conditions came with Build A. Stage 1 asked the first three only and went
  on recording in extended play. The state is asked besides the row of the
  ending because a savegame of a game that had ended before endings were
  recorded (schema version 1) has no such row. The functions that write the
  ending itself ask `CvGame::isAwaitingEnding`, which is the same without
  the state: `setGameState` has changed the state by the time it calls
  them.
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
  nothing to `GameEnd` and, since Build A, nothing at all. Loading a
  savegame does not pass the setter, so a savegame that is already over is
  never recorded.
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
run them without a team class. (Build A adds fourteen commands, 22 in all,
and none of them may arrive from the network either.)

**If one of these rows cannot be written** although everything it needs is
there (the database is full, or there is no memory), the game gives up its
database, as it does for a participant (`CvGame::giveUpHistory`): a history
with a hole is not carried on, and will not be handed to the archive. The
ordinary cases write nothing and fail nothing: a side without a participant,
a war that the database does not know, a second ending.

### In the log

Wars are lines for `sqlite.log` and the debugger only. In stage 1 the ending
was news for the screen as well. Since Build A the ending's own line is for
the log only, and the screen gets the line that follows it, which begins
with it and says what became of the game's record:
`game ended: VICTORY, turn 210; archived`
([step A13](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13)).

```text
war 3: slot 2 on 5, turn 87, DIRECT TOTAL, utility 37|none: thread 3376 (...), rows Game|Participant|War 1|18|4, SQLite error 0
war 3 ended: turn 120, CAPITULATION: thread 3376 (...)
war 3: lost by team 5: thread 3376 (...)
war 4 ended: turn 131, ELIMINATION, lost by team 7: thread 3376 (...)
game ended: VICTORY, turn 210: thread 3376 (...)
```

`utility 37|none` is the declarer's and the target's value. The log line
takes 160 characters of an event's text now (the screen's text keeps 60).

Since Build A a war that has a value on either side also says whom the two
values are about, after the values: ` against slot N`, the slot of the
leader of the team that the declarer was weighed against. That is the
target's own leader, or the leader of its master if the target is a vassal.
The host test has turn 287 of the third run as a game of this DLL:
`war 0: slot 4 on 17, turn 287, DIRECT DOGPILE, utility 20|-61 against slot 6`
(17 was the vassal of 6). A war without a value has no such part
([step A9](#the-evaluation-record-of-a-war-build-a-step-a9)).

The line `no database in this kind of game ... game type -1`, which appeared
just before every load in the second run, comes from the EXE: it resets the
game before it loads another one, with no game type set. It now reads
`no game is set up: no database` and is not shown on screen.

### Known gaps of stage 1

1. Wars against barbarians and minor civs are not recorded.
2. Wars that exist when the game is registered (a scenario's wars, Always
   War contact during the setup) have no row. (Since Build A the contact
   row of such a pair says so: `Contact.bInheritedWar` is 1.)
3. A game begun under schema version 1: the wars that were running when it
   was upgraded have no row. (Since Build A: `bInheritedWar`, as in 2, on
   the contact rows that the upgrade to version 3 writes.)
4. Teams of several players: the row names the leader of the moment.
5. A declaration that hits a vassal first: the `DIRECT` row and the two
   utilities (computed against the master) are on the vassal's row; the
   master's war follows as `QUEUED` or `FOLLOWER` without a utility.
   (Since Build A table `WarEvaluation` names the master's leader as the
   one that the two utilities are about. Rows of the DLL of #46 have no
   such record.)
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
    and the first ending is final. (Since Build A the conqueror is on
    record all the same: the human's row in table `Elimination` has the
    cause `CONQUERED` and names it as the taker of the last city. The
    ending stays `DEFEAT` without a winner.)
11. On screen, the ending's news needs a turn of the human player. A
    defeated human sees it only in `sqlite.log`. (Since Build A the news is
    the archive's line; the same holds for it.)
12. Answered by the
    [third run](#third-run-in-the-game-reported-december-21-2026): the EXE
    does not call the exported `setGameState` when a game is left through
    the menu. Leaving writes no ending, so a game that is left without one
    has none. Seen once. (Before that run this gap read: not known, and if
    it did, leaving would be recorded as an ending of the kind `OTHER`.)

### The console check opens a file

`BuildSQLite/check-file.h`, called by `check35x.c`, which both Windows
builders run. The game's database lives in memory, and so did everything in
the console check: until Buildkite #46 no build of this library had ever
opened a file. The archive of stage 2 is one. The section makes a small
database file beside the executable and runs what the archive needs: a file name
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
calls and no build of this library had run on a file: the first 100 bytes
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
timeout waits. After step A10, 54 lines began with `file ` (23 in #46; 49
with step A1,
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
longer says that none of the lines decides the check. Until Buildkite #47
(below) the new lines had run on the host only.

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

<!-- XANA: 12-21-2026 Buildkite #47 (Claude) -->
**All 67 lines passed on both Windows builders**
([Buildkite #47](#msvc-71-buildkite-47), Release and Debug): 66 lines with
a result, each checked before the build went on, and the closing line
`file section finished: every line was checked`. 44 of them ran on Windows
for the first time. So SQLite as MSVC 7.1 built it does on a file what it
does on the host, in everything that the console check runs for stage 2.
Of that, the write of Build A uses the first 100 bytes read under another
connection's write lock and under its exclusive lock, triggers and views
switched off, a `UNIQUE` column, a foreign key of two columns,
`WITHOUT ROWID`, UTF-8 of 2, 3 and 4 bytes a character, the two halves of a
64-bit number and the shapes of the archive's statements. The reader that
Build B plans is to use an open without `CREATE`, `query_only` and the sums
by group. Two things the section runs and the archive as built does not ask
for: both forms of `ON CONFLICT`, which Build A has only in two commands of
the game's own database, in memory (`ContactAdd`, `LastCityLossSet`), and a
deferred foreign key, which no code of the DLL has (the archive writes the
winner by an `UPDATE` once its participant is there). And the check's own C
copy of the record hash's arithmetic, as this compiler built it, gives the
three published values of FNV-1a; the DLL's own copy was compiled, not run.

Four lines carry a value that no check fixes: the layer's name is one of
two and the folder's length is free, the clock gives whatever date and time
it is, the wait has to be half the timeout or more, and the system's number
for the failed open is only printed. Every other line is the same, byte for
byte, on both builders and on the host. The four came out so:

| Line | Release (`CIV4-BUILD-SYS2`) | Debug (`CIV4-BUILD-SYS`) | Host |
|---|---|---|---|
| `layer` | `win32`, a folder of 29 bytes | `win32`, a folder of 27 bytes | `unix`, a folder of 2 bytes (started as `./check35x`) |
| `clock` | `2026-12-21 19:00:05` | `2026-12-21 18:59:15` | the time of the run |
| `the wait for that answer`, with a busy timeout of 200 ms | 297 ms | 297 ms | 202 ms |
| `open without CREATE what is not there`: the system's number | 2 | 2 | 2 |

The folder is the configuration's own (`temp_files\Release\sqlite35x\` and
`temp_files\Debug\sqlite35x\`), and each clock is its builder's.

The wait is the first one of this code that a Windows machine has timed.
It is half as long again as the timeout because SQLite counts the sleeps
it asks for and Windows makes each of them longer: the eleven sleeps of
this wait add up to 200 ms, and rounded up to timer ticks of 15.6 ms they
come to 19 ticks, 297 ms (computed from `sqlite/main.c`; the tick itself
was not measured). The factor belongs to this short timeout. By the same
count, the 2 seconds that the archive's write waits for a holder of the
write lock come to about 2.3 seconds, and to less where the timer runs
finer (computed, not timed;
[the archive file](#the-archive-file-build-a-step-a12), item 2 of what is
known and accepted, has the longer case as an upper estimate). The check
still runs in the build's own folder and inside one process. The archive
file has been written in `Documents` since
([fourth run](#fourth-run-in-the-game-reported-december-22-2026));
a program that lets nobody else in makes the write fail with 14, as expected
([fifth run](#fifth-run-in-the-game-reported-december-23-2026)).
<!-- XANA: 12-21-2026 Buildkite #47 (Claude) -->

## Round 2, stage 2: the archive file (Build A and Build B)

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
Stage 2 is the cross-save file. It comes in two builds.

**Build A, everything that writes, is built** (December 21, 2026):
fourteen steps of code, A1 to A14, each a commit of its own, five
follow-ups from its reviews, and these docs (A15). It has passed eight host
test drivers, plain and with the sanitizers, and more than 1,100 deliberate
breakages ([verification](#verification)), and MSVC 7.1 has compiled it
([Buildkite #47](#msvc-71-buildkite-47): Release and Debug, 0 warnings and
0 errors). **It has run in the game since: the DLL made the file, wrote two
games into it, and both records are intact**
([fourth run](#fourth-run-in-the-game-reported-december-22-2026)).

| Step | What it brought | Described in |
|---|---|---|
| A1 | The console check's file lines are checks, and it makes the calls that stage 2 makes for the first time | [The console check opens a file](#the-console-check-opens-a-file) |
| A2 | The path of the file: a fixed folder, and why it failed | [The archive file's path](#the-archive-files-path-build-a-step-a2) |
| A3 | `runSchemaSteps` takes the step array and its length, so that the archive's steps run through it; no change of behaviour | (`CvDatabaseManager.cpp`) |
| A4 | Text in commands is UTF-8 | [UTF-8 text in commands](#utf-8-text-in-commands-build-a-step-a4) |
| A5 | Per-game schema version 3: twelve tables | [The twelve tables](#per-game-schema-version-3-the-twelve-tables-build-a-step-a5) |
| A6 | Settings, names, personality and control when a game registers, and at each change | [Settings, names, personality and control](#settings-names-personality-and-control-build-a-step-a6) |
| A7 | An older savegame is completed when it is loaded; a load that ends AI Auto Play gets its control row | [An older savegame is completed](#an-older-savegame-is-completed-when-it-is-loaded-build-a-step-a7) |
| A8 | First contacts between participants | [First contacts](#first-contacts-build-a-step-a8) |
| A9 | The evaluation record of a war | [The evaluation record of a war](#the-evaluation-record-of-a-war-build-a-step-a9) |
| A10 | Last cities and eliminations | [Last cities and eliminations](#last-cities-and-eliminations-build-a-step-a10) |
| A11 | The standings at the ending, and the stop after it | [The standings at the ending](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11) |
| A12 | The archive file: its tables, the write of a game, the record hash | [The archive file](#the-archive-file-build-a-step-a12) |
| A13 | The game is archived when its ending is recorded | [The game is archived](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13) |
| A14 | A second chance when an ended game is loaded | [A second chance](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14) |
| A15 | These docs, and the summary's queries for a database browser, which the archive test runs | [Known gaps of Build A](#known-gaps-of-build-a), [three queries](#what-a-new-game-would-receive-three-queries-for-a-database-browser), [what to check in the game: Build A](#what-to-check-in-the-game-build-a) |

<!-- XANA: 12-23-2026 Build B, steps B1 to B3 (Claude) -->
<!-- XANA: 12-23-2026 Build B, steps B4 to B9 (Claude) -->
**Build B, the seed, is built** (December 23, 2026): a new single-player
game copies a summary of past games from the file into its own database
when it is set up, and keeps it in its savegames. Its design was settled
that day ([what waits for Build B](#what-waits-for-build-b)). Nine steps,
each a commit of its own. It has passed twelve host test drivers, plain
and with the sanitizers, an independent review of its reader, which found
five defects that are repaired, and 104 deliberate breakages
([verification](#verification)). **MSVC 7.1 has compiled steps B1 to B9**
([Buildkite #52](#msvc-71-buildkite-52): Release and Debug, 0 warnings
and 0 errors, every line of the console check as expected) **and step
B10** ([Buildkite #53](#msvc-71-buildkite-53), the same). **Build B has
not run in a game.** Nothing in the DLL acts on the seed yet.
<!-- XANA: 12-23-2026 Build B, steps B4 to B9 (Claude) -->

| Step | What it brought | Described in |
|---|---|---|
| B0 | XANA's decisions of December 23, 2026 | [What waits for Build B](#what-waits-for-build-b) |
| B1 | The branch `SQLiteSerialize-ChatGPT`: per-game schema version 4 for losses of a last city across revivals, revived colonies among the living, the session count after Regenerate Map, a laboratory for Loop Mastery; and one fix that its review brought | [The branch is taken in](#the-branch-sqliteserialize-chatgpt-is-taken-in-build-b-step-b1) |
| B2 | The archive's time stamp from whole numbers; nine more checked lines of the console check, for what the seed's reader and the debug copy call | [Step A12](#the-archive-file-build-a-step-a12) (the time stamp), [the console check](#the-console-check-and-the-time-stamp-build-b-step-b2) |
| B3 | A civilization that is changed in place gets its own participant | [A changed civilization](#a-changed-civilization-gets-its-own-participant-build-b-step-b3) |
| B4 | Per-game schema version 5: the six tables of the seed | [The tables of the seed](#per-game-schema-version-5-the-tables-of-the-seed-build-b-step-b4) |
| B5 | Fourteen commands for the seed's rows, which are judged and written as a whole | [Judged and written as a whole](#the-seeds-rows-are-judged-and-written-as-a-whole-build-b-step-b5) |
| B6 | The reader, which sums the seed out of the archive file | [The reader of the seed](#the-reader-of-the-seed-build-b-step-b6) |
| B7 | A new game asks for its seed when it is set up; two XML entries | [A new game asks for its seed](#a-new-game-asks-for-its-seed-build-b-step-b7) |
| B8 | The debug copy of the game's database, for a database browser; one XML entry | [The debug copy](#the-debug-copy-build-b-step-b8) |
| B9 | These docs, the review and the breakages | [Known gaps of Build B](#known-gaps-of-build-b), [what to check in the game](#what-to-check-in-the-game-build-b) |
| B10 | The seed's leader rows and pairs are of the game's own series and season; per-game schema version 6; one XML entry | [The seed is of the game's own series and season](#the-seed-is-of-the-games-own-series-and-season-build-b-step-b10) |
<!-- XANA: 12-23-2026 Build B, steps B1 to B3 (Claude) -->

XANA settled the design questions on December 21, 2026, after the
[third run](#third-run-in-the-game-reported-december-21-2026). The table
below holds the answers and says which of them Build A has built. The
points that a review from outside raised later that day are decided too
([below](#raised-by-a-review-from-outside-on-december-21-2026-decided)),
and so are those of its second review, of the plan
([below](#a-second-review-from-outside-of-the-plan-december-21-2026)). A
first plan of that day, with a seed of whole records and the mod's own
folder, was reviewed before these decisions; what that review found and
still applies is listed after the table. The table, the findings and the two
reviews are kept as the record of why the build is as it is.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

Two things from [the design](#the-design) stay as they are. The archive is
opened by a second connection that lives for the length of one copy or one
read, and the game's own connection only hands out a copy of its image.
And whatever the rules or the AI read has to be in the savegame, so that a
reload gives the same game and, later, every machine of a network game
holds the same data: the seed (Build B) is therefore copied into the
per-game database once, when the game is set up, and the file is not read
again during play.

### Decisions of December 21, 2026

| Question | Decision | State |
|---|---|---|
| Where the file is | `Documents\My Games\CvGameArchive\CvGameArchive.sqlite`. A fixed folder that every mod carrying this code shares; the DLL creates it. (The first plan used the mod's own folder.) | Built: [step A2](#the-archive-files-path-build-a-step-a2); the folders are made by the write of [step A12](#the-archive-file-build-a-step-a12) |
| Telling mods apart in one file | Each game's record carries the mod ID (`SAVE_VERSION` of `GlobalDefines_advc.xml`, the number by which `CvReplayInfo` tells replays of different mods apart; 14223 in AdvCiv), the DLL's ruleset key (`SQL_RULESET_KEY`) and the mod's folder name. The seed takes only games whose mod ID and ruleset key both equal the running game's. | Built: the three values are in `GameSettings` ([step A6](#settings-names-personality-and-control-build-a-step-a6)) and in the file's table `Game` ([step A12](#the-archive-file-build-a-step-a12)). The seed's filter: Build B |
| Archive tables | Ordinary tables, not `STRICT`: a database browser with an SQLite older than 3.37 cannot open a file that has a `STRICT` table. The values are type-checked in the game's own `STRICT` tables before they are copied. | Built: [step A12](#the-archive-file-build-a-step-a12) |
| Game settings | Recorded when the game is set up and copied to the archive: what `CvReplayInfo` keeps (difficulty, world size, climate, sea level, start era, game speed, calendar, start year, map script name, map width and height, the enabled game options, the valid victories), plus the AI's difficulty, the turn limit, whether it is a scenario, and the number of major civs at the start. | Built: [step A6](#settings-names-personality-and-control-build-a-step-a6) |
| The settings' shape | One row with a column for each single setting, XML type keys for the types; the options and the victories as lists, one row each. | Built: [step A5](#per-game-schema-version-3-the-twelve-tables-build-a-step-a5), [step A6](#settings-names-personality-and-control-build-a-step-a6) |
| Text in commands | UTF-8 from this stage on: well-formed UTF-8 without a NUL, the byte limits (127 per value, 255 per command) unchanged. The map script name and the display names need it. This was a Round 4 item. | Built: [step A4](#utf-8-text-in-commands-build-a-step-a4) |
| Display names | Each participant also records the leader's name and the civ's short name, in the game's language at the time. For every slot, the human's included, the leader's name is the leader's XML name, not the name typed at setup. The XML keys stay what SQL and the AI match on. (For Round 3: text in the local language differs between the machines of a network game.) | Built: [step A6](#settings-names-personality-and-control-build-a-step-a6) |
| Older savegames | A savegame of schema version 2 gets its settings and names written when it is loaded and upgraded. | Built, also for a savegame of version 1: [step A7](#an-older-savegame-is-completed-when-it-is-loaded-build-a-step-a7) |
| At the ending | Each participant's score (`CvGame::getPlayerScore`), whether it is alive, and the leader of its team at that moment, so that every member of a winning team can be counted as a winner. For an eliminated participant the score it had when it died, because a dead player's score is 0 afterwards. No other number per participant. | Built: [step A10](#last-cities-and-eliminations-build-a-step-a10) (the score at a death), [step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11) |
| Eliminations | One row per death: the turn, who died, and a cause. `CONQUERED`: the last city was taken by conquest, with who took it (empty if not a major civ). `CEDED`: the last city left by culture flip, trade or a peace deal, with to whom. `OTHER`: no city change caused it. A civ that is brought back and dies again has two rows. A civ that has lost its last city but that the game has not yet declared dead when the game ends gets its row with the ending, marked as not confirmed ([second review](#a-second-review-from-outside-of-the-plan-december-21-2026), point 5). | Built: [step A10](#last-cities-and-eliminations-build-a-step-a10); the row that is not confirmed: [step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11) |
| AI Auto Play | A flag per participant at the ending: its slot is the human's and AI Auto Play is running it (`CvPlayer::isHumanDisabled`). `bHumanAtJoin` stays what was true at setup; the two together tell a leader that the AI played from one that a person played. The flag is taken just before the victory event is reported, because the Auto Play script switches Auto Play off in that event, before the ending is recorded ([second review](#a-second-review-from-outside-of-the-plan-december-21-2026), point 1). Besides the flag, each change of control gets a row with its turn: human, Auto Play or AI, written when Auto Play is switched on or off and when the human's seat passes to another civ. A reader can then tell how many turns a leader was played by a person. (First decided as "not marked". Changed the same day: the seed would otherwise count the human's slot of an Auto Play game as human-played, and that could not be corrected for games already archived.) | Built: the control rows in [step A6](#settings-names-personality-and-control-build-a-step-a6), the flag in [step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11). A load can be a change too: [step A7](#an-older-savegame-is-completed-when-it-is-loaded-build-a-step-a7) |
| After the ending | Nothing more is recorded. (Stage 1 goes on recording in extended play; that changes.) The database then holds the game exactly as it ended. Recording also needs a game whose state is "running", so that a savegame of a game that ended before it had a database records nothing in extended play. | Built: [step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11) |
| Which endings reach the archive | Every ending, `RETIRED` included, when it is recorded. The record says how the game ended. | Built: [step A13](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13) |
| A second ending after a reload | One record per game ID, and the first that reaches the archive stays. A later ending of the same game adds nothing. | Built: [step A12](#the-archive-file-build-a-step-a12) (the game's row is the gate), [step A13](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13) |
| A write that fails | A second chance only when a savegame of the ended game is loaded. No retry when the game is left or at later saves. | Built: [step A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14) |
| The seed | A summary, not whole records. Per-leader rows for every leader seen in the window, with AI-played and human-played participants apart (by who controlled them: `bHumanAtJoin`, the control rows and the Auto Play flag at the ending; Build B's plan says how they are read). Pair rows (leader A against leader B) for every pair observed in the window, so that a leader who joins a game late finds its history (first decided as "only between the leaders who start the new game", changed after the review from outside). Wars are counted separately for `DIRECT`, `HIRED` and the other causes, as declarer and as target; utilities as sums with their counts; wins, eliminations and conquests; the number of games per kind of ending. | Build B |
| The seed's window | The newest N archived games of the same mod ID and ruleset key. Every such game counts, whatever its ending and its settings. | Build B |
| XML, in `GlobalDefines_advc.xml` | `SQL_ARCHIVE_SEED_GAMES`, the N of the window: default 10, 0 for no seed, at most 1000, -1 for every archived game. `SQL_ARCHIVE_WRITE`: default 1; with 0 no folder is made and no file is written, and the seed still reads a file that exists. A missing entry means the default. | `SQL_ARCHIVE_WRITE`: built ([step A13](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13)). `SQL_ARCHIVE_SEED_GAMES`: Build B; the XML does not have the entry yet |
| Real-world time | None in the savegame. The archive notes when a game reached it. | Built: `szArchivedUTC` in [step A12](#the-archive-file-build-a-step-a12). Computed without floating point: Build B |
| Old games in the file | Never deleted by the DLL. | Built: the DLL has no statement that deletes from the file |
| Contact between civs | A row when two participants first meet: who, whom, the turn. A pair that met and stayed at peace can then be told from a pair that never met. A savegame of an older schema gets the contacts of its living civs when it is loaded, with the turns the game itself has kept (`CvTeam::getHasMetTurn`). A contact row that is written from existing state says so when the two are at war and the database has no row for that war (a scenario's wars, the wars of an upgraded savegame): such a pair did not "meet and stay at peace". | Built: [step A8](#first-contacts-build-a-step-a8) |
| Total and base utility | Each side of a war gets both. They are equal in this DLL, where nothing reads the archive. A DLL with an aspect that reads it stores the value without that aspect as the base (`UWAI::warUtilityNow` hands out both). | Built: [step A9](#the-evaluation-record-of-a-war-build-a-step-a9) |
| A vassal as the target | The war's record names whom the two utilities are about: the leader of the target's master, or the target itself. Rows written by the DLL of #46 have no such record and are not reinterpreted. | Built: [step A9](#the-evaluation-record-of-a-war-build-a-step-a9) |
| Leader and personality | Each participant records its personality's XML key when it joins (`CvPlayer::getPersonalityType`), and a row with the turn at each later change. `szLeaderKey` stays the leader head. Each of these rows also holds the leader head of that moment (a leader can be changed in place), and a war's evaluation record names the row that was in effect for each side when the war was weighed, since a turn number cannot order a declaration and a change on the same turn. | Built: [step A6](#settings-names-personality-and-control-build-a-step-a6), [step A9](#the-evaluation-record-of-a-war-build-a-step-a9) |
| Upgraded savegames | A row per upgrade: from which schema version, to which, on which turn. A reader can leave such a game out or count only what lies after the upgrade. | Built: [step A7](#an-older-savegame-is-completed-when-it-is-loaded-build-a-step-a7) |
| Series and season | Two text defines in `GlobalDefines_advc.xml`, `SQL_ARCHIVE_SERIES` and `SQL_ARCHIVE_SEASON`, stored with each game. Nothing reads them in stage 2. | Built: [step A6](#settings-names-personality-and-control-build-a-step-a6) |
| A record hash | Each archived game carries a hash over its recorded facts; the series and season labels are left out, so they can be edited. A later reader skips a game whose hash does not match. This shows accidents and casual edits; it is not a lock, because the recipe is public. The type and range checks of every reader are what keep the game safe. | Built: written and checked by [step A12](#the-archive-file-build-a-step-a12). The reader that skips a game: Build B |
| Delivery | Two builds. Build A is everything that writes: per-game schema version 3 (settings, names, personalities, contacts, the evaluation record, eliminations, scores, upgrade rows, the stop at the ending), the archive file with its record hash, the second chance on load. Build B, after A has run in a game and the file has been looked at in a database browser: the seed, with per-game schema version 4. | Build A is built; Build B is planned |

Measured for a game like the one of the third run (18 participants, 32
wars), before these decisions: a per-leader summary adds about 3 KB to a
savegame for any N, and per-leader plus per-pair rows 9 to 10 KB. Whole
records would have added 33 to 60 KB at N = 10 and 280 to 520 KB at
N = 100, which is why the seed is a summary. A game takes 4 to 5 KB in the
archive file without its settings, names and scores.

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
As built, with its settings, names, contacts, personalities, control rows,
evaluations, eliminations and standings, a game of 18 civs takes about
7.9 KB in the file ([sizes](#sizes-and-times-host-sqlite-3550)).

Decided by XANA while Build A was being built, on questions that the
implementers and their verifiers brought back:

| Question | Decision |
|---|---|
| A savegame that was written while AI Auto Play ran is loaded with a person playing. Is that a change of control for the record? | Yes. The load writes one control row, `HUMAN` with the savegame's turn. It is the one command that a load adds to a savegame of schema version 3 which lacks nothing ([step A7](#an-older-savegame-is-completed-when-it-is-loaded-build-a-step-a7)). |
| With `SQL_ARCHIVE_WRITE` 0, is the ending still told on screen? | No. The ending is in the log only, as built: two lines, and nothing on screen ([step A13](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13)). A commit that made it news was written and not taken. |
| A civilization that is changed in place (`CvPlayer::changeCiv`) stops that player's personality and control rows | A known gap of Build A ([known gaps](#known-gaps-of-build-a)). XANA decides again when Build B is planned. |
| The seed will live in a savegame, where it cannot be looked at | Build A's docs give the summary as statements for a database browser, written against the archive's own tables and run by the archive test ([three queries](#what-a-new-game-would-receive-three-queries-for-a-database-browser)). Build B gets a switch that writes the game's own database to a file beside the archive. |

<!-- XANA: 12-21-2026 Build A as built (Claude) -->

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
   them first, as it did for the file code in #46. (As built: no step of
   Build A uses `ALTER TABLE`, and every call and statement shape that it
   does use for the first time is a checked line of the console check; all
   of them passed on both builders in
   [Buildkite #47](#msvc-71-buildkite-47).)
5. **Reading an XML define without the assertion of `getDefineINT`** takes
   `GC.getDefinesVarSystem()->GetValue`, which needs
   `#include "FVariableSystem.h"` in `CvGame.cpp`. No host test would
   notice its absence, so a text assertion has to pin it. (As built: the
   DLL asks `GetVariable` and looks at the entry's type. `GetValue` asserts
   in a Debug build when the entry is of another type than the one asked
   for.)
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
database). Reviewed before any code as well (step A0 of the plan), each
by a designer and a skeptic who built and ran their parts in working copies
of their own: contacts; personalities, the evaluation record, upgrade rows
and the two labels; the archive's tables, its copy statements and the
record hash.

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

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
All seven are in the code of Build A: the note of the Auto Play host and the
control rows (1) in steps A11 and A6; the test of whose row a slot's newest
row is, and the end rows by participant (2), in A6 and A11; the personality
rows that a war's record names (3) in A9; the flag for an inherited war and
the upgrade row (4) in A8 and A7; the death that is not confirmed (5) in
A10 and A11; the identification of the file, the counts before the commit
and the recovery of a write that died (6, 7) in A12; the switch before any
path (7) in A13.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

### The archive file's path (Build A, step A2)

<!-- XANA: 12-21-2026 The archive file (Claude) -->
In the code since December 21, 2026, and called by the write of a game
since [step A12](#the-archive-file-build-a-step-a12) (with `bMakeFolder`):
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
5. **On Windows only the good case has been seen:** two endings, each with
   a path that SQLite could open
   ([fourth run](#fourth-run-in-the-game-reported-december-22-2026)).
   None of the failures in the table, and no folder with letters beyond
   ASCII that anyone has reported. With `SQL_ARCHIVE_WRITE` 0 nothing calls
   the function.
<!-- XANA: 12-21-2026 The archive file (Claude) -->

### UTF-8 text in commands (Build A, step A4)

<!-- XANA: 12-21-2026 UTF-8 text in commands (Claude) -->
Since December 21, 2026 a text value of a command is any well-formed UTF-8
without a NUL. Until then a byte above 127 was refused: the ASCII rule,
from the time when the database was UTF-16 inside. The display names and
the map script's name need more than ASCII.

- **The rule is `CvSQLCommand::isValid`,** and it is the only guard: in a
  UTF-8 database SQLite stores and returns any byte and checks nothing. A
  text is refused if it has more than 127 bytes, if all texts of its
  command together have more than 255, or if
  `CvSQLCommand::isWellFormedUTF8` says no. That function follows table 3-7
  of the Unicode Standard and refuses a NUL, a byte that UTF-8 does not have
  (`C0`, `C1`, `F5` to `FF`), a continuation byte without its lead byte, a
  sequence cut short, an overlong form, a surrogate, and anything above
  U+10FFFF. Ill-formed text is refused because the archive file is read by
  other programs, which replace or refuse it.
- **The limits count bytes,** never characters: 127 bytes are 127 ASCII
  letters, 63 accented Latin letters, 42 CJK characters or 31 characters
  beyond U+FFFF.
- **A command has at most two text values,** so that the total can never be
  what refuses a text (2 × 127 is below 255). A test holds this for every
  row of the command table.
- **The sender and every receiver run the same test** before a command is
  executed (`execute`, and `isNetworkCommand` for a command from the
  network), and a refused command is neither executed nor in the digest.

Three kinds of text come from the game, and each has its own way in:

| The game's text | Goes in through | What can happen to it |
|---|---|---|
| An XML type key (a narrow string, ASCII by convention) | `SQLText::key` for the settings, the two lists and the personality; as it is for a participant's leader and civilization | Never cut. A key that is not well-formed UTF-8 or has more than 127 bytes is stored as `NULL` or left out of its list; for a participant's leader or civilization it makes the game give up its database |
| A wide string: the leader's and the civilization's display name, the map script's name | `CvSQLCommand::utf8FromWide` | Cut between two characters at 127 bytes. A surrogate without its partner, and a number above U+10FFFF, become `?`. The result is always valid, so a name can never make a command invalid |
| Any other narrow string of the game (the ANSI code page): the mod's folder name, the two labels | `CvSQLCommand::asciiFromNarrow` | Printable ASCII stays, every other byte becomes `?`; cut at 127 bytes |

`utf8FromWide` takes a high surrogate followed by a low one as one
character (a `wchar_t` of 16 bits, Windows) and a number up to U+10FFFF as
one character (32 bits, the host tests).

**In the log:** nothing of this. No line for `sqlite.log`, the debugger or
the screen carries a name, a map script's name, a folder's name or a path.
The lines hold fixed texts, numbers and keys that the DLL made.

**Tests.** `tests/test_sqlite_net_command.py`: text of two, three and four
bytes a character is sent, stored and read byte for byte, also from another
machine, with the same digest; 22 kinds of ill-formed text are refused
(Latin-1, lone continuation bytes, sequences cut short, overlong forms,
surrogates, above U+10FFFF), five of them also on the wire; the three
functions' own cases; and no row of the command table has more than two
text values. In `tests/test_sqlite_savegame.py` the key `LEADER_` with the
byte `C9` behind it stays refused: a lone `C9` is not UTF-8. The console
check stores text of 2, 3 and 4 bytes a character in a file and reads it
back byte for byte (step A1).

The functions were written and run before the step, by an explorer with a
skeptic: against an independent decoder on all 16,843,008 byte strings of 1
to 3 bytes, against Python's strict decoder on 702,995 strings, and the
converter against a Python reference on about 60,000 cases with a `wchar_t`
of 32 bits and again of 16 bits. 32 deliberate breakages of the patch each
made its test fail, and 14 of 16 more by the skeptic. The two that passed
then (`asciiFromNarrow` replacing `~`, or keeping the bytes 10 to 31) fail
the test as it was committed; both were run again for these docs.

Known and accepted:

1. **A name is cut at 127 bytes,** between two characters.
2. **The mod's folder name and the two labels are ASCII in the record,**
   with `?` for any other byte. The exact name would need a conversion from
   the ANSI code page that no host test can run.
3. **A text XML that was typed in another code page** than the one the game
   reads it in gives other letters in the game, and the same other letters
   in the file.
4. **A display name is in the language of the machine.** In a network game
   a command that carries one would differ between machines; a question for
   Round 3.
5. **On Windows only ASCII names have been seen,** 18 leaders and 18 civs
   ([fourth run](#fourth-run-in-the-game-reported-december-22-2026)).
   What the 16-bit `wchar_t` of Windows makes of a surrogate pair is the
   path that the host runs with the pair as two units.
<!-- XANA: 12-21-2026 UTF-8 text in commands (Claude) -->

### Per-game schema version 3: the twelve tables (Build A, step A5)

<!-- XANA: 12-21-2026 Schema version 3 of the game's database (Claude) -->
`SQL_SCHEMA_VERSION` is 3 since December 21, 2026. The game's database gets
twelve tables in one block of steps
([`CvGameDatabaseSchema.h`](../CvGameCoreDLL/CvGameDatabaseSchema.h)), all
`STRICT` with `INTEGER` and `TEXT` columns only. No step is an
`ALTER TABLE`: what is new has tables of its own, so that a missing row
means "not recorded". The steps of versions 1 and 2 are as they were, and a
savegame of version 1 or 2 is upgraded by the new steps when it is loaded.
The rule behind the twelve: nothing can be added later to a game that is
already archived, so the game records from its first turn whatever a later
reader is known to need.

| Table | Columns | When a row is written | Asked for by |
|---|---|---|---|
| `GameSettings` | Exactly one row: `iModID`, `szModName`, `szSeries`, `szSeason`, the eight type keys `szHandicapKey`, `szAIHandicapKey`, `szWorldSizeKey`, `szClimateKey`, `szSeaLevelKey`, `szStartEraKey`, `szGameSpeedKey`, `szCalendarKey`, then `iStartYear`, `szMapScriptName`, `iMapWidth`, `iMapHeight`, `iMaxTurns`, `bScenario`, `bUWAI`, `iMajorCivsAtStart` | When the game is registered. For a savegame from before version 3: when it is loaded, with the settings as they are then | The decisions "Telling mods apart in one file", "Game settings", "The settings' shape", "Series and season" |
| `GameOption`, `GameVictory` | One XML type key per row, in the order of the XML: `iOptionID`, `szOptionKey`; `iVictoryID`, `szVictoryKey` | With the settings: the options that are on, the victories that are valid | "The settings' shape" |
| `ParticipantName` | `iParticipantID`, `szLeaderName`, `szCivName` | With the participant's row; for an older savegame when it is loaded | "Display names" |
| `ParticipantPersonality` | `iPersonalityID` (0, 1, 2, ... in the order of writing), `iParticipantID`, `iTurn`, `iWarsBefore`, `szLeaderKey` (the leader head of that moment), `szPersonalityKey` | When a participant joins, and at each later change of its leader head or its personality | "Leader and personality"; the [second review](#a-second-review-from-outside-of-the-plan-december-21-2026), points 2 and 3 |
| `ParticipantControl` | `iControlID`, `iParticipantID`, `iTurn`, `iWarsBefore`, `szControlKey`: `HUMAN`, `AUTOPLAY` or `AI` | When a participant joins, unless the AI plays it, and at each change of who plays it. A participant without a row has been played by the AI all along | "AI Auto Play"; the second review, point 1 |
| `Contact` | `iParticipantID`, `iOtherParticipantID` (the lower ID first; the pair is the key), `iTurn`, `bInheritedWar` | When two teams meet, for their leaders of that moment. Contacts that nothing recorded when they were made: at the registration, and when an older savegame is completed | "Contact between civs" (the [review from outside](#raised-by-a-review-from-outside-on-december-21-2026-decided), point 1); the second review, point 4 |
| `WarEvaluation` | `iWarID` (the key), `iAgainstParticipantID`, `iDeclarerBaseUtility`, `iTargetBaseUtility`, `iDeclarerPersonalityID`, `iAgainstPersonalityID` | With the war's row, for a war that has a utility on either side | "Total and base utility", "A vassal as the target" (the review from outside, points 2 and 3); the second review, point 3 |
| `LastCityLoss` | A working table, not for the archive: `iParticipantID` (the key), `iTurn`, `szCauseKey` (`CONQUERED` or `CEDED`), `iTakerParticipantID` | When a participant's last city changes its owner. A newer note takes the place of the older one | "Eliminations": a death can be noticed a turn after the loss, with a savegame in between |
| `Elimination` | `iEliminationID`, `iTurn`, `iParticipantID`, `szCauseKey` (`CONQUERED`, `CEDED`, `OTHER`), `iTakerParticipantID`, `iScore`, `bConfirmed` | At each death (`bConfirmed` 1). With the ending, for a participant without a city that the game has not declared dead (`bConfirmed` 0) | "Eliminations", "At the ending"; the second review, point 5 |
| `ParticipantEnd` | `iParticipantID`, `iScore`, `bAlive`, `iTeamLeaderParticipantID`, `bAutoPlay` | With the ending: one row for every row of `Participant` | "At the ending", "AI Auto Play"; the second review, points 1 and 2 |
| `SchemaUpgrade` | `iFromVersion`, `iToVersion` (the key), `iTurn` | When a savegame of an older schema version has been loaded and upgraded | "Upgraded savegames" (the review from outside, point 7) |

- **`iWarsBefore`**, in the two tables of revisions, is the number of rows
  in table `War` when the row is written. A war with an `iWarID` below it
  was recorded before the change and any other war after it. A turn number
  alone cannot order a change and a declaration of the same turn, and this
  number orders a change against every war of the game, also against wars
  without an evaluation.
- **Keys are text without a list of allowed values,** as in version 2: a
  key that this DLL does not know must not cost a game its database.
- **Twelve, not the eleven of the plan:** `ParticipantControl` came with
  the second review.

**Sizes** (host, SQLite 3.55.0, pages of 1024 bytes). The image of an empty
database has 28,672 bytes, 28 pages; under version 2 it had 9,216. Each of
the twelve tables and the index of `Contact`'s two-column key takes a page,
and the schema's own table takes six more for their texts. The image of a
registered game of 18 civs has the same 28,672 bytes: its rows fit into the
pages that the empty tables have.

**In the log:** an older image that is upgraded makes the line
`loaded and upgraded from version 2` (or `1`), as before, and the screen
says `schema 3`.

**Tests.** `tests/test_sqlite_wrappers.py`: the version, the list of the
schema's objects, and the size of an empty image as an exact number.
`tests/test_sqlite_savegame.py`: after the upgrade of an image of version 1
or 2 every table of version 3 is there and empty; a version-2 image of a
game that has ended and was played on is accepted, upgraded, keeps its rows,
counter and digest, and saved again loads with the same bytes; the tables'
own rules are tried with direct statements; and the text of the twelve steps
is frozen by its hash (sha256 `652fcebc...2ae5` by the test's formula, in
the test's list since step A11, when the last step that could have changed
a table was through). Deliberate breakages of the steps are counted with
steps A6 and A7.

Known and accepted:

1. **A savegame of this DLL is refused by the DLL of Buildkite #46,** which
   knows schema version 2: that game goes on there without a database.
   Tables that ship now stay in every later savegame.
2. **Every savegame grows by 19 KB:** 28,672 bytes for an empty database
   where it had 9,216. A savegame of the third run had about 1.16 MB.
3. **The steps are frozen by a hash of their text.** Until a DLL with them
   has been released they can still be changed, with the hash; afterwards
   only by a new version.
4. **SQLite as MSVC 7.1 built it has run these steps** in the
   [fourth run](#fourth-run-in-the-game-reported-december-22-2026):
   an empty database had the 28,672 bytes of the host. Their one new
   shape, a `STRICT` table with a key of two columns (`Contact`), is a
   checked line of the console check since step A8, and passed on both
   builders in [Buildkite #47](#msvc-71-buildkite-47).
<!-- XANA: 12-21-2026 Schema version 3 of the game's database (Claude) -->

### Settings, names, personality and control (Build A, step A6)

<!-- XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude) -->
Since December 21, 2026 a game that registers writes how it was set up,
what its participants are called, whose face and personality each has and
who plays it. Later changes of leader head, personality and control get a
row each. Eight commands, 16 in all after this step.

**What a registration writes, in this order** (`CvGame::registerInDatabase`,
when the setup of a new game is complete):

| # | What | Commands |
|---|---|---|
| 1 | The game's row | 1 |
| 2 | For each major civ alive, in slot order: its row in `Participant`, its row in `ParticipantName`, its first row in `ParticipantPersonality`, and a row in `ParticipantControl` unless the AI plays it | 3 each, and 1 more for one that the AI does not play |
| 3 | The settings: the row with its numbers and two of its texts (`SQLCOMMAND_SETTINGS_ADD`, eight values), the two labels and `bUWAI` (`SETTINGS_SET_LABELS`), and each of the eight type keys (`SETTINGS_SET_KEY`) | 10 |
| 4 | A row for each game option that is on and each victory that is valid | 1 each |
| 5 | The contacts that the setup has made ([step A8](#first-contacts-build-a-step-a8)) | 1 each |
| 6 | The line `game registered`, which is news | |

For 18 civs of which one is the human's that is 1 + 18 × 3 + 1 + 10 = 66
commands, and one more for each option that is on, each valid victory and
each contact of the setup. (The DLL of #46 took 19.)

**Settings** (`CvGame::recordSettings`, once per game). They are not
history: they say how the game is set up, so the function does not ask
whether the game is recording.

| Column | From |
|---|---|
| `iModID` | The XML define `SAVE_VERSION`, the number by which replays tell mods apart: 14223 in AdvCiv. Read without an assertion; 0 if the entry is missing |
| `szModName` | The mod's folder on this machine (`GC.getModName().getName()`), as printable ASCII |
| `szSeries`, `szSeason` | The text defines `SQL_ARCHIVE_SERIES` and `SQL_ARCHIVE_SEASON`. `NONE` (the shipped value), an empty text, a missing entry and an entry that is a number all mean no label: `NULL`. The DLL reads neither label again |
| The eight type keys | `getHandicapType`, `getAIHandicap`, the map's world size, climate and sea level, `getStartEra`, `getGameSpeedType`, `getCalendar`. `NULL` for a type that the game does not have, or whose key a command does not take |
| `iStartYear`, `iMaxTurns` | `getStartYear`; `getMaxTurns`, 0 for no turn limit |
| `szMapScriptName`, `iMapWidth`, `iMapHeight` | The file name of the map script or scenario (`CvInitCore::getMapScriptName`), as UTF-8 and without any folder in front of it; the map's grid |
| `bScenario` | `isScenario()` or `GC.getInitCore().getScenario()`: this does not depend on how far the EXE has got with a scenario's setup |
| `bUWAI` | `getUWAI().isEnabled()`: whether UWAI is in charge of the AI's wars. Without it no war has a utility. The option list does not tell: the DLL switches `GAMEOPTION_AGGRESSIVE_AI` on whenever UWAI is in charge |
| `iMajorCivsAtStart` | Counted by the command, from table `Participant`: the participants without a parent that joined on the first turn on which anyone joined |

**Names** (`CvGame::nameParticipants`): a row for every participant that
has none, from the two keys in its own row. The leader's name is
`GC.getInfo(eLeader).getDescription()`, the civilization's is its
`getShortDescription()`, both in the game's language at that moment and as
UTF-8. By key and not by player, so that a participant whose slot has
another holder by now is named as well, and nobody gets a name that a
player typed. A key that the XML does not know gets `NULL` for its name.

**Personality and control** (`CvGame::recordPersonality`, `recordControl`).
Both read the participant's newest row first and write only a change: a
command that changes nothing would still be counted and hashed. A row of
personality has the XML type key of the leader head
(`CvPlayer::getLeaderType`) and of the leader whose personality the AI has
(`CvPlayer::getPersonalityType`); the two are the same unless the Random
Personalities option, or code that sets a personality, says otherwise. A
row of control says `AUTOPLAY` if AI Auto Play runs the player
(`CvPlayer::isHumanDisabled`, asked first, because `isHuman` is off then),
else `HUMAN` or `AI`.

**Whose row is written** is decided in one place, the helper
`participantOf`: the newest participant of the player's slot, if that row
has the player's civilization key and the game's iterators list the player.
A slot can have had another holder, and a newcomer is set up in its slot,
and gets its personality, before `recordParticipant` gives it its row. The
hooks write nothing then; the newcomer's first rows are written with its
participant.

| Hook (in `CvPlayer.cpp`) | Where | What it tells |
|---|---|---|
| `setPersonalityType` | After `AI().AI_updatePersonality()` | `recordPersonality`. A change of the leader head (`CvPlayer::changeLeader`) sets the personality anew and arrives here too |
| `setHumanDisabled` | After `updateHuman()`, behind the function's early return | `recordControl`: AI Auto Play was switched on or off |
| `setIsHuman`, twice | Where its first lines have ended AI Auto Play for a player whose `isHuman` was off already, after which the function returns; and after `setSlotStatus` | `recordControl`: the human's seat passes to another player (the Auto Play host dies; Rise & Fall) |

**An AI Auto Play victory ends with a `HUMAN` row.** `CvGame::setWinner`
notes the Auto Play host and then reports the victory. The Auto Play script
switches Auto Play off in that event, which is a change of control while
the game is still running: the host gets a row `HUMAN` with the turn of the
ending, a span of no turns. Only then the standings and the ending are
written. Who played a slot when the game ended is therefore not the newest
control row but `ParticipantEnd.bAutoPlay`, which is `Participant.bAutoPlay`
in the archive file: 1 here, from the note that was taken before the event
([step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11)).

**In the log.** A registration makes its one line, `game registered`, with
the number of commands. A change makes a line for `sqlite.log` and the
debugger only; a participant's first rows make none. The number after the
first word is the row's ID, and the slot is the player's:

```text
personality 4: slot 1, turn 60: thread 3376 (...)
control 1: slot 0, turn 0, AUTOPLAY: thread 3376 (...)
control 2: slot 0, turn 40, HUMAN: thread 3376 (...)
```

A command that fails makes the game give up its database, with one of
`given up: the game's settings could not be written`,
`given up: a participant's names could not be written`,
`given up: a participant's personality could not be written`,
`given up: a participant's control could not be written`.

**Three defines** are new in `Assets/XML/GlobalDefines_advc.xml`:
`SQL_ARCHIVE_SERIES` and `SQL_ARCHIVE_SEASON` (`DefineTextVal`, shipped as
`NONE`) and `SQL_ARCHIVE_WRITE` (`iDefineIntVal`, shipped as 1 and read
since step A13). A label is plain ASCII of at most 127 characters, and
never more than 255, which is all the room the game has when it reads a
text from that file. A game keeps the labels that it was set up with.

**Sizes** (host, SQLite 3.55.0). The image of a registered game has 28,672
bytes, as many as an empty database: for the tests' four participants and
for 18. With 32 wars and 40 changes of personality on top it had 32,768.

**Tests.** `tests/test_sqlite_savegame.py` runs `recordSettings`,
`nameParticipants`, `recordPersonality` and `recordControl`, cut out of
`CvGame.cpp`, against stand-ins for the map, the infos, the XML defines and
UWAI. The settings: every column with two values, the two lists in the
order of the XML, a setting that the game does not have, a type without a
key, a key that a command refuses (128 bytes, or not UTF-8), a map script's
name that is cut between two characters, the labels in every form. The
names: by key, whatever the bytes per character, for a slot with two
holders, for a key that the XML does not know. Personality and control:
Random Personalities, a change, a change that changes nothing, there and
back on one turn, a leader head changed in place, AI Auto Play from the
first turn, `iWarsBefore`; and whose row is written for a dead player, a
minor civ, the barbarians, a player that is being set up in a slot, a
player that Python adds with the civilization of the slot's dead holder,
and a civilization changed in place. A participant whose key has 128 bytes
costs the game its database. What the functions never send, the tables
themselves refuse. Each command that fails. It asks
`EXPLAIN` for every command and every read of `CvSQLStructs.cpp`: none may
need SQLite's temporary storage. Text assertions hold the three hooks, the
include of `FVariableSystem.h`, the XML and the stand-ins.

93 deliberate breakages by the implementer, each in a copy: 90 made a test
fail. The three others are guards that no case reaches (an empty
civilization key in `participantOf`, the strictly rising ID in
`nameParticipants`, `NULL` in `SQLText::key`). A verifier made 121 more for
steps A5 to A7. 19 passed at first, and 16 of them have an assertion now:
among them an empty folder name stored as an empty text, `iWarsBefore`
counting only the wars that are running, a key of exactly 127 bytes
refused, the control line naming the participant instead of the slot, the
civilization's description instead of its short description, and rules of
two tables removed. Three are left because nothing can show them: a last
line that only a statement which does not run reaches, the order of names
and settings in `completeDatabase`, and a line of the manager's constructor
that `uninit` repeats.

Known and accepted:

1. **A change of who is human that passes neither setter** (the EXE setting
   a slot's status) is not recorded when it happens. The next load finds it
   ([step A7](#an-older-savegame-is-completed-when-it-is-loaded-build-a-step-a7)).
2. **A civilization that is changed in place** (`CvPlayer::changeCiv`) stops
   that player's personality and control rows: the newest row of its slot
   has another civilization key
   ([known gaps](#known-gaps-of-build-a)).
3. **A scenario's AI difficulty and start era** depend on an order of calls
   in the EXE that only a game can show. `bScenario` does not.
4. **The settings and labels of an older savegame** are those of the moment
   of its load.
5. **Rise & Fall:** its changes of control arrive through its own calls of
   `setIsHuman`. Read in the source only.
6. **Seen in a game** ([fourth run](#fourth-run-in-the-game-reported-december-22-2026)):
   settings, names, personalities, and the control rows of AI Auto Play
   switched on, off and on again, and ended by a victory
   ([fifth run](#fifth-run-in-the-game-reported-december-23-2026)). Not seen: a change of leader or
   personality during a game, and the control row `AI`. The three hooks in
   `CvPlayer.cpp` are compiled by no host test.
<!-- XANA: 12-21-2026 Settings, names, personality and control in the game's database (Claude) -->

### An older savegame is completed when it is loaded (Build A, step A7)

<!-- XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude) -->
A savegame of schema version 1 or 2 has none of what step A6 writes at a
registration. Since December 21, 2026 `CvGame::completeDatabase` writes it
when such a savegame has been loaded. `CvGame::onAllGameDataRead` calls the
function directly after its line `savegame read`: the players are there
then, and the game's iterators are up to date. The manager remembers the
schema version of the image that it loaded
(`CvDatabaseManager::getLoadedVersion`; 0 for a new database).

| What is written | Under which condition | Commands |
|---|---|---|
| A row in `SchemaUpgrade`: from which version, to which, on which turn | The image was of an older version. Once | 1 |
| Names and settings | The game has none: by what is there, not by the version. Also for a game that has ended, because they are not history. The settings and the labels are those of the moment of the load | 1 per participant; 10, and the two lists |
| The first rows of personality, for every participant that still holds its slot, dead or alive; the first rows of control, for the living that the AI does not play. With the turn of the load | Only at the load that upgrades a savegame from before version 3, and only while the game is running and has no ending | 1 each |
| The contacts of the living teams, with the turns that the game has kept for them ([step A8](#first-contacts-build-a-step-a8)) | The same two conditions | 1 each |
| Who plays each living major civ now, if its newest control row says otherwise | At every load, while the game is recording | None, or 1 after AI Auto Play (below) |
| The line `savegame of schema version N completed`, for the log only | One of the first four wrote a command | |

**A savegame of version 3 loads without a command, unless it was written
under AI Auto Play.** Its image, its command counter and its digest stay
those of the save. The exception was decided by XANA after the step was
built. A savegame that was written while AI Auto Play ran the human's
player is loaded with a person playing: `CvPlayer::read` begins with a
reset that clears the flag, and no such flag is saved;
`CvGame::onAllGameDataRead` sets the game's counter to 0; and neither of
`CvPlayer`'s two setters is called. The load is the change, so it gets its
row: `HUMAN`, with the turn of the load, which is the savegame's. The same
savegame gets the same row at every load, and the image is the same to the
byte each time; saved after the load, it loads without a command. **A Rise &
Fall game that is loaded into a retirement** is on Auto Play again by then
(`CvPlayer::read` retires again, through `CvGame::setAIAutoPlay`), its
newest row says `AUTOPLAY`, and nothing is written.

**In the log**, for a savegame of the DLL of #46 and for a savegame of this
DLL that was written under Auto Play:

```text
loaded and upgraded from version 2: thread 3376 (...)
savegame read: thread 3376 (...)
contact: slot 0 and 1, turn 12: thread 3376 (...)
savegame of schema version 2 completed: thread 3376 (...)
```

```text
loaded: thread 3376 (...)
savegame read: thread 3376 (...)
control 2: slot 0, turn 60, HUMAN: thread 3376 (...)
```

Each contact has its line; names, settings and first rows have none. The
line `completed` is about what a savegame lacked: a savegame of version 3
is not said to have been completed because Auto Play ended. After either
kind of line the command counter and the digest are no longer those of the
savegame, so "the `loaded` line has the numbers of the `saved` line" holds
for the two lines themselves and not for what follows them. A failure makes
the game give up its database:
`given up: the upgrade of the savegame could not be recorded`, or one of
the texts of step A6.

**Sizes.** The tests' savegame of four participants gets 20 commands on top
of its 5: the upgrade, 4 names, 10 for the settings, 4 rows of personality
and 1 of control. A savegame of 18 civs gets up to 153 contacts besides;
the final review counted about 1,600 statements for such a load, once.

**Tests.** `completions()` in `tests/test_sqlite_savegame.py` runs images of
versions 1 and 2 through the manager and the function: the rows, the
commands, the line, a second call, save and load, the old image once more,
a slot with two holders, a player whose civilization was changed, a game
that has ended by its row and one by its state, a savegame of this version,
a new game, the upgrade's row by itself, commands that fail. For the load
after Auto Play: one command and its row (`2:0:60:2:HUMAN` for the game of
two wars that was saved on turn 60), nothing when told again, nothing after
a save, the same row and the same bytes when the autosave is loaded again,
nothing for a game that is not running or has its ending, the AI in the
seat, the player still on Auto Play, a player with another civilization
than its participant, a row that cannot be written.

34 deliberate breakages of the step: 32 made a test fail, and the two others
change nothing that can be seen (a return after the database has been given
up, a question for the game's row that every function called repeats). 14
of the loop for the load after Auto Play: 11 failed the compiled test with
the driver's rules for the text switched off, and the three others (the
loop only for version 3 and later, over every player ever alive, without
the question for a database) change nothing that a run can show and are
held by the rule for the text. Its verifier made 15 more, which all fail a
test, and added compiled assertions for five that only the text had held.

Known and accepted:

1. **The first rows of an older savegame have the turn of its load,** not
   the turn on which the participant joined. `Participant.bHumanAtJoin` is
   all that is known of the time before.
2. **A dead participant gets no row of control,** and one whose slot has
   passed to another participant gets no first row at all.
3. **An older savegame of a game that has ended** gets the upgrade's row,
   names and settings, and nothing else: nothing is added to the history of
   a game that has ended.
4. **A savegame that arrives as version 2 may have been upgraded from
   version 1 by the DLL of #46 without a trace.** A game with an upgrade
   row has an uncertain history before that row's turn: a rule for Build
   B's reader.
5. **The loop finds more than the end of Auto Play.** Any difference
   between who plays a living major civ and its newest control row is
   written at the next load, with that load's turn.
6. **What a load makes of the players' flags is read from the source,** not
   seen in a game, and the Rise & Fall case likewise.
7. **Seen in a game** ([fourth run](#fourth-run-in-the-game-reported-december-22-2026)):
   a savegame of version 3 loads without a command. A load
   that ends AI Auto Play writes its row
   ([fifth run](#fifth-run-in-the-game-reported-december-23-2026)). Not seen: a savegame of
   an older version.
   `CvGame::onAllGameDataRead` and `CvPlayer::read` are compiled by no host
   test.
<!-- XANA: 12-21-2026 An older savegame is completed when it is loaded (Claude) -->

### First contacts (Build A, step A8)

<!-- XANA: 12-21-2026 First contacts in the game's database (Claude) -->
Since December 21, 2026 table `Contact` has one row for each pair of
participants whose teams have met: the lower participant ID first, with the
turn that the game itself keeps for the contact (`CvTeam::getHasMetTurn`).
A pair that met and stayed at peace can then be told from a pair that never
met.

- **When two teams meet,** `CvTeam::meet` tells the game directly after its
  two `makeHasMet` calls (`CvGame::recordContact`). The line is behind
  `meet`'s early return for teams that have met already, so it is reached
  once per pair of teams. Major civs with a living member only; the leaders
  of the two teams at that moment; once per pair of participants.
- **Contacts that nothing recorded when they were made** are written from
  the game's own state (`CvGame::recordContacts`, every pair of teams in
  ascending order): at the end of the registration, for a scenario's
  contacts, neighbours of the setup and what Regenerate Map leaves behind;
  and when a savegame from before version 3 is completed
  ([step A7](#an-older-savegame-is-completed-when-it-is-loaded-build-a-step-a7)).
  A team that has died is left out: the slot of its leader may have another
  holder by now.
- **`bInheritedWar`** is 1 only on a row that was written from existing
  state, if the two teams are at war then and table `War` has no open row
  for them: a scenario's war, a war of the setup, a war from before table
  `War`. Such a pair did not "meet and stay at peace", and nothing else is
  known of its war: no turn, no declarer and no utility is invented. It is
  never 1 when `CvTeam::meet` is the caller: `CvTeam::declareWar` lets two
  teams meet after it has set them at war and before the war has its row.
- **`iTurn`** can lie before `Game.iStartTurn` and before the two
  `iTurnJoined`: a contact of the setup.
- **One command,** `SQLCOMMAND_CONTACT_ADD` (18 in all): an
  `INSERT ... SELECT` over table `Participant` with `ON CONFLICT` on the two
  key columns `DO NOTHING`. It is the one command of the game that is
  neither `INSERT ... VALUES` nor a plain `UPDATE`; SQLite runs it as a
  co-routine, without a temporary table. `recordContact` asks first whether
  the pair has its row, so that no command is issued for nothing.

**In the log,** for the log and the debugger only. The slots are those of
the two leaders:

```text
contact: slot 4 and 0, turn 13: thread 3376 (...)
contact: slot 0 and 1, turn 0, inherited war: thread 3376 (...)
```

A command that fails:
`given up: a contact could not be recorded`.

**Sizes** (host, SQLite 3.55.0). A registered game of 18 civs has an image
of 28,672 bytes; with all 153 contacts it has 32,768, whether they are
written as they come or in one go.

**Tests.** `contacts()` in `tests/test_sqlite_savegame.py`, against a
stand-in for teams (alive, major, leader, the turns of contact, at war): a
first contact, told again, who is left out, the turn, a reused slot, the
command and the table by themselves, the flag in every combination, save
and load, a command that fails, the registration, savegames of versions 1
and 2 completed, and 153 contacts of 18 civs. The console check runs the
command's shape where foreign keys are enforced, as three checked lines.
41 deliberate breakages: 40 made a test fail. The one that passes changes
nothing that can be seen: the sweep going on to the barbarians' team, which
`recordContact` refuses.

Known and accepted:

1. **A colony in a team whose other members are all dead** never meets the
   teams that the dead team had met, because the game does not reset the
   team. It has no contact rows with them.
2. **A minor civ that becomes a major civ later** has no rows for the
   contacts that it made as a minor civ.
3. **Teams of several players:** a row names the two leaders of the moment.
   A later leader has no row for a contact that its team made before.
4. **Under Always War the war's row comes before the contact's row,** and
   the contact's flag is 0: the first `makeHasMet` declares the war, and
   the contact is recorded after the second.
5. **Whether a scenario's contacts and wars exist before the game
   registers** is the EXE's order, which the sources do not show. Either
   order gives coherent rows.
6. **Seen in a game** ([fourth run](#fourth-run-in-the-game-reported-december-22-2026)):
   all 153 pairs of 18 civs, each once. Not seen: a contact that exists
   when the game registers, and one with `bInheritedWar` 1. On the host,
   the line in `CvTeam::meet` is held by its text only.
<!-- XANA: 12-21-2026 First contacts in the game's database (Claude) -->

### The evaluation record of a war (Build A, step A9)

<!-- XANA: 12-21-2026 The evaluation record of a war (Claude) -->
Since December 21, 2026 a war that has a utility says whom its two
utilities are about, what they are without an aspect that reads the
cross-save file, and which personalities held when it was weighed: a row in
table `WarEvaluation`, beside the war's own row.

- **Who is "against".** `CvTeam::declareWar` weighs a war against the
  target's master team, which is the target's own team unless the target is
  a vassal ([what a war was worth](#what-a-war-was-worth-the-two-utilities)).
  `iAgainstParticipantID` is the leader of that team. `War.iDeclarerUtility`
  is what the war was worth to the declarer against that team, and
  `War.iTargetUtility` is what starting it would have been worth to that
  team: to the master, not to the vassal that the war's row names as its
  target. For a target that is no vassal the two participants are the same.
- **Base and total.** `UWAI::warUtilityNow` has a fourth parameter,
  `int* piBaseUtility = NULL`, which receives the utility without what an
  aspect that reads the cross-save file adds to it, so that history does not
  feed on itself. No aspect of this DLL reads that file, so the base is the
  same number as the total; a DLL whose `WarEvaluator` has
  `getBaseUtility()` passes that instead. `iDeclarerBaseUtility` and
  `iTargetBaseUtility` are `NULL` where a side has no value.
- **The personality rows that it names.** `iDeclarerPersonalityID` and
  `iAgainstPersonalityID` are the rows of `ParticipantPersonality` that
  held for the leader of the declaring team and for the participant named,
  read when the two values were computed (`CvGame::personalityOnRecord`):
  before the declaration, when nothing has changed yet. A personality that
  changes later on the same turn has a row with a higher ID. `NULL` if
  there was no row at that moment.
- **When the row is written.** `CvGame::recordWar` writes it as a third
  command, after the war and its utilities: only for a war that has a
  utility on at least one side, and only if the leader named has a
  participant. One command, `SQLCOMMAND_WAR_EVALUATION_ADD` (19 in all).
- **A war without a row** has no utility, or was recorded by the DLL of
  #46. The utilities of that DLL were weighed against the target's master
  as well, but its record does not say who that was, and those rows are
  not reinterpreted.

**In the log** the war's line gains ` against slot N`, the slot of the
leader named, when the row is written:

```text
war 0: slot 4 on 17, turn 287, DIRECT DOGPILE, utility 20|-61 against slot 6: thread 3376 (...)
war 3: slot 13 on 6, turn 287, FOLLOWER DOGPILE, utility none|none: thread 3376 (...)
```

The first line is the declaration of the third run that hit a vassal, as
the host test has it for this DLL: slot 17 was the vassal of slot 6. The
second is one of the three wars that followed it, without a value. A
command that fails:
`given up: a war's evaluation could not be recorded`.

**Sizes.** Not measured by themselves. The game of 18 civs of
[step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11)
has its 32 rows of `WarEvaluation` in an image of 36,864 bytes.

**Tests.** `evaluations()` in `tests/test_sqlite_savegame.py`: a war with a
value, a vassal as the target, base values that differ from the totals, one
side without a value, no value at all, nobody named or somebody without a
participant, a slot with two holders, the longest line, the command and the
table by themselves, `personalityOnRecord` in every case, personality IDs
that name no row, save and load, a command that fails. And turn 287 of the
third run as a game of this schema: slot 4 on vassal 17, weighed against
master 6 with 20 and -61, and three follower wars without a value; the
personality of slot 6 changes before the evaluation and after it, that of
slot 4 after it, and the row names the two rows that held in between.
40 deliberate breakages, 12 of them in `CvTeam.cpp`, `UWAI.cpp` and the two
headers, which only the driver's rules for the text hold: 39 made a test
fail. The one that passes cannot be seen: the line's buffer at its old 160
bytes, which the keys that the game has never fill.

Known and accepted:

1. **The base equals the total in this DLL.** The two columns are there for
   a DLL with an aspect that reads the archive.
2. **A human side has no value,** as before, and AI Auto Play's side has
   one.
3. **Each primary declaration costs eight more statements** than in stage 1
   (counted by the final review); wars from the war queue and wars under
   Always War cost none.
4. **Seen in a game** ([fourth run](#fourth-run-in-the-game-reported-december-22-2026)):
   16 wars with an evaluation. A declaration on a vassal named the master
   ([fifth run](#fifth-run-in-the-game-reported-december-23-2026)), and a war
   that a person declared has a value for the target only
   ([sixth run](#sixth-run-in-the-game-reported-december-23-2026)). On the
   host, the changes in `CvTeam::declareWar` and `UWAI::warUtilityNow` are
   held by their text only.
<!-- XANA: 12-21-2026 The evaluation record of a war (Claude) -->

### Last cities and eliminations (Build A, step A10)

**Schema 4 update.** The turn still sets the age limit. The next
elimination ID at the time of the loss decides whether the same
participant has since died. [Details and migration](SQLiteRevival.md).

<!-- XANA: 12-21-2026 Eliminations in the game's database (Claude) -->
Since December 21, 2026 the death of a participant has a row in table
`Elimination`: the turn, who died, a cause, who took its last city, the
score that it had, and whether the game has confirmed the death.

- **The note of a last city.** `CvPlayer::acquireCity` tells the game when
  the city that changes its owner was the old owner's last
  (`CvGame::recordLastCityLoss`): directly after the old city is gone,
  before the new one exists and before `cityAcquired` is reported. One row
  per participant in the working table `LastCityLoss`: the turn,
  `CONQUERED` or `CEDED`, and who got the city if that is a participant. A
  newer note takes the place of the older one.
- **Why a note, and why in the database.** A death can be noticed later
  than the loss, with a savegame in between: the human's player is not
  killed inside `acquireCity` while AI Auto Play runs it, but when the game
  is next updated, on that turn or the next. If the game ends first, the
  death is not noticed at all
  ([step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11)).
- **The death.** `CvPlayer::setAlive` tells the game of a death first of
  all (`CvGame::recordElimination`), while the player still has its cities
  and the game its score: a row with the turn, the stored score
  (`CvGame::getPlayerScore`; afterwards a dead player's score is 0), and
  `bConfirmed` 1.
- **The cause and the taker come from the note under three conditions.**
  The player has no city when it dies. The note is of the turn of the death
  or of the turn before. And no earlier death has used it: there is no
  elimination of that participant with another cause than `OTHER` and a
  turn that is not before the note's (a player can be brought back to life
  and die again). Otherwise the cause is `OTHER` and nobody is named. The
  first condition is the count of cities in `recordElimination`; the other
  two are one read, `SQLEliminationData::queryNote`.

| `szCauseKey` | The death | `iTakerParticipantID` |
|---|---|---|
| `CONQUERED` | The last city was taken by conquest | Who took it; `NULL` if that is no participant (the barbarians, a minor civ) |
| `CEDED` | The last city changed its owner in another way: a trade, a peace deal, a liberation, a vote, a purchase, a culture flip | Who got it; `NULL` likewise |
| `OTHER` | No change of owner explains it. The player still has a city (the City Elimination option); its last city was destroyed and not taken (razed by a culture flip to a One-City Challenge player, a random event, WorldBuilder, Python); it never had one; or the three conditions do not hold | `NULL` |

Two commands, 21 in all: `SQLCOMMAND_LAST_CITY_LOSS_SET`, an
`INSERT ... VALUES` with `ON CONFLICT (iParticipantID) DO UPDATE`, and
`SQLCOMMAND_ELIMINATION_ADD`, with plain values. A civ that is brought back
and dies again has two rows.

**In the log,** for the log and the debugger only. In the first line both
slots are players'; in the second the slot is the dead player's, and the
taker is named by its participant ID:

```text
last city: slot 1 lost it to slot 4, turn 40, CONQUERED: thread 3376 (...)
elimination 0: slot 1, turn 40, CONQUERED by participant 3: thread 3376 (...)
elimination 2: slot 1, turn 41, OTHER: thread 3376 (...)
elimination 0: slot 3, turn 200, CONQUERED by participant 3, not confirmed: thread 3376 (...)
```

The last form is a row of the ending (step A11). A command that fails:
`given up: the loss of a last city could not be recorded`,
`given up: an elimination could not be recorded`.

**Sizes.** Not measured by themselves. The game of 18 civs of
[step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11)
has its 12 rows of `Elimination` in an image of 36,864 bytes.

**Tests.** `eliminations()` in `tests/test_sqlite_savegame.py`: conquered
and dead in one call; brought back and dead again, twice; ceded, with a
savegame between the loss and a death one turn later (loaded: the same
bytes); no note; a note of the same turn, one turn old, two turns old, and
of a later turn; a newer loss in place of the older; a death with cities
left; takers that are no participants; losers without a participant; a slot
with two holders, as the loser and as the taker; rows that are not
confirmed; the struct's functions and the two tables by themselves; two
commands that fail. The console check runs the read before a death as one
checked line (`NOT EXISTS` with a subquery that names the outer row, and
`BETWEEN`). 61 deliberate breakages, 16 of them in `CvPlayer.cpp` and
`CvCity.cpp`, which only the rules for the text hold, and 3 of the console
line: all made a test fail. Two had passed at first: a line that set what
was set already, which is gone, and the taker taken as the first holder of
its slot, for which a case was added.

Known and accepted:

1. **A civ that is brought back to life, loses a last city again and dies
   again, all on the turn of an earlier death that used a note,** gets
   `OTHER` for the second death: the two notes cannot be told apart by
   their turn. It needs Python or WorldBuilder within one turn.
2. **Deaths that pass no change of owner are `OTHER`.**
3. **The score is the one that the game has stored,** up to one update old.
   The ending does not compute scores anew, which would touch ranks and
   attitudes.
4. **Seen in a game** ([sixth run](#sixth-run-in-the-game-reported-december-23-2026)):
   a last city conquered and the death that followed on the same turn. Not
   seen: `CEDED`, `OTHER`, and a death that is noticed a turn later.
   On the host, the hooks in `CvPlayer::acquireCity` and
   `CvPlayer::setAlive` are held by their text only.
<!-- XANA: 12-21-2026 Eliminations in the game's database (Claude) -->

### The standings at the ending, and the stop after it (Build A, step A11)

<!-- XANA: 12-21-2026 The ending in the game's database (Claude) -->
Since December 21, 2026 a game records with its ending what each
participant has at that moment, and the deaths that the game has not got
round to. After its ending it records nothing.

**What the first ending writes, in this order** (`CvGame::setGameState`,
the first time the game leaves its running state):

| # | What | Rows |
|---|---|---|
| 1 | `CvGame::recordFinalStandings`: for every living major civ that has no city, and whose note of a last city can be used (step A10), a row in `Elimination` with `bConfirmed` 0, the turn of the ending, and the cause and the taker of the note | Usually none |
| 2 | A row in `ParticipantEnd` for the participant that holds each slot, with what its player has | One per slot that has a participant |
| 3 | A row in `ParticipantEnd` for each participant that is left: its slot has passed to a later participant. Score 0, not alive, `NULL` in the last two columns | One per former holder |
| 4 | `CvGame::recordEnding`: the row of `GameEnd`, as in stage 1 | 1 |
| 5 | The write to the archive file ([step A13](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13)) | None in the game's database |

| Column of `ParticipantEnd` | For the holder of a slot |
|---|---|
| `iScore` | The score that the game has stored for its player (`CvGame::getPlayerScore`); 0 for a dead player, whose stored score need not be 0 yet |
| `bAlive` | Whether its player is alive, as the game has it. 1 also for a player whose death of row 1 is not confirmed |
| `iTeamLeaderParticipantID` | The leader of its team at that moment, so that every member of a winning team is found |
| `bAutoPlay` | 1 if its player is the one that `CvGame::setWinner` noted, or if `CvPlayer::isHumanDisabled` holds at that moment |

- **Why a death can be unconfirmed.** The game tests for a victory before
  it looks who has died (`CvGame::update`: `doTurn`, then `testAlive`), and
  the conquest victory counts cities. The human's player under AI Auto
  Play is not killed inside `acquireCity`. If it is the last rival and
  loses its last city, the game ends while it is alive without a city.
- **The Auto Play note.** `CvGame::setWinner` reports the victory before it
  calls `setGameState`, and the Auto Play script ends Auto Play in that
  event (`AIAutoPlay.py`, `onVictory`), so `isHumanDisabled` is off when
  the ending is recorded. `setWinner` therefore notes whose player Auto
  Play runs before the event (`m_eAutoPlayHost`, a member that is not
  saved) and forgets it at its end. An ending without a victory event
  (Retire, a defeat, the turn limit) has no note, and the flag of the
  moment tells.
- **One row per participant, also when the game lists its player twice.**
  The iterator over the players that were ever alive can hand out a player
  twice: when a colony takes the slot of a dead player, which
  `CvPlayer::getSplitEmpirePlayer` allows a human player once no slot is
  unused, `CvAgents::colonyCreated` adds the slot's player to a sequence
  that still has the former holder's entry, until a savegame is loaded. A
  second row would fail on the table's key, and the game would give up its
  database at its ending. The loop therefore skips a participant that has
  its row. The final review found this before any game did.

**The stop.**

| Asked by | Condition |
|---|---|
| Every hook of the history: wars and their ends, contacts, personalities, control, last cities, deaths, and the two evaluations in `CvTeam::declareWar` (`CvGame::isRecordingHistory`) | A database, final initialized, registered, no row in `GameEnd`, and `getGameState() == GAMESTATE_ON` |
| The functions of the ending: `recordFinalStandings`, `recordEnding`, and `recordElimination` for a death that is not confirmed (`CvGame::isAwaitingEnding`) | The same without the state, which `setGameState` has changed by then |
| `CvGame::recordParticipant` | The game is recording: a colony of extended play gets no row |
| `SQLParticipantData::setParent` | No row in `GameEnd` |
| Names and settings of an older savegame (step A7), and the second chance (step A14) | Their own: they are no history |

The database then holds the game as it ended. Stage 1 went on recording in
extended play; the DLL of #46 recorded a war that was declared by hand
after the victory of the third run, and this DLL does not. The state is
asked besides the row because a savegame of a game that had ended before
endings were recorded (schema version 1) has no such row: it records
nothing in extended play either.

**In the log.** The rows of `ParticipantEnd` make no line. A victory under
AI Auto Play shows the change of control, the death that is not confirmed
if there is one, and the two lines of the ending (the numbers are
examples):

```text
control 1: slot 0, turn 210, HUMAN: thread 3376 (...)
elimination 0: slot 0, turn 210, CONQUERED by participant 3, not confirmed: thread 3376 (...)
game ended: VICTORY, turn 210: thread 3376 (...)
game ended: VICTORY, turn 210; archived (game 1 of the file, record hash 5f78c56d9412a3f8): thread 3376 (...), SQLite error 0
```

After that no line of a war, a contact, a death or a change follows in
that game. A command that fails:
`given up: a participant's end could not be recorded`, or the text of the
elimination.

**Sizes** (host, SQLite 3.55.0). A game of 18 civs with 153 contacts, 32
wars with their evaluations, 55 rows of personality, 12 eliminations and
its ending has an image of 36,864 bytes after 396 commands; registered, it
had 28,672.

**Tests.** `standings()` in `tests/test_sqlite_savegame.py`, with helpers
that do what `setWinner` and `setGameState` do. A victory under Auto Play:
the host just before the event, nobody on entering `setGameState`, and the
flag in the rows; without the note; an ending without a winner. The dead as
0. A civ brought back to life that dies again, and one that lives. A team
of two that wins, found by `iTeamLeaderParticipantID`. A slot taken over by
a colony that wins, with and without a savegame in between, and with the
slot's player listed twice. A participant without a player. The last rival
as Auto Play host losing its last city, with and without a savegame before
the ending. Players without a city that get no row. Everything that a hook
can tell the record: after the ending, after loading the ended game, and in
a savegame of versions 1 and 2 that is not running. A parent for a
participant of the ending's turn. Three commands that fail. The driver
holds the text of `setWinner`, of the first-ending block of `setGameState`,
of the member and its reset, and of the Auto Play script's `onVictory`.

54 deliberate breakages, 12 of them in what only the rules for the text
hold: 53 made a test fail. The one that passes cannot be seen: no return
after the database has been given up over a death, where the loops that
follow find nothing. A verifier made 201 more for steps A8 to A11. Four
passed and showed a missing assertion, and all four are caught now: the
unconfirmed deaths asked of every player ever alive, the Auto Play host
looked for among the living only, and two reads that needed a temporary
table, which no rule had covered for reads. Four are left because no run
can show them, among them the contact sweep and the missing return named
above. Six breakages of the guard for a player that is listed twice each
fail the compiled test.

Known and accepted:

1. **A player whose death is not confirmed** keeps `bAlive` 1 and its
   stored score in `ParticipantEnd`. Its row in `Elimination` says the
   rest.
2. **That the EXE tests for a victory before it looks who has died,** and
   that the script's `onVictory` runs inside the victory event before the
   state changes, is read from the sources and not seen in a game: a check
   item.
3. **`bAutoPlay` in a Rise & Fall game:** `isHumanDisabled` serves that
   game's own purposes there. Not examined.
4. **Nothing of extended play is recorded:** no war, no colony, no death.
5. **`setParent` asks for the row of the ending only,** not for the game's
   state. In a game that is not running and has no such row it still
   writes nothing, because `recordParticipant` has refused the colony's
   row.
6. **A participant with an ID below 0,** which only a hand can make, gets
   no end row, as it gets no name.
7. **Seen in a game** ([fourth run](#fourth-run-in-the-game-reported-december-22-2026)):
   the standings at a Retire and at a victory under AI Auto Play, with
   `bAutoPlay` 1 for the human's slot; a dead participant's row
   ([sixth run](#sixth-run-in-the-game-reported-december-23-2026)). Not seen:
   an unconfirmed elimination, and that nothing is recorded in extended
   play. `CvGame::setWinner` and `CvGame::setGameState` are compiled by no
   host test.
<!-- XANA: 12-21-2026 The ending in the game's database (Claude) -->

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
DLL's (4 here, 3 in Build A). `SchemaUpgrade` records earlier upgrades.
`szArchivedUTC` is the moment of the write by this machine's clock
(`2026-12-21 17:05:09`). IDs inside a game are the savegame's: `iWarsBefore`
and the two personality columns of a war mean what they mean there.

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
**`szArchivedUTC` is for people only.** Nothing may order or select by it;
the order of arrival is `iArchiveID`. SQLite works the date out with
floating point divisions (`datetime('now')`), and the library is built
without SSE2, so that arithmetic follows the precision that the calling
thread has set. If the game's thread computes with a 24-bit significand,
which was not confirmed when this was written and is since the
[seventh run](#seventh-run-in-the-game-reported-december-23-2026), the date is wrong on a few days: SQLite's own code,
run on the host with that precision, gave `2029-02-31` for 2028-02-29, was
wrong on every 29 February from 2026 to 2065 and on no other day, and had
the time of day right throughout. The console check runs with full
precision and cannot show it. The column is outside the record hash, and
nothing reads it. Build B is to compute the time stamp without floating
point.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

<!-- XANA: 12-23-2026 The archive's time stamp without floating point (Claude) -->
**Since December 23, 2026 (Build B, step B2) the DLL makes the text itself,**
from whole numbers: `GetSystemTimeAsFileTime`, which the game's ID already
asks, gives the steps of 100 nanoseconds since January 1, 1601, and
`CvDatabaseManager::formatUTC` turns them into `YYYY-MM-DD HH:MM:SS` by
counting days in eras of 400 years. The statement that writes the game's
row takes the text as `?3`; no statement of the archive asks SQLite for the
time any more, which a rule of the test holds. `tests/test_sqlite_archive.py`
compares 4,061 moments with Python's calendar: the first and the last second
of the days around the ends of months, years and centuries and around leap
days, 4,000 moments chosen at random, and what lies beyond the year 9999
(given as that year's last second, so that the text keeps its 19
characters). The paragraph above describes the DLLs of #47 to #51.
<!-- XANA: 12-23-2026 The archive's time stamp without floating point (Claude) -->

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
8. A file that SQLite got for reading only stops here (`read-only`): the
   system lets this user only read it, or, on Windows, another program had
   it open and let others read but not write.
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
    of the game as the image has under the same condition. Check 9 requires
    settings, names and end rows unless an upgrade from before version 3
    could explain their absence. A 3 to 4 upgrade alone keeps this check
    active. An incomplete game fails the copy before commit.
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
| `open failed` | | SQLite could not open or create the file | 14; 266 if the file's first bytes could not be read (SQLite reads them when it opens a file); on Windows 526 if a folder has the file's name | Is `CvGameArchive.sqlite` a folder, or is its folder gone? May this user make no file in the folder (then 14 at once)? Has another program opened the file and let nobody else in (SQLite's Windows layer then tries for about 1.4 seconds first)? Later |
| `settings` | `temp_store`, `foreign_keys` or `triggers and views` | The connection could not be set up | as SQLite says | Report it |
| `not a file` | `the file's first bytes` | The connection has no file behind it | | Report it (the host tests' `:memory:`) |
| `unreadable` | the step: `the file's first bytes`, `the file's size`, `ATTACH`, `the file's marks and tables`, `the look for the game`, `the highest number in the file`, `check N` | The file layer or SQLite failed while reading | 11 damaged, 10 the disk, 7 no memory | 11: the file is damaged; move it away, a new one is made at the next ending |
| `file busy` | the step: `ATTACH`, `the recovery of a journal`, `BEGIN IMMEDIATE`, `COMMIT` | Another program held the file for longer than the wait | 5 | Close the other program (a database browser with an unsaved change holds the write lock; one that is reading keeps the commit out); later |
| `not SQLite` | `the file's first bytes` | The file is not empty and does not begin as a database does | | It is not the archive; move it away |
| `WAL mode` | `the file's first bytes` | Somebody has switched the file to write-ahead logging | | `PRAGMA journal_mode = DELETE;` in a database browser, or move the file away |
| `UTF-16` | `the file's first bytes` | The database is not UTF-8 | | It is not an archive of this DLL; move it away |
| `no image` | `sqlite3_serialize` or `sqlite3_deserialize` | No memory for the copy of the game's image | 7 | Later |
| `read-only` | | SQLite got the file for reading only. Either the system lets this user only read it (the read-only attribute, the file's rights; Windows' protection of `Documents` against programs that it does not know is expected to show so). Or, on Windows, another program had the file open and let others read but not write, as a program that synchronizes or backs up the folder may: SQLite's Windows layer then opens the file for reading at once and does not try again | | Once: nothing, it was another program; later. Every time: change the file's rights (a second chance still finds a game that is in it) |
| `no lock` | `BEGIN IMMEDIATE` | The write transaction did not begin, and not because of another program. For a file of 0 bytes this is the first write: SQLite makes the journal file here | as SQLite says: 13 the disk is full, 14 the journal file could not be made | 13: free space; later. 14: may files be made in the folder `CvGameArchive`? Otherwise report it |
| `not created` | `the archive's tables` | A new file could not get its tables | as SQLite says (a full disk does not show here but as `no lock` or `write failed`) | Later; report it if it stays |
| `not ours` | `application_id`, `user_version` or `table <name>` | A database that is no archive by the rule above | | Look at the file; move it away if the archive is to live there |
| `no number` | `the highest number in the file` | A hand has put something that is no number, or 2147483647, into an `iArchiveID` | | Repair the column; no game can be added until then |
| `no ending` | | The game's image has no row in `GameEnd` | | Nothing: no caller archives such a game |
| `write failed` | the step: `the game's row`, `the game's other rows`, `the record hash's place in the game's row`, `COMMIT` | The file's tables or the disk refused a row | 787 a row names a participant that is not copied, 275 or 1299 a rule that somebody added to a table, 13 disk full, 10 the disk | 13: free space, later. 787: a game whose turn number went back; it cannot be archived |
| `incomplete` | `check N`: 0 to 8 are the row counts of `GameOption`, `GameVictory`, `SchemaUpgrade`, `Participant`, `ParticipantPersonality`, `ParticipantControl`, `Contact`, `War`, `Elimination`; 9 is the rule about settings, names and end rows | The file did not get every row, or a game of this DLL lacks what it always records | | Report it with the savegame: the recording went wrong, or a table of the file drops rows |
| `no hash` | why: `a text that is too long`, `too many rows`, `a cell that is neither an integer nor a text` | A row of the game is beyond what a record holds | | Only a savegame that a hand has changed gets here |

A game that is refused for what its own rows are (`incomplete`, `no hash`,
787) is refused at every attempt.

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
**SQLite's code in the log and on screen is the extended one.** Where the
table says 10, the number shown is 10 plus 256 times the call that failed:
266 a read, 522 a read that got fewer bytes than the file had a moment
before, 778 a write, 1034 a flush to the disk, 1546 a truncation, 1802 the
file's size, 2570 the journal could not be deleted (the write is then taken
back at the next open), 3338 the file layer could not say whether a journal
exists. Others: 14 if the journal file cannot be made, with `write failed`
(`the game's row`) for a file that has games and with `no lock` for a file
of 0 bytes (SQLite makes a new file's journal when the write transaction
begins); 13 in the same two places if the disk is full when the journal is
written, and with `write failed` (`COMMIT`) if it is full when the file is;
26 with `unreadable` for a file whose first 100 bytes pass and whose first
page is no database's; 776 with `unreadable` for a file that needs its
journal rolled back and could only be opened for reading; on Windows 526
with `open failed` if a folder has the file's name. The final review ran
these cases on the host, with the DLL's own block behind a file layer that
imitates each failure; in every one the file was left byte for byte or at 0
bytes, and the next call archived the game. Nothing of it has run on
Windows.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

#### The record hash

Each game's row carries `szRecordHash`, 16 lowercase hexadecimal digits
that a reader compares as bytes, and `iRecordHashVersion`, 1. A reader
computes the hash anew from the game's rows and leaves the game out if it
differs (`CvDatabaseManager::isRecordIntact`, on any connection whose
`main` is an archive; `computeRecordHash` for the hash alone). The recipe
of version 1, complete:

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
numbers, from this description. The recipe is also in the comment before
the hash list in `CvArchiveDatabaseSchema.h`, complete, so that the header
alone is enough to compute a game's hash anew; the final review did so for
15 records with a script of its own.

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

1. **On Windows six writes have succeeded**
   ([fourth run](#fourth-run-in-the-game-reported-december-22-2026),
   [fifth run](#fifth-run-in-the-game-reported-december-23-2026),
   [sixth run](#sixth-run-in-the-game-reported-december-23-2026))
   **and one was hindered:** a program that let nobody in made it
   `open failed` (14), as described here. The rest of this item is read from
   SQLite's Windows layer (`sqlite/os_win.c`: `winOpen`, `winRead`,
   `winDelete`, `winRetryIoerr`), not from a run: a program that has the
   file open and lets others read but not write shows as `read-only`, at
   once; one that lets nobody in shows as `open failed` (14) after ten more
   attempts in about 1.4 seconds; a virus scanner that holds the new
   journal file when SQLite wants to delete it shows as `write failed`
   (`COMMIT`, 2570) after the same 1.4 seconds, and the rows of that write
   are taken back when the file is opened next. These waits are not part of
   the busy timeout. What a synchronizing program does with the file
   between two writes is not known. (Until the final review this item
   expected a sharing conflict to show as `open failed` or `write failed`
   only.)
2. **The game's thread waits** for as long as another program holds the
   file, up to the 2 seconds of the busy timeout, at one step; the call
   stops at the first step that fails. The 2 seconds are SQLite's count of
   its own sleeps, not the clock's: on Windows each of about 30 sleeps can
   run up to 16 ms long, and each try for a lock that another program holds
   exclusively adds up to 31 ms, so a step can take about 3.5 seconds, and
   the 1.4 seconds of item 1 come on top (read from the source, not timed
   in the game; the console check of
   [Buildkite #47](#msvc-71-buildkite-47) timed one such wait, for a write
   lock held inside the same process: 297 ms on both builders for a
   timeout of 200 ms).
   (The look of a second chance is no
   such step: if it meets a lock, the write lock is waited for after it.
   See [step A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14).)
3. **A game whose turn number went back** (Python can set it; no Python of
   this mod does) holds rows with a turn above the ending's that are older
   than the ending. They are left out like rows from after an ending: a
   war, a death, a contact or a change of personality is then missing from
   the file although it happened, and the record hash covers what is left,
   so nothing marks the game. If a row that is kept needs one that is left
   out (a war's personality row, the winner, a team's leader), the copy
   fails with 787 at every attempt.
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
over (the turn limit without a winner under AI Auto Play, or Autorun; a
victory under AI Auto Play is 0, see
[the tables of version 2](#tables-of-version-2)), and `iSessions`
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

- **Every kind of ending** (18 combinations of what `setGameState` knows):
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
   off there is no such line for the screen. XANA decided to keep it so:
   with the switch off an ending makes its two lines in the log and nothing
   else. It is part of the design, not an open point.
2. **Seen in a game** ([fourth run](#fourth-run-in-the-game-reported-december-22-2026)):
   a Retire that made the file, and a victory that added the second game to
   it; then `NOT archived: open failed` and `archived before`
   ([fifth run](#fifth-run-in-the-game-reported-december-23-2026)). Not
   seen: `file busy`, and the switch at 0.
3. **The game's thread waits for the file** at the moment of the victory:
   a few milliseconds normally, up to the 2 seconds of the busy timeout at
   a step while another program holds the file (2 seconds by SQLite's
   count, longer on the clock:
   [step A12](#the-archive-file-build-a-step-a12), item 2).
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
6. **Seen in a game:** a savegame of an ended game that the file has gave
   `archived before` ([fifth run](#fifth-run-in-the-game-reported-december-23-2026)),
   and one that the file lacked was archived, with the record hash of its
   ending ([sixth run](#sixth-run-in-the-game-reported-december-23-2026)). Not
   seen: a savegame of the DLL of #46.
   `CvGame::onAllGameDataRead` is compiled by no host test; whether the EXE
   has set the game's type by then (the database of a loaded game is valid
   only in single player) is known from the runs of stage 1, where
   `savegame read` shows it.
7. **A savegame of the DLL of #46 goes into the file with the rows of the
   ending's own turn,** including any that were written after the ending
   on that turn: they cannot be told apart.
<!-- XANA: 12-21-2026 A second chance when an ended game is loaded (Claude) -->

### Known gaps of Build A

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
One list of what Build A does not record or does not do. Each item is
known and accepted for this build; the step named has the details.

1. **A game that is left without an ending never reaches the archive.**
   Leaving a game through the menu records no ending
   ([gap 12 of stage 1](#known-gaps-of-stage-1)).
2. **The archive keeps the first ending of a game that reaches it.** A
   savegame from before that ending, played to another ending, adds
   nothing ([step A13](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13)).
3. **The second chance needs a savegame that was written after the
   ending.** The autosave of the ending's own turn is normally older than
   the ending ([step A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14)).
4. **A record that the file refuses for what its rows are** (`incomplete`,
   `no hash`, 787) is reported as a problem at every load of its savegames
   ([step A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14)).
5. **A game that ended under schema version 1** has no ending on record and
   is never archived ([step A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14)).
6. **A savegame of the DLL of #46** goes into the file with what that DLL
   recorded and what the upgrade adds: names, settings and the upgrade's
   row for an ended game; for a running game also personalities and control
   from the turn of the upgrade on, and the contacts of its living teams.
   It has no evaluation record, no eliminations from before the upgrade and
   no contacts of civs that were dead by then; rows that it wrote on the
   ending's own turn after the ending cannot be told apart and stay
   ([step A7](#an-older-savegame-is-completed-when-it-is-loaded-build-a-step-a7), [step A12](#the-archive-file-build-a-step-a12)).
7. **Nothing of extended play is recorded:** no war, no colony, no death
   ([step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11)).
8. **Regenerate Map in a game that has ended** registers nothing: that game
   has an empty database from then on, and nothing of it is archived
   ([when things happen](#when-things-happen)).
9. **A civilization that is changed in place** (`CvPlayer::changeCiv`): the
   player's later changes of personality and control are not recorded,
   because the newest row of its slot has another civilization key. XANA
   decides again when Build B is planned ([step A6](#settings-names-personality-and-control-build-a-step-a6)).
   (Closed by [step B3 of Build B](#a-changed-civilization-gets-its-own-participant-build-b-step-b3):
   the player gets a new participant row.)
10. **A change of who is human that passes neither of `CvPlayer`'s two
    setters** is recorded only at the next load, with that load's turn
    ([step A7](#an-older-savegame-is-completed-when-it-is-loaded-build-a-step-a7)).
11. **A colony in a team whose other members are all dead** gets no contact
    rows for the teams that the dead team had met ([step A8](#first-contacts-build-a-step-a8)).
12. **A minor civ that is made a major civ later** has no rows for the
    contacts that it made before ([step A8](#first-contacts-build-a-step-a8)).
13. [Resolved for new losses in schema 4](SQLiteRevival.md). In Build A,
    **a civ that is brought back, conquered again and dead again on the
    turn of an earlier death that used a note** gets `OTHER` for the second
    death ([step A10](#last-cities-and-eliminations-build-a-step-a10)).
14. **A game whose turn number went back** (Python can set it) can be
    archived with rows missing and a valid hash, or be refused with 787 at
    every attempt ([step A12](#the-archive-file-build-a-step-a12)).
15. **Teams of several players:** a war, a contact and an evaluation name
    the leader of the moment. The end rows name each participant's team
    leader, so the members of a winning team can be found
    ([step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11)).
16. **Names are in the language of the moment** in which their row was
    written ([step A6](#settings-names-personality-and-control-build-a-step-a6)).
17. **Three values differ between machines:** the mod's folder name, the
    display names and perhaps the map script's name. A question for
    Round 3; Build A is single player.
18. **A program that holds the file for longer than the wait** makes that
    write fail. The message says so, and the next load of a savegame of the
    ended game tries again ([step A12](#the-archive-file-build-a-step-a12)).
19. **`szArchivedUTC` may show a wrong date on a 29 February**
    ([step A12](#the-archive-file-build-a-step-a12)). It is for people only.
    (Closed by step B2 of Build B: the DLL makes the text from whole
    numbers. It holds for the DLLs of #47 to #51, and was seen in the
    [seventh run](#seventh-run-in-the-game-reported-december-23-2026): `2029-02-31`.)
20. **With `SQL_ARCHIVE_WRITE` 0 the screen says nothing about an ending**
    ([step A13](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13)): decided so.
21. **The record hash is evidence, not a lock.** It shows accidents and
    casual edits. Whoever edits a row and computes the hash anew is not
    caught; the type and range checks of every reader are what keep a game
    safe ([step A12](#the-archive-file-build-a-step-a12)).
22. **Not everything has been seen in the game.** The
    [fourth run](#fourth-run-in-the-game-reported-december-22-2026)
    ran the hooks in `CvTeam.cpp` and `UWAI.cpp`, `CvGame::setWinner` and
    `setGameState`, and the archive's write on Windows. No older
    savegame has been loaded. A death and a game archived on load came with
    the [sixth run](#sixth-run-in-the-game-reported-december-23-2026);
    a hindered write, `archived before` and a load during
    AI Auto Play came with the [fifth run](#fifth-run-in-the-game-reported-december-23-2026).
    No host test compiles the hooks. The
    [list for the game](#what-to-check-in-the-game-build-a) says for each
    item what has been seen.
23. [Revival hook corrected on this branch](SQLiteRevival.md). In Build A,
    **a colony that is brought back to life** is not among the living
    major civs that the game lists until a savegame is loaded
    (`CvPlayer::setAlive` tells the game's lists only of a revived player
    without a parent). Until that load its changes of personality and
    control are not recorded, and it gets no unconfirmed elimination at an
    ending. Nothing fails; found by the review of the last fixes.
24. [Fixed for new regenerations on this branch](SQLiteRegeneratedSessions.md).
    In Build A, **`iSessions` of a game that Regenerate Map made out of a loaded
    savegame** begins with that savegame's count: `CvGame::regenerateMap`
    gives the game a new ID and leaves `m_iNumSessions` as it is. Seen in
    the [fourth run](#fourth-run-in-the-game-reported-december-22-2026):
    a game that was never loaded has `iSessions` 2. Whoever scores a game by
    its reloads (Build B or later) has to know it. The number is right for
    every game that was set up in the ordinary way.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

### What waits for Build B

<!-- XANA: 12-23-2026 Build B, steps B4 to B9 (Claude) -->
**Built on December 23, 2026** (steps B2 to B8). This section is kept as
the record of what was decided; how each point was built is in
[the tables of the seed](#per-game-schema-version-5-the-tables-of-the-seed-build-b-step-b4),
[the reader](#the-reader-of-the-seed-build-b-step-b6),
[the call when a game is set up](#a-new-game-asks-for-its-seed-build-b-step-b7)
and [the debug copy](#the-debug-copy-build-b-step-b8).
<!-- XANA: 12-23-2026 Build B, steps B4 to B9 (Claude) -->

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
Settled for Build B on December 21, 2026:

- **The seed.** A new game copies a summary of past games from the file
  into its own database when it is set up: rows per leader, AI-played and
  human-played apart, and rows per observed pair of leaders
  ([the decisions](#decisions-of-december-21-2026), "The seed"). Per-game
  schema version 5 (it was to be 4; see the end of this section). What such a summary holds of the archive as it stands:
  [three queries](#what-a-new-game-would-receive-three-queries-for-a-database-browser).
- **Its window:** the newest N archived games of the same mod ID and
  ruleset key, N from `SQL_ARCHIVE_SEED_GAMES` in `GlobalDefines_advc.xml`
  (default 10, 0 for no seed, at most 1000, -1 for every game). The XML
  does not have the entry yet.
- **The reader.** A connection that cannot write, with views and triggers
  off; one read snapshot for the candidates, the hash checks and the sums;
  every cell judged by its type; a game whose record hash does not match is
  left out and counted in the log; a lower limit on the length of a cell.
  A bad file costs the game its seed, never its database.
  `CvDatabaseManager::isRecordIntact` is there for it since step A12
  (private to the manager and `CvGame` so far).
- **A debug export** (decided by XANA on December 21, 2026): a switch in
  `GlobalDefines_advc.xml` that writes the game's own database to a file
  beside the archive, so that every per-game table, the seed included, can
  be looked at in a database browser.
- **The time stamp without floating point** ([step A12](#the-archive-file-build-a-step-a12)).
  Built: step B2, December 23, 2026.

<!-- XANA: 12-23-2026 Build B as decided (Claude) -->
**Decided on December 23, 2026,** by XANA, after the
[sixth run](#sixth-run-in-the-game-reported-december-23-2026).
These were the open points of this section. Build B is built with them.

| Question | Decision | Why |
|---|---|---|
| Who played a leader in a past game | Three kinds, from the turns in `ParticipantControl`: `PLAYER` if a person played at least 90% of the participant's turns, `AI` if at most 10%, `MIXED` otherwise. `bAutoPlay` is not asked | The flag says who played at the ending only: game 4 of the sixth run had AI Auto Play for 398 of its 400 turns and is a person's game by the flag. A game of both kinds stays out of both histories |
| What a row of the seed is about | A leader head with a personality, and one of the three kinds | With Random Personalities, or with personality variants, the face and the behaviour are two things; a reader can add rows up by either. There are no more rows while the two are the same |
| Games that were left right after their start | A game of `SQL_ARCHIVE_SEED_MIN_TURNS` turns or fewer is passed over and takes no place among the newest N. A new XML entry: default 10, and 0 passes over none | The game allows no victory in its first 10 turns (`CvGame::testVictory`) |
| What an observed pair is | Two leaders that met (a contact row) or had a war in at least one game of the window | Peace after contact can then be told from never having met, which the vote needs |
| The vote of the specification of December 18 | In the seed: a sum and a count per ordered pair. One vote per game: the mean base utility of the agent's own `DIRECT` declarations with the war plan `LIMITED` or `TOTAL`, rounded, and limited to 50 either way; 0 for a pair that met and was never at war; none if the two were at war without such a declaration, had an inherited war, or never met. Only an agent of the kind `AI` votes | The aspect `RememberedConflict` reads these two numbers. With them in the seed it needs no schema version of its own |
| Victories | A table per leader row and victory type: in how many games the victory was enabled, how many of those were retired, and how many were won. Apart by the civilization and by the series and season labels of the games. It covers every game of the file that passes the checks, not the newest N | A window of the newest N forgets an earned victory type (the Loop Mastery report of the branch `SQLiteSerialize-ChatGPT`). With the labels and the civilization in the key, a season's Mastery, an all-time record, and Mastery by leader or by civilization can all be read later |
| Turns | Each leader row has the turns that a person played it and the turns that the AI did | They make the three kinds checkable |
| A game that fails its hash | Left out, counted in the log, and it takes no place among the newest N. The same for a game with a cell of the wrong type or range | One damaged record should not shrink the seed |
| A game with an upgrade row from a schema version below 3 | Left out | It has no contacts, evaluations or control rows, so neither a vote nor a kind can be had from it. An upgrade from version 3 or later is no reason |
| A civilization that is changed in place ([gap 9](#known-gaps-of-build-a)) | Recorded by Build B: the player gets a new participant row, as a colony that takes over a slot does | XANA's decision |
| The debug copy | Written after a new game is set up, after a savegame is loaded, and when the game ends. One file beside the archive, `CvGameDebug.sqlite`, overwritten each time, switched on by a new XML entry | No file work during saves |
| A savegame of an older schema version | Gets the seed's tables empty, and no seed | The seed is copied once, when a game is set up |
| Opting in to a series | Stays what it is: the two XML labels, set before the game starts. A game without them is in the group without labels | Nothing new has to be recorded |

Build B first takes in the branch `SQLiteSerialize-ChatGPT`, which was
developed apart from this one on top of the record of the fourth run and
built by Buildkite #48, #49 and #51: per-game schema version 4 (losses of a
last city across revivals on one turn, gap 13), revived colonies among the
living (gap 23), the session count after Regenerate Map (gap 24), and a
laboratory for Loop Mastery. The seed's tables are therefore schema
version 5.

Nothing in Build B acts on the seed. The AI's memory, Mastery Victory and
the screens are Round 4.
<!-- XANA: 12-23-2026 Build B as decided (Claude) -->
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

### What a new game would receive: three queries for a database browser

<!-- XANA: 12-23-2026 Build B, steps B4 to B9 (Claude) -->
**Since Build B is built, these statements are not the seed.** They were
written with Build A, before the decisions of December 23, 2026: they sum
by leader key and by who sat there at the start, know no personality, no
three kinds and no vote, and leave out no game for its length, its age or
a hash that does not match. They still show sums over the archive as it
stands, and the leader rows and pairs of the seed have the same numbers
where a leader key is all that a row is about
([the reader](#the-reader-of-the-seed-build-b-step-b6) is tested against
them there). What a game has received is in its
[debug copy](#the-debug-copy-build-b-step-b8). The text below is as it was.
<!-- XANA: 12-23-2026 Build B, steps B4 to B9 (Claude) -->

<!-- XANA: 12-21-2026 The summary's queries for a database browser (Claude) -->
The seed of Build B will be a summary of the archive that a new game keeps
in its savegame, where no database browser can look. So the summary is
given here as three `SELECT` statements against the archive's own tables
([tables of archive version 1](#tables-of-archive-version-1)). Pasted into
a database browser that has `CvGameArchive.sqlite` open, they show what a
new game would receive: sums per leader, sums per pair of leaders, and the
games per kind of ending. **They are sums over the archive as it stands,
not rows that any game has stored yet.** Build B is not built, and its plan
may key or weigh the rows otherwise.

**The window.** Each statement begins with the games that it sums over,
and the first three lines that say `edit` choose them: the mod's ID (14223
is `SAVE_VERSION` in this mod's `GlobalDefines_advc.xml`), the ruleset key
(`AdvCiv.types.1` is this DLL's `SQL_RULESET_KEY`), and the newest N games
of those two (10; -1 for every game). "Newest" is the order of arrival,
`iArchiveID`. A game of another mod ID or ruleset key is not counted and
takes no place among the N. A game without settings on record has no mod
ID and is in no window.

What the statements do not do:

- **They do not check a record hash.** A game whose rows were changed in
  the file cannot be told by SQL alone. The hash is computed by the DLL's
  routine (`CvDatabaseManager::isRecordIntact`), which Build B's reader is
  to call for every game before it counts it.
- **They trust the file.** No cell is judged by its type or its range, as
  Build B's reader will judge each.
- **"Human-played" is a simple rule here:** `bHumanAtJoin` is 1 and
  `bAutoPlay` is not 1. That is a participant that was a person's when it
  joined and that AI Auto Play did not run when the game ended. A
  participant that began as a person's, ran under Auto Play and died
  before the ending counts as human-played by this rule, and the civ to
  which Auto Play moved then counts as AI-played. One that Auto Play ran for nearly the whole game, but not at its
  end, counts as human-played too (seen: [sixth run](#sixth-run-in-the-game-reported-december-23-2026)). Build B's plan settles
  the real rule with the rows of `ParticipantControl`.
- **A leader is `szLeaderKey`,** the leader head that a participant joined
  with, not its personality.

They are plain SQL for any SQLite from 3.8.3 (February 2014) on, the first
with `WITH`; the file itself needs 3.8.2. No window function and no newer
word is in them, which a rule of the test holds for their text. No SQLite
of 2014 has run them.

**Per leader,** apart for the participants that a person played and those
that the AI played:

```sql
-- archive query: leaders
-- One row per leader in the window, apart for the participants that a
-- person played (bHumanPlayed 1) and those that the AI played (0).
WITH Newest (iArchiveID) AS (
  SELECT iArchiveID FROM Game
  WHERE iModID = 14223                      -- edit: the mod's ID
    AND szRulesetKey = 'AdvCiv.types.1'     -- edit: the ruleset key
  ORDER BY iArchiveID DESC
  LIMIT 10                                  -- edit: the newest N games; -1 for all
),
Fact (iArchiveID, iParticipantID, szFact, szCause, iValue, iBaseValue) AS (
  -- A participant, with its score if it was alive when the game ended
  SELECT p.iArchiveID, p.iParticipantID, 'appearance', '',
         CASE WHEN p.bAlive = 1 THEN p.iScore END, NULL
  FROM Newest CROSS JOIN Participant AS p ON p.iArchiveID = Newest.iArchiveID
  UNION ALL
  -- A win: the winner, and each living member of the winner's team
  SELECT p.iArchiveID, p.iParticipantID, 'win', '', NULL, NULL
  FROM Newest CROSS JOIN Game AS g ON g.iArchiveID = Newest.iArchiveID
  CROSS JOIN Participant AS p ON p.iArchiveID = g.iArchiveID
  WHERE p.iParticipantID = g.iWinnerParticipantID
     OR (p.iTeamLeaderParticipantID = g.iWinnerParticipantID AND p.bAlive = 1)
  UNION ALL
  -- A death
  SELECT x.iArchiveID, x.iParticipantID, 'elimination', '', NULL, NULL
  FROM Newest CROSS JOIN Elimination AS x ON x.iArchiveID = Newest.iArchiveID
  UNION ALL
  -- A conquest: the last city of another participant taken
  SELECT x.iArchiveID, x.iTakerParticipantID, 'conquest', '', NULL, NULL
  FROM Newest CROSS JOIN Elimination AS x ON x.iArchiveID = Newest.iArchiveID
  WHERE x.szCauseKey = 'CONQUERED' AND x.iTakerParticipantID IS NOT NULL
  UNION ALL
  -- A war declared, with what it was worth to the declarer
  SELECT w.iArchiveID, w.iDeclarerParticipantID, 'declared',
         CASE WHEN w.szCauseKey IN ('DIRECT', 'HIRED') THEN w.szCauseKey
              ELSE 'OTHER' END,
         w.iDeclarerUtility, w.iDeclarerBaseUtility
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  UNION ALL
  -- A war received
  SELECT w.iArchiveID, w.iTargetParticipantID, 'received',
         CASE WHEN w.szCauseKey IN ('DIRECT', 'HIRED') THEN w.szCauseKey
              ELSE 'OTHER' END,
         NULL, NULL
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  UNION ALL
  -- What a war was worth to the side that its declarer was weighed
  -- against: the target, or the target's master
  SELECT w.iArchiveID, w.iAgainstParticipantID, 'weighed', '',
         w.iTargetUtility, w.iTargetBaseUtility
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  WHERE w.iAgainstParticipantID IS NOT NULL
  UNION ALL
  -- A war lost (by capitulation or elimination) ...
  SELECT w.iArchiveID, w.iLoserParticipantID, 'war lost', '', NULL, NULL
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  WHERE w.iLoserParticipantID IS NOT NULL
  UNION ALL
  -- ... and the same war won by the other side
  SELECT w.iArchiveID,
         CASE WHEN w.iLoserParticipantID = w.iDeclarerParticipantID
              THEN w.iTargetParticipantID ELSE w.iDeclarerParticipantID END,
         'war won', '', NULL, NULL
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  WHERE w.iLoserParticipantID IS NOT NULL
)
SELECT p.szLeaderKey,
       max(p.szLeaderName) AS szLeaderName,
       CASE WHEN p.bHumanAtJoin = 1 AND ifnull(p.bAutoPlay, 0) = 0
            THEN 1 ELSE 0 END AS bHumanPlayed,
       sum(f.szFact = 'appearance') AS iAppearances,
       sum(f.szFact = 'win') AS iWins,
       sum(f.szFact = 'elimination') AS iEliminations,
       sum(f.szFact = 'conquest') AS iConquests,
       sum(CASE WHEN f.szFact = 'appearance' THEN f.iValue END) AS iScoreSum,
       count(CASE WHEN f.szFact = 'appearance' THEN f.iValue END) AS iScoreCount,
       sum(f.szFact = 'declared' AND f.szCause = 'DIRECT') AS iDeclaredDirect,
       sum(f.szFact = 'declared' AND f.szCause = 'HIRED') AS iDeclaredHired,
       sum(f.szFact = 'declared' AND f.szCause = 'OTHER') AS iDeclaredOther,
       sum(f.szFact = 'received' AND f.szCause = 'DIRECT') AS iReceivedDirect,
       sum(f.szFact = 'received' AND f.szCause = 'HIRED') AS iReceivedHired,
       sum(f.szFact = 'received' AND f.szCause = 'OTHER') AS iReceivedOther,
       sum(f.szFact = 'war won') AS iWarsWon,
       sum(f.szFact = 'war lost') AS iWarsLost,
       sum(CASE WHEN f.szFact = 'declared' THEN f.iValue END) AS iDeclarerUtilitySum,
       count(CASE WHEN f.szFact = 'declared' THEN f.iValue END) AS iDeclarerUtilityCount,
       sum(CASE WHEN f.szFact = 'declared' THEN f.iBaseValue END) AS iDeclarerBaseSum,
       count(CASE WHEN f.szFact = 'declared' THEN f.iBaseValue END) AS iDeclarerBaseCount,
       sum(CASE WHEN f.szFact = 'weighed' THEN f.iValue END) AS iTargetUtilitySum,
       count(CASE WHEN f.szFact = 'weighed' THEN f.iValue END) AS iTargetUtilityCount,
       sum(CASE WHEN f.szFact = 'weighed' THEN f.iBaseValue END) AS iTargetBaseSum,
       count(CASE WHEN f.szFact = 'weighed' THEN f.iBaseValue END) AS iTargetBaseCount
FROM Fact AS f
CROSS JOIN Participant AS p
  ON p.iArchiveID = f.iArchiveID AND p.iParticipantID = f.iParticipantID
GROUP BY p.szLeaderKey, bHumanPlayed
ORDER BY p.szLeaderKey, bHumanPlayed DESC;
```

| Column | Meaning |
|---|---|
| `szLeaderKey`, `szLeaderName` | The leader's XML type key, and a display name of it from the file. If the participants of the row have several names (games in several languages), the last of them in the order of their bytes. The two rows of one leader can therefore show two names |
| `bHumanPlayed` | 1 for the participants that a person played, by the rule above; 0 for those that the AI played |
| `iAppearances` | The participants with this leader in the games of the window |
| `iWins` | The winners among them: the participant that a game names as its winner, and every living member of that participant's team |
| `iEliminations` | Their deaths, also one that the game had not confirmed when it ended. A civ that was brought back and died again counts twice |
| `iConquests` | The deaths of others with the cause `CONQUERED` whose last city one of them took |
| `iScoreSum`, `iScoreCount` | The scores at the ending of those that were alive then, and how many those are |
| `iDeclaredDirect`, `iDeclaredHired`, `iDeclaredOther` | The wars that they declared, by `szCauseKey`: `DIRECT`, `HIRED`, and the rest (`EVENT`, `QUEUED`, `FOLLOWER`) |
| `iReceivedDirect`, `iReceivedHired`, `iReceivedOther` | The wars of which they were the target, likewise |
| `iWarsWon`, `iWarsLost` | The wars that ended with a loser (a capitulation or an elimination): as the other side, and as the loser |
| `iDeclarerUtilitySum`, `iDeclarerUtilityCount`, `iDeclarerBaseSum`, `iDeclarerBaseCount` | The sum of `iDeclarerUtility` over the wars that they declared, and how many of those wars have a value; the same for `iDeclarerBaseUtility` |
| `iTargetUtilitySum`, `iTargetUtilityCount`, `iTargetBaseSum`, `iTargetBaseCount` | The sum of `iTargetUtility` over the wars in which they were the side that the declarer was weighed against (`iAgainstParticipantID`: the target, or the target's master), and how many of those have a value; the same for `iTargetBaseUtility`. A war without an evaluation record, as the DLL of #46 wrote it, is in none of these four |

A sum without a value is empty (`NULL`) and its count is 0: no utility is
not a utility of 0.

**Per ordered pair of leaders,** A against B. Human-played and AI-played
participants are not apart here:

```sql
-- archive query: pairs
-- One row per ordered pair of leaders that took part in one game of the
-- window: A, who declares, conquers or is capitulated to, against B.
WITH Newest (iArchiveID) AS (
  SELECT iArchiveID FROM Game
  WHERE iModID = 14223                      -- edit: the mod's ID
    AND szRulesetKey = 'AdvCiv.types.1'     -- edit: the ruleset key
  ORDER BY iArchiveID DESC
  LIMIT 10                                  -- edit: the newest N games; -1 for all
),
Fact (iArchiveID, iA, iB, szFact, szCause,
      iUtility, iBaseUtility, iTargetUtility, iTargetBaseUtility) AS (
  -- Two participants of one game
  SELECT a.iArchiveID, a.iParticipantID, b.iParticipantID, 'together', '',
         NULL, NULL, NULL, NULL
  FROM Newest CROSS JOIN Participant AS a ON a.iArchiveID = Newest.iArchiveID
  CROSS JOIN Participant AS b
    ON b.iArchiveID = a.iArchiveID AND b.iParticipantID <> a.iParticipantID
  UNION ALL
  -- Their first contact, told for both orders
  SELECT c.iArchiveID, c.iParticipantID, c.iOtherParticipantID, 'met', '',
         NULL, NULL, NULL, NULL
  FROM Newest CROSS JOIN Contact AS c ON c.iArchiveID = Newest.iArchiveID
  UNION ALL
  SELECT c.iArchiveID, c.iOtherParticipantID, c.iParticipantID, 'met', '',
         NULL, NULL, NULL, NULL
  FROM Newest CROSS JOIN Contact AS c ON c.iArchiveID = Newest.iArchiveID
  UNION ALL
  -- A war that A declared on B
  SELECT w.iArchiveID, w.iDeclarerParticipantID, w.iTargetParticipantID,
         'declared',
         CASE WHEN w.szCauseKey IN ('DIRECT', 'HIRED') THEN w.szCauseKey
              ELSE 'OTHER' END,
         NULL, NULL, NULL, NULL
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  UNION ALL
  -- What a war was worth to A, its declarer, and to B, the side that A was
  -- weighed against: the target, or the target's master
  SELECT w.iArchiveID, w.iDeclarerParticipantID, w.iAgainstParticipantID,
         'weighed', '',
         w.iDeclarerUtility, w.iDeclarerBaseUtility,
         w.iTargetUtility, w.iTargetBaseUtility
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  WHERE w.iAgainstParticipantID IS NOT NULL
  UNION ALL
  -- B capitulated to A
  SELECT w.iArchiveID,
         CASE WHEN w.iLoserParticipantID = w.iDeclarerParticipantID
              THEN w.iTargetParticipantID ELSE w.iDeclarerParticipantID END,
         w.iLoserParticipantID, 'capitulation', '',
         NULL, NULL, NULL, NULL
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  WHERE w.szEndKey = 'CAPITULATION' AND w.iLoserParticipantID IS NOT NULL
  UNION ALL
  -- A took B's last city by conquest
  SELECT x.iArchiveID, x.iTakerParticipantID, x.iParticipantID, 'conquest', '',
         NULL, NULL, NULL, NULL
  FROM Newest CROSS JOIN Elimination AS x ON x.iArchiveID = Newest.iArchiveID
  WHERE x.szCauseKey = 'CONQUERED' AND x.iTakerParticipantID IS NOT NULL
)
SELECT a.szLeaderKey AS szLeaderKeyA,
       max(a.szLeaderName) AS szLeaderNameA,
       b.szLeaderKey AS szLeaderKeyB,
       max(b.szLeaderName) AS szLeaderNameB,
       count(DISTINCT CASE WHEN f.szFact = 'together' THEN f.iArchiveID END) AS iGamesTogether,
       count(DISTINCT CASE WHEN f.szFact = 'met' THEN f.iArchiveID END) AS iGamesMet,
       sum(f.szFact = 'declared' AND f.szCause = 'DIRECT') AS iWarsDirect,
       sum(f.szFact = 'declared' AND f.szCause = 'HIRED') AS iWarsHired,
       sum(f.szFact = 'declared' AND f.szCause = 'OTHER') AS iWarsOther,
       sum(f.iUtility) AS iDeclarerUtilitySum,
       count(f.iUtility) AS iDeclarerUtilityCount,
       sum(f.iBaseUtility) AS iDeclarerBaseSum,
       count(f.iBaseUtility) AS iDeclarerBaseCount,
       sum(f.iTargetUtility) AS iTargetUtilitySum,
       count(f.iTargetUtility) AS iTargetUtilityCount,
       sum(f.iTargetBaseUtility) AS iTargetBaseSum,
       count(f.iTargetBaseUtility) AS iTargetBaseCount,
       sum(f.szFact = 'capitulation') AS iCapitulations,
       sum(f.szFact = 'conquest') AS iConquests
FROM Fact AS f
CROSS JOIN Participant AS a
  ON a.iArchiveID = f.iArchiveID AND a.iParticipantID = f.iA
CROSS JOIN Participant AS b
  ON b.iArchiveID = f.iArchiveID AND b.iParticipantID = f.iB
GROUP BY a.szLeaderKey, b.szLeaderKey
ORDER BY a.szLeaderKey, b.szLeaderKey;
```

| Column | Meaning |
|---|---|
| `szLeaderKeyA`, `szLeaderNameA`, `szLeaderKeyB`, `szLeaderNameB` | The pair. Both orders have a row. A leader has a row with itself if two participants of one game had it. A name is the last, in the order of their bytes, of the names that the leader has in the games of the row |
| `iGamesTogether` | The games in which both took part |
| `iGamesMet` | Of those, the games that have a contact row for the two. Contacts are recorded between the leaders of teams: a team's other members have none of their own. A savegame of the DLL of #46 that had ended has none at all |
| `iWarsDirect`, `iWarsHired`, `iWarsOther` | The wars that A declared on B, by cause |
| `iDeclarerUtilitySum`, `iDeclarerUtilityCount`, `iDeclarerBaseSum`, `iDeclarerBaseCount` | What the wars that A declared were worth to A where B was the side that A was weighed against, with the number of values; and the same without what the archive adds |
| `iTargetUtilitySum`, `iTargetUtilityCount`, `iTargetBaseSum`, `iTargetBaseCount` | What starting those wars would have been worth to B, likewise |
| `iCapitulations` | The wars between the two that ended with B capitulating to A |
| `iConquests` | The deaths of B with the cause `CONQUERED` whose last city A took |

A declaration on a vassal is counted as a war in the row of A against the
vassal, and its two values are in the row of A against the vassal's
master, whom they are about.

**The games per kind of ending:**

```sql
-- archive query: endings
-- The games of the window by the kind of their ending.
WITH Newest (iArchiveID) AS (
  SELECT iArchiveID FROM Game
  WHERE iModID = 14223                      -- edit: the mod's ID
    AND szRulesetKey = 'AdvCiv.types.1'     -- edit: the ruleset key
  ORDER BY iArchiveID DESC
  LIMIT 10                                  -- edit: the newest N games; -1 for all
)
SELECT g.szEndKey, count(*) AS iGames
FROM Newest CROSS JOIN Game AS g ON g.iArchiveID = Newest.iArchiveID
GROUP BY g.szEndKey
ORDER BY g.szEndKey;
```

**Tested.** [`tests/test_sqlite_archive.py`](../tests/test_sqlite_archive.py)
takes the three blocks out of this file by their first lines and runs them
as they stand, with Python's own SQLite and not the DLL's 3.55.0 (3.53.1 on
the host of this run; a database browser has yet another). A block that is
missing, renamed, there twice or out of order fails the test. When this
step was checked, the three statements were also run by hand with the
DLL's own 3.55.0, on the test's two files and on a file of six games that
was typed in for the purpose: the same rows as with Python's SQLite, cell
for cell. No test repeats that.

- **Every number of a known case.** The test writes an archive file of
  thirteen games through `archiveGame`, recorded by the functions of
  `CvGame.cpp`. Ten are in the window, in four shapes: six that a person
  retires from; two with five wars each (a hired war, a capitulation, a
  declaration on a vassal that is weighed against its master, a follower
  war, a conquest, a war by a person); one under AI Auto Play, with a team
  of three of which one is dead, a civ that cedes its last city, a colony
  in its slot under the same leader, and a death that is not confirmed;
  and one savegame as the DLL of schema version 2 left it, archived at its
  load. Three are outside: the eleventh game of its kind, a game of another
  mod ID, and a game whose ruleset key a hand has changed in the file. The
  6 rows of the first statement, the 21 of the second and the 2 of the
  third are compared, cell by cell, with values that were worked out by
  hand and are spelled out in the test with their reasons.
- **The window, edited** as said above: every game, the newest one, the
  newest two, the newest eleven, another mod's ID, another ruleset key, a
  mod ID that no game has.
- **The game that a hand has changed** fails the DLL's check of its record
  hash, and no statement can tell.
- **A leader under several names.** In a copy of the file a hand gives
  one leader a second and a third name and another leader a second one, in
  one game each. Every row of the first two statements shows the last, in
  the order of their bytes, of the names that the leader has in the row's
  own games.
- **Time.** On the test's file of 100 games of 18 civs (839,680 bytes) each
  statement runs in under a second, as it stands and with the window
  opened to all 100 games. Measured over a dozen runs, some of them beside
  other work of the host: 1.4 to 3 ms, 7 to 14 ms and less than 0.1 ms for
  the newest ten; 14 to 28 ms, 79 to 112 ms and less than 0.1 ms for all
  100.
- **66 deliberate breakages** of the three statements and their blocks,
  each in a copy of this file: all make the test fail. Five had passed
  earlier forms of the known case, and are why it has a savegame of the DLL
  before this one, one leader twice in a game with a contact each, a second
  kind of victory, and a living civ with a score of 0. The check of this
  step made 29 more of its own: 25 made the test fail. The four that
  passed showed another name of a leader than the last one (the first, or
  any), in either statement, and are why the test gives leaders several
  names; all 29 fail it now.
<!-- XANA: 12-21-2026 The summary's queries for a database browser (Claude) -->

### The branch SQLiteSerialize-ChatGPT is taken in (Build B, step B1)

<!-- XANA: 12-23-2026 Build B, steps B1 to B3 (Claude) -->
The branch `SQLiteSerialize-ChatGPT` was developed apart from this one, by
another assistant in one of XANA's other chats, on top of the record of the
fourth run (`ea67f20`). Buildkite #48, #49 and #51 built it with MSVC 7.1.
It was merged on December 23, 2026 without a conflict; the code of the merge
is that of the branch's head, `cd07c1a`. Its own documents describe it and
are not repeated here:

| Document | What it describes |
|---|---|
| [SQLiteRevival.md](SQLiteRevival.md) | Per-game schema version 4: `LastCityLoss.iEliminationsBefore`, so that two conquests of one participant on one turn each get their taker ([gap 13](#known-gaps-of-build-a)); a colony that returns to life rejoins the lists of the living, and a returning major civ gets its UWAI cache back ([gap 23](#known-gaps-of-build-a)). Buildkite #48 |
| [SQLiteRegeneratedSessions.md](SQLiteRegeneratedSessions.md) | A regenerated single-player map starts with one session ([gap 24](#known-gaps-of-build-a)). Buildkite #49 |
| [SQLiteLoopMastery.md](SQLiteLoopMastery.md) | A reducer in C++03 (`CvLoopMastery.cpp`, compiled into the DLL and called by nothing) and a laboratory, `tests/loop_mastery`, for a history of victories by leader and victory type. Buildkite #51. Its proposal for the seed is taken up by the [decisions of December 23](#what-waits-for-build-b) in another shape: a table per leader row, civilization, labels and victory type over all games |

Where those documents say "this branch", they mean the branch they were
written on; since the merge its code is here.

**How it was checked before the merge.** Its eleven test drivers
(`tests/test_*.py`) and the four programs of the laboratory ran on the host
at the branch's head, with this branch's SQLite library, and again on the
merged tree: all passed. The statements of schema version 4 were read
against the source: a loss of a last city remembers how many eliminations
the game has had, and a death may use the note only if no elimination of
that participant has that number or a higher one. The archive's last check
of completeness now excuses missing settings, names and standings only for
a game with an upgrade from a version below 3, so that an upgrade from 3 to
4 does not excuse them. The console check has run `ALTER TABLE ... ADD
COLUMN` on both Windows builders since #48, which Build A had avoided
because no build of the library had.

**An independent review of the game code.** The merge changes three places
outside the database: `CvAgents::playerSetAliveInGame`, `CvPlayer::setAlive`
and `CvGame::regenerateMap`. No host test of this branch compiles them, and
the branch's own tests compile parts of them against stand-ins. A reviewer
that had not seen them before read them against the surrounding source. It
found no defect that the changes introduce, and confirmed three things as
real faults of the base that they repair: a returning player was entered
into the lists of the living a second time if its team had living members,
a minor civ was entered among the major civs, and a returning major civ kept
a UWAI cache without its military branches, which made the next savegame
unreadable. It found this on the same path:

1. **A returning player's histories ended on the turn of its death**, and
   the AI read them up to the turn before the current one as soon as the
   player was back: a read beyond the end of the arrays for a player that
   returns on a later turn than it died on. The base had it for a returning
   civ without a parent; the merge brought a returning colony to the same
   place. **Fixed** in `CvPlayer::setAlive` (the histories are filled up
   with -1, which the readers leave out, as for a player that joins late).
   `tests/test_colony_revival.py` returns a colony five turns after its
   death and fails without the fix.
2. **The replay's message about a reload can repeat a number:** a load
   (the message says 2), Regenerate Map (the count is 1 again, the replay's
   messages stay), a save and a load give a second message with 2.
   Cosmetic, and left as it is.
3. **A dead team that Python or WorldBuilder makes a vassal, and that
   returns to life later,** would be entered twice among its master's
   living vassals. Not seen and not likely; a Debug build would assert.

**For whoever builds a mechanic that brings civs back to life** (none is
built here), two facts of the game that the review read on that path and
that no change touches:

- A vassal that dies keeps its master: the deal ends without the vassalage
  being lifted (`CvDeal::endTrade` leaves that out when a party is dead). A
  colony that returns is still a vassal, and no deal is left that could end
  it.
- A team that dies ends all of its wars, the one with the barbarians
  included (`CvTeam::changeAliveCount`), and a return declares none. A team
  of one that returns is at peace with everybody, the barbarians too.

Per-game schema version 4 means that a savegame of this code is refused by
the DLL of #47, and the game goes on without a database there.
<!-- XANA: 12-23-2026 Build B, steps B1 to B3 (Claude) -->

### The console check, and the time stamp (Build B, step B2)

<!-- XANA: 12-23-2026 Build B, steps B1 to B3 (Claude) -->
The time stamp of an archived game is made of whole numbers since this
step: [step A12](#the-archive-file-build-a-step-a12) has the details.

The file section of the console check
([above](#the-console-check-opens-a-file)) has ten checked lines more,
77 in all (nine with this step, the tenth with step B6), for what Build B
calls and no build of this library has run on the Windows compiler
(`file_seed` in `BuildSQLite/check-file.h`):

| Line | What it shows |
|---|---|
| `a file opened for reading only` | `SQLITE_OPEN_READONLY` on a file that is there: reads work, a write gives 8, nothing has changed |
| `for reading only what is not there` | 14, and no file has been made |
| `a value beyond the limit on lengths` | `sqlite3_limit` with `SQLITE_LIMIT_LENGTH`: a value in the file that is longer is not loaded (18), while its length can still be asked |
| `a statement stopped after a count of steps` | `sqlite3_progress_handler`: 9 at the 50th call, and the same statement runs through without it |
| `schemas that are not trusted` | `PRAGMA trusted_schema = OFF` |
| `a cell judged by its type and its bytes` | `typeof` for the five kinds of value, and the bytes of a text beside its characters |
| `the vote of a game, rounded and limited` | The mean of nine sums, rounded half away from zero and limited to 50 either way, with no negative operand in the division: `3 -3 0 0 1 -42 50 -50 0` |
| `a strict table without rowid` | The shape of the seed's pair table: `STRICT, WITHOUT ROWID`, read back in the order of its key; a text where a number belongs is refused (19) |
| `an image copied into a file that exists` | `sqlite3_backup_init`, `_step` and `_finish` from a deserialized image into a file that holds another database: the file then has the image's table, page size and nothing else |
| `the copy is deleted` | The second file of the section is gone |

`tests/test_sqlite_serialize.py` expects every line, plain and with the
sanitizers. MSVC 7.1 compiled and ran these lines in
[Buildkite #52](#msvc-71-buildkite-52), on both builders: all 77 as
expected.
<!-- XANA: 12-23-2026 Build B, steps B1 to B3 (Claude) -->

### A changed civilization gets its own participant (Build B, step B3)

<!-- XANA: 12-23-2026 Build B, steps B1 to B3 (Claude) -->
[Gap 9 of Build A](#known-gaps-of-build-a): `CvPlayer::changeCiv` changes a
player's civilization in place. In a running game only Python calls it; True
Starts calls it before the game is registered, when nothing is recorded.
After such a change the newest row of the player's slot kept the old
civilization, and the hooks for personality and control, which write only
for a slot whose newest row has the player's civilization, wrote nothing
more for it. XANA decided on December 23, 2026 to record the change.

`CvPlayer::changeCiv` ends with a call of `CvGame::recordCivChange`. For a
living major civ in a game that records history, whose slot's newest row
has another civilization, it writes:

- **a new row in `Participant`,** through `recordParticipant`, as for a
  colony that takes over a slot: the leader that the player has, the new
  civilization, the turn, no parent. With it come the name, the first row of
  its leader head and personality, and who plays it if that is not the AI;
- **a row in `Contact` for every team that its team has met,** with the turn
  that the game has kept for that contact (`CvTeam::getHasMetTurn`), and the
  flag for an inherited war if the two are at war without an open war row.
  Under its new civilization the participant has met nobody yet, and a
  reader counts by participant. The rows name the team's leader, so a
  member that is not its team's leader gets none;
- **one line for the log:**
  `participant 4: slot 4 has another civilization, turn 30 (was participant 3)`.

**The former row stays** and is superseded like the former holder of a
colony's slot: it gets no elimination, and at the ending its score is 0 and
it is "not alive" (`ParticipantEnd`, [step A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11)).
A war that is running keeps naming it and ends by its team numbers as
before. **A reader of the archive can tell the two cases apart:** a slot's
former holder that died has a row in `Elimination`; one whose civilization
was changed has none, and the next row of its slot begins on the turn of
the change.

Nothing is written when the newest row has the player's civilization
already, for a slot without a row, for a dead player, a minor civ or a
player without a civilization, and while the game does not record history
(before it is registered, after its ending, without a database). A
civilization key that no command takes makes the game give up its database,
as for any participant.

Known and accepted:

1. **A dead player whose civilization is changed, and who returns to life
   later,** has a row with the old civilization, and its changes of
   personality and control are not recorded: the gap as it was, for this one
   order of events.
2. **A contact row of the new participant can have a turn before the turn
   that it joined on:** the turn is that of the teams' first contact.
3. **Not seen in a game.** `CvPlayer::changeCiv` is compiled by no host
   test; a rule for the text holds the call.

`tests/test_sqlite_savegame.py`: a change while a war is running, told a
second time, a later change of personality (it goes to the new row), the
end of the war, a save and a load, the ending and the archive (the winner
is the new participant, the former one has no elimination); the cases in
which nothing is written; and three rules for the text.
<!-- XANA: 12-23-2026 Build B, steps B1 to B3 (Claude) -->

### Per-game schema version 5: the tables of the seed (Build B, step B4)

<!-- XANA: 12-23-2026 Build B, steps B4 to B9 (Claude) -->
The seed is the summary of past games that a new game copies out of the
archive file. It lives in six tables of the game's own database, which
schema version 5 adds
([`CvGameDatabaseSchema.h`](../CvGameCoreDLL/CvGameDatabaseSchema.h): seven
steps, the six tables and one index). All are `STRICT`; a key is stored
once, and the other tables name its row by a number.

| Table | One row per | Holds |
|---|---|---|
| `SeedInfo` | game (one row, or none) | What became of the seed (`szStateKey`), the version of the rules that summed it (`iSeedVersion`, 1), what was asked (`iGamesAsked`, `iMinTurns`), and what the reader made of the file's games: `iGamesSeen`, `iGamesInHistory`, `iGamesUsed`, and those that it left out, `iGamesChanged`, `iGamesShort`, `iGamesOld`, `iGamesBeyond`. Since version 6 ([step B10](#the-seed-is-of-the-games-own-series-and-season-build-b-step-b10)): `szScopeKey` and `iGamesOutside` |
| `SeedLabel` | series and season of past games | `szSeries`, `szSeason` (either may be `NULL`: none) |
| `SeedLeader` | leader head, personality and who played | `szLeaderKey`, `szPersonalityKey` (`NULL`: none on record), `szPlayedKey` (`AI`, `PLAYER`, `MIXED`), and 24 numbers: `iAppearances`, `iWins`, `iEliminations`, `iConquests`, `iScoreSum`, `iScoreCount`, `iTurnsPlayer`, `iTurnsAI`, wars declared and received by cause (`iDeclaredDirect`, `iDeclaredHired`, `iDeclaredOther`, `iReceivedDirect`, `iReceivedHired`, `iReceivedOther`), `iWarsWon`, `iWarsLost`, and the eight sums and counts of utilities |
| `SeedPair` | ordered pair of leader rows, A and B | `iGamesTogether`, `iGamesMet`, the wars that A declared on B by cause, `iCapitulations` (of B to A), `iConquests` (of B by A), `iVoteSum` and `iVoteCount` (A's votes on war with B), and the eight sums and counts of utilities of A's wars that were weighed against B |
| `SeedVictory` | leader row, label, civilization, victory | `iGamesEnabled`, `iGamesRetired`, `iWins`, `iWinsUnverified` |
| `SeedEnding` | kind of ending | `iGames` of the window |

`SeedPair`, `SeedVictory` and `SeedEnding` are read by their whole key only
and are `WITHOUT ROWID`. An index on the three keys of `SeedLeader` finds a
leader's rows.

**No row in `SeedInfo` means that the game never asked:** a savegame from
before this version. It is upgraded like any older savegame, gets the six
tables empty and stays without a seed.

An empty database of version 5 is an image of 39,936 bytes (39 pages; 28
under version 4). The seven steps are frozen since step B7, which is the
first to fill them
([the rule](#rules-for-code-that-uses-the-database), and the hash in
`tests/test_sqlite_savegame.py`).

### The seed's rows are judged and written as a whole (Build B, step B5)

The rows travel from the reader to the tables as a plain structure
([`CvSeedData.h`](../CvGameCoreDLL/CvSeedData.h), `Seed::Stage`): lists of
labels, leader rows, pairs, victory rows and endings, in the order of
their keys, and the numbers for `SeedInfo`. A pair and a victory row name
their leader rows by their place in the list.

`SQLSeedData` ([`CvSQLStructs.h`](../CvGameCoreDLL/CvSQLStructs.h)) has:

- **`validate`,** which uses no database: every key well-formed UTF-8 of at
  most 127 bytes and not empty (a personality key and a label may be
  empty), every count not negative, each list in the strict order of its
  key, every place that a row names within its list, and the whole within
  the limits: 1,024 labels, 4,096 leader rows, 65,536 pairs, 65,536 victory
  rows, 64 endings, and 4 MiB by a reckoning of 4 bytes a number and 12 a
  row. It returns what is wrong in at most 12 characters (`too large`,
  `bad counts`, `bad label`, `bad leader`, `bad pair`, `bad victory`,
  `bad ending`, `bad order`). **A seed beyond a limit is not cut down:**
  the game gets none.
- **`publish`,** which writes the rows in one transaction, the row of
  `SeedInfo` with `SEEDED` last. If a command fails, the transaction is
  rolled back and no row of the seed is there.
- **`setInfo`,** which writes the row of `SeedInfo` alone, for a game
  without a seed.

Fourteen commands write the rows, none of which may arrive from the
network: `SeedLabelAdd`, `SeedLeaderAdd`, `SeedLeaderSetStanding`,
`SeedLeaderSetWars`, `SeedLeaderSetUtility`, `SeedLeaderSetTargetUtility`,
`SeedPairAdd`, `SeedPairSetVote`, `SeedPairSetUtility`,
`SeedPairSetTargetUtility`, `SeedVictoryAdd`, `SeedEndingAdd`,
`SeedInfoAdd`, `SeedInfoSetLeftOut`. A wide row is an insert and up to
four commands that set groups of its numbers; a group of zeros is not
written. The DLL has 36 commands with them.

On the host, 3,000 leader rows and 40,000 pairs are 83,001 commands and
take about a second in a build that is not optimized; the image grows
from 39,936 to 1,575,936 bytes. The five games of XANA's file of the sixth run give 38 leader rows and
614 pairs.

### The reader of the seed (Build B, step B6)

`CvDatabaseManager::readSeed`
([`CvDatabaseManager.cpp`](../CvGameCoreDLL/CvDatabaseManager.cpp), the
block "The reader of the seed") sums the seed out of the archive file. It
is given the mod's ID, the ruleset key, the new game's own ID, N and the
least number of turns, and fills a `Seed::Stage`. It writes nothing: not
to the file's tables, and not on the game's connection.

**How the file is opened.** A connection of its own, for the length of the
call. No folder is made and no file is created. The file is opened for
writing too, unless `SQL_ARCHIVE_WRITE` is 0, so that SQLite can play back
the journal of a write that died; with the switch at 0 it is opened for
reading only. Then, in this order: temporary data in memory; no value of
more than a million bytes is loaded; the file's first bytes are looked at
before SQLite reads it as a database (not SQLite, WAL, UTF-16: refused);
triggers and views off, the file's schema not trusted, and
`PRAGMA query_only`; a count of SQLite's steps; one read transaction for
everything that follows; and the check that the file is the archive's
(`identifyArchive`, as for a write).

**Which games count.** Those of the same mod ID and ruleset key, the
newest first, without the game that asks, and no more than 5,000 (what
lies beyond is counted, `iGamesBeyond`). Since
[step B10](#the-seed-is-of-the-games-own-series-and-season-build-b-step-b10)
the window is taken only from the games with the new game's own series
and season, unless the scope is widened. For each:

1. A game of `iMinTurns` turns or fewer is passed over (`iGamesShort`).
2. A game with an upgrade row from a schema version below 3 is passed over
   (`iGamesOld`): it has no contacts, evaluations or control rows.
3. Its record hash is computed anew and compared
   ([step A12](#the-archive-file-build-a-step-a12)).
4. Every cell that the reader takes is judged: its type; a number within
   32 bits; a flag 0 or 1; a key as a command takes it; a score not below
   0; participants and personality rows numbered from 0 without a gap;
   every participant, personality row, winner, taker, loser and team
   leader that a row names is one that the game has; a contact names the
   lower participant first; a participant's control rows in the order of
   their turns.
5. What one game may have: 128 participants, a contact for each pair of
   them, 64 victories that were enabled, and 20,000 rows of any other
   table. Far more than a game writes, and few enough that a game made to
   be slow costs little.

A game that fails 3, 4 or 5, or has a value too long to load, is left out
(`iGamesChanged`); the others count. The two labels are not under the
record hash and may be edited: a label that is an empty text, as a
database browser leaves a cleared cell, is no label. A game whose mod ID
or ruleset key cannot be compared (another type, or a text too long to
load) is not a game of this mod and ruleset. **A game that is left out takes no
place among the newest N.** The games that pass are the victory history
(`iGamesInHistory`); the newest N of them are the window (`iGamesUsed`).

**Who a row is about** (the decisions of December 23, 2026):

- A participant counts under the leader head and the personality of its
  newest personality row (its own leader key and no personality if it has
  none).
- Its turns run from its joining to the first of: its last elimination,
  if it was not alive at the ending; the joining of the next participant
  of its slot (a colony's successor, or a
  [changed civilization](#a-changed-civilization-gets-its-own-participant-build-b-step-b3));
  the game's end. A person's turns are the spans that begin with a control
  row `HUMAN`.
- `PLAYER` if a person played at least nine tenths of its turns, `AI` if
  at most one tenth, `MIXED` otherwise; in whole numbers. A participant
  without a turn goes by its last control row.
- In the facts of a war, the two sides of its evaluation count under the
  personality rows that the evaluation names. So **a leader row can be
  without an appearance:** a leader that went to war under one personality
  and ended the game under another.

**What is summed.** The window feeds the leader rows, the pairs and the
endings; the whole victory history feeds the victory rows.

- **Leader rows:** as the first of the
  [three queries](#what-a-new-game-would-receive-three-queries-for-a-database-browser),
  and the turns by a person and by the AI.
- **Pairs:** as the second query, and the vote. A pair has a row only if
  the two met, were at war or one took the other's last city, in a game of
  the window; then both orders have a row.
- **The vote of A on war with B, one per game** (A of the kind `AI`): the
  mean base utility of A's own declarations on B (cause `DIRECT`, war plan
  `LIMITED` or `TOTAL`, with a base utility), rounded to a whole number, a
  half away from zero, and limited to 50 either way. A declaration on a
  vassal is a vote on its master, as recorded. Without such a declaration:
  0 if the two met and were never at war in that game (an inherited war is
  a war); no vote otherwise. Four games of +40 give 160 and 4; one of +40
  and three at peace give 40 and 4; two of +40 and two of -40 give 0 and 4.
- **Victory rows,** per leader row, label, civilization and victory, once
  per game: the victory was enabled; the game was retired; a win, if the
  game's winner is the participant or it is a living member of the
  winner's team and the victory is the game's. A game won by a victory
  that it did not list counts as `iWinsUnverified`.

**What costs the game its seed, and what does not.** One bad game is left
out. The file as a whole gives no seed, and never a part of one, if it
cannot be opened or read, is not the archive's, is held by another program
for longer than two seconds, or is beyond a limit:

| Reason | When |
|---|---|
| `no path`, `open failed` | The path cannot be had, or SQLite cannot open the file (with its code, 14 for a folder of that name) |
| `not SQLite`, `WAL mode`, `UTF-16` | By the file's first bytes |
| `not ours` | It is not the archive's: another application ID, a version below this DLL's, a table or column missing, a view in a table's place |
| `file busy` | Another program holds the file |
| `unreadable` | SQLite failed otherwise. With code 776: a journal has to be played back and the file may only be read |
| `too large` | SQLite's steps (a hundred million, counted by the thousand in statements of that length), the reader's own work (twenty million steps; a game of 18 civs in the window is about a thousand), more than 4,096 leader rows or 65,536 pairs or victory rows, or a sum beyond 32 bits |
| `settings`, `no lock`, `wrong thread` | The connection could not be set up as said above; no read transaction; not the game's thread |

A file of 0 bytes is no file to SQLite's file layer, on Windows as on the
host. An archive without a game gives a seed without a row.

**Time.** On the host a game of 18 civs with 153 contacts and 60 wars
takes about a millisecond, half of it for the record hash; a file of 100
such games 0.1 seconds, whatever N is, because every game is checked for
the victory history. XANA's file of the sixth run takes 5 milliseconds.
A file made to be slow is held by the limits: what one game may have, the
count of the reader's own work (twenty million steps; a game of 128
participants in the window is some seventeen thousand) and the count of
SQLite's steps. A game of 30,000 victories "enabled" is left out in a
hundredth of a second.

**Tested** by [`tests/test_sqlite_seed.py`](../tests/test_sqlite_seed.py),
the twelfth driver, with three answers for the same file: the rows that the
reader stages, the rows in the game's tables after `publish`, and the rows
by a reading of the rules in Python against the archive's tables. They
agree for 720 random games in 60 files, each asked in six ways. On files
of plain games the three queries of these docs give the same numbers. The
rules above are checked against values worked out by hand; a changed cell
under its hash (12 kinds) and under a hash computed anew (33 kinds of cell
that no game writes) leaves that game out and the others in. Two details
were moved for the reader: `isWellFormedUTF8` is now the manager's
(`CvSQLCommand` calls it), and the body of `isRecordIntact` is a function
that the reader calls too.

### A new game asks for its seed (Build B, step B7)

`CvGame::registerInDatabase` ends with `seedFromArchive`, after the
contacts and before its line `game registered`: the game asks the reader
once, has the rows judged (`validate`) and written (`publish`), and gets
the one row of `SeedInfo`. **A savegame is never seeded again, so a game
is the same wherever it is loaded.** Regenerate Map makes another game,
which asks anew. Nothing in the DLL acts on the seed.

Two entries in `Assets/XML/GlobalDefines_advc.xml`, and a third since
[step B10](#the-seed-is-of-the-games-own-series-and-season-build-b-step-b10),
`SQL_ARCHIVE_SEED_SCOPE`:

| Entry | Default | Meaning |
|---|---|---|
| `SQL_ARCHIVE_SEED_GAMES` | 10 | The N of the window. 0: no seed, and nothing looks for the file. -1 or less: every game. More than 1000 counts as 1000. A missing entry, or one that is not a number, counts as 10 |
| `SQL_ARCHIVE_SEED_MIN_TURNS` | 10 | A game of this many turns or fewer is passed over. 0 or less: none is. `CvGame::testVictory` does nothing in the first ten turns, so no game of that length was won |

One line in the log says what became of the seed, before the line
`game registered`, which then tells the image and the commands that the
game starts with:

| Line | `szStateKey` | Screen |
|---|---|---|
| `seed: off` | `OFF` | `game registered` |
| `seed: none (no archive file)` | `NO_FILE` | `game registered` |
| `seed: none (1 seen, 0 in the victory history, 1 short)` | `EMPTY` | `game registered` |
| `seed: 4 games, 38 leaders, 614 pairs (5 seen, 4 in the victory history, 1 short)` | `SEEDED` | `game registered; seed: 4 games, 38 leaders, 614 pairs` |
| `seed: left out: file busy` (any reason of the reader or of `validate`, with SQLite's code) | `REFUSED` | The line, as a problem |
| `seed: left out: not written` | `FAILED` | The line, as a problem |

The words in brackets name the games that were seen, those in the victory
history, and each kind that was left out if there is one: `short`, `old`,
`changed`, `not looked at`.

`FAILED`: a row could not be written although it had been judged (the
database is full, or there is no memory). The transaction is rolled back
and the game goes on without a seed. If not even the row of `SeedInfo` can
be written, the game gives up its database, as for any record
(`given up: the seed's state could not be written`).

A registration has one command more than before (the row of `SeedInfo`),
and with a seed one or more for each of its rows.

### The debug copy (Build B, step B8)

The game's own database is in memory and in savegames, where no database
browser can look. With `SQL_DEBUG_EXPORT` at 1 in
`Assets/XML/GlobalDefines_advc.xml` (0, the default: no file, no folder and
no line), the game writes a copy of it into

`Documents\My Games\CvGameArchive\CvGameDebug.sqlite`

when a game has been set up (with its seed), when a savegame has been
read, and when the game's ending has been recorded, after the archive's
write. Each copy replaces the one before, of whatever game. Nothing reads
the file.

`CvDatabaseManager::exportDebugCopy` asks the game's connection for a copy
of its image and for nothing else. A second connection opens that copy in
memory and marks it (application ID 1131824964, "CvGD"; the game's own
image has 0, the archive file 1131824961). A third one writes the file
with SQLite's backup: every page in one transaction of the file, so that a
browser sees the copy before or the new one. **Only a file of 0 bytes or
an earlier copy, by its mark, is replaced.**

The log has `debug copy written`, or as a problem
`debug copy NOT written: <reason>`: `file busy` (a browser is in the
middle of a read, or holds the file; half a second is waited), `not ours`,
`not SQLite`, `WAL mode`, `UTF-16`, `no path (...)`, `in transaction`,
`open failed`, `write failed`, `no memory`, `no image`, `no copy`,
`wrong thread`.

The file holds what the game's database holds: also the display names of
leaders and civilizations, as the archive file does.

### The seed is of the game's own series and season (Build B, step B10)

<!-- XANA: 12-23-2026 Build B, step B10 and Buildkite #52 (Claude) -->
**Decided by XANA on December 23, 2026,** after step B9 was pushed: the
part of a seed that is about leaders and pairs of leaders comes from the
games with the new game's own labels, and a game without labels is counted
only with games without labels. A label for the single match inside a
season is left for Round 4.

**What the two labels are for.** A *series* is one pursuit that runs over
many games, such as a tournament or a career. A *season* is one edition
of it, or one stretch of time in it: the tournament of one year, the
career's games of one month. A match belongs to a season, a season to a
series. A series can have its own goal later (Round 4), and its seasons
are counted apart.

**The rule.** The leader rows, the pairs and the endings of a seed are
summed from the games of the *scope*:

| `SQL_ARCHIVE_SEED_SCOPE` | The games that count |
|---|---|
| `SEASON` (the default; also a missing entry and any other text) | Those with the new game's series and its season |
| `SERIES` | Those with its series, of any season |
| `ALL` | Every game of the mod and ruleset (what step B6 built) |

- A label that a game does not have is equal only to a label that the
  other game does not have either. A game without labels takes the games
  without labels; a season without a series is a label of its own.
- Labels are compared byte for byte: `Season 1`, `season 1` and
  `Season 1 ` are three seasons.
- The newest N are counted inside the scope. A newer game with other
  labels takes no place among them.
- **The victory rows are of every game in any case,** apart by series and
  season, so a game with other labels is still in the victory history. It
  is counted in `SeedInfo.iGamesOutside`, and the line in the log names
  such games: `seed: 1 games, 4 leaders, 2 pairs (2 seen, 2 in the victory
  history, 1 under other labels)`. A scope wider than the default is said
  at the end of the line (`, scope SERIES`).
- The first game of a new season therefore starts with
  `seed: 0 games, 38 leaders, 0 pairs (...)`: the leader rows are there for
  the victory rows, with nothing in them.

The new game's labels are read from its own settings row, as the game has
stored them, and the scope is asked once, when the game is set up. Both
can differ from game to game: a tournament wants `SEASON`, a career whose
seasons are months may want `SERIES`.

**Schema version 6** adds two columns to `SeedInfo`: `szScopeKey` and
`iGamesOutside`. A savegame of version 5 with a seed gets `ALL` there,
which is what its seed was summed from. An empty database has the same
39,936 bytes.

**The labels of an archived game can be changed afterwards** in a database
browser: they are not under the record hash
([step A12](#the-archive-file-build-a-step-a12)). Games that were played
without labels can be given a series and a season that way.

Left for Round 4: a label for the match inside a season; a goal for each
series; a scope that belongs to the series and not to the installation.

Tested: `tests/test_sqlite_seed.py` has nine games under seven pairs of
labels and asks for them in 23 ways, by hand and against the reading of
the rules in Python, and asks the random files with labels too.
`tests/test_sqlite_savegame.py` plays and archives a game with labels and
one without through the DLL's own code and sets up games of the same
season, of the next season, of the series and without labels; every text
of the XML entry; the row of `SeedInfo`; and a savegame of version 5 with
a seed. 22 deliberate breakages of this step each made a test fail.
<!-- XANA: 12-23-2026 Build B, step B10 and Buildkite #52 (Claude) -->

### Known gaps of Build B

1. **Nothing acts on the seed.** The AI's memory, Mastery Victory and the
   screens are Round 4.
2. **The time of the read grows with the file,** about a millisecond a
   game on the host, at every new game, because every game of the mod and
   ruleset is checked for the victory history. Its statements are prepared
   anew for each game; preparing them once would save a part.
3. **The record hash is no signature.** A hand that changes a cell and
   computes the hash anew passes, if the cell is of a kind that a game
   writes ([step A12](#the-archive-file-build-a-step-a12)).
4. **The three queries for a database browser are not the seed.** They sum
   by leader key and by who sat there at the start; they know no
   personality, no three kinds, no vote, and leave out no game. What a
   game has received is in its debug copy.
5. **Two participants of one leader row in one game.** The row votes 0 on
   another if one of the two met it and was never at war with it, also if
   the other fought it without a declaration of its own.
6. **A journal of a write that died, with `SQL_ARCHIVE_WRITE` at 0:** the
   file is `unreadable` until a game that may write has opened it.
7. **The game's thread waits** while the file is read, up to two seconds
   for a file that another program holds.
8. **Not in a network game:** those have no database.
9. **Compiled by no host test:** the call in `CvGame::onAllGameDataRead`.
   Rules for the text hold it.
10. **The debug copy is not the savegame's section:** it has the mark, and
    its file's change counter. Its rows are the image's.
11. **A game beyond what one game may have** (more than 128 participants,
    64 victories or 20,000 rows of a table) is left out and counted as
    changed, though nothing in it was changed.
12. **Labels are compared byte for byte** (step B10): a label typed with
    another capital or a space more is another label. It can be put right
    in the archive file afterwards.
13. **The scope belongs to the installation, not to the series:** it is
    one XML entry, asked when a game is set up. Whoever plays two series
    that want different scopes changes the entry between them.
14. **No label for the match inside a season.** Two games of the same
    series and season are told apart by their game IDs and the order of
    their arrival only.

### What to check in the game: Build B

With the Debug DLL of [Buildkite #53](#msvc-71-buildkite-53) (that of
[#52](#msvc-71-buildkite-52) lacks step B10: items 14 to 17 need it, and
with the DLL of #52 the schema is 5), `LoggingEnabled = 1`,
and the four new entries of `Assets/XML/GlobalDefines_advc.xml`
(`SQL_ARCHIVE_SEED_GAMES`, `SQL_ARCHIVE_SEED_MIN_TURNS`,
`SQL_ARCHIVE_SEED_SCOPE`, `SQL_DEBUG_EXPORT`), which no artifact of a
build holds. Set `SQL_DEBUG_EXPORT` to 1, and leave the two labels
(`SQL_ARCHIVE_SERIES`, `SQL_ARCHIVE_SEASON`) at `NONE` for items 1 to 13:
the games of the sixth run have no labels. The texts are those of
`sqlite.log`.

1. **A new game, with the archive file of the sixth run in place:**
   `seed: 4 games, 38 leaders, 614 pairs (5 seen, 4 in the victory history, 1 short)`,
   then `game registered`, then `debug copy written`. The numbers are those
   of that file; a file with more games has others: with the file of the
   [seventh run](#seventh-run-in-the-game-reported-december-23-2026) it is
   `seed: 5 games, 49 leaders, 712 pairs (6 seen, 5 in the victory history, 1 short)`. On screen
   `SQLite: game registered; seed: 4 games, ...`.
2. **`CvGameDebug.sqlite` in a database browser:** `SeedInfo` with
   `SEEDED`, 4 used and 1 short; in `SeedLeader` one row `PLAYER` for the
   leader of the 12-turn game and rows `AI` for the others, the leader of
   the Auto Play games among them with 3 appearances; `SeedVictory` with
   three wins. Close the browser's connection before going on.
3. **Save and load:** no line `seed`; `debug copy written` once more; the
   same rows in the copy.
4. **The archive file moved away, a new game:**
   `seed: none (no archive file)`. No file and no folder appears for the
   archive.
5. **The archive file held without sharing** (the PowerShell commands of
   the [fifth run](#fifth-run-in-the-game-reported-december-23-2026)), a
   new game: `seed: left out: open failed` with SQLite's code 14, as a
   problem on screen. The game has its database: `game registered`
   follows.
6. **`SQL_ARCHIVE_SEED_GAMES` at 0:** `seed: off`. Then at -1 and at 1:
   `SeedInfo.iGamesAsked` says so, and with 1 the leader rows are of one
   game while `SeedVictory` still has all.
7. **`SQL_ARCHIVE_SEED_MIN_TURNS` at 0:** the game of one turn counts too.
8. **A savegame of the DLL of #47 loaded:** `loaded and upgraded from
   version 3`, no line `seed`, the seed's tables empty in the copy, and
   the game plays on.
9. **Regenerate Map on a loaded game** (gap 24 of Build A, closed by step
   B1): `iSessions` 1 in its archive row at its ending.
10. **A dead civ brought back in WorldBuilder and conquered again on the
    same turn** (gap 13, closed by step B1): two rows in `Elimination`,
    each with its taker.
11. **`changeCiv` from the Python console in a running game** (step B3):
    `participant N: slot S has another civilization, turn T`, and the new
    row in the copy after the next save and load.
12. **An ending:** `szArchivedUTC` in the archive row is the time in UTC,
    as before (step B2), and `debug copy written` follows the archive's
    line.
13. **A browser that is reading the copy while the game ends:**
    `debug copy NOT written: file busy`.
14. **A new game with a series and a season set in the XML** (step B10):
    `seed: 0 games, 38 leaders, 0 pairs (5 seen, 4 in the victory history,
    4 under other labels, 1 short)`; in the copy, `SeedInfo.szScopeKey` is
    `SEASON` and `iGamesOutside` 4, `SeedPair` is empty and `SeedVictory`
    has its rows.
15. **That game ended and archived, then another with the same labels:**
    `seed: 1 games, ...` with `4 under other labels`.
16. **`SQL_ARCHIVE_SEED_SCOPE` at `ALL`,** a new game: every game that
    counts is in the window again, and the line ends with `, scope ALL`.
17. **Labels given to an old game in a database browser** (the two cells
    `szSeries` and `szSeason` of its row in `Game`): a new game with those
    labels has it in its window, and the game still passes its hash.
18. **A savegame of the DLL of #52 loaded** (if one was made):
    `loaded and upgraded from version 5`; a seed in it says `ALL`.
<!-- XANA: 12-23-2026 Build B, steps B4 to B9 (Claude) -->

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
   serialization document. (Until step B2 of Build B the archive file's own
   connection wrote `datetime('now')` into `szArchivedUTC`; since then the
   DLL binds a text that it has made from whole numbers. Why it matters: in
   the game a floating point number is computed with 24 bits, also a
   `double`, [seen in the seventh run](#seventh-run-in-the-game-reported-december-23-2026).)
4. **Never keep a transaction or a statement at a row across the end of a
   function that the EXE can interrupt with a save.** `saveImage` refuses to
   save inside a transaction and writes the game without a database rather
   than with a wrong one.
5. **XML type keys, not enum numbers**, for anything that will reach the
   archive: the numbers change with the order of the XML.

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
Rules that Build A added; a test holds each of the first three.

6. **A command has at most eight values and at most two text values.**
   Text is well-formed UTF-8 of at most 127 bytes. Display text goes
   through `CvSQLCommand::utf8FromWide`, any other narrow string of the
   game through `CvSQLCommand::asciiFromNarrow`, and a type key is never
   cut ([step A4](#utf-8-text-in-commands-build-a-step-a4)).
7. **No statement of the game's connection may need a temporary table, an
   automatic index or a sorter.** A command is `INSERT ... VALUES` with
   scalar subqueries, or a plain `UPDATE` (the one exception, the contact
   command, runs as a co-routine). `tests/test_sqlite_savegame.py` asks
   `EXPLAIN` for every command and every read.
8. **"Nothing new to write" is decided before a command is issued,** by a
   read that gives the same answer on every machine: an executed command
   counts in the counter and the digest also if it changes nothing. A
   savegame that lacks nothing has to load without a command.
9. **A line for the log or the screen holds fixed texts, numbers and keys
   that the DLL made:** no name, no map script's name, no folder's name and
   no path, which would hold the name of the Windows profile.
10. **A command must not be able to fail for ordinary data.** A command
    that fails all the same makes the game give up its database
    (`CvGame::giveUpHistory`): a history with a hole is not carried on.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

## Later rounds

Each is planned when it is reached.

- **Round 2, stage 2: the archive file, single player.** Build A,
  everything that writes, is built, tested on the host
  ([the archive file](#round-2-stage-2-the-archive-file-build-a-and-build-b))
  and compiled with MSVC 7.1 ([Buildkite #47](#msvc-71-buildkite-47)); its
  first run in a game is next, with the Debug DLL of #47
  ([the list](#what-to-check-in-the-game-build-a)). Build B, the
  seed with per-game schema version 4, is planned when Build A has run in a
  game ([what waits for Build B](#what-waits-for-build-b)).
  How the stage came about: a plan without a seed was reviewed on
  December 20, 2026. On December 21 the seed came into this stage; a first
  plan for that, with a seed of whole records, was reviewed, and the
  decisions that followed changed the folder and widened the stage
  (settings, names, eliminations, scores, a summary as the seed). The plan
  was rewritten, reviewed twice from outside, and approved that day. What
  stayed from the plan of December 20, as it is built now:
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
    file by `application_id`, `user_version` and its tables inside the
    write transaction, and leaves alone whatever is not an archive. The
    game's own connection only hands out the copy.
  - One row per game with a unique game ID; the other tables are keyed by
    the file's number of the game. Ordinary tables, not `STRICT`: a database
    browser with an SQLite older than 3.37 cannot open a file that has a
    `STRICT` table.
  - First, the console check's file section became a test: no build of
    this library had opened a file before #46.
  - Not in stage 2: seasons, and screens that read the file. (Two labels,
    a series and a season, are stored with each game; nothing reads them.)
- **Round 3, multiplayer.** First, two machines in a real game:
  `CvNetSQLCommand` delivery, order and size. Then the host makes the game ID
  and sends its seed rows as opcodes (`registerInDatabase` makes the ID on
  the local machine today, which is right only for single player); the
  digest goes into `calculateSyncChecksum`; hotseat and PBEM.
- **Round 4, consumers.** AI recollection, Mastery Victory, season scoring,
  screens. The AI and the rules read the per-game database, with the seed
  of Build B in it; screens can read the archive file, whose two labels
  (series and season) are there for them. (UTF-8 text in commands, once a
  Round 4 item, was done in stage 2 of Round 2.)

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
| Build A on the host (December 21, 2026) | Eight test drivers, run again for these docs: every one ends with 0. `tests/test_sqlite_savegame.py`: the manager, the 22 commands and the record functions of Build A, cut out of `CvGame.cpp`, against stand-ins for players, teams, the infos, the map, the XML defines and UWAI; the cases of each step are listed in its section ([A5](#per-game-schema-version-3-the-twelve-tables-build-a-step-a5) to [A11](#the-standings-at-the-ending-and-the-stop-after-it-build-a-step-a11), [A13](#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13), [A14](#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14)); `EXPLAIN` of every command and every read; the frozen text of the steps of versions 1 to 3; text assertions for every hook that no host test compiles. `tests/test_sqlite_archive.py`: the write on real files, other processes, a writer that is killed, memory that runs out, the record hash three ways ([A12](#the-archive-file-build-a-step-a12)). `tests/test_sqlite_net_command.py`: UTF-8 text and the rule of two text values ([A4](#utf-8-text-in-commands-build-a-step-a4)). `tests/test_sqlite_serialize.py`: each of the 67 `file` lines of the console check, compiled as C89 with `-pedantic-errors`, and four copies with a check turned around, which must fail. `tests/test_sqlite_wrappers.py`: version 3, the list of the schema's objects, the size of an empty image. `tests/test_sqlite_windows_path.py`: the path function against imitated Windows calls ([A2](#the-archive-files-path-build-a-step-a2)). `tests/test_sqlite_persistence.py` and `tests/test_sqlite_value_conversions.py` are not changed by Build A and pass. **Not tested on the host: anything in `CvTeam.cpp`, `CvPlayer.cpp`, `UWAI.cpp`, `CvGame::setWinner`, `setGameState` or `onAllGameDataRead` as running code, and nothing on Windows.** |
| Build A with `SQLITE_TEST_SANITIZE=1` | The savegame, wrappers, net-command, serialize and archive tests under AddressSanitizer and UBSan, where any report ends the run: all five end with 0. |
| Build A: deliberate breakages | 1,124 in the reports of the steps, each a single change in a copy of the sources, most of them with the drivers' rules for the text switched off so that the compiled test has to notice: [by step](#build-a-deliberate-breakages-by-step). |
| Build A: review before any code | Two rounds, each part by a pair: one who explored or designed it, and a skeptic who ran the other's statements and code and corrected them. While the plan was written: the settings and names (where each setting is valid when a game registers, also after Regenerate Map), the note of a last city with eliminations, scores and the stop at the ending, UTF-8 text, and the archive's tables with the summary's queries. Then, as step A0 of the plan and in working copies in which each part was built and run: contacts (every way two teams meet, a team merges or a colony appears), identity (personality rows, the evaluation record, upgrade rows, the labels, `bUWAI`), and the archive (tables, copy statements, record hash). The skeptics' corrections were what the steps were built from. Besides these, the [two reviews from outside](#a-second-review-from-outside-of-the-plan-december-21-2026). |
| Build A: the final review | Four lenses on the finished steps, each a reviewer and a skeptic who checked the reviewer's findings and looked for what it had missed. **MSVC 7.1, the database half:** every quoted piece of SQL measured (the longest has 96 characters, the longest joined literal 1,340; MSVC's limit is about 2,048 a piece), each of the 35 statements of the archive prepared as exactly one statement, the console check's longest literal 505 characters of the 509 that C89 allows; no finding in the code. **MSVC 7.1, the game half:** `CvGame.cpp`, `CvPlayer.cpp`, `CvTeam.cpp` and `UWAI.cpp` parsed against the real headers by another compiler in Microsoft mode, without an error or a warning on a changed line, and seven deliberate errors in changed lines all reported; no finding. That is still not MSVC. **The running game:** every hook followed through a new game, Regenerate Map, every kind of load, AI Auto Play, Rise & Fall and each ending. Three findings, none in what the code does: `bExtended` at an Auto Play victory, the `HUMAN` row there, the date in `szArchivedUTC`. They are corrected in these docs and in the code's comments. Its skeptic found two things in the code: two end rows for one participant when a colony takes a slot that had a holder, which would have cost such a game its database at its ending, and the registration of a game that is not running. Both are repaired. **The archive on Windows:** SQLite's Windows layer read against the write; a writer killed before and after each of the 22 changes on disk of a first write and the 51 of a second, 292 times, and every time the next write recovered; the hash computed anew by a script of its own for 15 records. Five findings: what `read-only` can mean, the extended codes, three more lines for the console check, the recipe in the header, the game whose turn number went back. With the two repairs and the corrections made, nothing that the review found stands in the way of the build. None of it ran MSVC or Windows. |
| Build A: the summary's queries | The three statements of [what a new game would receive](#what-a-new-game-would-receive-three-queries-for-a-database-browser), taken out of this file by `tests/test_sqlite_archive.py` and run with Python's own SQLite on an archive file of thirteen known games: every number against values worked out by hand; the window edited as a reader may edit it; each in under a second on a file of 100 games. 66 deliberate breakages of the statements, all noticed; 29 more when the step was checked, of which four passed (which of a leader's several names is shown) and are noticed since. |
| Build A with MSVC 7.1: [Buildkite #47](#msvc-71-buildkite-47), Release and Debug | The DLL code of Build A compiles and links with VC++ 2003, 0 warnings and 0 errors under `/W4 /WX`: the hooks in `CvTeam.cpp`, `CvPlayer.cpp` and `UWAI.cpp`, `CvGame::setWinner`, `setGameState` and `onAllGameDataRead`, which no host test compiles, and `getLocationForFile` against the real Windows headers. The console check's 67 `file` lines ran on both builders, each with the result that its check expects, 44 of them for the first time on Windows. This says nothing about behaviour in the game. |
| Build A in the game: the [fourth run](#fourth-run-in-the-game-reported-december-22-2026) | Two games in the archive file, made on Windows by the Debug DLL of #47: 18 participants each, 153 contacts, 22 wars, a Retire and a victory under AI Auto Play. From XANA's export of the file's ten tables the file was rebuilt on the host: both record hashes, computed by the recipe of [step A12](#the-record-hash), equal the ones the DLL stored and logged; every contact and war equals its line in `sqlite.log`; the three queries give the rows that XANA's database browser gave. In the [fifth run](#fifth-run-in-the-game-reported-december-23-2026) two more games were archived, a write that PowerShell hindered was refused with `open failed` (14), and a game that ended twice kept one record. In the [sixth run](#sixth-run-in-the-game-reported-december-23-2026) a civ died and a game was archived on load; from a new export, with five games, all five record hashes match, and the third game's 153 contacts and 61 wars equal its log. No savegame of the DLL of #46 yet: [the list](#what-to-check-in-the-game-build-a). |
| Build B on the host (December 23, 2026) | Twelve test drivers, run again for these docs: every one ends with 0. New: `tests/test_sqlite_seed.py`, which compiles the manager as the DLL has it and compares the reader of the seed with a reading of the rules in Python, with the statements of these docs, and with values worked out by hand ([the reader](#the-reader-of-the-seed-build-b-step-b6)). `tests/test_sqlite_savegame.py`: the seed's commands and `SQLSeedData` (every refusal of `validate`, a failure at each place of `publish`), a game that asks for its seed when it is registered (a file that the DLL's own code wrote; every state, line and screen text; the XML entries), and the debug copy (every object and every row of the game's database, compared). `tests/test_sqlite_serialize.py`: the ten new lines of the console check |
| Build B with `SQLITE_TEST_SANITIZE=1` | The seed, savegame, archive, net-command and serialize tests and `tests/test_colony_revival.py` under AddressSanitizer and UBSan: all six end with 0 |
| Build B: deliberate breakages | 104 in the reader, the call when a game is set up and the debug copy, each a single change in a copy of the sources as they are after the review: which games count, who played, every sum, the vote, the victory rows, every check of a cell, what one game may have, the guards of the file, the limits, the two XML entries, the lines and the screen, the mark and the refusals of the debug copy. **All 104 made a test fail.** In a first round of 94, two had not: the limit on leader rows, which the limit on pairs had hidden, and a game without any participant. The test was made stricter for both |
| Build B: XANA's own file | Rebuilt on the host from the export of the [sixth run](#sixth-run-in-the-game-reported-december-23-2026), outside the repository: of its five games four count and the one of a single turn is short; 38 leader rows, 614 pairs, 222 victory rows; the leader of the 12-turn game is `PLAYER`, with one conquest and no vote; the leader of the three Auto Play games is `AI` with 3 appearances and 4 of 1,087 turns by a person; three wins. The reader's rows equal the Python reading's |
| Build B with MSVC 7.1: [Buildkite #52](#msvc-71-buildkite-52), Release and Debug | Steps B1 to B9 compile and link with VC++ 2003, 0 warnings and 0 errors, and all 77 lines of the console check are as expected on both builders. This says nothing about behaviour in the game, and nothing about step B10 |
| Build B, step B10 with MSVC 7.1: [Buildkite #53](#msvc-71-buildkite-53), Release and Debug | Step B10 compiles and links with VC++ 2003, 0 warnings and 0 errors; the console check as in #52. The whole of Build B is compiled with it. This says nothing about behaviour in the game |
| Build B, step B10 on the host | The scope of a seed: nine games under seven pairs of labels asked in 23 ways, random files asked with labels, a labelled and an unlabelled game played and archived by the DLL's own code and then met by games of the same season, the next season, the series and no labels; a savegame of version 5 with a seed. 22 deliberate breakages, each caught. All twelve drivers end with 0, six of them also with the sanitizers |
| Build B: review of the reader | One independent reviewer read the reader, the call when a game is set up and the debug copy as somebody who edits the file by hand, and built files against them. **Five defects, each repaired and held by a test since:** a game with 100,000 victory rows took 35 seconds to be left out (now: what one game may have); control rows out of the order of their turns made a sum of turns overflow (now: such a game is left out); a label that a database browser had emptied dropped its game (now: no label); a ruleset key or a game ID too long to load cost the whole file (now: that game); a score below 0 cost the whole seed (now: that game). **Three risks, closed:** the memory for the pairs of one game (they are counted while the game is added), the count of SQLite's steps, which the handler could have reached after its function had returned (it is the caller's now), and the time of a file made to be slow (measured again, with the limits as they are now). Found in order: every index that comes from a cell, the statements and the transaction on every path, the error codes, the debug copy's hold on the image, every `sprintf` at its worst case, and the lines of the log (fixed text and numbers; no path and no name). Step B1 had a reviewer of its own for the game code of the merged branch, who found [one fault](#the-branch-sqliteserialize-chatgpt-is-taken-in-build-b-step-b1) |

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
The six rows from "Build A on the host" to "Build A: the summary's
queries" and the table below were written with step A15; the two rows
after them with the record of Buildkite #47. The last of these has been
rewritten with the record of the fourth run and completed with those of the
fifth and the sixth.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

### Build A: deliberate breakages by step

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
Each number is taken from the report of the step's implementer or of its
verifier. A breakage is one change to the code, made in a copy, after which
a test has to fail. "Left" are the changes that pass every test although
they are changes, with the reason why no test is asked of them.

| Step | By its implementer | By its review or verifier | Left, and why |
|---|---:|---:|---|
| A1, the console check | 26 | 74; 32 passed the test as first written | 5: a leak that the sanitized run reports, and four that no line of the host can show |
| A2, the path | 60 | 35; 4 got through and are caught since | 3: a caller cannot see them |
| A5 to A7: the twelve tables, the registration, the completion | 93 for A6, 34 for A7 | 121; 19 passed at first, 16 of them have an assertion now | 5 of the implementer's and 3 of the verifier's: guards that no case reaches, an order on which nothing depends, a line that is repeated elsewhere |
| A7, the load after AI Auto Play | 14 | 15 | None. 3 of the implementer's and 1 of the verifier's change nothing that a run can show and are held by the rules for the text |
| A8, contacts | 41 | (with A11) | 1: the sweep going on to the barbarians' team, which is refused a line later |
| A9, the evaluation record | 40 | (with A11) | 1: the line's buffer at its old size, which no key of the game fills |
| A10, eliminations | 61 | (with A11) | None |
| A11, the ending | 54 | 201 for A8 to A11; 4 showed a missing assertion, which is there now | 1 of the implementer's and 1 more of the verifier's: a missing return after which the loops find nothing, and the Auto Play note for a host that is dead at a victory, which cannot happen in single player |
| A11, one end row for a player that is listed twice | 6 | not counted; 1 showed a gap in a rule for the text, which is closed | None |
| A6, registered only while running | 7 | not counted; 2 passed and have an assertion now | None |
| A1, the first bytes under a lock | 4 | not counted; 1 passed, and the driver compiles with `-pedantic-errors` since | None |
| A12, the archive file | 99 | (with A14) | None: the branch of the one that passed is gone |
| A13, the call at the ending | 17 | (with A14) | None |
| A14, the second chance | 18 | 104 for A12 to A14; 9 passed at first, 7 have a test now, 1 a rule for the text | 1: "busy" told by SQLite's plain code alone, which changes nothing for a file with a rollback journal. 2 of the implementer's are held by the rule for the text |
| Sum | 574 | 550 | |

Not in the sums: the breakages that the reviews before the code ran on
their drafts (UTF-8 text: 32 and 16; the events: 54; contacts: 67 and 14;
identity: 73 and 32; the archive: 47 and 41), and those of the verifier of
the last three follow-ups, whose commits name the ones that passed and give
no count.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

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

### MSVC 7.1: Buildkite #47

<!-- XANA: 12-21-2026 Buildkite #47 (Claude) -->
[Buildkite #47](https://buildkite.com/xana/advciv/builds/47) · December 21,
2026 · checkout `068d835`, feature `5d1d91f` · **Passed**

| Configuration | Windows host | MSBuild time | Warnings | Errors | DLL bytes | DLL SHA-256 |
|---|---|---:|---:|---:|---:|---|
| [Release](https://buildkite.com/xana/advciv/builds/47#01a299f9-8346-45a5-8dbb-4eb0448cfb41) | `CIV4-BUILD-SYS2` | 00:04:17.79 | 0 | 0 | 7,352,320 | `713f34699720a2087c2398697519798e48068f616b75ab98c819766cc9db3725` |
| [Debug](https://buildkite.com/xana/advciv/builds/47#01a299f9-8349-4927-9f1f-8cd6c65aa7f8) | `CIV4-BUILD-SYS` | 00:03:49.76 | 0 | 0 | 26,615,808 | `db161d8d72095adfdbac4d650d230323f70bbd3d1c5676f58fe86529143bc55e` |

**This is the first time that MSVC 7.1 compiled Build A:** the 21 commits
from `0254b5d` to `5d1d91f`, at the first attempt. Both jobs verified
`_MSC_VER == 1310` and printed the `SQLite static check PASS 3.55.0` line,
after the eight image lines (each `SAME-AS-HOST`) and the console check's
file section, whose lines are checks since step A1 and are 67 now
([what it found](#the-console-check-opens-a-file)). The warning, error and
source-difference logs are empty in both. The provenance check passed: the
checked-out `CvGameCoreDLL` tree equals base plus feature
(`f3305059a04ec1c58f1290e256044a8f370939c5`). The Debug PDB has 72,756,224
bytes (SHA-256
`bdd916c1aabb7524d6254ad75940f456d0637db03e200a91e381c69bee20b1d3`).

What the build says:

- **All DLL code of Build A compiles and links** with VC++ 2003 under
  `/W4 /WX` (the flags of `Project/Makefile.project`; each builder keeps
  its own copy of that file, and the log does not print the flags), also
  what no host test compiles: the hooks in `CvTeam.cpp`,
  `CvPlayer.cpp` and `UWAI.cpp`, the whole of `CvGame.cpp` with `setWinner`,
  `setGameState` and `onAllGameDataRead`, and `getLocationForFile` with the
  real Windows headers in place of the host's imitation.
- **Both DLLs hold the new code's texts,** read from the artifacts: the
  twelve `CREATE TABLE` statements of schema version 3, the file name
  `CvGameArchive.sqlite` (as UTF-16), the three defines' names
  (`SQL_ARCHIVE_WRITE`, `SQL_ARCHIVE_SERIES`, `SQL_ARCHIVE_SEASON`), and
  the log texts `against slot`, `; NOT archived: `, `archived before` and
  `not registered: the game is not running`.
- **The DLLs grew** by 57,344 bytes (Release) and 102,400 bytes (Debug)
  since #46.

What it does not say: anything about behaviour in the game; what the
archive's code does in `Documents`, where the console check never writes;
whether the game's thread tells the date right (the console check's clock
line ran with the precision a new process has, not with the game's: item 24
of [the list for the game](#what-to-check-in-the-game-build-a), answered by
the [seventh run](#seventh-run-in-the-game-reported-december-23-2026)); and
anything about `Assets/XML/GlobalDefines_advc.xml`, which no build
compiles or ships. Its three new entries come from the repository
(`5d1d91f`), and a missing entry means the default: the write on, no
labels.

How to recognise the two DLLs, read from the artifacts themselves:

| | Size in memory (the `ModLoad` addresses apart) | PE time stamp (`lm vm`) | On screen |
|---|---|---|---|
| Debug | `0x1985000` | `6B2977BF` | `DLL of Dec 21 2026 13:59:34, assertions on` |
| Release | `0x70E000` | `6B29782B` | `DLL of Dec 21 2026 14:00:32, assertions off` |

The on-screen line will also say `schema 3`. The date and time on screen
are by each builder's own clock and in its local time, where Buildkite's
times and the PE time stamps are UTC; the clock of `CIV4-BUILD-SYS` also
ran most of a minute behind Buildkite's during this build. The database in
a savegame written by either is refused by the DLL of #46, which knows
schema version 2: the game goes on there without a database.
<!-- XANA: 12-21-2026 Buildkite #47 (Claude) -->

### MSVC 7.1: Buildkite #52

<!-- XANA: 12-23-2026 Build B, step B10 and Buildkite #52 (Claude) -->
[Buildkite #52](https://buildkite.com/xana/advciv/builds/52) · December 23,
2026 · checkout `48ae9ca`, feature `8c4cc25` · **Passed**

| Configuration | Windows host | MSBuild time | Warnings | Errors | DLL bytes | DLL SHA-256 |
|---|---|---:|---:|---:|---:|---|
| [Release](https://buildkite.com/xana/advciv/builds/52#01a2a1cd-78e1-46f8-ba27-63d477e6b96d) | `CIV4-BUILD-SYS2` | 00:04:35.29 | 0 | 0 | 7,462,912 | `bb37162d0ac91f9d411bd13ac4ee6383f337d3b5502fddede77fb0891f69bc5a` |
| [Debug](https://buildkite.com/xana/advciv/builds/52#01a2a1cd-78e5-4d90-9398-a8c4b6fdeab7) | `CIV4-BUILD-SYS` | 00:04:09.43 | 0 | 0 | 26,947,584 | `d80ff7958c4e5e572c2d7ae8e7879c40a683668a2590b023ddd66439abbee1ae` |

**This is the first time that MSVC 7.1 compiled Build B,** steps B1 to B9,
at the first attempt: the merged branch with its follow-up, the time stamp
from whole numbers, the participant of a changed civilization, schema
version 5, the seed's commands, the reader, the call when a game is set
up, the debug copy, and what the review of the reader found. Both jobs
verified `_MSC_VER == 1310` and printed `SQLite static check PASS 3.55.0`
after the eight image lines (each `SAME-AS-HOST`) and the console check's
file section, whose 77 lines ended with `section finished: every line was
checked`: the ten lines of Build B ran on the Windows compiler for the
first time, the read-only open, the limit on lengths, the count of steps,
the backup into a file that exists and the strict table without rowid
among them. The warning, error and source-difference logs are empty in
both. The Debug PDB has 73,976,832 bytes (SHA-256
`9763d4a16569ba476d57e13374fd9fcfcd6020e33a452cff717906b8876b4604`).

What the build says: all of that code compiles and links with VC++ 2003
under the project's flags, also what no host test compiles (the call in
`CvGame::onAllGameDataRead`, `CvPlayer::changeCiv` with its new last
line, `CvPlayer::setAlive`). The DLLs grew by 110,592 bytes (Release) and
331,776 bytes (Debug) since [#47](#msvc-71-buildkite-47).

What it does not say: anything about behaviour in the game; anything about
`Assets/XML/GlobalDefines_advc.xml`, which no build compiles or ships; and
anything about step B10, which was written after it. **The DLLs of #52
have schema version 5 and take every game of the mod for a seed's
window.** A savegame of theirs is upgraded by a later DLL, and its seed
says `ALL`.
<!-- XANA: 12-23-2026 Build B, step B10 and Buildkite #52 (Claude) -->

### MSVC 7.1: Buildkite #53

<!-- XANA: 12-23-2026 Buildkite #53 (Claude) -->
[Buildkite #53](https://buildkite.com/xana/advciv/builds/53) · December 23,
2026 · checkout `693dc7b`, feature `47ad606` · **Passed**

| Configuration | Windows host | MSBuild time | Warnings | Errors | DLL bytes | DLL SHA-256 |
|---|---|---:|---:|---:|---:|---|
| [Release](https://buildkite.com/xana/advciv/builds/53#01a2a1e9-2ca7-465f-9d5b-b22612e3cc68) | `CIV4-BUILD-SYS` | 00:04:32.09 | 0 | 0 | 7,462,912 | `9d7e41edf903b7bad375a72549027c5178b7e90ff74ef11ffee57dfc8d5a0d2b` |
| [Debug](https://buildkite.com/xana/advciv/builds/53#01a2a1e9-2cad-4e0d-b6d0-e08b9a2fc278) | `CIV4-BUILD-SYS2` | 00:04:11.23 | 0 | 0 | 26,951,680 | `c2e437490c675eed2bf9d6229acba13dec60b337a40ed14516d11b1f43bf642b` |

**MSVC 7.1 has compiled the whole of Build B with this build:** step B10,
the scope of the seed with schema version 6, on top of what
[#52](#msvc-71-buildkite-52) compiled, at the first attempt. Both jobs
verified `_MSC_VER == 1310`, printed `SQLite static check PASS 3.55.0`,
and the console check's file section ended with `section finished: every
line was checked`. The warning, error and source-difference logs are
empty in both. The Debug PDB has 73,976,832 bytes (SHA-256
`dd6f1705d4cfe88a8237c5c27576684ff23a747708664aea8a43ca2dd74f8462`). The
Release DLL has the size of #52's, the Debug DLL 4,096 bytes more. (The
two builders have changed places since #52: Release ran on
`CIV4-BUILD-SYS` this time.)

**These are the DLLs to test Build B with.** They have schema version 6
and take a seed's leader rows and pairs from the games with the new
game's own series and season. What the build does not say is what #52
does not say either: anything about behaviour in the game, and anything
about `Assets/XML/GlobalDefines_advc.xml`, whose four new entries come
from the repository.
<!-- XANA: 12-23-2026 Buildkite #53 (Claude) -->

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

### Fourth run in the game (reported December 22, 2026)

<!-- XANA: 12-22-2026 Fourth run in the game (Claude) -->
**The first run of Build A, and the first archive file.** XANA ran the
Debug DLL of Buildkite #47 in one session of 545 log lines and then exported
every table of `CvGameArchive.sqlite`, and the results of the
[three queries](#what-a-new-game-would-receive-three-queries-for-a-database-browser),
from a database browser. The screen said
`DLL of Dec 21 2026 13:59:34, assertions on` and `schema 3`: that build's
Debug DLL. XANA reports no crash, no hang and no assertion.

The session: a new game on a custom map with 18 major civs, retired on turn
1; a savegame of that game from before the Retire, loaded, and its map
regenerated, which makes another game; that game carried by AI Auto Play
from turn 1 to a space race victory on turn 331.

Twenty of the 545 lines, in their order (the others are 333 more saves, 152
more contacts, 19 more wars, 18 more war ends, two more `new database`
lines and one more `no game is set up`):

```text
new database: thread 3208 (database opened by 3208), game type 0, image 28672 bytes, hash 43930108, commands 0, digest 811c9dc5, rows Game|Participant|War 0|0|0, SQLite error 0
game registered: thread 3208 (database opened by 3208), game type 0, image 28672 bytes, hash 8bb24f93, commands 74, digest 1e2da061, rows Game|Participant|War 1|18|0, SQLite error 0
saved: thread 3208 (database opened by 3208), game type 0, image 28672 bytes, hash 8bb24f93, commands 74, digest 1e2da061, rows Game|Participant|War 1|18|0, SQLite error 0
game ended: RETIRED, turn 1: thread 3208 (database opened by 3208), game type 0, image 28672 bytes, hash 5ff29403, commands 93, digest d3edd6b4, rows Game|Participant|War 1|18|0, SQLite error 0
game ended: RETIRED, turn 1; archived (game 1 of the file, record hash 8d3c7e962c9bc194): thread 3208 (database opened by 3208), game type 0, image 28672 bytes, hash 5ff29403, commands 93, digest d3edd6b4, rows Game|Participant|War 1|18|0, SQLite error 0
no game is set up: no database: thread 3208 (database opened by 3208), game type -1, image 0 bytes, hash 00000000, commands 0, digest 811c9dc5, rows Game|Participant|War -, SQLite error 0
loaded: thread 3208 (database opened by 3208), game type 2, image 28672 bytes, hash 8bb24f93, commands 74, digest 1e2da061, rows Game|Participant|War 1|18|0, SQLite error 0
savegame read: thread 3208 (database opened by 3208), game type 2, image 28672 bytes, hash 8bb24f93, commands 74, digest 1e2da061, rows Game|Participant|War 1|18|0, SQLite error 0
game registered: thread 3208 (database opened by 3208), game type 2, image 28672 bytes, hash 4d9080f6, commands 74, digest dbc68834, rows Game|Participant|War 1|18|0, SQLite error 0
control 1: slot 0, turn 1, AUTOPLAY: thread 3208 (database opened by 3208), game type 2, image 28672 bytes, hash 99d9cd45, commands 75, digest 5b4ff54c, rows Game|Participant|War 1|18|0, SQLite error 0
contact: slot 12 and 10, turn 2: thread 3208 (database opened by 3208), game type 2, image 28672 bytes, hash a599d2f5, commands 76, digest 1f37c774, rows Game|Participant|War 1|18|0, SQLite error 0
war 0: slot 10 on 12, turn 132, DIRECT LIMITED, utility 64|-249 against slot 12: thread 3208 (database opened by 3208), game type 2, image 28672 bytes, hash c1bc3e88, commands 136, digest 34ecf090, rows Game|Participant|War 1|18|1, SQLite error 0
war 3 ended: turn 199, CAPITULATION: thread 3208 (database opened by 3208), game type 2, image 32768 bytes, hash 7b36c777, commands 244, digest c3b9eb55, rows Game|Participant|War 1|18|5, SQLite error 0
war 3: lost by team 12: thread 3208 (database opened by 3208), game type 2, image 32768 bytes, hash 6b15cfed, commands 245, digest 478522dd, rows Game|Participant|War 1|18|5, SQLite error 0
war 14: slot 4 on 14, turn 305, DIRECT TOTAL, utility 25|-77 against slot 14: thread 3208 (database opened by 3208), game type 2, image 32768 bytes, hash 458d2d98, commands 281, digest 684012a1, rows Game|Participant|War 1|18|15, SQLite error 0
war 15: slot 7 on 4, turn 305, FOLLOWER DOGPILE, utility none|none: thread 3208 (database opened by 3208), game type 2, image 32768 bytes, hash 882a0396, commands 282, digest 3b919314, rows Game|Participant|War 1|18|16, SQLite error 0
war 14 ended: turn 323, PEACE: thread 3208 (database opened by 3208), game type 2, image 32768 bytes, hash 2d80cd28, commands 300, digest 77b0447e, rows Game|Participant|War 1|18|21, SQLite error 0
control 2: slot 0, turn 331, HUMAN: thread 3208 (database opened by 3208), game type 2, image 32768 bytes, hash 10a11c44, commands 304, digest 7b3c5f0e, rows Game|Participant|War 1|18|22, SQLite error 0
game ended: VICTORY, turn 331: thread 3208 (database opened by 3208), game type 2, image 32768 bytes, hash 013f2a14, commands 323, digest 90e7738f, rows Game|Participant|War 1|18|22, SQLite error 0
game ended: VICTORY, turn 331; archived (game 2 of the file, record hash ba432336409b979e): thread 3208 (database opened by 3208), game type 2, image 32768 bytes, hash 013f2a14, commands 323, digest 90e7738f, rows Game|Participant|War 1|18|22, SQLite error 0
```

In this game every slot is its own team and its own participant ID. Slot 0
is the human's.

| Seen | What it shows |
|---|---|
| **The record hashes.** The file was rebuilt on the host from the ten exported tables, and each game's hash computed by [the recipe](#the-record-hash) with Python's whole numbers: `8d3c7e962c9bc194` (a stream of 6,129 bytes) and `ba432336409b979e` (18,444 bytes). Both equal the hash in the file and the one in the log | The DLL's two-halves arithmetic, compiled by MSVC 7.1 and run inside the game, gives the hash of the recipe. And no covered cell was changed on the way from the game into the file, the browser, the export and back. |
| **The tables against the log:** all 153 contacts (pair and turn) and all 22 wars (sides, turn, cause, plan, both utilities, whom they are about, end, loser) are the same in both | What the game recorded is what the file holds. Foreign keys and `integrity_check` of the rebuilt file are clean. |
| **The three queries:** 19 rows of leaders, 306 of pairs, 2 of endings, each equal to what the same statement gives on the rebuilt file | XANA's browser runs the statements as they stand in this document. |
| `game ended: RETIRED, turn 1; archived (game 1 of the file, ...)`, then `game ended: VICTORY, turn 331; archived (game 2 of the file, ...)`. Each time the line before it has the same image, hash, command count and digest | The DLL found Documents, made the file at the first ending and opened it again at the second. The write leaves the game's own database as it was. `getLocationForFile` and `archiveGame` ran on Windows for the first time. |
| `game registered` with 74 commands, in both games | 66 for 18 civs, plus 2 game options and 6 victories, as [the list](#what-to-check-in-the-game-build-a) computes it. No contact existed when the game registered. |
| `control 1: slot 0, turn 1, AUTOPLAY`, then `control 2: slot 0, turn 331, HUMAN` directly before `game ended: VICTORY`. In the file: `bAutoPlay` 1 for the human's participant, `bExtended` 0, and the control rows `HUMAN` 0, `AUTOPLAY` 1, `HUMAN` 331 | The order of the victory event as read from the source: Python ends Auto Play first, and the note taken in `setWinner` keeps the flag. **A leader that the AI played for the human can be told from one that a person played:** the query `leaders` gives the human's leader two rows, one as a person's (the retired game) and one as the AI's (the won one). |
| 153 `contact` lines, from turn 2 to turn 206, none with `inherited war` | Every pair of 18 civs met, each pair once. The line names the two slots in the order in which `CvTeam::meet` has them; the table has the lower ID first. |
| 22 wars, the first on turn 132: 16 `DIRECT` (4 to 64 for the declarer, -77 to -389 for the target), 5 `FOLLOWER`, 1 `QUEUED`, no `HIRED`. Every `DIRECT` line ends with `against slot K`, K being the target | As in the third run, every AI that began a war saw a gain in it, and no target wanted the war. The six others have no value and no `against`, as designed. In the table the base utilities equal the utilities, as they must in this DLL, and each of the 16 names the only personality row that each side has. |
| Turn 305: `war 14`, slot 4 on 14, then slots 7, 15 and 16 on 4 as `FOLLOWER DOGPILE`; those three end on turns 312, 315 and 317, war 14 itself on turn 323 | **The first defensive pact in a log.** In `CvTeam::declareWar` a third team is set on the declarer only by `triggerDefensivePacts`; vassals of the target are attacked, and do not declare. Slot 7, the first in the war queue, therefore had a pact with 14. Slots 15 and 16 had one too, or followed slot 7 as its vassals; that they made peace on turns of their own speaks for pacts. The follower wars of turn 301 (8 and 12 on 1, beside 10 on 1) are the other kind: the declarer's vassals, whose wars end with their master's on turn 311. (12 had capitulated to 10 on turn 199. That 8 was a vassal then is read from that common end; the log has no line for a voluntary vassal.) |
| 20 war ends: 19 `PEACE`, one `CAPITULATION` with `war 3: lost by team 12`. Two wars ran at the ending and have no end in the file | As in the third run. |
| `loaded`, then `savegame read`, both with the size, hash, 74 commands and digest of the `saved` line before the Retire; no line after them | A savegame of schema version 3 loads without a command, and a running game gets no second chance. |
| After that load, `new database` and `game registered` under another game ID | Regenerate Map works on a loaded savegame, and the new game does not collide with the archived one of the old ID. |
| `iSessions` is 2 for the second game, which was never loaded | A small gap that this run found: [item 24](#known-gaps-of-build-a). The count comes from the savegame that the map was regenerated from. |
| The image: 28,672 bytes until turn 158, 30,720 until turn 168, then 32,768 to the end; 323 commands. The rebuilt file with both games has 57,344 bytes (the size of XANA's own file is not reported) | The sizes that the host tests gave ([step A13](#sizes-host-sqlite-3550)); this game had fewer wars than the test's. |
| `szArchivedUTC` `2026-12-21 21:15:39` and `2026-12-22 02:34:03` | The dates are right on the days of the run; [item 24 of the list](#what-to-check-in-the-game-build-a) is about a 29 February. |
| 334 `saved` lines, each with the state of the line before it; thread 3208 and `SQLite error 0` in all 545 lines | One thread for everything, and saving changes nothing. |

What the file says about the game itself: all 18 civs lived to the end. The
winner, slot 3, had the second highest score (2,723; slot 10 had 3,530) and
was in no war at all. Three others were in none either (slots 0, 6 and 9);
the four came 2nd, 3rd, 4th and 8th by score.

Not seen yet: a last city lost, an elimination, an unconfirmed one; the
second chance on load; `archived before`; any `NOT archived`; the write
switch at 0; a savegame of the DLL of #46; a load during AI Auto Play; a
change of leader or personality; a declaration on a vassal and one by a
person; a colony; a scenario; a name with accented letters; series and
season labels (both are `NULL`, which is right for `NONE` and for missing
entries alike, so the run does not say whether the new XML was in place);
play after the ending (the session went back to the main menu).
<!-- XANA: 12-22-2026 Fourth run in the game (Claude) -->

### Fifth run in the game (reported December 23, 2026)

<!-- XANA: 12-23-2026 Fifth run in the game (Claude) -->
XANA ran the Debug DLL of Buildkite #47 again and set out to hinder a write
and to archive a game twice. Three logs, 638, 6 and 234 lines. (The last 16
lines of the third are from the debugger's output, which has the same lines
with `sqlite.log: ` before each; it is left out below.) The tables of the
file were not exported this time, so this section rests on the logs. XANA
mentions no assertion.

**First log: a third game,** 18 civs, under AI Auto Play from turn 0 to a
victory on turn 356. Eleven of its lines:

```text
control 1: slot 0, turn 0, AUTOPLAY: thread 3208 (database opened by 3208), game type 0, image 28672 bytes, hash 582311da, commands 76, digest 5c73a945, rows Game|Participant|War 1|18|0, SQLite error 0
control 2: slot 0, turn 99, HUMAN: thread 3208 (database opened by 3208), game type 0, image 28672 bytes, hash 83e24652, commands 128, digest 198e85bd, rows Game|Participant|War 1|18|0, SQLite error 0
control 3: slot 0, turn 100, AUTOPLAY: thread 3208 (database opened by 3208), game type 0, image 28672 bytes, hash e0ea0e2c, commands 129, digest 4b529f70, rows Game|Participant|War 1|18|0, SQLite error 0
war 46: slot 2 on 16, turn 331, DIRECT DOGPILE, utility 29|-29 against slot 6: thread 3208 (database opened by 3208), game type 0, image 35840 bytes, hash eb64c00a, commands 373, digest e1932dbf, rows Game|Participant|War 1|18|47, SQLite error 0
war 47: slot 2 on 6, turn 331, FOLLOWER DOGPILE, utility none|none: thread 3208 (database opened by 3208), game type 0, image 35840 bytes, hash 1a94b5e7, commands 374, digest d8d2f6f0, rows Game|Participant|War 1|18|48, SQLite error 0
war 57: slot 11 on 14, turn 348, HIRED DOGPILE, utility 0|-154 against slot 14: thread 3208 (database opened by 3208), game type 0, image 35840 bytes, hash ca8b6cab, commands 402, digest 8b79d7b5, rows Game|Participant|War 1|18|58, SQLite error 0
war 59: slot 15 on 2, turn 349, EVENT LIMITED, utility -51|-75 against slot 2: thread 3208 (database opened by 3208), game type 0, image 35840 bytes, hash 301ff71f, commands 406, digest 693adc21, rows Game|Participant|War 1|18|60, SQLite error 0
war 60: slot 15 on 17, turn 349, FOLLOWER LIMITED, utility none|none: thread 3208 (database opened by 3208), game type 0, image 36864 bytes, hash d5d79117, commands 407, digest d4446314, rows Game|Participant|War 1|18|61, SQLite error 0
control 4: slot 0, turn 356, HUMAN: thread 3208 (database opened by 3208), game type 0, image 36864 bytes, hash b9d8af1e, commands 410, digest 4aa0f644, rows Game|Participant|War 1|18|61, SQLite error 0
game ended: VICTORY, turn 356: thread 3208 (database opened by 3208), game type 0, image 36864 bytes, hash ab4068be, commands 429, digest de0c4e07, rows Game|Participant|War 1|18|61, SQLite error 0
game ended: VICTORY, turn 356; archived (game 3 of the file, record hash 2141b6c44ae20ec8): thread 3208 (database opened by 3208), game type 0, image 36864 bytes, hash ab4068be, commands 429, digest de0c4e07, rows Game|Participant|War 1|18|61, SQLite error 0
```

**Second log: the same game ended a second time.** The autosave of turn 355,
made during AI Auto Play, is loaded and the game retired. All but the first
line (`new database`):

```text
loaded: thread 1064 (database opened by 1064), game type 2, image 36864 bytes, hash 9fc7f337, commands 409, digest 91f237e3, rows Game|Participant|War 1|18|61, SQLite error 0
savegame read: thread 1064 (database opened by 1064), game type 2, image 36864 bytes, hash 9fc7f337, commands 409, digest 91f237e3, rows Game|Participant|War 1|18|61, SQLite error 0
control 4: slot 0, turn 355, HUMAN: thread 1064 (database opened by 1064), game type 2, image 36864 bytes, hash 6332bccb, commands 410, digest 770b690b, rows Game|Participant|War 1|18|61, SQLite error 0
game ended: RETIRED, turn 355: thread 1064 (database opened by 1064), game type 2, image 36864 bytes, hash 80028748, commands 429, digest 2ad98164, rows Game|Participant|War 1|18|61, SQLite error 0
game ended: RETIRED, turn 355; archived before (game 3 of the file): thread 1064 (database opened by 1064), game type 2, image 36864 bytes, hash 80028748, commands 429, digest 2ad98164, rows Game|Participant|War 1|18|61, SQLite error 0
```

**Third log: a write that is refused.** A game of 3 civs with Always War,
started in an earlier session, goes on under AI Auto Play from turn 189 to a
victory on turn 399, while PowerShell holds the archive file open and lets
nobody in (item 23 of [the list](#what-to-check-in-the-game-build-a)). Then
the file is let go. The last 20 lines:

```text
saved: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash 8cd03cfe, commands 38, digest f0c21630, rows Game|Participant|War 1|3|2, SQLite error 0
control 4: slot 0, turn 399, HUMAN: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash d187631d, commands 39, digest a852698c, rows Game|Participant|War 1|3|2, SQLite error 0
game ended: VICTORY, turn 399: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash dc64fa28, commands 43, digest df6ecc91, rows Game|Participant|War 1|3|2, SQLite error 0
game ended: VICTORY, turn 399; NOT archived: open failed: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash dc64fa28, commands 43, digest df6ecc91, rows Game|Participant|War 1|3|2, SQLite error 14
saved: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash dc64fa28, commands 43, digest df6ecc91, rows Game|Participant|War 1|3|2, SQLite error 0
no game is set up: no database: thread 3352 (database opened by 3352), game type -1, image 0 bytes, hash 00000000, commands 0, digest 811c9dc5, rows Game|Participant|War -, SQLite error 0
new database: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash 43930108, commands 0, digest 811c9dc5, rows Game|Participant|War 0|0|0, SQLite error 0
loaded: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash 8cd03cfe, commands 38, digest f0c21630, rows Game|Participant|War 1|3|2, SQLite error 0
savegame read: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash 8cd03cfe, commands 38, digest f0c21630, rows Game|Participant|War 1|3|2, SQLite error 0
control 4: slot 0, turn 399, HUMAN: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash d187631d, commands 39, digest a852698c, rows Game|Participant|War 1|3|2, SQLite error 0
control 5: slot 0, turn 399, AUTOPLAY: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash c08247d8, commands 40, digest dab42993, rows Game|Participant|War 1|3|2, SQLite error 0
control 6: slot 0, turn 399, HUMAN: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash 08b00018, commands 41, digest 73a0730f, rows Game|Participant|War 1|3|2, SQLite error 0
saved: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash 08b00018, commands 41, digest 73a0730f, rows Game|Participant|War 1|3|2, SQLite error 0
game ended: VICTORY, turn 400: thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash 880228b7, commands 45, digest cdd20536, rows Game|Participant|War 1|3|2, SQLite error 0
game ended: VICTORY, turn 400; archived (game 4 of the file, record hash 61b19b4088e10725): thread 3352 (database opened by 3352), game type 2, image 28672 bytes, hash 880228b7, commands 45, digest cdd20536, rows Game|Participant|War 1|3|2, SQLite error 0
no game is set up: no database: thread 3352 (database opened by 3352), game type -1, image 0 bytes, hash 00000000, commands 0, digest 811c9dc5, rows Game|Participant|War -, SQLite error 0
new database: thread 1664 (database opened by 1664), game type 2, image 28672 bytes, hash 43930108, commands 0, digest 811c9dc5, rows Game|Participant|War 0|0|0, SQLite error 0
loaded: thread 1664 (database opened by 1664), game type 2, image 36864 bytes, hash ab4068be, commands 429, digest de0c4e07, rows Game|Participant|War 1|18|61, SQLite error 0
savegame read: thread 1664 (database opened by 1664), game type 2, image 36864 bytes, hash ab4068be, commands 429, digest de0c4e07, rows Game|Participant|War 1|18|61, SQLite error 0
loaded an ended game; archived before (game 3 of the file): thread 1664 (database opened by 1664), game type 2, image 36864 bytes, hash ab4068be, commands 429, digest de0c4e07, rows Game|Participant|War 1|18|61, SQLite error 0
```

| Seen | What it shows |
|---|---|
| `game ended: VICTORY, turn 399; NOT archived: open failed`, `SQLite error 14` | **The first write that was hindered on Windows,** with the text and the code that were read from SQLite's source. The game's own database has the same image, hash, command count and digest before and after, the next save has it too, and the game went on. How long the pause was is not reported. |
| `game ended: RETIRED, turn 355; archived before (game 3 of the file)` after a victory of that game had been archived | **A game gets one record.** The game ID was recognised in the file, and the second ending, of another kind and on another turn, was not written. |
| In the last session a savegame with 429 commands and the hash `ab4068be`, the state that the first log shows at the victory: `loaded an ended game; archived before (game 3 of the file)` | `CvGame::archiveIfEnded` ran in the game for the first time: a savegame from after an ending is recognised, the file is asked, and the game is found. |
| After the refused write: `saved` with 43 commands (the save by hand, with the ending in it). Then `loaded` with **38** commands and the hash `8cd03cfe`, which is the autosave from **before** the ending; Auto Play on and off again; `game ended: VICTORY, turn 400; archived (game 4 of the file, ...)` | A game whose write was refused is archived when it ends again from an earlier savegame. **It is not the second chance on load:** the save by hand was not the one that was loaded, no line says `loaded an ended game; archived`, and the record in the file is that of the ending on turn 400. The save by hand is still a good test of it, with the archive file moved away (see below). |
| `control N: slot 0, turn T, HUMAN` directly after `savegame read`, on turns 355, 189 and 399, one command more than the `loaded` line each time | A load that ends AI Auto Play gets its control row, as [step A7](#an-older-savegame-is-completed-when-it-is-loaded-build-a-step-a7) expects. |
| `control 1: slot 0, turn 0, AUTOPLAY`; `HUMAN` on turn 99, `AUTOPLAY` again on turn 100 | Auto Play from turn 0, and its end and new start without a victory or a load. |
| `war 46: slot 2 on 16, turn 331, DIRECT DOGPILE, utility 29\|-29 against slot 6`, then `war 47: slot 2 on 6` as `FOLLOWER` | **The first declaration on a vassal with its evaluation record.** The war is on 16, the values are about its master 6, and the line says so. This is what the record was made for ([step A9](#the-evaluation-record-of-a-war-build-a-step-a9)). |
| `war 59: slot 15 on 2, turn 349, EVENT LIMITED, utility -51\|-75 against slot 2` | The first war from a random event. The declarer did not want it. All five causes have now been seen. |
| 61 wars: 27 `DIRECT` (2 to 85 for the declarer, -19 to -453 for the target), 31 `FOLLOWER`, 1 each `QUEUED`, `HIRED` (0 for the declarer) and `EVENT`; 56 ends, among them 3 capitulations; 5 wars ran at the ending | The most eventful game so far. The image grew to 36,864 bytes with 409 commands. |
| 153 `contact` lines, one per pair, none with `inherited war` | As in the fourth run. |
| Every `saved` line has the state of the line before it; every savegame that was loaded has a state that a line of these logs names, but for the one of turn 189, whose session is not in them. One thread per session, `SQLite error 0` in every line but the one above | Nothing changes in saving and loading. |

**Not seen: a death.** XANA had hoped for one from Always War against two
rivals; the human's civ, run by the AI, held out and took back cities that it
had lost. WorldBuilder is the short way to item 6.

**The one branch of the second chance that was still open** takes a few
minutes (done since, with this result: [sixth run](#sixth-run-in-the-game-reported-december-23-2026)): with the game closed, move `CvGameArchive.sqlite` to another place;
load the savegame from after the ending of the third game (429 commands).
Expected: `loaded an ended game; archived (game 1 of the file, record hash 2141b6c44ae20ec8)`,
news on screen, in a new file. The record hash must be the one of the first
log, because it covers neither the game's number in the file nor the time.
Then close the game and put the old file back.
<!-- XANA: 12-23-2026 Fifth run in the game (Claude) -->

### Sixth run in the game (reported December 23, 2026)

<!-- XANA: 12-23-2026 Sixth run in the game (Claude) -->
XANA ran the two short tests that the fifth run had left open, again with the
Debug DLL of Buildkite #47: no assertion, error, crash or hang. Ten of the
debugger's lines and an export of the file's ten tables, now with five games,
are the source. (XANA quoted the lines that matter, not whole logs.)

**A game is archived when its savegame is loaded.** The archive file had been
moved away. The savegame from after the third game's victory:

```text
new database: thread 1560 (database opened by 1560), game type 2, image 28672 bytes, hash 43930108, commands 0, digest 811c9dc5, rows Game|Participant|War 0|0|0, SQLite error 0
loaded: thread 1560 (database opened by 1560), game type 2, image 36864 bytes, hash ab4068be, commands 429, digest de0c4e07, rows Game|Participant|War 1|18|61, SQLite error 0
savegame read: thread 1560 (database opened by 1560), game type 2, image 36864 bytes, hash ab4068be, commands 429, digest de0c4e07, rows Game|Participant|War 1|18|61, SQLite error 0
loaded an ended game; archived (game 1 of the file, record hash 2141b6c44ae20ec8): thread 1560 (database opened by 1560), game type 2, image 36864 bytes, hash ab4068be, commands 429, digest de0c4e07, rows Game|Participant|War 1|18|61, SQLite error 0
```

**A death.** A new game of 3 civs on a Tiny map, played by a person, who
declares a war, takes the last city of a rival and retires:

```text
war 0: slot 0 on 2, turn 12, DIRECT TOTAL, utility none|-278 against slot 2: thread 1428 (database opened by 1428), game type 2, image 28672 bytes, hash da1325c7, commands 29, digest b686f80b, rows Game|Participant|War 1|3|1, SQLite error 0
last city: slot 2 lost it to slot 0, turn 12, CONQUERED: thread 1428 (database opened by 1428), game type 2, image 28672 bytes, hash 816d4fae, commands 30, digest a6b8d375, rows Game|Participant|War 1|3|1, SQLite error 0
elimination 0: slot 2, turn 12, CONQUERED by participant 0: thread 1428 (database opened by 1428), game type 2, image 28672 bytes, hash c0900207, commands 31, digest 5c4a334a, rows Game|Participant|War 1|3|1, SQLite error 0
war 0 ended: turn 12, ELIMINATION, lost by team 2: thread 1428 (database opened by 1428), game type 2, image 28672 bytes, hash f98a7fa2, commands 32, digest a4bd5a13, rows Game|Participant|War 1|3|1, SQLite error 0
game ended: RETIRED, turn 12: thread 1428 (database opened by 1428), game type 2, image 28672 bytes, hash bde5e937, commands 36, digest f107438e, rows Game|Participant|War 1|3|1, SQLite error 0
game ended: RETIRED, turn 12; archived (game 5 of the file, record hash 99b701e3a58d4293): thread 1428 (database opened by 1428), game type 2, image 28672 bytes, hash bde5e937, commands 36, digest f107438e, rows Game|Participant|War 1|3|1, SQLite error 0
```

| Seen | What it shows |
|---|---|
| `loaded an ended game; archived (game 1 of the file, record hash 2141b6c44ae20ec8)` | **The second chance on load works,** in a file that it made itself. The record hash is the one that the game got at its victory ([fifth run](#fifth-run-in-the-game-reported-december-23-2026)): another file, another number and another time, and the same record. |
| `last city`, `elimination 0`, `war 0 ended: ... ELIMINATION`, in this order | **The first death.** The hooks in `CvPlayer::acquireCity` and `CvPlayer::setAlive` ran. In the file: one row in `Elimination` with `bConfirmed` 1, the score at death 65 and the taker; the dead participant has `bAlive` 0 and `iScore` 0; the war has its loser. |
| `utility none\|-278 against slot 2` | A war that a person declared: no value for the person, the target's value, and whom it is about. |
| The exported file, rebuilt on the host | **All five record hashes match,** computed anew by the recipe of [step A12](#the-record-hash). The rows of the first two games are the ones of the export of the fourth run. Every contact and war of the third game (153 and 61), and every control line, equals its line in the fifth run's log. `foreign_key_check` and `integrity_check` find nothing. |
| Game 3 in the file: `VICTORY`, turn 356 | The Retire of the same game on turn 355 (fifth run) has not touched it. Its human participant has `bHumanAtJoin` 1 and `bAutoPlay` 1, with Auto Play from turn 0. |
| Game 4: two wars, both declared by the human's slot, on the turns of its two contacts (11 and 46), without values; none between the two rivals | Always War as [known](#known-gaps-of-stage-1): it is between the human's civ and the others, and it is declared when they meet. |

**A finding for Build B: the flag at the ending can mislead.** In game 4 AI
Auto Play ran 398 of the 400 turns, but it was off when the game ended, so
`bAutoPlay` is 0 and the [summary's queries](#what-a-new-game-would-receive-three-queries-for-a-database-browser)
count the participant as played by a person. The flag is right about what it
says, the moment of the ending. The turns are in the file as well, in
`ParticipantControl`. This query adds them up:

```sql
SELECT c.iArchiveID, c.iParticipantID, c.szControlKey,
       sum(ifnull((SELECT n.iTurn FROM ParticipantControl n
                   WHERE n.iArchiveID = c.iArchiveID
                     AND n.iParticipantID = c.iParticipantID
                     AND n.iControlID > c.iControlID
                   ORDER BY n.iControlID LIMIT 1), g.iEndTurn) - c.iTurn) AS iTurns
FROM ParticipantControl c JOIN Game g ON g.iArchiveID = c.iArchiveID
GROUP BY c.iArchiveID, c.iParticipantID, c.szControlKey;
```

| Game | `bAutoPlay` | Turns `HUMAN` | Turns `AUTOPLAY` |
|---|---|---|---|
| 1 | 0 | 1 | 0 |
| 2 | 1 | 1 | 330 |
| 3 | 1 | 1 | 355 |
| 4 | 0 | 2 | 398 |
| 5 | 0 | 12 | 0 |

Nothing has to change in Build A, and no archived game has lost anything.
Which rule Build B uses is [open](#what-waits-for-build-b).
<!-- XANA: 12-23-2026 Sixth run in the game (Claude) -->

### Seventh run in the game (reported December 23, 2026)

<!-- XANA: 12-23-2026 Seventh run in the game (Claude) -->
XANA ran item 24 of [the list for Build A](#what-to-check-in-the-game-build-a),
the date on a 29 February, and sent an export of the archive file's ten
tables, now with six games. The sixth has game schema version 3, so a DLL of
Build A wrote it ([Buildkite #47](#msvc-71-buildkite-47)). There is no log
with this report.

**The game's thread computes with a 24-bit significand.** The sixth game's
`szArchivedUTC` is `2029-02-31 21:17:56`. No calendar has that day; it is
the text that [step A12](#the-archive-file-build-a-step-a12) had predicted
for 2028-02-29. SQLite 3.55.0's `computeYMD` was run again on the host's
x87 unit for every day from 2000 to 2075, with each setting of the
precision:

| Precision of the x87 unit | Wrong days, 2000 to 2075 | 2028-02-29 becomes |
|---|---|---|
| 24 bits (single) | 19, every 29 February and no other day | `2029-02-31` |
| 53 bits (double) | 0 | `2028-02-29` |
| 64 bits (extended) | 0 | `2028-02-29` |

How it goes wrong: SQLite holds the moment in whole milliseconds, and the
time of day comes from those, so it is right. The year comes from
`(B - 122.1)/365.25`, cut to a whole number. SQLite's year begins on March
1, and on a 29 February, the last day of a leap year, the quotient is
6743.9997. Near that number neighbouring values are 0.0005 apart with 24
bits, so it is rounded to 6744 before it is cut. The year is then one too
high, and what is left over for the day is 31.

What follows from it, and what does not:

- **`double` in the source does not help.** The setting belongs to the
  thread and rounds every x87 addition, subtraction, multiplication,
  division and square root to 24 bits, whatever the type of the variables.
  That holds for any code of the DLL on this thread.
- **Seen at one place:** the thread that writes the archive, at a game's
  ending. In every log so far one thread did all the work with the
  database. That Direct3D 9 sets this precision when it is not told
  otherwise is the likely reason, and is not tested here.
- **The rule "integers and text only" stands on evidence now**
  ([the rules](#rules-for-code-that-uses-the-database)): not only a REAL
  column, any date or fraction that SQLite works out in the game is
  computed this way.
- **No archived game has lost anything.** The column is outside the record
  hash and nothing reads it; the order of arrival is `iArchiveID`.
- **Build B is not affected.** Since [step B2](#the-archive-file-build-a-step-a12)
  the DLL makes the text from whole numbers. That is tested on the host;
  a 29 February with a DLL of Build B has not been seen in the game.

| Seen | What it shows |
|---|---|
| The exported file, rebuilt on the host | **All six record hashes match,** computed anew. The rows of the first five games are those of the export of the sixth run. `foreign_key_check` and `integrity_check` find nothing. |
| Game 6: 11 civs, `VICTORY` on turn 365, 32 wars, 4 of them still running at the end | Auto Play from turn 0, seen from `ParticipantControl`. |
| An elimination on turn 151, `CONQUERED`, `bConfirmed` 1, `iTakerParticipantID` `NULL` | **The first death without a taker.** The taker is no participant, that is the barbarians or a minor civ, and the game had Raging Barbarians. The dead civ had been in no war with a participant. |
| 49 contacts, not 55 | The dead civ had met 4 of its 10 rivals. All other pairs met. |
| `GAMEOPTION_RANDOM_PERSONALITIES`, and 11 of 11 participants whose personality is not their leader head | **The first game in which the two differ.** The seed keeps them apart as one key of two parts. |

**The seed's reader of Build B on this file** (on the host): equal to the
reading of the rules in Python, in 7 milliseconds. A new game without labels
would log `seed: 5 games, 49 leaders, 712 pairs (6 seen, 5 in the victory
history, 1 short)`.
<!-- XANA: 12-23-2026 Seventh run in the game (Claude) -->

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
   on. In the archive file of the
   [fourth run](#fourth-run-in-the-game-reported-december-22-2026), with
   Auto Play from turn 1, the row has `bHumanAtJoin` 1. A game with Auto
   Play from turn 0 has not been looked at in the file
   ([Build A, item 9](#what-to-check-in-the-game-build-a)).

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
    pact that pulls a team in was first seen in the
    [fourth run](#fourth-run-in-the-game-reported-december-22-2026)).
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

### What to check in the game: Build A

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
<!-- XANA: 12-22-2026 Fourth run in the game (Claude) -->
**State after the [sixth run](#sixth-run-in-the-game-reported-december-23-2026)**
(December 23, 2026). An item's own text says what is expected; what this
table does not call seen is still open.

| Items | State |
|---|---|
| 1, 2, 3, 7, 8, 10, 20, 21, 22 | **Seen**, as expected. Of 3: no `inherited war`. Of 7: without the `not confirmed` line, and nothing was done after the victory; the screen at the victory is not reported. Of 8: `Elimination` had its first row in the sixth run. 20: on a loaded savegame |
| 4, 5, 6, 9, 14 | **Seen**, as expected (4, 6 and 9 completed by the sixth run). Of 6: `CONQUERED`, not `CEDED` or `OTHER` |
| 11, 12, 23 | **Seen in part.** 11: the load, three times; not the second save and load. 12: `archived` and `archived before` for an ended game of this DLL; not a savegame of #46. 23: the file that lets nobody in, up to `NOT archived: open failed`; not the one that others may read. The load that archives a game afterwards was seen with the file moved away, not after a refused write |
| 13, 15, 16, 17, 18, 19 | **Open.** None of them has to be seen before Build B is planned; 15 (the file is busy) is worth a look before Build B reads the file. 13, with the rest of 12 (savegames of #46), matters if games of that DLL are to go into the file |
| 24 | **Seen** ([seventh run](#seventh-run-in-the-game-reported-december-23-2026)): `2029-02-31`, so the thread computes with 24 bits |
<!-- XANA: 12-22-2026 Fourth run in the game (Claude) -->

This list was written for the first run of Build A,
with the Debug DLL of [Buildkite #47](#msvc-71-buildkite-47),
`LoggingEnabled = 1` and `NoEventMessages = 0`, as above. No artifact of
the build holds `Assets/XML/GlobalDefines_advc.xml`: its three new entries
(`SQL_ARCHIVE_SERIES`, `SQL_ARCHIVE_SEASON`, `SQL_ARCHIVE_WRITE`) are taken
from the repository at `5d1d91f`. Without them the DLL takes the defaults,
the write on and no labels, and item 16 needs the entry `SQL_ARCHIVE_WRITE`
added first.

The texts are those of `sqlite.log`; the
debugger gets the same lines. Each line goes on with the fields of every
line (`: thread N (database opened by N), game type G, image B bytes, hash
H, commands C, digest D, rows Game|Participant|War g|p|w, SQLite error E`),
which are left out below unless they are what to look at. T is a turn, S
and K are slots, P is a participant's ID, N a row's number.

1. **Which DLL is running:** as [above](#what-to-check-in-the-game). The
   status messages on screen say `schema 3`.
2. **New single-player game.** `new database` with `image 28672 bytes`,
   then `game registered` with `rows Game|Participant|War 1|18|0` for 18
   civs and `commands 66` or more: 66 for 18 civs of which one is the
   human's, and one more for each game option that is on, each valid
   victory and each contact that the setup has made. The image has 28672
   bytes or a few pages of 1024 more (the host tests' game of 18 civs has
   28672). On screen:
   `SQLite: game registered. Database on: schema 3, game G, 18 participants, C commands.`
3. **Contacts.** `contact: slot S and K, turn T` when two civs meet for the
   first time, once per pair. It ends with `, inherited war` only for a
   pair that is at war when the game registers (a scenario) or when an
   older savegame is upgraded.
4. **A war that an AI declares.** The line of stage 1 with ` against slot K`
   at its end: `war N: slot S on K, turn T, DIRECT TOTAL, utility 37|-12 against slot K`.
   For a declaration on a vassal, K is the slot of the master's leader, not
   the target's. `FOLLOWER` and `QUEUED` lines, and any war with
   `utility none|none`, have no such part. A war that the human declares
   has `none` for its own side and still names whom the target's value is
   about.
5. **AI Auto Play switched on, then off.**
   `control N: slot S, turn T, AUTOPLAY`, then
   `control N: slot S, turn T, HUMAN`, each once. Started on the first
   turn (an AI Survivor game), the first line has `turn 0`. A turn that
   passes under Auto Play makes no line.
6. **A death.** `last city: slot S lost it to slot K, turn T, CONQUERED`
   (or `CEDED`), then `elimination N: slot S, turn T, CONQUERED by participant P`,
   then the lines of stage 1 for its wars
   (`war N ended: turn T, ELIMINATION, lost by team V`). P is a participant
   ID, the taker's place in the order of joining: its slot, if the game's
   civs fill the slots from 0 on and no colony has joined. A death without
   a change of owner: `elimination N: slot S, turn T, OTHER`.
7. **A victory under AI Auto Play.** In this order:
   `control N: slot S, turn T, HUMAN` for the human's slot (the Auto Play
   script ends Auto Play in the victory event); `game ended: VICTORY, turn T`;
   and `game ended: VICTORY, turn T; archived (game 1 of the file, record hash H)`
   (1 for the file's first game).
   The two `game ended` lines have the same image size and hash. If the
   human's civ had lost its last city and the game had not declared it
   dead, `elimination N: slot S, turn T, CONQUERED by participant P, not confirmed`
   stands between the control line and the first `game ended` line. On
   screen: `SQLite: game ended: VICTORY, turn T; archived. Database on: ...`
   and the victory screen. No line of a war, a contact, a death or a change
   follows in that game, also not for a war that is declared by hand
   afterwards (with the DLL of #46 such a war was recorded: item 20 of the
   list above).
8. **The file in a database browser:**
   `Documents\My Games\CvGameArchive\CvGameArchive.sqlite`, made at the
   first ending. For the game of item 7:

   | Table | What to look at |
   |---|---|
   | `Game` | One row. `szEndKey` `VICTORY`, `iEndTurn`, `szVictoryKey`, `iWinnerParticipantID`. **`bExtended` 0** although Auto Play ran. `iModID` 14223, `szRulesetKey` `AdvCiv.types.1`, `szModName` the mod's folder; the eight type keys, `szMapScriptName`, the map's width and height, `bUWAI` 1, `iMajorCivsAtStart` 18, `iGameSchemaVersion` 3. `szSeries` and `szSeason` empty (`NULL`). `szArchivedUTC` in UTC, not local time. `szRecordHash`: the 16 digits of the log's line |
   | `GameOption`, `GameVictory` | The options that were on (`GAMEOPTION_AGGRESSIVE_AI` among them, because UWAI is in charge) and the valid victories |
   | `Participant` | 18 rows. `szLeaderName` and `szCivName` as the game shows them, accented letters as letters. `bHumanAtJoin` 1 and **`bAutoPlay` 1** for the human's slot, 0 for the others. `iScore` and `bAlive`: 0 and 0 for the dead. `iTeamLeaderParticipantID`: its own ID where every civ is a team by itself |
   | `ParticipantPersonality` | 18 rows of turn 0 with `iWarsBefore` 0, and one for each later change |
   | `ParticipantControl` | For the human's participant: `HUMAN` with its turn of joining, `AUTOPLAY` with the turn on which Auto Play began, and `HUMAN` with the turn of the ending |
   | `Contact` | One row per pair that met, the lower ID first; at most 153 for 18 civs |
   | `War` | The wars of the log. Where a war has a utility: `iAgainstParticipantID`, the two base utilities equal to the two utilities, and the two personality rows. A war that was running at the ending has no end |
   | `Elimination` | One row per death, `bConfirmed` 1; 0 for the row of item 7 |
   | `SchemaUpgrade` | Empty |

   Then paste the [three queries](#what-a-new-game-would-receive-three-queries-for-a-database-browser)
   into the browser, one after the other: what a new game would receive of
   this file.

9. **AI Auto Play from turn 0** (item 10 of the list above): in
   `Participant` the human's row has `bHumanAtJoin` 1, and `bAutoPlay` 1 if
   Auto Play ran to the end.
10. **Retire.** `game ended: RETIRED, turn T`, then
    `game ended: RETIRED, turn T; archived (game N of the file, record hash H)`.
    The file has one more row in `Game`.
11. **A save during AI Auto Play, then a load of it.** `loaded`,
    `savegame read`, then `control N: slot S, turn T, HUMAN` with the
    savegame's turn, and the command count one above the `loaded` line's.
    Auto Play is off after the load. Saved again and loaded: no `control`
    line.
12. **An autosave of the game of #46 from extended play** (after its
    victory on turn 328). `loaded and upgraded from version 2`,
    `savegame read`, `savegame of schema version 2 completed`, then
    `loaded an ended game; archived (game N of the file, record hash H)`,
    which is news on screen. In the file: no war that began after turn 328.
    The war that was declared by hand on turn 328 itself, after the
    victory, stays: rows of the ending's own turn cannot be told apart. A
    row in `SchemaUpgrade` (from 2 to 3, with the savegame's turn); names
    and settings of the moment of the load; no scores, no contacts, no
    personalities and no control rows (the game had ended); no
    `iAgainstParticipantID`. Loaded once more:
    `loaded an ended game; archived before (game N of the file)`, in the
    log only.
13. **A savegame of a running game of #46** (the autosave of turn 327).
    The first three lines of item 12, with one `contact:` line for each
    pair of living civs that has met between `savegame read` and the
    `completed` line; no `loaded an ended game` line. Ended afterwards, the
    game is archived with what #46 recorded and what this DLL adds from the
    load on.
14. **Reload from before an ending and end the game again** (the autosave
    of the turn before, then Retire):
    `game ended: RETIRED, turn T; archived before (game N of the file)`,
    news. The file keeps the first ending.
15. **The file open in the database browser with a change that is not
    written yet, then an ending.** After a pause of about two seconds:
    `game ended: KIND, turn T; NOT archived: file busy (BEGIN IMMEDIATE)`
    with `SQLite error 5`, a problem on screen. Then play on, save by hand,
    write or discard the browser's change, and load that save:
    `loaded an ended game; archived`.
16. **`SQL_ARCHIVE_WRITE` 0** in `GlobalDefines_advc.xml`, with the folder
    `CvGameArchive` moved away first. An ending makes two lines in the log,
    `game ended: KIND, turn T` and
    `game ended: KIND, turn T; not archived: SQL_ARCHIVE_WRITE is 0`,
    nothing on screen, and no folder. A load of a savegame from after that
    ending: `loaded an ended game; not archived: SQL_ARCHIVE_WRITE is 0`.
    With the switch at 1 again, the same load archives the game.
17. **A scenario start.** In the file's `Game` row: `bScenario` 1, and
    `szAIHandicapKey` and `szStartEraKey` as the scenario has them (they
    depend on an order of calls in the EXE that the sources do not show).
    In `Contact`: the scenario's contacts. If they exist when the game
    registers, they are written then, with `bInheritedWar` 1 for pairs that
    the scenario starts at war; if the EXE sets them up afterwards, they
    arrive as ordinary `contact:` and `war` lines. Which of the two is the
    second question of this item.
18. **The last rival as Auto Play host loses its last city,** once with a
    save and load between the loss and the ending if the game allows it.
    Expected: the lines of item 7 with the `not confirmed` line, because
    the game tests for a victory before it looks who has died. If the game
    declares the host dead first, the log has instead, on one turn:
    `control N: slot S, turn T, AI` for the old host,
    `elimination N: slot S, turn T, CONQUERED by participant P`, one line
    `war N ended: turn T, ELIMINATION, lost by team V` for each of its
    wars, then `control N: slot K, turn T, HUMAN` and
    `control N: slot K, turn T, AUTOPLAY` for the new host. Which of the
    two the EXE does is the question of this item.
19. **A game in another language than English,** if one is at hand:
    `szLeaderName` and `szCivName` in that language, with their accented
    letters as letters in the browser.
20. **Regenerate Map on turn 0:** `new database` and `game registered`
    again, as before, with the command count of item 2.
21. **No assertion** from the new code in the Debug DLL, one thread in
    every line, and `SQLite error 0` in every line but that of item 15.
22. **The console check's 67 `file` lines** in the Buildkite log of both
    builders. A line whose checked value differs ends the build there.
    Seen in #47: all 67 on both builders
    ([what they found](#the-console-check-opens-a-file)).
23. Optional, **the file held by another program.** In PowerShell, the
    first line lets others read but not write, the second lets nobody in:

    ```text
    $f = [System.IO.File]::Open((Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games\CvGameArchive\CvGameArchive.sqlite'), 'Open', 'Read', 'Read')
    $f = [System.IO.File]::Open((Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games\CvGameArchive\CvGameArchive.sqlite'), 'Open', 'Read', 'None')
    ```

    End a game while `$f` is open. Expected for the first:
    `NOT archived: read-only`, at once. For the second:
    `NOT archived: open failed` after a pause of about 1.4 seconds. Then
    `$f.Close()`, and a load of a savegame from after the ending archives
    the game. Both expectations are read from SQLite's source, not seen.
24. Optional, **the date.** With the system clock set to 29 February 2028,
    end a game. `szArchivedUTC` reads `2028-02-29 ...` if the game's thread
    computes with full precision, and `2029-02-31 ...` if it computes with
    24 bits. (With a DLL of Build B the date is right either way: step B2.)
<!-- XANA: 12-21-2026 Build A as built (Claude) -->
