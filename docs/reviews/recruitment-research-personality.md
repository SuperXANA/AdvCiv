<!-- XANA: 12-09-2026 Optional drafting and research preferences (ChatGPT) -->
# Routine conscription and the value of tradable research

`iNonEmergencyDraftBaseProb` lets a leader choose how readily cities should spend population on an ordinary draft. `iTechGroundbreakerCheckOneIn` lets a leader choose how often to consider future exchange opportunities when scoring research. A leader can build a large standing army while discouraging routine drafts, or seek discoveries other civilizations want while restricting access to them.

## Authoring XML

Insert the optional elements immediately after the existing `iBuildUnitProb` in `LeaderHeadInfo`. Either control may be supplied on its own. For example, this fragment reserves drafting for defensive or forced cases and uses a research denominator of ten.

```xml
<iNonEmergencyDraftBaseProb>0</iNonEmergencyDraftBaseProb>
<iTechGroundbreakerCheckOneIn>10</iTechGroundbreakerCheckOneIn>
```

To disable only the Groundbreaker calculation and retain the leader's inherited drafting policy, supply just this element.

```xml
<iTechGroundbreakerCheckOneIn>0</iTechGroundbreakerCheckOneIn>
```

| Control | Valid XML integers | Earlier spellings in priority order | Fallback with no explicit value anywhere |
|---|---:|---|---|
| `iNonEmergencyDraftBaseProb` | 0–100 | `iDraftUnitProb` | Current `iBuildUnitProb`, including city adjustments to a legacy zero |
| `iTechGroundbreakerCheckOneIn` | 0–1,000 | `iTechTradingPartnerSearchWeight`, `iTechGroundbreakerCheckModulus`, `iTechTradePossibilityMod` | Current `CONTACT_TRADE_TECH` contact divisor and the legacy strategy-random check |

The schema orders the draft group before the research group. Within each group, place the current name first, then any older spellings in the order shown. The loader takes the first valid local value. Debug builds assert on an out-of-range entry. It skips out-of-range entries, including on aliases. If all local entries are missing or invalid, it keeps a value copied from `LEADER_DEFAULTS`, including zero. Only a leader with no explicit or inherited override uses the live legacy value. The 1,000 limit applies to the XML research override and its aliases. A legacy contact divisor above 1,000 keeps its original meaning. Explicit overrides stay literal when UWAI adjusts legacy personality values.

## Conscription

On an AI city turn, `AI_doDraft` first requires a nonbarbarian city that can legally conscript. A valid unit, remaining quota, culture, population, order and the city's once-per-turn limit all matter. The force branch proceeds after legality. During the normal turn, military expenditure, expected population loss, war focus or excess population, projected unhappiness, and conscript value or land war can also decide the issue. Danger waives some of these restrictions. A turtle defense with no draft anger or with poor worked plots, or an endangered city facing superior local enemy strength, can pass the remaining decision without a roll.

Only a city still waiting reaches `AI_buildUnitProb(true)`. Explicit zero vetoes this routine roll before experience bonuses or the small-empire floor. A positive base receives half the city's experience weight and the applicable speed, economic, era, relative-power and city-count adjustments. Success still requires acceptable anger and a good-value conscript or excess population. The city finally rechecks legality, spends population, adds anger and creates the unit. The production AI continues to use the training setting. Taking the greater of the two bases would defeat a low routine-draft preference. An actual draft-versus-train choice for a single military need would require comparing both options at that decision, because a city can draft and then continue training in the same turn.

## Research and diplomacy

`AI_chooseResearch` can follow a teammate or a Python choice. Its native fallback, and the native free-tech fallback, reach `AI_bestTech` and `AI_techValue`. Groundbreaker applies only with tech trading allowed, a nonbarbarian evaluator, an immediate candidate, and no specific player supplying the tech. Before the team's unlock, only a tech that grants trading qualifies. Afterward, all otherwise eligible immediate candidates qualify. The separate valuation of unlocking tech trading still operates with this override set to zero.

For an explicit positive setting, the deterministic check uses the full game turn and shares its result across eligible candidates for that player and turn. Omitting the override throughout the defaults chain preserves the legacy strategy-seed calculation, whose turn-plus-era shift repeats across 24 phases. Once the team can trade techs, a divisor greater than one scales to `floor(3 × divisor / 5)`. Zero skips the calculation and one always admits it. Taking the lesser of the research and contact divisors would prevent a leader from choosing a rarer evaluation independently of diplomatic contact.

| Explicit XML setting | Before the team's unlock | After the team's unlock |
|---:|---:|---:|
| 1 | 1 in 1 | 1 in 1 |
| 2 | 1 in 2 | 1 in 1 |
| 10 | 1 in 10 | 1 in 6 |
| 250 | 1 in 250 | 1 in 150 |
| 500 | 1 in 500 | 1 in 300 |
| 1,000 | 1 in 1,000 | 1 in 600 |

These are nominal denominators. Civ4 maps a 16-bit roll to the chosen range. At 1,000, 66 of the 65,536 possible roll values pass (about 0.101%). Each player gets the same result when rescoring candidates on the same turn, including after a reload. A game can have many turns without an eligible research decision. Passing the check can add nothing when there are no prospective partners. The evaluation counts already-known or visibly researched candidates as competition, and weights peaceful, mutually willing partners by relative tech score. Brokering rules, the known-tech threshold and competition affect the bonus, up to a 100% increase.

Actual proposals use the contact timer, `CONTACT_TRADE_TECH` contact roll and delay. An existing tech must be legally tradable. The team's refusal attitude, past tech deals, monopoly policy and item-specific strategic restrictions also matter before prices, counteroffers and acceptance are considered. A changed research rank can indirectly affect prices through `AI_getTechRank`, and new discoveries can change which items are available. Use the diplomatic settings to express eagerness to approach or share. A distinct technology-only price concession would belong in deal valuation.

| Illustrative leader | Personality design to try |
|---|---|
| Adagio Dazzle | Favor routine conscription while leaving production available for other projects. |
| King Sombra | Favor both recruitment channels to maintain a standing army and add conscripts under pressure. |
| Chromia | Consider research valuable to prospective partners while selectively sharing the resulting knowledge. |
| Twilight Sparkle | Pair attention to prospective research partners with frequent approaches and a willingness to share with suitable partners. |

The feature uses ordinary leader records independently of the personality variant system. The Wonder controls retain their separate defaults, blending and historical spellings. [Wonder personality controls](wonder-personality-vectors.md)
<!-- XANA: 12-09-2026 Optional drafting and research preferences (ChatGPT) -->
