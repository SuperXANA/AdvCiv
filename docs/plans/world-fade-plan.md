# World Fade plan: starting the Equus map under a temporary climate

Prepared 2026-12-03 on `PlotTimerDraft-ChatGPT` (AdvCiv overlay) with the
`PyEquusExpandedMap` branch of MLPCiv read alongside.

**Status (2026-12-03, later the same day):** implemented on
`PlotChangeAxisWorldFade` (AdvCiv) and `PyEquusStartingAges` (MLPCiv). What
was built, what the MSVC 7.1 build and the host tests showed and what still
needs a playtest is in `docs/reviews/world-fade-2026-12-03.md`. The text below
is the plan as written before the work; where the two differ, the review is
right. Two differences worth knowing: global warming skips plots under a
temporary change instead of writing to their real layer, and the AI reads the
real map through a scoped view (`RealPlotView`) rather than through a new
parameter on `calculateNatureYield`.

## Goal

An Equus map option makes the map open covered in temporary terrain that fades
away over about 100 turns to reveal the map as generated: Windigo Winter
(Snow, then Tundra, then the true terrain), Daybreaker's Noon (Desert, then
Plains, then true) or Everfree Overgrowth (temporary jungle and forest). The
DLL side must stay generic so that any map script, spell or event can use it.

## Decisions made by XANA (2026-12-03)

| # | Question | Answer |
|---|---|---|
| D1 | Depth of the blanket | Staged two-step fade (e.g. Snow -> Tundra -> true terrain) |
| D2 | Geographic pattern | Hearth-radial plus jitter: timers grow with distance from the nearest starting plot |
| D3 | Layers touched | Land terrain and features. Water terrain is never changed |
| D4 | Forces on the fade | War and peace, worldwide. Nothing else was selected |
| D5 | Starting area | The hearth starts at stage two (Tundra, not Snow) with the shortest timers |
| D6 | Length | About 100 turns on Normal speed, scaled by game speed |
| D7 | Climates | Random pick, with Everfree Overgrowth in the pool beside Windigo Winter and Daybreaker's Noon |
| D8 | Repo layout | Two matching branches: AdvCiv (DLL) and MLPCiv (map script, XML, text) |

## Questions answered from the code

**Q1. When is the blanket applied?**
At the end of `CvGame::setInitialItems`, just before the closing
`AI_updateFoundValues` loop (`CvGame.cpp:262`). It must come after
`assignStartingPlots` and `normalizeStartingPlots` (`CvGame.cpp:185-186`):
both judge sites by the terrain on the plot, and normalization writes with
`setTerrainType` (`CvGame.cpp:2070`, `2327`), which a later expiry would undo.
`afterGeneration` is too early for the same reason, and blanketing before
`addFeatures`/`addBonuses` would change what gets placed.

**Q2. How does Python drive it?**
The DLL calls a new optional map-script callback at that point (working name
`applyStartingPlotChanges`). Equus reads its option, rolls Random with
`gc.getGame().getMapRand()` as the script already does, and makes one call to a
new `CyMap` function that does the per-plot loop in C++. Per-plot functions
(`setTemp*Type`, `changeTemp*Timer`, real-value and timer getters, a clear
function) are exported on `CyPlot` for later spells and events. No Cy file,
`CvPythonCaller` or `CvMapGenerator` is in this overlay; they are imported from
the fork's AdvCiv 1.14 base first, as earlier commits did for other files.

**Q3. How does a one-slot store hold a two-step fade?**
By depth along an axis. Each plot stores, per layer, the axis that caused the
change, a depth (stages left) and a stage length. The visible value is the
axis step applied `depth` times to the real value (Grass -> Tundra -> Snow at
depth 2). When the timer runs out with depth above 1, depth drops by one, the
value is derived again from the real value and the timer restarts; at depth 0
the real value returns. `PlotTempChangeMap::update`
(`PlotTempChangeMap.cpp:274-332`) gains this branch. The new arrays bump the
map save flag from 8 to 9 (`CvMap.cpp:1357`), following the flag-8 precedent.

**Q4. How do war and peace act on the fade?**
The map keeps a world-fade state: the active axis and a progress accumulator
in percent. Each turn `CvMap::doTurn` (`CvMap.cpp:347`) adds a rate (100 at
baseline, lowered per ongoing war between major teams, raised when the world is
at peace, clamped) and converts whole hundreds into ticks. Plots whose cause is
the world axis count down by that many ticks (0, 1 or 2); every other
temporary change still counts down by exactly 1. No random numbers are
involved. The rate knobs are new tags on `CvPlotChangeAxisInfo`, so each
climate can have its own rule.

**Q5. How are hearth and timers computed?**
Plots within the capital's workable radius of a starting plot get depth 1;
all other land gets depth 2. Stage length is a base plus a per-step amount
times the step distance to the nearest starting plot plus jitter from MapRand,
scaled by game speed and capped so the farthest plots finish near turn 100 on
Normal. Later stage restarts add a small SyncRand jitter so neighbours do not
flip on the same turn. The numbers live in XML.

**Q6. What must never be blanketed?**
Water. `setTerrainType` calls `setPlotType` when water-ness changes
(`CvPlot.cpp:4686-4690`), and that path runs `erase()`, which removes units,
city, bonus, improvement, route and feature and is never restored. The setter
gets a guard that refuses a change across the land/water line. Hills and peaks
are plot types and survive a terrain change.

**Q7. What happens to features?**
Nothing is destroyed: `setTerrainType` never validates features, bonuses or
improvements. Features change only through the axis feature table. Two things
the table cannot say today, both needed here: "replace with nothing" (hide
flood plains under frost) and "nothing becomes a feature" (Everfree). The
reader turns empty entries into `NO_*` (`CvInfo_Terrain.cpp:168-246`), so the
schema gains a removals list and a per-terrain growth list (checked with
`canHaveFeature`, with a density percent).

**Q8. What does the AI see?**
Today, the blanket. `AI_updateFoundValues` (`CvPlayerAI.cpp:1061-1117`)
re-scores every revealed plot each turn from current terrain, so a snow world
rates as worthless and the `AI_getMinFoundValue` threshold can stop the AI
settling. Site evaluation must read the real terrain and feature. That needs
real-value getters on `CvPlot` (the timer decides: real value while a timer
runs, current value otherwise, because the store resets real to `NO_*` on
expiry) and a see-through mode on `CvPlot::calculateNatureYield` used by
`CitySiteEvaluator` (not in the overlay; imported from the base).
`CvPlot::isHabitable` (`CvPlot.cpp:5298`) needs the same, or barbarians stop
spawning on a zero-food world.

**Q9. What about code that changes terrain for good?**
Global warming writes current terrain directly (`CvGame.cpp:6464-6541`) and
favours frozen terrain, so on a snow world it would strike everywhere and its
results would be overwritten at expiry. One new function writes to the real
layer while a temporary change is active and falls through otherwise; global
warming uses it and picks targets by real terrain. Any later permanent
terraforming uses the same function.

**Q10. What about map regeneration?**
`CvMap::erasePlots` (`CvMap.cpp:302-308`) does not reset the temp map, so old
timers would restore the previous map's terrain onto the new one. The advc.tsl
automatic regeneration at `CvGame.cpp:265` triggers this without the player
asking. `erasePlots` must reset the temp map and world-fade state.
`regenerateMap` calls `setInitialItems` again (`CvGame.cpp:363`), so the
blanket is re-applied by the same hook.

**Q11. Is it multiplayer-safe?**
The existing countdown uses no random numbers and runs in synchronized
`CvGame::doTurn`. New rolls use MapRand during setup and SyncRand in game.
The climate rolled for Random is stored in the DLL's world-fade state, because
the saved map option only records that Random was chosen.

**Q12. How does the player see it?**
The hover text already has a "becomes X in N turns" line
(`CvGameTextMgr.cpp:3628-3650`) but it calls `GC.getInfo` with `NO_FEATURE`,
`NO_BONUS`, `NO_IMPROVEMENT` or `NO_ROUTE` when the original was empty, lacks a
line break and an include, and its `TXT_KEY_PLOT_*_BECOMES_TURNS` keys exist in
neither repo. These are fixed, and the line shows the next stage with its
turns plus the true terrain.

**Q13. Is it fast enough?**
Equus Huge is 120 x 84 = 10,080 plots. The turn-0 pass passes
`bRebuildGraphics = false` and runs before final initialization, where
`updatePlotGroup` does nothing. In game the jitter spreads flips over many
turns.

**Q14. What blocks a build today?**
Found by reading: mismatched member names and a malformed destructor in
`CvInfo_GameplayMechanic.h:77-78` / `.cpp:9-13,167-168`; undeclared `kPlot`
and `NONE` at `CvGame.cpp:2027,2043`; undeclared `itPlayer` at
`CvPlayerAI.cpp:27695,27709`; a return-type mismatch at `CvPlayer.h:1750`;
missing braces at `CvPlot.cpp:5359-5367`. These come from earlier ported
branches, not from the plot-timer work.

## Work order

0. Create the two branches. Repair the build blockers in Q14.
1. Storage: cause axis, depth and stage length per plot for terrain and
   feature; real-value getters; a clear function; land/water guard;
   `erasePlots` reset; save flag 9; hover-text fixes.
2. Axis application: a `CvPlot` function that applies an axis at a depth;
   staged expiry; schema additions for removals, growths and fade-rate knobs.
3. World fade: the map-wide apply function with hearth-radial timers; the
   war-and-peace accumulator; saved world state.
4. Hooks: the `setInitialItems` callback; `CyMap` and `CyPlot` exports.
5. Readers: see-through site evaluation, `isHabitable`, global warming.
6. MLPCiv: the Equus option and callback, three axis XML entries, text keys.
7. In-game checks by XANA (below).

## Verification

- AdvCiv: g++ C++03 stub fixtures under `tests/`, in the style of
  `tests/plot-timers/check.py`, for staged expiry, hearth depth, the
  accumulator, the land/water guard, regeneration reset and flag 8 -> 9 loads.
  There is no MSVC toolchain or full source tree in the cloud session, so a
  real DLL build is XANA's step.
- MLPCiv: extend `tests/check_equus.py` and `tests/check_python24.py` for the
  new option row, the callback and Python 2.4 syntax.
- In game: start Equus under each climate; confirm starts are placed as on a
  normal map, the capital has food on turn 0, the AI settles, barbarians
  appear, hover text shows the stages, a war visibly slows the fade, a save
  and reload keeps timers, and map regeneration leaves no stale terrain.

## Resolved by XANA (2026-12-03, second round)

1. **Climates.** The option is named "Age of the World". Its values are the
   default "no magical climate", Windigo Winter, Daybreaker's Noon, Everfree
   Overgrowth and Random. Random rolls among all four, including the default.
   The magical climate only controls the temporary plot changes; the game's
   ordinary Climate setting (Temperate, Rocky and so on) still decides the map
   that is revealed when the timers run out.
2. **Terraforming magic.** No spell system exists in the DLL yet, so none is
   built here. The per-plot functions are exported for it. The future spell
   model follows Ashes of Erebus (`black-imperator/aoedev`).
3. **Fade rules per climate.** Windigo Winter: wars slow the thaw, peace
   speeds it. Daybreaker's Noon: the heat lingers while one civilization
   leads the rest in score; war and peace do not matter. Everfree Overgrowth:
   no strife rule, the rate is rolled at random every turn.
4. **Branches.** `PlotChangeAxisWorldFade` in AdvCiv, off
   `PlotTimerDraft-ChatGPT`. `PyEquusStartingAges` in MLPCiv, off
   `PyEquusExpandedMap`.
5. **Build repairs** are the first commit on the new branch; feature commits
   follow. Validation uses the `dll-build` workflow: after the feature code is
   written, one further commit adds `.github/workflows/auto-dll-build.yml`
   from `dll-build` with the three provenance pins filled in (base = pinned
   1.14, feature = the feature commit just written, workflow = the `dll-build`
   commit copied). That workflow compiles whatever is in `CvGameCoreDLL/`, so
   the same commit also has to bring the pinned 1.14 sources the overlay does
   not carry.
6. **Option label:** "Age of the World".
7. **Spell over winter.** A spell's temporary terrain laid on a world-fade
   plot ends the world fade on that plot for good, as the Windigos' banishment
   did in canon. When the spell expires the true terrain returns.
