# Shared Loop history in CvGame

December 23, 2026 · SQLiteGameHistory-ChatGPT · Built on SQLiteSeedCapacity-ChatGPT at `f5cde0077cb414849c705156a1629f2af31cb78b`.

On `SQLiteGameMemoryRecall-ChatGPT`, the AI uses this snapshot for
[Loop Memory in diplomacy](SQLiteGameMemoryRecall.md). See how Luna’s
defeat by Sombra in one game cost him an attitude point in the next.
The [event-time update](SQLiteDefeatAttribution.md) adds evidence in
live schema 7 and archive schema 2. The snapshot layout below still
applies. Size measurements on this page used live schema 6.

## What belongs where

| Store | Data | When it changes |
| --- | --- | --- |
| `CvGame::getLoopHistory()` | One frozen summary shared by every side, including future arrivals | Single-player registration, regeneration or load. Since January 2, 2027 also a change of the game's labels in Game Details, which is possible only until the first turn ends or two teams meet and never in a loaded game, unless Regenerate Map has set it up anew ([labels typed in the game](SQLiteInGameSeriesOptions.md#round-2-the-labels-in-game-details)) |
| Live SQLite `main` | This game's participants, control, contacts, personalities, wars, eliminations, standings, ending and other game records | As the game progresses |
| `CvGameDebug.sqlite` | Inspectable copy of the current game with the frozen summary in the six Seed tables | Optional export on registration, after load, after recording the ending and, since January 2, 2027, after a change of the game's labels in Game Details |
| `CvGameArchive.sqlite` | Original completed game records across saves | Existing end-of-game write and retry on loading an ended game, subject to SQL_ARCHIVE_WRITE |

Registration builds the snapshot once through the existing archive reader (since January 2, 2027 once more for each change of the game's labels before they are fixed: [labels typed in the game](SQLiteInGameSeriesOptions.md#round-2-the-labels-in-game-details)). The one-time reader still uses SQL. Normal history lookups and snapshot serialization run without SQLite queries. No seed command or seed row is added to the live game. The six empty tables remain in schema 6 so historical schemas can be upgraded and the debug file stays queryable. A private, resizable connection populates those tables only for SQL_DEBUG_EXPORT. Its inserts finish before the target file opens. Export leaves the live image, command count and digest unchanged.

The archive writer still exports only the current game's eligible record. It cannot archive the snapshot again. No archive conversion, date filter, clock dependency or new archive fields are involved. Regeneration clears the old summary before resetting the game and obtains a fresh one when the replacement game registers. Loading an existing game never refreshes history from the archive, even if the archive, labels or settings have changed.

## Reading from C++03

For an ordered pair, pass the exact stored leader, personality and control keys. Pass an empty string for a missing personality. Resolve the reverse direction separately. The functions below illustrate how a future UWAI consumer and a victory checker can use the same object.

```cpp
Seed::Stage const& h = GC.getGame().getLoopHistory();
int const us = h.findLeader(ourLeader, ourPersonality, ourPlayedClass);
int const them = h.findLeader(theirLeader, theirPersonality, theirPlayedClass);
Seed::Pair const* war = h.findPair(us, them);
Seed::Pair const* reverse = h.findPair(them, us);
int const label = h.findLabel(series, season);
Seed::Victory const* win = h.findVictory(us, label, civilization, victory);
```

The lookups use binary search over validated vectors. Missing indices are −1 and missing records return NULL. Do not keep references across load, reset, mode change, regeneration or a change of the game's labels (first turn only), which replaces the history as a whole. The accessors return empty views in unsupported modes, including a switch from single-player to multiplayer after load. No new Python bindings, UWAI scoring rule or Mastery win trigger are enabled.

- For RememberedConflict, inspect the ordered pair's specific sum and corresponding count. Zero observations differ from an observed zero. Keep the reverse pair distinct. Query current-game events through the existing per-game database separately.
- For Mastery, consult positive `iWins` across the eligible labels. Keep `iWinsUnverified` separate. `SEEDED` carries all four counters. In `WINS_ONLY`, both denominators are unavailable (−1), and keys without any win are omitted. The other states carry no rows. Use `getLoopHistoryState()` to distinguish absence, refusal and disabled history.
- The newest-N window and SEASON, SERIES and ALL scope govern strategy. Eligible victory history spans labels. The 5,000-candidate bound, work limits, 4 MiB estimate and row limits still apply before serialization. A partial examination cannot prove lifetime absence. Large pair sets or too many labels can still refuse the snapshot. There is no automatic one-year expiry.

## Save compatibility

**New saves require a flag-30-aware DLL. Keep originals when testing an upgrade.** The current-game image retains its existing framing and 16 MiB limit. A separate flag-30 section immediately follows that image and precedes the fields of CvGameAI. Zero length means no history. The size covers a versioned CvSH payload including state, counts, ordered rows and an FNV-1a checksum for accidental damage. Headers and vector lengths use 32-bit little-endian words. Row integers use signed ZigZag and bounded canonical LEB128. Key lengths are bytes with a maximum of 127. No object images, pointers, padding or live SQL handles enter this format. The 12 MiB decoder ceiling is a separate defensive limit.

| Incoming game | Result |
| --- | --- |
| Flag below 29 or schema before 5 | No archived summary and no extra bytes consumed |
| Flag 29 with schema 5 or 6 | Upgrade the in-memory schema first. Extract ordered rows, validate the complete summary, then remove the legacy seed rows in one transaction and reclaim unused pages. Schema 5 inherits scope ALL. The source file is unchanged. |
| Flag 30 | Restore the two sections independently. A refused current-game image need not erase a valid summary. A damaged history payload with a valid length leaves current-game records available. |
| Network, hotseat or PBEM | Consume framed sections without using local history. No local history is written. |

Malformed legacy rows produce REFUSED with no partial history and are removed from the in-memory image. Keep the original save for recovery. Failure to clear the legacy tables is logged. If encoding fails, the writer logs a problem and emits a zero-length history instead of a partial one. A broken outer length that destroys framing can make the whole save unreadable. Ordinary history failures never cause a replacement archive read.

## Reproduce the measurements

From the feature checkout with Python 3 and GCC/G++, run these commands. The SQLite drivers build the bundled SQLite 3.55.0 sources unless SQLITE_TEST_LIBRARY names a matching static library.

```sh
python3 tests/test_seed_snapshot.py
python3 tests/test_sqlite_savegame.py
python3 tests/test_sqlite_seed.py
python3 tests/test_sqlite_net_command.py
python3 tests/seed_capacity/test_seed_capacity.py
```

The capacity driver generates synthetic archives with MLPCiv identifiers. It compares the old populated image to the new empty current-game image plus the encoded history, including both section headers. All sizes are uncompressed bytes before the EXE handles the save. They exclude the rest of the savegame. The driver checks every lookup and compares recovered rows to an independent archive reading.

| Synthetic fixture | Old image | Current image | History | New total | Verified wins |
| --- | ---: | ---: | ---: | ---: | ---: |
| 489 games, full detail | 3,281,936 | 39,952 | 2,551,138 | 2,591,090 | 489 |
| 490 games, wins only | 159,760 | 39,952 | 81,414 | 121,366 | 490 |
| 608 games, wins only | 165,904 | 39,952 | 87,247 | 127,199 | 608 |
| 610 games, special SEASON fixture | 158,736 | 39,952 | 81,472 | 121,424 | 610 |
| 610 games, special SERIES or ALL fixture | 168,976 | 39,952 | 87,356 | 127,308 | 610 |

All three 610-game cases also retain one unverified win. The SEASON case has 2,142 pairs versus 2,448 for the others. The 1,025-label and dense 220-game stress cases still refuse. The 489-game prototype with fixed-width row integers took 3,659,751 bytes combined. Compact row integers avoided this regression. Resident C++ heap use and actual compressed Civ4 save sizes are separate measurements.

Host checks exercise the production codec, extracted game glue and SQLite library. In Civilization IV, verify a flag-29 upgrade with an existing victory, make a fresh save, reload it with the archive unavailable, compare the debug rows and game records, regenerate once and play through an ending. Confirm that exactly one new archive record is produced and that reloading the ending keeps that first record.
