# Frozen Loop memory laboratory

Use an external Python 3.11 or later with SQLite 3.37+ and the standard library's serialize and deserialize support. No packages, account, game installation, compiler, mod data or network access are needed for the Python experiments. The fixtures live entirely in memory. Leave the folders together so the lab can read the version-1 headers and the same SQL as the native probe.

## Run from the extracted package or repository root

```sh
python3 tests/uwai-conflict/seed_lab.py
python3 tests/uwai-conflict/test_seed.py
python3 tests/uwai-conflict/leader_filter.py
python3 tests/uwai-conflict/benchmark.py --quick
```

On Windows, `py -3.12` can replace `python3`. The replay shows founder-only history missing the −8 observation. The other five strategies preserve it when both arrivals are on the roster. After another archive receipt, the reload still returns −8 and the next Loop returns zero.

The combined suite runs 37 tests, including all 21 original scope checks. It checks exact serialized bytes before, between and after joins, a removed archive, identity variants and shared personalities, roster omissions, scopes, vote counts, partial failure and size fallback. The literal leader experiment uses a separate attribution relation to test the historical-character interpretation.

## Reproduce the full measurements

```sh
python3 tests/uwai-conflict/benchmark.py --csv my-measurements.csv
python3 tests/uwai-conflict/capacity.py
```

The full benchmark builds seven increasing prefixes of one deterministic synthetic archive, from 1,000 to 800,000 directional game scores. Budget for several hundred MiB of free RAM. Pass `--sizes 1000 50000 200000` for a smaller sweep. Custom sizes must be positive multiples of 100. Timing results vary by machine. The supplied measurements.csv is the reference run. The budget experiment independently tests the real 16 MiB SQLite page limit and the proposed 12 MiB opening allowance.

## Inspect or extend

- Open the packaged Loop-Seed-Explorer.html in a browser for the scenario and cost controls. Run `python3 tests/uwai-conflict/explorer.py` to regenerate it in the working directory from the reference CSV and new in-memory replays. The page has no external assets. It displays precomputed results.
- The [Round 2 specification](../../docs/Loop-Archive-Round-2.md) covers policy selection, data ownership, commands, lifecycle, measured results, build links and limitations.
- `scope_lab.py` is the unchanged fixture from [3406bcd](https://github.com/SuperXANA/AdvCiv/blob/3406bcd408c9fd6cb9664ee4f80bb43e64de8aba/tests/uwai-conflict/scope_lab.py). Its SQL switch emits the scope archive model only. Its older version numbers refer to synthetic or independent prototypes. The extension uses the verified per-game schema as a separate starting point.
- `seed_lab.py` imports that fixture and reads the pinned schema and query strings. `Loop.evidence` is diagnostic. `Loop.evaluate` requires two active, distinct participants. The example assumes singleton teams, a fixed authored revision and one representative personality per participant. Time, contact and successful activation are supplied by the fixture.
- The console probe lives in [BuildSQLite](../../CvGameCoreDLL/BuildSQLite/check-archive.cpp). The full branch builds it on both native builders. The ZIP includes its source for review. Compiling it separately requires a C++03 compiler, SQLite headers and a matching library with serialization. With a suitable development package the host command is `g++ -std=c++03 CvGameCoreDLL/BuildSQLite/check-archive.cpp -lsqlite3 -o archivecheck`.
- Never install a lab image or execute experiment DDL against a save or player archive. The proposed schema extension, summoned-city lifecycle, archive publication and AI calls have no gameplay hooks in this branch.
