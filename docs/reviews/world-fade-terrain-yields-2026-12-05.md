# World Fade terrain-yield ownership and candidate scoring

Reviewed source [PlotChangeAxisWorldFade `f6b842eb567bc78a3449f53dbca30d9ed9a4f59d`](https://github.com/SuperXANA/AdvCiv/commit/f6b842eb567bc78a3449f53dbca30d9ed9a4f59d) and existing assistant head [`e477d1694d6954e27d370781496e7de4fa6ab1f4`](https://github.com/SuperXANA/AdvCiv/commit/e477d1694d6954e27d370781496e7de4fa6ab1f4). Both contain the same inherited terrain-yield entry and the two starting terrain normalization paths. Branches remain independent.

## WORLDFADE-20261205-TERRAIN-OWNERSHIP

[TerrainYieldChangeData::read](https://github.com/SuperXANA/AdvCiv/blob/e477d1694d6954e27d370781496e7de4fa6ab1f4/CvGameCoreDLL/CvXMLStructs.cpp#L27) initializes an array with either `SetYieldArray` or `InitList`. [CvGameplayMechanicInfo::read](https://github.com/SuperXANA/AdvCiv/blob/e477d1694d6954e27d370781496e7de4fa6ab1f4/CvGameCoreDLL/CvInfo_GameplayMechanic.cpp#L234) copies the temporary entry into a vector. Copies shared the raw pointer and [the vector clear](https://github.com/SuperXANA/AdvCiv/blob/e477d1694d6954e27d370781496e7de4fa6ab1f4/CvGameCoreDLL/CvInfo_GameplayMechanic.cpp#L23) never released the allocation. A destructor alone would leave the vector copy dangling after the temporary dies.

[Correction `beca997e1321d980516884f79dacd927da5c5223`](https://github.com/SuperXANA/AdvCiv/commit/beca997e1321d980516884f79dacd927da5c5223) adds C++03 deep copy, assignment and destruction. Null arrays stay null, populated copies own their values, and parser calls remain unchanged. In particular the existing `InitList` behavior for omitted and partial rereads still retains values already present.

## WORLDFADE-20261205-NORMALIZE-TERRAIN

In [CvGame::normalizeRemoveBadTerrain](https://github.com/SuperXANA/AdvCiv/blob/e477d1694d6954e27d370781496e7de4fa6ab1f4/CvGameCoreDLL/CvGame.cpp#L2044) and [normalizeAddGoodTerrain](https://github.com/SuperXANA/AdvCiv/blob/e477d1694d6954e27d370781496e7de4fa6ab1f4/CvGameCoreDLL/CvGame.cpp#L2330), candidate base yields were combined with the **old** terrain's civilization modifier. This could make a replacement pass when its actual yield would fail or hide a valid replacement.

[Correction `9008f67a7f26062a6d96ac3c4e3b865b949e1869`](https://github.com/SuperXANA/AdvCiv/commit/9008f67a7f26062a6d96ac3c4e3b865b949e1869) uses the replacement terrain's food/production modifiers when scoring candidates. Checks on the original plot still use the original terrain. Bonus/feature offsets, inland/river selection, target predicates, feature eligibility and the RNG path are unchanged.

## Focused verification

- `python3 tests/world-fade/check_terrain_yield_ownership.py`: strict C++03, exceptions disabled, ASan/UBSan. Actual entry and list-reader methods with a mock XML cursor; null and zeroed lists, partial/omitted rereads, copy and assignment, 64 vector entries with relocation and erase/clear. Counts non-null releases; the original failed the independent-copy assertion.
- `python3 tests/world-fade/check_normalization_yields.py`: 226 extracted-block C++03/UBSan cases with engine stand-ins. Corrected blocks had zero mismatches. Original had 64 removal and 32 addition mismatches, no control mismatches.
- Existing axis-default ownership fixture, 366 staged world-fade, 3,744 restoration, 1,975 temporary feature-variety cases, map lifecycle and timer-wrapper checks passed on unchanged source.

Actual installed game startup and XML are not covered by host fixtures. The inherited derived-cache lifecycle is separate: [CvPlayer::reset](https://github.com/SuperXANA/AdvCiv/blob/e477d1694d6954e27d370781496e7de4fa6ab1f4/CvGameCoreDLL/CvPlayer.cpp#L482) fills the cache before [its yield maps are reset](https://github.com/SuperXANA/AdvCiv/blob/e477d1694d6954e27d370781496e7de4fa6ab1f4/CvGameCoreDLL/CvPlayer.cpp#L547), and the current player read path does not reconstruct it after identities load. The existing [CvGame::onAllGameDataRead](https://github.com/SuperXANA/AdvCiv/blob/e477d1694d6954e27d370781496e7de4fa6ab1f4/CvGameCoreDLL/CvGame.cpp#L9456) is a candidate post-read boundary, but derived map and plot/city yield interactions need isolated testing before changing initialization. No gameplay or save-validation result is claimed.

## Full native DLL verification

Tested [`b509766dcb31d1cbf93c869fb31be8bb99b6bef3`](https://github.com/SuperXANA/AdvCiv/commit/b509766dcb31d1cbf93c869fb31be8bb99b6bef3) in [run 47546756259, attempt 1](https://github.com/SuperXANA/AdvCiv/actions/runs/47546756259). The tested commit pins the [complete 1.14 baseline](https://github.com/SuperXANA/AdvCiv/commit/5970334b64a875b5cdb370c94fc9a98db4eacda6), the corrected feature snapshot and the [actual build workflow](https://github.com/SuperXANA/AdvCiv/commit/60974194bd02d49e9acd81d31e6d929d921fcb6c).

| Configuration | MSBuild `Build.log` | DLL archive | Source diagnostics |
| --- | --- | --- | --- |
| Release | 0 warnings, 0 errors | [15944541057](https://github.com/SuperXANA/AdvCiv/actions/runs/47546756259/artifacts/15944541057) | [15944526109](https://github.com/SuperXANA/AdvCiv/actions/runs/47546756259/artifacts/15944526109) |
| Debug | 0 warnings, 0 errors | [15944231895](https://github.com/SuperXANA/AdvCiv/actions/runs/47546756259/artifacts/15944231895) | [15944421601](https://github.com/SuperXANA/AdvCiv/actions/runs/47546756259/artifacts/15944421601) |

All four archives were downloaded and extracted. Archive digests, actual MSBuild logs and timing logs, matching 355-file source manifests, exact pins, and all 26 baseline-different root source hashes were checked independently. Both DLLs are PE32 x86, with the Debug DLL's CodeView identity matching its PDB. Both jobs were assigned to the same runner sequentially. These results confirm compilation and artifact provenance, not installed game behavior.
