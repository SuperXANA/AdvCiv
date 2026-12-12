# Summoning integration for AdvCiv 1.14

## Source and scope

The earlier reviews in this directory describe historical snapshots. This integration starts from AdvCiv 1.14 at `5970334b64a875b5cdb370c94fc9a98db4eacda6` and carries the marked changes from `LeaderCivilizationSummoningRandomEvents` at `367a4af78ad9a0d9c212c7fa871f89a9c8e88c4b`. Game save version 28 and player version 23 retain their 1.14 migrations. The branch raises the player limit to 25, so begin a fresh game. Buildkite uses the `dll-build` template and checks the DLL tree against the pinned baseline plus corrected sources.

## Rules and fixes

- Eligibility queries validate the city or cities, free slot and viable leader–civilization combinations without consuming selection rolls. Execution chooses once before recording the event or applying costs. It rechecks the slot, identities and cities before acquisition. Ordinary event callbacks can still change the world. There is no rollback of unrelated callback effects.
- Explicit IDs take priority. Weighted selection filters to compatible, available pairs unless unrestricted leaders are enabled. Positive totals above 65,535 fail before addition. Civilizations must be playable by the AI and enabled for play.
- A summon needs at least one city effect. Each affected owner needs at least four cities. Capitals, government centers, auto-razed, holy, headquarters, occupied, disordered, coastal and barbarian cities are excluded. The other city search checks eligibility before comparing distances. An own-city trigger can omit the other player.
- Prefer unused slots. Reuse only eligible inactive AI slots on single-member teams, with counter and cache handling for reinitialization. Each eligible observer gets one announcement and a successful summon produces one replay entry.
- Snapshot garrison IDs before displacement, then resolve and recheck each surviving unit by actual owner. Cargo, loaded transports, Heroes, settlers and Golden Age units are protected. Check the replacement city, conscript type and creation result before counting guards. Technology catch-up runs once per summoned player.
- `CvUnit::isGreatPerson()` reads `CvUnitInfo::isGoldenAge()`, the XML flag. The standard Great General has `bGoldenAge=0` and gets no protection from this test. An optional `bHeroicUnit` on a `SpecialUnitInfo` protects **all** units of that class. This build assigns no existing class that role.
- The schemas, optional defaults and notification keys are included. The live event records are from 1.14. The sparse branch's standalone gold tests reference MLPCiv leaders absent from 1.14. The [summon fixture](../../tests/fixtures/summoning/README.md) supplies two opt-in choices and a zero-weight trigger using 1.14 identities.

## Validation

Run from the assembled checkout with Python 3 and g++ with ASan and UBSan support.

```sh
set -e
for check in tests/summon-*/check.py tests/fixtures/summoning/check.py
do
    python3 "$check"
done
```

The isolated C++03 checks exercise the selection, plan, target, catch-up, slot and military code with engine substitutes. The XML check covers record structure and text placeholders. Native compilation and linkage are tracked in Buildkite for the assembly commit. Civ IV loading, transfers with real game callbacks, save/reload and synchronized multiplayer still need runtime verification.
