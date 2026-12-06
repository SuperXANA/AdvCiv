# Dynamic Rank counter stream boundary

Read-only `LeaderSpecificDynamicRankBonusDiplomacy` is `ff5560a1f2af752be1446e8bbd8d37bcdbe64a1e`. The previous isolated head was `20e5099de2e94774e238fc9d33aded7732fd7e05`.

[`CvPlayerAI::read`, lines 23063–23070](https://github.com/SuperXANA/AdvCiv/blob/20e5099de2e94774e238fc9d33aded7732fd7e05/CvGameCoreDLL/CvPlayerAI.cpp#L23063-L23070) read an extra `MAX_PLAYERS`-int rank counter block immediately before peacetime trade values. The [old writer, lines 23233–23237](https://github.com/SuperXANA/AdvCiv/blob/20e5099de2e94774e238fc9d33aded7732fd7e05/CvGameCoreDLL/CvPlayerAI.cpp#L23233-L23237) labeled the stream as version 22, identical to [pinned 1.14](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvPlayerAI.cpp#L23158-L23165). A baseline stream has no such block. Reading one shifted every following field by the length of the extra array.

[Correction `52ec67ea`](https://github.com/SuperXANA/AdvCiv/commit/52ec67eabe387b4a9b4b112543c406dd5344f7ba) writes a Dynamic Rank version 23. Older baseline formats read no rank bytes and set counters to zero, including when reusing an object. The new writer preserves the rank payload position and existing expansionist-hate field gate. The change retains the original XANA feature boundaries and marks the new code separately.

`python3 tests/dynamic-rank-save/check.py` passed 192 C++03 ASan/UBSan cases with exceptions disabled, covering exact extracted read and write fragments and the pinned v22 writer. The original negative control reproduced the v21/v22 cursor shift and confirmed its own unversioned feature writer and reader remained internally symmetric. Existing defaults, typed threshold, and fractional arithmetic tests also passed.

Old Dynamic Rank v22 saves and baseline v22 saves cannot be distinguished by that flag. This patch chooses the baseline interpretation and does not migrate an old feature-v22 stream by guesswork. Version 23 is independent of other feature branches' stream versions. Do not mix branch-specific saves or infer that a partial source fixture verifies complete runtime compatibility. Check against a baseline save in the matching game and a fresh Dynamic Rank game before transfer.

## Native validation

Exact [candidate 76d2e6eaadf5835af81649144151b74c8b0ab01e](https://github.com/SuperXANA/AdvCiv/commit/76d2e6eaadf5835af81649144151b74c8b0ab01e) passed [run 47636706471](https://github.com/SuperXANA/AdvCiv/actions/runs/47636706471) using MSVC 7.1 and the pinned complete 1.14 overlay. Both extracted MSBuild logs reported 0 warnings and 0 errors. Each 349-file manifest matched local inputs, and the Debug PDB matched the DLL.

| Configuration | DLL and MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47636706471/artifacts/15981629769) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47636706471/artifacts/15981659617) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47636706471/artifacts/15981743842) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47636706471/artifacts/15981634389) |
