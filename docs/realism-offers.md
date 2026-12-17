# Help requests and tribute in Realism

**Decision.** Keep both attitude checks. Apply the existing trust and bond shift to
the donor's genuine opinion on the second check. A reliable partner who earns
Pleased from Cautious can now reach the generosity calculation. A treaty that
merely makes the donor appear Pleased cannot do that on its own.

[Plea correction](https://github.com/SuperXANA/AdvCiv/commit/c8f16bdb9607bc9999c35c2495798eebc2baa912)
· [Python binding and buttons](https://github.com/SuperXANA/AdvCiv/commit/5aa1d3c4e20ccb1a42355548c57e6cc1357c43a3)
· [Native builds](realism-build-status.md)
· [Run the offline comparison](../Tools/RealismSim/README.md#one-sided-offers)

## What changed

The donor is the AI being asked to give something away. In
[AI_considerOffer](../CvGameCoreDLL/CvPlayerAI.cpp#L9933-L10035), let **F** be
its ordinary attitude with diplomatic overrides, **A** its unforced attitude,
and **H** its `NoGiveHelpAttitudeThreshold`. Write **E(x)** for adding the
stored shift to x once and clamping to Furious through Friendly.

| Decision | Before | After |
| --- | --- | --- |
| Treat the request as a demand | E(F) ≤ H | E(F) ≤ H |
| Allow a plea past the attitude checks | E(F) > H and A > H | E(F) > H and E(A) > H |
| Refuse a plea for insufficient genuine goodwill | A ≤ H | E(A) ≤ H |

The edit in `AI_considerOffer` replaces `AI_getAttitude(ePlayer, false)` with
`AI_getEffectiveAttitude(ePlayer, false)`. Both calls start from the ordinary
attitude for their respective context. The second never adds another level to
the result of the first. Failure of the second check ends the offer. It gives
the requester no second attempt as a demand.

[The shift](../CvGameCoreDLL/CvPlayerAI.cpp#L19513-L19530) depends on rounded
`0.60 × trust + 0.40 × (bond − rapport)`. A score of at least +20 or at most
−20 sets +1 or −1. A smaller score can retain an existing shift until the
magnitude falls below 12 or its sign changes. The
[effective attitude helper](../CvGameCoreDLL/CvPlayerAI.cpp#L19777-L19797)
suppresses shifts for direct master/vassal relationships, missing profiles and
modes 0 and 1. Teammates have no relevant profile. Numeric generosity uses
rounded current trust separately, so a bond alone can open a plea without
raising the spending limit.

## Decision matrix

The following are **illustrative test inputs**. Bond equals rapport and the
initial shift is zero. Both powers are 100, the teams have known one another
for 50 turns, there are no prior grants and no land-target bonus. The turn
hash is 0.5. The ordinary denial input is 100. The default request is worth
225 trade units. UWAI on means foreground UWAI with the test inputs below.
A and F are shown before the shift. Arrows in the last column describe the
effect of the edit.

| Donor and requester | A / F | H | Trust, shift | E(F) / E(A) | UWAI | Before → after |
| --- | --- | --- | --- | --- | --- | --- |
| Independent peers | Cautious / Cautious | Cautious | +50, +1 | Pleased / Pleased | Off or on | Immediate refusal → plea accepted |
| Independent peers | Cautious / Cautious | Cautious | +20, 0 | Cautious / Cautious | Off | Demand refused both times, limit 220 |
| Independent peers | Annoyed / Annoyed | Annoyed | +50, +1 | Cautious / Cautious | Off | Immediate refusal → plea accepted |
| Independent peers | Pleased / Pleased | Pleased | +50, +1 | Friendly / Friendly | Off | Immediate refusal → plea accepted |
| Independent peers | Friendly / Friendly | Friendly | +50, +1 | Friendly / Friendly | Off | Demand accepted both times, equality stays a demand |
| Independent peers, amount 150 | Pleased / Pleased | Cautious | −50, −1 | Cautious / Cautious | Off | Demand refused both times, strict limit 150 |
| Independent peers, amount 150 | Pleased / Pleased | Cautious | −50, −1 | Cautious / Cautious | On | Demand accepted both times, strategic limit 200 |
| Requester capitulated to a third party | Annoyed / Friendly | Cautious | +50, +1 | Friendly / Cautious | Either | Forced friendliness fails both times |
| Requester capitulated to a third party | Cautious / Friendly | Cautious | +50, +1 | Friendly / Pleased | Either | Refusal → accepted on own merits |
| Same foreign relationship, amount 100 | Pleased / Friendly | Cautious | −50, −1 | Pleased / Cautious | Either | Accepted → refused on own merits |
| Vassal gives gold to master | Cautious / Friendly | Cautious | +50, 0 | Friendly / Cautious | Either | Refused both times |
| Master gives gold to own capitulated vassal | Pleased / Pleased | Cautious | +50, 0 | Pleased / Pleased | Either | Accepted both times, numeric limit 250 |
| Same team | Friendly / Friendly | Cautious | +50, 0 | Friendly / Friendly | Either | Accepted both times, limit 1,000 |
| Independent peers, mode 0 or 1 | Cautious / Cautious | Cautious | +50 stored, 0 | Cautious / Cautious | Either | Demand refused both times, limit 200 |

For every real attitude category in modes 0 and 1, E(x) equals x. The
trust multiplier is also disabled. This reproduces 1.14's decision, hash
calls and offer-side memory behavior. Mode 1 still records Realism history.

## How Python chooses Ask or Demand

Use [CvDiplomacy.py](../Assets/Python/CvDiplomacy.py#L219-L237) with the DLL
from [build #39](https://buildkite.com/xana/advciv/builds/39) or a later
build containing these bindings. Older DLLs lack the new methods.

```python
theirPlayer = gc.getPlayer(self.diploScreen.getWhoTradingWith())
attitude = theirPlayer.AI_getEffectiveAttitude(gc.getGame().getActivePlayer())
showAsk = attitude > theirPlayer.AI_getHelpRequestAttitudeThreshold()
```

`gc` is a `CyGlobalContext`. Its [getPlayer binding](../CvGameCoreDLL/CyGlobalContextInterface1.cpp#L22)
returns the [CyPlayer for the trading partner](../CvGameCoreDLL/CyGlobalContext.cpp#L52-L70).
That partner evaluates the active human. Both new [read-only methods](../CvGameCoreDLL/CyPlayer.cpp#L2232-L2254)
are [registered beside AI_getAttitude](../CvGameCoreDLL/CyPlayerInterface2.cpp#L31-L35).
The effective getter uses the default diplomatic overrides, like the initial
offer classification. The unforced goodwill veto belongs to the subsequent
acceptance decision. Displaying Ask makes no offer and records no memory.

| Mode | Effective getter | Show Ask when |
| --- | --- | --- |
| 0 or 1 | Ordinary attitude including overrides | Pleased or Friendly, preserving 1.14 even with custom thresholds |
| 2 | The same attitude with the existing shift and clamp | Strictly above the donor's current personality threshold |

For a Cautious threshold, Cautious shifted up to Pleased shows Ask. Pleased
shifted down to Cautious follows the demand rules. With a custom threshold,
even an unshifted rating can show a different option in active mode. The
[MLPCiv records examined](https://github.com/SuperXANA/MLPCiv/blob/88b5f5873016bded54011abb09ee8744b043d99e/Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml)
include 12 explicit Annoyed, five Furious and four Pleased overrides. For
example, effective Cautious clears Sweet Dreams' Annoyed threshold. Effective
Pleased equals Screwball's Pleased threshold and therefore fails to clear it.
The war-target option, dialogue filters and third-party opinion replies
continue to read ordinary attitude.

## From the trade screen to the decision

1. **Button and submission.** The screen handles teammates and vassal tribute
   first. If the Ask test fails, Demand requires that the AI is the human's
   vassal or that the human can declare war. Otherwise the player still has
   the ordinary Offer option. Wartime negotiations use Propose. The
   [EXE wrapper](../CvGameCoreDLL/CvVirtualWrappers.cpp#L102-L105) passes
   trade lists to the DLL. It passes no button identity.
2. **Entry checks.** [Offer setup](../CvGameCoreDLL/CvPlayerAI.cpp#L9714-L9888)
   handles two-way gold, item denials on new offers, applicable gold limits,
   wartime peace requirements, vassal or surrender proposals, incoming gifts,
   worst-enemy cancellation and conflicting civic or religion items. The
   branch audited here requires positive value to the requester, an empty
   return list and zero value to the donor. Ordinary barter takes another path.
   A vassal cannot give to an outsider. A war plan against the requester vetoes
   the gift before either attitude check.
3. **Resources and vassals.** The [resource-only test](../CvGameCoreDLL/CvDeal.cpp#L531-L539)
   covers a list made entirely of resources. On cancellation, a master can
   continue a single resource gift if its vassal values the bonus more. For
   `iChange <= 0`, resource-only gifts otherwise fail if the donor's master team
   differs from the requester. When a vassal gives resources to its master,
   it accepts immediately unless genuine attitude is at or below
   `VassalRefuseAttitudeThreshold`, it is free of war focus and the master has
   no defensive pacts. With all three conditions met, scale requested value
   by `(donor power + 10) / (master power + 10)` with integer division, then
   apply the local budget. This special path skips the recent-demand veto,
   the plea check, personality denial, trust scaling and UWAI.
4. **Other requests.** A positive `MEMORY_MADE_DEMAND_RECENT` vetoes either
   route. [Ordinary attitude](../CvGameCoreDLL/CvPlayerAI.cpp#L7774-L7823)
   treats teammates as Friendly even when unforced. A vassal normally sees
   its master as Friendly, a master sees its capitulated vassal as Pleased,
   and a foreign capitulated requester can inherit its master's team rating.
   The matrix shows why retaining the unforced check matters.
5. **Demands.** Refuse when donor power exceeds `floor(4 × requester power / 3)`.
   Otherwise foreground UWAI handles off-team demands directly. Without it,
   use the local budget. No personal plea-denial check applies. With a
   nonstandard Friendly threshold, even a teammate can enter the demand
   branch. Foreground UWAI then skips both the off-team evaluator and the
   local cap, leaving the power decision intact. This existing edge is unchanged.
6. **Pleas.** After the two attitude checks, a donor outside the requester's
   team who is not the requester's vassal refuses if the turn hash is strictly
   below `AI_prDenyHelp()`. Next apply the local budget. Foreground UWAI can
   still veto an affordable plea unless the donor is the requester's vassal.
   A teammate can reach that final check. Background-only UWAI behaves as off
   here because [isEnabled() defaults to foreground](../CvGameCoreDLL/UWAI.cpp#L49-L54).
7. **Memory and consequences.** A real accepted demand records
   `MEMORY_MADE_DEMAND` on the donor. A real accepted same-team non-demand
   increments recent memory by one. Hypothetical checks skip those writes.
   Separately, [Python dispatches the button's event](../Assets/Python/CvDiplomacy.py#L596-L622).
   [CvPlayer](../CvGameCoreDLL/CvPlayer.cpp#L3720-L3746) updates off-team recent
   memory for either Ask or Demand, even on refusal. On acceptance the
   requester's proxy remembers help or tribute according to the UI event.
   Refusing special vassal tribute can trigger war. The edit leaves events,
   proactive gifts, AI-initiated requests and UWAI war planning unchanged.

## Spending and strategy

The [local limit](../CvGameCoreDLL/CvPlayerAI.cpp#L9973-L10005) starts at
`2 × (turns known + 50)`. Multiply by five for teammates. Otherwise, unless
the donor is the requester's vassal, triple for a land target and multiply by
`(requester power + 100) / (donor power + 100)` with integer division after
multiplication. Add rounded jitter of `(turn hash − 0.5) × limit × 0.2`, using
0.1 for a vassal donor. The same turn hash controls personal refusal.

In active mode, outside a team and unless **the donor** is the requester's
vassal, multiply by `(200 + trust) / 200` with integer division after
multiplication. Subtract the requester's accumulated peacetime grant value
from the donor last. The request must be **strictly below** this result.
A master giving to its vassal still uses numeric trust. The categorical
shift is suppressed in both direct vassal directions.

| Foreground UWAI | Checks in order |
| --- | --- |
| [considerPlea](../CvGameCoreDLL/UWAIAgent.cpp#L2490-L2529) | Forced peace and nonpositive `MEMORY_GIVE_HELP` attitude veto first. Then accept if either side cannot declare war. Otherwise a separate hash of turn and value for this donor below `0.5 − denial` accepts, as does sneak readiness against another target. Finally subtract five from limited-war utility evaluated with five turns of preparation. A nonnegative result vetoes. Otherwise the converted value of the negative utility must cover the request, including equality. |
| [considerDemand](../CvGameCoreDLL/UWAIAgent.cpp#L2449-L2485) | Refuse at ordinary default-forced Furious or if the requester cannot declare war. Add `45 × pride − 5 + prior demand count²` to donor limited-war utility. Refuse a nonnegative result or negative requester total-war utility. Otherwise accept up to and including [reparationsToHuman](../CvGameCoreDLL/UWAIAgent.cpp#L2093-L2121) applied to `−adjusted utility × 2 × (4 + requester utility) / 100`. This conversion can taper for high inputs. There is no local trust multiplier on this route. |

### Numerical regressions

- **Reliable peer.** Trust +50 gives a tipping score of +30, enough for +1.
  The old Cautious veto rejected 225. Now 200 grows to 250, so 225 passes.
  With turn 100 and donor capital plot 931, the 1.14 turn hash is 1024/2048
  and the hash including value 225 is 181/2048. The former clears a denial
  near 0.10 and the latter clears UWAI's shortcut near 0.40 when war is
  possible and there is no treaty. A request of 250 fails before UWAI.
  Prior grants of 30 reduce the limit to 220, so 219 passes and 220 fails.
- **Unreliable peer.** Trust −50 moves Pleased to Cautious and reduces a
  local limit of 200 to 150. With UWAI off, 149 succeeds and 150 fails.
  With UWAI on, the fixture supplies limited utility −20, pride 0, no prior
  demands and opposing total utility 36. Adjusted utility is −25, reparations
  input is 20 and a synthetic conversion of ten trade units per utility gives
  an inclusive limit of 200. At powers 134 against 100 the donor refuses
  before UWAI. At 133 the demand still reaches it.
- **Different incentives.** Set the denial input to zero and disable UWAI.
  A Cautious donor with neutral trust yields to a demand worth 100. At +50
  trust it instead refuses the plea because its personal denial is certain.
  Starting from Pleased, −50 trust can reverse that result. Trust improves
  eligibility and the local budget. It cannot guarantee a higher acceptance
  rate across a change from coercion to voluntary help.
- **Vassal resources.** With a reluctant vassal at power 210 and its master
  at 100, the requested value doubles. At a local limit of 200, 99 succeeds
  and 100 fails. War focus or a master defensive pact instead grants tribute
  immediately after the earlier safeguards.

The hash example follows [intHash](../CvGameCoreDLL/CvGameCoreUtils.cpp#L764-L786),
[ScaledNum](../CvGameCoreDLL/ScaledNum.h#L165-L187) and
[CvRandom](../CvGameCoreDLL/CvRandom.cpp#L6-L19). The fixture supplies the two hash
outputs independently to isolate boundary cases. Changing the requested value in
a game can also change the second hash.

## Personality compatibility

Keep [AI_prDenyHelp](../CvGameCoreDLL/CvPlayerAI.cpp#L10125-L10134) as the
single source of the denial threshold **d**. The new check only changes which
pleas reach that function. Both its callers retain their existing order.
No personality branch, XML field or leader value was incorporated.

| Revision | Source of d |
| --- | --- |
| RealismOnly-ChatGPT | `CONTACT_GIVE_HELP` on the legacy curve |
| [Original control](https://github.com/SuperXANA/AdvCiv/blob/85371f6c189edfd363fd5c66a362198f61321ed0/CvGameCoreDLL/CvPlayerAI.cpp#L10090-L10105) | `iAcceptPleaRequestProb` on the same curve |
| [LeaderAdditionalPersonalityVectors](https://github.com/SuperXANA/AdvCiv/blob/df28192ebe5630c0d6bfaecd5210ca074cf89df1/CvGameCoreDLL/CvPlayerAI.cpp#L10090-L10101) | Renamed to `iPleaGrantChancePercent` while still applying the curve |
| [LeaderAdditionalPersonalityVectors-ChatGPT](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/CvPlayerAI.cpp#L10113-L10132) | Direct percentage p gives d = 1 − p/100. Without it, [the legacy getter](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/CvInfo_Civilization.h#L252-L257) falls back to contact when the draft value is absent. The curve input is capped at 10,000. |

The [compatibility reader](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/CvInfo_Civilization.cpp#L1072-L1077)
prefers a local direct percentage and lets a local legacy value override an
inherited percentage. The legacy curve gives d = 1 for nonpositive inputs and
approximately `min(0.5, sqrt(x) / 100)` otherwise. At x = 100 it denies about
10%, while direct p = 100 never denies at the first check. Neither guarantees
a final grant. At x = 625 both cutoffs are about 0.25. Equality clears the
initial refusal test and misses the later UWAI shortcut.

An isolated C++98 mock comparison ran all three historical method bodies
at curve inputs 0, 25, 100, 625, 2600 and 10000, including the contact fallback.
All matched the Realism curve. The direct path matched `per100(100 - p)` for
all 101 whole percentages. This checked semantics with mock arithmetic and
stub getters. It did not load cross-branch XML or build a combined DLL.

## Evidence and limits

[RealismSim](../Tools/RealismSim/mock/offers.cpp) ran 16,500 cases per mode
against the [pre-edit offer](https://github.com/SuperXANA/AdvCiv/blob/0afe5b37c0921ad4994ff75935b5f8ce7513b9c5/CvGameCoreDLL/CvPlayerAI.cpp#L9941-L9967)
and compared modes 0 and 1 with [1.14](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvPlayerAI.cpp).
Both historical-source and generated-reference runs agreed. All tests passed.

| Mode | Newly accepted vs previous | Newly refused vs previous | Interpretation |
| --- | ---: | ---: | --- |
| 0, off | 0 | 0 | Decisions, UWAI calls, evaluations, hash counts and offer-side memory matched 1.14 |
| 1, record only | 0 | 0 | Same decision parity even with seeded trust |
| 2, active | 216 | 24 | Peers gained 48 and lost none. Foreign capitulated requesters gained 168 and lost 24. Other relationships were unchanged. |

The sweep deliberately crosses all five inherited and genuine ratings for
foreign subjects. These counts describe the test grid only. A
negative shift can leave the inherited rating high enough for a plea while
dropping genuine goodwill to the threshold. That explains every new refusal.
The [screen regression](../Tools/RealismSim/mock/check_diplomacy.py) also
checks 720 button cases in each mode, plus team, tribute and wartime priority.
The [build records](realism-build-status.md) cover DLL compilation and source identity.
The screen, event dispatch, game valuation, AI war forecasts and save-game
behavior have yet to be exercised in a running Civ4 game.
