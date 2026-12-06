# Promotion XP save-load fast path for unpromoted units

`PromotionXPBuild-ChatGPT` starts from [`c89d164e6e864514e1e964ff3e9ae9b519e269c5`](https://github.com/SuperXANA/AdvCiv/commit/c89d164e6e864514e1e964ff3e9ae9b519e269c5). Read-only `PromotionAltersUnitXPValues` is [`09741c7206588a8fc42b1e62b90c76ecaea13a55`](https://github.com/SuperXANA/AdvCiv/commit/09741c7206588a8fc42b1e62b90c76ecaea13a55). The baseline remains `5970334b64a875b5cdb370c94fc9a98db4eacda6`.

[`CvUnit::read`, lines 10710–10712](https://github.com/SuperXANA/AdvCiv/blob/c89d164e6e864514e1e964ff3e9ae9b519e269c5/CvGameCoreDLL/CvUnit.cpp#L10710-L10712) calls [`updateXPValueModifiers`, lines 10527–10539](https://github.com/SuperXANA/AdvCiv/blob/c89d164e6e864514e1e964ff3e9ae9b519e269c5/CvGameCoreDLL/CvUnit.cpp#L10527-L10539) after restoring promotion flags in a unit record. The recalculation probes all 54 promotion flags on the installed roster even for a unit whose promotion map is empty. This matters on save load because the same check repeats for every unpromoted unit.

Clear both cached totals first, then use the baseline [`ArrayEnumMap::isAnyNonDefault`, lines 1368–1389](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/EnumMap.h#L1368-L1389) to skip only the empty map. The lazy bit-packed promotion array does not read any words when unallocated. An allocated but empty map only checks two 32-bit words on the shipped roster. Nonempty maps still use the original scan and sum in their original order. This adds a small presence check for promoted units and changes no saved fields, XP values, XML or API.

`python3 tests/promotion-xp/check.py --sanitize` compiles the actual XP methods and the baseline map's `isAnyNonDefault`, `isAllocated`, and `arraySize` bodies in a strict C++03 fixture with ASan/UBSan. The test clears prefilled totals on both empty-map paths, keeps allocation unchanged, checks a promotion in the second bit block, and retains the stacking, removal, repeated recalculation, barbarian, XML and help controls. The `--negative-control` against the prior `CvUnit.cpp` verified 54 individual membership lookups per empty unit, versus zero with the patch. This is a count of the work avoided, not a measurement of game load time. Native DLL and in-game checks are separate.

## Native validation

Exact [tested commit 8d7f67f634ec3c06b392d5ded6d723a0f99626b2](https://github.com/SuperXANA/AdvCiv/commit/8d7f67f634ec3c06b392d5ded6d723a0f99626b2) passed the pinned full MSVC 7.1 [run 47716539454](https://github.com/SuperXANA/AdvCiv/actions/runs/47716539454). Both extracted MSBuild logs report zero warnings and errors. Both 349-file source manifests matched the pinned inputs, and the Debug PDB matched its DLL.

| Configuration | DLL and MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47716539454/artifacts/16015223267) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47716539454/artifacts/16016320718) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47716539454/artifacts/16016235390) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47716539454/artifacts/16015621536) |
