# Round 2 · Historical memory for late arrivals

**Integration specification for AdvCiv 1.14, MSVC 7.1, C++03 and SQLite 3.55.0**  
18 December 2026 · Single player · Proposed archive and offline regression results

## Decision

At world creation, **freeze the sum and count of eligible game scores for every observed ordered personality pair**. Keep the historical details in the writable archive. Resolve the active personalities when two teams evaluate each other. A leader can join on turn 65 and use evidence that was sealed before turn 0. No summon, reload, switch of player slots, or later archive write changes that evidence.

For RememberedConflict the two integers are sufficient to reproduce the prototype exactly, including zero votes and rounding. This works even when the set of summonable leaders is incomplete. A future feature that needs dates, individual battles, allies, or recency weights must define and freeze its own inputs. A sum and count cannot reconstruct them.

The delivered branch adds a console check to the existing SQLite build and an offline laboratory. **No archive or AI hook is enabled in the game.** The original version-1 schema, command set, save framing and gameplay code are untouched. The December 18 in-game test covers Round 1 only. The independent summoning, variant and UWAI branches remain separate.

## What happens to Aqasha, Nerath and Rusa Imperio

Assume single-member teams and war in the evaluated alternative only. The first historical game gave Aqasha → Nerath +40 and Nerath → Rusa −40. Aqasha starts, Nerath joins on turn 30, and Rusa arrives on turn 65. Unavailable players cannot be evaluated. The table shows the two custom contributions after arrival, before any other UWAI considerations.

| Direction | Remembered, founders only | Remembered, all pairs | Multiversal in either case | Combined with all pairs |
|---|---:|---:|---:|---:|
| Aqasha → Nerath | +8 | +8 | +8 | +16 |
| Nerath → Aqasha | 0 | 0 | +8 | +8 |
| Nerath → Rusa | 0 | −8 | 0 | −8 |
| Rusa → Nerath | 0 | 0 | 0 | 0 |

The +8 each way comes from [Fire and Ice](https://github.com/SuperXANA/AdvCiv/blob/88aa131b4c817e7c5e98d4a7ae799a80f53f58b8/Assets/XML/Civilizations/CIV4MultiversalConflicts.xml). Rusa has no authored entry there. The war bonuses cancel if both alternatives keep the teams at war. The totals do not decide war eligibility or guarantee a declaration.

**Archive mutation test.** Save immediately after Nerath joins. Finish another Loop that adds +40 for Nerath → Rusa. The existing world and its turn-30 reload both give −8 on Rusa’s arrival, even with the archive closed. A fresh world sees two scores, sum 0, and gives 0. Founders only gives 0 throughout because it imported no such votes. The diagnostic distinguishes (0, 2) from (0, 0).

**Personality test.** Assign Nerath a synthetic variant with +30 toward Rusa. The result is +6. Aqasha’s +40 toward the original Nerath no longer applies, while the authored +8 still applies. If another +40 is then recorded for that variant, the current world keeps +6 and the next gets +7. The actual XML keys for Rusa Imperio are `LEADER_RUSA` and `LEADERPERSONALITY_RUSA`.

## Compare the seed policies

Let S be the active founders’ personality keys and P the union of S and all personalities reachable by additional players. Apply scope eligibility first. “All scores” means all eligible per-game conflict votes. The comparison excludes unrelated archive tables and raw declaration logs.

| Lab mode | Retained evidence | N → R if both listed | If only N listed | If neither listed |
|---|---|---:|---:|---:|
| `start` | Individual scores with either endpoint in S | 0 | 0 | 0 |
| `all` | Every individual score | −8 | −8 | −8 |
| `either` | Individual scores with either endpoint in P | −8 | −8 | 0 |
| `both` | Individual scores with both endpoints in P | −8 | 0 | 0 |
| `hybrid` | Founder detail and one summary for each remaining pair | −8 | −8 | −8 |
| `compact` | One summary for every observed pair | −8 | −8 | −8 |

The two roster policies can save considerable space. Requiring both endpoints can even lose Aqasha’s memory of Nerath if the roster omits Nerath. The hybrid is useful when founder-specific evidence must be explained in a screen. Its size still grows with the founder history. Its detail and summary sets must be disjoint.

The original proposal refers to **leaders**. The scope laboratory’s votes contain **personalities**. For the three original assignments these filters agree. The separate `leader_filter.py` experiment joins historical character attributions with EXISTS. Multiple matching teams still give one vote. Random Personality can put Nerath’s personality on an entirely different leader, so no historical head can be inferred from the vote alone. Keep both identities at capture time. For AI memory, filter by assigned or reachable personality if filtering is necessary.

To construct P, enumerate legal definitions without drawing RNG or reserving slots. Include colonies, scripted and Python additions, weighted and fallback summons, random personalities, and every selectable variant. Deduplicate identities. A potential member confers no contact, reveal, eligibility for targeting, or active Participant row. [Summon candidate and acquisition paths](https://github.com/SuperXANA/AdvCiv/blob/cc340a57e0a9f21cf532b0cd1b4eb5638c1759b7/CvGameCoreDLL/CvPlayer.cpp#L15419-L15686) can change during play. Treat an incomplete P as a lossy optimization.

## Measured costs

Synthetic in-memory SQLite 3.55.0, Python 3.12.16 on Linux x86-64, seed 20261218. Each completed game has 18 leaders drawn from 144 identities, including the three named leaders. Every game has 100 distinct directional scores. Aqasha → Nerath and Nerath → Rusa recur in every game. Other pairs and scores are sampled deterministically. The new Loop has 18 founders including Aqasha, plus 30 possible arrivals including Nerath and Rusa.

Each cell is the **entire serialized experimental image in MiB**, including the three original schema steps, Game, participants, join identities, roster, metadata and indexes. All modes use the same tables and 1,024-byte pages. Bold entries exceed the 16 MiB ceiling. Oversized images exist only in uncapped measurement runs.

| Scores | Founders | All | Either | Both | Hybrid | Compact |
|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 0.039 | 0.095 | 0.067 | 0.027 | 0.080 | 0.072 |
| 10,000 | 0.255 | 0.824 | 0.581 | 0.178 | 0.562 | 0.425 |
| 50,000 | 1.230 | 4.062 | 2.804 | 0.806 | 2.046 | 1.086 |
| 100,000 | 2.451 | 8.119 | 5.618 | 1.606 | 3.448 | 1.320 |
| 200,000 | 4.883 | **16.229** | 11.182 | 3.176 | 5.928 | 1.380 |
| 400,000 | 9.753 | **32.457** | **22.330** | 6.308 | 10.797 | 1.380 |
| 800,000 | **19.336** | **64.921** | **44.524** | 12.475 | **20.381** | 1.380 |

The first sampled overflow for all scores was 200,000. At 800,000, the compact image had 20,592 rows and occupied 1,446,912 bytes, leaving 15,330,304 bytes under the hard limit. This fixture excludes self-pairs. Real distinct teams can share a personality. The bound with K active or historical identities is K², including those diagonal pairs. Size depends on key lengths, schema, indexes and occupancy.

| 800,000 scores | Create and seed ms | Serialize ms | A → N µs | N → R µs |
|---|---:|---:|---:|---:|
| Founders | 812.46 | 16.99 | 513.53 | 1.76 miss |
| All | 2,431.91 | 87.36 | 495.69 | 505.40 |
| Either | 1,676.82 | 12.95 | 505.17 | 509.62 |
| Both | 1,503.73 | 1.14 | 509.89 | 522.45 |
| Hybrid | 1,422.09 | 6.90 | 509.65 | 1.79 |
| Compact | 715.48 | 0.09 | 2.09 | 2.07 |

Create and serialize are single elapsed measurements per condition. Warm lookup times are medians of seven batches of 100 calls with prepared statement caching, including Python overhead. The raw queries sum every matching row from an indexed range. A compact query reads one primary-key row. The two frequent pairs are deliberately a stress case. Timings exclude generating the archive, disk I/O, the Civ4 engine, player lookup, complete UWAI evaluation and save compression. These are host timings. The Windows probe checks correctness. See [the 42 measurements](../tests/uwai-conflict/measurements.csv) for every sample.

**Capacity tests.** The game’s hard ceiling is 16,777,216 bytes for the entire database. I propose a configurable opening budget of 12 MiB to leave 4 MiB for future rows. This reserve is a design choice requiring gameplay validation. At both limits the lab rejected a 17,016,832-byte raw image and rebuilt 1,446,912 bytes of exact summaries. Adding all directed non-self pairs among 600 extra synthetic keys pushed compact storage to 27,736,064 bytes. Both limits then produced a 15,360-byte neutral image with all 18 participants and no partial history.

## Persistence boundaries

| Store | Contents | Who may change it | When the game reads it |
|---|---|---|---|
| Writable cross-save archive | Completed game receipts, scope, scores, attributed events | First eligible ending, once per game ID, plus explicit maintenance outside play | One consistent opening transaction. End-of-game work only compares or appends receipts |
| Per-game SQLite image | Registration, fixed context and summaries, participant identities, current observations | Synchronized game commands | During play and after load. Restore it without consulting the archive |
| Optional immutable knowledge database shipped in the DLL | Authored facts, static relationships, rule tables | A new software build | Read-only under a compatible content revision. Never receives gameplay history |

The planned writable file is `My Games\<mod>\CvGameDatabase.sqlite`. The older RememberedConflict prototype used a different archive path and schema. Use independent file identity, version and a validated migration path. The optional bundled database is a separate design. Fire and Ice currently comes from XML on the independent conflict branch. Pin its revision or freeze the resolved authored values if a Loop must survive a content change. The lab fixes that XML example at revision 1.

## C++03 integration contract

### 1. Version and identity

- Preserve all three released version-1 SQL strings byte-for-byte. Their newline-joined SHA-256 is `596e849e61ad3957aa995fd0d3b9f7628dcb5084de41a1a10c9c85600d8310f9`. Keep the existing image envelope, integrity checks, command digest and counter. A future rollout can append version-2 schema steps in the schema array, then raise `SQL_SCHEMA_VERSION`. Every new step is one strict statement, each quoted piece under 2,000 characters.
- The scope lab's archive version 2, the game's schema version 1, and this experiment's scratch image tag 902 are different namespaces. Scratch images must never be installed. Both independent prototype branches use save flag 29 with incompatible layouts. Do not concatenate the payloads or infer cross-branch compatibility from that flag.
- After migration of an old v1 game, absence of a seed means legacy-neutral for its lifetime, without enrollment or retrospective export. Pre-29 saves keep their no-database behavior. Newer, malformed or mismatched images follow the original refusal path. No late backfill.
- Persist the game’s 16-hex-digit ID and `SQL_RULESET_KEY`. Add a memory rules revision covering scoring semantics, identity namespace and authored revision. Keep build provenance separate. Resolve exact XML strings with binary equality. On the Claude branch the assigned personality is a LeaderHead type. The variant branch returns a LeaderPersonality type. Use a separate namespace or a verified one-to-one migration manifest. Never rewrite prefixes or resolve the current default in place of a past assignment. Quarantine unknown aliases or ambiguous per-game collisions.
- Model an ordered key as `std::pair<std::string, std::string>`. Cache by complete key or invalidate on changes to identity, team leader or slot occupant. Capture the actual identities again at the decision or event. An old participant’s observations must survive a later leader change.

### 2. Proposed image additions

The following is a minimal future layout for compact-only memory. It is **design SQL**. The laboratory adds further diagnostic tables to compare detail strategies. The existing manager owns image versioning and transactions.

```sql
CREATE TABLE HistoryOpening(
  singleton INTEGER PRIMARY KEY CHECK(singleton=1),
  domain TEXT NOT NULL, series TEXT NOT NULL, season TEXT,
  scopeMode TEXT NOT NULL, readPool TEXT, writePool TEXT,
  memoryRules TEXT NOT NULL, origin TEXT NOT NULL, timeline TEXT NOT NULL,
  memoryWeight INTEGER NOT NULL CHECK(memoryWeight BETWEEN 0 AND 100),
  loreRevision TEXT NOT NULL, storage TEXT NOT NULL, status TEXT NOT NULL
) STRICT;

CREATE TABLE IdentityAtJoin(
  pid INTEGER PRIMARY KEY REFERENCES Participant(iParticipantID),
  personality TEXT NOT NULL CHECK(length(personality) BETWEEN 1 AND 127)
) STRICT;

CREATE TABLE SeedPair(
  agent TEXT NOT NULL, target TEXT NOT NULL,
  total INTEGER NOT NULL,
  n INTEGER NOT NULL CHECK(n>0),
  PRIMARY KEY(agent,target)
) STRICT, WITHOUT ROWID;
```

If roster filtering is enabled, also persist `SeedRoster(leader,personality,founder)` with a composite primary key. Store any per-game detail under `(agent,target,game_id)`. A local table for current observations must have its own keys and lifecycle. Never infer outgoing votes from the imported tables. Keep an opening digest over canonically ordered metadata and evidence for provenance. A digest is no substitute for enrollment or a trusted origin.

### 3. Seed once

1. Gate on a valid single-player database. At the end of `CvGame::registerInDatabase`, after final leader selection, game registration and slot-ordered major participants, capture the opening policy. A regenerated map starts a distinct Loop. Do not seed from reset, load, or the first appearance of a new leader.
2. Resolve the archive location and schema on the game thread. SQLite is compiled with `SQLITE_THREADSAFE=0`. For the existing one-manager design, attach with a bound path under the fixed schema name `archive`. Validate the attached schema, version, types and compatible rules before reading. Use one consistent read transaction. The lab models this with a separate source connection and a private staging connection. Its SQL says `main.rc_scores` and `main.rc_games`. Qualify both with `archive.` in the attached design. Do not rely on URI mode flags in the existing read/write-create wrapper.
3. Validate the policy before binding. Local defaults to season within series when a season exists, otherwise series. Explicit series spans seasons in that series. Shared requires a named read pool. A writer joins only its explicitly chosen pool. Hybrid takes the union by game ID. Bind NULL for disabled sharing. Domain, compatible rules and current-game exclusion apply to both paths. Deny unscoped legacy imports. Each sealed game supplies at most one vote per directed personality pair.

```sql
SELECT s.agent_type, s.target_type, SUM(s.score), COUNT(*)
FROM archive.rc_scores AS s JOIN archive.rc_games AS g ON g.game_id=s.game_id
WHERE g.game_id<>:current AND g.domain_id=:domain AND g.rules_key=:rules
  AND ((:localScope IN (1,2) AND g.series_id=:series
    AND (:localScope=1 OR g.season_id=:season)) OR g.pool_id=:pool)
GROUP BY s.agent_type,s.target_type
ORDER BY s.agent_type,s.target_type;
```

Here localScope is 0 for shared alone, 1 for series and 2 for season. The single OR counts a game in both paths once. Two different games with the same score each count. For roster selection add the endpoint predicate inside the WHERE before grouping. Use indexed TEMP keys or an equivalent bound relation. No RNG or dependence on physical row order.

4. Stage deterministically in an isolated image with 1,024-byte pages, normalized by an initial serialize/deserialize. Include metadata, participant rows, all indexes and actual page slack in the budget. Measure page count × page size and confirm serialized length. In the DLL retain `SQLITE_FCNTL_SIZE_LIMIT` on the live database. The lab uses `max_page_count` to force real SQLite failures. Prefer compact from the outset to avoid excessive peak memory on the 32-bit process.
5. On a size failure discard the complete attempt. Retry as sums and counts under the **same predicates and same read snapshot**. A storage fallback must not widen a roster filter. If compact also fails, retain registration and record an explicit neutral status. A missing, busy, corrupt or incompatible archive at opening likewise produces an empty frozen history. Never publish the first N pairs. Validate all rows, final step result, COMMIT and detach. Finalize statements and close transactions on every path before a save can interrupt. Restore a clean connection if detach fails.
6. Commit game-visible changes through a private `CvSQLCommand` path. The current protocol permits eight parameters, 127 printable ASCII bytes each, 255 total text bytes and 32-bit integers. Intern validated XML keys with separate bounded commands and refer to integer IDs. Carry each 64-bit value as two checked 32-bit words or extend the internal binding API explicitly. The wrapper’s `getInt` cannot hold these totals. Prepare privately and validate first, since rolling back SQL alone does not undo the command counter. Apply the ordered batch and the opening seal atomically with consistent counter/digest handling. A failed mandatory participant write still follows Round 1's give-up rule.
7. Save the opening, status, policy, weight, exact evidence and current observations with the normal image. On load run the existing validation sequence and validate semantic bounds before building a cache. Never read a local archive as a repair. Fresh and loaded databases can otherwise differ in SQLite header bytes after identical writes, which is why the initial normalization matters.

### 4. Activate and evaluate

`CvPlayer::initInGame` records a late player after personality selection. Associate its actual identity with `iParticipantID`. A reused slot resolves to the newest participant. A summoned player whose city transfer fails must not become a diplomacy target. Activate only after the acquisition succeeds and before the new player takes a turn. Parent and generation apply to genuine colonies. A revival, debugger leader change or personality reroll may bypass a join hook, so re-resolve current team representatives at evaluation and capture event identities separately.

Use the compiled C++03 helper in [ArchiveSeed.h](../CvGameCoreDLL/BuildSQLite/ArchiveSeed.h). Its namespace and SQLite types are sufficient for the following adapter after the caller has bound the ordered keys to the indexed SELECT. Copy text before stepping again. The caller owns finalization.

```cpp
bool readOne(sqlite3_stmt* s, int frozenWeight, int& utility)
{
    utility = 0;
    const int rc = sqlite3_step(s);
    if (rc == SQLITE_DONE)
        return true;
    if (rc != SQLITE_ROW || sqlite3_column_type(s, 0) != SQLITE_INTEGER ||
            sqlite3_column_type(s, 1) != SQLITE_INTEGER)
        return false;
    int value = 0;
    if (!ArchiveSeed::weighted(sqlite3_column_int64(s, 0),
            sqlite3_column_int64(s, 1), frozenWeight, value))
        return false;
    if (sqlite3_step(s) != SQLITE_DONE)
        return false;
    utility = value;
    return true;
}
```

The lookup is `SELECT total,n FROM main.SeedPair WHERE agent=? AND target=?`. For a missing row return neutral. Reject invalid types, n ≤ 0, |total| > 50n and overflowing products. With weight clamped to 0…100, compute round(weight × total / (100 × n)) once, signed nearest with ties away from zero, then clamp to ±10. Count peace after contact as zero. Unknown war judgments and no contact supply no vote. Never infer a reverse score.

Apply RememberedConflict once for the representative team leaders in a modeled war. Apply MultiversalConflict separately using the actual heads across **all** member pairs, including zeros, with the authored weight and integer rounding. Never feed either contribution back into base utility. The lab shows singleton teams. Ordinary UWAI planning, distraction and targeting remain outside the lab.

### 5. Publish only this Loop’s observations

On the first eligible ending, cover `CvGame::setWinner` including autoplay entering extended play, and the actual no-winner ending paths. Avoid a second publication from continued play. Verify official timeline, origin, enrollment, rules and write-pool consent. Aggregate eligible base judgments within each game and direction, round once and clamp to ±50. Preserve attributable wars and explicitly unknown judgments for diagnostics.

Under a single writer transaction insert the current game’s scores and events, then seal the game receipt, including empty games. A duplicate identical receipt succeeds without another vote. Reject conflicting payloads for the same game ID. Retrying a failed publication compares the identical closed payload. Never export incoming summaries, multiply a repeated save’s evidence or let a replay silently replace the first ending. An optional UI may read newer archive details only as a separately labeled view. Local archival state never supplies multiplayer AI inputs in Round 2.

## Verification and sources

- [SQLite foundation at b2c4c9f](https://github.com/SuperXANA/AdvCiv/blob/b2c4c9f92cc652c78a48e1bd7dd428544acd2bce/docs/SQLiteGameDatabase.md) and [serialization rules](https://github.com/SuperXANA/AdvCiv/blob/b2c4c9f92cc652c78a48e1bd7dd428544acd2bce/docs/SQLiteSerialization.md). The gameplay observation covered a new game, four saves and a load.
- [Original scope lab at 3406bcd](https://github.com/SuperXANA/AdvCiv/blob/3406bcd408c9fd6cb9664ee4f80bb43e64de8aba/tests/uwai-conflict/scope_lab.py) supplies the sealed archive fixture, policy oracle and 21 original tests. The new files import this pinned test fixture directly.
- [Conflict scoring and attribution](https://github.com/SuperXANA/AdvCiv/blob/33293649ad7651c12849fc960db985ea28739107/docs/uwai-conflict-aspects.md) and [personality migration constraints](https://github.com/SuperXANA/AdvCiv/blob/33293649ad7651c12849fc960db985ea28739107/docs/uwai-conflict-identity.md). [MLPCiv identities](https://github.com/SuperXANA/MLPCiv/blob/3127e5caf0231a839956b6d6efe51d76aada77d6/Assets/XML/Civilizations/CIV4LeaderPersonalityInfos.xml).
- [Lab instructions](../tests/uwai-conflict/README.md) cover the replay suite, capacity checks, benchmark and interactive explorer. The next gameplay acceptance test needs a future integrated branch with real summons, a first city, saves on both sides of arrival, an intervening archive write, and verification of the actual UWAI traces.

### Native coverage record

[Buildkite #45](https://buildkite.com/xana/advciv/builds/45) passed on the isolated [SQLiteArchiveSeed-ChatGPT branch](https://github.com/SuperXANA/AdvCiv/tree/SQLiteArchiveSeed-ChatGPT). Both Windows jobs verified the selected C and C++ compilers as MSVC 7.1 (`_MSC_VER == 1310`), ran the original static check and the new C++03 executable with SQLite 3.55.0, linked the DLL against the static library and verified output checksums. Each reported zero warnings and zero errors. The new executable tested scope overlap, current-game exclusion, signed rounding and overflow checks, directional lookups and reload after deleting the source data. The Python roster and budget simulations are separate tests.

| Configuration | DLL bytes | Published DLL SHA-256 |
|---|---:|---|
| [Release](https://buildkite.com/xana/advciv/builds/45#01a28aa1-264b-4cbb-a01f-8f589e48c521) | 7,278,592 | `dd8636aa399aecfbde79b3484274b037fccdc062c3f18e7452c448fbb9e54efb` |
| [Debug](https://buildkite.com/xana/advciv/builds/45#01a28aa1-2651-434f-8419-8bda59a04f3a) | 26,484,736 | `ca4e77af994cff3c001e78d0f08ccb18dba1aab35df2d7bddd61615ec0725ede` |

| Provenance | Git SHA |
|---|---|
| AdvCiv 1.14 | `5970334b64a875b5cdb370c94fc9a98db4eacda6` |
| Claude parent | `b2c4c9f92cc652c78a48e1bd7dd428544acd2bce` |
| Feature source | `d6b87c57f1b906b47fc076d7b36569b9c55178e9` |
| SQLite workflow | `28e934c0908f14e9a4d6067f80a9002208e8ed53` |
| Pin-only checkout | `12ca37a277b1dc8ea7ea70f7db4813e284dd1fcf` |
| Expected and checked-out DLL tree | `2d5898b2b95943e677839398d17acb2dec04c14d` |

[Build #44](https://buildkite.com/xana/advciv/builds/44) compiled the original probe. Release ran it, while Debug stopped launching it with `0xc0000135`. Removing the console probe's STL dependency and pinning the corrected source resolved the failure. The logs did not identify the individual missing DLL. The gameplay code was unchanged. The subsequent lab and documentation commit leaves the tested DLL tree and pins intact.
