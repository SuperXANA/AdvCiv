# Counting sessions after Regenerate Map

**Build A gap 24 · December 22, 2026 · SQLiteSerialize-ChatGPT**

A running single-player game starts at **one session** on each new map.
Saving it keeps that value. Loading the save gives two sessions. Saving
again and loading the newer save gives three. Returning twice to the
same first save gives two each time. The count follows that save's history.

In [the fourth gameplay run](SQLiteGameDatabase.md#fourth-run-in-the-game-reported-december-22-2026),
the map that won on turn 331 inherited a load of its predecessor. That
original record stays at two. A new run of the same sequence should give
the regenerated game one session if it reaches its ending without a reload.

## Why the existing counter works

[The implementation](../CvGameCoreDLL/CvGame.cpp) resets `m_iNumSessions`
beside the elapsed turn count in `regenerateMap`. At that point the
WorldBuilder check has succeeded, the map script has run and the new turn
origin is known. The reset happens before `setInitialItems` can recurse,
before the automated return and before registration or autosave. The
rule is independent of database availability. Ended games, extended play
and multiplayer keep the previous behavior. The existing database reset
and registration checks are unchanged.

| Design | Effect on loading and map generation | Persistence |
|---|---|---|
| Reset the existing counter and remember the callback decision | Both the replay reload message and `recordEnding` use the new game's count. Repeated and nested calls keep dispatching `beforeInit` after a load. | Reuses the saved integer. Only the callback decision is transient. |
| Add an archive-only counter | Keeps the original counter for map scripts and replay messages. The archive could then disagree with the replay. | Needs a second saved count or baseline, a load rule and defaults for old saves. A memory-only counter would forget prior loads. |

A reset just below the original callback works once. The second reroll
would then see one and skip the callback. Instead, `CvGame::read` remembers
the original `m_iNumSessions > 1` decision immediately after the existing
network-aware increment. [The boolean](../CvGameCoreDLL/CvGame.h) is cleared
by `reset` and lasts until the next full reset or load. It is never written
to the stream. The callback still runs between clearing the old map and
generating the new one. The map regeneration count and RNG order are unchanged.

**Compatibility.** Save flag 29, archive version 1 and record hash version 1
are unchanged. This branch already used per-game schema 4 for the
[revival fix](SQLiteRevival.md). The session patch also works on Build A's
schema 3. Existing saves lack a reliable breakdown of inherited and genuine
loads. Keep their counts and treat affected older results as uncertain
when scoring reloads. Existing archive rows are never rewritten by this fix.

## Regression checks

Run the [host regression](../tests/test_regenerated_sessions.py) with Python 3
and a C++03 compiler. The last two commands use the integrated SQLite tree.

```sh
python3 tests/test_regenerated_sessions.py
python3 tests/test_regenerated_sessions.py --equus /path/to/PrivateMaps/Equus.py
python3 tests/test_sqlite_savegame.py
python3 tests/test_sqlite_archive.py
```

The host test compiles the whole production `regenerateMap` and the relevant
reset, session I/O and automatic regeneration statements. Spies stand in
for the engine, Python dispatcher, database and initial autosave. The real
savegame and archive drivers separately exercise the SQLite code.

| Sequence | Expected session behavior | DLL attempts to call `beforeInit` |
|---|---|---|
| Fresh game, reroll twice | One after each | None |
| Load the initial save, reroll twice | Two before the first reroll, then one each time | Two |
| Three automatic rerolls at fresh setup | One, finalization deferred to the EXE | None |
| Load, then one manual and two nested automatic rerolls | One at each setup, one final autosave | Three |
| WorldBuilder map script, manual and automatic requests | Unchanged, no database reset | None |
| Regenerate, save, load, save again, load | One, two, three | No new regeneration during loading |

The regression also checks Rise & Fall, a missing callback, a disabled
database, a pre-flag-16 stream, network loads and ended games. It fails
on unmodified Build A and on both early and late counter-only resets.

The [Equus revision tested](https://github.com/SuperXANA/MLPCiv/blob/23d785755f8c4b75be5cff4e8cdb4c4d39ae012b/PrivateMaps/Equus.py)
does not define `beforeInit`. Its real Python callbacks, with stand-ins for
Civ's API, returned the load sentinel, Huge Known World and Expanded grid
sizes and the expected landmass engine, including the legacy option
fallback. A callback spy covers scripts that implement the hook.

## Native build and remaining gameplay check

[Buildkite #49](https://buildkite.com/xana/advciv/builds/49) passed both MSVC 7.1 configurations. Both jobs
verified the same 368 top-level sources, compiled the changed game code,
linked the static SQLite library and passed the SQLite 3.55.0 check.
The [source revision](https://github.com/SuperXANA/AdvCiv/commit/0480fff3db34ea747d0d9b8fb8b70afd644c1ca7)
and [build revision](https://github.com/SuperXANA/AdvCiv/commit/9fe295ec8b7babc986f28cae698d7ea2ec6c4a11)
use the existing AdvCiv 1.14 and workflow pins. The
[coverage record](reviews/sqlite-session-coverage-2026-12-22.json) has the
exact revisions and test scope.

| Build | Warnings | Errors | DLL bytes | DLL SHA-256 |
|---|---:|---:|---:|---|
| [Release](https://buildkite.com/xana/advciv/builds/49#01a29ee4-5bc6-4fce-962c-f55d1c9bb8ce) | 0 | 0 | 7,352,320 | `06ea8cf27681f4f013269a630d90d6893ce86b3d096c4a440668a301a6f453a0` |
| [Debug](https://buildkite.com/xana/advciv/builds/49#01a29ee4-5bc9-4172-bc80-3801465b85ec) | 0 | 0 | 26,615,808 | `4633b73027143714eb6284963344ad360d4ba3c6fe109cbca71af284af9ea17e` |

In an additional SQLite host fixture, a retirement on turn 1 was followed
by three separate turn-331 space victories. The counts from the compiled
regeneration harness went through the production ending and archive code.
The victories had one, two and three sessions after zero, one and two
loads, respectively. All four archived records had distinct game IDs and
valid record hashes. Reloading each ended game left the file unchanged.

The host tests and DLL build do not launch Beyond the Sword. For a live
check, save a new Equus game before first contact, retire, load that save
and regenerate twice. End the last map without reloading. In a separate
run, reload the regenerated map once before ending. Check the new IDs and
session counts in a read-only copy of the archive. The expected counts
for those two regenerated maps are one and two. For callback tracing use
a map script that implements `beforeInit`. Each reroll after a load should
log one callback before map generation.

```sql
SELECT iArchiveID, szGameID, szMapScriptName, iEndTurn, szEndKey,
       szVictoryKey, iSessions
FROM Game
ORDER BY iArchiveID DESC
LIMIT 6;
```
