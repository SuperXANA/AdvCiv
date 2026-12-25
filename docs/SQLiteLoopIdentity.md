# Who does Luna remember?

December 25, 2026 · Investigation on `SQLiteGameMemoryRecall-ChatGPT`

**Implementation update.** [Event-time attribution](SQLiteDefeatAttribution.md)
is now live for new defeats. The archive v1 analysis below still applies
to older events. The matching alternatives remain experiments.

**Keep exact recall for existing games. For new games, I recommend that
Luna recognize Sombra across personality changes and remember the particular
incarnation more strongly.** First preserve who acted at each defeat.
Changing the matching rule alone cannot correct an archive that already
credited the wrong leader.

The alternatives run in a [standalone C++03 check](../CvGameCoreDLL/BuildSQLite/check-loop-identity.cpp).
The DLL still plays by the [existing rules](SQLiteGameMemoryRecall.md#which-past-counts).
This investigation changes no gameplay code, schema, save format, XML,
alliance memory or personality type.

## Evidence and scope

The [seventh gameplay report](https://github.com/SuperXANA/AdvCiv/blob/SQLiteSerialize-ClaudeAI/docs/SQLiteGameDatabase.md#seventh-run-in-the-game-reported-december-23-2026)
records 11 different head/personality assignments out of 11 participants.
It establishes that the fields can differ. It does not establish how recall
behaved in a rematch. The [Luna screenshot](SQLiteGameMemoryRecall.md)
documents a different game with one personality per leader. The following
experiments are synthetic.

## Three answers to the same two defeats

Luna keeps her personality. Sombra forces a surrender as A, changes to B,
then conquers Luna as B. The rematch is at first contact with 100% recall,
−1 per remembered defeat and room for both. The half weight is a design
example. The game displays whole attitude points.

| Sombra now | Exact, live DLL | Leader only | Hybrid before rounding | Hybrid attitude |
| --- | ---: | ---: | ---: | ---: |
| A | −1 | −2 | −1½ | −1 |
| B | −1 | −2 | −1½ | −1 |
| C, previously unseen | 0 | −2 | −1 | −1 |
| A, with a changed Luna | 0 | −2 | −1 | −1 |
| Different leader borrowing A | 0 | 0 | 0 | 0 |

- **Exact** identifies both participants by leader and personality. This
  preserves incarnation-specific rivalries. A reroll on either side can
  remove every match. Restoring both personalities restores eligibility.
- **Leader only** keeps every credited defeat between those two leaders
  eligible. It gives an intentional transformation no effect on recognition.
- **Hybrid** gives full weight when both personalities also match and
  half weight when either or both differ. With one unfamiliar defeat, the
  half point alone yields zero. Two such defeats yield −1. In the table,
  one full and one half also yield −1. The extra half becomes visible in
  combination with another half. Accumulate before rounding.

A randomized personality and a deliberate transformation can leave the same
keys. These policies cannot infer intent. A future rule granting amnesty on
a particular transformation needs an explicit continuity decision at that
event. Never derive one from a display name, player slot or personality donor.

### Twilight Sparkle Prime and Pimedasus Helendav

A shared True Name can justify recognition in a story. It grants neither
inherited guilt nor inherited grievances here. In a hypothetical test,
`LEADER_TWILIGHT` and `LEADER_PIMEDASUS` even share a personality key.
Luna remembers Pimedasus's conquest only against Pimedasus. Prime can
remember her own loss to Pimedasus. The reverse relationship stays empty.

There is a separate hazard if an implementation replaces the head **on the
same participant**. In a test where Pimedasus conquered Luna on turn 25
and the head changed to Twilight on turn 40, today's reader credited
Twilight. All three policies are downstream of that mistake. This is a
counterfactual database test, with no implied transformation in the lore.
Keep separate individuals on separate identities and use explicit
event-time participant references even when a slot survives.

## What the archive really tells us

The [archive tables and seed queries](../CvGameCoreDLL/CvArchiveDatabaseSchema.h)
hold different amounts of evidence. `ParticipantPersonality` has the
participant, leader and personality keys, turn and write-order ID.
`ParticipantControl` has its own turn and ID. Both have `iWarsBefore`,
which orders changes relative to war **starts**. The ID sequences of
different tables do not order one another.

| Defeat | What the [reader](../CvGameCoreDLL/CvDatabaseManager.cpp) credits for legacy events | Recommended moment |
| --- | --- | --- |
| Conquest | Each participant's newest personality row, including its leader key when present. Without a row, the participant's head and an empty personality. | Both sides when the last city falls, conditional on the corresponding elimination consuming that loss. |
| Forced capitulation | The declarer's evaluation reference if owned by that participant. The target's evaluation reference only if the evaluation actually names the target and the reference belongs to it. Each side otherwise falls back to its newest identity. The loser determines direction. | Both actual parties when the surrender ends the war, with direction finalized when the vassal is identified. |

The following cases use the production C++ seed reader, archive v1 tables
and record hashes. They also check the independent Python reference and
the legacy seed round trip.

| Synthetic sequence | Credited from v1 | What happened |
| --- | --- | --- |
| Evaluation A on 20, B on 22, surrender on 25, C on 40 | A | B was present at surrender. |
| Same sequence, evaluation against the target's then-master | C | The target was B. The master's personality is inapplicable. |
| Surrender as A on 25, conquest as B on 65, C on 80 | A and C | The later change moves the conquest away from B. |
| Unevaluated surrender to a human on 25, AI takeover on 40 of 100 turns, personality change on 50 | Latest personality, MIXED | The winner was human and had the earlier personality. |

**A v1 archive cannot always resolve the order.** The test moves a
personality change from immediately before to immediately after surrender
on turn 25. The two SQL dumps are identical, including the hash. The same
happens at conquest. A third pair moves that change across the last-city
capture on turn 24 with death recorded on turn 25. These dumps also match.
The live `LastCityLoss` note can survive a save between capture and death.
The archive keeps the elimination turn and confirmation flag, omitting the
capture note. Looking up the last row at or before death can be wrong even
if nobody changed personality on the recorded death turn.

For older records, a complete unambiguous timeline can sometimes establish
the answer. Require the same participant and head throughout the possible
event interval. For capitulation inspect the end turn, including ties.
For a conquest with the current note rules inspect the previous turn through
the recorded death. Grant full credit only with one provable personality
per side throughout the relevant interval. If only the heads are certain,
allow at most identity credit under a new policy. If a head is uncertain,
withhold that event. Preserve original records. A missing personality is
never proof of a particular incarnation.

The current seed projections discard personality timestamps, war end turns,
event IDs and confirmation flags. The [saved summary](SQLiteGameHistory.md)
has aggregate counters. It cannot retrospectively apply the above checks.
The comparison therefore measures **stored credits**, assuming their head
keys are correct. It makes no claim to repair old snapshots.

## Integration plan

1. **Capture both sides once.** In [CvGame](../CvGameCoreDLL/CvGame.cpp),
   capture participant and personality row IDs at `recordLastCityLoss`.
   Keep them with the pending note through save/load. Transfer them once
   when `recordElimination` consumes that note. For a surrender capture
   the two parties in `recordWarEnd`/`endWar` and attach the loser in
   `recordCapitulation` to that same war. Check ownership of every reference.
   A changed civilization may have left the open war pointing at a former
   participant. Resolve the current parties explicitly or mark the evidence
   uncertain. Retain the original war evaluation for utility calculations.
2. **Deduplicate before summing.** Use one authoritative row per
   `(szGameID, kind, source ID)`. Use `iEliminationID` for a CONQUERED
   elimination with a named taker and `iWarID` for CAPITULATION with an
   identified losing belligerent. Validate direction and reject self credit.
   Never also count a war ending in ELIMINATION, a general war loss, a
   victory, a contact or a pending loss note. Two deaths after revival can
   legitimately have the same pair and turn. Distinct IDs preserve both.
   Maintain the existing first-record rule for repeated game endings.
   Preserve `bConfirmed` for audit. The current reader includes otherwise
   eligible unconfirmed rows and does not distinguish them in the seed.
3. **Version the evidence.** Append new schema steps and a new archive
   record-hash version covering the added references. Keep the old reader
   and its hash recipe for v1. Collect defeat credits separately from
   declaration-time utility and final standings. Use one source per event,
   preferring verified event references over any legacy inference. Never
   add a replacement credit on top of its legacy projection.
4. **Freeze the decision.** Keep flag-29 imports and existing flag-30
   snapshots on exact recall. A future format should save the policy
   version and evidence needed for that policy alongside the frozen counts.
   Build it once under the existing scope, window, eligibility and capacity
   limits. Rebuild derived indexes only from the validated snapshot on load.
   No archive reread, current-game feedback, local clock or gameplay RNG.
   Keep unsupported multiplayer modes empty.
5. **Score once.** The [reference model](../CvGameCoreDLL/BuildSQLite/LoopIdentity.h)
   partitions winner-to-observer rows into exact and remaining credits
   across all nine controller combinations. Use at most four attempts
   per kind **in total**, exact slots first. A miss consumes its slot.
   At gameplay integration multiply accumulated half units by the bounded
   change magnitude, divide by two once, then apply the existing cap,
   peace fade and sign once. Do not sum separately capped attitudes.
   The reference scan belongs in tests. For live lookups, index leader-pair
   totals once and use the existing exact lookup for the subset. Subtract
   before narrowing or saturating counts, so a large total cannot hide
   unmatched evidence.
6. **Keep control separate.** The reader classifies whole lifetimes by
   HUMAN turn share (AI at 10% or less, PLAYER at 90% or more, otherwise MIXED,
   last control for zero turns). AUTOPLAY contributes no human turns.
   The [live getter](../CvGameCoreDLL/CvPlayerAI.cpp) suppresses human
   observers, permits human opponents and requires contact across teams.
   Keep those gates. If control at defeat ever matters, record it with
   the event. When a transformation completes, refresh both directions of
   affected attitude caches and then worst enemies. The current
   `setPersonalityType` records the change but does not itself perform
   that two-way refresh. Avoid calling the personality setter to refresh
   attitudes, since personality initialization draws from gameplay RNG.

### Determinism below 100%

The exact baseline uses the [production hash](../CvGameCoreDLL/CvLoopRecall.h)
of both saved initial seeds, ordered heads and personalities, kind and
ordinal. Both alternatives use the same saved seeds, ordered heads, kind
and ordinal. A personality change can change the hybrid weight without
rerolling recognition. These are slots in an aggregate, with no event ID.
A future requirement to remember a particular dated event would need
frozen event-level data.

With map seed 0, sync seed 29 and 47% recall, the split-history test gives
zero under exact recall for A. The two leader rolls succeed. Hybrid gives
−1½ for A and −1 for C before rounding. Mixing the old exact rolls with
fresh identity rolls could instead increase resentment after a switch to
C. This case also shows why changing the algorithm on load could alter old
games even with the same saved seeds. Comparisons hold the chance and
change fixed. A different observer personality may have different settings.

## Regression coverage

Run from the repository root with Python 3, GCC and G++.

```sh
g++ -std=c++03 -Wall -Wextra -Werror -pedantic-errors -O2 -DNDEBUG \
  CvGameCoreDLL/BuildSQLite/check-loop-identity.cpp -o /tmp/loop-identity
/tmp/loop-identity
python3 -B tests/test_loop_attribution.py
python3 -B tests/test_loop_controller.py
g++ -std=c++03 -Wall -Wextra -Werror -pedantic-errors tests/test_loop_recall.cpp -o /tmp/recall
/tmp/recall
python3 -B tests/test_loop_refresh.py
```

| Check | Coverage |
| --- | --- |
| [Native console](../CvGameCoreDLL/BuildSQLite/check-loop-identity.cpp) | Three policies, 11 shuffled identities, transformations and restoration, control combinations, True Name boundary, missing keys, reverse and self pairs, huge counts, shared roll budget, 1,024 seeds in each of SEEDED and WINS_ONLY, byte-identical re-encoding. Checks remain active under NDEBUG. |
| [Attribution](../tests/test_loop_attribution.py) | 32 synthetic archives and eight integrity mutations covering v1 and v2, master evaluation, fallback, handoff, separate revival IDs, changed heads and three pairs of histories indistinguishable in v1. |
| [Controller](../tests/test_loop_controller.py) | Actual C++03 getter with stand-ins for game objects. Tests switching human control on both sides, changing and restoring either personality, contact, team and peace gates. |
| Existing [recall](../tests/test_loop_recall.cpp), [refresh](../tests/test_loop_refresh.py) and [history](SQLiteGameHistory.md#reproduce-the-measurements) checks | Production scoring, setup/load refresh, legacy history, snapshot integrity, archive reader and capacity. |

The [SQLite makefile](../CvGameCoreDLL/BuildSQLite/Makefile.sqlite) runs
the standalone policy executable during `sqlite_check` in both MSVC 7.1
configurations. Look for `Loop identity PASS` as well as the SQLite marker.
The executable is separate from the DLL. The archive and controller drivers
run on the host.

**Still to verify in Civilization IV** — watch cached attitude and the
tooltip immediately after a live transformation and a human-to-AI handoff.
Save between last-city loss and death, then compare the resulting archive
to an uninterrupted game. Repeat after a same-turn revival. Reload the
rematch with the external archive unavailable and compare the first-contact
trace and tooltip. The proposed policies are available only in the console
comparison.
