# Hated Diplomacy baseline religion and corporation count codec

Read-only source `HatedCivicReligionDiplomacy` is `a9c1a754b5e9b64e10ceaa22fd02fa78f3718785`. The previous assistant head was `20d0dae725ac7501541808bab3acd642d6d4e9bb`.

The unmarked [`CvPlayer::read` calls at lines 14321–14322](https://github.com/SuperXANA/AdvCiv/blob/20d0dae725ac7501541808bab3acd642d6d4e9bb/CvGameCoreDLL/CvPlayer.cpp#L14318-L14327) still used byte-sized counters for both maps, and the [writer at line 14718](https://github.com/SuperXANA/AdvCiv/blob/20d0dae725ac7501541808bab3acd642d6d4e9bb/CvGameCoreDLL/CvPlayer.cpp#L14713-L14719) still emitted player version 22. Stock 1.14 player version 23 uses `short` maps. Reading stock version 23 at the old widths shifted the fields that followed. Counts above 127 could also wrap in memory.

[Correction `b23e3471`](https://github.com/SuperXANA/AdvCiv/commit/b23e34719d94c3b3516b1a5092f3691f7809e6dd) restores the exact baseline player version 23 writer, newer width, and legacy conditional byte reader. `CvGame` already had the baseline game version 28 repair and is unchanged. Hated's separate `CvPlayerAI` version 23 counters and all XANA-marked feature code are untouched. Old Hated game-v28 saves that already contained wrapped byte counts are not automatically repaired by the baseline pre-v28 rebuild gate.

`python3 tests/hated-baseline-counts/check.py` passed 500 exact-source v22/v23 alignment checks, a v23 writer control, and four existing game repair gate tests under strict C++03 with ASan/UBSan and exceptions disabled. `--expect-original` reproduced width mismatch, signed-byte wrap, and restored-count truncation even through the old-game repair. Existing Hated v23 AI stream, typed keys, optional XML and conversion refresh checks passed separately. No Civ IV save was loaded in-game. Transfer the scoped player codec rather than the full validation overlay.

## Native validation

Exact [candidate 6f0c79fa15134401ef99128c66cd9f41edac1753](https://github.com/SuperXANA/AdvCiv/commit/6f0c79fa15134401ef99128c66cd9f41edac1753) passed [run 47642453909](https://github.com/SuperXANA/AdvCiv/actions/runs/47642453909) using MSVC 7.1 and the pinned complete 1.14 overlay. Both extracted MSBuild logs reported 0 warnings and 0 errors. Each 349-file manifest matched local inputs, and the Debug PDB matched the DLL.

| Configuration | DLL and MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47642453909/artifacts/15983999603) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47642453909/artifacts/15984044461) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47642453909/artifacts/15984059910) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47642453909/artifacts/15985240570) |
