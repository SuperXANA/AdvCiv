# Favorite Unit Combat baseline AI restoration

Source `LeaderSpecificFavoriteUnitCombats` at `799082c323ea44335c66b9714e1a9bb365c12095` remains read-only. The isolated assistant head `23c04df147b19b98bfa0a71ff1665b5bb39ea8fd` retained unrelated old revisions of `CvCityAI.cpp` and `CvPlayerAI.cpp` despite reporting a complete pinned-baseline build. The existing Favorite Unit Combat score and XML changes do not require those revisions.

| Previous source | What the stale overlay did |
|---|---|
| [`CvCityAI::~CvCityAI`, lines 59–69](https://github.com/SuperXANA/AdvCiv/blob/23c04df147b19b98bfa0a71ff1665b5bb39ea8fd/CvGameCoreDLL/CvCityAI.cpp#L59-L69) | Left both player-closeness cache arrays allocated after each city was destroyed. Their allocations at lines 27–32 were unchanged. |
| [`CvCityAI::AI_buildingValue`, lines 3774–3781](https://github.com/SuperXANA/AdvCiv/blob/23c04df147b19b98bfa0a71ff1665b5bb39ea8fd/CvGameCoreDLL/CvCityAI.cpp#L3774-L3781) | Rejected the top three production-ranked cities in the focused world-wonder pass. Pinned 1.14 rejects weaker cities instead. |
| [`CvPlayerAI::AI_eventValue`, lines 23356–23364](https://github.com/SuperXANA/AdvCiv/blob/23c04df147b19b98bfa0a71ff1665b5bb39ea8fd/CvGameCoreDLL/CvPlayerAI.cpp#L23356-L23364) | Used the construction speed percentage as an integer multiplier for building-grant events, without dividing by 100. |
| [`CvPlayerAI::AI_proposeWarTrade`, lines 21740–21768](https://github.com/SuperXANA/AdvCiv/blob/23c04df147b19b98bfa0a71ff1665b5bb39ea8fd/CvGameCoreDLL/CvPlayerAI.cpp#L21740-L21768) | The non-UWAI fallback selected a team without updating the corresponding war price. |

[Scoped restoration `4b5f409c`](https://github.com/SuperXANA/AdvCiv/commit/4b5f409c4917f0a9e6efa044134992a5c5f62090) reconstructs the two files from exact [`1.14` `5970334b`](https://github.com/SuperXANA/AdvCiv/commit/5970334b64a875b5cdb370c94fc9a98db4eacda6) with all eight marked favorite-combat blocks preserved byte-for-byte. Upstream restorations retain their baseline attribution. The existing typed XML reader, all assets, and save data are unchanged.

The existing typed XML fixture passed. `python3 tests/favorite-combat-typed/check_baseline_overlay.py` verifies the eight marker blocks and runs both actual extracted city lifecycle methods in 100 strict C++03 ASan/UBSan cycles with exceptions disabled. Both cache arrays are freed on every cycle. The `--expect-previous` control confirms that the previous destructor frees neither array. The isolated overlay should not be wholesale-merged into the sparse user branch. Installed leader XML and in-game AI scoring remain unverified.

## Native result

Exact [tested commit 179021c065255db49aacc4e6260669290d75d872](https://github.com/SuperXANA/AdvCiv/commit/179021c065255db49aacc4e6260669290d75d872) passed [run 47625927134](https://github.com/SuperXANA/AdvCiv/actions/runs/47625927134) with MSVC 7.1. The complete pinned baseline and actual workflow at 60974194bd02d49e9acd81d31e6d929d921fcb6c were used. Both extracted MSBuild logs reported 0 warnings and 0 errors, both 349-file manifests matched local input, and the Debug PDB GUID and age matched its DLL.

| Configuration | DLL and MSBuild log | Source verification |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47625927134/artifacts/15978220852) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47625927134/artifacts/15977707302) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47625927134/artifacts/15977299280) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47625927134/artifacts/15978220733) |
