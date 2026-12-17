# Realism diplomatic hover

Deploy [the XML text](../../Assets/XML/Text/CIV4GameText_Realism.xml) alongside the DLL built from [the matching text manager](../../CvGameCoreDLL/CvGameTextMgr.cpp). The hover leaves the diplomatic rules, balancing constants, save layout, Python bindings and random number sequence unchanged.

Open [examples.html](examples.html) locally for nine illustrative English hovers. The names identify the two leaders in each test scenario. The numbers are synthetic snapshots and do not set personality values. See [native build status](../../docs/realism-build-status.md) for compiler verification.

## What the player sees

The regular attitude heading and signed breakdown stay intact. The added lines distinguish four things.

1. **Current trust** uses the rounded trust score and the branch's existing 11 labels. Only the current trust label receives a color. Guarded spans −9 through +9, so its numerical influence can be nonzero.
2. **Long-term bond** uses the 11 existing amity labels. The gap between bond and present, unforced rapport matters. A strong bond that already matches rapport does not itself add a shift.
3. **Outlook** compares the cached target with rounded trust. The strongest supporting memory belongs to that target. Negative deeds have twice the weight before the target is normalized. A favorable memory can appear alongside present distrust. A lower positive target still supports trust, just less strongly. A zero target has no named reason, including when a tiny residual selected a deed before rounding. A neutral profile with a neutral target has no redundant outlook line.
4. **Decision effects** use the current decision getters. The tooltip never says an offer will succeed. Thresholds, prior grants, other refusal checks, UWAI and integer rounding can all matter.

The display reads the already initialized, const diplomacy profile. The old `AI_getTrustReason` filters the cached reason against the sign of present trust. Reading the cached target reason directly in the text manager avoids losing the crossing-sign cases and preserves that getter for other callers. No new evaluation, memory scan, dice roll, turn update or save field is needed.

### Decision rules

| Situation | Explanation shown |
|---|---|
| Off, irrelevant relationship or uninitialized memory | No Realism lines. The existing observer, contact and team eligibility rules still apply. |
| Record only | History and an explicit no-effect notice. No trade, aid, treaty-effect or talk prediction. |
| Contact blocked | History only in active mode. The hover uses `canContact(target, false)` to respect permanent wars and scenario restrictions without running willingness checks. |
| At peace, ordinary and effective attitudes differ | The actual start and end categories for selected resource, civic, religion and request checks. The comparison uses the same default forced attitude as the heading. A zero trust score gets bond-specific wording. |
| Friendly with +1 or Furious with −1 | The forced category for resource trades stays at its endpoint. The [second plea check](../../docs/realism-offers.md) uses effective unforced attitude and can still move. Numerical effects remain independent. |
| Stop-trading request | The team attitude is clamped separately. A distinct team change is shown only when it starts in a different category and actually moves. |
| Direct master and vassal | The treaty blocks the category shift in both directions. A free master may still adjust its aid limit toward a vassal. A vassal skips the multiplier for its master and cannot give this aid to outsiders. |
| Eligible peacetime aid or tribute | Nonzero current trust can adjust the threshold by `(200 + trust) / 200`. The game multiplies before integer division, then accounts for prior grants. The conditional line does not probe private war plans or guarantee an offer reaches that calculation. |
| War with contact possible | Nonzero current trust can adjust the fallback refusal duration by `(200 - trust) / 200` before rounding. Both teams must be free to negotiate and the observer's team must be AI-led. Trade and generosity lines are suppressed. This does not predict a peace offer or a change in war utility. |

Debug adds rounded trust, target, bond, unforced rapport, the permitted shift before clamping, and the observer's total memory count across all subjects. A raw +1 at Friendly is compatible with an unchanged category. The debug shift already includes the mode and direct-vassal restrictions.

### Text and language

Each key has English, French, German, Italian and Spanish text. The new translations are drafts. XML uses the AdvCiv `Civ4GameText` structure, ISO-8859-1 declaration, numeric character references and indexed Civ4 placeholders. Attitudes use their existing localized keys. Valid `MemoryTypes` entries keep their translated descriptions, including quotation marks. Missing, invalid, unresolved or sign-inconsistent reasons are omitted. An accepted request is not reinterpreted as a confirmed change of civic or religion.

The nine custom observation strings cover peaceful cooperation and both directions of shared faith, favorite civic, tensions over enemy trade and shared war. They describe remembered conditions. They avoid inventing a named third party, assigning blame for ending a shared war or asserting that an agreement is still running. A single highlighted deed represents the strongest contribution on the target's side, even when other deeds pull the other way.

## Offline regression

Run either command from the repository root with Python 3.8 or later. The second command includes the first suite and eight intentional in-memory changes. Both use the standard library and read only local files.

```text
python -B Tools/RealismHover/run_tests.py --examples
python -B Tools/RealismHover/check_mutations.py
```

Use `python3` where that is the interpreter name. All 1,403 renders passed. The tests detected all eight deliberately introduced defects, including substituting a raw shift for the comparison of actual categories.

| Group | Renders | Coverage |
|---|---:|---|
| Named examples | 9 | Exact English snapshots and ordered XML keys for Aqasha, Nerath and Rusa Imperio |
| Attitude matrix | 225 | Five player categories × five team categories × three shifts × three trust signs, including intentionally injected states |
| Bond and inertia thresholds | 18 | Both signs, zero gap, 20/12 hysteresis, small nonzero Guarded values and opposing bond and trust |
| Memory and inertia | 19 | Mixed deeds, cancellations, sign reversals, selected reason, ten successive turns with fixed target |
| Reason validation | 13 | Missing or mismatched evidence, unresolved keys, translated descriptions, zero target |
| Modes and restrictions | 29 | Mode 0/1/2, debug, unavailable profile, direct and unrelated vassals, wartime and blocked talks |
| Languages | 1,090 | Every integer score from −100 to 100, all 51 keys in all five languages, indexed argument types and substitution |

[Cases](cases.json) hold inputs, expected keys, English output and notes. [The reader](hover_reader.py) interprets the marked C++ helper statements and their actual text dispatch using a narrow grammar. [Fixtures](fixtures.py) simulate Civ4 getters, the current shift, text substitutions and selected memory calculations. They use exact fractions for the simple inertia sequence and full vividness and similarity for mixed deeds. [The suite](run_tests.py) checks the results. [The defect checks](check_mutations.py) alter source strings in memory only.

**Verification boundary.** The reader does not type-check or link C++, execute the native AI, reproduce every fixed-point rounding detail, load a save or run the Civ4 text engine. The HTML uses illustrative typography. Future in-game checks should cover line wrapping on long translated deeds, text key substitution and colors, direct and third-party hovers, save/reload, and comparison with debug values at both endpoints. Restart between mode changes because the game caches the setting.
