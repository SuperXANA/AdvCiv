# Hated civic score precision

Read-only `HatedCivicReligionDiplomacy` is `a9c1a754b5e9b64e10ceaa22fd02fa78f3718785`. The preceding isolated head is `093dda6952544849e314dc25bcef9c923b75e946`. Its audit noted the arithmetic independently of the earlier player-count codec correction.

[`CvPlayerAI::AI_civicValue`, lines 18062–18069](https://github.com/SuperXANA/AdvCiv/blob/093dda6952544849e314dc25bcef9c923b75e946/CvGameCoreDLL/CvPlayerAI.cpp#L18062-L18069) divided first and multiplied by 100 afterwards. This gave every hated-civic score from 1 to 166 the same adjusted value of 0 and jumped to 100 at 167. Above that boundary it continued rounding in 100-point steps.

[Scoped correction `69545d7c`](https://github.com/SuperXANA/AdvCiv/commit/69545d7c805228c00255a15411ada99d93ee49b1) keeps the existing ratio of 100/167, widens the multiplication, and truncates just once. For example, 166 now becomes 99, 167 remains 100, and 333 becomes 199 instead of 100. The positive result always fits in `int`. Unrelated civics and nonpositive scores are unchanged. Existing XANA delimiters, personality policy, diplomatic refusal logic, XML and save fields are unchanged.

`python3 tests/hated-diplomacy/check_civic_weight.py` passed 24,621 actual-source C++03 ASan/UBSan checks with exceptions disabled, including both `int` boundaries. The original control produced 8,100 differences from the final-truncation ratio. This tests the exact discount block, not live AI choice or the rest of civic evaluation.

## Native validation

Exact [candidate dc2092662dc707f4c91cac1d4a689704bf52b9f2](https://github.com/SuperXANA/AdvCiv/commit/dc2092662dc707f4c91cac1d4a689704bf52b9f2) passed [run 47646852957](https://github.com/SuperXANA/AdvCiv/actions/runs/47646852957) using MSVC 7.1 and the pinned complete 1.14 overlay. Both extracted MSBuild logs reported 0 warnings and 0 errors. Each 349-file manifest matched local inputs, and the Debug PDB matched the DLL.

| Configuration | DLL and MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47646852957/artifacts/15986727279) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47646852957/artifacts/15986906353) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47646852957/artifacts/15986896318) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47646852957/artifacts/15987240121) |
