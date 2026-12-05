# World Fade XML defaults ownership — 2026-12-05

Read-only Claude co-authored `PlotChangeAxisWorldFade` at `f6b842eb567bc78a3449f53dbca30d9ed9a4f59d`. Reused `PlotChangeAxisWorldFade-ChatGPT`, previously `9df8ecae4eb541162a90550e88620e824fe5187c`. Correction [`1e1dd88`](https://github.com/SuperXANA/AdvCiv/commit/1e1dd8833faab6f58f1236424bdcedefa60377ef).

WORLDFADE-20261205-01. [CvPlotChangeAxisInfo](https://github.com/SuperXANA/AdvCiv/blob/9df8ecae4eb541162a90550e88620e824fe5187c/CvGameCoreDLL/CvInfo_Terrain.h#L81-L164) owned seven arrays without a copy constructor. The [generic XML loader](https://github.com/SuperXANA/AdvCiv/blob/9df8ecae4eb541162a90550e88620e824fe5187c/CvGameCoreDLL/CvXMLLoadUtilitySet.cpp#L1271-L1310) copies a defaults record before reading each child and deletes the defaults once loading ends. The implicit copy calls an unimplemented `CvInfoBase` copy constructor and makes the child and defaults share raw pointers. An omitted list then leaves the child with a dangling pointer.

The revised constructor default-constructs base metadata for the ordinary child read and gives every inherited rule list independent storage. All 15 scalar defaults are retained. A nonempty replacement list releases the old storage for its category. An omitted category keeps its inherited data, and feature removals retain per-entry overrides. Existing rule values, XANA markers, registry loading order and stream layout remain unchanged.

`python3 tests/world-fade/check_axis_defaults.py` passed strict C++03 with exceptions disabled and ASan/UBSan. The extracted code checks all seven list families and scalar defaults, independent inheritance, child overrides, access after deleting the defaults record, and ten rereads. The original valid defaults clone reaches the unimplemented base-copy assertion. The previous host checks also passed (366 world fade, 3,744 restoration and 1,975 feature-variety cases, plus map lifecycle and timer wrappers). LeakSanitizer is unavailable under the host's ptrace constraints. These checks use engine stand-ins.

The three paired Equus axis records match existing terrain and feature names and do not use a defaults record. No failure in those authored records is claimed. The Microsoft XML reader, live staged world behavior and game save/reload remain unverified.

## Native verification

[Run 47540387224](https://github.com/SuperXANA/AdvCiv/actions/runs/47540387224), attempt 1, completed successfully on exact commit [`1d39e8484b71d07d59a1e40f983371a844d635d8`](https://github.com/SuperXANA/AdvCiv/commit/1d39e8484b71d07d59a1e40f983371a844d635d8). The complete baseline `5970334b64a875b5cdb370c94fc9a98db4eacda6` retained all 872 baseline paths and overlaid corrected feature `1e1dd8833faab6f58f1236424bdcedefa60377ef`. The actual `dll-build` workflow `60974194bd02d49e9acd81d31e6d929d921fcb6c` was copied with its three source pins filled in.

| Configuration | Actual MSBuild | DLL and logs | Source diagnostics |
|---|---|---|---|
| Release | 0 warnings, 0 errors | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47540387224/artifacts/15942482794) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47540387224/artifacts/15942502850) |
| Debug | 0 warnings, 0 errors | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47540387224/artifacts/15943300095) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47540387224/artifacts/15941839863) |

All four ZIPs were downloaded and extracted. Archive digests and extracted members were checked. The actual MSBuild Build.log files show successful compilation and linking. The exact-run source provenance and both 355-input manifests match. The edited source hashes were independently checked against the tested Git blobs. Builder output checksums and PE32 x86 DLL headers were verified.

- Release DLL SHA-256 `d0e2565d834487167cb3bc86a66513ffe2087a995f11f63a20855f8b82fb7e38` (6615040 bytes).
- Debug DLL SHA-256 `be602ea73e83a42d0d6e2dbdb2575b9aa7cc13fd857658e492946ba69f66c946` (25423872 bytes).
- Debug PDB SHA-256 `181bd9cb7e3bf48cf9fbef4ad7a3a0fd26f72a035631347a75433aa998288a26`. Its GUID `5f485ed4-b494-4a2c-958d-21ba829141ba` and age 1 match the DLL.
- Source manifest SHA-256 `85bd1478c7e3f4b8d4e3b378ceecbf74ba1aba81f283916b64483e47cf7ef1a5` in both configurations.

Both jobs completed on the original run after runner assignment resumed. The underlying reason for the earlier queue delay was not established. No Civ IV gameplay or save/reload verification was performed.
