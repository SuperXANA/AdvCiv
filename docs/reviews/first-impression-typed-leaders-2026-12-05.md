# First Impression typed XML leader keys

Read-only source [`cc764ad80e89f751f809998a61a23225254109f2`](https://github.com/SuperXANA/AdvCiv/commit/cc764ad80e89f751f809998a61a23225254109f2) and prior assistant overlay [`dd773ace6f4650cde2d0fe495b5b82d5173be70f`](https://github.com/SuperXANA/AdvCiv/commit/dd773ace6f4650cde2d0fe495b5b82d5173be70f). [CvLeaderHeadInfo::readPass2, line 1097](https://github.com/SuperXANA/AdvCiv/blob/dd773ace6f4650cde2d0fe495b5b82d5173be70f/CvGameCoreDLL/CvInfo_Civilization.cpp#L1097) loaded modifier pairs through a shared untyped lookup. The lookup returns the global numeric ID without identifying the category. An in-range non-leader ID could silently assign a modifier to a different leader.

[The correction](https://github.com/SuperXANA/AdvCiv/commit/d789acd2630f11b0547a5c2a60e43524be4d8357) uses the existing XML cursor APIs with the actual `Type` and `iFirstImpressionAttitudeChange` field names. It requires the lookup to resolve within the leader registry and match its canonical type before assigning. Existing populated entries survive omission or an invalid row. A valid duplicate replaces the prior value, and a valid explicit zero can clear a prior value. A fresh all-zero list can still use null storage. This does not add an XML defaults pseudo-record pass or change the AI scoring formula.

`python3 tests/first-impression-typed/check.py --verify-assets` passed strict C++03 with exceptions disabled and UBSan, exercising the actual new reader, XML cursor stand-ins, optional storage, invalid entries, and duplicate/zero semantics. The bounded model of the original call reproduced the in-range category alias. The retained top-level XML has 149 records (including the defaults pseudo-record) and 37 valid authored pairs matching its retained XDR. The 54 baseline-derived records under `Assets/XML` have no such lists, and their schema does not declare them. No assets were moved or installed.

## Full DLL build

[Run 47551556083, attempt 1](https://github.com/SuperXANA/AdvCiv/actions/runs/47551556083) built exact [`49b311e881357440ae74c4d3d024223c2f3f2271`](https://github.com/SuperXANA/AdvCiv/commit/49b311e881357440ae74c4d3d024223c2f3f2271) against pinned AdvCiv 1.14 and the current `dll-build` workflow. Both MSVC 7.1 probes passed. Both extracted MSBuild `Build.log` files reported 0 warnings and 0 errors.

| Configuration | DLL archive | Source diagnostics |
| --- | --- | --- |
| Release | [15946303083](https://github.com/SuperXANA/AdvCiv/actions/runs/47551556083/artifacts/15946303083) | [15946527361](https://github.com/SuperXANA/AdvCiv/actions/runs/47551556083/artifacts/15946527361) |
| Debug | [15946850207](https://github.com/SuperXANA/AdvCiv/actions/runs/47551556083/artifacts/15946850207) | [15946297031](https://github.com/SuperXANA/AdvCiv/actions/runs/47551556083/artifacts/15946297031) |

Archive hashes and extracted contents, Build.log and BuildTiming.log, matching 349-file source manifests, five independently Git-matched feature source hashes, and both PE32 x86 DLLs were checked. The Debug DLL and PDB identities match. This does not establish Civ4 startup, live XML installation, diplomacy UI or gameplay.
