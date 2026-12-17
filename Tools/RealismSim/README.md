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

## One-sided offers

From the repository root, run `bash Tools/RealismSim/run.sh` with Python 3 and
g++. This includes the memory tests and the offer fixture. The runner launches
`mock/offers` in a separate process for each mode because the DLL caches the
first mode read. No game installation or network access is needed.

[The decision matrix](../../docs/realism-offers.md) explains which refusals
should change. [offers.cpp](mock/offers.cpp) exercises the extracted
`AI_considerOffer` from entry through the one-sided return, the actual attitude
and shift helpers, `AI_prDenyHelp`, both UWAI decision functions and the
reparations formula. It fails on an unexpected fall-through to barter.
[OfferWorld.h](mock/OfferWorld.h) supplies single-item lists, a mock world,
controlled war utilities and a fixed conversion of ten trade units per utility.
The two hashes are inputs in units of 1/2048. The mock uses its own fixed-point
math and power approximation. The fixture observes calls and memory writes
inside the offer. The game UI, event dispatch and XML loader are outside it.

The sweep uses six relationship cases plus five possible inherited attitudes
for a requester capitulated to a third party. Each is crossed with five
ordinary attitudes, five thresholds, five trust values, UWAI on/off, two
item types and three values. Expect 16,500 cases in each mode, zero check
failures and zero asserts. Fixed scenarios also check strict and inclusive
cutoffs, the two hashes, forced peace, war plans, power, grants, cooldowns,
hypothetical offers, missing profiles and vassal resource tribute.

By default the extractor reconstructs the previous gate and the 1.14 offer
branch from the current code. To repeat the comparison against the actual
historical sources in a clone that contains both commits, run the following
from the repository root. The paths must be absolute because extraction runs
in the mock directory.

```bash
(
  set -e
  refs="$(mktemp -d)"
  refs="$(cd "$refs" && pwd)"
  trap 'rm -f "$refs/base.cpp" "$refs/previous.cpp" && rmdir "$refs"' EXIT
  git show 5970334b64a875b5cdb370c94fc9a98db4eacda6:CvGameCoreDLL/CvPlayerAI.cpp > "$refs/base.cpp"
  git show 0afe5b37c0921ad4994ff75935b5f8ce7513b9c5:CvGameCoreDLL/CvPlayerAI.cpp > "$refs/previous.cpp"
  REALISM_BASE_CPP="$refs/base.cpp" REALISM_PREVIOUS_CPP="$refs/previous.cpp" bash Tools/RealismSim/run.sh
)
```

## Diplomacy options

The same runner calls [check_diplomacy.py](mock/check_diplomacy.py). It checks
the two new CyPlayer exports and the original attitude export during extraction,
then compiles their method bodies against the offer fixture. The Python test
feeds those results to the actual `CvDiplomacy` class with mocked game objects.
Only Python 2 debug print syntax is adapted in memory for Python 3.

Each mode covers four relationships, five attitudes, three trust levels, six
thresholds (including NONE) and both outcomes of the war eligibility check.
In active mode a one-unit request at equal power with UWAI off makes every
demand affordable. Its memory write identifies the DLL route even if a plea
would fail the unforced veto. Modes 0 and 1 are compared with the original
Pleased cutoff. The test also checks the click event, acceptance or rejection
reply, and separate team, vassal tribute and wartime paths. It does not load
Boost.Python into Civ4. See [the binding and screen rules](../../docs/realism-offers.md#how-python-chooses-ask-or-demand).
