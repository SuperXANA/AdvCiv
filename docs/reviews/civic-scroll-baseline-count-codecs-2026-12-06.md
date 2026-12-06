# Civic Scroll baseline save count codecs

Read-only source `UniqueCivicsReligions` at `d0fc7c0f93320e112903416c17bb2a2030819d60`. The isolated `CivicScrollDraft-ChatGPT` parent `1d65a8d0080ac2ce600a0018a7beaf19b785876a` already includes the assistant withdrawal-timer implementation, but also carried old unmarked player and game save code. This follow-up changes only the 1.14 count-codec and post-load paths.

| Previous source | Regression |
|---|---|
| [`CvPlayer.h`, lines 1656–1657](https://github.com/SuperXANA/AdvCiv/blob/1d65a8d0080ac2ce600a0018a7beaf19b785876a/CvGameCoreDLL/CvPlayer.h#L1656-L1657) | Kept religion and corporation counts in narrow `char` slots, allowing counts above 127 to wrap. |
| [`CvPlayer::read`, lines 14401–14410](https://github.com/SuperXANA/AdvCiv/blob/1d65a8d0080ac2ce600a0018a7beaf19b785876a/CvGameCoreDLL/CvPlayer.cpp#L14401-L14410) and [`write`, lines 14798–14802](https://github.com/SuperXANA/AdvCiv/blob/1d65a8d0080ac2ce600a0018a7beaf19b785876a/CvGameCoreDLL/CvPlayer.cpp#L14798-L14802) | Wrote flag 22 and read both maps at the older width irrespective of flag. Reading a baseline v23 player therefore moved the subsequent fields out of alignment. |
| [`CvGame::write`, lines 9185–9189](https://github.com/SuperXANA/AdvCiv/blob/1d65a8d0080ac2ce600a0018a7beaf19b785876a/CvGameCoreDLL/CvGame.cpp#L9185-L9189) and [`onAllGameDataRead`, lines 9454–9459](https://github.com/SuperXANA/AdvCiv/blob/1d65a8d0080ac2ce600a0018a7beaf19b785876a/CvGameCoreDLL/CvGame.cpp#L9454-L9459) | Wrote game flag 27 and omitted 1.14's reconstruction of wrapped negative legacy counts once all cities have loaded. |

[Scoped restoration `7e68522c`](https://github.com/SuperXANA/AdvCiv/commit/7e68522c70c6821421a1321959fb1d8c94d819f3) restores the exact 1.14 `short` member storage, v23 writer and conditional legacy `char` migration, and v28 game flag and pre-v28 repair. The civic feature adds no entries to these two count maps. The XANA blocks and the independent CvCity v18 withdrawal timer stream are unchanged. Unrelated stale AI and UI paths are not part of this correction.

`python3 tests/civic-baseline-counts/check.py` checks actual extracted source against a stubbed stream under strict C++03 with ASan/UBSan and exceptions disabled. The 500 v22/v23 alignment cases, the v23 writer check, and all four game repair cases passed. `--expect-original` reproduced signed-byte wrap, v23 cursor misalignment, and missing repair. Eight existing civic, organization, and religion test runners also passed, including the withdrawal timer and stream tests.

The full assistant overlay is not a merge candidate. Transfer only the scoped correction while preserving the civic feature. Verify an actual baseline v23 save, and start, save and reload a fresh civic game before assessing runtime readiness.

## Native validation

Exact [candidate 1970e201f5fea0b2b600136959a1abe52eaa4ae6](https://github.com/SuperXANA/AdvCiv/commit/1970e201f5fea0b2b600136959a1abe52eaa4ae6) passed [run 47630900784](https://github.com/SuperXANA/AdvCiv/actions/runs/47630900784) using MSVC 7.1 with pinned 1.14 and the actual workflow. Both extracted MSBuild logs report 0 warnings and 0 errors. Both 349-file manifests match the prepared source, and the Debug PDB GUID and age match its DLL.

| Configuration | DLL and actual MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47630900784/artifacts/15980246581) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47630900784/artifacts/15979628839) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47630900784/artifacts/15979683256) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47630900784/artifacts/15980370712) |
