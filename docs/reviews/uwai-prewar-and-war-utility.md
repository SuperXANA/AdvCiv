<!-- XANA: 12-10-2026 UWAI personality review (ChatGPT) -->
# Authoring UWAI prewar diplomacy and war utility

The seven draft elements describe five independently observable decisions. Both vengefulness inputs produce one number used by Loathing. Both protective inputs produce one multiplier used by Assistance. Author one value for each outcome. The three other controls choose a diplomatic contact, price damage to third-party relations, and set wartime pride. The examples below are illustrative leader XML fragments. They do not assign values to the roster.

| Preferred `LeaderHeadInfo` element | Authoring range | What increasing the value does | Fallback when omitted from both leader and defaults |
| --- | --- | --- | --- |
| `UWAIPreWarTributeMaxAttitude` | `NONE`, `ATTITUDE_FURIOUS`, `ATTITUDE_ANNOYED`, `ATTITUDE_CAUTIOUS`, `ATTITUDE_PLEASED`, `ATTITUDE_FRIENDLY` | Extends the range of attitudes at which a selected AI tries tribute after a failed war-preparation roll against a human. The ceiling is inclusive. | Effective `DemandTributeAttitudeThreshold` |
| `iUWAINemesisVengefulness` | 0–12 points | Gives more weight to a hated rival’s predicted losses or gains, and to other civilizations joining against that rival. Zero removes Loathing. | `max(0, iRefuseToTalkWarThreshold − iBasePeaceWeight)` |
| `iUWAIAllyLossConcernPercent` | 0–200% | Increases the Assistance cost of projected losses to an eligible partner. At 100 each utility point of assessed harm costs one point. | `0.9 + [2 × (4 − defensive pact refusal attitude) − iWarmongerRespect²] / 10` as a multiplier |
| `iUWAIAngeredPartnerCostPercent` | 0–200% | Increases the personality component of the cost of alienating an AI third party by declaring war on someone it cares about. At 100 the component is neutral. | The existing bands of `ContactRand` for `CONTACT_TRADE_TECH` |
| `iUWAIWarPridePercent` | 0–100% | Raises self-assertion against incoming demands, reduces the cost of enduring a certain hopeless stalemate, and lowers the team's threshold for seeking peace. | `clamp(iMakePeaceRand / 110 − 0.09, 0, 1)` using fractional division |

## Prewar tribute and requests for help

`UWAI::Team::scheme()` considers positive-utility targets for limited or total war preparation. Only a failed drive roll against a human team with utility **1 through 23** opens this opportunity. A living AI team member uses its own personality when contacting the chosen human. `canContact` and foreground UWAI must permit the attempt. A successful preparations roll starts the plan and exits this loop. Wartime peace offers and reparations have separate callers. [Authored caller and contact implementation](https://github.com/SuperXANA/AdvCiv/blob/df28192ebe5630c0d6bfaecd5210ca074cf89df1/CvGameCoreDLL/UWAIAgent.cpp#L1414-L1598)

At or below the ceiling `amendTensions()` attempts `CONTACT_DEMAND_TRIBUTE`, with one roll per demand type until success. Above it the AI attempts `CONTACT_ASK_FOR_HELP` once. For example, at a common Cautious attitude, with war utility 15 and the preparations roll already failed:

| Leader | Example XML setting | First attempted contact | Character interpretation |
| --- | --- | --- | --- |
| King Sombra | `<UWAIPreWarTributeMaxAttitude>ATTITUDE_PLEASED</UWAIPreWarTributeMaxAttitude>` | Tribute, also available exactly at Pleased | He uses the chance to extract a concession. |
| Adagio Dazzle or Sonata Dusk of the Sirens | `<UWAIPreWarTributeMaxAttitude>NONE</UWAIPreWarTributeMaxAttitude>` | Help, at every ordinary attitude | Appearing friendly when war looms serves their purpose. They can still demand tribute through ordinary peacetime diplomacy. |

`AI_contactRoll` applies the game-speed-adjusted contact divisor and era-dependent multiplier. Zero `ContactRand` prevents that contact. For example, with both effective divisors 20 and era factor 2, the tribute roll per type is approximately `(8.5 − 2) / (2 × 20) = 16.25%`. The help roll is approximately `(5.5 − 2) / (1.25 × 20) = 14%`. Neither is the probability of receiving a message. A tribute attempt needs an expired tribute timer, at most one remaining forced-peace turn, and a suitable item meeting the valuation rules. The helper's inner attitude check now receives the UWAI ceiling on this path. Ordinary diplomacy passes its own tribute ceiling. In particular, Sombra can try UWAI tribute at Pleased even if his ordinary ceiling is Cautious.

A help request needs an expired help timer, sufficient human assets (`4 × human assets > 3 × AI team assets`), and a tradable city or technology. A ready sneak attack stops it. More than three remaining forced-peace turns block it unless the human remembers receiving help from this AI. On success each route sets its own contact delay and sends its own offer. Failure of the selected route proceeds to religion or civic pressure according to their contact divisors. It never retries the opposite tribute/help route that turn through this function. [Contact rolls and helpers](../../CvGameCoreDLL/CvPlayerAI.cpp) · [Prewar routing](../../CvGameCoreDLL/UWAIAgent.cpp)

## Vengefulness and protective instinct

`WarEvaluator` registers separate Loathing and Assistance aspects in its scenario evaluations. Each aspect evaluates projected outcomes. The difference between the war and peace evaluations affects the decision. A persistent grudge recorded after a particular casualty, a new pact-signing policy, or a guaranteed intervention would need a separate mechanism. [Evaluator](../../CvGameCoreDLL/WarEvaluator.cpp) · [Loathing and Assistance](../../CvGameCoreDLL/WarUtilityAspect.cpp)

**Vengefulness.** `Player::vengefulness()` has one consumer, `Loathing::evaluate()`. A human evaluator exits immediately. An AI can qualify against a Furious rival or its worst enemy while at peace. A capitulated rival or the evaluator's projected elimination excludes it. Loathing gets the rival's projected loss rating from `lossRating()` (including changes in assets and military power), clamps it to ±1 and multiplies by 100. A zero loss rating skips the whole aspect, including joint declarations. For signed loss rating `L` on that percentage scale, the loss term is `sign(L) × (10/3) × sqrt(vengefulness × abs(L))`. Each qualifying joint declaration adds `10 × sqrt(vengefulness)`. The code divides the sum by a free-civilization factor and team size, then rounds.

| Leader | Example XML | Loss term for `L = +25`, before division | Reading |
| --- | --- | ---: | --- |
| Pimedasus Helendav | `<iUWAINemesisVengefulness>11</iUWAINemesisVengefulness>` | +55.3 | Losing ponies and territory shaped this Twilight's early life. Losses she can now inflict on a hated rival weigh heavily. |
| Princess Luna | `<iUWAINemesisVengefulness>3</iUWAINemesisVengefulness>` | +28.9 | She can value an opportunity to repay past losses without letting it dominate her decisions. |

At `L = −25` the loss terms reverse sign. At `L = +25` and one new ally declaration, Pimedasus gains a further 33.2 before division, Luna 17.3. These scores of 11 and 3 also reproduce the pinned MLPCiv leaders' unblended legacy values, respectively `10 − (−1)` and `10 − 7`. The evaluating AI's attitude toward the rival determines whether the Furious gate opens. At peace its worst enemy can also qualify. The draft attitude token only supplied a number to the subtraction. Its second operand reduced the result, so two independently authored values obscured the same strength. [Pimedasus XML](https://github.com/SuperXANA/MLPCiv/blob/88b5f5873016bded54011abb09ee8744b043d99e/Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml#L22123) · [Luna XML](https://github.com/SuperXANA/MLPCiv/blob/88b5f5873016bded54011abb09ee8744b043d99e/Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml#L24129)

**Protective instinct.** `Player::protectiveInstinct()` feeds only `Assistance::evaluate()`. For an AI evaluator the partner must be at least Pleased, independent of the explicit percentage. The aspect excludes vassal partners, existing AI war plans against the partner, and simulated declarations between the two sides. A positive `assistanceRatio()` measures the partner's projected losses, with special treatment for elimination and capitulation. The evaluation values trade, technology and military support, applies floors for Friendly affection and open borders, then subtracts `round(assessed harm × concern / 100)`. Larger concern can favor intervention when intervening would spare that partner losses. It can also discourage a war that would increase them.

| Leader | Example XML | Scenario utility from 20 points of assessed harm | Reading |
| --- | --- | ---: | --- |
| Sweet Dreams | `<iUWAIAllyLossConcernPercent>170</iUWAIAllyLossConcernPercent>` | −34 | Her maternal concern for her foals translates into a high cost for harm the evaluator can see. The Pleased eligibility gate still applies. |
| Princess Celestia | `<iUWAIAllyLossConcernPercent>130</iUWAIAllyLossConcernPercent>` | −26 | Protecting a partner helps sustain the uneasy peace her defensive pacts support. |
| Sonata Dusk | `<iUWAIAllyLossConcernPercent>35</iUWAIAllyLossConcernPercent>` | −7 | She can readily sign a pact yet give a partner's losses little weight in the decision to intervene. |

At the standard 100% UWAI personality blend, MLPCiv's current defensive-pact thresholds and warmonger-respect settings produce 170%, 130% and **110%** respectively. Sweet Dreams uses Furious/0, Celestia Cautious/0, Sonata Annoyed/2. The example deliberately lowers Sonata. Zero removes only this Assistance term. Other diplomatic, strategic and treaty considerations still contribute. Humans retain their modeled 1.0 multiplier. [Sweet Dreams XML](https://github.com/SuperXANA/MLPCiv/blob/88b5f5873016bded54011abb09ee8744b043d99e/Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml#L33142) · [Celestia XML](https://github.com/SuperXANA/MLPCiv/blob/88b5f5873016bded54011abb09ee8744b043d99e/Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml#L23134) · [Sonata XML](https://github.com/SuperXANA/MLPCiv/blob/88b5f5873016bded54011abb09ee8744b043d99e/Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml#L29800)

## Diplomatic cost of angering a third party

`Player::diploWeight()` has one consumer, `IllWill::evalAngeredPartners()`. The aspect first checks eligibility, including whether an AI third party disapproves of a simulated declaration against another civilization. It estimates the penalty to relations and the value at risk through trade, research, military cooperation, open borders and the prospect of displeasing a stronger partner. The available alternatives also matter. Directly attacking a trading partner contributes through a separate `evalLostPartner()` calculation.

A direct setting of 150 starts at `w = 1.50`. The actual personality multiplier is `1 + (w − 1) × A`, where `A = AI_amortizationMultiplier(25)` ranges from 0.2 to 1 with game progress. With `A = 0.6`, a cost of 20 after the other multipliers becomes 26. A setting of zero gives 8 in the same example and 0 at `A = 1`. An AI Furious with the third party halves the blended multiplier. A qualifying diplomatic-victory surcharge is computed separately. Human evaluators retain their modeled base of zero. This setting changes utility, independently of the rate of proposing actual tech trades. [IllWill](../../CvGameCoreDLL/WarUtilityAspect.cpp) · [Amortization](../../CvGameCoreDLL/CvPlayerAI.cpp)

## Pride for individuals and teams

For an AI with direct XML `<iUWAIWarPridePercent>75</iUWAIWarPridePercent>`, the rating `p` is 0.75. Omission preserves the stock curve. `iMakePeaceRand = 110`, for example, gives approximately 0.91. Humans retain the modeled personal rating zero, and human teams retain a zero `peaceThreshold`. [Player and team methods](../../CvGameCoreDLL/UWAIAgent.cpp) · [Stalemate cost](../../CvGameCoreDLL/WarUtilityAspect.cpp)

| Decision path | Pride contribution | At `p = 0.75` |
| --- | --- | ---: |
| `CvPlayerAI::AI_considerOffer` → `Player::considerDemand` | Adds `45p − 5` to own modeled limited-war utility when deciding whether to yield to an incoming demand. Higher values favor resisting. | +28.75 |
| `IllWill::evaluate` → `evalRevenge` | Adds `(1 − p) × 5.5` to cost in the qualifying hopeless-stalemate case. Higher values make enduring it cheaper. | 1.375 cost |
| `Team::considerPeace` and `Team::reluctanceToPeace` → `Team::peaceThreshold` | Threshold contribution `10 − 40p`. When utility meets or exceeds the threshold the team normally keeps fighting. A lower threshold therefore favors continuing. | −20 |

`reluctanceToPeace` uses `−uEndWar − min(0, peaceThreshold)`. It feeds peace consideration, brokered-peace denial and pricing (`makePeaceTrade`, `makePeaceTradeVal`), human–AI end-war valuation and `isPeaceDealPossible` when deciding willingness to talk. Other guards, war duration, war success, human-target adjustments, rounding and caps can mask a change to pride. The ordinary `CvTeamAI::AI_makePeaceRand()` roll keeps its previous meaning.

Team arithmetic matters because the inherited curve clamps. `Team::prideRating()` iterates the same living member set as `AI_makePeaceRand`. It pools **raw** `iMakePeaceRand` or draft `iUWAIWarPrideWeight` values for members without a direct percent, divides using integer truncation, then converts the pooled average exactly once. It gives each member of that group one share of that rating and each direct member one share of their explicit percentage. A direct percentage inherited from `LEADER_DEFAULTS` counts as direct here. All-direct teams therefore average their percentages. For two raw members with values 0 and 220, the pooled 110 gives about 0.91. Averaging individually clamped results would produce 0.50. Add a third member at 30% and the team gets `(2 × 0.91 + 0.30) / 3 ≈ 0.707`. A custom all-raw team whose truncated mean is negative preserves the legacy sentinel behavior and uses its team leader’s personal rating. In a mixed team a negative raw subgroup mean contributes zero from the clamped curve. A non-leading member’s direct override still has its full share. [Baseline team average](https://github.com/SuperXANA/AdvCiv/blob/2c80dadc6dc2d50ddab79ad29fd87cf1abe42d64/CvGameCoreDLL/CvTeamAI.cpp#L5637-L5645)

## XML placement, inheritance and draft migration

The four preferred integers belong after `iAreaWanderingDefenderPowerRatio` and before `iBaseAttackOddsChange`. If several are present, use the following order. The values in this fragment demonstrate syntax for one profile.

```xml
<iUWAINemesisVengefulness>3</iUWAINemesisVengefulness>
<iUWAIAllyLossConcernPercent>130</iUWAIAllyLossConcernPercent>
<iUWAIAngeredPartnerCostPercent>150</iUWAIAngeredPartnerCostPercent>
<iUWAIWarPridePercent>75</iUWAIWarPridePercent>
```

The attitude belongs later in the same `LeaderHeadInfo`, after `DemandTributeAttitudeThreshold` and before `NoGiveHelpAttitudeThreshold`.

```xml
<UWAIPreWarTributeMaxAttitude>ATTITUDE_PLEASED</UWAIPreWarTributeMaxAttitude>
```

All five tags are optional. A valid local canonical setting wins over the matching local draft setting. A valid local draft can supersede an inherited direct value. If a paired draft supplies just one operand, its partner comes from its inherited draft value if available, otherwise from the matching effective stock field. With no valid local setting for that decision, the loader preserves the copied `LEADER_DEFAULTS` setting. Invalid range or attitude tokens produce debug diagnostics and do not overwrite an inherited value. Explicit `NONE` always selects the request-for-help branch here. Explicit zero is a real numeric override. For example, a leader omitting concern under a 130% default uses 130%, while a leader specifying 0% incurs zero Assistance cost. Use omission for inheritance.

`UWAI_PERSONALITY_PERCENT` blends the stock inputs. Explicit overrides retain their literal values, including overrides copied from `LEADER_DEFAULTS`. When only one draft operand is supplied, an omitted stock operand still follows the blend. The roster comparisons above use the default 100% blend. With no new element in the defaults chain, every decision follows its original effective AdvCiv inputs, even when a custom roster's legacy protection formula yields a negative number. [Schema and element order](../../Assets/XML/Civilizations/CIV4CivilizationsSchema.xml) · [Reader](../../CvGameCoreDLL/CvInfo_Civilization.cpp) · [Personality blending](../../CvGameCoreDLL/UWAI.cpp)

| Accepted December 10 draft spelling | Units, bounds and migration |
| --- | --- |
| `UWAIDemandWarReparationsAttitudeThreshold` | Same six attitude tokens as `UWAIPreWarTributeMaxAttitude`. Copy the token to the new name. |
| `UWAIVengefulNemesisAttitudeThreshold`, `iUWAIBaseVengefulNemesisWeight` | Draft attitude codes are `NONE = −1`, Furious = 0 through Friendly = 4. The second operand accepts −100 to 100. Compute `max(0, first − second)`. Friendly and 1 give vengefulness 3. Draft results above 12 remain available. A partial draft paired with an extreme stock input saturates at 10,485 points so even a 100% projected loss fits the fixed-point calculation. |
| `UWAIProtectiveAllyAttitudeThreshold`, `iUWAIPeaceDefenderRespect` | Same attitude codes. The second operand accepts −100 to 100. Convert to concern percent with `max(0, 90 + 20 × (4 − attitude) − 10 × respect²)`. Annoyed and 2 give 110. Friendly and 4 give zero. Explicit draft profiles floor the multiplier at zero so increasing projected partner losses cannot reward the AI. |
| `iUWAIDiplomacyTradeValuedPartnerWeight` | A nonnegative integer up to `INT_MAX`, in the old tech-trade-contact units. Values **0, 1, 2–3, 4–7, 8–15, 16+** map respectively to **25%, 175%, 150%, 100%, 50%, 25%**. Thus draft 0 and preferred 0 have different meanings. |
| `iUWAIWarPrideWeight` | Raw peace-rand units, 0–1000. Convert an individual rating approximately to `100 × clamp(raw/110 − 0.09, 0, 1)`, then choose a whole percent. Keeping the draft preserves the raw team aggregation and fractional rating. |

The four draft integers follow the four canonical integers in the schema, in the order listed above (restraint, respect, diplomatic weight, pride). The three draft attitudes follow `UWAIPreWarTributeMaxAttitude` in tribute, vengefulness, protective order. `readUWAIPersonality` binds the draft attitude strings to their declared `m_iUWAI…` members and validates them against the attitude table. In `df28192` all three reader destinations lacked `UWAI` in the C++ identifier. The earlier plea correction and the newer total/limited/naval confidence spellings are documented separately. [Authored commit and character intentions](https://github.com/SuperXANA/AdvCiv/commit/df28192ebe5630c0d6bfaecd5210ca074cf89df1) · [Previous personality corrections](military-raid-deterrence-personality.md) · [Plea acceptance](aid-and-ordinary-resources.md)

Run `python3 tests/uwai-personality/check.py` from the repository root to check the schema and exercise the XML reader, routing and utility logic in the offline C++03 fixture. The host fixture uses stand-ins for game state, contacts and arithmetic. A native DLL build separately verifies compiler compatibility. The example numbers describe terms in the evaluator and conditional contact rolls. Measuring how often a leader actually starts or ends a war requires gameplay observations. [Regression test](../../tests/uwai-personality/check.py)
<!-- XANA: 12-10-2026 UWAI personality review (ChatGPT) -->
