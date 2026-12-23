# Loop Mastery and the frozen Build B seed

**AdvCiv 1.14 · SQLiteSerialize-ChatGPT · 22 December 2026**

Use the newest ten compatible archive entries for ordinary strategy. For persistent Mastery, freeze progress from **all eligible appearances of the enrolled profile in this Series and Season**. Keep the two projections independent. Archiving a retirement or ten games played by someone else must never evict an earned route.

The branch contains a C++03 reducer and a working offline [SQLite lab](../tests/loop_mastery/README.md). Build B's live reader, Season enrollment, achievement grants, AI changes and schema migration remain proposals. No existing archive, writer, record hash, save format, XML file or game hook was changed. The data below is synthetic. The December 22 space victory is evidence for Build A's writer, not a row in this experiment.

## What a win total hides

The [documented leader](../tests/loop_mastery/baseline-leaders.sql) and [ending](../tests/loop_mastery/baseline-endings.sql) queries both returned the same counts in two controlled archives. A grouped victory key resolves the ambiguity.

| Aqasha's results | iWins | VICTORY endings | Distinct winning keys |
| --- | ---: | ---: | ---: |
| Conquest, Conquest | 2 | 2 | 1 |
| Conquest, Space | 2 | 2 | 2 |

In the longer example the first 13 games are EQUUS / S1. Games 14–16 are another Series, another Season and an unlabelled game. Games 17–18 use an incompatible mod or ruleset. All windows filter those last two first. Newest means descending archive ID, regardless of wall clock.

| Projection | Games | Aqasha wins | Types | Credited types |
| --- | ---: | ---: | ---: | --- |
| Ordinary newest 10 across labels | 10 | 6 | 4 | Conquest ×3, Diplomacy, Domination, Time |
| Newest 10 in EQUUS / S1 | 10 | 3 | 1 | Conquest ×3 |
| **All EQUUS / S1** | **13** | **6** | **2** | **Conquest ×5, Space** |
| All EQUUS seasons | 14 | 7 | 3 | Conquest ×5, Space, Domination |
| All compatible games | 16 | 9 | 5 | All five listed above |

A shorter window forgets Space in game 2. A Series-wide window brings in Domination from Season 2. A global window also counts a different Series and an unlabelled game. A Series-wide lifetime collection can be shown separately as a career statistic. For the demo objective of Culture, Diplomacy and Conquest, **only Conquest** among Aqasha's two Season wins is required. This leader statistic cannot award a profile.

## Four tables for history

The executable [schema proposal](../tests/loop_mastery/schema.sql) is for a **new per-game step**. The ChatGPT branch already used step 4 for revival. Reserve step 5 if still free when Build B lands. Append a step to CvGameDatabaseSchema.h, increment SQL_SCHEMA_VERSION and extend the existing version tests at that time. Keep the shipped steps, archive v1, hash v1 and save flag 29 unchanged. Never export seed tables as new game facts.

| Table | Grain | Interpretation |
| --- | --- | --- |
| MasterySeed | One completed projection | Policy and scope, exact labels, mod, ruleset, horizon, considered and rejected counts. No row means no seed. A present zero-count row means a known empty selection. |
| MasteryCatalog | Current XML type | Frozen enabled and required flags. Keep disabled objectives in the denominator. Exclude Mastery itself. |
| MasteryLeader | Joining leader key | Number of accepted games containing that leader, including a game with no recorded victory options. |
| MasteryRoute | Joining leader × canonical victory key | Enabled games, enabled retirements, verified wins and separately flagged winning records missing an enabled key. Only observed combinations consume rows. |

The [inspection query](../tests/loop_mastery/inspect.sql) fills gaps against the catalog in a browser. For a known leader and known type, a missing pair means zero recorded opportunities. A missing leader means no appearances. An unavailable seed means unknown. Avoid silently replacing these last two states with a loss. The game's UI can use direct primary-key lookups.

| Example from EQUUS / S1 | Enabled | Of which retired | Wins | Enabled now | Meaning |
| --- | ---: | ---: | ---: | --- | --- |
| Conquest | 13 | 2 | 5 | Yes | Repeats contribute frequency, one distinct route |
| Culture | 11 | 1 | 0 | Yes | Previously available and unachieved |
| Space | 11 | 1 | 1 | No | Earned history survives changed settings |
| Score | 0 | 0 | 0 | No | No recorded opportunity |

**Enabled** means present in GameVictory while the leader participated. It does not establish practical feasibility or a full game of play. A retired game increments enabled exposure and its retirement subset. Subtract that subset for a non-retired denominator. It grants no victory. TIME is an ending category. Only a VICTORY with the corresponding type can credit a Time victory. Build A can omit a malformed key, and older games can lack settings. Report absence as “no recorded opportunity” unless the relevant catalog and settings are known complete.

### Who gets credit

- Match within one iArchiveID. Award the named iWinnerParticipantID once, including ID zero. Add only teammates with bAlive = 1 and iTeamLeaderParticipantID equal to that winner. A dead teammate, unknown life flag or unknown team cannot confer shared credit. An explicit winner remains authoritative when its own end fields are missing. A NULL winner grants nobody credit. Never infer the winner from a score.
- Group first by game and Participant.szLeaderKey at join. Collapse duplicate leader slots with logical OR. Deduplicate enabled keys before expanding them across leaders. An alias collision cannot mint a second opportunity. Count every observed leader so a late arrival can query the same snapshot. Pool controllers only for this descriptive table. Keep the planned strategic human/AI split intact.
- Require a recorded enabled match to add iWins. A named winning key absent from the enabled list is kept as iUnverifiedWins. Review the mismatch before granting any achievement. Each leader's verified wins per key are bounded by non-retired enabled games. Sum iWins for frequency. Count positive rows joined to the recognized catalog for breadth. Apply bRequired for the subset of objectives.
- Use stable XML Type strings. iVictoryID is local XML order. Reordering changes nothing. Removed types retain their historical rows outside the current catalog. Unmapped additions start with no evidence. For a verified rename, freeze a versioned one-hop map scoped to mod and ruleset. Map both the enabled list and winner, then deduplicate. Reject chains, remapping a live key or pointing at an unknown target. A reused key with changed semantics requires a new ruleset. No automatic cross-ruleset carryover.

## Why editable labels cannot prove enrollment

Build A excludes szSeries and szSeason from its record hash. Editing either can redirect an intact record. For analysis use exact, case-sensitive labels and select NULL explicitly. Missing labels never select every Season. Rebuilding a later seed may reflect an edit. An existing save continues to use its own frozen rows. An unscoped legacy result can appear in an audit without granting a Season award.

For official competition, bind immutable Series ID, Season ID, ruleset, policy, required keys, match ID, official timeline, enrollment ordinal and profile roster **before play**. Keep official receipts separate from the raw v1 file. A human who changes leader keeps their profile. A counterpart, another AI persona or a second human playing the same leader gets a different profile. An AI Auto Play flag alone cannot establish identity. Require the actual settings to include all objectives, allow extra ordinary routes, and neither grant nor interrupt progress for incompatible, casual, unenrolled or alternate games. An absent profile has no result.

[Optional tables](../tests/loop_mastery/profile.sql) freeze the derived state for one enrolled cohort. The active run stores one position per active key. A collected type can remain with a NULL position. First-award ordinals survive later defeats. [The receipt replay](../tests/loop_mastery/profiles.py) assumes authenticated enrollment and team results are already available. It tests immutable inputs in memory. A real ledger still needs transactional enrollment, one official terminal receipt per match and a durable profile registry. Enforce one active eligible game per Season or hold awards pending earlier ordinals. A duplicate receipt is idempotent and a conflicting one fails. Archive arrival order is unsuitable for that purpose because a second-chance write can arrive late.

| Eligible event for this profile | Collection | Consecutive distinct wins |
| --- | --- | --- |
| Required win | Remember the type once | Append the type. On repeat remove everything through its earlier occurrence first. |
| Eligible loss, explicit personal forfeit, or win outside the objective set | Keep credits | Clear active run |
| Retirement without a named forfeit, pause, neutral abandonment, someone else's forfeit | No change | No change |
| First completion | Preserve first award | Preserve first award even if a later loss clears the run |

Culture → Diplomacy → Culture leaves Diplomacy → Culture active. In the separate seven-receipt example AI-A and AI-B share wins. AI-B explicitly forfeits match 5. Conquest in match 6 completes both collections and only AI-A's strict streak. The human wins match 7 and clears both AIs' active runs. Their awards survive. Choose the policy when the Season opens. Counts alone cannot reconstruct a strict run or its first completion.

## C++03 integration sequence

1. In single player only, after recordSettings and recordContacts in CvGame::registerInDatabase, stage the new world's seed once. A valid regeneration is a new world. Loading, summoning, changing personality and resuming an old save never reread disk for that world's progress. Migrate pre-seed saves to empty tables without retroactive seeding.
2. Keep SQL_ARCHIVE_SEED_GAMES for the ordinary window (10 by default, 0 off, -1 all, up to 1000). Give the optional descriptive projection its own horizon, proposed SQL_MASTERY_HISTORY_GAMES = -1, after exact scope filtering. Keep a global no-seed choice effective unless a separate mode explicitly opts in. Never truncate the official Season for achievement purposes. If inputs are incomplete, leave the award unconfirmed.
3. Use a dedicated read-only archive connection on the owner thread. No CREATE, no folder creation. Disable views, triggers and trusted schema, set query_only and length limits. In one snapshot identify the archive, filter mod/ruleset, exclude the current game ID, then apply scope and horizon. This lab reserves a slot before hash validation, counts rejections and never silently replaces them with older games. Call CvDatabaseManager::isRecordIntact and independently validate types, bounds, references and XML keys. The lab supports only the exact v1 DDL. A future production reader needs an explicit compatibility policy for additive versions.
4. Feed normalized records newest-first into [LoopMastery::Summary](../CvGameCoreDLL/CvLoopMastery.cpp). It rejects duplicate or increasing IDs. Stage at most 512 leaders, 8,192 pairs, 4,096 participants and 128 enabled entries per game as experimental limits. Reject a failed stage in full. For enrolled progress apply the separate Progress reducer in **ascending enrollment order**. Its first accepted manifest locks the objective set. No gameplay RNG or SQL belongs in this reducer.
5. Preflight all writes, including total image headroom. Use new deterministic CvSQLCommand entries in a single uninterrupted transaction. Write the roster and keys in binary order. A route needs two text and four integer parameters. Derive iModID and szRulesetKey from the game's singleton settings and Game row, and use a literal or enum for scope. This leaves at most two bound labels in the header. Preserve eight-value, two-text, 127-byte-per-text and 255-byte-total limits. Avoid aggregate sorters on the game's connection. Emit the header last. Stage the command count and digest as well as the data so rollback cannot leave a partial command history. If current command failure handling would discard the game DB, prepare the optional seed on a private clone and adopt it only after all checks pass. No save may interrupt the transaction.
6. On failure keep ordinary history playable, log aggregate reasons and suppress the optional feature. Never silently award from a damaged or partial Season. The existing 16 MiB ceiling covers the **entire** game image. Save the derived rows once. Restore frozen state on load, then bind any AI profile after the seed is available. Ordinary AI weight initialization can happen earlier.
7. A victory in the active match remains the game's ordinary result. Validate and commit its official receipt once before announcing Mastery. The opening snapshot remains unchanged. The next newly created world sees newly eligible outcomes. Preserve archive-write and seed-read controls separately.

## AI implications

The [AI review and helper](../tests/loop_mastery/AI-weights.md) detail a separate opt-in experiment. The stock method leaves invalid entries at −1, clamps valid weights at zero, and exits when the valid or discarded pool is empty. Otherwise it adds the integer part of discarded weight × personal weight / valid total. A zero receives nothing. It can still win through progress or team play.

Aqasha's five weights are 65, 0, 15, 50 and 10 in Culture, Space, Conquest, Domination and Diplomacy order. With only Conquest and Space considered valid, their ordinary weights become 140 and 0. With only Space valid it stays 0. For an eligible AI missing the last of five fixed objectives, the experimental post-redistribution bonus can raise Space from 0 to 24. Setting it to 1 before redistribution would instead produce 141 in the Space-only mask. A challenge missing actual required options gets no bonus.

Apply the proposed bounded difference once per use after stock redistribution, including its early exits. Preserve XML, the ordinary cache, disabled values, earned routes, humans, completed awards and default-off behavior. The early Space decision reads the raw personality weight directly at CvPlayerAI.cpp line 24460. Add only the same bounded difference there. Never substitute the entire redistributed cache for that raw input. Time and Score have no dedicated strategy weight in this function.

## Coverage ledger

| Check | Result |
| --- | --- |
| Python and SQLite 3.55.0 | 26 tests, including the two Build A reference hashes, unmodified baseline queries, read-only source bytes, concurrent relabel, reload, malformed keys, unknown winners, duplicate submissions, forks, frozen scope and SQL plans |
| Host C++03 | All 960,800 event sequences of length 0–7, 10,000 deterministic random games, 94,865 leader appearances, seven SQL/C++ comparisons, cap and invalid-input tests passed |
| Existing AI implementation | Extracted AI_updateVictoryWeights body matched all 4,608 cases using 144 MLPCiv records × 32 simulated validity masks. 85 leaders had at least one zero. 97 nonempty masks had no positive strategy. 30 bonus and baseline examples passed. The masks simulate eligibility and do not measure gameplay frequencies. |
| Image size | With 1,024-byte pages and 18 rotating leaders per world, 144 leaders × seven enabled keys use 1,008 pairs. Ten games used 55 KiB and 1,000 used 56 KiB in standalone seeds. The 13-game example used 7 KiB. These sizes include the lab database schema and exclude optional profile tables. |
| Native builds | [Buildkite #50](https://buildkite.com/xana/advciv/builds/50) passed on the initial prototype. [Buildkite #51](https://buildkite.com/xana/advciv/builds/51) passed with the corrected manifest and repeat handling. Both #51 configurations compiled and linked the reducer with zero warnings and errors. The Windows console check exercised SQLite. The reducer was exercised on the host. |
| Pending | In-game loading, performance on the Windows runtime, command integration and actual award/AI behavior remain untested. |

The [capacity run](../tests/loop_mastery/capacity-results.csv) measures synthetic data with sparse per-game records. The cost of reading and verifying archive history still grows with row count. The 1,000-game Python run took about two seconds on this host. Windows DLL performance remains unmeasured. Measure full wars and contacts before setting a startup budget. Persisting only one row per observed pair controls saved size. A verified auxiliary index would need its own invalidation rules for relabels, missing records and changed rulesets.

### Buildkite 51 verification

The feature snapshot [1af40b3](https://github.com/SuperXANA/AdvCiv/commit/1af40b3833d60feae2cb801d7b984cf022e9b0ce) was selected by [pin commit 52c904d](https://github.com/SuperXANA/AdvCiv/commit/52c904d0a6d9764d251840e19af74042ac7824d4). The base remains 5970334b64a875b5cdb370c94fc9a98db4eacda6 and the workflow remains 28e934c0908f14e9a4d6067f80a9002208e8ed53. Both jobs confirmed the C and C++ probes at _MSC_VER 1310, identical expected and checked-out DLL trees, verified source hashes, a SQLite 3.55.0 static PASS, CvLoopMastery.obj and sqlite3.lib on the link line, and DLL checksums.

| Configuration | DLL bytes | SHA-256 |
| --- | ---: | --- |
| [Release](https://buildkite.com/xana/advciv/builds/51#01a29fd9-e42f-447f-b1d7-117f62b71b66) | 7,356,416 | `511a9d799c72edff93188ce41406ffb69b698293e9dc4e029afdb3eb396fc0ce` |
| [Debug](https://buildkite.com/xana/advciv/builds/51#01a29fd9-e433-40ac-b8bf-806cfe75f5ea) | 26,652,672 | `dd5704de535a7664c9c06a67fccae402f5caece200223aad6b1a2b1b8aeac72c` |

### Source anchors

- [Build A design, pending Build B decisions and three preview queries](https://github.com/SuperXANA/AdvCiv/blob/ea67f20d1d89aa008b04c724b983b941a6ba62a2/docs/SQLiteGameDatabase.md#what-waits-for-build-b)
- [Archive v1 columns and hash lists](https://github.com/SuperXANA/AdvCiv/blob/ea67f20d1d89aa008b04c724b983b941a6ba62a2/CvGameCoreDLL/CvArchiveDatabaseSchema.h)
- [ChatGPT branch registration](https://github.com/SuperXANA/AdvCiv/blob/9b2166f7c6e5221bfb5924fdacd8c3723341b568/CvGameCoreDLL/CvGame.cpp#L5261-L5333) and [settings](https://github.com/SuperXANA/AdvCiv/blob/9b2166f7c6e5221bfb5924fdacd8c3723341b568/CvGameCoreDLL/CvGame.cpp#L5556-L5608)
- [ChatGPT schema constants](https://github.com/SuperXANA/AdvCiv/blob/9b2166f7c6e5221bfb5924fdacd8c3723341b568/CvGameCoreDLL/CvDatabaseSchema.h) and [command limits](https://github.com/SuperXANA/AdvCiv/blob/9b2166f7c6e5221bfb5924fdacd8c3723341b568/CvGameCoreDLL/CvSQLCommand.h)
