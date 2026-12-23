# AdvCiv 1.14 · SQLite NetMessage

[Loop Mastery and the proposed Build B seed](docs/SQLiteLoopMastery.md) includes an
[offline SQLite lab](tests/loop_mastery/README.md) and an isolated C++03 reducer
verified in Buildkite #51. No live seed or AI behavior is enabled.

On `SQLiteSerialize-ChatGPT`, [schema 4 and the revival tests](docs/SQLiteRevival.md)
cover same-turn reconquest, delayed deaths, migration and the return of a
colony to living-player iterators.

**SQLite 3.55.0 passed Debug and Release with MSVC 7.1 on December 15, 2026.**
The branch name `SQLiteNetMessage-3231-ChatGPT` retains the previous 3.23.1 label.
See the [Buildkite #33 record](docs/SQLite-3.55.0-Buildkite-33.md) for the exact inputs, Windows jobs and checksums.

- [Build and compatibility guide](docs/SQLiteBuildIntegration.md)
- [SQL commands and NetMessage verification](docs/SQLiteNetMessage.md#verification)

The SQLite upgrade imported the complete [sqlite](CvGameCoreDLL/sqlite) and
[BuildSQLite](CvGameCoreDLL/BuildSQLite) directories from `AISurvivorStatTracking`.
Keep them together when porting this build. Searching for XANA tags alone
will miss upstream sources and generated headers.

## Merging tagged game changes

To merge this branch, find all the tags indicated in the CvGameCoreDLL and XML files and merge those code lines into the data utilized by AdvCiv.
Each branch has self-contained additions, so only new tags are outlined in the uploaded files found here.

File type:
CPP / H:

// XANA:

XML:
< ! -- XANA: