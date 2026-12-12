# How personality variants affect the MLPCiv roster

**Use a versioned, fixed set of medians for normal play.** With that reference, all 144 original profiles kept the same effective inputs in all nine experiments at every tested blend. The new variants still resolved their own inheritance and received their own adjusted values. Leave the personality blend at 100% when the designer wants every authored difference at full strength. The [shipped define](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/Assets/XML/AI_Variables_GlobalDefines.xml#L229-L247) is already 100%.

[Run the tool](#run-the-tool) · [Full comparison counts](summary.csv) · [Changed medians](median-changes.csv) · [Sensitivity](sensitivity.csv) · [Frozen reference](reference.json) · [Existing authoring guide](../uwai-variant-authoring.md)

## What moved

The [split leader file](https://github.com/SuperXANA/MLPCiv/blob/3127e5caf0231a839956b6d6efe51d76aada77d6/Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml) and [personality file](https://github.com/SuperXANA/MLPCiv/blob/3127e5caf0231a839956b6d6efe51d76aada77d6/Assets/XML/Civilizations/CIV4LeaderPersonalityInfos.xml) have 146 records apiece. One is a defaults prototype. One is the barbarian entry. Each of the other 144 leaders selects one distinct profile at weight 1, so every policy starts at the same medians. All scenarios start again from these bytes. The additions are hypothetical, including the illustrative strategies. No game assets change.

The first experiment gives Aqasha, Nerath and Rusa Imperio two new selectable Types apiece. Each inherits its original in full. Six copies change exactly four of the 261 native medians.

| Input | Before | After | Minimum additions on that side | Effect in the game |
|---|---:|---:|---:|---|
| `iDominationVictoryWeight` | 15 | 20 | 2 above 15 | Higher inclination toward Domination |
| `iLimitedWarRand` | 120 | 115 | 6 below 120 | More drive for a positive-utility limited plan |
| No-war at Annoyed | 17.5 | 15 | 1 below 17.5 | Lower input to the Affection cost |
| No-war at Cautious | 70 | 65 | 2 below 70 | Lower input to the same cost |

The minimum is the first possible movement, which can be smaller than the full shift above. For a tied central value, if `k` of `N` observations already lie strictly on the chosen side, adding `N − 2k` on that side reaches the midpoint. A gap between central values takes only one new observation to break. The [sensitivity table](sensitivity.csv) counts hypothetical rows without imposing XML value bounds. A field with no legal values on one side cannot move in that direction.

The [native loop](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/UWAI.cpp#L115-L250) mutates the loaded stock fields. For a raw value `x`, median `m` and blend `p`, the result is `round(((100 − p) × m + p × x) / 100)`. An even population uses the midpoint of the two central values. Round only the final result, with signed ties away from zero. The five tested blends are exact before rounding in the DLL's 1/2048 units. At zero, non-barbarian leaders also lose their favorite civic and religion. At 100 the DLL returns immediately. The reports keep the population medians visible even when bypassed.

| Blend | Originals with a stock change | Stock cells changed | Luna limited war | Luna Domination | Luna Annoyed | Luna Cautious |
|---:|---:|---:|---:|---:|---:|---:|
| 0% | 144 | 576 | 120 → 115 | 15 → 20 | 18 → 15 | 70 → 65 |
| 25% | 144 | 576 | 120 → 116 | 15 → 19 | 16 → 14 | 68 → 64 |
| 50% | 144 | 576 | 120 → 118 | 15 → 18 | 14 → 13 | 65 → 63 |
| 75% | 144 | 498 | 120 → 119 | 15 → 16 | 12 → 11 | 63 → 61 |
| 100% | 0 | 0 | 120 | 15 | 10 | 60 |

At 75%, Annoyed changes for 66 originals. The other 78 round to the same integer. The other three fields each change for 144 originals. The 141 identities whose choice lists were untouched are among the affected originals at every blend below 100%.

### Eight original profiles at 50%

| Original | Limited war | Domination | No-war at Annoyed | No-war at Cautious |
|---|---:|---:|---:|---:|
| Aqasha | 90 → 88 | 33 → 35 | 9 → 8 | 50 → 48 |
| Nerath | 110 → 108 | 33 → 35 | 9 → 8 | 50 → 48 |
| Rusa Imperio | 100 → 98 | 35 → 38 | 34 → 33 | 45 → 43 |
| Celestia | 140 → 138 | 10 → 13 | 24 → 23 | 80 → 78 |
| Luna | 120 → 118 | 15 → 18 | 14 → 13 | 65 → 63 |
| Pimedasus | 80 → 78 | 18 → 20 | 14 → 13 | 45 → 43 |
| Sweet Dreams | 80 → 78 | 20 → 23 | 34 → 33 | 70 → 68 |
| King Sombra | 155 → 153 | 43 → 45 | 9 → 8 | 50 → 48 |

For an otherwise identical solo Luna, a positive limited plan's drive before treaty and other adjustments rises by about `120/118 − 1 = 1.69%`. The relative limited-war weight also depends on total war. Dogpile Rand feeds confidence in allies. No-war values feed a nonlinear Affection penalty after team and victory-stage adjustments. None of these numbers directly predicts declarations. [Planning](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/UWAIAgent.cpp#L1384-L1396) · [Drive](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/UWAIAgent.cpp#L1515-L1552) · [Allies](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/UWAIAgent.cpp#L2928-L2956) · [Affection](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/WarUtilityAspect.cpp#L3443-L3481)

For example, suppose Luna reaches the early Domination inclination check with all relevant victories available, no redistributed weight, Aggressive AI off and a strategy roll of 83. Her old total is 98. Her new total is 101, crossing the threshold of 100. Victory validity, redistribution and the higher stages still matter. [Inclination](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/CvPlayerAI.cpp#L24766-L24787) · [Victory weights](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/CvPlayerAI.cpp#L24937-L25038)

## Which roster should vote?

| Policy | Who determines the median | Consequence |
|---|---|---|
| Registered | One observation per eligible Type, including unlisted templates | A new copy has the same influence as a unique strategy. Selection weights have no effect. |
| Leader | One vote per identity, divided equally among distinct eligible choices | Caps every leader's total at one. Rare strategies have the same share as common ones. |
| Probability | One vote per identity, divided by `iWeight / sum(iWeight)` within the identity | Honors intended frequency and caps total influence. Retuning a genuine choice can still change other leaders. |
| Fixed | The stored centers of the reviewed baseline | Existing raw inputs stay stable through roster expansion. A deliberate balance release is needed to update the centers. |
| Pooled | Sum raw eligible link weights globally | A diagnostic for scale sensitivity. Two equivalent sets of selection odds can produce very different centers. |

Shared Types accumulate each owner's share. Repeated links to one Type sum for weighted selection and count once for uniform choice. Defaults and every Type referenced by `LEADER_BARBARIAN` are excluded globally. For mixed lists the estimates condition on the remaining eligible choices. Identities with no remaining choice are omitted. Probability assumes an equal prior over eligible leaders and an ordinary independent first draw. [The game](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/CvPlayer.cpp#L639-L757) can prefer untaken Types, use cross-leader Random Personalities pools or fall back to the first Type. The tool rejects multi-choice ordinary pools over the synchronized RNG limit of 65,535. It does not simulate a specific lobby.

The following counts are **native stock medians that moved**, before rounding a particular leader's result. They are the same at every tested blend on these XML pairs.

| Experiment | Registered | Leader | Probability | Fixed | Pooled |
|---|---:|---:|---:|---:|---:|
| Six copies | 4 | 0 | 0 | 0 | 4 |
| One unlisted template inheriting Aqasha | 1 | 0 | 0 | 0 | 0 |
| Three new strategies, equal weights | 1 | 0 | 0 | 0 | 1 |
| Same strategies, unequal weights | 1 | 0 | 1 | 0 | 11 |
| Same strategies, reversed weights | 1 | 0 | 1 | 0 | 14 |
| Same strategies, rescaled Aqasha weights | 1 | 0 | 1 | 0 | 49 |
| Six peace-oriented variants | 2 | 1 | 1 | 0 | 2 |
| Fifteen peace-oriented variants | 11 | 1 | 1 | 0 | 11 |
| Rusa template and selectable child | 3 | 0 | 0 | 0 | 1 |

### Isolating selection from balance

Annoyed is especially sensitive because exactly 72 profiles lie on each side of 17.5. The three new strategies give Aqasha, Nerath and Rusa Annoyed values of 30, 0 and 0, compared with 0, 0 and 50 for their originals. With original-to-new weights of 1 to 9, 1 to 1 and 9 to 1, respectively, the current loop gives 15. Equal shares give 17.5. Probability gives 20. Fixed gives 17.5. Reversing the weights moves the probability median to 15. Merely multiplying both Aqasha weights by ten preserves those odds and the normalized results. Pooled raw weights instead move 49 stock medians relative to baseline, up from 11.

A fixed center preserves substantial strategic differences. These are effective values at 50% under the fixed policy, with the new strategy listed second.

| Identity and illustrative choice | Max war | Limited war | Make peace | Domination | Vengefulness |
|---|---:|---:|---:|---:|---:|
| Aqasha and culture-focused child | 138 / 250 | 90 / 140 | 60 / 25 | 33 / 10 | 6 / 0 |
| Nerath and total-war child | 138 / 125 | 110 / 135 | 50 / 65 | 33 / 35 | 6 / 7 |
| Rusa and border-war child | 188 / 238 | 100 / 85 | 40 / 35 | 35 / 23 | 9 / 4 |

## Peace, victories and the newer controls

The six exact copies leave the stock medians for total war (200), dogpile (80), make peace (40), base peace (5), peace random range (3) and love of peace (0) unchanged. The five victory centers in Culture, Space, Conquest, Domination and Diplomacy order start at 35, 25, 15, 15 and 30. Only Domination moves in that test.

The [compatibility toolkit](../uwai-variant-field-inventory.md) validates all 24 additional controls across 49 spellings. The variant DLL currently contains the stock inputs. The additional fields here project the separate [controls branch](https://github.com/SuperXANA/AdvCiv/commit/0a746c3112cec63380638aa88995e83aa48ebed8) into split authoring data. The tool evaluates the five decisions below, the three confidence inputs, the military loss percentage and five wonder columns. Other optional controls remain validated authoring data.

| Decision | Blended fallback inputs and original medians | Six copies | Fifteen peace variants |
|---|---|---|---|
| Prewar tribute | Demand threshold 2, Cautious | Stable | Stable |
| Vengefulness | Refuse-to-talk 8 less base peace 5, floored at zero | Stable | Base peace reaches 6 |
| Ally loss | Pact refusal 3, Pleased, and respect 0 | Stable | Stable |
| Angered partner | Technology contact divisor 5 | Stable | Stable |
| Pride | Make-peace Rand 40, including the raw team input | Stable | Make-peace reaches 30 |

Six peace-oriented choices raise base peace to 5.5. The counts of changed original vengefulness values are 144, 36, 0, 0 and 0 in ascending blend order. An unchanged value at 50% can hide a shifted median. Fifteen such choices move base peace to 6, peace random range to 4, Diplomacy to 35 and distant power ratio to 60. The other two confidence bases remain 100. At 50% this changes 54 vengefulness values and all 144 individual pride inputs.

| Original at 50%, fifteen peace variants | Base peace | Vengefulness | Make peace | Nominal pride | Naval cap base |
|---|---:|---:|---:|---:|---:|
| Aqasha | 3 | 6 | 60 → 55 | 45.55% → 41.00% | 65 → 70 |
| Nerath | 3 | 6 | 50 → 45 | 36.45% → 31.91% | 65 → 70 |
| Rusa | 2 → 3 | 9 → 8 | 40 → 35 | 27.36% → 22.82% | 70 → 75 |
| Celestia | 7 → 8 | 0 | 25 → 20 | 13.73% → 9.18% | 45 → 50 |
| Luna | 6 → 7 | 3 → 2 | 35 → 30 | 22.82% → 18.27% | 45 → 50 |
| Pimedasus | 2 → 3 | 7 → 6 | 40 → 35 | 27.36% → 22.82% | 60 → 65 |
| Sweet Dreams | 4 → 5 | 3 → 2 | 35 → 30 | 22.82% → 18.27% | 65 → 70 |

Pride percentages above are nominal. The output also reports the actual 1/2048 utility ticks and the per-member team representation. Rusa's underlying stock vengefulness is 14 at 100% because her operands are 13 and −1. Replacing inheritance with the maximum authored direct value of 12 would weaken her. Keep omission meaningful.

In the override-chain experiment, an unlisted Rusa parent passes direct pride and ally-loss zeroes to a child. At 50% with the frozen reference, its raw make-peace value becomes 70 yet team pride remains `direct 0`. The child's blended refusal of 10 minus the inherited draft restraint of 2 gives 8. It adds a help contact while inheriting a technology divisor of 1, which blends to 3 and yields 150% partner cost. The literal limited confidence remains 115. The special wonder opportunity input of 40 blends to 30. [Decision formulas and team pooling](../uwai-variant-authoring.md#resolve-the-five-decisions) · [Wonder rule](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/UWAI.cpp#L115-L169)

## Recommended DLL boundaries

1. At XML load, resolve defaults, earlier parents, keyed entries, raw draft slots and explicit overrides once. Keep immutable source values keyed by `LeaderPersonalityTypes`. Keep ordered selection links and favorite civic and religion on the identity.
2. Split reference construction from adjustment. Put the 261 stock centers in a reviewed table with an explicit version, layout and XML hashes. Store twice each median, keyed by XML field and array token. Pin the values themselves. A list of original Types recalculated against edited parents would still drift. Include the optional wonder centers when integrating those controls.
3. Build effective values for **all** eligible profiles, including newly selectable children. Follow the same rounding rule with a signed `__int64` numerator and denominator 200 in C++03. Preserve the 100% bypass, 0% favorite behavior and missing-list getters. Rebuild from raw data on reload. Keep the legacy population available for comparisons or existing rulesets.
4. Read the selected personality at every AI consumer, including each living team member. Resolve omitted controls after blending their stock operands. Preserve literal overrides, dormant paired drafts and the raw-versus-direct team distinction. Wonder overrides need their separate fill-and-blend pass. Keep the selection RNG and order independent from the adjustment pass.
5. Record the policy, reference version and hash with the ruleset and save metadata. Check peers use the same values. Report missing or incompatible reference data explicitly. Compare the old and new tables before a deliberate rebalance. For a live alternative, use one unit of mass per identity, apportioned by ordinary selection probability, with deterministic arithmetic.
6. For weighted medians, combine mass at equal values and take the first cumulative crossing of half. Average the adjacent support values at exact half. [The existing weighted helper](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/ArithmeticUtils.h#L95-L147) compares row midpoints. Splitting one vote at 10 into two half-votes can change its result against one vote at 0. The offline calculation uses exact rational shares and keeps the median at 5. Generating reference tables offline avoids introducing rational arithmetic into the MSVC 7.1 DLL.

## Run the tool

Use desktop Python 3.7 or newer, standard library only. From the root of the download, the two input files are under `inputs`. In a Git checkout, export the pinned blobs with the first block. Use raw Git bytes to avoid line-ending conversion.

```sh
mkdir inputs
repo=/path/to/MLPCiv
pin=3127e5caf0231a839956b6d6efe51d76aada77d6
dir=Assets/XML/Civilizations
git -C "$repo" show "$pin:$dir/CIV4LeaderHeadInfos.xml" > inputs/leaders.xml
git -C "$repo" show "$pin:$dir/CIV4LeaderPersonalityInfos.xml" > inputs/personalities.xml
```

```sh
python3 Tools/UWAIRosterImpact.py inputs/leaders.xml inputs/personalities.xml --mlpciv-examples --out replay
python3 tests/uwai-roster-impact/check.py inputs/leaders.xml inputs/personalities.xml
python3 tests/uwai-variant-compat/check.py
```

To evaluate your own additions, prepare two complete working XML files for the candidate. The identity file can be reused if only an unlisted template was added. Keep the staged assets outside the active game directory. The command compares by stable profile Type and only writes to a new output directory.

```sh
python3 Tools/UWAIRosterImpact.py inputs/leaders.xml inputs/personalities.xml --after candidate/leaders.xml candidate/personalities.xml --reference docs/reviews/uwai-roster/reference.json --out comparison
```

Without `--reference`, the tool freezes the before pair for that run. Reuse the approved snapshot across releases to keep the same baseline. The program returns 0 for a completed analysis and 2 for request or data errors. The original validation, transfer, comparison and splitter commands are unchanged.

| Output | What to inspect |
|---|---|
| `explorer.html` | Open locally with JavaScript enabled. Choose any profile, field, scenario and blend. All data is embedded. |
| `summary.csv` | All 225 experiment combinations. Stock counts cover only the 261 native columns. Decision counts include differences in ticks and team pride mode. Counts compare common Types only. |
| `medians.csv` and `median-changes.csv` | All 261 stock and five projected wonder medians by blend, plus unique nonzero before/after pairs across blends. |
| `changes.csv` | Per-profile differences, including derived values. The same-input flag compares modeled raw data, missing arrays and modeled overrides. |
| `sensitivity.csv` and `reference.json` | One-sided movement thresholds and the versioned double-median table. |
| `membership.json` | Input hashes in leader then profile order, exclusions, ordered links, parent Types, local controls, overrides and exact vote shares. |
| `values.json` | Full effective results, including new profiles and unchanged cells. Index `vectors` using `runs[scenario][blend][policy].after[profile]` or its `before` counterpart. Columns follow `fields`. No independent median is assigned to derived decisions. |

The layout is pinned to [AdvCiv eb294d1](https://github.com/SuperXANA/AdvCiv/commit/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a) with 79 scalars and 182 positions across eight arrays. Supply a resolved XML pair. Other enum layouts, modular loading, extrapolated blends, game-state decisions and runtime save behavior are outside this offline test. Native missing arrays share a scratch buffer. The registered simulation starts with a fresh buffer at each blend. Alternative policies use independent zero observations for absent slots and preserve the actual getter, including −1 for absent memory decay. Only 13 eligible profiles lack an improvement list in the pinned data, with no earlier missing lists. No cross-array distortion occurs here.

The data, tests and tool are independent of the game runtime. No XML schema, DLL, workflow or original toolkit changes are needed to run them.
