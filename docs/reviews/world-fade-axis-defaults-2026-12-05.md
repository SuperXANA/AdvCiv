# World Fade XML defaults ownership — 2026-12-05

Read-only Claude co-authored `PlotChangeAxisWorldFade` at `f6b842eb567bc78a3449f53dbca30d9ed9a4f59d`. Reused `PlotChangeAxisWorldFade-ChatGPT`, previously `9df8ecae4eb541162a90550e88620e824fe5187c`. Correction [`1e1dd88`](https://github.com/SuperXANA/AdvCiv/commit/1e1dd8833faab6f58f1236424bdcedefa60377ef).

WORLDFADE-20261205-01. [CvPlotChangeAxisInfo](https://github.com/SuperXANA/AdvCiv/blob/9df8ecae4eb541162a90550e88620e824fe5187c/CvGameCoreDLL/CvInfo_Terrain.h#L81-L164) owned seven arrays without a copy constructor. The [generic XML loader](https://github.com/SuperXANA/AdvCiv/blob/9df8ecae4eb541162a90550e88620e824fe5187c/CvGameCoreDLL/CvXMLLoadUtilitySet.cpp#L1271-L1310) copies a defaults record before reading each child and deletes the defaults once loading ends. The implicit copy calls an unimplemented `CvInfoBase` copy constructor and makes the child and defaults share raw pointers. An omitted list then leaves the child with a dangling pointer.

The revised constructor default-constructs base metadata for the ordinary child read and gives every inherited rule list independent storage. All 15 scalar defaults are retained. A nonempty replacement list releases the old storage for its category. An omitted category keeps its inherited data, and feature removals retain per-entry overrides. Existing rule values, XANA markers, registry loading order and stream layout remain unchanged.

`python3 tests/world-fade/check_axis_defaults.py` passed strict C++03 with exceptions disabled and ASan/UBSan. The extracted code checks all seven list families and scalar defaults, independent inheritance, child overrides, access after deleting the defaults record, and ten rereads. The original valid defaults clone reaches the unimplemented base-copy assertion. The previous host checks also passed (366 world fade, 3,744 restoration and 1,975 feature-variety cases, plus map lifecycle and timer wrappers). LeakSanitizer is unavailable under the host's ptrace constraints. These checks use engine stand-ins.

The three paired Equus axis records match existing terrain and feature names and do not use a defaults record. No failure in those authored records is claimed. The Microsoft XML reader, live staged world behavior and game save/reload remain unverified.

## Native verification

[Run 47540387224](https://github.com/SuperXANA/AdvCiv/actions/runs/47540387224) is pinned to exact prepared commit `1d39e8484b71d07d59a1e40f983371a844d635d8`. The complete 1.14 tree at `5970334b64a875b5cdb370c94fc9a98db4eacda6` retains all 872 baseline files, including 342 unchanged baseline-only DLL files, with 355 root compile inputs. Workflow `60974194bd02d49e9acd81d31e6d929d921fcb6c` is copied with its three provenance pins filled.

Observed 2026-12-05T16:14:30Z UTC. The run is pending behind the preceding DLL matrix in the shared concurrency group. Neither configuration has started MSBuild. No actual Build.log or DLL was produced at this checkpoint. Follow this run before reporting native results.
