# RememberedConflict identity experiment

**Recommendation.** Resolve the original MLPCiv split through explicit historical aliases. Write canonical personality IDs for new observations. Make a newly authored variant independent unless its author opts into a finite set of parent observations. Keep Fire and Ice on character IDs.

This is an offline Python 3 experiment. The [C++03 integration reference](../../../docs/uwai-conflict-identity.md) describes where to apply the results. Nothing here hooks into a game, enumerates player profiles or searches for a live archive.

## Run without a database

Use Python 3.11 or later with the standard library from the AdvCiv repository root. These commands only run Python. The existing parent folder's `run.py` is a separate native harness.

```sh
lab=tests/uwai-conflict/identity
python3 "$lab/demo.py"
python3 "$lab/check_sql375.py"
```

The second command runs the unit tests and checks their traced statements against the vendored SQLite 3.7.5 grammar. For individual test names use `python3 -m unittest discover -s "$lab" -v`.

The demo creates the schema from [RememberedConflictStore.cpp](../../../CvGameCoreDLL/RememberedConflictStore.cpp), checks the aggregation SQL, and reads the actual [Fire and Ice XML](../../../Assets/XML/Civilizations/CIV4MultiversalConflicts.xml) and [weights](../../../Assets/XML/AI_Variables_GlobalDefines.xml). In its first game only Aqasha has a scored declaration, worth +40.

| Policy for a new game | Eligible Aqasha → Nerath games | Memory at 20% | Fire and Ice at 100% | Tradeoff |
| --- | ---: | ---: | ---: | --- |
| Legacy query with the old IDs | 1 | +8 | +8 | Baseline |
| Keep histories separate, query the new IDs | 0 | 0 | +8 | Clean break, old evidence only under old keys |
| Resolve explicit aliases on read | 1 | +8 | +8 | Preserves source data and handles later legacy imports, requires resolution before aggregation |
| Rewrite a private copy in one transaction | 1 | +8 | +8 | Fast exact-key queries afterwards, keep the original and handle future legacy imports |

Swapping the two assigned personalities queries the reverse direction, which has no score. Their visible characters still get +8 each way. These are separate aspect contributions in a qualifying war scenario. They do not force a declaration.

## Verify the mapping

The bundled [manifest](original_personalities.tsv) comes from [MLPCiv 3127e5ca](https://github.com/SuperXANA/MLPCiv/tree/3127e5caf0231a839956b6d6efe51d76aada77d6/Assets/XML/Civilizations). To reproduce, point the commands at that checkout.

```sh
xml=../MLPCiv/Assets/XML/Civilizations
python3 "$lab/identity_map.py" verify "$xml"
python3 "$lab/check_roster.py" "$xml"
```

`verify` reads both XML files by element name, takes each non-default leader's single explicit weight-1 link and requires a unique defined destination. It compares the sorted pairs against the frozen digest and TSV. There are 146 records in each file. The two defaults supply no selectable link, leaving **145** identities, including Barbarian. The runtime major-civilization gate still applies. The 21,025 ordered pairs in the optional full-matrix test are synthetic coverage, including the diagonal.

`emit` prints the verified TSV. Use `live` on later XML to report missing and new IDs. An expanded leader pool may contain multiple entries and share references with another leader. Keep behavior parents above children per the variant loader. Changing weights, order, or the first entry cannot redirect an old alias. Identity validation covers these fields only, not the entire Civ4 schema.

The normalized LF manifest has SHA-256 `2aa923469feab87d498b87ef796a5ccbfe44261a25d6b5bdc7c8771c8b2405e8`. Verify deliberately before updating that pin. Never regenerate the split by replacing a prefix, reading the current first entry or matching enum numbers.

## Compare a closed offline copy

Use an unextended prototype v1 database with no concurrent writer or pending sidecars. The CLI reads the source as a file and opens only a private copy with SQLite. It assumes the frozen catalog unless given `--xml`. Use the current XML for later variants, removals and renames.

```sh
python3 "$lab/experiment.py" /offline/legacy.sqlite \
  --xml "$xml" --pair LEADERPERSONALITY_AQASHA LEADERPERSONALITY_NERATH
```

By default the CLI discards its working copy. For a new output only, append `--output /offline/translated.sqlite`. Publication uses an atomic, non-replacing hard link on the destination filesystem. A filesystem without hard-link support fails closed. Never delete a journal to bypass a refusal. Obtain a clean, closed copy. Memory use scales with the number of scores and audit events.

The JSON report includes counts, dormant IDs, equal collisions and the three policy results for the requested live pair. `--current GAME_ID` excludes the active game from the comparison. `--weight W` simulates another percentage. Neither option removes evidence or rewrites stored scores. A dry run still exercises the actual transaction on the temporary database.

- An explicit one-to-one rename uses `--rename OLD_PERSONALITY NEW_PERSONALITY` and may be repeated to describe a chain. The source must have retired and the terminal ID must be live. Splits, cycles, merges into an original identity and competing destinations fail. Keep the manifest and rename arguments with the migration report.
- Unknown or retired identifiers remain recoverable in the archive. Queries require live endpoints. Do not reuse retired names for unrelated identities.
- Each game ID retains a maximum of one vote per ordered resolved pair. Equal duplicate scores collapse. Unequal scores abort the operation, including a peaceful zero versus a nonzero score. Inspect conflicting rows in the source before making an author decision. All declaration events retain their own indices, flags, turns and nullable fields.
- A migrated copy stays v1. Its IDs have different semantics to the legacy DLL. Keep old and new writers separate. The tool never replaces the original and provides no in-place switch.

## Test optional inheritance

For an XML catalog that actually defines a child of Aqasha, substitute its real type for the synthetic name below. List the chosen completed game IDs, one per line, in a frozen text file. The original split has no such child.

```sh
python3 "$lab/experiment.py" /offline/legacy.sqlite --xml "$xml" \
  --pair LEADERPERSONALITY_AQASHA_EXPERIMENT LEADERPERSONALITY_NERATH \
  --from-pair LEADERPERSONALITY_AQASHA LEADERPERSONALITY_NERATH \
  --cohort /offline/pre-child-game-ids.txt
```

This adds a `with_seed` comparison. Each changed endpoint must name its direct behavior parent. Specify exactly one donor pair, even when both endpoints have parents. Only raw eligible scores from those games may contribute. There are no synthetic rows, recursive lookups or live subscriptions to the parent. A child's own score always wins, including zero. A recorded war involving the child pair, in either direction, also blocks fallback for that game when the child's score is unknown.

| Synthetic child case in the demo | Independent | With selected parent evidence |
| --- | ---: | ---: |
| Only parent +40 exists | 0 games, 0 | 1 game, +8 |
| Child later supplies −20 | 1 game, −4 | 2 games, +2 |
| Also include a shared game with parent +40 and child 0 | 2 games, −2 | 3 games, +1 |

The last seeded sum is +40 − 20 + 0 = +20. The shared game's parent score is excluded. The existing rule rounds 20 × 20 / (100 × 3) to +1. Prefer a cohort captured before the child's introduction. Version 1 has random game IDs and no chronology or exhaustive contact log, so it cannot reliably identify that boundary on its own.

## Verification limits

31 tests passed with SQLite 3.46.1 and 3.53.1. The pinned XML passed the full-matrix check on both. A second migration in the file tests and roster check produced byte-identical copies. The regression fixtures cover v1 archives, mixed spellings, conflicting and equal duplicates, forced rollback, completion replay, score limits, XML reorder, saved state, shared assignments, and opt-in parent evidence.

`check_sql375.py` uses a small lexer for the traced subset and the actual [3.7.5 parser tables](../../../CvGameCoreDLL/sqlite/parse.c). It accepted 98 distinct traced statements. This checks syntax. The installed SQLite engines executed the transactions. No native build, SQLite 3.7.5 runtime, binary Civ4 save load or gameplay test was run. [saved_state.py](saved_state.py) works on decoded fields in memory.
