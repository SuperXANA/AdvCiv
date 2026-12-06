# AdvCiv validation and source follow-up — 2026-12-06

The [previous ledger](https://github.com/SuperXANA/AdvCiv/blob/a94ced3ba6c788da08636e1594b6f356749a72a0/docs/reviews/coverage-2026-12-05-rotation-followup.json) matched all 83 AdvCiv and 12 MLPCiv heads at intake. `1.14` and user sources stay read-only. The tested preparations are isolated branches, not whole-branch merge candidates.

| Area | Reviewed source and disposition |
|---|---|
| SQLite | The existing transaction-ownership correction was dispatched on the pinned static SQLite project. The C++ fix and inactive production schema were unchanged during build preparation. [Schema transaction](https://github.com/SuperXANA/AdvCiv/blob/79a54797aed7af2f59760b5d2a56348ff3e59d47/CvGameCoreDLL/CvDatabaseManager.cpp#L265-L323) |
| Vote Counter | Version 27 and missing legacy count repair regressed pinned 1.14 save handling. Restored version 28 and the pre-28 repair without changing vote serialization or the XANA blocks. The focused fixture and existing vote stream cases passed. [Original writer](https://github.com/SuperXANA/AdvCiv/blob/1733a2b8f67d239ee8a9a2471074a9bb3d87554b/CvGameCoreDLL/CvGame.cpp#L9191-L9196) · [Baseline repair](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvGame.cpp#L9454-L9491) · [Correction](https://github.com/SuperXANA/AdvCiv/commit/b7536d2bc865ce93f33932ff1761e9340482222e) |
| Equipment Trades | Compact armory writes accepted invalid deltas, and duplicate equipment could be valued twice but handed over once. Reject invalid writes and preflight both lists before valuation or payment. The actual extracted C++03 armory and deal fixtures passed with ASan/UBSan. The save layout is unchanged. [Armory source](https://github.com/SuperXANA/AdvCiv/blob/9f4f4ba036c602bdebb764eefc8ac4f871bac3c8/CvGameCoreDLL/CvPlayer.cpp#L4252-L4300) · [Deal source](https://github.com/SuperXANA/AdvCiv/blob/9f4f4ba036c602bdebb764eefc8ac4f871bac3c8/CvGameCoreDLL/CvDeal.cpp#L141-L160) · [Correction](https://github.com/SuperXANA/AdvCiv/commit/73f02bbefe13330baf0e6e7d0093c0cb8c6cf30c) |

## Native outcomes

| Feature | Exact candidate and run | Release | Debug |
|---|---|---|---|
| sqlite | `21605e185bdabaca63cc4655cffa22fe72622a4e` · [Run 47616018703](https://github.com/SuperXANA/AdvCiv/actions/runs/47616018703) | Build succeeded. 0 Warning(s) 0 Error(s) [Archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47616018703/artifacts/15973627972) | Build succeeded. 0 Warning(s) 0 Error(s) [Archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47616018703/artifacts/15972769836) |
| vote | `807a83ae7f4bdc4d9501a7a13740dab3e884151f` · [Run 47616828345](https://github.com/SuperXANA/AdvCiv/actions/runs/47616828345) | Build succeeded. 0 Warning(s) 0 Error(s) [Archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47616828345/artifacts/15974320091) | Build succeeded. 0 Warning(s) 0 Error(s) [Archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47616828345/artifacts/15974285247) |

The ledger records the exact downloaded artifact, input, DLL, and symbol evidence where available. No live Civ IV save/load or SQLite production activation was performed. Previously documented skips remain unchanged.
