# Optional hated-civic and hated-religion attitude scalars

Reviewed source [HatedCivicReligionDiplomacy `a9c1a754b5e9b64e10ceaa22fd02fa78f3718785`](https://github.com/SuperXANA/AdvCiv/commit/a9c1a754b5e9b64e10ceaa22fd02fa78f3718785) and assistant head [`de790fd226e6768ca83abb3ed1c428a6f9e2b6c0`](https://github.com/SuperXANA/AdvCiv/commit/de790fd226e6768ca83abb3ed1c428a6f9e2b6c0). This correction affects only the existing assistant feature overlay.

## HATED-20261205-OPTIONAL-SCALARS

[CvLeaderHeadInfo::read, religion calls](https://github.com/SuperXANA/AdvCiv/blob/de790fd226e6768ca83abb3ed1c428a6f9e2b6c0/CvGameCoreDLL/CvInfo_Civilization.cpp#L1009) and [civic calls](https://github.com/SuperXANA/AdvCiv/blob/de790fd226e6768ca83abb3ed1c428a6f9e2b6c0/CvGameCoreDLL/CvInfo_Civilization.cpp#L1026) gave six feature-specific attitude integers the implicit `MIN_INT` mandatory default. The pinned leader XML has 54 records and none supply the tags. The [shared integer reader](https://github.com/SuperXANA/AdvCiv/blob/de790fd226e6768ca83abb3ed1c428a6f9e2b6c0/CvGameCoreDLL/CvXMLLoadUtilityGet.cpp#L718) emits missing-field diagnostics in assertions-enabled builds (then restores zero). This is not evidence of a Release crash.

[Correction `edb443b12144b24338fdd76591b35d3a80497488`](https://github.com/SuperXANA/AdvCiv/commit/edb443b12144b24338fdd76591b35d3a80497488) passes explicit neutral zero. The [existing helper](https://github.com/SuperXANA/AdvCiv/blob/de790fd226e6768ca83abb3ed1c428a6f9e2b6c0/CvGameCoreDLL/CvInfo_Civilization.cpp#L1127) preserves inherited nonzero values on omission, and a present valid value, including zero, overrides the default. No authored XML or schema is added, current score formulas remain unchanged, and XANA markers are preserved.

## Focused verification

`python3 tests/hated-defaults/check.py` passes 414 strict C++03 cases with exceptions disabled, also under ASan/UBSan. It exercises extracted call sites, the existing integer wrapper, the loader default and parse paths, and a mock XML cursor. Cases cover omitted tags, inherited values, explicit zero, signed overrides, invalid/empty values, mandatory checking and cursor restoration. The original emits six spurious mandatory-field diagnostics for a fresh omitted record.

This does not execute the installed parser, XDR/schema or the game. The default correction does not certify installation of a paired feature XML profile.

## Full native DLL verification

Tested [`5e4e512b351a868ff805d1b373bed01a011ac570`](https://github.com/SuperXANA/AdvCiv/commit/5e4e512b351a868ff805d1b373bed01a011ac570) in [run 47546760730, attempt 1](https://github.com/SuperXANA/AdvCiv/actions/runs/47546760730). The exact build uses the complete [1.14 baseline](https://github.com/SuperXANA/AdvCiv/commit/5970334b64a875b5cdb370c94fc9a98db4eacda6), feature snapshot [`edb443b12144b24338fdd76591b35d3a80497488`](https://github.com/SuperXANA/AdvCiv/commit/edb443b12144b24338fdd76591b35d3a80497488) and the [actual build workflow](https://github.com/SuperXANA/AdvCiv/commit/60974194bd02d49e9acd81d31e6d929d921fcb6c) with its three pins set.

| Configuration | MSBuild `Build.log` | DLL archive | Source diagnostics |
| --- | --- | --- | --- |
| Release | 0 warnings, 0 errors | [15944810841](https://github.com/SuperXANA/AdvCiv/actions/runs/47546760730/artifacts/15944810841) | [15943644964](https://github.com/SuperXANA/AdvCiv/actions/runs/47546760730/artifacts/15943644964) |
| Debug | 0 warnings, 0 errors | [15943644254](https://github.com/SuperXANA/AdvCiv/actions/runs/47546760730/artifacts/15943644254) | [15943594338](https://github.com/SuperXANA/AdvCiv/actions/runs/47546760730/artifacts/15943594338) |

Verified MSVC 7.1 (_MSC_VER 1310) in both jobs. Four ZIPs were downloaded and extracted. Checked archive digests, actual MSBuild Build.log and BuildTiming.log, matching 349-file source manifests, exact pins and the 11 baseline-different source hashes. Both DLLs are PE32 x86 and the Debug DLL matches its PDB. Both jobs ran on one runner sequentially. No installed game or XML execution was performed.
