# Unit Combat Upgrade quote arithmetic

Read-only source `PerUnitCombatUpgradeCostModifers` at `3e8418a1b6840192f21af4650dcfce89a8c557d1`. The isolated `UnitCombatUpgradeXML-ChatGPT` parent `280c2136c8f8ac737275c6290facab7297bb1b13` preserves the earlier typed XML lookup and saved modifier map.

[`CvUnit::upgradePrice`, lines 6615–6627](https://github.com/SuperXANA/AdvCiv/blob/280c2136c8f8ac737275c6290facab7297bb1b13/CvGameCoreDLL/CvUnit.cpp#L6615-L6627) multiplied the base quote by the effective trait modifier in signed `int`, then added the adjusted amount in signed `int`. Even a bounded modifier of `-100` can overflow the multiplication, for example on a base quote of 30,000,000. A sufficiently large quote can also overflow the addition independently. This undermines both the gold precheck and the eventual debit, since both use this quote.

[Scoped correction `6a16e733`](https://github.com/SuperXANA/AdvCiv/commit/6a16e733c4662440ecc7292f233552a1455509e0) widens the adjustment and final sum before narrowing. This bounds the return value to the existing signed nonnegative price range without changing truncation, Python overrides, Barbarian behavior, ordinary modifier handling, XML, or save fields. The XANA feature boundaries remain and the new code is tagged separately.

`python3 tests/upgrade-typed/check_upgrade_quote.py` passes 154 exact-source C++03 quote cases with ASan/UBSan and exceptions disabled, plus bypass, rounding and pipeline checks. The original control identifies both forms of signed overflow in the actual function. The typed XML fixture also passes. This patch does not address overflow in pre-feature base-cost arithmetic or extreme raw stacking. Reloading with changed trait XML is a separate policy question because the existing version-24 stream persists a derived modifier map. No live upgrade was exercised.

## Native validation

Exact [candidate 8b79bd5b7a6f9b83c7d1db85361d311a21ff471f](https://github.com/SuperXANA/AdvCiv/commit/8b79bd5b7a6f9b83c7d1db85361d311a21ff471f) passed [run 47630769215](https://github.com/SuperXANA/AdvCiv/actions/runs/47630769215) using MSVC 7.1 with pinned 1.14 and the actual workflow. Both extracted MSBuild logs report 0 warnings and 0 errors. Both 349-file manifests match the prepared source, and the Debug PDB GUID and age match its DLL.

| Configuration | DLL and actual MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47630769215/artifacts/15979379479) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47630769215/artifacts/15980255714) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47630769215/artifacts/15980106092) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47630769215/artifacts/15980190913) |
