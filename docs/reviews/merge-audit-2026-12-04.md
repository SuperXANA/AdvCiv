# AdvCiv and Equus transfer audit, December 4, 2026

[Coverage ledger](coverage-2026-12-04.json). The 83 current AdvCiv refs were
reconciled against the previous audited publication. Both removed Observer
heads are retained in the consolidation history. The removed Claude
equipment head is retained in `EquipmentTradesSave-ChatGPT`. These refs
do not need to be recreated. No new overlapping AdvCiv assistant branches
require consolidation. No user-owned branch was modified.

## Equus and World Fade

`PyEquusStartingAges` at `75fb396` directly descends from the specified
expansion base `PyEquusExpandedMap` at `d04d918`. Tests and the pinned install
instructions are published on `PyEquusStartingAges-ChatGPT` at
[`1aa16a5`](https://github.com/SuperXANA/MLPCiv/commit/1aa16a55d46ad80abe4cf1c0c743cc7f75f1e70d).
The feature and installer branches are not transferred into the independent
HintedWorld or old root-script branches.

The World Fade DLL loads its axis-info XML at startup. Even Harmony needs the
axis XML and its schema if the World Fade DLL is installed. The playtest
guide formerly instructed testers to copy the script only. The
[install manifest](https://github.com/SuperXANA/MLPCiv/blob/1aa16a55d46ad80abe4cf1c0c743cc7f75f1e70d/docs/Equus_World_Fade_Install.json)
names the exact DLL and four map assets and records hashes for those files. The
script options and loaded XML resolve the same three age types. The XML was
not modified. [Loader](https://github.com/SuperXANA/AdvCiv/blob/9df8ecae4eb541162a90550e88620e824fe5187c/CvGameCoreDLL/CvXMLLoadUtilitySet.cpp#L687).

The script now checks the stored option count before using
`getCustomMapOption`. The previous getter reached the native Debug bounds
assertion before returning its fallback. With a missing fourth slot, both
the gameplay callback and diagnostics now use the existing Harmony default,
without advancing the RNG. [Guard](https://github.com/SuperXANA/MLPCiv/blob/1aa16a55d46ad80abe4cf1c0c743cc7f75f1e70d/PrivateMaps/Equus.py#L243)
· [Native assertion](https://github.com/SuperXANA/AdvCiv/blob/9df8ecae4eb541162a90550e88620e824fe5187c/CvGameCoreDLL/CvInitCore.cpp#L954).

Python 3 host suite: 35 passes and one cross-interpreter case run separately
with CPython 2.4.6. That case matched 32 map digests. The CPython 2.4.6 harness
passed 102 generation runs and three focused missing-slot cases. The legacy
negative control reached the bounds assertion before the fix. These are host
tests. The clean [World Fade DLL build](https://github.com/SuperXANA/AdvCiv/actions/runs/47260568595)
is for `9df8ecae`. The in-game smoke test still needs the pinned map/XML and
a fresh Harmony and Windigo Winter playthrough, including a stage transition
and save/reload.

## Portal Mist

Advanced the existing assistant ref to the pinned full overlay
[`6ecc705c`](https://github.com/SuperXANA/AdvCiv/commit/6ecc705cce808ef7b4c05ca5626581486a8d175e)
and followed [run 47286179192](https://github.com/SuperXANA/AdvCiv/actions/runs/47286179192). Only the prior actor guard and its
pinned build infrastructure were validated. No additional Portal code was
changed this pass.

| Configuration | Attempt | Result | Evidence |
| --- | --- | --- | --- |
| Debug | 1 | Interrupted during MSBuild | [Runner shutdown](https://github.com/SuperXANA/AdvCiv/actions/runs/47286179192/job/144883285273). GitHub job log says the runner received a shutdown signal. No Build.log or Debug artifact from attempt 1. |
| Release | 1 | MSVC 7.1 passed, 0 warnings and 0 errors | [Verified DLL ZIP](https://github.com/SuperXANA/AdvCiv/actions/runs/47286179192/artifacts/15817878966) and [source manifest](https://github.com/SuperXANA/AdvCiv/actions/runs/47286179192/artifacts/15817784303). Read actual Build.log, checked 353 root inputs and output hashes. |
| Debug | 2 | MSVC 7.1 passed, 0 warnings and 0 errors | [Verified DLL ZIP](https://github.com/SuperXANA/AdvCiv/actions/runs/47286179192/artifacts/15819760085) and [source manifest](https://github.com/SuperXANA/AdvCiv/actions/runs/47286179192/artifacts/15817954665). Read actual Build.log, checked 353 root inputs and output hashes. |

The exact native result and its limits are in the ledger. Successful
compilation does not verify installed XML, spawning, calibration, or
in-game save/reload. Keep Portal Mist and the separate personality ref
independent.

No whole-branch integration into user-owned refs is recommended. For World
Fade, use the specific DLL correction and paired map commit after the live test.
