# Civic Scroll team and capital resource baseline restoration

Read-only `UniqueCivicsReligions` is `d0fc7c0f93320e112903416c17bb2a2030819d60`. The previous isolated head `1d0d20858aa6588d294d5310a721e1356587dcc3` has the prior save-width fixes but still carries stale unmarked code in these five functions.

| Previous path | What the overlay regressed |
|---|---|
| [`CvTeam::getRandomMemberAlive`, lines 2505–2518](https://github.com/SuperXANA/AdvCiv/blob/1d0d20858aa6588d294d5310a721e1356587dcc3/CvGameCoreDLL/CvTeam.cpp#L2505-L2518) | Rolls used the count of eligible humans, but iteration indexed every living member. A mixed team in order `[AI, human A, human B]` could direct both human rolls to A. |
| [`CvTeam::updateLeaderID`, lines 2371–2374](https://github.com/SuperXANA/AdvCiv/blob/1d0d20858aa6588d294d5310a721e1356587dcc3/CvGameCoreDLL/CvTeam.cpp#L2371-L2374) | A change to an eliminated team leader still called the UWAI cache-transfer callback. |
| [`CvTeam::addTeam`, lines 537–548](https://github.com/SuperXANA/AdvCiv/blob/1d0d20858aa6588d294d5310a721e1356587dcc3/CvGameCoreDLL/CvTeam.cpp#L537-L548) and [`shareCounters`, lines 764–777](https://github.com/SuperXANA/AdvCiv/blob/1d0d20858aa6588d294d5310a721e1356587dcc3/CvGameCoreDLL/CvTeam.cpp#L764-L777) | Alliance formation omitted the weighted update to open-border histories and the handover of the larger shared-war-success counter. |
| [`CvCity::changeNumBonuses`, lines 8503–8520](https://github.com/SuperXANA/AdvCiv/blob/1d0d20858aa6588d294d5310a721e1356587dcc3/CvGameCoreDLL/CvCity.cpp#L8503-L8520) | A capital resource change for the active player could leave cached resource help and the globe layer stale. |

[Correction `80c8914a`](https://github.com/SuperXANA/AdvCiv/commit/80c8914a7b4e18a5bce2bbf9150bb20e82f6b284) restores only the five exact `1.14` function bodies. No XANA-marked civic or religion logic, city-timer stream, or previously restored player/game save codec changes. Baseline-copied lines retain upstream attribution.

Run `python3 tests/civic-baseline-team-ui/check.py` and repeat with `--expect-original` for the negative control. Strict C++03, ASan/UBSan and exceptions disabled. The current source passed 356 deterministic selection rolls, 4 UWAI cache controls, the alliance counter cases, and 192 resource-UI mutations. The original misselected 10 rolls and reproduced the four other omissions. The fixture also compares the changed file bytes against the five exact baseline substitutions to rule out unrelated changes. Live diplomacy, alliance formation, and UI behavior remain untested. Do not transfer the whole overlay.

## Native validation

Exact [candidate 4033a4795a00b2ea528db4fb6666e0b19b129860](https://github.com/SuperXANA/AdvCiv/commit/4033a4795a00b2ea528db4fb6666e0b19b129860) passed [run 47636244883](https://github.com/SuperXANA/AdvCiv/actions/runs/47636244883) using MSVC 7.1 and the pinned complete 1.14 overlay. Both extracted MSBuild logs reported 0 warnings and 0 errors. Each 349-file manifest matched local inputs, and the Debug PDB matched the DLL.

| Configuration | DLL and MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47636244883/artifacts/15981674673) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47636244883/artifacts/15982750031) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47636244883/artifacts/15982042810) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47636244883/artifacts/15982137513) |
