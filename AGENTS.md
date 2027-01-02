# SQLiteInGameSeriesOptions-ClaudeAI

See [Series, Season and Match typed in the game](docs/SQLiteInGameSeriesOptions.md) for this branch. The next new single-player game takes the labels and the seed scope that are typed on the Game Labels tab of the Options screen at the main menu; the XML entries stay the defaults. A third label, Match (`SQL_ARCHIVE_MATCH`), is recorded and archived. Per-game schema 8 and archive schema 3 each append one step for the column `szMatch`; on this branch the archive gains that step, and every shipped step of both schemas stays unchanged. 37 commands. Save flag 30 and record hash version 2 stay unchanged. `SQL_DEBUG_SETUP_TRACE` 1 logs the EXE's calls during game setup. Keep the store of typed labels (`SQLGameLabels`) free of heap memory. No build ships the three Python files (`CvGameLabelsScreen.py`, `CvOptionsScreen.py`, `CvOptionsScreenCallbackInterface.py`), `CIV4GameText_GameLabels.xml` or the two new XML entries: install them by hand. Run the 18 host drivers that the note lists. Round 1 compiles with MSVC 7.1 ([Buildkite #75](docs/SQLiteInGameSeriesOptions.md#msvc-71-buildkite-75): Release and Debug, 0 warnings and 0 errors) and ran in the game ([first run, reported January 2, 2027](docs/SQLiteInGameSeriesOptions.md#first-run-in-the-game-reported-january-2-2027)): the tab draws at the main menu and is read-only in a game, the Match is recorded, Regenerate Map keeps the labels, on one thread and without an error. A game that takes typed labels has been seen too (`labels: typed`, second report of that day). **Round 2 is built and tested on the host, not compiled with MSVC 7.1 yet and not run in the game:** the labels, the Match and the scope of the running game can be changed in its popup "Game Details" until its first turn ends or two teams meet (`CvGame::canRelabelGame`, `relabelGame`), never in a loaded game (Regenerate Map in a loaded game sets up a new one, which can be relabelled); the scope is typed there as its XML word. The archive file is read once more for each such change, with no new schema step, command or savegame format. `CIV4GameText_GameLabels.xml` has three more keys for that popup and is installed by hand again. The sections below describe earlier builds.

# SQLiteGameHistory-ChatGPT

See [Shared Loop history](docs/SQLiteGameHistory.md) for this branch. Flag 30 appends a frozen CvGame snapshot after the per-game image. Read flag 29 legacy seeds during load. Keep the archive and shipped schema steps unchanged. Run the five history and database drivers in the note. The sections below describe earlier builds.

# SQLiteSeedCapacity-ChatGPT

The [capacity note](docs/SQLiteSeedCapacity.md) describes the overflow-only WINS_ONLY v2 representation. Full seeds keep SEEDED v1. Run `python3 tests/seed_capacity/test_seed_capacity.py` in addition to the Build B tests. The capacity-only branch retained the archive, shipped schema steps and save flag 29.

# AdvCiv SQLite NetMessage

## December 22, 2026 · SQLiteSerialize-ChatGPT

(Merged into `SQLiteSerialize-ClaudeAI` on December 23, 2026, as step B1 of
Build B; "this branch" below is the branch that the paragraph was written
on. [What the merge brought and how it was reviewed](docs/SQLiteGameDatabase.md#the-branch-sqliteserialize-chatgpt-is-taken-in-build-b-step-b1).)

This branch records one elimination per death, including repeat conquests on
one turn. [Revival and attribution](docs/SQLiteRevival.md) covers schema 4,
the living-player caches, the Windows build and the open gameplay checks.
Save flag 29 and the archive and record hash versions stay unchanged.
Run `python3 tests/test_revival_sql.py` and `python3 tests/test_colony_revival.py`
alongside the eight SQLite drivers. Keep every shipped schema step unchanged.

## Build A and its predecessors

The verified engine on `SQLiteNetMessage-3231-ChatGPT` is **SQLite 3.55.0**.
The `3231` suffix is historical. [Buildkite #33](docs/SQLite-3.55.0-Buildkite-33.md)
records the exact AdvCiv 1.14, feature and workflow commits, both Windows
builds, and the artifact hashes.

- [Build guide](docs/SQLiteBuildIntegration.md) covers the 87 C files, VC7.1 compatibility headers, native checker and Buildkite pins.
- [NetMessage verification](docs/SQLiteNetMessage.md#verification) distinguishes the simulated round trip from in-game testing.

The library uses `SQLITE_THREADSAFE=0`.

Single-player games have a database since December 16, 2026
([design and Round 1](docs/SQLiteGameDatabase.md)): in memory, its image in
the savegame (`uiFlag` 29), its schema in
[`CvGameDatabaseSchema.h`](CvGameCoreDLL/CvGameDatabaseSchema.h) with
`SQL_SCHEMA_VERSION` 6 since step B10 of Build B, December 23, 2026 (5 in
the DLL of Buildkite #52, 4 in those of #48 to #51, 3 in that of #47, 2 in
that of #46).
Network, hotseat and PBEM games have none. No `.sql` file is read, and the
game's own database opens no file; the one file is the archive of stage 2
(below). Round 1 compiles with MSVC 7.1
([Buildkite #40](docs/SQLiteGameDatabase.md#msvc-71-buildkite-40)) and ran
in a game on December 18, 2026: new game, saves and a load
([first run](docs/SQLiteGameDatabase.md#first-run-in-the-game-december-18-2026)).
Every database event goes to `sqlite.log` and to the debugger; news and
problems also go to the screen in single-player games
([status](docs/SQLiteGameDatabase.md#status-on-screen-for-the-debugger-in-sqlitelog)).
That status code compiles with MSVC 7.1
([Buildkite #43](docs/SQLiteGameDatabase.md#msvc-71-buildkite-43)) and has
been seen in a game
([second run](docs/SQLiteGameDatabase.md#second-run-in-the-game-reported-december-20-2026)).

Since December 20, 2026 (Round 2, stage 1) the database records the wars
between major civs, what each war was worth to either side according to
UWAI when it was declared, how each war ended, and how the game ended
([tables, hooks and gaps](docs/SQLiteGameDatabase.md#round-2-stage-1-the-wars-of-a-game-and-its-ending)).
It compiles with MSVC 7.1
([Buildkite #46](docs/SQLiteGameDatabase.md#msvc-71-buildkite-46)), where
the console check also wrote and read a database file on both builders for
the first time. It ran in a game with the Debug DLL of #46
([third run, reported December 21, 2026](docs/SQLiteGameDatabase.md#third-run-in-the-game-reported-december-21-2026)):
a whole AI Auto Play game of 328 turns with 31 wars, 27 war ends and a
victory, one more war declared by hand after it, a Retire after a reload,
and the upgrade of a savegame of schema version 1, on one thread and
without an error or an assertion. The hooks in
`CvTeam.cpp`, `UWAI::warUtilityNow` and `CvGame::setGameState` are still
compiled by no host test.

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
The cross-save file is Round 2, stage 2
([the archive file](docs/SQLiteGameDatabase.md#round-2-stage-2-the-archive-file-build-a-and-build-b)),
in two builds. Its design questions were settled on December 21, 2026.

<!-- XANA: 12-21-2026 Buildkite #47 (Claude) -->
**Build A, everything that writes, is built since December 21, 2026, tested
on the host and compiled with MSVC 7.1
([Buildkite #47](docs/SQLiteGameDatabase.md#msvc-71-buildkite-47): Release
and Debug, 0 warnings and 0 errors, every line of the console check as
expected on both builders). It ran in the game with the Debug DLL of #47
([fourth run, reported December 22, 2026](docs/SQLiteGameDatabase.md#fourth-run-in-the-game-reported-december-22-2026)):**
one game retired on turn 1 and one won under AI Auto Play on turn 331, both
in the archive file that the DLL made on Windows, with 545 log lines, one
thread and no error or assertion. The file was rebuilt on the host from an
export of its tables: both record hashes match, computed anew by the
documented recipe, and every contact and war equals its log line. In the
[fifth run, reported December 23, 2026](docs/SQLiteGameDatabase.md#fifth-run-in-the-game-reported-december-23-2026)
two more games were archived, a write that another program hindered was
refused without harm (`open failed`, 14), and a game that ended twice kept
its first record. In the
[sixth run, reported December 23, 2026](docs/SQLiteGameDatabase.md#sixth-run-in-the-game-reported-december-23-2026)
a civ died, an ended game was archived when its savegame was loaded, and all
five record hashes of a new export match. **Not seen yet:** a savegame of the
DLL of #46, a file that is busy, the write switch at 0. For Build B:
`bAutoPlay` tells who played at the ending only; who played how many turns
is in `ParticipantControl`.
<!-- XANA: 12-21-2026 Buildkite #47 (Claude) -->

- A single-player game is written into
  `Documents\My Games\CvGameArchive\CvGameArchive.sqlite` when its ending
  is recorded, and again when a savegame of an ended game is loaded and the
  file lacks the game, unless `SQL_ARCHIVE_WRITE` in
  `Assets/XML/GlobalDefines_advc.xml` is 0
  ([the write](docs/SQLiteGameDatabase.md#the-archive-file-build-a-step-a12),
  [the call](docs/SQLiteGameDatabase.md#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13),
  [the second chance](docs/SQLiteGameDatabase.md#a-second-chance-when-an-ended-game-is-loaded-build-a-step-a14)).
  The file has ten ordinary tables ([`CvArchiveDatabaseSchema.h`](CvGameCoreDLL/CvArchiveDatabaseSchema.h)),
  one record per game, the first that reaches it, and each record carries a
  record hash. A database browser opens it.
- For that the per-game database is at schema version 3
  ([twelve more tables](docs/SQLiteGameDatabase.md#per-game-schema-version-3-the-twelve-tables-build-a-step-a5))
  and records the game's settings, display names, leader heads and
  personalities, who plays each participant (a person, AI Auto Play, the
  AI), first contacts, whom the two utilities of a war are about with a
  total and a base value, each death with its cause, and what each
  participant had when the game ended. After its ending a game records
  nothing more. 22 commands (36 since Build B), none of which may arrive
  from the network.
- Text in a `CvSQLCommand` is well-formed UTF-8 since that day (it had to
  be ASCII): 127 bytes a value, 255 a command, at most two text values
  ([UTF-8 text](docs/SQLiteGameDatabase.md#utf-8-text-in-commands-build-a-step-a4)).
- Verified on the host: eight test drivers (`tests/test_sqlite_*.py`), five
  of them also with `SQLITE_TEST_SANITIZE=1`, more than 1,100 deliberate
  breakages, two rounds of review before the code and a final review of
  four lenses ([verification](docs/SQLiteGameDatabase.md#verification)). The hooks in
  `CvTeam.cpp`, `CvPlayer.cpp` and `UWAI.cpp`, and `CvGame::setWinner`,
  `setGameState` and `onAllGameDataRead`, are compiled by no host test;
  MSVC 7.1 compiled them in #47, and the game is their only test.
- [Known gaps of Build A](docs/SQLiteGameDatabase.md#known-gaps-of-build-a), and
  [what to check in the game](docs/SQLiteGameDatabase.md#what-to-check-in-the-game-build-a),
  with a table of what has been seen and what is open. It needs the Debug
  DLL of #47 and the three new entries of
  `Assets/XML/GlobalDefines_advc.xml`, which no artifact of a build holds.

**Build B, the seed, is built since December 23, 2026, tested on the host
and compiled with MSVC 7.1: its steps B1 to B9 in
[Buildkite #52](docs/SQLiteGameDatabase.md#msvc-71-buildkite-52), step B10
in [Buildkite #53](docs/SQLiteGameDatabase.md#msvc-71-buildkite-53)
(Release and Debug each, 0 warnings and 0 errors, all 77 lines of the
console check as expected). The DLLs of #53 are the ones to test it with.
Build B has not run in a game**
([the steps](docs/SQLiteGameDatabase.md#round-2-stage-2-the-archive-file-build-a-and-build-b),
B0 to B10, each a commit).
- A new single-player game copies a summary of past games, the seed, from
  the archive file into its own database when it is set up, and keeps it
  in its savegames; the file is not read again for that game
  ([the call](docs/SQLiteGameDatabase.md#a-new-game-asks-for-its-seed-build-b-step-b7)).
  **Nothing in the DLL acts on the seed yet:** the AI's memory, Mastery
  Victory and the screens are Round 4.
- **The seed's rows about leaders and pairs are of the new game's own
  series and season** (step B10, XANA's decision of December 23, 2026): a
  game without labels takes games without labels, and
  `SQL_ARCHIVE_SEED_SCOPE` (`SEASON`, `SERIES`, `ALL`) widens that
  ([the scope](docs/SQLiteGameDatabase.md#the-seed-is-of-the-games-own-series-and-season-build-b-step-b10)).
  The victory table has every game, apart by series and season. A label
  for the match inside a season is left for Round 4.
- Per-game schema version 5 has the seed's six tables (version 6 adds the
  scope to `SeedInfo`)
  ([the tables](docs/SQLiteGameDatabase.md#per-game-schema-version-5-the-tables-of-the-seed-build-b-step-b4)):
  rows per leader head, personality and who played (`AI`, `PLAYER`,
  `MIXED`, by turns), rows per ordered pair that met or fought, with the
  conflict vote, and a victory table over every game of the mod and
  ruleset by series, season and civilization. 36 commands in all.
- `CvDatabaseManager::readSeed` sums it
  ([the reader](docs/SQLiteGameDatabase.md#the-reader-of-the-seed-build-b-step-b6)):
  a game that is short, old or not as it was archived is left out and
  counted; a file that cannot be used costs the game its seed and nothing
  else.
- Four new entries in `Assets/XML/GlobalDefines_advc.xml`, which no
  artifact of a build holds: `SQL_ARCHIVE_SEED_GAMES` (10; 0: no seed; -1:
  every game), `SQL_ARCHIVE_SEED_MIN_TURNS` (10), `SQL_ARCHIVE_SEED_SCOPE`
  (`SEASON`) and `SQL_DEBUG_EXPORT`
  (0; 1 writes the game's database into `CvGameDebug.sqlite` beside the
  archive file, for a database browser:
  [the debug copy](docs/SQLiteGameDatabase.md#the-debug-copy-build-b-step-b8)).
- It also took in the branch `SQLiteSerialize-ChatGPT` (step B1), records a
  civilization that is changed in place (B3) and makes the archive's time
  stamp from whole numbers (B2).
- Verified on the host: twelve test drivers (the nine
  `tests/test_sqlite_*.py`, `test_revival_sql.py`, `test_colony_revival.py`,
  `test_regenerated_sessions.py`), six of them also with
  `SQLITE_TEST_SANITIZE=1`. `tests/test_sqlite_seed.py` compares the
  reader with a reading of the rules in Python. An independent review of
  the reader found five defects, which are repaired; 104 deliberate
  breakages each make a test fail
  ([verification](docs/SQLiteGameDatabase.md#verification)).
  [Known gaps of Build B](docs/SQLiteGameDatabase.md#known-gaps-of-build-b), and
  [what to check in the game](docs/SQLiteGameDatabase.md#what-to-check-in-the-game-build-b).
`SQLiteConnection` takes its file name as UTF-8 and creates UTF-8 databases
(`sqlite3_open_v2`). Windows paths stay UTF-16 until
[`getLocationForFile`](CvGameCoreDLL/CvDatabaseManager.cpp) returns; that
function names the cross-save file, and the write of a game calls it
(`CvDatabaseManager::archiveGame`, which opens the file with a connection
of its own for the length of one write). Since
December 21, 2026 (Build A, step A2) it builds the fixed folder and the new
file name (`My Games\CvGameArchive\CvGameArchive.sqlite`), makes the two
folders only when it is asked to and nothing above Documents, and says
which step failed and what Windows answered
([the archive file's path](docs/SQLiteGameDatabase.md#the-archive-files-path-build-a-step-a2)).
That is tested on the host against imitated Windows calls and compiles with
MSVC 7.1 against the real ones (Buildkite #47). In the game it has named
the file at every ending so far; none of its failures has been seen on Windows.
See [UTF-8 connection](docs/SQLiteSerialization.md#utf-8-connection-december-16-2026).
