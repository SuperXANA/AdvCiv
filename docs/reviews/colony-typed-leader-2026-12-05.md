# Typed colony leader preference — 2026-12-05

Read-only `LeaderSpecificColonySplitVassal` at `c2c8690c4854482f98ea3ceae2974586e5d1503d`. Reused `ColonyLeaderBuild-ChatGPT`, previously `7ecb44c226cb1e165d65419832dcb14a8a3d0dd4`. Correction [`d29c27c`](https://github.com/SuperXANA/AdvCiv/commit/d29c27c34c5bfc3e15125f5ceba9ae0c93c241de).

COLONY-20261205-03. [CvLeaderHeadInfo::readPass2, CvInfo_Civilization.cpp:1088–1097](https://github.com/SuperXANA/AdvCiv/blob/7ecb44c226cb1e165d65419832dcb14a8a3d0dd4/CvGameCoreDLL/CvInfo_Civilization.cpp#L1088-L1097) stored a numeric index from the global info map as a leader preference. A technology and a leader may share an index. In the pinned registries, `TECH_MEDITATION` and `LEADER_ALEXANDER` both use index 1. [CvPlayer::splitEmpire](https://github.com/SuperXANA/AdvCiv/blob/7ecb44c226cb1e165d65419832dcb14a8a3d0dd4/CvGameCoreDLL/CvPlayer.cpp#L17422-L17425) could then apply the configured preference to Alexander.

Before storing a nonempty reference, the revised reader checks bounds and the canonical leader name. An invalid reference resolves to `NO_LEADER`. Omission or empty text preserves the current value, and `NONE` clears it. Valid forward and modular references still resolve during the existing second pass. No score, filter, slot, schema, or live XML record changed.

`python3 tests/colony-optional/check.py --typed-negative-control CvInfo_Civilization.cpp.original` passed all 200 existing optional sequences and eight typed rejection and recovery sequences in strict C++03 and under ASan/UBSan. The earlier optional-field control still detects its original assertion, and the pre-patch typed control independently shows the wrong leader ID. These compile actual reader bodies with XML and registry stand-ins. Civ IV XML initialization and actual colony creation remain unverified.

## Native verification

[Run 47540150006](https://github.com/SuperXANA/AdvCiv/actions/runs/47540150006), attempt 1, completed successfully on exact commit [`1052076b386dea620863f3fea137adad2f5dcfc9`](https://github.com/SuperXANA/AdvCiv/commit/1052076b386dea620863f3fea137adad2f5dcfc9). The complete baseline `5970334b64a875b5cdb370c94fc9a98db4eacda6` retained all 872 baseline paths and overlaid corrected feature `d29c27c34c5bfc3e15125f5ceba9ae0c93c241de`. The actual `dll-build` workflow `60974194bd02d49e9acd81d31e6d929d921fcb6c` was copied with its three source pins filled in.

| Configuration | Actual MSBuild | DLL and logs | Source diagnostics |
|---|---|---|---|
| Release | 0 warnings, 0 errors | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47540150006/artifacts/15943080291) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47540150006/artifacts/15943090455) |
| Debug | 0 warnings, 0 errors | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47540150006/artifacts/15942199761) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47540150006/artifacts/15942826118) |

All four ZIPs were downloaded and extracted. Archive digests and extracted members were checked. The actual MSBuild Build.log files show successful compilation and linking. The exact-run source provenance and both 349-input manifests match. The edited source hashes were independently checked against the tested Git blobs. Builder output checksums and PE32 x86 DLL headers were verified.

- Release DLL SHA-256 `2b8c82054597b7a38b48d415c148d550f88aaab99153e1b6312b87bf0662cf64` (6565888 bytes).
- Debug DLL SHA-256 `3c2ac81de6a9b34a55907bef205111c18da390156c477781f89dbe3d04a85200` (25194496 bytes).
- Debug PDB SHA-256 `0147012167663549df09e322c711dc2bddb4503919de174046ed6dbf30a80b31`. Its GUID `c6cd8833-275a-457a-b302-fe3aeff49e05` and age 1 match the DLL.
- Source manifest SHA-256 `2b383e24d32316a6df572733e14e7f8f238d0cc8d12dedd5a7ec0e4915a1ee8a` in both configurations.

Both jobs completed on the original run after runner assignment resumed. The underlying reason for the earlier queue delay was not established. No Civ IV gameplay or save/reload verification was performed.
