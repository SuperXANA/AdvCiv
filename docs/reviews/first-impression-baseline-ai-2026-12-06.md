# First Impression baseline player AI restoration

Read-only `FirstImpressionDiplomacyModifiers` is `cc764ad80e89f751f809998a61a23225254109f2`. The isolated parent `3e2f80ea18e65e5a334f2add86f614dd635424e3` had already passed native validation for the typed First Impression XML. Its `CvPlayerAI.cpp` still differed from pinned 1.14 outside the feature.

The previous [`AI_doTurnUnitsPost`, lines 609–611 and 635–654](https://github.com/SuperXANA/AdvCiv/blob/3e2f80ea18e65e5a334f2add86f614dd635424e3/CvGameCoreDLL/CvPlayerAI.cpp#L606-L654) allowed low-experience, combat-capable founders and loaded transports into the peacetime overspending scrap path when its other conditions held. [`CvUnit::scrap`](https://github.com/SuperXANA/AdvCiv/blob/3e2f80ea18e65e5a334f2add86f614dd635424e3/CvGameCoreDLL/CvUnit.cpp#L3220-L3225) calls `kill(true)`, and [`kill`](https://github.com/SuperXANA/AdvCiv/blob/3e2f80ea18e65e5a334f2add86f614dd635424e3/CvGameCoreDLL/CvUnit.cpp#L428-L436) can also kill the attached cargo. The same stale overlay had older repeated upgrade attempts and unrelated drift in AI tech, event, and diplomacy routines.

[Correction `8034614e`](https://github.com/SuperXANA/AdvCiv/commit/8034614ee458cc617a764ac5419bc5032eaf909a) replaces that translation unit with pinned 1.14 plus the byte-identical First Impression adjustment enclosed by its original XANA markers. Restored upstream lines retain their baseline attribution. It does not change the typed XML reader, configured modifier, assets, or save stream.

`python3 tests/first-impression/check_baseline_scrap.py` compares bytes outside the feature block and exercises the actual extracted pre-upgrade scrap code under strict C++03 ASan/UBSan with exceptions disabled. The restored code had no wrongful scraps in 4,096 cases, and kept the ordinary-unit scrap control. `--expect-original` reproduced three wrongful scrap dispatches. The existing weight and typed XML tests pass. The fixture does not execute `CvUnit::kill` or run live AI. Transfer the scoped correction rather than the whole native overlay.

## Native validation

Exact [candidate 2f17246929ee30234a29a7e5aaa26605f224bad0](https://github.com/SuperXANA/AdvCiv/commit/2f17246929ee30234a29a7e5aaa26605f224bad0) passed [run 47642001839](https://github.com/SuperXANA/AdvCiv/actions/runs/47642001839) using MSVC 7.1 and the pinned complete 1.14 overlay. Both extracted MSBuild logs reported 0 warnings and 0 errors. Each 349-file manifest matched local inputs, and the Debug PDB matched the DLL.

| Configuration | DLL and MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47642001839/artifacts/15984925993) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47642001839/artifacts/15984587149) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47642001839/artifacts/15984252959) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47642001839/artifacts/15985015839) |
