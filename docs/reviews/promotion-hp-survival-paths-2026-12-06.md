# Promotion HP-loss survival through conversion and AI choices

This review starts with XANA's [`4b3ef0e7910b72e7de2f9fe7b5c40674dab6b44a`](https://github.com/SuperXANA/AdvCiv/commit/4b3ef0e7910b72e7de2f9fe7b5c40674dab6b44a) on `PromotionHPDraft-ChatGPT`. It adds a one-HP floor and a false-by-default `bSurviveMaxHPLoss` flag with optional XDR definitions for both HP tags. Read-only `PromotionAltersUnitHPValues` is `d64fade8bb53d8c4bd92521c6a606b323af91025`.

## Conversion

[`CvUnit::convert`, lines 370–380](https://github.com/SuperXANA/AdvCiv/blob/4b3ef0e7910b72e7de2f9fe7b5c40674dab6b44a/CvGameCoreDLL/CvUnit.cpp#L370-L380) installs the destination's promotions before copying the damaged source's damage. A source with maximum 100 and damage 82 converted to a target with a free −25 HP promotion would die at maximum 75 even if the target had the survival flag. The direct promotion path did not see any damage while setting the promotions and the later call to `setDamage` did not check survival. Upgrades and gifts call this same conversion code.

Conversion now applies the same lethal-loss resolver as direct promotion changes. It checks the final promotion set and retains the original raw damage copy where the new maximum did not drop or the incoming damage is not lethal. An unprotected or already delayed-dead unit is not revived. The fix does not alter conversion's broader unit, group or cargo bookkeeping.

## AI promotion selection

[`CvUnitAI::AI_promote`, lines 483–510](https://github.com/SuperXANA/AdvCiv/blob/4b3ef0e7910b72e7de2f9fe7b5c40674dab6b44a/CvGameCoreDLL/CvUnitAI.cpp#L483-L510) can pick a high-scoring promotion that kills the unit. For example, a unit at maximum 100 with damage 95 heals to damage 48 before applying a normal promotion. A −55 HP choice drops the cap to 45 and kills the unit without the flag, even if the promotion ranked highly for a separate combat benefit. The selector now discards only a guaranteed unprotected lethal choice after the existing heal, still accepts protection on the chosen or another active promotion, and exits on delayed death. Nonlethal promotion scores, human choices and forced gameplay changes remain untouched.

## Focused validation

The exact-source C++03 fixtures tested 13,536 conversion and direct-transition cases and ten AI selection cases with ASan/UBSan. The old controls reproduced the 6,341 omitted one-HP rescues and the lethal AI choice. No stock promotion opts in, and this work did not load Civ IV. A signed range policy for unusually large authored values and live upgrade/gift cargo handling remain separate from these corrections.
