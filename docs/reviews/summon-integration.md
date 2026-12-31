# Summoning integration for AdvCiv 1.14

## Source and scope

The earlier reviews in this directory describe historical snapshots. This integration starts from AdvCiv 1.14 at `5970334b64a875b5cdb370c94fc9a98db4eacda6` and carries the marked changes from `LeaderCivilizationSummoningRandomEvents` at `367a4af78ad9a0d9c212c7fa871f89a9c8e88c4b`. Game save version 28 and player version 23 retain their 1.14 migrations. The branch raises the player limit to 25, so begin a fresh game. Buildkite uses the `dll-build` template and checks the DLL tree against the pinned baseline plus corrected sources.

## Rules and fixes

- Eligibility queries validate the city or cities, free slot and viable leader–civilization combinations without consuming selection rolls. Execution chooses once before recording the event or applying costs. It rechecks the slot, identities and cities before acquisition. Ordinary event callbacks can still change the world. There is no rollback of unrelated callback effects.
- Explicit IDs take priority. Weighted selection filters to compatible, available pairs unless unrestricted leaders are enabled. Positive totals above 65,535 fail before addition. Civilizations must be playable by the AI and enabled for play.
- A summon needs at least one city effect. Each affected owner needs at least four cities. Capitals, government centers, auto-razed, holy, headquarters, occupied, disordered, coastal and barbarian cities are excluded. The other city search checks eligibility before comparing distances. An own-city trigger can omit the other player.
- [Prefer reserved Closed slots](summon-reserved-slots.md), then other unused slots. Reuse only eligible inactive AI slots on single-member teams, with counter and cache handling for reinitialization. Each eligible observer gets one announcement and a successful summon produces one replay entry.
- Snapshot garrison IDs before displacement, then resolve and recheck each surviving unit by actual owner. Cargo, loaded transports, Heroes, settlers and Golden Age units are protected. Check the replacement city, conscript type and creation result before counting guards. Technology catch-up runs once per summoned player.
- `CvUnit::isGreatPerson()` reads `CvUnitInfo::isGoldenAge()`, the XML flag. The standard Great General has `bGoldenAge=0` and gets no protection from this test. An optional `bHeroicUnit` on a `SpecialUnitInfo` protects **all** units of that class. This build assigns no existing class that role.
- The schemas, optional defaults and notification keys are included. The live event records are from 1.14. The sparse branch's standalone gold tests reference MLPCiv leaders absent from 1.14. The [summon fixture](../../tests/fixtures/summoning/README.md) supplies two opt-in choices and a zero-weight trigger using 1.14 identities.

## Simultaneous-turn multiplayer

The old activation sequence could call `doTurn()` inside `setAlive(true)`, before `AI_init()` and before any transfer. It could read the unset strategy random value and run events while the new player had zero cities. For example, Healing Plant option 3 could grant health through its follow-up while the per-city anger cost affected no cities.

The summon now reserves the receiving slot before calling `addPlayerSimplified`. A temporary guard survives `reset()` and covers both acquisitions, technology catch-up, garrisons and UWAI setup. It leaves the player alive and inactive. Restoring global and team trigger history does not repeat Python callbacks. Attempts to start turns or execute events for the pending player return before AI work or event rolls. Nested calls for another slot have independent guards. No save fields or player layout changes are needed.

On success, full simultaneous turns register the player with `setTurnActive(true, false)` after the guard ends. This preserves the active player count. A later visit in that round's shuffled list sees an active player. The next full round can run the normal turn and event pass. Sequential and simultaneous-team games use their regular scheduler. If a callback invalidates every transfer and the new AI remains cityless, the normal elimination path retires the empty slot before it can take a turn.

## Validation

Run from the assembled checkout with Python 3 and g++ with ASan and UBSan support.

```sh
set -e
for check in tests/summon-*/check.py tests/fixtures/summoning/check.py tests/fixtures/summoning/prepare.py tests/fixtures/summoning-mp/prepare.py
do
    python3 "$check"
done
```

The isolated C++03 checks exercise the selection, plan, target, catch-up, slot and military code with engine substitutes. The XML check covers record structure and text placeholders. Native compilation and linkage are tracked in Buildkite for the assembly commit. Civ IV loading, transfers with real game callbacks, save/reload and synchronized multiplayer still need runtime verification.


The activation test compiles the actual transfer block and extracts the activation conditions from the DLL. It compares two simulated local-player perspectives across 1,152 scenarios covering fresh and recycled slots, callbacks, failed transfers, one or two cities, scheduling, and a subsequent full turn. The Healing Plant test uses the real event loop and selected effects with controlled rolls. Engine calls and networking are simulated. The [two-client fixture](../../tests/fixtures/summoning-mp/README.md) generates an opt-in overlay and compares logs from a live game.
