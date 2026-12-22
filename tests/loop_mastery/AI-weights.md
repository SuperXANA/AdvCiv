# How an unfinished mastery route could affect AI weights

The current game can enable a victory even when a leader assigns it zero
weight. The converse is also possible. AI strategy filters can exclude an
enabled victory. Preserve those distinctions in the history.

## Evidence

[AdvCiv at 9b2166f, CvPlayerAI.cpp lines 24937–25038](https://github.com/SuperXANA/AdvCiv/blob/9b2166f7c6e5221bfb5924fdacd8c3723341b568/CvGameCoreDLL/CvPlayerAI.cpp#L24937-L25038)
assigns nonnegative personality weights to five recognized strategies,
subject to game and strategy checks. Humans have a nominal 30 for each
recognized strategy. Invalid entries become -1. The normal update returns
when the valid total or the invalid total is zero. Otherwise, each valid
weight w gains floor(invalid total × w / valid total). Rounding can discard
points. A zero cannot gain any.

[MLPCiv at 9faacb1, Aqasha](https://github.com/SuperXANA/MLPCiv/blob/9faacb174ee127e6a40f88159a49e1a9b86d2a2d/Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml#L2163-L2167)
starts with 65 Culture, 0 Space, 15 Conquest, 50 Domination and 10 Diplomacy.
Consider four earned routes in a five-route Season, including Conquest.
The table isolates the Space calculation under hypothetical AI strategy masks.
A game missing required settings is ineligible and receives no bonus at all.

| Valid strategies in this test | Ordinary Conquest | Ordinary Space | Space with optional bonus |
| --- | ---: | ---: | ---: |
| All five | 15 | 0 | 24 |
| Conquest and Space | 140 | 0 | 24 |
| Space only | -1 | 0 | 24 |
| Conquest only | 140 | -1 | -1 |

With only Space valid, supplying even weight 1 *before* redistribution
would send the whole 140-point invalid pool to Space and produce 141.
Adding 24 afterwards bounds the nudge.

[Space staging, lines 24332–24490](https://github.com/SuperXANA/AdvCiv/blob/9b2166f7c6e5221bfb5924fdacd8c3723341b568/CvGameCoreDLL/CvPlayerAI.cpp#L24332-L24490)
rejects negative values, then considers project progress, production, rivals
and strategy randomness. Weight zero can still lead to Space. The early
push reads the raw personality weight again at line 24460. A change to
the cached weight alone misses that path. If enabled, apply the same
helper once to that raw input and once to the ordinary cached weight
at the respective points of use. Keep its direct personality read when
inactive. Preserve all production, timing, and eligibility checks.
The [Culture countdown](https://github.com/SuperXANA/AdvCiv/blob/9b2166f7c6e5221bfb5924fdacd8c3723341b568/CvGameCoreDLL/CvPlayerAI.cpp#L24299-L24305)
also reads raw personality. Leave this specific timing term alone unless
changing it is a separate design decision.

## Optional policy for a future AI consumer

Keep the seed independent of strategy changes. With the option on, look
up the enrolled profile in its frozen Season. A leader summary alone
cannot establish eligibility. Personality supplies baseline preferences. For a validated fixed set of n requirements and d distinct
earned requirements, add the following to each missing, currently valid
strategy only when 0 < d < n.

    floor(24 × d / ((n - 1) × (n - d)))

For n = 5, the bonuses for d = 0 through 4 are 0, 1, 4, 9 and 24.
The constant is experimental. This adds weight without claiming a
probability or forcing a choice. Resolve aliases and deduplicate first.
Never narrow n to this game's enabled subset. The proposed C++03 helper
is pure, can run after both ordinary early-return cases, and leaves
m_aiVictoryWeights itself unchanged.

```cpp
// active requires an opted-in AI and a complete, valid frozen seed.
// missing requires an eligible and unearned canonical strategy.
// Call with the original weight, never a value already adjusted.
static int masteryWeight(int weight, int n, int d, bool active,
                         bool missing, bool alreadyAwarded)
{
    if (!active || !missing || alreadyAwarded || weight < 0 ||
        weight >= 32767 || n <= 1 || n > 46341 || d <= 0 || d >= n)
        return weight;
    // With 32-bit int, the largest divisor is 46340 squared.
    const int bonus = (24 * d) / ((n - 1) * (n - d));
    return weight + (bonus < 32767 - weight ? bonus : 32767 - weight);
}
```

Cache canonical membership and counts once after seeding
or loading. Rebind when the leader changes. Keep SQL and random draws
out of turn-time getters. The ordinary cache is
[read](https://github.com/SuperXANA/AdvCiv/blob/9b2166f7c6e5221bfb5924fdacd8c3723341b568/CvGameCoreDLL/CvPlayerAI.cpp#L23070-L23072)
and [written](https://github.com/SuperXANA/AdvCiv/blob/9b2166f7c6e5221bfb5924fdacd8c3723341b568/CvGameCoreDLL/CvPlayerAI.cpp#L23244)
in saves. A pure accessor prevents repeated bonuses on reload or refresh.

Score and Time have no dedicated weight in this routine. Never grant a
bonus merely because a strategy weight happens to be zero.
[Game victory checks](https://github.com/SuperXANA/AdvCiv/blob/9b2166f7c6e5221bfb5924fdacd8c3723341b568/CvGameCoreDLL/CvGame.cpp#L9272-L9297)
also require a positive target score or a nonzero turn limit respectively.
An enabled flag establishes an opportunity under the archive definition,
without proving practical feasibility. Use an explicit series roster.

## Reproduce

Run `python3 check_weights.py` in this directory. Add
`--source /path/to/CvGameCoreDLL/CvPlayerAI.cpp` to compile the real
function with C++03 host stubs. In tests/loop_mastery, `--source` on its
own selects the repository copy. Use only trusted source.

The included CSV transcribes the five XML fields from the linked MLPCiv
revision for 144 of 146 leader records. It excludes LEADER_DEFAULTS and
LEADER_BARBARIAN. Of those 144, 85 have at least one zero. The respective
zero counts are 9, 18, 31, 25 and 8 in the CSV column order. All 4,608
combinations of these rows and 32 simulated validity masks matched
the extracted production redistribution routine under g++ -std=c++03.
97 nonempty cases had no positive strategy. These masks cover every combination. Gameplay frequencies can differ. The 30 additional checks include
the illustrative policy, inactive and completed series, invalid totals,
disabled and already-earned routes, and a short-range cap. The optional
policy tests run in Python. They do not assert that a DLL implements it.
