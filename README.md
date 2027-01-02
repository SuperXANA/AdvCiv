# AdvCiv 1.14 · Loop Memory

> “I still remember my defeat at your hands in another life.”
>
> — Princess Luna to King Sombra, 3100 BC

King Sombra conquered Princess Luna in an earlier game of *MLP Civilization is Magic*.
When they met in a new world, Luna remembered who had defeated her. That memory
cost Sombra one attitude point.

**Verified in Civilization IV: Beyond the Sword with the [Buildkite #59 Debug DLL](https://buildkite.com/xana/advciv/builds/59).**
On reloading turn 15, the diplomacy screen showed both **+1** for Luna’s first
impression and **−1** for the defeat. They cancelled out to **Cautious (0)**.

![Turn 15 of the rematch. Luna’s attitude toward King Sombra includes a green +1 first impression and a red −1 for defeat in another life.](docs/images/loop-memory-luna-turn-15.webp)

[Open the full-size screenshot](docs/images/loop-memory-luna-turn-15.webp) ·
[Try Luna’s four XML settings](docs/SQLiteGameMemoryRecall.md#the-settings-luna-inherited) ·
[How the game remembers](docs/SQLiteGameHistory.md)

## Try it in your mod

In single player, the game reads earlier results from the SQLite archive when a
new game starts. The AI uses the history saved with that game to recognize a
former conqueror. Each personality can resent a defeat, respect the winner or
forget the encounter entirely.

The [Loop Memory guide](docs/SQLiteGameMemoryRecall.md) shows how to control
recall chance, attitude change, forgiveness and the cap. It also explains why
the same grudge was visible on turn 15 and gone by turn 25.

## Cooperation across Loops

[Open borders and defensive pacts](docs/SQLiteAgreements.md) now record how long
two teams cooperated and which leaders represented them. The
[archive queries](docs/SQLiteAgreements.sql) distinguish missing history from
a game with no observed treaties. Positive attitude effects remain a proposal.

## Earlier SQLite work

[Loop Mastery and the proposed Build B seed](docs/SQLiteLoopMastery.md) includes an
[offline SQLite lab](tests/loop_mastery/README.md) and an isolated C++03 reducer
verified in Buildkite #51. The Mastery experiment remains separate from the
live diplomacy feature on this branch.

On `SQLiteSerialize-ChatGPT`, [schema 4 and the revival tests](docs/SQLiteRevival.md)
cover same-turn reconquest, delayed deaths, migration and the return of a
colony to living-player iterators.

**SQLite 3.55.0 passed Debug and Release with MSVC 7.1 on December 15, 2026.**
The branch name `SQLiteNetMessage-3231-ChatGPT` retains the previous 3.23.1 label.
See the [Buildkite #33 record](docs/SQLite-3.55.0-Buildkite-33.md) for the exact inputs, Windows jobs and checksums.

- [Build and compatibility guide](docs/SQLiteBuildIntegration.md)
- [SQL commands and NetMessage verification](docs/SQLiteNetMessage.md#verification)

The SQLite upgrade imported the complete [sqlite](CvGameCoreDLL/sqlite) and
[BuildSQLite](CvGameCoreDLL/BuildSQLite) directories from `AISurvivorStatTracking`.
Keep them together when porting this build. Searching for XANA tags alone
will miss upstream sources and generated headers.

## Porting Loop Memory

Use the full branch diff when merging into another mod. The older
`// XANA:` and `<!-- XANA:` markers identify individual changes, but a
tag search can miss complete files such as
[the recall calculation](CvGameCoreDLL/CvLoopRecall.h) and
[the diplomacy text](Assets/XML/Text/CIV4GameText_LoopRecall.xml).
