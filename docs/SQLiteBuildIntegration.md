# AISurvivor SQLite build integration

## SQLite 3.55.0 and UTF-8 paths

The [AISurvivor source](https://github.com/SuperXANA/AdvCiv/commit/67e670ecd7234fefc0232bd459013ea7d5db3c66)
supplies the complete `sqlite` and `BuildSQLite` directories. The Release and Debug
targets of `Project/AISurvivorSQLite.vcxproj` run `sqlite_check` before linking
the DLL. The makefile builds 87 C translation units with `SQLITE_THREADSAFE=0`.
Keep all access to this library on the same thread.

The manager uses wide Windows paths through directory creation. The connection
rejects malformed UTF-16, converts the filename with `WideCharToMultiByte` and
opens it using `sqlite3_open_v2` with read/write and create flags. New databases
default to UTF-8. Existing databases retain their original encoding.

Production schema version stays at zero, so game initialization still leaves
this database unavailable. The standalone tests use temporary files. Run
`tests/test_sqlite_wrappers.py` with Python 3 on Linux for the UTF-8 filename,
encoding and conversion failure cases. The test uses an iconv implementation
of the Windows conversion call. Set `SQLITE_TEST_SCHEMA_FIXTURE=1` and
`SQLITE_TEST_AUTHORIZER_FAULTS=1` to exercise schema installation and rollback.

## Historical SQLite 3.7.5 build

Prepared for the pinned AISurvivorStatTracking source f2575de4bb94f561d3e1f0df651489487e3742ae and AdvCiv 1.14 base 5970334b64a875b5cdb370c94fc9a98db4eacda6.

- Bundled SQLite remains 3.7.5 (source ID ed759d5a9edb3bba5f48f243df47be29e3fe8cd7).
- C source manifest follows LIBOBJS0 from the official version-3.7.5 Makefile.in: https://github.com/sqlite/sqlite/blob/version-3.7.5/Makefile.in . It excludes the command-line shell and legacy standalone FTS1/FTS2 extensions. Optional/platform implementations remain guarded by their own upstream macros.
- The omitted sqlite3ext.h is restored from https://github.com/sqlite/sqlite/blob/version-3.7.5/src/sqlite3ext.h . loadext.c includes it even when loading extensions is disabled.
- SQLITE_OMIT_LOAD_EXTENSION deliberately disables unused dynamic extension loading; it is not a schema change. SQLITE_THREADSAFE=1 preserves synchronized library use. SQLITE_CORE matches the upstream integrated-extension build convention.
- Project/AISurvivorSQLite.vcxproj is an additive copy of the pinned base project; its NMake commands use BuildSQLite/Makefile.sqlite. That wrapper includes the machine's Project/Makefile and Makefile.user, compiles SQLite as C (/TC) without the game's precompiled header (/Y-), and links the resulting static library into the DLL. /MD matches the base project runtime convention.
- The separately prepared complete-tree build workflow (not included in this sparse branch) is copied from dll-build 058e4d0e1760f76195071823d3e2dc85c81b7285, with exact branch trigger, complete-tree source path, explicitly allowed additive project file, original machine Project files excluded, a stale-root-source manifest rejection, Rebuild, exact fresh artifact path, and fail-on-missing artifact. It never deletes unknown remote sources.
- All copied core files must preserve the latest 1.14 save migration, especially CvGame save flag 28 and onAllGameDataRead religion/corporation count repair.

### Checks performed

83 bundled SQLite C translation units compiled with GCC in C89 mode. Static library linked to a smoke program, opening an in-memory database, creating/inserting a table, executing and rolling back a transaction, reporting SQLite 3.7.5, and closing cleanly. This is not VC++2003 compilation, full DLL validation, or in-game testing.

Before publishing, recheck the chosen branch refs and queued/in-progress workflows, reconcile active user edits, and review the workflow diff. Shared concurrency prevents overlap only with workflows using the same group; user-triggered/manual external builds cannot be proven absent by GitHub status alone.
