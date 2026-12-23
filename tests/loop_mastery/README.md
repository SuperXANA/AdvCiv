# Loop Mastery SQLite laboratory

Open **Loop-Mastery-Lab.sqlite** in a SQLite browser. Under **Browse Data**, start with
`LabWindows` and `LabCoverage`. The data is synthetic. The book combines the
13-game Season projection with separate teaching examples. The book's Lab
objects are for inspection only. Keep every database here out of the game folder.

| Question | Object |
| --- | --- |
| Why is a win count insufficient? | `LabExamples` |
| How many types survive each boundary? | `LabWindows` |
| What did each leader win? | `LabDistinct`, `MasteryRoute` |
| Which routes were enabled previously or are enabled now? | `LabCoverage` |
| Which games produced the totals? | `LabEvents`, then the separate `synthetic-archive.sqlite` |
| Why separate enrollment from labels? | `LabProfiles`, then `enrollment-example.sqlite` |
| How is each table populated? | [Design and results](../../docs/SQLiteLoopMastery.md), [AI analysis](AI-weights.md) |

## Reproduce

Use Python 3.11+ with SQLite 3.37+ and Python's serialize/deserialize methods.
From this directory run the following commands. Each output directory must be new.

```sh
python3 run_lab.py results
python3 test_seed.py
python3 check_weights.py
python3 capacity.py
```

For C++03 host tests, install a g++-compatible compiler or set CXX to its path.

```sh
python3 verify_host.py
python3 check_weights.py --source /path/to/AdvCiv/CvGameCoreDLL/CvPlayerAI.cpp
```

The second command extracts and compiles a function. Supply only trusted source.
The exact stock method is in the [tested branch](https://github.com/SuperXANA/AdvCiv/blob/1af40b3833d60feae2cb801d7b984cf022e9b0ce/CvGameCoreDLL/CvPlayerAI.cpp#L24937-L25038).
The ZIP supplies the two experimental C++ files. A complete checkout is needed
for the optional stock-source comparison and for building the DLL.

## Inspect a trusted Build A copy

The CLI opens the input as SQLite main with `mode=ro` and `query_only`, validates the
version-1 schema, and writes only new output files. Use a consistent offline copy.
It has no option to write the input. For example, to match unlabelled games use
empty strings for both flags. With named labels use their exact spelling.

```sh
python3 run_lab.py review --archive /path/to/archive-copy.sqlite --series "" --season "" --mod 14223 --rules AdvCiv.types.1
```

The five files use the exact horizons in the design. Run [inspect.sql](inspect.sql)
on a **seed** file. Query `MasteryRoute` directly for removed or unknown types.
`comparison.csv` follows LEADER_AQASHA and `coverage.csv` shows every selected leader.
The CLI uses the illustrative AdvCiv catalog and demo current settings in
[seed.py](seed.py). Supply the real frozen catalog, requirements and current
settings via `stage` to interpret your own mod. The CLI makes no profile claims.
A vetted rename can be tested with `stage(db, aliases={"OLD_KEY": S}, policy=2)`.
Increase the policy ID for every changed map. No mapping crosses rulesets.

The baseline queries reproduce the unvalidated browser previews in Build A.
Use them on fixtures only. [aggregate.sql](aggregate.sql) operates on one
validated game in a private staging connection. The proposed [schema.sql](schema.sql)
and optional [profile.sql](profile.sql) are for empty test databases.
No script installs a game schema or edits a DLL.
