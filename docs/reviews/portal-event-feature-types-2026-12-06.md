# Portal event required feature types

`PortalMist-ChatGPT` starts from [`82a13ae8`](https://github.com/SuperXANA/AdvCiv/commit/82a13ae831e5f1f8239bdcc6c2a225043bd32b01), with read-only Claude-attributed source `mlp-portal-mist` at `c3f39704d411a7f921a091646147cbc3d5eaf382`. This is independent of Equus and other features.

The [previous location selector](https://github.com/SuperXANA/AdvCiv/blob/82a13ae831e5f1f8239bdcc6c2a225043bd32b01/CvGameCoreDLL/CvPlayer.cpp#L15357-L15370) already bounded feature indices. The inherited [event XML loader](https://github.com/SuperXANA/AdvCiv/blob/82a13ae831e5f1f8239bdcc6c2a225043bd32b01/CvGameCoreDLL/CvInfo_RandomEvent.cpp#L1836-L1853) still used a global, untyped name registry, and [event weighting](https://github.com/SuperXANA/AdvCiv/blob/82a13ae831e5f1f8239bdcc6c2a225043bd32b01/CvGameCoreDLL/CvPlayer.cpp#L17309-L17316) indexed the feature table before reaching the location selector. A wrong-table string such as `TECH_LITERATURE` resolves to ordinal 6, the mist's ordinal in the feature table. `TECH_FUTURE_TECH` resolves to 91 when the table has only seven entries.

The loader now validates the expected canonical feature name after an integer bounds check. Literal `NONE` remains a valid bare-plot requirement. An invalid token leaves a distinct invalid entry, rather than removing a restriction or matching bare plots, and is diagnosed during XML loading. Invalid requirements return zero weight, including mandatory events, and return NULL on direct construction before location selection. Valid mixed lists and the managing-city selector are unchanged.

The strict C++03/UBSan exact-source fixture exercised both foreign ordinals, unknown keys, mandatory and direct paths, ordinary valid/mixed features, and explicit NONE. It also checked the installed stock lists containing seven NONE entries and thirteen typed entries. No XML assets, save fields, or map code changed. No live Civ IV, malformed XDR installation, or Portal gameplay was exercised.

The initial [native attempt](https://github.com/SuperXANA/AdvCiv/actions/runs/47716787087) at `3b703dd097f55e6b2e722122799bcea74732e927` failed in both configurations. The extracted MSBuild logs report C2027 for incomplete `CvFeatureInfo` and C2228 at `CvInfo_RandomEvent.cpp:1638`. This was a missing declaration dependency, not a Boost object-size check. [`d0af66e5`](https://github.com/SuperXANA/AdvCiv/commit/d0af66e5989653e2be2cd29d35929b249fe3bff9) adds the defining `CvInfo_Terrain.h` include. [Release failure archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47716787087/artifacts/16015543762) · [Debug failure archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47716787087/artifacts/16016127175)

## Native validation

Exact [tested commit 82ba86a0271edd968d2b8d00974bdd1027339306](https://github.com/SuperXANA/AdvCiv/commit/82ba86a0271edd968d2b8d00974bdd1027339306) passed the pinned full MSVC 7.1 [run 47717781534](https://github.com/SuperXANA/AdvCiv/actions/runs/47717781534). Both extracted MSBuild logs report zero warnings and errors. Both 353-file source manifests matched the pinned inputs, and the Debug PDB matched its DLL.

| Configuration | DLL and MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47717781534/artifacts/16016308722) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47717781534/artifacts/16016368469) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47717781534/artifacts/16015433699) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47717781534/artifacts/16015468493) |
