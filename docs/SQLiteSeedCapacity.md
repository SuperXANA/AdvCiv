# Seed capacity and Loop Mastery

> On SQLiteGameHistory-ChatGPT, [Shared Loop history](SQLiteGameHistory.md) supersedes the earlier save layout and live seed storage described below. New saves use flag 30.

December 23, 2026 · SQLiteSeedCapacity-ChatGPT · Based on Build B at `661ce72efee2144fcfb01905dd8426a0d168521e`.

A new game still publishes one seed in one transaction. When full victory detail would exceed the row or byte budget, the reader can retain strategic statistics and every win from the eligible history it actually examined. The archive, its hashes, per-game schema 6, save flag 29, scope and candidate limits are unchanged. No age policy or AI consumer is enabled.

## Reading a seed

| SeedInfo state | iSeedVersion | Strategic tables | Victory table |
| --- | ---: | --- | --- |
| SEEDED | 1 | Complete for the requested window | Original enabled, retired, verified win and unverified win counts |
| WINS_ONLY | 2 | Same complete window | All keys with a win of either kind. Both win counts remain exact. Enabled and retired are unavailable, encoded as −1 |
| Other or absent | | No supported seed | No supported seed |

Require a supported state/version pair. Compute participation rates only from SEEDED v1. For Mastery, use positive iWins only. Keep each leader, personality, played class, label pair, civilization and victory separate. Do not promote unverified wins. Neither state proves lifetime completeness when iGamesBeyond is positive. An absent key in such a seed cannot prove that a leader never won.

The reader changes representation once if the victory map overflows, before it can grow without bound. It discards zero-win keys, then adds older wins directly under their full keys. The second trigger is the shared rowBytes calculation after staging. Filtering preserves order and IDs. It runs inside the original read transaction with the original work budget. The validator still checks every retained row and the byte budget. A failed check or publication gives no partial seed. Other limits can still refuse a seed, including the label, identity and pair ceilings. No load recomputes the seed.

## Regression evidence

Run these commands from the repository root with Python 3, GCC and G++. All generated archives are temporary.

```bash
python3 tests/test_sqlite_seed.py
python3 tests/test_sqlite_savegame.py
python3 tests/seed_capacity/test_seed_capacity.py
python3 tests/seed_capacity/capacity.py --case coverage144 --games 608
```

The coverage fixture uses XML order, 18 participants, all 153 contacts, AI with matching leader and personality, six enabled victory keys excluding SCORE, eight games per label, and the newest matching season. It uses the first available civilization per leader. Two unmapped non-special IDs, MISTY and MW, receive CIVILIZATION_EQUESTRIA for this synthetic test. These are capacity measurements, not gameplay frequencies.

| Games | Full estimate in bytes | Original outcome | Branch outcome | Published estimate |
| ---: | ---: | --- | --- | ---: |
| 489 | 4,186,435 | Fits | SEEDED | 4,186,435 |
| 490 | 4,194,535 | Over by 231 | WINS_ONLY | 280,687 |
| 607 | 5,138,141 | Reader stops at the row limit | WINS_ONLY | 289,770 |
| 608 | 5,146,259 | Reader stops at the row limit | WINS_ONLY | 289,852 |

Over-limit full sizes are projections when the reader stops before staging. At 608 games, 2,448 directed pairs and all 608 wins survive. The regression compares every published row to the independent Python reading, checks team credit and unlisted wins across the transition, forces rollback, then saves and reloads the image without the archive. The 1,025-label case and oversized strategy remain refusals.

The [Build B guide](SQLiteGameDatabase.md) describes the baseline. In-game follow-up should inspect SeedInfo, the on-screen summary and three table counts using a disposable profile, reload with the archive absent and verify the same rows. Native compilation alone cannot check those steps.
