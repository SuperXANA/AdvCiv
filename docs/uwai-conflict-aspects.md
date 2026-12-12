# RememberedConflict and MultiversalConflict

Both aspects contribute to UWAI's war-minus-peace decision when the two primary teams are enemies in the simulated scenario. If they remain enemies in both alternatives, the contribution cancels. A positive score can tip a close decision. Target eligibility and war preparation still follow ordinary UWAI rules.

| Aspect | Identity used | Global XML weight | Default effect |
| --- | --- | --- | --- |
| RememberedConflict | Ordered active personalities of the two team leaders | `UWAI_WEIGHT_REMEMBERED_CONFLICT`, default 20% | At most ±10 points per team decision |
| MultiversalConflict | Actual character identities across the two teams | `UWAI_WEIGHT_MULTIVERSAL_CONFLICT`, default 100% | +8 in either direction for Aqasha and Nerath on one-member teams |

Both weights accept 0–100 in [AI_Variables_GlobalDefines.xml](../Assets/XML/AI_Variables_GlobalDefines.xml). Random Personalities can therefore change which history a leader draws on while leaving that character's authored conflict intact.

## How a completed game contributes

For each ordered personality pair, the archive holds at most one score per completed game. Multiple teams with the same personality identities also share this key.

| What happened in the game | Score for that direction |
| --- | --- |
| The personalities met and stayed at peace | 0, counted in the denominator |
| The AI chose a limited or total war plan and made a matching, voluntary primary declaration | Its chosen plan's signed base utility. Average multiple scored declarations in that direction, round to nearest, then clamp to ±50. |
| They fought, but the agent had no matching scored declaration | Unknown. Omit this direction from the denominator. |
| The two personalities never met | No observation |

The stored plan utility is the team's war-minus-peace judgment at the time of selection. The archive preserves the evaluation and declaration turns separately. Both custom bonuses are excluded from that judgment and from the alternative-target cache used by Distraction. The aggressor's score supplies no evidence about the defender's preference.

For **N** eligible game scores and weight **W**, the result is **clamp(round(W × sum(scores) / (100 × N)), −10, +10)**. A missing history yields zero. Signed ties round away from zero. At the default 20%, four +40 games give +8. One +40 game and three peaceful zeros give +2. Two +40 and two −40 games give zero.

Each new single-player game freezes its weighted snapshot at startup. The save preserves the snapshot, attributed plans, and observed events. Completion publishes one transaction per game ID, so a replay from an earlier save cannot add a second vote. Older saves without this feature have neutral history and contribute no partial game. Network, hotseat, PBEM and Pitboss play use the XML aspect alone.

The archive is `%LOCALAPPDATA%\MLPCiv\RememberedConflict.sqlite3`, with `%APPDATA%` as the fallback directory. Inspect `rc_wars` for individual declarations and nullable utilities, `rc_scores` for signed per-game votes, and `rc_games` for completed game IDs. A failed snapshot read yields zero historical utility for that game.

## Authoring Fire and Ice

The [conflict XML](../Assets/XML/Civilizations/CIV4MultiversalConflicts.xml) defines `CONFLICT_FIRE_AND_ICE`. Each participant supplies its leader XML type, a side local to this conflict, and an optional signed `iWarUtility` for evaluating a leader on another side. Changing only Nerath's value changes only her outgoing evaluation. Members of the same side contribute zero. Missing leaders are skipped, so the example works when the MLPCiv leaders are installed and stays neutral on the stock AdvCiv roster.

Utilities from distinct conflicts sum for each character pair and are bounded to ±10. Team play averages all cross-team member pairs, including unmatched pairs as zero, and applies the XML percentage once.

## Verification

For a gameplay check, enable Civ4 logging and set `REPORT_INTERVAL` to 1 in [GlobalDefines_devel.xml](../Assets/XML/GlobalDefines_devel.xml). With a fresh archive and one-member Aqasha and Nerath teams, a detailed ordinary war scenario should show `Multiversal Conflict total: 8` in `uwai<turn>.log`. Zero totals are omitted. After completing that game, inspect its SQLite rows, then start another game with the same personalities and compare the report with the formula above.

The native Buildkite jobs build Win32 Release and Debug with MSVC 7.1 and static SQLite 3.7.5. The [store regression harness](../tests/uwai-conflict/run.py) also runs independently on Linux with `python3 tests/uwai-conflict/run.py`.

## Future personality variants

The [offline identity experiment](../tests/uwai-conflict/identity/README.md) compares explicit aliases, transactional copies and separate histories. Its [C++03 integration reference](uwai-conflict-identity.md) covers frozen save fields and opt-in parent evidence. The standalone DLL retains its original behavior.
