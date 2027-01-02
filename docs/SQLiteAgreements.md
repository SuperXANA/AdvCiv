# Open borders and defensive pacts across Civilization Loops

The recorder keeps one interval per mutual agreement between two living major teams in single player. A defensive pact establishes a formal commitment. Open borders establish access, a weaker form of cooperation. Neither establishes affection, consent, who proposed the treaty, or whether a partner actually honored a call to arms. Contact, trade access through a vassal, shared enemies and a lack of war contribute no agreement rows.

**This is a recording feature.** No attitude, UWAI score, XML weight, RNG call, positive recall or frozen history field has been added. [Luna's existing defeat memory](SQLiteGameMemoryRecall.md) still uses the event-time defeat rules.

## A worked example

Suppose two two-member teams open their borders on turn 10, renew on turn 20 and close them on turn 60. The four player-pair deals and reciprocal items describe **one agreement and 50 observed turns**. The duration uses the half-open interval [10, 60). A cancellation and new signing on the same turn really are two intervals. One can have zero duration.

If one representative changes personality twice on turn 25 and another teammate takes over on turn 40, the agreement still has one ID. Its identity rows cover 15, 0, 15 and 20 turns. The intermediate personality earns no elapsed time. A separate defensive pact from turn 30 through the game's ending on turn 80 has 50 observed turns and no cancellation. The two relationships overlap for 30 turns. Their union covers 70 turns.

These are synthetic regression results. A native DLL build checks compilation. The in-game checks below remain separate.

## Hooks and attribution

[Team state changes](../CvGameCoreDLL/CvTeam.cpp) feed the [game recorder](../CvGameCoreDLL/CvGame.cpp). Each setter returns immediately on a redundant assignment. After changing its own flag it reports a transition only if the other team's flag is true. This captures the second activation and the first deactivation, regardless of which team moved first. The database uses the lower team ID first and checks for an existing open interval by team pair and kind. [Deal creation and renewal](../CvGameCoreDLL/CvDeal.cpp) remain untouched.

| Path | Recorded evidence |
| --- | --- |
| Ordinary transition | `TRANSITION` means mutual state became true. A mod, event or script could have set it. A routine cancellation without a known cause is `UNKNOWN`. |
| Resolution | `VOTE` marks new agreements established by the open-borders or pact resolution, or removals during forced peace or embargo. Prolonging an existing treaty does not replace its origin. |
| War | `declareWar` closes both kinds between the belligerents as `WAR` before deal cleanup and before the war flags are set. Secondary deal callbacks cannot overwrite this. `WAR_CASCADE` identifies pact cleanup in `cancelDefensivePacts`, including losses involving third parties. |
| Vassalage | Pact cleanup in `setVassal` carries `VASSALAGE`. Access through the master alone supplies no treaty. |
| Team disappears | `changeAliveCount` closes remaining agreements as `ELIMINATION` or `MERGER` using the same last-living-member test as war history. Closed rows keep their original teams and participants. |
| Permanent alliance | `addTeam` suppresses temporary reciprocal copies. Once members have moved, the survivor keeps its existing intervals and starts newly inherited relationships as `MERGER`. The absorbed team's history stays separate. |
| Game ends | A missing end row means active at the recorded ending. Use the game's ending turn as the last boundary. Extended play and later archive retries cannot extend the duration. |

[Scoped causes](../CvGameCoreDLL/CvAgreementScope.h) exist only on the synchronous simulation path while those operations run. They restore the previous cause on exit. They describe circumstances, without assigning blame to either side. Other cancellation paths, including voluntary withdrawals, third-party pressure and some losses of individual team members, can remain indistinguishable. An automatic cancellation should never become a betrayal score by default.

The team representative is its current leader. A newly observed agreement and its first identity row are written together in a transaction. A changed representative, participant or representative personality appends a boundary to that interval. Other teammates' personality changes leave the attribution intact. The lookup takes the latest personality row for each recorded participant with ID strictly below `iPersonalitiesBefore`. This preserves same-turn order across transformations. Unknown participants and missing keys remain unknown. A representative is a proxy for the team, never evidence that every pair of teammates personally negotiated.

## Storage and compatibility

| New table | What it preserves |
| --- | --- |
| `AgreementCoverage` | One observation start and source per recorded game. No row means unavailable. |
| `Agreement` | Zero-based agreement ID, kind, ordered team IDs, first observed turn and origin. |
| `AgreementIdentity` | Ordered identity changes for the same agreement, participant IDs and exclusive personality boundary. |
| `AgreementEnd` | At most one actual ending per agreement, with its turn and context. |

[Live schema 8](../CvGameCoreDLL/CvGameDatabaseSchema.h) adds four STRICT tables and two indexes after the shipped steps. Four [local commands](../CvGameCoreDLL/CvSQLCommand.cpp) append rows. No network command or per-turn scan is required. The normal save image owns the open intervals. Its 16 MiB limit and flag 30 framing remain unchanged. The empty image grew from 40 to 47 KiB in the SQLite 3.55.0 host fixture.

* A new registration or regenerated game gets `NEW_GAME` coverage and observes pre-existing mutual flags as `SETUP`. Actual signing dates for those flags are unknown.
* A running save with a supported older live image upgrades in memory. After participant completion it begins `UPGRADE` coverage and observes active agreements from the load turn. No earlier turns are inferred. Subsequent loads use the saved IDs. Already-ended older games acquire no coverage. A save without a usable database remains without evidence.
* [Archive schema 3](../CvGameCoreDLL/CvArchiveDatabaseSchema.h) appends the same four tables with archive-scoped keys. Copy, count checks, largest-ID selection and the v3 record hash include them. The original v1 and v2 hash projections remain unchanged. The [archive reader](../CvGameCoreDLL/CvDatabaseManager.cpp) still resolves v2 defeat boundaries for v3 games. An older archive upgrades within a successful write transaction. Existing games retain their first records.
* A v1 or v2 record cannot establish coverage even in a v3 file. A v3 game with coverage and no agreements establishes zero observed intervals only in that window. This is game-level coverage. It says nothing about whether a particular pair had the opportunity to sign. Treat a partial window, a missing identity, or a failed integrity check accordingly.

Back up older saves and the archive before trying the DLL. Older DLLs may refuse the newer live image or skip v3 records. Network, hotseat and PBEM games retain the existing database restrictions.

## Inspect and reproduce

Run [the three read-only queries](SQLiteAgreements.sql) in order on a copy of an archive upgraded to schema 3. They show coverage, one row per agreement and the identity slices. Check the file version with `PRAGMA user_version` first. The queries assume an intact file. The DLL verifies the record hash separately. When inspecting a current-game debug export, use local IDs without `iArchiveID` and the live `GameEnd` table for the terminal turn. Before an ending, an open interval can be measured only through a known current turn.

Run the following from the branch root. The host drivers can use a matching static library via `SQLITE_TEST_LIBRARY`.

```sh
python3 tests/test_loop_agreements.py
python3 tests/test_loop_attribution.py
python3 tests/test_sqlite_archive.py
python3 tests/test_sqlite_savegame.py
python3 tests/test_sqlite_seed.py
python3 tests/test_sqlite_net_command.py
python3 tests/test_seed_snapshot.py
python3 tests/seed_capacity/test_seed_capacity.py
python3 tests/test_revival_sql.py
```

The agreement driver compiles the state-changing prefixes of the real setters, the game recorder, save and archive code in C++03 with engine stand-ins. It checks duplicate signals, renewal, partial flags, same-turn changes, a representative handoff, rollback, upgrade and reload, forced endings, merger inheritance, game-end bounds and all three inspection queries. The archive driver also tests failed upgrades, retries and record integrity. The remaining engine callbacks need a live game.

For a Beyond the Sword test, enable the existing `SQL_DEBUG_EXPORT` and `SQL_ARCHIVE_WRITE` settings in single player. Save and reload during an active treaty. Renew it, change a personality and check the debug export after another reload. Declare war with a third-party pact in force and inspect both end causes. Repeat with a permanent alliance. Finish with an active pact, then reload the ended game. Check that the archive has one copy of the game, its open pact has no end row and no new attitude line appears.

## Proposed frozen memory

A later [CvGame snapshot](SQLiteGameHistory.md) revision could reduce verified games once at registration under the existing mod, ruleset, scope and history window. Validate the chronology, coverage, identity ownership and interval uniqueness first. Keep positive evidence unavailable on old snapshots, refused histories and wins-only fallback.

1. Resolve both leader and personality keys per slice. Skip unresolved identities and zero-turn slices for duration. Emit one symmetric relationship per team pair, with directional lookups for each observer. Do not expand every teammate pair.
2. For each exact pair and kind keep distinct cooperating games, observed turns, longest continuous span and games still active at the ending. Count the same interval once across identity changes. Count genuine observed starts separately from inherited, vote-imposed and already-active intervals. Normalize by recorded game speed before comparing unequal turn lengths.
3. For a combined duration merge overlapping intervals, with defensive-pact time tracked separately. Preserve any later war independently of earlier cooperation. A pact alone cannot prove aid. A later feature could link actual defensive war entries to a specific obligation.
4. Carry full and partial coverage counts independently. Use an opportunity denominator only when both parties can be shown to have been eligible at the same time. Contact alone cannot establish that. Until then prefer positive totals and leave rates unavailable.
5. Version the bounded snapshot payload, preserve the current decoder for old saves, and apply the existing size and work budgets. Keep lookups in memory during play. No save reload should refresh a world's frozen history from the external archive.
