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
the first time. It has not run in a game: the hooks in `CvTeam.cpp`,
`UWAI::warUtilityNow` and `CvGame::setGameState` are compiled by no host
test. The cross-save file is stage 2 and not written yet.

`SQLiteConnection` takes its file name as UTF-8 and creates UTF-8 databases
(`sqlite3_open_v2`). Windows paths stay UTF-16 until
[`getLocationForFile`](CvGameCoreDLL/CvDatabaseManager.cpp) returns; that
function is kept for the cross-save file and not called at present. See
[UTF-8 connection](docs/SQLiteSerialization.md#utf-8-connection-december-16-2026).
