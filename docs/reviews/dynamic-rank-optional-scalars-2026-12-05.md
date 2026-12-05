# Dynamic Rank optional XML scalars

Read-only source [`ff5560a1f2af752be1446e8bbd8d37bcdbe64a1e`](https://github.com/SuperXANA/AdvCiv/commit/ff5560a1f2af752be1446e8bbd8d37bcdbe64a1e) and prior assistant overlay [`1c14d776c749047ce573a6d64f7a894c646c18f9`](https://github.com/SuperXANA/AdvCiv/commit/1c14d776c749047ce573a6d64f7a894c646c18f9). In [CvLeaderHeadInfo::read, line 1007](https://github.com/SuperXANA/AdvCiv/blob/1c14d776c749047ce573a6d64f7a894c646c18f9/CvGameCoreDLL/CvInfo_Civilization.cpp#L1007), the three feature-specific `ShareRelativeProgress` attitude scalars passed the implicit mandatory `MIN_INT` to the loader, despite zero initialization and no tags in the baseline-derived XML or XDR. A fresh record with the fields omitted emits three missing-field diagnostics in an assertions-enabled DLL, then falls back to zero.

[The correction](https://github.com/SuperXANA/AdvCiv/commit/10cf9b8f6180c4e4011b03bb3c27841a02daf6af) gives the existing wrapper an explicit neutral zero. It still retains inherited nonzero values when children are omitted, and explicit signed values or zero override the inherited values. The original divisor tag spelling and XANA markers remain. No scoring, schema, asset or saved record changes.

`python3 tests/dynamic-rank-defaults/check.py` passed 234 strict C++03 cases including ASan/UBSan. The test extracts the call sites, constructor values, integer helper and parse paths with XML cursor stand-ins. The old source emits all three false mandatory diagnostics. This is not installed-game or parser verification.

## Full DLL build

[Run 47551366867, attempt 1](https://github.com/SuperXANA/AdvCiv/actions/runs/47551366867) built exact [`20348e8fa3f4027b3544ce5518146f8628c3b55a`](https://github.com/SuperXANA/AdvCiv/commit/20348e8fa3f4027b3544ce5518146f8628c3b55a) against pinned AdvCiv 1.14 and the current `dll-build` workflow. Both MSVC 7.1 toolset probes passed. Both extracted MSBuild `Build.log` files reported 0 warnings and 0 errors.

| Configuration | DLL archive | Source diagnostics |
| --- | --- | --- |
| Release | [15946240493](https://github.com/SuperXANA/AdvCiv/actions/runs/47551366867/artifacts/15946240493) | [15946380068](https://github.com/SuperXANA/AdvCiv/actions/runs/47551366867/artifacts/15946380068) |
| Debug | [15945973937](https://github.com/SuperXANA/AdvCiv/actions/runs/47551366867/artifacts/15945973937) | [15946296289](https://github.com/SuperXANA/AdvCiv/actions/runs/47551366867/artifacts/15946296289) |

All four archives were extracted and checked, including the actual build and timing logs, matching 349-file source manifests, all five baseline-different root source hashes, PE32 x86 DLLs, and matching Debug symbols. No runtime test was performed.
