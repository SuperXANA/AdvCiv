# Realism System test tools

Run `./run.sh` (needs g++ and python3). No MSVC or Civ4 SDK required.

- `stub/` - minimal stand-in for the precompiled header; syntax check and
  unit test (`test_memory.cpp`) of `CvAIVectorMemory.cpp`: record, recall by
  similarity, attention weights, forgetting, save/load.
- `mock/` - a tiny fake game world (`CvGameCoreDLL.h`). `extract.py` pulls the
  realism code out of the real `CvPlayerAI.cpp`, `CvPlayerAI.h` and `CvEnums.h`
  (found through the `// XANA: 05-02-2026 Realism System` tags), and `sim.cpp`
  plays it through diplomatic stories and prints how the long-term bond and
  trust develop, which deed is given as the reason, and which attitude the
  leader acts upon. `sim 0` / `sim 1` test the modes.

Limits: the `scaled` class here only mirrors the parts of ScaledNum that the
code uses, and the original stories use synthetic BtS-like numbers. Passing means the
logic is consistent and C++98-clean, not that the DLL builds. When the realism
code starts using a new game function, add it to `mock/CvGameCoreDLL.h`.

## Adaptive diplomatic memory

The game reads three optional integer defines from Assets/XML/AI_Variables_GlobalDefines.xml
on each staggered ten-turn sweep. The compiled defaults also work with older assets.

| Define | Default | Effect |
| --- | ---: | --- |
| REALISM_MIN_MEMORIES_PER_PLAYER | 4 | Protect the strongest qualifying deeds for each relevant player. Zero disables reservations. |
| REALISM_MEMORIES_PER_CONTACT | 24 | Budget growth per living, met, major player on another team. Zero keeps the budget at 256. |
| REALISM_MAX_ADAPTIVE_MEMORIES | 384 | Upper bound after pruning. Values are clamped to 256 through 4096. |

The budget is the contact count times the rate, bounded by 256 and the configured
maximum. The rate and reservation inputs are clamped to 0 through 4096. The minimum
is further limited to the budget divided by the number of contacts. Unused slots
are shared. Any deed below strength 2 still expires. The original sign weighting
in trust, agreement refresh, saved data and tie order are unchanged. Setting both
the rate and minimum to zero reproduces the original fixed-pool pruning.

The stub retains the fixed-pool counterexamples and checks protected histories,
ties, expiration, slot reset, save/load and large trust totals. The mock runs the
extracted player turn hook with omitted and overridden defines. The extraction
script checks the three shipped default values. This check is for the stock test
checkout and will report edits to those defaults. It does not run the game loader.

## Diplomatic surprise timing

Run `bash Tools/RealismSim/run.sh` from the repository root. The runner
checks 24 timing cases per observer, alongside the earlier stories, modes,
save and retention tests. To inspect individual measurements, run
`Tools/RealismSim/mock/sim --timing > timing.csv` after compilation.

- The added cases use [MLPLeaders.h](mock/MLPLeaders.h), a pinned subset of
  MLPCiv leader fields after inheritance. The original stories keep their
  synthetic leaders. The observer uses mock slot and personality index zero,
  map seed 123456, no capital plot, Normal speed and no vassals.
- The extractor now includes the native memory-count dispatcher, setter,
  cache update and attitude contribution. A read-only probe captures the
  event locals after immediate shock and before target recalculation.
  The mock approximates signed Win32 MulDiv with nearest rounding for
  in-range operands and uses the no-capital hash and random draw sequence.
- Each CSV row covers one call. A tick runs the observer update. Immediate
  and convergence columns are signed components of delta. Added counts new
  records and records counts the whole pool. With multiple derived deeds,
  deed columns show the last one and immediate covers the whole call.
  Deed fields are zero when there was no new deed. In war_raze the last
  two ticks are 29 turns apart, with 28 intervening updates run silently.
- The [timing review](../../docs/realism-surprise-timing.md) describes
  native call order, policy choices, controlled inputs and limitations.
