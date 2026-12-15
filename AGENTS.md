# AdvCiv SQLite NetMessage

The verified engine on `SQLiteNetMessage-3231-ChatGPT` is **SQLite 3.55.0**.
The `3231` suffix is historical. [Buildkite #33](docs/SQLite-3.55.0-Buildkite-33.md)
records the exact AdvCiv 1.14, feature and workflow commits, both Windows
builds, and the artifact hashes.

- [Build guide](docs/SQLiteBuildIntegration.md) covers the 87 C files, VC7.1 compatibility headers, native checker and Buildkite pins.
- [NetMessage verification](docs/SQLiteNetMessage.md#verification) distinguishes the simulated round trip from in-game testing.

The library uses `SQLITE_THREADSAFE=0`. Production persistence is still
disabled by [`SQL_SCHEMA_VERSION (0)`](CvGameCoreDLL/CvDatabaseSchema.h).
