# When a betrayal costs trust

An isolated declaration against a friend should hurt immediately. The next
report may describe another effect of that same act. It still matters to the
leader's future expectations. In the old code, even learning that a holy city
had been razed after the outbreak of war could spend the original friendship
three times.

[DLL change](https://github.com/SuperXANA/AdvCiv/commit/38cdaafbc3df71f2efb9af441a50ab99d46fcc5c)
on AdvCiv 1.14. The measurements below are offline RealismSim results.
They do not measure the frequency of these situations in a running game.

## What changed

Each observer keeps the largest **immediate loss** assessed against each
subject since the last relationship update. A candidate of 28 followed by
one of 50 costs 28 and then 22. Two candidates of 28 cost 28 in total. A
favor or a deed by another player cannot reset this amount.

1. For the first unexpected harm, use the existing opening context. Ties
   might have been severed by the time the observer hears of a declaration.
2. After a shock, use the current unforced rapport before each further
   harmful count change. Keep the rest of the opening snapshot, including
   stakes. With no opening snapshot, use the current observation and correct
   its rapport for the pending deed, including favorable deeds. The setter
   supplies the exact rounded difference it added to cached attitude. Remove
   that difference **before** clamping rapport. Decisions still see the new
   attitude. Changes inferred at update have no setter delta.
3. Record every qualifying deed separately. Apply the existing surprise and
   stakes calculation, outcome clamp and minimum weight. For surprising harm,
   charge only the positive increase over the largest earlier candidate.
   Recompute the target, reason and attitude shift as before.
4. Finish processing inferred changes against the old interval. Installing
   the observer's new state flags clears the peak. Agreement reinforcement,
   bond development, ordinary trust convergence and shift then run as before.

The high bits of the existing saved state word hold the peak in units of
1/2048. The low byte remains reserved for conditions. At 100 points the
peak occupies 18 bits. Existing second-draft flag-23 saves start with zero
peak. A save that predates this correction cannot reconstruct a shock
already paid earlier in the interval. New saves retain it. The mock checks
a mid-interval reload, no-snapshot reload and slot reset. No save field,
XML setting, balancing constant or pruning rule changed.

## Native order

Links below point to the original timing implementation and unchanged 1.14
callers so the order can be checked against the baseline.

| Path | What the observer receives |
| --- | --- |
| [Declare war](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvTeam.cpp#L1065-L1098) and [end trades](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvDeal.cpp#L989-L1134) | Killing deals can clear borders or a pact, set cancellation counts to 1 or 2, and refresh attitude before the war notice. Only a rising count can produce a deed. Both cancellation weights are zero in the three profiles tested. |
| [Pre-declaration](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvTeamAI.cpp#L1012-L1028) and [disapproval](https://github.com/SuperXANA/AdvCiv/blob/70ce2e9e6c23cb76600f9772eb898eea0b5e4fe3/CvGameCoreDLL/CvPlayerAI.cpp#L30220-L30250) | A known victim gets +3 declaration counts for a primary war or +2 for a secondary one. A disapproving third party can receive +2 for war on a friend. The victim cannot also qualify for that notice. Truly unmet teams are excluded before the later meet call. |
| [Drain queued wars](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvTeam.cpp#L3770-L3790) and [wartime attitude](https://github.com/SuperXANA/AdvCiv/blob/70ce2e9e6c23cb76600f9772eb898eea0b5e4fe3/CvGameCoreDLL/CvPlayerAI.cpp#L8002-L8029) | War flags and contact precede a full attitude refresh, which caps wartime attitude at zero. The fixture supplies −4 as one possible refreshed value. |
| [Razing](https://github.com/SuperXANA/AdvCiv/blob/70ce2e9e6c23cb76600f9772eb898eea0b5e4fe3/CvGameCoreDLL/CvPlayerAI.cpp#L20014-L20074) | An eligible highest-culture observer can receive a city notice (+1 or +2) followed by a holy-city notice (+2) from the same independent razer if the faith matches. The test uses +2 for both. |
| [Random event](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvPlayer.cpp#L16426-L16454) | A −2 attitude modifier can emit two +2 bad-event calls in one direction. The separate our-attitude path can send a single count delta in the opposite direction. |
| [Caught spy](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvUnit.cpp#L6190-L6195) and [refusal](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvPlayer.cpp#L3699-L3701) | Two independent +2 calls from one subject. The observer is fighting a third team in the fixture. |
| [Count setter](https://github.com/SuperXANA/AdvCiv/blob/70ce2e9e6c23cb76600f9772eb898eea0b5e4fe3/CvGameCoreDLL/CvPlayerAI.cpp#L19837-L19929) and [observer update](https://github.com/SuperXANA/AdvCiv/blob/70ce2e9e6c23cb76600f9772eb898eea0b5e4fe3/CvGameCoreDLL/CvPlayerAI.cpp#L19529-L19650) | The setter updates ordinary counts and cached attitude before perception. AI_doTurnPre calls AI_doCounter, which runs the profile update after counter decay. Religion, civic, enemy trade and shared-war changes are evaluated before installing the next snapshot. |

## Three policies on the same inputs

Trust starts at 60 with +16 attitude unless specified. Values are measured
immediately after the last named notification. The original column uses
build #27 source. The middle experiment takes a fresh observation at every
notification, removes the setter's attitude delta and charges each surprise
in full. Only the last column is implemented in the DLL.

| Sequence | Original | Fresh at count | Corrected |
| --- | ---: | ---: | ---: |
| Base −25 twice, rapport +0.8 then −0.2 | 4.02 | 32.01 | 32.01 |
| Primary declaration alone | −19.98 | −19.98 | −19.98 |
| Declaration, city and holy-city notices | −100.00 | −19.98 | −19.98 |
| Two notices for one −2 event | 2.58 | 4.85 | 31.29 |
| Spy then refusal, Aqasha or Nerath | 2.58 | 4.85 | 31.29 |
| Spy then refusal, Rusa Imperio | −26.13 | −21.59 | 7.12 |
| Ties removed before declaration, +6 attitude | 30.02 | 33.71 | 30.02 |
| Met before first update, +2 attitude, zero trust | 0.00 | −8.06 | −8.06 |

A fresh count-time observation can miss pre-war ties. When rapport stays
positive, it can also charge two substantial shocks. A true pre-action
snapshot would need to be captured before native callers change the world
and linked to all notifications of that incident. The generic count setter
has no incident ID. Using a per-pair maximum avoids guessing which calls
belong together. A first-notice-only rule would let a small early notice
shield a much larger betrayal.

This policy deliberately shares the immediate loss across independent
deeds during one observation interval. Order can matter as rapport falls.
Rusa loses 28.71 for the spy and another 24.18 for the stronger refusal.
In reverse she loses 57.42 for the refusal and zero for the spy. A custom
−100 cancellation followed by a declaration costs 75 overall, versus 79.98
for the isolated declaration, since pre-declaration rapport has fallen.
The three tested XML profiles have neutral cancellations.

## Lasting harm and the update boundary

- The −25 control stores −35 and −22. The second raw outcome is −22.49756
  with signed fixed-point rounding. The target falls from −41 to −52.
  Trust moves from 32.01 to 20.01 at the next update.
- The three war and raze memories are −100, −58 and −42, with half-lives
  of 150, 75 and 150. The target immediately falls to −79 instead of −67
  for the declaration alone. After 30 updates at fixed wartime conditions,
  trust is −74.19 for Aqasha, −74.10 for Nerath and −74.44 for Rusa.
- After a spy and two delayed changes (lost shared faith and enemy trade),
  Aqasha records three deeds. The old update charges −44.79 in shocks
  plus −7.07 in convergence. The new update charges zero additional shock
  and −13.47 in convergence.
- Crossing a global turn number without an observer update, even through
  a reload, costs zero extra for the second spy. With both spies on turn 42
  and an intervening observer update, attitude +15 permits another 26.44
  loss after 10.47 of ordinary convergence. At −4 there is no extra shock.
  The update is a new expectation, even if the two reports are close in time.

## Reproduction and limits

Run `bash Tools/RealismSim/run.sh` and then
`Tools/RealismSim/mock/sim --timing > timing.csv`. See the
[fixture notes](../Tools/RealismSim/README.md). The three observer profiles
come from [MLPCiv XML](https://github.com/SuperXANA/MLPCiv/blob/88b5f5873016bded54011abb09ee8744b043d99e/Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml).
All inherit −300 for declarations, −250 for razing and −200 for holy cities.
Rusa overrides the refusal to join a war to −200. Aqasha and Nerath inherit
−100. Their shared Normal-speed trust inertia is seven updates.

The mock controls seed, slot, starting attitude, world changes and timing.
It extracts the native count, perception and profile methods and compiles
the real vector memory implementation. It does not execute the whole war
queue, city acquisition, XML loader, stochastic counter decay or Civ4 save
system. In-game verification is still needed for those paths.
