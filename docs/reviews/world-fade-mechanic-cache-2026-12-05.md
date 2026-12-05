# World Fade gameplay-mechanic cache lifecycle

Reviewed original World Fade source [`f6b842eb567bc78a3449f53dbca30d9ed9a4f59d`](https://github.com/SuperXANA/AdvCiv/commit/f6b842eb567bc78a3449f53dbca30d9ed9a4f59d) and its existing assistant overlay [`f914500be926ce483ee0bad139ae2addb23fe444`](https://github.com/SuperXANA/AdvCiv/commit/f914500be926ce483ee0bad139ae2addb23fe444). This correction is independent of the already tested terrain array and normalization changes.

[CvPlayer::reset](https://github.com/SuperXANA/AdvCiv/blob/f914500be926ce483ee0bad139ae2addb23fe444/CvGameCoreDLL/CvPlayer.cpp#L482) computed the derived gameplay-mechanic cache and then [cleared all four yield maps](https://github.com/SuperXANA/AdvCiv/blob/f914500be926ce483ee0bad139ae2addb23fe444/CvGameCoreDLL/CvPlayer.cpp#L546). [CvPlayer::read](https://github.com/SuperXANA/AdvCiv/blob/f914500be926ce483ee0bad139ae2addb23fe444/CvGameCoreDLL/CvPlayer.cpp#L14084) starts by resetting a player before the saved identity is restored. The saved data did not carry these derived maps and no reconstruction followed the complete read.

[Correction `8817494de102b40245356944e4949a45d5124bee`](https://github.com/SuperXANA/AdvCiv/commit/8817494de102b40245356944e4949a45d5124bee) makes reset clear-only. Fresh and late setup share [`CvPlayer::initOtherData`](https://github.com/SuperXANA/AdvCiv/blob/8817494de102b40245356944e4949a45d5124bee/CvGameCoreDLL/CvPlayer.cpp#L104), which builds after the slot gate and before activation. The common builder clears old values and skips invalid or unresolved identities. The new [`CvGame::onAllGameDataRead` call](https://github.com/SuperXANA/AdvCiv/blob/8817494de102b40245356944e4949a45d5124bee/CvGameCoreDLL/CvGame.cpp#L9439) builds after `CvAgents::gameStart(true)` restores iterator lists, including dormant previously alive players that can later be reactivated without another reset. No serialized fields or save version, plot/city yield refresh, live civilization/leader switch timing, or existing periodic refresh behavior changed. Original XANA markers were retained.

## Focused verification

`python3 tests/world-fade/check_mechanic_cache.py` passed 23 strict C++03 cases with exceptions disabled and UBSan, using extracted methods and engine stand-ins. Checks cover fresh and late setup before activation, closed/reset slots, invalid or unresolved keys, no entries, repeat refresh, post-load agent-list order, dormant players and reactivation. The exact previous source fails 18 cases. A reorder control putting reconstruction before the agent-list refresh loses dormant-player coverage.

The tracked AdvCiv and paired MLPCiv snapshots do not supply gameplay-mechanic profiles for these paths. The paired World Fade axis XML is separate. No engine parser, actual game initialization or gameplay/reload is claimed. Immediate mid-game identity-change policy and any related plot/city refresh remain separate.

## Full native DLL verification

Tested [`eab15752e092cdc979a73880be7ec75caf1b36ae`](https://github.com/SuperXANA/AdvCiv/commit/eab15752e092cdc979a73880be7ec75caf1b36ae) in [run 47548602726, attempt 1](https://github.com/SuperXANA/AdvCiv/actions/runs/47548602726). Both jobs used the complete pinned AdvCiv 1.14 baseline, the corrected feature snapshot, and the current `dll-build` workflow with only the three pins set. Both compiler probes confirmed MSVC 7.1 (_MSC_VER 1310).

| Configuration | Actual MSBuild log | DLL archive | Source diagnostics |
| --- | --- | --- | --- |
| Release | 0 warnings, 0 errors | [15944723901](https://github.com/SuperXANA/AdvCiv/actions/runs/47548602726/artifacts/15944723901) | [15945210058](https://github.com/SuperXANA/AdvCiv/actions/runs/47548602726/artifacts/15945210058) |
| Debug | 0 warnings, 0 errors | [15944729184](https://github.com/SuperXANA/AdvCiv/actions/runs/47548602726/artifacts/15944729184) | [15944353676](https://github.com/SuperXANA/AdvCiv/actions/runs/47548602726/artifacts/15944353676) |

All four ZIPs were downloaded and extracted. Checked archive digests, actual Build.log and BuildTiming.log, matching 355-file source manifests, exact pins and independently hashed all 26 baseline-different root sources. Both DLLs are PE32 x86 and the Debug DLL identity matches its PDB. Debug ran on the second runner while Release ran on the first. This is native build validation, not an installed-game test.
