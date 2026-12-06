# Promotion expiry deadline arithmetic

The authored branch `PromotionTimedExpireTurns` remains at `5f0e1235780e19a81a09aba91234bb0487489fcf`. The existing isolated branch advanced from `fa812bd1d458a16a04d5515e3d88f0ebc5469400` with the [arithmetic correction](https://github.com/SuperXANA/AdvCiv/commit/d090e5343004a53a9d5dfa2021aa09c4b2ddec1a).

`CvUnit::setHasPromotion` and `CvUnit::applyEvent` previously scaled a duration using signed `int` multiplication and then added the current turn, which could overflow independently. At turn zero, a one-turn grant on 67% speed rounded down to zero and was stored as **no deadline**. The expiry loop then skipped it indefinitely. [Previous metadata path](https://github.com/SuperXANA/AdvCiv/blob/fa812bd1d458a16a04d5515e3d88f0ebc5469400/CvGameCoreDLL/CvUnit.cpp#L10475-L10496) · [Previous event path](https://github.com/SuperXANA/AdvCiv/blob/fa812bd1d458a16a04d5515e3d88f0ebc5469400/CvGameCoreDLL/CvUnit.cpp#L11738-L11755)

Both grant paths now share one calculation. Intermediate arithmetic is 64-bit and a deadline beyond the signed save field's range is stored as `INT_MAX`. A finite deadline that would collide with the zero sentinel uses turn 1. Normal rounding, zero/negative duration meanings, removal, and the save format are unchanged. No XANA boundary markers were changed. [Helper](https://github.com/SuperXANA/AdvCiv/blob/d090e5343004a53a9d5dfa2021aa09c4b2ddec1a/CvGameCoreDLL/CvUnit.cpp#L10396-L10411)

## Verification

- The actual extracted grant and expiry paths passed 40 C++03 ASan/UBSan scheduling cases with exceptions disabled. The original failed the turn-zero case and raised signed-overflow diagnostics for both forms of overflow in both paths. The 480 conversion, 405 deadline-codec, 56 optional event XML, and 49 promotion-help checks also passed.
- [Native run 47620822856](https://github.com/SuperXANA/AdvCiv/actions/runs/47620822856) built [exact candidate `2ad9d9c5f022dab76ef1161f21db393aeb71dc2f`](https://github.com/SuperXANA/AdvCiv/commit/2ad9d9c5f022dab76ef1161f21db393aeb71dc2f), with complete `1.14` baseline `5970334b64a875b5cdb370c94fc9a98db4eacda6` and actual workflow `60974194bd02d49e9acd81d31e6d929d921fcb6c` pinned. Both MSVC 7.1 configurations report **0 warnings and 0 errors** in their extracted MSBuild `Build.log` files. Both 349-file source manifests matched the prepared tree, and the Debug DLL's PDB GUID and age matched.

| Configuration | DLL and extracted log archive | Source evidence |
|---|---|---|
| Release | [15975831554](https://github.com/SuperXANA/AdvCiv/actions/runs/47620822856/artifacts/15975831554) | [15975916051](https://github.com/SuperXANA/AdvCiv/actions/runs/47620822856/artifacts/15975916051) |
| Debug | [15975308904](https://github.com/SuperXANA/AdvCiv/actions/runs/47620822856/artifacts/15975308904) | [15975333658](https://github.com/SuperXANA/AdvCiv/actions/runs/47620822856/artifacts/15975333658) |

The scoped source correction can be transferred with the earlier promotion fixes after an in-game event grant, turn-zero expiry, upgrade, and save/reload check. Do not merge the full build overlay. Previously saved zero deadlines cannot reveal whether the old code originally intended a finite grant. No live game or save was modified or loaded.
