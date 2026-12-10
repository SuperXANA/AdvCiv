<!-- XANA: 12-09-2026 Incoming pleas and ordinary resources (ChatGPT) -->
# Granting a plea and sharing ordinary resources

Use `iPleaGrantChancePercent` to specify how often a leader passes the willingness check when someone asks for help. Use `NonStrategicBonusRefuseAttitudeThreshold` to specify the highest relationship level at which the leader refuses to trade an ordinary resource. Both fields are optional in `LeaderHeadInfo`. They affect different decisions. A leader may offer a commercial deal while declining a gift of the same item.

## Incoming help requests

| Percentage | Conditional chance of passing the first plea check | UWAI chance of accepting early, if that check is reached |
| ---: | ---: | ---: |
| 0 | 0% | 0% |
| 25 | 25% | 0% |
| 50 | 50% | 0% |
| 75 | 75% | 25% |
| 100 | 100% | 50% |

Use whole numbers from 0 through 100. The percentages are nominal because the DLL uses 2,048 fixed-point hash bins. There are two direct callers of `CvPlayerAI::AI_prDenyHelp()`.

1. In `CvPlayerAI::AI_considerOffer()`, the denial threshold is the complement of the configured percentage. A hash **strictly below** that threshold rejects an eligible plea. Passing this check leaves the value limit and other diplomacy rules in force. An active war plan or recent demand can block the request earlier. A request at or below the no-help attitude falls to the demand logic, and the plea path also checks attitude without the forced modifiers. Teammates and a giver who is the requester's vassal bypass this first hash. Vassal tribute has its own rules.
2. In `UWAI::Player::considerPlea()`, forced peace and give-help memory are checked first. If war is impossible for either party the function can accept immediately. Otherwise it accepts early when a second hash is below `0.5 - denial`. Failing this roll leaves the existing sneak-attack and limited-war utility checks to decide. A 75% setting therefore gives a 25% shortcut **among requests reaching that comparison**. The two table columns describe stages and should not be multiplied to predict the overall grant rate.

The first hash takes the turn and the giver. The player argument salts the hash with the giver's current capital plot index, when available. Neither the requester nor the item changes that first sample. The value limit also uses the same turn/giver hash. UWAI's separate hash adds the trade value. Reopening diplomacy or reloading the same position gives the same result for the same inputs. Keeping the hashes preserves repeatable offer previews and avoids advancing the game's synchronized random stream.

Outgoing contact uses the existing contact rolls and timers. `CONTACT_GIVE_HELP` can initiate an offer and `CONTACT_ASK_FOR_HELP` can initiate a request. Changing the percentage schedules neither. For example, a leader may have a give-help contact rand of zero and a plea percentage of 90. She can pass the incoming plea check even though that outgoing give-help roll is disabled.

### Omission, defaults and the December 9 draft

The loader first tries a valid local `iPleaGrantChancePercent`. It then tries the authored draft spelling, `iAcceptPleaRequestProb`, on its original scale. A valid local choice overrides one inherited from `LEADER_DEFAULTS`, even when the parent used the other spelling. Omitting both keeps the inherited choice, including zero. If neither supplies a valid value anywhere, the decision reads the effective `CONTACT_GIVE_HELP` and applies the original AdvCiv 1.14 curve. Invalid numeric ranges produce a diagnostic in assertion-enabled builds.

| Original input from contact rand or draft XML | First-check denial, approximately | Nearest whole percentage to author for passing |
| ---: | ---: | ---: |
| 0 | 100% | 0 |
| 1 | 0.98% | 99 |
| 100 | 9.96% | 90 |
| 1,000 | 31.74% | 68 |
| 2,500 | 49.95% | 50 |

For positive legacy inputs the nominal denial is the smaller of 50% and the square root of the input divided by 100. The DLL retains its fixed-point approximation. The draft spelling accepts nonnegative signed 32-bit integers. Very large inputs are bounded before fixed-point conversion, in the region where the output already saturates. Use the draft spelling to reproduce a draft profile exactly, the percentage for new profiles, or omit both to inherit. The percentage remains literal under UWAI personality blending. A leader without an override continues to use the effective contact rand.

## Which resources reach the ordinary threshold?

The 1.14 data contains **35 bonuses. Only Stone and Marble qualify**. Neither carries positive intrinsic health or happiness, and no unit or building lists either as a resource prerequisite. Stone speeds Walls and the Pyramids. Marble speeds the Great Library and the Oracle. Those effects can change a deal's price or usefulness. They do not put the resource in the strategic attitude check.

| Example | Relevant XML property | Attitude checks |
| --- | --- | --- |
| Stone, Marble | Construction speed modifiers only, zero intrinsic health and happiness | Ordinary |
| Horse | A unit resource prerequisite. The Byzantine Hippodrome also grants happiness with Horse. | Strategic |
| Spices, Sugar, Wine | Intrinsic happiness. A Grocer grants additional health. | Happiness |
| Ivory | War Elephant prerequisite and intrinsic happiness | Strategic **and** happiness |
| Hypothetical dream crystal | Speeds an observatory or grants health only in an infirmary, with zero intrinsic benefits | Ordinary |
| The same crystal required by a spellcaster or as one of several alternatives for a ward tower | Unit or building AND/OR prerequisite | Strategic. Any positive intrinsic health or happiness also activates its usual check. |

The DLL scans the loaded unit and building types, including unique types from other civilizations. One qualifying AND prerequisite or one entry in any OR list suffices. Trainability, current technology and available alternatives do not narrow that test. The existing unit loop records the match before its obsolete-unit check. Both intrinsic values must be **zero or negative** to reach the ordinary threshold. Building-specific production, yield, health, happiness, or power effects alone do not count as prerequisites.

The ordinary check runs inside the existing AI-giver attitude block, which excludes a vassal giving to its master. A refusal occurs at the named attitude **or below**. `ATTITUDE_FURIOUS` refuses only at Furious. `ATTITUDE_FRIENDLY` refuses at every named attitude. `NONE` lets every attitude pass this particular check and can clear an inherited restriction. Omission inherits the default leader's threshold, or adds no refusal if the defaults also omit it.

Worst-enemy rejection still precedes the ordinary attitude check. Re-export, duplicate-copy, capitulated-vassal and wartime handling retain their earlier positions. Voluntary vassals can still refuse on value, and the existing strategic threshold alone gets its one-step relaxation when the recipient has a domestic copy. Passing the attitude checks leaves availability, value and other trade conditions to decide the offer.

The closing brace in authored commit `85371f6` already encloses the ordinary check in the same scope as `eAttitude`. This patch preserves that scope and exposes the field through the schema. [Authored change](https://github.com/SuperXANA/AdvCiv/commit/85371f6c189edfd363fd5c66a362198f61321ed0)

## Illustrative MLPCiv XML

These pairs are examples for authoring separate leader records. In the ordered civilization schema, put the percentage after the deterrence settings and before the nuclear production tactical weight or `iBaseAttackOddsChange`. Put the threshold after `HealthBonusRefuseAttitudeThreshold` and before `MapRefuseAttitudeThreshold`. Leave the intervening fields in their normal positions.

| Leader | Incoming plea element | Ordinary-resource element | Example decision |
| --- | --- | --- | --- |
| Celestia | `<iPleaGrantChancePercent>90</iPleaGrantChancePercent>` | `<NonStrategicBonusRefuseAttitudeThreshold>NONE</NonStrategicBonusRefuseAttitudeThreshold>` | Often hears a friend's plea and can offer Stone for rebuilding even during a strained relationship, subject to the existing worst-enemy rule. |
| Discord | `<iPleaGrantChancePercent>45</iPleaGrantChancePercent>` | `<NonStrategicBonusRefuseAttitudeThreshold>ATTITUDE_FURIOUS</NonStrategicBonusRefuseAttitudeThreshold>` | May decline a free gift to a friend yet entertain a Marble bargain with an Annoyed rival. Asking again that turn gives the same first roll. |
| Grogar | `<iPleaGrantChancePercent>5</iPleaGrantChancePercent>` | `<NonStrategicBonusRefuseAttitudeThreshold>ATTITUDE_PLEASED</NonStrategicBonusRefuseAttitudeThreshold>` | Rarely grants aid. Even an ordinary reagent with no unit or building prerequisite clears his trade attitude check only at Friendly. |
| Chromia | `<iPleaGrantChancePercent>70</iPleaGrantChancePercent>` | `<NonStrategicBonusRefuseAttitudeThreshold>ATTITUDE_CAUTIOUS</NonStrategicBonusRefuseAttitudeThreshold>` | Often considers aid, while reserving ordinary materials for Pleased or Friendly partners. An archive crystal can use this rule if its benefit comes solely from an archive building. |

## Offline checks

From the repository root run `python3 tests/aid-resources/check_aid.py` and `python3 tests/aid-resources/check_resources.py`. The fixtures compile extracted production decision and reader code in C++03 against controlled inputs. The resource check also reads the actual 1.14 bonus, unit and building XML. The tests exercise policy boundaries independently of any save game's price, war plan or attitude history.
<!-- XANA: 12-09-2026 Incoming pleas and ordinary resources (ChatGPT) -->
