# Promotion HP surrender and visible combat damage

Read-only source `PromotionAltersUnitHPValues` at `d64fade8bb53d8c4bd92521c6a606b323af91025`. The existing `PromotionHPDraft-ChatGPT` head at `207b05c210d776cb367ef2613831f045562d2c28` includes the previous declaration and reconstruction corrections. This pass targets damage paths that still assume stock HP.

- HP-20261205-04. [CvUnit::updateCombat, line 1458](https://github.com/SuperXANA/AdvCiv/blob/207b05c210d776cb367ef2613831f045562d2c28/CvGameCoreDLL/CvUnit.cpp#L1457) requests stock maximum damage in the non-defender surrender path, while `setDamage` and `isDead` use the defender's actual maximum. A 120-HP civilian can survive at 20 HP and skip the death/capture branch. The correction uses the defender's actual maximum and keeps the existing killer identity and deferred death handling.
- HP-20261205-05. [CvUnit::planBattle, lines 11308 and 11316](https://github.com/SuperXANA/AdvCiv/blob/207b05c210d776cb367ef2613831f045562d2c28/CvGameCoreDLL/CvUnit.cpp#L11308) truncates both replay totals to stock HP even though the battle's end-damage fields follow actual per-unit damage. The correction uses each affected unit's maximum, so replay can match the end-damage checks at lines 11378 and 11379.

Correction [`098ad1d`](https://github.com/SuperXANA/AdvCiv/commit/098ad1d5e7baf95b5d7290dd8876125f2015c01f) changes only the three damage expressions. Existing XANA markers, combat limits, collateral behavior, animation pacing and HP-modifier arithmetic remain. The original source does not supply authored HP promotion XML, so the examples require a configured modifier.

`python3 tests/promotion-hp/check_surrender.py` passed 8 surrender and 12 damage replay checks under strict C++03 with exceptions disabled and UBSan. On actual original source, stock controls passed, the +20 HP civilian survived, and both independently exercised replay directions disagreed with actual capped damage. This fixture uses actual extracted calls and damage methods with engine stand-ins.

Retained all 872 baseline files from `5970334b64a875b5cdb370c94fc9a98db4eacda6` and overlaid the corrected independent feature. The copied workflow at `60974194bd02d49e9acd81d31e6d929d921fcb6c` differs only in its three exact pins.

The full MSVC 7.1 build at exact commit `0e382fe495e57634a3f387e6918d564cc00bf45e` completed successfully in [run 47520035363](https://github.com/SuperXANA/AdvCiv/actions/runs/47520035363), attempt 1.

| Configuration | Actual MSBuild | DLL and logs | Source diagnostics |
|---|---|---|---|
| Release | 0 warnings, 0 errors | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47520035363/artifacts/15932851390) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47520035363/artifacts/15933120254) |
| Debug | 0 warnings, 0 errors | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47520035363/artifacts/15931879888) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47520035363/artifacts/15933055407) |

Downloaded and extracted all four archives with verified sizes and digests. Read MSBuild Build.log from each DLL archive. Compared actual and expected SHA-256 manifests with exact tested tree paths and checked modified source file hashes independently. Verified exact pins, builder checksums, PE32 x86 DLL headers and Debug PDB identity.

- Release DLL SHA-256 `594df88c14cfa774eec5bc4d382c3b414811514e7855f4fea2b2687d9c0a43a1` (6569984 bytes).
- Debug DLL SHA-256 `47511721251eb7374cb4876b204b283229c0cd4cf627b959dbfc8a53eefae2b7` (25194496 bytes).
- Debug PDB SHA-256 `ad8569f38d6a19e7e865fbf90fcd754d0a5635da974ed72dd5e1dfcc8f96807c`; matches DLL GUID `51a0495a-a466-4aa7-8891-193c035e4f1b`, age 1.
- Both 349-input manifests have SHA-256 `16857be924c6252d01d22486d028aa8e1aae323eddd7cb28aacd20c764470805`.

In-game capture and visible combat with HP-changing promotions remain unverified.
