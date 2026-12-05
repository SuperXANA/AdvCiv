# Favorite Unit Combat typed weight keys

Read-only [feature source `799082c323ea44335c66b9714e1a9bb365c12095`](https://github.com/SuperXANA/AdvCiv/commit/799082c323ea44335c66b9714e1a9bb365c12095), prior [assistant snapshot `c6d55bf41f3d0e6e5f3a088fcece8001ab165971`](https://github.com/SuperXANA/AdvCiv/commit/c6d55bf41f3d0e6e5f3a088fcece8001ab165971).

[Original source line 1094](https://github.com/SuperXANA/AdvCiv/blob/c6d55bf41f3d0e6e5f3a088fcece8001ab165971/CvGameCoreDLL/CvInfo_Civilization.cpp#L1094) · [Scoped source correction](https://github.com/SuperXANA/AdvCiv/commit/76ab62c425baeece0c12e36325de87ddefbcc483).

CvLeaderHeadInfo::read used an untyped global lookup for favorite-combat pairs. A name from a different category could resolve to the numeric index of a real unit-combat entry, putting a weight in the wrong bucket. The fix checks the numeric domain and canonical unit-combat type before writing. It leaves scoring rules, valid weights and asset installation unchanged.

## Focused verification

`python3 tests/favorite-combat-typed/check.py --verify-assets`

Actual extracted reader passed C++03 UBSan with cursor stand-ins and explicit-zero/inheritance cases; bounded old-call model demonstrates an in-range cross-category alias. The retained top-level XML has 149 records including the defaults record, 28 authored pairs in 10 categories, all weights 200, 500 or 1000. The 54 baseline-derived Assets records lack lists and schema; no assets moved. No installed Civ4 XML, UI, or gameplay was exercised.

## Full DLL validation

[Initial run 47557840066](https://github.com/SuperXANA/AdvCiv/actions/runs/47557840066) was cancelled before any jobs or artifacts. No native build took place on it. The requeued [run 47558553198, attempt 1](https://github.com/SuperXANA/AdvCiv/actions/runs/47558553198) built [`b3122ff60a59d8eaf39b88b42a84e8810760bf6e`](https://github.com/SuperXANA/AdvCiv/commit/b3122ff60a59d8eaf39b88b42a84e8810760bf6e) with identical DLL files. Both MSVC 7.1 jobs passed with zero warnings and errors in the extracted MSBuild logs.

| Configuration | DLL archive | Source diagnostics |
| --- | --- | --- |
| Release | [15948843487](https://github.com/SuperXANA/AdvCiv/actions/runs/47558553198/artifacts/15948843487) | [15949686473](https://github.com/SuperXANA/AdvCiv/actions/runs/47558553198/artifacts/15949686473) |
| Debug | [15949526659](https://github.com/SuperXANA/AdvCiv/actions/runs/47558553198/artifacts/15949526659) | [15949052849](https://github.com/SuperXANA/AdvCiv/actions/runs/47558553198/artifacts/15949052849) |

All four archives were downloaded and checked. Both 349-file manifests, all four independently hashed feature source files, the exact pins, MSBuild logs and timings, PE32 x86 DLLs and matching Debug symbols were verified. No runtime execution was performed.
