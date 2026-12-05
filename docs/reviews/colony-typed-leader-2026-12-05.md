# Typed colony leader preference — 2026-12-05

Read-only `LeaderSpecificColonySplitVassal` at `c2c8690c4854482f98ea3ceae2974586e5d1503d`. Reused `ColonyLeaderBuild-ChatGPT`, previously `7ecb44c226cb1e165d65419832dcb14a8a3d0dd4`. Correction [`d29c27c`](https://github.com/SuperXANA/AdvCiv/commit/d29c27c34c5bfc3e15125f5ceba9ae0c93c241de).

COLONY-20261205-03. [CvLeaderHeadInfo::readPass2, CvInfo_Civilization.cpp:1088–1097](https://github.com/SuperXANA/AdvCiv/blob/7ecb44c226cb1e165d65419832dcb14a8a3d0dd4/CvGameCoreDLL/CvInfo_Civilization.cpp#L1088-L1097) stored a numeric index from the global info map as a leader preference. A technology and a leader may share an index. In the pinned registries, `TECH_MEDITATION` and `LEADER_ALEXANDER` both use index 1. [CvPlayer::splitEmpire](https://github.com/SuperXANA/AdvCiv/blob/7ecb44c226cb1e165d65419832dcb14a8a3d0dd4/CvGameCoreDLL/CvPlayer.cpp#L17422-L17425) could then apply the configured preference to Alexander.

Before storing a nonempty reference, the revised reader checks bounds and the canonical leader name. An invalid reference resolves to `NO_LEADER`. Omission or empty text preserves the current value, and `NONE` clears it. Valid forward and modular references still resolve during the existing second pass. No score, filter, slot, schema, or live XML record changed.

`python3 tests/colony-optional/check.py --typed-negative-control CvInfo_Civilization.cpp.original` passed all 200 existing optional sequences and eight typed rejection and recovery sequences in strict C++03 and under ASan/UBSan. The earlier optional-field control still detects its original assertion, and the pre-patch typed control independently shows the wrong leader ID. These compile actual reader bodies with XML and registry stand-ins. Civ IV XML initialization and actual colony creation remain unverified.

## Native verification

[Run 47540150006](https://github.com/SuperXANA/AdvCiv/actions/runs/47540150006) is pinned to exact prepared commit `1052076b386dea620863f3fea137adad2f5dcfc9`. The complete 1.14 tree at `5970334b64a875b5cdb370c94fc9a98db4eacda6` retains all 872 baseline files, including 357 unchanged baseline-only DLL files, with 349 root compile inputs. Workflow `60974194bd02d49e9acd81d31e6d929d921fcb6c` is copied with its three provenance pins filled.

Observed 2026-12-05T16:14:30Z UTC. Both jobs are queued without an assigned runner. Neither configuration has started MSBuild. No actual Build.log or DLL was produced at this checkpoint. Follow this run before reporting native results.
