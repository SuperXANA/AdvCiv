# Whom Luna faced when she lost

December 25, 2026 · SQLiteGameMemoryRecall-ChatGPT

**Implemented.** A new conquest remembers both participants at the fall of the
last city. A forced capitulation remembers both at surrender. The next game
still requires [exact leader and personality matches](SQLiteGameMemoryRecall.md#which-past-counts)
on both sides. A transformation after the event can no longer move that
defeat to a later personality.

Consider Luna surrendering to Sombra A, then losing her last city to Sombra B.
Sombra finishes the game as C. With Luna unchanged, 100% recall, −1 per
defeat, a sufficient cap and no fade, these are the separate rematches.

| Opponent | Legacy record with evaluation of A | New events |
| --- | ---: | ---: |
| Sombra A | −1 | −1 |
| Sombra B | 0 | −1 |
| Sombra C | −1 | 0 |

These are synthetic cases. The [earlier gameplay screenshot](SQLiteGameMemoryRecall.md)
verifies the original modifier. It did not test a transformation.
[Leader-only and hybrid matching](SQLiteLoopIdentity.md) remain experiments.

## Recording and credit

The existing [personality writer](../CvGameCoreDLL/CvSQLCommand.cpp) assigns
consecutive zero-based IDs across the game's participants. Each event saves
one integer, `iPersonalitiesBefore`, equal to the number of rows already
written. For each party the [seed reader](../CvGameCoreDLL/CvDatabaseManager.cpp)
takes that participant's last ID strictly below the saved count and uses the
leader and personality keys together. A change on the same turn has an
unambiguous place on either side. A turn number alone cannot do this.

| Evidence | When the marker is taken | When the credit is counted |
| --- | --- | --- |
| Conquest | `LastCityLossSet` records a CONQUERED last-city capture. A replacement note replaces the marker. | `EliminationAdd` copies the matching, unconsumed note from this turn or the previous turn. One CONQUERED elimination with a named taker counts once, even if the game ended before confirmation. |
| Capitulation | `WarEnd` closes a war with CAPITULATION. | `WarSetLoser` can identify the vassal later without overwriting the marker. One war with a losing belligerent counts once for its opponent. |

The two authorities are the game's elimination ID and war ID, respectively.
The pending note, ELIMINATION war end, war totals, evaluation and victory
never supply extra defeats. Two conquests after separate losses and a
revival on one turn still have different elimination IDs. Archiving a game
a second time keeps its first record.

For surrender the parties are the two participants named in the war.
The evaluated opponent can be the target's master. It cannot take the
target's surrender credit. A later participant in either player slot makes
the attribution uncertain, so the writer marks it zero. For multi-member
teams this retains the war's representatives even if another teammate
later becomes team leader. It does not identify which teammate negotiated.

The new lookup affects the ordered conquest and capitulation counts and the
conqueror's conquest total. Death totals, declarations, war win/loss totals,
UWAI utilities, standings and whole-game control classes keep their prior
definitions. An incarnation present only at defeat can have a paired
defeat without a final appearance.

## Save and archive compatibility

| Source | Treatment in this DLL |
| --- | --- |
| Existing save | The live database upgrades through [schema 7](../CvGameCoreDLL/CvGameDatabaseSchema.h) in memory. Previously recorded events and already pending losses keep NULL. A war still open at upgrade can record a new surrender. The original file is untouched until the player saves. |
| Frozen history | The [flag 29 import and flag 30 snapshot](SQLiteGameHistory.md) keep their layout and meaning. Loading restores the saved history. No new archive query for recall, policy change or game RNG draw occurs. |
| Archive v1 | Reading leaves the file alone. A successful new write adds [schema 2](../CvGameCoreDLL/CvArchiveDatabaseSchema.h) inside the copy transaction. Duplicate or failed writes roll back the upgrade. Existing records retain v1 hashes and attribution, ignoring any added columns. |
| Archive v2 | New records use the original hash projections followed by the ordered war and elimination IDs with their markers. The reader selects by each verified record's hash version. Old and new events can coexist even within one resumed game. |

A **NULL** on an eligible legacy event preserves its old credit. Conquests
use the newest rows. Capitulations use the owned evaluation references when
applicable and otherwise the newest row for each side. There is no reliable
backfill. **Zero** withholds credit. A missing party, missing event-time
leader or missing personality also gives no new credit. Invalid marker types,
out-of-range values and failed record checks exclude the damaged record.

The seed format identifies the representation (full or wins only). It
cannot date an individual defeat. Exact recall can use the same frozen
counts for both sources. Compatibility runs from older saves to this DLL.
Keep backups for playing with older DLLs, which cannot interpret schema 7
and hash 2. In the host fixture the empty live database grew from 39 to
40 KiB. No new CvGame stream fields or higher size limits were needed.

For inspection in an upgraded archive, first check `Game.iRecordHashVersion`
for the game. For a verified v2 event with a positive marker, run this once
per participant with the same archive ID and marker.

```sql
SELECT iPersonalityID, iTurn, szLeaderKey, szPersonalityKey
FROM ParticipantPersonality
WHERE iArchiveID = :archive AND iParticipantID = :participant
  AND iPersonalityID < :iPersonalitiesBefore
ORDER BY iPersonalityID DESC LIMIT 1;
```

## Sweet Dreams and the human behind the leader

**Proposal only.** Suppose Sweet Dreams senses the same waking mind through
the Dream Realm. If a human commanding Sombra defeated her, she could
recognize that human commanding Luna in the next Loop. An AI wearing
Sombra's face would owe her nothing under this rule. Nor would a different
human choosing Sombra. A shared True Name, including Twilight Sparkle Prime's
and Pimedasus Helendav's, provides no evidence about the controller.

I would give this ability to the **observer's leader head**. Sweet Dreams
keeps it with a randomized personality. Another leader drawing her
personality does not acquire it. Start with an exclusive human-only mode
for opted-in heads. Leave all other heads on ordinary exact recall.

### Two facts the current archive lacks

1. **Who controlled the winner at the instant of defeat?** The existing
   `ParticipantControl` history records HUMAN, AI and AUTOPLAY. Its IDs
   advance independently of the personality IDs. Save an independent
   `iControlsBefore` at the same two hooks and carry it through the pending
   loss. Use the last control row below that boundary for each participant.
   Follow the existing implicit initial AI rule. Treat absent or ambiguous
   historical evidence as ineligible. Require a directly controlled HUMAN
   winner and an AI Sweet Dreams victim. Exclude Auto Play on either side.
   A player who controlled 95% of turns could have handed over before the
   capture. A player who controlled only 5% could have won it personally.
   Neither PLAYER nor MIXED nor AI in the frozen aggregate answers this.
2. **Which human?** Bind an opt-in, opaque local profile identifier to each
   HUMAN control period and save the binding in the game. Record a new
   period even on a HUMAN-to-HUMAN profile change. A single chosen profile
   per archive is a simpler option only for a known solo player. On a
   shared computer the wrong person could otherwise inherit the grudge.
   Never infer identity from a slot, display name, machine, leader, or
   personality. A profile identifies a game persona, not a verified person.
   Do not retroactively assign historical HUMAN rows to today's profile.

### Proposed XML and C++ changes

All five new fields default to zero in `LEADER_DEFAULTS`. The following is
an illustrative opt-in for `LEADER_SWEETDREAMS`. These fields are **not
accepted by the current XML schema**.

```xml
<bHumanOnlyLoopGrudge>1</bHumanOnlyLoopGrudge>
<iHumanLoopMemoryPercent>100</iHumanLoopMemoryPercent>
<iHumanLoopGrudgeAttitudeChange>-1</iHumanLoopGrudgeAttitudeChange>
<iHumanLoopGrudgeAttitudeDivisor>-50</iHumanLoopGrudgeAttitudeDivisor>
<iHumanLoopGrudgeAttitudeChangeLimit>-4</iHumanLoopGrudgeAttitudeChangeLimit>
```

- In [CIV4CivilizationsSchema.xml](../Assets/XML/Civilizations/CIV4CivilizationsSchema.xml)
  declare the types and add ordered optional elements after the ordinary
  Loop fields. In [CvInfo_Civilization.h](../CvGameCoreDLL/CvInfo_Civilization.h)
  and [its implementation](../CvGameCoreDLL/CvInfo_Civilization.cpp) add
  members, getters, constructor defaults, XML inheritance and matching
  cache reads and writes. Invalidate older caches. Keep the four existing
  personality settings independent.
- In [CvGame.cpp](../CvGameCoreDLL/CvGame.cpp) extend `recordControl`,
  the defeat hooks, save binding and `traceLoopMemory`. Version the live
  and archive additions and cover both new facts in the record hash.
  In `CvDatabaseManager`, apply the same history scope and eligibility
  window. Count each qualified source ID once by victim head, profile and
  defeat kind before aggregating away control history.
- Save bounded, sorted counts for the selected profile in a versioned
  [Stage](../CvGameCoreDLL/CvSeedData.h) and [snapshot](../CvGameCoreDLL/CvSeedSnapshot.h),
  including WINS_ONLY. Freeze the selected profile and policy for the Loop.
  Preserve exact behavior for saves predating this feature. Reloading
  under a different local profile must never silently relabel a saved game.
- In [AI_getLoopHistoryAttitude](../CvGameCoreDLL/CvPlayerAI.cpp) keep
  self, team, contact and AI-observer checks. Select the head's policy
  **before** ordinary personality settings and the empty-pairs early exit.
  An opted-in observer targets only a currently HUMAN opponent matching
  the saved profile. Return zero for a different profile, AI or AUTOPLAY.
  Recompute affected attitudes on handoff, Auto Play, contact and load.
- In [CvLoopRecall.h](../CvGameCoreDLL/CvLoopRecall.h) choose one count
  source and score once. A missed human roll gets no exact retry. Use
  the saved seeds, a distinct human-policy tag, observer head, profile,
  kind and ordinal. Omit the opponent's leader, personality and slot.
  Reuse four attempts per kind, cap before fading and the contact/peace
  counters. Use a separate localized line in [CvGameTextMgr.cpp](../CvGameCoreDLL/CvGameTextMgr.cpp).
  For example, “A different face this time, little one. I remember you.”
  Never print profile identifiers in diplomacy or diagnostic logs.

With these example settings a single human conquest yields −1 at contact
and fades after 50 qualifying turns. Matching Sombra's original personality
as well still yields −1. If a later design combines ordinary and human
memories, partition the events before summing. Adding two overlapping
totals would charge the same conquest twice.

## Coverage and remaining play check

| Fixture | What it verifies |
| --- | --- |
| [Capture and revival](../tests/test_revival_sql.py), [savegame](../tests/test_sqlite_savegame.py) | Actual SQL, save between capture and death, same-turn replacement, earlier schema migrations, delayed loser and failed upgrades |
| [Archive](../tests/test_sqlite_archive.py) | Copy, rollback, v1 replay, duplicate writes, mixed record versions, integrity and extended play cutoff |
| [Attribution](../tests/test_loop_attribution.py), [seed](../tests/test_sqlite_seed.py) | Production reader against independent expectations, both parties changing, master evaluation, same-turn order, delayed death, missing evidence and older records |
| [Standalone C++03](../CvGameCoreDLL/BuildSQLite/check-loop-identity.cpp) | Synthetic profile A returns as Luna, profile B, AI handoff, Auto Play, observer identity, one credit and stable decisions over 1,024 seeds. No profile storage or XML loading in this experiment. |

Run the Python files with Python 3 from the repository root. The C++03
drivers use the bundled SQLite or a matching `SQLITE_TEST_LIBRARY`.
The native `sqlite_check` step runs the standalone experiment in both builds.

A BtS play check remains. In a disposable single-player game, transform
both participants between declaration, surrender and capture. Save between
capture and death if possible. Compare the two archive markers and both
resolved identities against the event log, then start rematches and inspect
`LoopMemory` at contact. Reload a rematch with the archive unavailable and
check that the same result returns.
