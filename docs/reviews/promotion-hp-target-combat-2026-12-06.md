# Promotion HP and ordinary combat damage caps

The read-only authored source is `PromotionAltersUnitHPValues` at `d64fade8bb53d8c4bd92521c6a606b323af91025`. This review starts from isolated `PromotionHPDraft-ChatGPT` at `0e6edb32daba48b048df5aa3e4f6df4a335bda45` and preserves its earlier HP initialization, load reconstruction, surrender and replay corrections.

| Previous path | Reproduced discrepancy |
|---|---|
| [`CvUnit::canAttack`, lines 7684–7685](https://github.com/SuperXANA/AdvCiv/blob/0e6edb32daba48b048df5aa3e4f6df4a335bda45/CvGameCoreDLL/CvUnit.cpp#L7679-L7685) | A normally lethal attacker could not attack a living 120-HP defender once it had at least 100 damage. The combat loop itself could kill the same defender from below 100 damage. |
| [`CombatOdds::setupCombatantsImpl`, lines 101–113](https://github.com/SuperXANA/AdvCiv/blob/0e6edb32daba48b048df5aa3e4f6df4a335bda45/CvGameCoreDLL/CombatOdds.cpp#L100-L115) | At 90 damage and 10 damage per hit, the forecast counted one hit to defeat a 120-HP unit instead of three. AI odds and combat help also had target-limit assumptions. |
| [`CvUnit::resolveCombat`, lines 1182–1213](https://github.com/SuperXANA/AdvCiv/blob/0e6edb32daba48b048df5aa3e4f6df4a335bda45/CvGameCoreDLL/CvUnit.cpp#L1182-L1213) | When a hit against an 80-HP target met an attacker's nominal 90-damage limit, it could kill the target but award withdrawal XP and bypass the normal lethal resolution. |

[Scoped correction `3a0986fd`](https://github.com/SuperXANA/AdvCiv/commit/3a0986fdd206cd8765d69dd4fac8c1dea33cb23d) uses the defender's maximum HP for an ordinary attacker with a normally lethal limit. A genuinely limited attacker stops at the lower of its cap and the target's HP, with a withdrawal only for a nonlethal stop. It aligns combat eligibility, execution, forecast rounds, AI valuation and the combat help displays. Raw XML getters, unit role classifications, air/range and collateral rules, save fields and existing XANA markers are unchanged. New code is identified by separate enclosing XANA tags.

The extracted actual-source C++03 fixture passes 18,600 admission, damage, odds input and optional simulation cases under ASan/UBSan with exceptions disabled. Stock HP controls are unchanged and the original fails the three checks above. The earlier 8 surrender and 12 replay cases also pass. These tests do not execute the EXE or inspect live animation, XP or save behavior.

## Remaining transfer gate

Transfer this scoped correction with the prior isolated HP feature work only after testing actual authored HP promotion XML, ordinary and limited attacks, and a fresh save/reload in Civ IV. The whole native overlay is not a merge candidate. Maximum-HP reductions as a result of promotion removal or changed XML can still leave existing damage above the new maximum. That is a distinct lifecycle decision requiring clear behavior for whether the unit survives losing temporary maximum HP. This patch does not establish that policy or redesign extreme numeric bounds.

## Native result

Exact [tested commit c5d284192ce3cfb20b0bff29083f114777e3d072](https://github.com/SuperXANA/AdvCiv/commit/c5d284192ce3cfb20b0bff29083f114777e3d072) passed [run 47626190561](https://github.com/SuperXANA/AdvCiv/actions/runs/47626190561) on MSVC 7.1. The complete pinned baseline and actual workflow at 60974194bd02d49e9acd81d31e6d929d921fcb6c were used. Both extracted MSBuild logs reported 0 warnings and 0 errors, both 349-file manifests matched local input, and the Debug PDB GUID and age matched its DLL.

| Configuration | DLL and MSBuild log | Source verification |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47626190561/artifacts/15977413325) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47626190561/artifacts/15977682183) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47626190561/artifacts/15977248900) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47626190561/artifacts/15977308685) |
