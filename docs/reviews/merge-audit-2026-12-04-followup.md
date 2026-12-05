# AdvCiv merge audit follow-up — 2026-12-04

Continues [`e5b1275`](https://github.com/SuperXANA/AdvCiv/commit/e5b1275f1ea842a35461bf9d368759a2f686c9a2). Pins AdvCiv [`1.14` at `5970334`](https://github.com/SuperXANA/AdvCiv/commit/5970334b64a875b5cdb370c94fc9a98db4eacda6) and [`dll-build` at `6097419`](https://github.com/SuperXANA/AdvCiv/commit/60974194bd02d49e9acd81d31e6d929d921fcb6c). The inventoried AdvCiv and related MLPCiv sources were compared to the previous audit before any publication. No user-owned ref changed in this pass.

| Branch or feature | Reviewed source and disposition |
|---|---|
| `LeaderPersonalityVariantSystem` and `LeaderPersonalityVariantSystem-ChatGPT` | [`092fc12`](https://github.com/SuperXANA/AdvCiv/commit/092fc12eae758bed5cd49c683a00080beeb74c93) is the read-only source. Published the isolated [weight correction `aef3b21`](https://github.com/SuperXANA/AdvCiv/commit/aef3b2191c70383e950d3919869c8037f56bd829), [typed XML correction `bbbb0bc`](https://github.com/SuperXANA/AdvCiv/commit/bbbb0bcad592de23b8d5645b4697380cd17a8dd9), and [exact validation commit `4abfc22`](https://github.com/SuperXANA/AdvCiv/commit/4abfc2264de6ffb1440692aa931cda721a9e4f0e). Transfer only the targeted corrections, not the validation workflow. Live-game gates remain. |
| `23d7857` on `PyEquusOptionsReconciled-ChatGPT` | A two-parent integration of [`1aa16a5`](https://github.com/SuperXANA/MLPCiv/commit/1aa16a55d46ad80abe4cf1c0c743cc7f75f1e70d) and [`e3f823a`](https://github.com/SuperXANA/MLPCiv/commit/e3f823ab4affd35621c9dadafb1bdda912c34281) above [`PyEquusExpandedMap` `d04d918`](https://github.com/SuperXANA/MLPCiv/commit/d04d918ff7da846145e23025b95aa3472784b34a). Older Starting Ages work is incorporated. No new map publication. |
| `PlotTimerDraft-ChatGPT` | The remote no longer has this ref. Its last head [`9e711e2`](https://github.com/SuperXANA/AdvCiv/commit/9e711e23c7b6c44481046c750129f34a316b4495) is an ancestor of the active World Fade [commit `9df8eca`](https://github.com/SuperXANA/AdvCiv/commit/9df8ecae4eb541162a90550e88620e824fe5187c). Safe to ignore and do not recreate. |

## Merge issues

| Location | Failure mode and disposition |
|---|---|
| [`CvPlayer::changePersonalityType`, original lines 685–738](https://github.com/SuperXANA/AdvCiv/blob/092fc12eae758bed5cd49c683a00080beeb74c93/CvGameCoreDLL/CvPlayer.cpp#L685-L738) and [`CvRandom.h`, lines 17–36](https://github.com/SuperXANA/AdvCiv/blob/092fc12eae758bed5cd49c683a00080beeb74c93/CvGameCoreDLL/CvRandom.h#L17-L36) | Unchecked products and sums can overflow before selection. An eligible pool of 65,536 narrows to a zero RNG bound. The [corrected chooser](https://github.com/SuperXANA/AdvCiv/blob/aef3b2191c70383e950d3919869c8037f56bd829/CvGameCoreDLL/CvPlayer.cpp#L685-L755) preserves valid rolls and singleton selection. An oversized multi-choice pool asserts and falls back to the leader’s declared default without drawing. |
| [`CvLeaderHeadInfo::read`, original lines 1202–1224](https://github.com/SuperXANA/AdvCiv/blob/092fc12eae758bed5cd49c683a00080beeb74c93/CvGameCoreDLL/CvInfo_Civilization.cpp#L1202-L1224) and [`readPass2`, lines 1266–1293](https://github.com/SuperXANA/AdvCiv/blob/092fc12eae758bed5cd49c683a00080beeb74c93/CvGameCoreDLL/CvInfo_Civilization.cpp#L1266-L1293) | `TRAIT_AGGRESSIVE` was accepted as Alexander because their IDs are both 1 in their respective info classes. The [type check](https://github.com/SuperXANA/AdvCiv/blob/bbbb0bcad592de23b8d5645b4697380cd17a8dd9/CvGameCoreDLL/CvInfo_Civilization.cpp#L1206-L1227) confirms the original key matches the target entry and rejects wrong-category keys without changing valid forward references, zero leader weights, or recovery. |
| [`Equus.py`, lines 25–39](https://github.com/SuperXANA/MLPCiv/blob/23d785755f8c4b75be5cff4e8cdb4c4d39ae012b/PrivateMaps/Equus.py#L25-L39) and [254–273](https://github.com/SuperXANA/MLPCiv/blob/23d785755f8c4b75be5cff4e8cdb4c4d39ae012b/PrivateMaps/Equus.py#L254-L273) | The combined map reserves 3 for World Age and 4 for Landmass Engine. A missing or invalid slot falls back to Harmony or Painted atlas, respectively. Fresh games default to HintedWorld. An old HintedWorld-only setup has a conflicting meaning for slot 3, so use a fresh setup for the combined revision. |

## Verification

The extracted actual chooser passed a strict C++03 regression with exceptions disabled and UBSan. The original passed the valid control and failed each of the four isolated boundary controls. The extracted XML code passed six cases under the same constraints. The original passed two valid controls and failed four malformed-key cases.

The preceding [weight-only validation](https://github.com/SuperXANA/AdvCiv/actions/runs/47471310898) tested `4651a54d7a3f656b650b607c366706c4b0da7726`. It does not stand in for the combined result below.

[Native MSVC 7.1 run 47471938898](https://github.com/SuperXANA/AdvCiv/actions/runs/47471938898), attempt 1, tested `4abfc2264de6ffb1440692aa931cda721a9e4f0e`. Actions conclusion `success`.

| Configuration | Actual MSBuild log and artifact evidence |
|---|---|
| Release | Build succeeded. 0 Warning(s) 0 Error(s) · [DLL archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47471938898/artifacts/15912221772) · [source hashes](https://github.com/SuperXANA/AdvCiv/actions/runs/47471938898/artifacts/15912511182) · verified PE32 x86 DLL, SHA-256 `76ff364e99fa2fd3b78478a58a484aaa4c4c4847d56b9b9cadc138722924bbc3` |
| Debug | Build succeeded. 0 Warning(s) 0 Error(s) · [DLL archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47471938898/artifacts/15912381919) · [source hashes](https://github.com/SuperXANA/AdvCiv/actions/runs/47471938898/artifacts/15912785802) · verified PE32 x86 DLL, SHA-256 `411873e45f7dcc6002fec2c74e71d0f9884a3543beba3fb61a616ffebfbb385f` |

Both source manifests matched all 349 root compile inputs. Builder checksums matched the downloaded DLLs and Build.log files, and the Debug archive contained the PDB.

The combined map ran 198 generation cases in CPython 2.4.6 with Civ stubs and passed three focused Python 3 tests. All four [install manifest](https://github.com/SuperXANA/MLPCiv/blob/23d785755f8c4b75be5cff4e8cdb4c4d39ae012b/docs/Equus_World_Fade_Install.json) hashes match. Neither host tests nor a DLL build demonstrate live-game behavior. Run the [fresh Civ IV smoke and save/reload checklist](https://github.com/SuperXANA/MLPCiv/blob/23d785755f8c4b75be5cff4e8cdb4c4d39ae012b/docs/Equus_Runtime_Verification.md#L355) before broad transfer.

## Standalone personality save check

The pinned 1.14 writer uses player flag 23. The independent personality reader takes the old stored leader-based personality integer, converts it to that assigned leader’s first variant for flags below 24, and leaves the following fields in the same place. It does not use the visible leader or reroll. Its own writer uses flag 24. Source supports the conversion, but it has not been exercised in Civ IV. [1.14 writer](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvPlayer.cpp#L14739) · [Personality reader](https://github.com/SuperXANA/AdvCiv/blob/092fc12eae758bed5cd49c683a00080beeb74c93/CvGameCoreDLL/CvPlayer.cpp#L14310-L14325) · [Personality writer](https://github.com/SuperXANA/AdvCiv/blob/092fc12eae758bed5cd49c683a00080beeb74c93/CvGameCoreDLL/CvPlayer.cpp#L14831-L14837)

- Load a pinned 1.14 flag-23 save with Random Personalities off and Pericles alive. Baseline leader index 35 maps to feature personality index 36, so a direct cast cannot pass this case.
- Load a flag-23 save with Random Personalities on and a live player whose stored personality leader differs from their visible leader. Preserve the visible leader and convert the assigned one to its first variant without rerolling.
- Start fresh with Random Personalities off and on. Capture a nondefault variant such as Alexander Statesman, save under flag 24, reload and confirm the same canonical personality, representative game state and a successful end turn.

Use matching DLL and XML for each installation. This tests only the independent personality feature. It does not establish compatibility with saves made by separate branches that reuse the same CvPlayer flag.
