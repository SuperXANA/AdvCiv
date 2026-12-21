# AdvCiv SQLite NetMessage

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
`SQL_SCHEMA_VERSION` 2. Network, hotseat and PBEM games have none. No file
is opened and no `.sql` file is read. It compiles with MSVC 7.1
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

The cross-save file is Round 2, stage 2. Its design questions were settled
on December 21, 2026. No code reads that file for the game yet; since
Build A, step A13 a single-player game writes its record into it when its
ending is recorded, and since step A14 again when a savegame of an ended
game is loaded and the file lacks the game, unless `SQL_ARCHIVE_WRITE` is 0
(host-tested only).
[Decided, not built](docs/SQLiteGameDatabase.md#round-2-stage-2-decided-not-built)
has the decisions (a fixed folder `Documents\My Games\CvGameArchive`, game
settings, display names in UTF-8, personalities, contacts between civs, a
total and a base utility and whom they are about, eliminations, scores, a
record hash per archived game, a summary seed capped in
`GlobalDefines_advc.xml`, two builds). The plan was approved that day;
Build A (everything that writes) is being built.

`SQLiteConnection` takes its file name as UTF-8 and creates UTF-8 databases
(`sqlite3_open_v2`). Windows paths stay UTF-16 until
[`getLocationForFile`](CvGameCoreDLL/CvDatabaseManager.cpp) returns; that
function names the cross-save file, and since Build A, steps A13 and A14
a game that records its ending, and an ended game that is loaded, call it
(through `archiveGame`; see
[the call](docs/SQLiteGameDatabase.md#the-game-is-archived-when-its-ending-is-recorded-build-a-step-a13)).
Since
December 21, 2026 (Build A, step A2) it builds the fixed folder and the new
file name (`My Games\CvGameArchive\CvGameArchive.sqlite`), makes the two
folders only when it is asked to and nothing above Documents, and says
which step failed and what Windows answered
([the archive file's path](docs/SQLiteGameDatabase.md#the-archive-files-path-build-a-step-a2)).
That is tested on the host against imitated Windows calls; MSVC 7.1 has
not compiled it and it has not run on Windows. See
[UTF-8 connection](docs/SQLiteSerialization.md#utf-8-connection-december-16-2026).
