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
code uses, and the mock leaders use made-up BtS-like numbers. Passing means the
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
