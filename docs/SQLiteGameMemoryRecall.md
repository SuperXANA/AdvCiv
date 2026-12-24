# Remembering a past defeat

An AI that meets a former conqueror can start with respect or resentment.
The attitude breakdown gives the reason in the leader's voice. This term
affects the ordinary attitude calculation before the war adjustment. It
doesn't add a second penalty for a declaration or a separate UWAI score.

## Tuning a personality

In Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml, place the optional
elements after iLostWarAttitudeChange (or iCloseBordersAttitudeChange if
omitted) and before iAtWarAttitudeDivisor. Include the updated
CIV4CivilizationsSchema.xml and Text/CIV4GameText_LoopRecall.xml with the DLL.

```xml
<iLoopMemoryPercent>50</iLoopMemoryPercent>
<iLoopGrudgeAttitudeChange>-1</iLoopGrudgeAttitudeChange>
<iLoopGrudgeAttitudeDivisor>30</iLoopGrudgeAttitudeDivisor>
<iLoopGrudgeAttitudeChangeLimit>2</iLoopGrudgeAttitudeChangeLimit>
```

- Percent gives each defeat a 0 to 100 percent chance of recall. Two defeats
  at 50 percent give about a 75 percent chance of remembering at least one.
- Change gives signed points per recalled defeat. Positive means respect.
- The absolute divisor gives peace counter units per point lost. Zero
  preserves the initial value. AdvCiv adjusts the peace counter for game
  speed. The smaller of that counter and turns since meeting is used.
- The absolute limit caps the magnitude before peace reduces it. Keep it small. Zero
  disables the term, as does zero change or zero percent.

The example is Gandhi. Two recalled defeats give -2, then -1 at 30 and
zero at 60. A war by either side resets the peace counter and restores -2.
Alexander uses 60 percent, +1, 40 and 2. LEADER_DEFAULTS disables recall.
The fields belong to the active personality and use its XML values directly.

For example, put these values in LEADER_DEFAULTS to give every subsequent
leader that omits the fields a grudge of one point per recalled defeat.

```xml
<iLoopMemoryPercent>100</iLoopMemoryPercent>
<iLoopGrudgeAttitudeChange>-1</iLoopGrudgeAttitudeChange>
<iLoopGrudgeAttitudeDivisor>-5</iLoopGrudgeAttitudeDivisor>
<iLoopGrudgeAttitudeChangeLimit>-4</iLoopGrudgeAttitudeChangeLimit>
```

One defeat gives -1 on contact and fades to zero at five peace units.
Four defeats give -4, then -3, -2, -1 and zero at 5, 10, 15 and 20 units.
Using 5 and 4 gives the same results. Only the change selects resentment
or respect. If an older configuration used a negative divisor to prevent
fading, set the divisor to zero to keep that behavior.

## Which past counts

The [frozen snapshot](SQLiteGameHistory.md) supplies ordered pairs in the
strategy window. Look up the other leader as winner and the observer as
victim. Both leader and personality keys must match. A missing historical
personality is not a wildcard. Combine AI, PLAYER and MIXED rows before
rolling. A change of controller alone doesn't erase a rivalry. Identical
leader keys are excluded to avoid blaming a duplicate for its own defeat.

Each credited conquest and forced capitulation counts equally. A death
without a known conqueror, a general victory and the reverse pair contribute
nothing. The snapshot has counts, so there is no claim about dates or the
specific game. At most four occurrences per kind get rolls, even for very
large counts. Rolls use the two saved initial random seeds, ordered XML
identities, kind and ordinal. Identical inputs reproduce identical rolls,
including across games with identical seeds. No gameplay RNG draws, SQL
queries, new save fields or archive changes are needed. WINS_ONLY retains
the pair rows. Empty history gives zero.

## Trace first contact

In single player, enable game logging and set the existing
`SQL_DEBUG_EXPORT` to 1 in GlobalDefines_advc.xml. This also enables the
usual database export. Search `sqlite.log` for `LoopMemory`. Setup and load
report each living AI rival toward the human, including unmet rivals.
First contact reports the two teams involved after the attitude updates.
Reloading a save after contact works without a new game or an archive read.

The trace shows the leader and personality keys, loaded XML, matched
winner-to-victim rows and their counts before the four-roll cap. It also
reports both counters and the result of the same function used by the
tooltip. With one conquest, 100 percent recall, change -1, divisor -5
and limit -4, expect `met=1` and `result=-1` on contact. Before meeting,
`met=0` and `result=0` are expected even with `conquests=1`.

For known rivals, `first` is the first impression and `cachedTotal` includes
all attitude terms. A nonzero result also checks the translated label for
an empty string or unresolved text key. A present label does not verify
the final rendered hover. The trace runs outside the hover path and writes
no game state. The debug database still refreshes at setup, load and ending.

## Verification

```sh
g++ -std=c++03 -Wall -Wextra -pedantic -Werror tests/test_loop_recall.cpp -o /tmp/recall
/tmp/recall
```

Also run the five drivers in the history note. The standalone test exercises
the production calculation. Windows DLL compilation and in-game checks
remain separate. For a controlled game, select a known credited pair from
the debug export, set the victim to 100 percent and check the tooltip on
contact, after a save and reload without the archive, at the peace threshold
and after war. Reverse the sign and try zero recall in fresh games. Check
the reverse relationship separately. Clear stale XML caches when switching DLLs.
