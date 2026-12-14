# Realism System: build status of this branch

## Last verified build

| | |
|---|---|
| Buildkite build | [advciv #24](https://buildkite.com/xana/advciv/builds/24), passed 2026-12-14 |
| Built commit | `f0bd9879b0021236937421f6391de7d143fa2a52` (branch `RealismOnly-ClaudeAI`) |
| Compiler | MSVC 7.1 (`_MSC_VER` 1310), configurations Release and Debug |
| Errors / warnings | none in either configuration (`JustErrors.log` and `JustWarnings.log` empty) |
| Source check | `source-hashes.diff` empty: compiled tree = base + feature overlay |

Pins in `.buildkite/dll/pins.env` at that commit:

- base `5970334b64a875b5cdb370c94fc9a98db4eacda6` (branch `1.14`)
- feature `cc9c5f3cad` (first commit of this branch: the Realism System edits on
  plain 1.14 sources, plus `Tools/RealismSim`)
- workflow `4cc3b9f4bdae2b97d387f97e6e7c9e5c65c5ef1f` (branch `dll-build`)

## What this does and does not show

- Shown: the Realism System code (all edits bracketed by
  `// XANA: 05-02-2026 Realism System ...`) compiles and links on AdvCiv 1.14.
- Shown separately by `Tools/RealismSim/run.sh`: the memory, trust, amity,
  emotion and hidden-channel logic behaves as intended in a mock game world.
- Not shown: anything in a running game. Recording of events, the debug-mode
  readout in the attitude hover, save/load and the decision hooks have not been
  tested in Civ4 yet.

## Relation to the other branches

- `RealisticAIDecisions-ClaudeAI` holds the same Realism System code on top of
  the Reputation System and Faction Alignment work. It does not compile
  (build #23): the first errors are in the Reputation System declarations in
  `CvInfo_Civilization.h`. Its `CvGame.cpp` also predates 1.14 (save flag 27).
- Differences here: the long-term bond does not use reputation attitudes, and
  the `CvGame` save flag is 29 because 1.14 already uses 28.

## Building a later commit

1. Commit the source change (tagged edits in `CvGameCoreDLL`).
2. Set `FEATURE_COMMIT_SHA` in `.buildkite/dll/pins.env` to that commit's full
   SHA and commit only the pin. `.buildkite` must otherwise stay identical to
   the workflow commit.
3. Push without `[skip-ci]`. The build checks that the checked-out
   `CvGameCoreDLL` equals the base tree with the feature commit's files laid
   over it, so the pin commit itself must not change any source file.
