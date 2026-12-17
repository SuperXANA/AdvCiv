# Realism System build status

## Last verified build

[Buildkite #41](https://buildkite.com/xana/advciv/builds/41) passed on
December 17, 2026. Release and Debug both compiled and linked the diplomatic
hover with MSVC 7.1 (`_MSC_VER` 1310). Both source manifests matched the
pinned sources. Both configurations produced empty source diffs, warning
logs and error logs.

| Revision | SHA |
| --- | --- |
| Assembly on `RealismOnly-ChatGPT` | `336a8f82e35a6b18ce3c0c18b1a5b551fd63a269` |
| AdvCiv 1.14 | `5970334b64a875b5cdb370c94fc9a98db4eacda6` |
| Feature | `0f3cf126c384d84e97b15da425680338526f71f7` |
| Workflow | `4cc3b9f4bdae2b97d387f97e6e7c9e5c65c5ef1f` |

Deploy the [hover text](../Assets/XML/Text/CIV4GameText_Realism.xml) and
[Python diplomacy screen](../Assets/Python/CvDiplomacy.py) with this DLL.
The [offline hover tests](../Tools/RealismHover/README.md) passed 1,403
renders and caught eight deliberately introduced defects. The XML contains
51 keys in five languages. Civ4 text loading, in-game rendering, translations
and the live diplomacy screen still need gameplay verification.

## Python diplomacy verification

[Buildkite #39](https://buildkite.com/xana/advciv/builds/39) passed on
December 17, 2026. Both Release and Debug compiled and linked with MSVC 7.1
(`_MSC_VER` 1310). The compiled source manifests matched the pinned tree,
including all three CyPlayer files. Both configurations produced empty
source diffs, error logs and warning logs.

| Revision | SHA |
| --- | --- |
| Assembly on `RealismOnly-ChatGPT` | `fb396004c895075d0567b9a24e2a7df2ea94d11b` |
| AdvCiv 1.14 | `5970334b64a875b5cdb370c94fc9a98db4eacda6` |
| Feature | `5aa1d3c4e20ccb1a42355548c57e6cc1357c43a3` |
| Workflow | `4cc3b9f4bdae2b97d387f97e6e7c9e5c65c5ef1f` |

Deploy the [updated Python screen](../Assets/Python/CvDiplomacy.py) with
the matching DLL. The [diplomacy regression](../Tools/RealismSim/README.md#diplomacy-options)
passed 720 button cases per mode plus wartime, team and vassal tribute checks.
The offline fixture uses mock game objects. Loading the bindings and operating
the screen inside Civ4 remain unverified.

## Diplomatic surprise verification

[Buildkite #38](https://buildkite.com/xana/advciv/builds/38) passed on
December 16, 2026 Eastern time (04:37 UTC on December 17). Both Release and
Debug compiled and linked with MSVC 7.1 (`_MSC_VER` 1310). The two provenance
reports verified the pinned tree. Both source diffs, warning logs and error
logs were empty.

| Revision | SHA |
| --- | --- |
| Assembly on `RealismOnly-ChatGPT` | `c0f9cb9e319601b6d0509520803c899c3d370f3a` |
| AdvCiv 1.14 | `5970334b64a875b5cdb370c94fc9a98db4eacda6` |
| Feature | `38cdaafbc3df71f2efb9af441a50ab99d46fcc5c` |
| Workflow | `4cc3b9f4bdae2b97d387f97e6e7c9e5c65c5ef1f` |

This includes the preceding plea-eligibility change and the
[diplomatic surprise correction](realism-surprise-timing.md). RealismSim
passed the existing suite and 24 new timing cases per observer for Aqasha,
Nerath and Rusa Imperio. The new cases use selected MLPCiv XML fields,
the extracted memory setter and an in-memory save stream. Civ4 gameplay,
live XML loading and native save round trips remain unverified.

## Help and tribute verification

[Buildkite #37](https://buildkite.com/xana/advciv/builds/37) passed on
December 16, 2026 Eastern time at `1431ac418bc4808d0de25282bbfb630819f818a4`.
Its feature pin was `c8f16bdb9607bc9999c35c2495798eebc2baa912`, with the same
base and workflow as #38. Both configurations used MSVC 7.1, matched the
pinned source manifest and had empty warning and error logs.

The [offer audit and decision matrix](realism-offers.md) explain the change
to the genuine-attitude check. The offline fixture passed against both DLL
source revisions. Modes 0 and 1 matched 1.14 on all 16,500 cases per mode.

## Adaptive memory verification

| | |
|---|---|
| Buildkite build | [advciv #27](https://buildkite.com/xana/advciv/builds/27), passed 2026-12-15 UTC |
| Built commit | `969b516e05548bc4fe08f4c7eb670e19a7edf444` (branch `RealismOnly-ChatGPT`) |
| Compiler | MSVC 7.1 (`_MSC_VER` 1310), configurations Release and Debug |
| Errors / warnings | none in either configuration (`JustErrors.log` and `JustWarnings.log` empty) |
| Source check | `source-hashes.diff` empty: compiled tree = base + feature overlay |

Pins in `.buildkite/dll/pins.env` at that commit:

- base `5970334b64a875b5cdb370c94fc9a98db4eacda6` (branch `1.14`)
- feature `70ce2e9e6c23cb76600f9772eb898eea0b5e4fe3` (adaptive memory)
- workflow `4cc3b9f4bdae2b97d387f97e6e7c9e5c65c5ef1f` (branch `dll-build`)

This branch extends the second draft verified by
[build #25](https://buildkite.com/xana/advciv/builds/25) on `RealismOnly-ClaudeAI`
at `479a9beaa9982976044e093f0746c6988f2dab0e`. The two builds use the same
baseline and workflow. Build #27 changed only the feature pin in the final
assembly commit.

Build #24 compiled the first draft (commit `f0bd9879b0`, feature
`cc9c5f3cad`) equally cleanly. The first draft used locality-sensitive hashing,
a game-wide memory pool, emotions and scenes; the second draft removed them.

## Adaptive memory

Every ten turns, each observer counts its living, known major contacts on
other teams. The pool starts at 256, grows to 24 records per contact when that
is larger, and stops at 384. After fading, each contact gets up to four of
its strongest remaining deeds. The remaining slots go to the strongest deeds
across all subjects. New events can exceed the budget between sweeps.

[The tuning table](../Tools/RealismSim/README.md#adaptive-diplomatic-memory)
describes the optional settings in
[AI_Variables_GlobalDefines.xml](../Assets/XML/AI_Variables_GlobalDefines.xml).
The save layout and relative influence of positive and negative deeds are
unchanged from build #25. Large sums use an equivalent bounded calculation
to avoid overflowing the multiplication before the trust target is normalized.

The local RealismSim tests covered missing, zero and overridden defines,
staggered sweeps, a crowded rivalry and quiet friendship, expiration, ordering,
slot reset, save round trips and large totals. The mock uses its own fixed-point
arithmetic. Civ4 gameplay and in-game XML loading remain unverified.

## What the second draft is

The second draft uses the 05-02-2026 XANA markers. Adaptive DLL and XML edits
use the 12-15-2026 XANA markers.

- Attitude is unchanged (the short-term feeling).
- Bond (`AmityTypes`): the attitude averaged over a long time.
- Trust (`TrustLevelTypes`): what a leader expects of a player, from that
  leader's memories of the player's deeds. A deed counts more if it is vivid,
  more if things stood then as they do now, twice if it is bad.
- Trust and bond can shift the attitude that a decision acts upon by one level
  (`CvPlayerAI::AI_getEffectiveAttitude`), with hysteresis. Used in
  `AI_bonusTrade`, `AI_stopTradingTrade`, `AI_civicTrade`, `AI_religionTrade`,
  and the help/tribute branch of `AI_considerOffer`. Current trust also scales
  eligible aid limits and the fallback wait in `AI_refuseToTalkTurns`.
- Every rise of a memory count enters through `CvPlayerAI::AI_setMemoryCount`.
- The hover separates current trust, the long-term bond, the predicted
  direction and its strongest supporting deed. It compares actual categories
  after clamping and distinguishes numerical effects. Debug adds the values.
- `REALISM_DIPLO_MODE` (optional GlobalDefines entry): 0 off, 1 record only,
  2 active (default when absent).
- Saved with `CvPlayerAI` (save flag 23). `CvGame` and `CvGlobals` are as in 1.14.

## What this does and does not show

- Shown: the code compiles and links on AdvCiv 1.14.
- Shown separately by `Tools/RealismSim/run.sh`: the logic behaves as intended
  in a mock game world with synthetic leaders and selected MLPCiv inputs.
- Not shown: anything in a running game. Recording of deeds, the trust line in
  the hover, save/load and the decision hooks have not been tested in Civ4, and
  the constants have not been tuned against the real LeaderHead XML.

## Known gaps

- War and peace planning (UWAI) does not consult trust.
- The trust reason cannot name a third party ("your friend Alexander"); the
  memory event does not carry it.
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
