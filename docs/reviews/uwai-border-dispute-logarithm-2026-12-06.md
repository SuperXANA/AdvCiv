# UWAI border-dispute culture attenuation

Source `LeaderSpecificUWAIAspectWeights` at [`d38c565a981984a7c34417a9d9529fec2bcd7165`](https://github.com/SuperXANA/AdvCiv/tree/d38c565a981984a7c34417a9d9529fec2bcd7165) remains read-only. This correction starts from `UWAIWeightsDraft-ChatGPT` at `21e4baf145aef96e95f3c17a7e45ba638bad2725` and restores one unmarked AdvCiv 1.14 calculation. The feature remains independent of other diplomacy work.

On the assistant overlay, [`BorderDisputes::evaluate`, lines 2094–2111](https://github.com/SuperXANA/AdvCiv/blob/21e4baf145aef96e95f3c17a7e45ba638bad2725/CvGameCoreDLL/WarUtilityAspect.cpp#L2094-L2111) divided a natural logarithm by 0.301, an approximation of the *common* logarithm of two. The same unmarked older expression appears on the [authored snapshot](https://github.com/SuperXANA/AdvCiv/blob/d38c565a981984a7c34417a9d9529fec2bcd7165/CvGameCoreDLL/WarUtilityAspect.cpp#L2092-L2109). It over-attenuated eligible border cities and clamped their contribution to zero once local culture reached 14%. At 10% culture the factor was about 0.239 instead of 0.670. At 20% it was zero instead of about 0.420. The [pinned 1.14 implementation](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/WarUtilityAspect.cpp#L2089-L2105) calls [the existing C++03 `fmath::log2` helper](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/ArithmeticUtils.h#L220-L224), which uses two natural logarithms and intentionally reaches zero at 64%.

The patch restores the exact 1.14 calculation and its example comment. City eligibility, other utility terms, leader/global weight behavior, XML, and save data are unchanged. Existing authored XANA markers were not moved.

`python3 tests/uwai-border/check_culture_multiplier.py --baseline BASELINE_CPP --negative-control PREVIOUS_CPP` verified exact substitution and exercised all 101 integer percentages before and after fixed-point conversion. It compiles the actual culture calculation, logarithm helper, and fixed-point rounding/conversion with a bounded cast stand-in. The previous code disagreed in all 59 cases from 5% through 63%. The same checks passed with ASan/UBSan using `ASAN_OPTIONS=detect_leaks=0`. This is not a DLL build or a claim about a live AI war decision.

## Native validation

Exact [candidate 446cfe5384792d1ff0dbb3c2e3a5736e507a3372](https://github.com/SuperXANA/AdvCiv/commit/446cfe5384792d1ff0dbb3c2e3a5736e507a3372) passed [run 47656237683](https://github.com/SuperXANA/AdvCiv/actions/runs/47656237683) using MSVC 7.1 and the pinned complete 1.14 overlay. Both extracted MSBuild logs reported 0 warnings and 0 errors. Each 351-file manifest matched local inputs, and the Debug PDB matched the DLL.

| Configuration | DLL and MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47656237683/artifacts/15990224667) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47656237683/artifacts/15990224655) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47656237683/artifacts/15990284051) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47656237683/artifacts/15990542420) |
