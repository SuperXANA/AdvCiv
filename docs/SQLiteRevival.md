# Recording a second conquest on the same turn

**December 22, 2026 · SQLiteSerialize-ChatGPT · per-game schema 4**

A participant can die several times on one turn. Every confirmed transition
from alive to dead gets an elimination ID. Every last-city transfer supplies
evidence for at most one death of that participant. The same participant,
turn, cause and conqueror can all repeat.

## How it works

[LastCityLossSet](../CvGameCoreDLL/CvSQLCommand.cpp) stores the number of
eliminations already written in `LastCityLoss.iEliminationsBefore`. It
refreshes that value on every replacement, even if the taker is identical.
The existing `EliminationAdd` assigns the next zero-based ID with the same
count. Elimination rows are append-only and IDs are contiguous.

[queryNote](../CvGameCoreDLL/CvSQLStructs.cpp) accepts a loss on the current
or preceding turn if the saved value is present and no elimination **of
this participant** has an ID at least that large. Another participant's
death cannot use the note. An insert that fails cannot use it either.
A death with cities left still yields `OTHER` and closes that life. A new
transfer before confirmation replaces the previous note.

[CvGame::recordElimination](../CvGameCoreDLL/CvGame.cpp) continues to
require zero cities for attribution. A conquest by a nonparticipant keeps
`CONQUERED` with a null taker. A transfer without conquest keeps `CEDED`.
At the ending, the final scan can record a still-pending loss once with
`bConfirmed = 0`. Extended play cannot add confirmation later. The
unchanged `setAlive` equality guard skips duplicate state notifications.
No uniqueness rule on participant and turn would preserve all these events.

### Three designs compared

| Design | How it prevents repeated credit | Cost and tradeoff |
|---|---|---|
| Delete a pending record | Remove this participant's note at every death, including `OTHER` | The insert and delete must commit together. Requires a second write or a trigger and a way to recognize spent notes from v3. |
| Give every loss a unique ID | Record the exact loss ID used, enforce uniqueness and retire superseded or invalid notes | Supports an audit of each individual transfer. Requires persistent sequence state or an append-only loss table and a reference from the death. |
| Use existing elimination IDs, as shipped | The next death of the same participant permanently closes all earlier notes | One additional integer per working row. The death itself consumes the note. No extra command, trigger or loss history. |

The selected number identifies a boundary between lives. Two losses
before any death can share that number. Only the latest of them matters.
The archive already preserves each separate death in order by
`(iArchiveID, iEliminationID)`. A future feature that needs the complete
sequence of city transfers would benefit from unique loss IDs.

## What happens to existing saves

The [two new steps](../CvGameCoreDLL/CvGameDatabaseSchema.h) run inside the
manager's existing upgrade transaction. They add a nullable integer with a
nonnegative check, then set it to the current elimination count for an old
note only when no death of its participant is on or after the loss turn.
The frozen version 1–3 SQL stays byte-for-byte intact. The normal load path
records the upgrade in `SchemaUpgrade`. No manual SQL is required.

| Input | Result |
|---|---|
| Schema 1 or 2 | Existing steps run first. No historical losses are fabricated. |
| Schema 3 with an unambiguous pending loss | Pending across upgrade and reload. The same age limit applies. |
| Schema 3 with a death on or after the loss turn | Leave the new field null. A same-turn loss could have preceded or followed that death. A fresh transfer supplies its own number. |
| Schema 4 | Resume the saved state directly. No reclassification on load. |

Already written eliminations and archived games are untouched. A missing
v3 conquest cannot reliably be recovered. The archive still uses schema 1
and record hash version 1. Its completeness check allows missing Build A
fields only when a recorded upgrade started below version 3. Upgrading
from 3 to 4 alone cannot excuse missing standings. Save flag 29 and the
command opcodes are unchanged. Keep the original save for use with #47,
whose database reader rejects a newer embedded schema.

## Why updating the agent cache works

[CvPlayer::verifyAlive](../CvGameCoreDLL/CvPlayer.cpp) already recognizes a
dead player with a unit or a city. On the transition back to life,
`setAlive` now calls `playerRevived` for any previously living player,
including a colony with a parent. The call runs after the team count changes
and before the Python notification. First activation still uses
`initInGame`, which resets the ever-alive flag, registers the participant
and calls `colonyCreated`. Revival keeps the existing participant and parent.

[CvAgents](../CvGameCoreDLL/CvAgents.cpp) inserts the revived player into the
living lists and the current team's living membership. It adds the team only
when the player is its first living member. The actual master determines
vassal entries. Minor civs stay outside major lists. Revival leaves the
ever-alive lists alone. Existing handling of a *new* colony reusing a former
slot, including duplicate ever-alive entries until reload, is unchanged.

A confirmed death looks up its participant directly by slot. The cache
matters to personality and control updates and to the ending scan for
unconfirmed deaths. Neither change substitutes for the other.

Defeat can release the UWAI military branches. A save omits the dead
player's UWAI block, while the reader of a living major expects all
branches. On revival the major's UWAI owner and branches are initialized
before leader changes, and any units already placed are counted once.
The normal enabled UWAI update follows the agent-cache update.

## Evidence

Pimedasus is the hypothetical restorer in these fixtures. The tests set
player state directly and introduce no spell, unit, XML or resurrection rule.

| Turn | Simulated sequence for one participant | Observed in the C++03 host test |
|---|---|---|
| 40 | Slot 4 takes the last city | Death 0, `CONQUERED`, taker 3 |
| 40 | Restore a city, lose it to slot 0, save and reload before death | Death 1, `CONQUERED`, taker 0, same image and digest as uninterrupted play |
| 40 | Restore and repeat the identical conquest | Death 2, `CONQUERED`, taker 0 |
| 40 | Restore only a unit and lose it | Death 3, `OTHER`, no taker |
| 40–41 | Two transfers, another participant dies, reload and confirm the latest transfer next turn | Death 5, `CEDED`, taker 0 |
| 41 | Restore and lose a city again | Death 6, `CONQUERED`, taker 3 |

A separate colony fixture reuses slot 1 as participant 4. Its three
conquests on turn 40 reach the archive with takers 3, 0 and 2 and flags
1, 1 and 0. The previous slot holder keeps a separate death. The colony
keeps one participant row and the original parent.

### Running the tests

From the repository root, with assertions enabled and the bundled SQLite
sources available, run the following commands.

```sh
python3 tests/test_revival_sql.py
python3 tests/test_colony_revival.py
for driver in tests/test_sqlite_*.py
do
    python3 "$driver" || exit 1
done
```

- [SQL comparison](../tests/test_revival_sql.py) uses Python 3.11+ with
  SQLite image support. It checks the original predicate as a negative
  control and extracts the new SQL from the C++ sources. The two reference
  models and the production SQL agreed on 2,055 losses, 1,233 deaths and
  412 image reloads in the seeded run.
- [Cache regression](../tests/test_colony_revival.py) compiles the cache
  operations, the beginning of `setAlive` through the Python notification
  and UWAI initialization and unit accounting against stand-ins. It compares
  the incremental lists with a full rebuild after the transitions.
- [Savegame](../tests/test_sqlite_savegame.py) compiles production commands,
  wrappers, the manager and extracted game record functions against game
  stand-ins. [Archive](../tests/test_sqlite_archive.py) checks real SQLite
  files, including a completed v3 game and an incomplete one. All eight
  SQLite drivers passed. The savegame and cache regressions also passed
  ASan and UBSan with leak detection disabled under tracing.
- [Windows console check](../CvGameCoreDLL/BuildSQLite/check35x.c) exercises
  the migration and repeat loss in a small SQLite fixture on both builders.
  The native build compiles the DLL. It does not run Civilization IV.

## Native verification

[Buildkite #48](https://buildkite.com/xana/advciv/builds/48) passed on both builders. Both C and
C++ probes reported `_MSC_VER == 1310`. Each link used `sqlite3.lib`.
Source verification passed with matching expected and actual DLL trees and
SHA-256 manifests. Both builders ran the schema 4 console check.

| Configuration | Warnings | Errors | DLL bytes | DLL SHA-256 from the builder |
|---|---:|---:|---:|---|
| [Release](https://buildkite.com/xana/advciv/builds/48#01a29c74-8dcf-43cd-87ab-dca2d46ee147) | 0 | 0 | 7,352,320 | `f310f2b27a7bbe6ced05f8e1219054690cfede5f409782916af9825cb45afd5e` |
| [Debug](https://buildkite.com/xana/advciv/builds/48#01a29c74-8dd5-45a6-80e2-32e209bb3b73) | 0 | 0 | 26,615,808 | `e9b0c46d66f10b5a3759bee610d233ab9caee3f650cc2aad372940c03f0c3e7a` |

The [parent](https://github.com/SuperXANA/AdvCiv/commit/ea67f20d1d89aa008b04c724b983b941a6ba62a2)
is the December 22 update of `SQLiteSerialize-ClaudeAI`.
The [source commit](https://github.com/SuperXANA/AdvCiv/commit/8b7febb22d9d542a91186621c0ef14ef12d628f4)
is pinned by its [build commit](https://github.com/SuperXANA/AdvCiv/commit/b70ee1e5a2d0d3e0765e23d6505a47bd1d962ba6).
The [coverage record](reviews/sqlite-revival-coverage-2026-12-22.json)
includes both jobs, pins, test scope and outstanding checks. The additional
Python comparison and documentation leave the compiled source tree unchanged.

## Remaining gameplay verification

Use a disposable single-player game with a colony and another living rival.
Record the colony's player and participant IDs before defeat. Restore that
same player with WorldBuilder or a test hook and let `verifyAlive` run.
Before reloading, check that the living major iterator sees the colony once
and that changing its personality or control writes against the same ID.
Save and reload after restoration to check the full UWAI stream. Repeat
with a second city capture on the original turn, then with only a unit.
Also end a game before a delayed death is confirmed. Inspect `sqlite.log`
and the archive for the expected takers and confirmation flags.

```sql
SELECT iArchiveID, iEliminationID, iTurn, iParticipantID,
       szCauseKey, iTakerParticipantID, iScore, bConfirmed
FROM Elimination
ORDER BY iArchiveID, iEliminationID;
```
