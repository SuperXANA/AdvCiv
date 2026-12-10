<!-- XANA: 12-09-2026 Military loss, piracy and deterrence controls (ChatGPT) -->
# Military losses, covert raids and nuclear deterrence

These three optional `LeaderHeadInfo` settings control different decisions. A leader can place a high value on the units she expects to lose, permit privateers to attack friends, or pursue a nuclear stockpile. Each preference can be authored independently of her ordinary recruitment and diplomacy settings.

| Preferred XML name | Accepted values | Meaning when omitted throughout the defaults chain |
| --- | --- | --- |
| `iUWAIMilitaryLossProductionPercent` | 0–200 percent of the base production cost attributed to projected casualties | 100, the original UWAI valuation |
| `PiracyRaidMaxTargetAttitude` | `NONE`, `ATTITUDE_FURIOUS`, `ATTITUDE_ANNOYED`, `ATTITUDE_CAUTIOUS`, `ATTITUDE_PLEASED`, `ATTITUDE_FRIENDLY` | The leader’s effective `DeclareWarThemRefuseAttitudeThreshold`, the attitude toward the proposed victim when asked to join a war |
| `iNuclearDeterrenceStrategyWeight` | 0–43 points toward adopting the nuclear strategy | The leader’s effective `iBuildUnitProb`, as in AdvCiv 1.14 |

## Projected military losses

`Effort::preEvaluate()` estimates each military branch’s losses in units and converts them to production using the branch’s typical unit cost. The value of losing those units depends on their expected future usefulness. The new percentage scales that casualty term for an AI leader. A human evaluated by UWAI uses 100. A larger AI value gives a war with heavier projected casualties a larger cost, all else equal. The final war decision also includes the other utility aspects, rounding and the Effort cap.

Suppose a limited land war would destroy units representing 80 production, the future-use factor is 0.5, and 60 production goes toward the military build-up. The figures below are production before gold conversion.

| Loss percentage | Cost of forecast casualties | Cost of build-up | Combined production cost |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 30 | 30 |
| 50 | 20 | 30 | 50 |
| 100 | 40 | 30 | 70 |
| 200 | 80 | 30 | 110 |

Zero removes this one charge. Supply expenses, war disruption and the separate surcharge for fired nukes can still matter. Above 100, Effort converts the extra casualty cost separately so that doubling casualties can respect the fixed-point range and the aspect’s 200-utility cap. The original `iBuildUnitProb` contribution to the expected usefulness of surviving forces still applies. Changing that common factor would also change the valuation of newly built units, even in a war with no projected casualties.

The peaceful-building estimate measures the productive work the empire could have done at home. The earlier implementation put the new setting into `(100 - weight) / 75` in `UWAICache::goldPerProdBuildings()`. At 100 it removed the building contribution, and other uses of production could mask the difference in the final gold estimate. That expression now uses the effective `iBuildUnitProb` again. Available wonders still have their own `iUWAIWonderOpportunityCostWeight`.

## Covert raids and declared wars

The raid threshold is the **highest attitude toward the target** at which the leader permits ordinary peacetime attacks and pillaging by always-hostile units such as privateers. The comparison is inclusive. `ATTITUDE_FURIOUS` has enum value zero and permits Furious targets. The XML uses the attitude’s name. An explicit `NONE` rules out every ordinary peacetime target, including a Furious one.

In MLPCiv’s `88b5f587` roster, Adagio’s target-side war threshold is Cautious and Rusa’s is Friendly. Left to those fallbacks, Rusa would accept a broader set of peacetime raid targets than the Sirens. These **proposed** overrides express the opposite preferences for covert action while keeping both existing war thresholds. [MLPCiv leader records](https://github.com/SuperXANA/MLPCiv/blob/88b5f5873016bded54011abb09ee8744b043d99e/Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml)

| MLPCiv leader | Existing `DeclareWarThemRefuseAttitudeThreshold` | Proposed `PiracyRaidMaxTargetAttitude` | Result against a Pleased independent rival at peace |
| --- | --- | --- | --- |
| Adagio and the Sirens | `ATTITUDE_CAUTIOUS` | `ATTITUDE_PLEASED` | The rival qualifies. The Sirens can keep dealings cordial while their raiders look for profitable targets. A Friendly rival is above the ceiling. |
| Rusa Imperio | `ATTITUDE_FRIENDLY` | `NONE` | The rival is excluded. Rusa may accept an open war against that same rival while declining covert attacks that would compromise what she can learn from her opponent. |

The helper rejects a missing target and the leader’s own team, admits barbarian participants and existing enemies, then rejects peacetime raids between a master and its direct vassal before consulting attitude. A qualifying target still needs a valid attack or pillage opportunity. Blockade income uses its own logic.

## Adopting a nuclear strategy

`iNuclearDeterrenceStrategyWeight` supplies points to the “Our Words Are Backed With Nuclear Weapons” strategy check. The capital must be able to train at least one nuclear unit type. An existing stockpile is unnecessary. The AI adds a residue from 0 through 14, derived from its stored strategy seed and current era. A total of at least 43 qualifies under ordinary settings, or 37 under Aggressive AI. The strategy is cleared if the team cannot wage war.

| Weight | Qualifying residues out of 15, ordinary | Qualifying residues out of 15, Aggressive AI |
| ---: | ---: | ---: |
| 0 | 0 | 0 |
| 23 | 0 | 1 |
| 29 | 1 | 7 |
| 30 | 2 | 8 |
| 37 | 9 | 15 |
| 43 | 15 | 15 |

At weight 30 the ordinary check admits residues 13–14 and Aggressive AI admits 7–14. Rechecking in the same era with the same seed gives the same residue. The table counts eligible arithmetic outcomes. Measuring adoption in play would also require observing trainability, game options, era and the player’s seed.

An active posture passes one gate in the city AI’s stockpile decision. City finances, the current arsenal, production eligibility and other conditions still govern the order. The posture also counts against a nuclear-ban resolution and increases UWAI’s estimate of the leader’s own weapons fired in a simulated war. Zero prevents adopting this posture while leaving ordinary nuclear production and combat decisions available.

## Related war, peace and production preferences

The following optional integers carry forward the later author branch. Existing records inherit from `LEADER_DEFAULTS` where it supplies a value. The fallback column applies when the setting is absent throughout that chain. A local zero overrides an inherited value.

| XML element | Fallback | Effect of an explicit setting |
| --- | --- | --- |
| `iAtWarAttitudeChange` | Global `AT_WAR_ATTITUDE_CHANGE` (stock −3) | Signed starting attitude while at war. The existing duration, war-success and partial-attitude adjustments still apply. |
| `iAtPeaceAttitudeChange` | 0 | Signed offset to the time-at-peace component. A zero peace divisor still disables that component. The leader’s existing peace change limit caps the combined amount. |
| `iNuclearProductionTacticalWeight` | Effective `iConquestVictoryWeight` | Scales the **positive history term** in `AI_nukeWeight` by `(90 + value) / 100`. With 100 history points and an explicit 0, 10 or 60, the term contributes 90, 100 or 150 points respectively. Before there is positive history, this setting has no effect. |
| `iAreaWanderingDefenderPowerRatio` | Effective `iMaxWarNearbyPowerRatio` | In a massing area, the estimated floating-defender need is multiplied by two thirds when enemy power percent is **strictly below** `10 + value`. At 90, enemy power of 99 qualifies and 100 misses. |
| `iUWAITotalWarBaseConfidencePercent` | Effective `iMaxWarNearbyPowerRatio` | Supplies the total-war base in UWAI's personal confidence estimate. |
| `iUWAILimitedWarBaseConfidencePercent` | Effective `iLimitedWarPowerRatio` | Supplies the limited-war base in the same estimate. |
| `iUWAINavalAttackConfidenceCapBasePercent` | Effective `iMaxWarDistantPowerRatio` | On a naval plan, caps personal confidence at `(value + 35) / 100` for **either** war type. |

The earlier XML spellings `iUWAITotalWarClosebyPersonalConfidence`, `iUWAILimitedWarPersonalConfidence` and `iUWAITotalWarDistantPersonalConfidence` remain aliases for the total base, limited base and naval cap base, respectively. A valid local authored name wins over its alias. Either local spelling overrides a value inherited from `LEADER_DEFAULTS`, including an explicit zero.

The signed attitude offsets accept −100 through 100. The five production and power inputs accept 0 through 1,000. The UWAI land result is the selected total or limited base divided by 100. The naval result is the smaller of `base + 3` and `naval cap base + 35`, divided by 100. For example, a total base of 120, limited base of 80 and naval cap base of 50 yield land estimates of 1.20 and 0.80, and naval estimates of 0.85 and 0.83. For human players UWAI estimates confidence from difficulty instead. These preferences tune AI estimates once a candidate war is under evaluation. The original war-plan probability controls keep their own roles.

## XML placement, aliases and inheritance

Insert the two integers after the draft and Groundbreaker fields and before `iBaseAttackOddsChange`. Put the raid ceiling after `DeclareWarThemRefuseAttitudeThreshold` and before `StopTradingRefuseAttitudeThreshold`. These fragments express above-baseline loss sensitivity, a deterrence score of 30 and the Sirens’ raid policy at the two respective positions.

```xml
<iUWAIMilitaryLossProductionPercent>150</iUWAIMilitaryLossProductionPercent>
<iNuclearDeterrenceStrategyWeight>30</iNuclearDeterrenceStrategyWeight>
```

```xml
<PiracyRaidMaxTargetAttitude>ATTITUDE_PLEASED</PiracyRaidMaxTargetAttitude>
```

| Earlier DLL spelling | How to migrate authored values |
| --- | --- |
| `iUWAIMilitaryOpportunityCostWeight` | The alias accepts 0–200 in **casualty-production percent**. Review old numbers by intent. The earlier building formula had a neutral factor at 25. Use 100 for ordinary casualty valuation, 25 for one quarter, or omit for the legacy valuation if defaults leave it unset. |
| `PiracyRaidThemAttitudeThreshold`, then `PiracyRaidTargetAttitudeThreshold` | Accepts the same named attitudes and `NONE` as the current spelling. An absent value now follows the target-side war threshold. |
| `iOurWordsAreBackedWithNuclearWeaponsStrategyProb` | Accepts 0–100 for compatibility. Values 44–100 map to 43, since 43 already passes both thresholds for every residue. Use 0–43 for the current spelling. |

Each preferred spelling precedes its aliases in the schema. The first valid local spelling wins. An out-of-range integer or unrecognized raid token produces a diagnostic in an assertion-enabled build. If no local spelling supplies a valid value, the leader keeps any override copied from `LEADER_DEFAULTS`, including zero or `NONE`. For example, if defaults specify a deterrence weight of 30, a leader omitting it inherits 30 and a leader with an explicit zero disables the posture. With no valid value in the defaults chain the fallback in the first table applies.

The three explicit or inherited overrides stay literal when `UWAI_PERSONALITY_PERCENT` blends the existing personality fields, even at 0. Omitted raid and deterrence settings continue to follow their effective, blended legacy values. The neutral military multiplier combines with the original blended inputs to Effort and to peaceful production. Existing records that omit the settings throughout the defaults chain therefore retain their previous AdvCiv behavior for these decisions, including at nondefault blend percentages.

Run the focused offline checks from the repository root. Adding `--roster /path/to/CIV4LeaderHeadInfos.xml` checks another legacy roster alongside the 54 bundled records.

```sh
python3 tests/war-personality/check.py --cpp-fixture
```

On December 9 the host C++03 fixture passed with 54 AdvCiv XML records and 146 MLPCiv records, including each roster’s defaults template. It exercised all 201 loss percentages, every deterrence score and roll residue under both AI options, and UWAI personality blends at 0, 50 and 100 percent. The fixture uses extracted DLL decision code with stand-ins for the game registry, XML input and fixed-point arithmetic. Native MSVC 7.1 verification applies to the parent commit. [Parent build, run 48266211869](https://github.com/SuperXANA/AdvCiv/actions/runs/48266211869)

The other controls are documented in [Wonder personality controls](wonder-personality-vectors.md) and [Routine conscription and the value of tradable research](recruitment-research-personality.md).
<!-- XANA: 12-09-2026 Military loss, piracy and deterrence controls (ChatGPT) -->
