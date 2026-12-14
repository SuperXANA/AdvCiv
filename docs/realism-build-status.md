# Realism System: build status of this branch

## Last verified build

| | |
|---|---|
| Buildkite build | [advciv #25](https://buildkite.com/xana/advciv/builds/25), passed 2026-12-14 |
| Built commit | `479a9beaa9982976044e093f0746c6988f2dab0e` (branch `RealismOnly-ClaudeAI`) |
| Compiler | MSVC 7.1 (`_MSC_VER` 1310), configurations Release and Debug |
| Errors / warnings | none in either configuration (`JustErrors.log` and `JustWarnings.log` empty) |
| Source check | `source-hashes.diff` empty: compiled tree = base + feature overlay |

Pins in `.buildkite/dll/pins.env` at that commit:

- base `5970334b64a875b5cdb370c94fc9a98db4eacda6` (branch `1.14`)
- feature `4ed3ff8acd` ("Realism System, second draft")
- workflow `4cc3b9f4bdae2b97d387f97e6e7c9e5c65c5ef1f` (branch `dll-build`)

Earlier: build #24 compiled the first draft (commit `f0bd9879b0`, feature
`cc9c5f3cad`) equally cleanly. The first draft used locality-sensitive hashing,
a game-wide memory pool, emotions and scenes; the second draft removed them.

## What the second draft is

All edits are bracketed by `// XANA: 05-02-2026 Realism System ...`.

- Attitude is unchanged (the short-term feeling).
- Bond (`AmityTypes`): the attitude averaged over a long time.
- Trust (`TrustLevelTypes`): what a leader expects of a player, from that
  leader's memories of the player's deeds. A deed counts more if it is vivid,
  more if things stood then as they do now, twice if it is bad.
- Trust and bond can shift the attitude that a decision acts upon by one level
  (`CvPlayerAI::AI_getEffectiveAttitude`), with hysteresis. Used in
  `AI_bonusTrade`, `AI_stopTradingTrade`, `AI_civicTrade`, `AI_religionTrade`,
  the help/tribute branch of `AI_considerOffer` and `AI_refuseToTalkTurns`.
- Every rise of a memory count enters through `CvPlayerAI::AI_setMemoryCount`.
- The attitude hover shows a "Trust: level - deed" line; debug mode adds the
  values.
- `REALISM_DIPLO_MODE` (optional GlobalDefines entry): 0 off, 1 record only,
  2 active (default when absent).
- Saved with `CvPlayerAI` (save flag 23). `CvGame` and `CvGlobals` are as in 1.14.

## What this does and does not show

- Shown: the code compiles and links on AdvCiv 1.14.
- Shown separately by `Tools/RealismSim/run.sh`: the logic behaves as intended
  in a mock game world with invented leader values.
- Not shown: anything in a running game. Recording of deeds, the trust line in
  the hover, save/load and the decision hooks have not been tested in Civ4, and
  the constants have not been tuned against the real LeaderHead XML.

## Known gaps

- War and peace planning (UWAI) does not consult trust.
- The trust reason cannot name a third party ("your friend Alexander"); the
  memory event does not carry it.
- The frame of the trust line and five reasons are hardcoded English.
- Saves made with the build #24 DLL do not load (same save flag, new layout).

## Relation to the other branches

- `RealisticAIDecisions-ClaudeAI` holds the first draft on top of the
  Reputation System and Faction Alignment work. It does not compile
  (build #23): the first errors are in the Reputation System declarations in
  `CvInfo_Civilization.h`. Its `CvGame.cpp` also predates 1.14 (save flag 27).
- This branch has neither of those systems.

## Building a later commit

1. Commit the source change (tagged edits in `CvGameCoreDLL`).
2. Set `FEATURE_COMMIT_SHA` in `.buildkite/dll/pins.env` to that commit's full
   SHA and commit only the pin. `.buildkite` must otherwise stay identical to
   the workflow commit.
3. Push without `[skip-ci]`. The build checks that the checked-out
   `CvGameCoreDLL` equals the base tree with the feature commit's files laid
   over it, so the pin commit itself must not change any source file.
