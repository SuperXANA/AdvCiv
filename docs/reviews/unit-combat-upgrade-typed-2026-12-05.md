# Unit Combat Upgrade typed trait keys

Read-only [feature source `3e8418a1b6840192f21af4650dcfce89a8c557d1`](https://github.com/SuperXANA/AdvCiv/commit/3e8418a1b6840192f21af4650dcfce89a8c557d1), prior [assistant snapshot `1b640023354289ee228400390239b989462bc2ad`](https://github.com/SuperXANA/AdvCiv/commit/1b640023354289ee228400390239b989462bc2ad).

[Original source line 1287](https://github.com/SuperXANA/AdvCiv/blob/1b640023354289ee228400390239b989462bc2ad/CvGameCoreDLL/CvInfo_Civilization.cpp#L1287) · [Scoped source correction](https://github.com/SuperXANA/AdvCiv/commit/44ceb026d195e09da0266adc332f948b3aacb62d).

At CvTraitInfo::read, the new upgrade-cost list used an untyped global name lookup. A name from a different category could resolve to the numeric index of a real unit-combat entry and silently change its price modifier. The fix checks the numeric domain and canonical unit-combat type before writing. It keeps optional lists, explicit zero overrides and signed values, including the authored Aggressive Gun -50 discount. No assets, trait accumulation, price calculation or save data changed.

## Focused verification

`python3 tests/upgrade-typed/check.py`

Cases cover signed values, explicit zero, duplicates, omitted/invalid input, and cursor restoration using the actual feature block with stand-ins. The original modeled call accepts an in-range non-unit-combat key. No installed Civ4 XML, UI, or gameplay was exercised.

## Full DLL validation

[Exact tested commit `a97fd028bc5e3806473b3d5db87701807f3a7128`](https://github.com/SuperXANA/AdvCiv/commit/a97fd028bc5e3806473b3d5db87701807f3a7128) passed [run 47557711443, attempt 1](https://github.com/SuperXANA/AdvCiv/actions/runs/47557711443) in Release and Debug. Both extracted MSBuild `Build.log` files reported 0 warnings and 0 errors. Both job probes confirmed MSVC 7.1 (_MSC_VER 1310).

| Configuration | DLL archive | Source diagnostics |
| --- | --- | --- |
| Release | [15948796057](https://github.com/SuperXANA/AdvCiv/actions/runs/47557711443/artifacts/15948796057) | [15948960460](https://github.com/SuperXANA/AdvCiv/actions/runs/47557711443/artifacts/15948960460) |
| Debug | [15948921154](https://github.com/SuperXANA/AdvCiv/actions/runs/47557711443/artifacts/15948921154) | [15948239023](https://github.com/SuperXANA/AdvCiv/actions/runs/47557711443/artifacts/15948239023) |

All four archives were downloaded and extracted. Checked hashes, pins, actual logs and timings, matching 349-file source manifests, all six baseline-different source hashes, PE32 x86 DLLs, and matching Debug symbols. No game execution was performed.
