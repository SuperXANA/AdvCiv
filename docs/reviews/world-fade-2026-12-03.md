# World fade: staged plot changes (2026-12-03)

Branch `PlotChangeAxisWorldFade`, off `PlotTimerDraft-ChatGPT`. The plan and the
decisions behind it are in `docs/plans/world-fade-plan.md`. The map script, the
axis XML and the text keys are on MLPCiv's `PyEquusStartingAges` branch.

## Commits

| Commit | What |
|---|---|
| `1fde8b0` | Build repairs in the overlay; upstream 1.14 fixes restored |
| `831623a` | Unmodified `CyPlot`/`CyMap` files from pinned 1.14, for editing |
| `905cae9` | Staged plot changes and the world fade, with tests |
| `725056e` | Build workflow with pins, plus the 342 pinned 1.14 sources the branch lacked |
| `4b51edc` | `CvString::empty` in place of a nonexistent `isEmpty` |
| `cd188d9` | Build pinned to `4b51edc` |

## What was verified

**MSVC 7.1 build.** Workflow run 47166672840 on `cd188d9`: Release and Debug
both succeeded with no compiler warnings, and both DLL artifacts were
uploaded. Pins: base `5970334b`, feature `4b51edcc`, workflow `a3997559`.
The run before it (47165499601 on `725056e`) failed on six `isEmpty` calls in
`CvPlotChangeAxisInfo::read`, five of them older than this branch.

**Logic, on a host fixture.** `tests/support/fixture.py` compiles the real
`PlotTempChangeMap.h/.cpp` and the real bodies of the `CvPlot` and `CvMap`
functions involved (lifted from the sources by signature) against small engine
stand-ins, with g++ `-std=c++03 -Wall -Wextra -Werror -pedantic` and
ASan/UBSan.

| Test | Result |
|---|---|
| `tests/world-fade/check.py` | 356 checks: axis walk, two-stage expiry, world pass with hearth, speed scaling, war/score/random pace, plain timer over a world plot, lasting changes, real view, save round trip, outside writes, cities over hidden features |
| `tests/plot-timers/check.py` | pass |
| `tests/plot-restoration/check.py` | 3,744 sequences |
| `tests/plot-variety/check.py` | 1,975 sequences, negative control detected |
| `tests/map-lifecycle/check.py` | statement order in `CvMap.cpp`; real read/write for the flag 8 and flag 9 layouts |

## What was not verified

Nothing here has run in the game. In particular:

- that the XML loads (`CIV4PlotChangeAxisInfos.xml`, its schema, the text keys);
- that the engine calls `applyStartingPlotChanges` and tolerates map scripts
  that do not define it;
- graphics after a change, on turn 0 and during play;
- AI settling under a world change, and barbarian and animal spawning;
- the real save stream (the fixture uses a word stream of its own);
- network play.

The fixture's stand-ins model only what the lifted code touches. Yields,
sight, plot groups and the real `setTerrainType`/`setFeatureType` are outside
it, except for the two `note...Set` hooks those setters now call.

## Behaviour changes to existing code

- `setTempTerrainType` refuses a change across the land/water line, a change
  to `NO_TERRAIN` and a timer of 0 or less. `setTempFeatureType` refuses a
  timer of 0 or less.
- Asking for the original terrain (or feature and variety) while a change is
  active ends the change at once. This settles two questions that
  `plot-restoration-2026-10-30.md` left open: a zero duration is refused, and
  a request for the original is a cancel.
- Terrain or a feature written through the ordinary setters by anything else
  ends the temporary change on that layer. This settles the third open
  question (permanent edits during a temporary effect): the ordinary setter
  wins. `setPermanentTerrainType`/`setPermanentFeatureType` are for changes
  that should show only after the temporary one has run out.
- `PlotTempChangeMap::update` takes the world's tick count and returns whether
  a terrain or feature change is left. `read` takes a flag for the stream
  layout. Map save flag is 9.
- `tests/map-lifecycle/version-check.cpp` is removed. It held its own copy of
  the old read/write code; the lifecycle test now runs the real one.

## Noticed, not changed

These are in the gameplay-mechanic code that the branch inherited:

- `CvGameplayMechanicInfo::read` assigns `PositiveRagnarokCounterPlotChangeType`
  to the Gehenna axis and the Negative tag to the Elysium axis, while the
  header comments say Elysium is the positive one.
- `CvPlayer::reset` fills the gameplay-mechanic cache and then resets the
  yield-change maps further down, so the cache is empty until the refresh at
  the end of the first `CvGame::doTurn`.
- `normalizeRemoveBadTerrain` and `normalizeAddGoodTerrain` add the civ's
  yield change for the plot's current terrain to every candidate terrain.
- `TerrainYieldChangeData` is copied by value into a vector and never frees
  its yield array.
