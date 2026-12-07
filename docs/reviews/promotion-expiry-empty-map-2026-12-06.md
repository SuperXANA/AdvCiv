# Promotion expiry empty-map fast path

This isolated change starts at [PromotionExpiryDraft-ChatGPT `5ab9abf0634f901ab0c2bc80127c82b2f736531e`](https://github.com/SuperXANA/AdvCiv/commit/5ab9abf0634f901ab0c2bc80127c82b2f736531e). Read-only source `PromotionTimedExpireTurns` remains `5f0e1235780e19a81a09aba91234bb0487489fcf`. No feature branches are combined.

[`CvUnit::doTurn`, lines 703–708](https://github.com/SuperXANA/AdvCiv/blob/5ab9abf0634f901ab0c2bc80127c82b2f736531e/CvGameCoreDLL/CvUnit.cpp#L703-L708) runs [the promotion expiry sweep](https://github.com/SuperXANA/AdvCiv/blob/5ab9abf0634f901ab0c2bc80127c82b2f736531e/CvGameCoreDLL/CvUnit.cpp#L725-L741) for every unit turn, including units with no deadlines. The map stores default zero for any slot without a deadline. When the map is unallocated, the baseline [`ArrayEnumMap::isAnyNonDefault`](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/EnumMap.h#L1368-L1390) exits before reading slots. The sweep now uses this existing public check to skip maps with only default entries. Nonempty maps still run the prior expiry loop. The marker boundaries, deadline comparisons, event data, unit layout and save format do not change.

The exact-source fixture contrasts the old and new loop using the baseline map check and integer indexing. The shipped XML contains 125 promotions, with deadlines on Combat I, II and III at indices 0, 1 and 2. An unallocated deadline map now incurs zero promotion flag probes, down from 125 per call, including when a unit owns an untimed promotion. A cleared but allocated map reads 125 integer slots without reading flags. A nonempty map adds a prefix scan before the existing loop, one to three integers for shipped metadata timers, but potentially 125 for an event or edited deadline on the last promotion. This is a probe count, not a claim of a speedup for every unit or a load-time benchmark.

The fixture agrees on past, current and future expiry, infinite and zero deadlines, and stale deadlines on absent promotions. The existing extracted deadline/grant cases also still pass. This note alone does not claim native or in-game validation.

## Native validation

[Exact tested commit 54b1823f7b2c249b4c5490d7b1322e2ae79905a5](https://github.com/SuperXANA/AdvCiv/commit/54b1823f7b2c249b4c5490d7b1322e2ae79905a5) passed both configurations of the [MSVC 7.1 run](https://github.com/SuperXANA/AdvCiv/actions/runs/47728582479). The extracted MSBuild logs reported zero warnings and errors, both 349-entry manifests matched pinned inputs, and the Debug PDB matched its DLL.

| Configuration | DLL and MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47728582479/artifacts/16021375520) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47728582479/artifacts/16020687211) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47728582479/artifacts/16020672436) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47728582479/artifacts/16020842025) |
