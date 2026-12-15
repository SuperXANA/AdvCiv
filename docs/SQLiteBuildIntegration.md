# AISurvivor SQLite build integration

## NetMessage with SQLite 3.55.0

[Buildkite #33](SQLite-3.55.0-Buildkite-33.md) passed on December 15, 2026. Debug and Release
each produced a Win32 `CvGameCoreDLL.dll` with zero warnings and zero errors.
The record includes the three Git pins, source ID, Windows job links and output
SHA-256 hashes. The `3231` in the branch name refers to the earlier 3.23.1 build.

The [AISurvivorStatTracking import](https://github.com/SuperXANA/AdvCiv/commit/0a045bc5121a543ec7607e1ba2b5cecc03264e94)
supplied the complete [engine](../CvGameCoreDLL/sqlite) and
[build files](../CvGameCoreDLL/BuildSQLite). The combined branch retained
the NetMessage C++ code and the [SQLite project](../CvGameCoreDLL/Project/AISurvivorSQLite.vcxproj).
That project runs `sqlite_check` before `sqlite_dll` in Debug and Release.

### What made the VC7.1 build work

The [NMAKE file](../CvGameCoreDLL/BuildSQLite/Makefile.sqlite) compiles
87 SQLite files as C with `/TC /Y- /MD` and links `sqlite35x\sqlite3.lib`.
Both configurations use `SQLITE_DISABLE_INTRINSIC=1` and
`SQLITE_HAVE_C99_MATH_FUNCS=0`. Keep SQLite calls on a single thread
because this library uses `SQLITE_THREADSAFE=0`.

| Symptom | Verified fix |
|---|---|
| Undefined `sqlite3JsonVtabRegister`, `sqlite3RegisterJsonFunctions` or `sqlite3Upsert*` | Include `json.obj` and `upsert.obj` in the archive and give both compile rules. Keep `window.obj` too. |
| Unresolved `_signbit` | Force-include [vc71-signbit.h](../CvGameCoreDLL/BuildSQLite/vc71-signbit.h) in `func.c` and `vdbemem.c`. The `_copysign` check preserves negative zero. A comparison with zero loses the sign. |
| Unresolved `_GetTickCount64@0` | [vc71-ticks.h](../CvGameCoreDLL/BuildSQLite/vc71-ticks.h) resolves the Win32 API at runtime in `os_win.c`. The wrapping 32-bit fallback is only for the randomness input. |
| Signed-zero test fails before the bind | [check35x.c](../CvGameCoreDLL/BuildSQLite/check35x.c) constructs the x86 negative-zero bytes explicitly. It verifies that NUMERIC storage preserves the sign and `abs()` returns positive zero. |
| An old check expects `3023001` or a 3.23.1 PASS marker | Use the checker and makefile from the same import. The checker compares the runtime version and source ID with the header. Confirm the exact release in the log. |

### Reproducing the Buildkite check

1. For the original build, inspect [the tested checkout](https://github.com/SuperXANA/AdvCiv/tree/9be3969b45b7f908767cf932a1bb1399cee68d71) and [its pin file](https://github.com/SuperXANA/AdvCiv/blob/9be3969b45b7f908767cf932a1bb1399cee68d71/.buildkite/dll/pins.env). The feature pin identifies the **combined** DLL sources. The sparse AISurvivor donor alone lacks the NetMessage changes.
2. For a new source revision, commit the integrated changes first. In a child commit, change only `FEATURE_COMMIT_SHA` in [pins.env](../.buildkite/dll/pins.env) to that full commit SHA. Keep `FEATURE_SOURCE_REF=pinned-snapshot` and the verified base and SQLite workflow pins while those inputs remain unchanged. Push both commits together to trigger the matrix.
3. Check both jobs for the C and C++ probes (`_MSC_VER == 1310`), the expected SQLite source ID, the explicit runtime PASS line, the static library on the DLL link line and the output checksum result. The [build record](SQLite-3.55.0-Buildkite-33.md) shows what each check covered.

The native checker uses in-memory databases. See [NetMessage verification](SQLiteNetMessage.md#verification)
for the separate host tests and remaining in-game work.

## Historical 3.7.5 integration

Prepared for the pinned AISurvivorStatTracking source f2575de4bb94f561d3e1f0df651489487e3742ae and AdvCiv 1.14 base 5970334b64a875b5cdb370c94fc9a98db4eacda6.

- This historical build bundled SQLite 3.7.5 (source ID ed759d5a9edb3bba5f48f243df47be29e3fe8cd7).
- C source manifest follows LIBOBJS0 from the official version-3.7.5 Makefile.in: https://github.com/sqlite/sqlite/blob/version-3.7.5/Makefile.in . It excludes the command-line shell and legacy standalone FTS1/FTS2 extensions. Optional/platform implementations remain guarded by their own upstream macros.
- The omitted sqlite3ext.h is restored from https://github.com/sqlite/sqlite/blob/version-3.7.5/src/sqlite3ext.h . loadext.c includes it even when loading extensions is disabled.
- SQLITE_OMIT_LOAD_EXTENSION deliberately disables unused dynamic extension loading; it is not a schema change. SQLITE_THREADSAFE=1 preserves synchronized library use. SQLITE_CORE matches the upstream integrated-extension build convention.
- Project/AISurvivorSQLite.vcxproj is an additive copy of the pinned base project; its NMake commands use BuildSQLite/Makefile.sqlite. That wrapper includes the machine's Project/Makefile and Makefile.user, compiles SQLite as C (/TC) without the game's precompiled header (/Y-), and links the resulting static library into the DLL. /MD matches the base project runtime convention.
- The separately prepared complete-tree build workflow (not included in this sparse branch) is copied from dll-build 058e4d0e1760f76195071823d3e2dc85c81b7285, with exact branch trigger, complete-tree source path, explicitly allowed additive project file, original machine Project files excluded, a stale-root-source manifest rejection, Rebuild, exact fresh artifact path, and fail-on-missing artifact. It never deletes unknown remote sources.
- All copied core files must preserve the latest 1.14 save migration, especially CvGame save flag 28 and onAllGameDataRead religion/corporation count repair.

### Checks performed on 3.7.5

83 bundled SQLite C translation units compiled with GCC in C89 mode. Static library linked to a smoke program, opening an in-memory database, creating/inserting a table, executing and rolling back a transaction, reporting SQLite 3.7.5, and closing cleanly. This is not VC++2003 compilation, full DLL validation, or in-game testing.

Before publishing, recheck the chosen branch refs and queued/in-progress workflows, reconcile active user edits, and review the workflow diff. Shared concurrency prevents overlap only with workflows using the same group; user-triggered/manual external builds cannot be proven absent by GitHub status alone.
