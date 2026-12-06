# Promotion HP optional XML default

Read-only `PromotionAltersUnitHPValues` is `d64fade8bb53d8c4bd92521c6a606b323af91025`. The previous isolated `PromotionHPDraft-ChatGPT` head was `ea42166c04f9bf1d89ae5e97014d85e8e37f1101` and includes the previous target-HP combat adjustment.

[`CvPromotionInfo::read`, line 2332](https://github.com/SuperXANA/AdvCiv/blob/ea42166c04f9bf1d89ae5e97014d85e8e37f1101/CvGameCoreDLL/CvInfo_Unit.cpp#L2331-L2333) used the mandatory integer overload for `iMaxHPValueChange`. All 54 stock promotion records in the overlay omit it. The constructor initializes it to zero, but the loader [first writes `MIN_INT`](https://github.com/SuperXANA/AdvCiv/blob/ea42166c04f9bf1d89ae5e97014d85e8e37f1101/CvGameCoreDLL/CvXMLLoadUtilityGet.cpp#L682-L699) and then takes the [mandatory error and recovery path](https://github.com/SuperXANA/AdvCiv/blob/ea42166c04f9bf1d89ae5e97014d85e8e37f1101/CvGameCoreDLL/CvXMLLoadUtilityGet.cpp#L718-L725). In the shipped configuration mandatory checking is enabled independently of compiler configuration. An asserting build can diagnose each omission, whereas a nonasserting build still recovers to zero. If a future caller disables mandatory checking, the same old call leaves the sentinel instead.

[Scoped correction `1f7c08a2`](https://github.com/SuperXANA/AdvCiv/commit/1f7c08a23953b5561173bd7a18c4c26532fea36f) passes an explicit zero to avoid both issues. It preserves signed authored numeric values, existing XANA boundaries, the stock XML/XDR files and the save layout. This review does not add a missing authoring schema, clamp maximum HP, or decide what happens when removing a promotion lowers a damaged unit's maximum. No in-game XML or combat execution is claimed.

`python3 tests/promotion-hp/check_optional_hp.py` exercised the actual integer loader and promotion call in a C++03 fixture. Both asserting and nonasserting builds passed all 54 omissions, deliberately enabled and disabled mandatory checking, preserved negative, zero and positive authored values, recovered from an empty value, and restored the XML cursor. The same fixture against the previous head reproduced the diagnostics and sentinel only in the applicable modes.

An independent authoring constraint remains. The [unit accumulates signed modifiers](https://github.com/SuperXANA/AdvCiv/blob/1f7c08a23953b5561173bd7a18c4c26532fea36f/CvGameCoreDLL/CvUnit.cpp#L10512-L10518) without a lower bound. Two hypothetical modifiers of −50 at base HP 100 sum to zero [maximum HP](https://github.com/SuperXANA/AdvCiv/blob/1f7c08a23953b5561173bd7a18c4c26532fea36f/CvGameCoreDLL/CvUnit.h#L424-L427), which [current combat strength](https://github.com/SuperXANA/AdvCiv/blob/1f7c08a23953b5561173bd7a18c4c26532fea36f/CvGameCoreDLL/CvUnit.h#L454-L458) uses as a divisor. No supplied promotion uses the new field. Establish a positive-maximum policy before enabling authored negative modifiers. This optional-field correction deliberately does not pick that policy.

## Native validation

Exact [candidate e87a94ae9af97f81973898d7770b98cf74292a11](https://github.com/SuperXANA/AdvCiv/commit/e87a94ae9af97f81973898d7770b98cf74292a11) passed [run 47647074253](https://github.com/SuperXANA/AdvCiv/actions/runs/47647074253) using MSVC 7.1 and the pinned complete 1.14 overlay. Both extracted MSBuild logs reported 0 warnings and 0 errors. Each 349-file manifest matched local inputs, and the Debug PDB matched the DLL.

| Configuration | DLL and MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47647074253/artifacts/15987081436) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47647074253/artifacts/15986757893) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47647074253/artifacts/15986832334) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47647074253/artifacts/15986528918) |
