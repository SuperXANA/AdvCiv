# Personality identities in RememberedConflict

This is a C++03 integration reference for a future combined branch. The [offline experiment and commands](../tests/uwai-conflict/identity/README.md) run independently of Civ4. There are no DLL, asset, schema or build configuration changes here.

## Data contract

The historical key is the **ordered pair of assigned personalities** of the two representative team leaders. The archive uniquely identifies a vote by `(game_id, agent_type, target_type)`. Character conflicts use each team member's actual leader type. The same string can have different meanings in these two contexts.

| Input | Aqasha | Nerath | Where it belongs |
| --- | --- | --- | --- |
| Legacy personality key | `LEADER_AQASHA` | `LEADER_NERATH` | Historical resolver only |
| Original variant | `LEADERPERSONALITY_AQASHA` | `LEADERPERSONALITY_NERATH` | New memory keys and observations |
| Authored character | `LEADER_AQASHA` | `LEADER_NERATH` | FIRE and ICE, +8 each way |

The [original split](https://github.com/SuperXANA/MLPCiv/blob/3127e5caf0231a839956b6d6efe51d76aada77d6/docs/leader-personality-migration.md) preserved each leader's AI as one named personality. [Leader pools](https://github.com/SuperXANA/MLPCiv/blob/3127e5caf0231a839956b6d6efe51d76aada77d6/Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml) identify the original destinations. [Personality definitions](https://github.com/SuperXANA/MLPCiv/blob/3127e5caf0231a839956b6d6efe51d76aada77d6/Assets/XML/Civilizations/CIV4LeaderPersonalityInfos.xml) verify them. Freeze that mapping once. In the later [variant loader](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/CvInfo_Civilization.cpp#L1030-L1035), the default is the first entry. Authors can change that entry without changing any old personality's identity.

Use the [145 explicit links](../tests/uwai-conflict/identity/original_personalities.tsv) only for histories from this split. Confirm provenance separately when importing another mod's data. Version 1 has no provenance column. This experiment neither combines archive scopes nor blends the roster.

## C++03 lookup and observation

Start from [the conflict branch at 88aa131](https://github.com/SuperXANA/AdvCiv/commit/88aa131b4c817e7c5e98d4a7ae799a80f53f58b8) and the independent [variant interface at eb294d1](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/CvPlayer.h#L895-L897). The store's SQL and arithmetic match [the December 11 prototype](https://github.com/SuperXANA/AdvCiv/commit/1dda58fe5fd9069c1daae040ab476029b05d7218).

In [RememberedConflictGame.h](../CvGameCoreDLL/RememberedConflictGame.h) and [its implementation](../CvGameCoreDLL/RememberedConflictGame.cpp), change both parameters of `utility` and both local personality enums in `personalities` to `LeaderPersonalityTypes`. Retain the existing checks for different major teams and valid representative player IDs. Use the same conversion for lookup and capture. The following snippets assume the variant branch's narrow XML type strings.

```cpp
static bool activeKey(LeaderPersonalityTypes eType, std::string& out)
{
    out.clear();
    if (eType == NO_LEADERPERSONALITY || eType < 0 ||
            eType >= GC.getNumLeaderPersonalityInfos())
        return false;
    TCHAR const* szType = GC.getInfo(eType).getType();
    if (szType == NULL || szType[0] == '\0')
        return false;
    out.assign(szType);
    return true;
}

int RememberedConflictGame::utility(LeaderPersonalityTypes eAgent,
        LeaderPersonalityTypes eTarget) const
{
    Pair key;
    if (m_history.empty() || !activeKey(eAgent, key.first) ||
            !activeKey(eTarget, key.second))
        return 0;
    RememberedConflictStore::Snapshot::const_iterator it = m_history.find(key);
    return it == m_history.end() ? 0 : it->second;
}
```

In the capture helper, call `activeKey(GET_PLAYER(eFirst).getPersonalityType(), out.first)` and the corresponding call for `eSecond`. Fail the pair if either call fails. A fallback assignment after a missing saved ID needs a separate provenance check before these calls. A valid enum alone cannot distinguish that fallback.

- Keep [WarUtilityAspect.cpp](../CvGameCoreDLL/WarUtilityAspect.cpp#L168-L194) split. Memory uses the representatives' `getPersonalityType()`. Lore uses `getLeaderType()` on every cross-team member pair. Never pass [MultiversalConflictData](../CvGameCoreDLL/MultiversalConflictData.cpp) through the alias table.
- Random Personalities already selects and saves the assignment in [CvPlayer.cpp](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/CvPlayer.cpp#L639-L758). Use the result once. Do not reroll, sample the pool, multiply evidence by XML weight or infer the visible leader. Two characters using one personality share the same history. Distinct teams may legitimately form a P → P key.
- Preserve `selectPlan` attribution and the personality equality check at declaration. An intervening reassignment must not credit an unrelated personality. Keep [WarEvaluator's base count](../CvGameCoreDLL/WarEvaluator.cpp#L373-L383) ahead of both custom aspects. Store the original base utility only.
- Keep the existing per-game calculation. Average eligible signed declaration utilities for the direction, round once and clamp to ±50. Peace after contact contributes a real zero. Unknown war utility and no contact contribute no vote.

## Resolve before averaging

Build a validated map of exact text keys after XML registration. Follow approved one-to-one rename chains to a live terminal. Validate the destination's enum bounds **and** exact `GC.getInfo(eType).getType()` spelling after `GC.getInfoTypeForString`. The registry shares indices between info classes. Reject an ambiguous map as a unit. Keep unmatched tokens dormant and log them for review. If removal is permanent, reserve the old ID indefinitely.

For alias reads, change [loadSnapshot](../CvGameCoreDLL/RememberedConflictStore.cpp) to retain the game ID until each vote is resolved. One possible SQLite 3.7.5 query is

```sql
SELECT game_id, agent_type, target_type, score
FROM rc_scores
WHERE game_id <> ?
ORDER BY game_id, agent_type, target_type
```

Stream a single game at a time. Resolve both endpoints before insertion. An example C++03 check for the current game's temporary map follows.

```cpp
typedef RememberedConflictStore::Pair Key;
typedef std::map<Key, int> Votes;

static bool addVote(Votes& votes, Key const& key, int score)
{
    if (key.first.empty() || key.second.empty() || score < -50 || score > 50)
        return false;
    std::pair<Votes::iterator, bool> r =
            votes.insert(std::make_pair(key, score));
    return r.second || r.first->second == score;
}
```

On a conflicting value, return false and discard the provisional snapshot. At each game boundary, and once more after the final row, flush at most one vote per resolved pair into checked `SignedWide` sums and counts. Check additions before performing them. Preserve SQLite integer type checks and final `SQLITE_DONE`. Swap in the completed snapshot only after all checks pass. Aggregating raw spellings first loses the game IDs needed to detect overlap. `SUM(DISTINCT score)` would also discard equal scores from different games.

**Optional parent evidence.** Apply a single explicit donor-pair rule to the current game's direct votes before flushing. Limit it to a frozen set of completed game IDs. Require a matching direct `ParentPersonality` for each substituted endpoint. Use only the unmodified direct votes as donors. Direct observations, including zero, take precedence. Suppress fallback after a known unscored fight in either direction. Use a consistent read transaction for scores and war markers. The [variant XML loader](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/CvXMLLoadUtilitySet.cpp#L1289-L1317) copies behavior fields. It makes no historical claim. Seed only on fresh snapshots and never write donated votes back.

**After a physical migration**, the existing exact-key `SUM(score), COUNT(*)` query remains valid for a canonical archive without seeding. Continue to resolve imports and old saves. The offline writer uses `BEGIN IMMEDIATE`, validates all votes, replaces only obsolete score keys and updates both personality columns in `rc_wars`. It compares scores, game IDs and every event field before commit. Failure rolls back. Keep `user_version=1` for this unchanged schema. Keep `finishGame`'s first-completion gate on `rc_games`, including games with no votes.

In either mode keep `weightedUtility` and `roundedRatio` unchanged. For N eligible scores, use W clamped to 0–100 and evaluate `clamp(round(W × sum / (100 × N)), -10, +10)`. Signed ties round away from zero. No games gives zero. Apply W once. Do not average rounded utilities.

## Saves and version boundaries

The two stream counters are independent. [The variant player's reader](https://github.com/SuperXANA/AdvCiv/blob/eb294d19c3fa6dfeca0c2ddbb86759bc7997226a/CvGameCoreDLL/CvPlayer.cpp#L14172-L14249) has fallback behavior for gameplay. Keep the original token or an unresolved flag before fallback so a replacement never receives someone else's memories.

| Stream | Stored field | Integration action |
| --- | --- | --- |
| CvPlayer below 24, including the conflict branch's 23 | Assigned leader ordinal | Require the original runtime leader order excluding defaults. Translate the assigned leader ID through the frozen split. |
| CvPlayer 24 | Personality ordinal | Require the original runtime personality order excluding defaults. |
| CvPlayer 25 | Personality type string | Resolve approved renames and validate the live canonical type. No ordinal guess. |
| CvGame below 29 | No complete war-memory block | Remain neutral with no partial publication. |
| CvGame 29 | Frozen history, contacts, plans, events and publication state | Resolve strings on both ends of every pair. Preserve all values and the existing wire order. |

An unavailable source order cannot be reconstructed from a reordered registry or the sorted TSV. If an active assignment cannot be established, quarantine local history and publication for that load. Retain the underlying save for recovery. Never substitute slot zero or a character's current first variant as historical proof.

In [CvGame::read](../CvGameCoreDLL/CvGame.cpp#L9155-L9157) keep the v29 gate. Decode [RememberedConflictGame::read](../CvGameCoreDLL/RememberedConflictGame.cpp) into temporaries before any map insertion can overwrite an alias. Preserve already weighted history verbatim, including signs. Keep contact flags, plan team keys and goals, base utilities, event order, evaluation and declaration turns, nullable utility semantics, the game ID and both publication flags. Collapse equal duplicate map values. Reject contradictory values and never merge separate events.

Loading cannot consult today's scores, reapply W or apply a new inheritance rule. Consume the whole stream even when disabling the local feature. Defer the current closed-but-unpublished `finish()` retry until the block and relevant player assignments have been validated. A published game stays published. Network, PBEM, hotseat and Pitboss remain free of local history. Preserve XML lore in all modes. Revisit the version gate if adding fields to the wire format.

The [decoded-field fixtures](../tests/uwai-conflict/identity/test_saved_state.py) exercise this translation. The snippets are review material for MSVC 7.1, without a compiled or binary-save compatibility claim.
