# Loop Memory in diplomacy

**Verified in game on December 23, 2026.** In *MLP Civilization is Magic*,
Princess Luna remembered that the human player, King Sombra, had conquered
her in a previous game. She applied **−1** to her attitude toward him in
the next game. The penalty survived a save and reload.

![Princess Luna’s turn 15 diplomacy screen. The tooltip shows +1 for first impression, −1 for defeat in another life and a Cautious total of zero.](images/loop-memory-luna-turn-15.webp)

[View the original screenshot](images/loop-memory-luna-turn-15.webp)

> **+1** “A first impression is a lasting one.”
>
> **−1** “I still remember my defeat at your hands in another life.”

MLPCiv uses “I” for Luna. The branch’s
[English text](../Assets/XML/Text/CIV4GameText_LoopRecall.xml) uses “we”
for the same `TXT_KEY_LOOP_GRUDGE` message.

## The settings Luna inherited

The test used one personality per leader. The mod set these four values
once in the `LeaderHeadInfo` entry whose `Type` is `LEADER_DEFAULTS`.
All 144 leaders following that entry omitted the four fields.
`LEADER_LUNA` had no override. The running DLL logged all four values
for Luna exactly as written.

```xml
<iLoopMemoryPercent>100</iLoopMemoryPercent>
<iLoopGrudgeAttitudeChange>-1</iLoopGrudgeAttitudeChange>
<iLoopGrudgeAttitudeDivisor>-5</iLoopGrudgeAttitudeDivisor>
<iLoopGrudgeAttitudeChangeLimit>-4</iLoopGrudgeAttitudeChangeLimit>
```

To try this in your mod, edit
[CIV4LeaderHeadInfos.xml](../Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml).
Replace the existing values in `LEADER_DEFAULTS` or set individual fields
on a later leader to override them. Place the fields in the order shown,
after `iLostWarAttitudeChange` (or `iCloseBordersAttitudeChange` if omitted)
and before `iAtWarAttitudeDivisor`. Include the matching
[civilizations schema](../Assets/XML/Civilizations/CIV4CivilizationsSchema.xml)
and [game text](../Assets/XML/Text/CIV4GameText_LoopRecall.xml) with the DLL.

The branch ships the standard AdvCiv roster. Its `LEADER_DEFAULTS` sets
recall chance and change to zero. Gandhi has a 50% chance to recall each
defeat with −1 per memory, a divisor of 30 and a cap of 2. Alexander has
a 60% chance with +1 per memory, a divisor of 40 and a cap of 2. Luna and
Sombra belong to the MLPCiv test mod.

## Why the modifier disappeared

The rematch used the Debug DLL from [Buildkite #59](https://buildkite.com/xana/advciv/builds/59).
The saved history contained 49 leader records and 712 ordered pairs. One
pair matched Sombra as conqueror and Luna as victim, with **one conquest
and zero capitulations**.

| Turn | Evidence | Luna’s attitude toward Sombra |
| --- | --- | --- |
| 12 | The current game’s `Contact.iTurn` records the meeting. | The settings predict −1 at first contact. |
| 15 | The player reloaded the save and opened diplomacy in 3100 BC. | +1 first impression and −1 Loop Memory gave **Cautious (0)**. |
| 25 | The load trace still matched the same conquest. | Loop Memory had faded to 0. The +1 first impression remained. |

The turn 25 `sqlite.log` entry shows the settings and the result together.

```text
LoopMemory load turn=25 observer=1 target=0 state=SEEDED pairs=712
us=LEADER_LUNA/LEADER_LUNA them=LEADER_SOMBRA/LEADER_SOMBRA
percent=100 change=-1 divisor=-5 limit=-4 matches=1 conquests=1 capitulations=0
met=1 metTurns=12 peace=34 result=0 first=1 cachedTotal=1
```

The [attitude calculation](../CvGameCoreDLL/CvPlayerAI.cpp) uses the smaller
of the contact and peace counters. On turn 25 that was `min(12, 34) = 12`.
With a divisor of −5, the first five units had already erased the only point.
The [diplomacy tooltip](../CvGameCoreDLL/CvGameTextMgr.cpp) omits zero
modifiers. This explains how `conquests=1` and `result=0` can both be correct.

## Tuning a personality

| XML field | What it controls |
| --- | --- |
| `iLoopMemoryPercent` | Chance of recalling each eligible defeat, from 0 to 100 percent. |
| `iLoopGrudgeAttitudeChange` | Points per recalled defeat. Negative means resentment, positive means respect. Zero disables the modifier. |
| `iLoopGrudgeAttitudeDivisor` | Counter units per point that fades. Both signs work. Zero preserves the initial modifier. |
| `iLoopGrudgeAttitudeChangeLimit` | Maximum magnitude before fading. Both signs work. Zero disables the modifier. |

The [recall calculation](../CvGameCoreDLL/CvLoopRecall.h) caps the initial
points, then moves the result toward zero by one point per full interval.
The AI adds the modifier to ordinary attitude before the war adjustment.
Only the change sets the sign. To give Luna a longer memory, override just
the divisor in her entry with `<iLoopGrudgeAttitudeDivisor>-50</iLoopGrudgeAttitudeDivisor>`.

### Four defeats with a longer memory

This is a calculated example for tuning. The game pictured above had one
defeat and a divisor of −5. With **four** credited conquests, 100 percent
recall, a change of −1, a divisor of −50 and a limit of −4, the same
calculation gives the following progression.

| Smaller of `metTurns` and `peace` | Loop Memory alone |
| --- | ---: |
| 0–49 | −4 |
| 50–99 | −3 |
| 100–149 | −2 |
| 150–199 | −1 |
| 200 or more | 0 |

**A new war restores the full −4**, even if Luna declares it. The
[team AI](../CvGameCoreDLL/CvTeamAI.cpp) resets both peace counters to zero.
They stay there throughout war. After peace, the penalty starts fading again
as the counter grows. A declaration adds no new historical defeat. Ordinary
declaration and wartime attitude effects apply separately.

The contact counter advances once per team turn after meeting. Peace can
accumulate before contact. Its first increment from zero is one, then
peaceful updates can add zero, one or two units depending on game speed,
era and random draws. A divisor of −50 therefore measures 50 counter
units, which can take a different number of turns.

## Which past counts

[Defeat attribution](SQLiteDefeatAttribution.md) now uses the two
personalities at last-city capture or surrender for newly recorded
defeats. Earlier events keep their legacy attribution. The same note
explores [Sweet Dreams recognizing a human](SQLiteDefeatAttribution.md#sweet-dreams-and-the-human-behind-the-leader)
as a separate proposal.

See [Who does Luna remember?](SQLiteLoopIdentity.md) for the timing of
defeat attribution, randomized personalities and a comparison of three
recall policies. The comparison runs separately from live diplomacy.

The game takes a [snapshot](SQLiteGameHistory.md) of earlier results at
the start of a new single-player game. By default it uses the ten most
recent eligible games in the same series and season. Loading a save restores
its snapshot, so finishing another game later cannot change that save’s past.

Look up the other leader as winner and the observer as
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
including across games with identical seeds. The attitude calculation
uses no gameplay RNG draws or SQL queries. WINS_ONLY retains
the pair rows. Empty history gives zero.

## Trace first contact

In single player, set `LoggingEnabled = 1` in `CivilizationIV.ini` and
`SQL_DEBUG_EXPORT` to 1 in `GlobalDefines_advc.xml`. This also enables the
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
no game state. The debug database still refreshes at setup, load and ending
(since January 2, 2027 also after a change of the game's labels in Game
Details: [labels typed in the game](SQLiteInGameSeriesOptions.md#round-2-the-labels-in-game-details)).

## Verification

[Buildkite #59](https://buildkite.com/xana/advciv/builds/59) compiled
[the diagnostic source](https://github.com/SuperXANA/AdvCiv/commit/6f0a8103b48fde8790f84213d2b8af6be81e3028)
in Release and Debug with MSVC 7.1. Both builds reported zero warnings
and zero errors. The gameplay observations above used Debug.

Run the standalone C++03 test from the repository root.

```sh
g++ -std=c++03 -Wall -Wextra -pedantic -Werror tests/test_loop_recall.cpp -o /tmp/recall
/tmp/recall
```

The [history checks](SQLiteGameHistory.md#reproduce-the-measurements)
cover snapshot storage and loading. For a gameplay check, choose a credited
pair in the debug export and set the victim’s recall chance to 100 percent.
Check the tooltip soon after meeting, reload the same save, then check again
after the first fade threshold. Further cases to try include war after a
long peace, positive respect, zero recall and the reverse relationship.
