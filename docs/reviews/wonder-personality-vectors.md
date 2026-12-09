<!-- XANA: 12-09-2026 Preserve optional personality controls (ChatGPT) -->
# Wonder personality controls

The Wonder fixes from `62649e1b3397b96f8b69779436a37ea0f9cf4989` use the five decision-specific names in `1852eea5b253918dc6378600bcc2c1f255aed779`. Existing leader records may omit all five. The general world-wonder building score continues to read `iWonderConstructRand`.

| Current XML name | Earlier XML name or names, in priority order | Decision |
| --- | --- | --- |
| `iWonderSmallEmpireBuildTurnLimitRand` | `iWonderConstructNewbornEmpireRand` | Varies the first opportunistic build-time limit for a small empire in a neutral area. |
| `iWonderPeacefulBuildTurnLimitRand` | `iWonderConstructAncientEmpireRand`, `iWonderConstructAnicentEmpireRand` | Varies the second opportunistic build-time limit. A winning land war can qualify, and the AI compares the wonder with its best alternative building. |
| `iWonderHighProductiveCityAttemptRand` | `iWonderConstructAreaCompetitivenessRand` | Varies the later attempt roll in a city with sufficiently high production rank and population. |
| `iWonderUnlockTechBonusWeight` | `iWonderResearchRand` | Weights the personality bonus for research that unlocks a world-wonder building. |
| `iUWAIWonderOpportunityCostWeight` | `iWonderProductionCovetValue` | Weights available wonders in UWAI's estimate of peaceful building opportunities forgone during war. |

The optional elements occur immediately after `iWonderConstructRand` in table order. Within each row, the current name appears first, followed by the earlier spellings in order. The first valid spelling in each record wins. A value from 0 through 65535 is valid. Zero removes the variable contribution from that decision. A missing or out-of-range setting inherits an explicit value copied from `LEADER_DEFAULTS`, including zero. With no inherited override, the getter follows the leader's effective `iWonderConstructRand`.

At `UWAI_PERSONALITY_PERCENT=100` each leader keeps its own settings. At other percentages, a column with an override blends each non-barbarian leader’s effective value against that column’s median. The blend fills omissions using the original legacy values before computing the median. A column with no overrides follows the original legacy blend.

The port keeps the existing Wonder RNG calls and their order, the wider research-factor multiplication, and the fixed-point guard in UWAI’s building calculation. Available wonders use the authored Wonder weight. The mix of units and peaceful buildings uses the leader’s effective `iBuildUnitProb`. The separate military loss percentage applies in Effort when valuing projected casualties. [Military losses, covert raids and nuclear deterrence](military-raid-deterrence-personality.md)

The pinned baseline sets `ENABLE_XML_FILE_CACHE` to zero in `CvInfo_Base.h`. The checks cover the active XML read path.

For checks that read the actual schema and source without invoking a compiler, run the following commands from the repository root.

```sh
python3 tests/wonder-personality/check.py --source-only
python3 tests/wonder-personality/check_blend.py --source-only
```

The source-only checks inspect all 54 stock leaders, the order and optionality of all 2,048 combinations of the eleven current and historical element spellings, the loader and getters, and the five UWAI member bindings. Running the scripts without a flag uses the same source checks. The optional `--compile-fixture` flag builds and runs the isolated C++03 fixtures. These checks do not simulate Firaxis XML parsing or live Civ4 turns.
<!-- XANA: 12-09-2026 Preserve optional personality controls (ChatGPT) -->
