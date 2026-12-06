# Equipment trade personality prototype

`EquipmentTradePersonality-ChatGPT` is an optional experiment on top of the reduced `EquipmentTradesSave-ChatGPT` snapshot `73f02bbefe13330baf0e6e7d0093c0cb8c6cf30c`. It does not include the independent equipment acquisition draft or the Leader Personality Variant branch. No existing leader records or save fields change.

## Leader XML knobs

In `CIV4LeaderHeadInfos.xml`, put any of these tags inside `LeaderHeadInfo`, immediately after `StrategicBonusRefuseAttitudeThreshold`, in the order below. For a customized MLPCiv schema, carry over the five corresponding declarations and entries instead of replacing that schema with the AdvCiv copy.

| Optional tag | Rule |
|---|---|
| `EquipmentRefuseAttitudeThreshold` | Default refusal threshold for purchases and sales. Omit it to retain the strategic-bonus threshold for AI sellers and no extra threshold for AI buyers. |
| `EquipmentSingleCopyRefuseAttitudeThreshold` | Override when the seller owns exactly one copy of this type. Omit it to use the main setting. |
| `EquipmentMultipleCopiesRefuseAttitudeThreshold` | Override when the seller owns at least two copies of this type, including equipped copies. Omit it to use the main setting. |
| `iEquipmentTradeReserve` | Minimum number of idle copies of this type the AI seller wants left after giving one away, from 0 to 32767. Existing AI-to-AI and unsolicited-offer spare rules still apply. |
| `iEquipmentTradeSupplyPreference` | From -100 to +100. An AI initiating a purchase ranks items from a seller with multiple copies higher for positive values and lower for negative ones. The effect is half strength if none is in use. Zero leaves ranking unchanged. |

As with techs, an AI normally refuses **at or below** the threshold. `ATTITUDE_CAUTIOUS` means Pleased or Friendly is required. `NO_ATTITUDE` (also `NONE`) explicitly disables the attitude check for that setting, even if the main setting or `LEADER_DEFAULTS` would set one. An absent tag inherits from `LEADER_DEFAULTS` if the mod set it there. Team, master, and wartime equipment exceptions remain. A buyer's preference does not block a no-strings gift, a scripted transfer, or an existing deal. It does not increase standing diplomatic attitude.

The proposal score never feeds the quoted price, payment, or deal accounting. Each valid transfer still moves one unused item per type to a recipient who does not own it. The thresholds and reserve never authorize a transfer that the underlying armory rules prohibit.

## Suggested MLPCiv playtest profiles

These are starting values, not roster edits or canon. Enter the attitude names as `ATTITUDE_` followed by the uppercase label in this table.

| Example | Main | Single copy | Multiple copies | Idle reserve | Supply preference |
|---|---|---|---|---:|---:|
| Dragon collector | Cautious | Annoyed | Pleased | 2 | -40 |
| Pimedasus Helendav | Cautious | Pleased | Annoyed | 1 | +40 |
| Twilight Sparkle Prime | Annoyed | Cautious | Furious | 0 | +30 |

At Cautious, the buyer-specific tier permits a singleton but not a duplicate for the example Dragon, and the reverse for the other two. To test proposal ranking independently of refusal, temporarily set both copy tiers to `NO_ATTITUDE`. Give a human seller two eligible equipment types with equal base quotes, one a singleton and the other a duplicate with at least one idle copy. The Dragon should ask for the singleton and a positively tuned leader should ask for the duplicate, at the same quoted gold price. Mark one of the duplicate copies in use to test the stronger ranking effect. Test the reserve separately by asking the AI with reserve 2 to sell with two idle copies and then with three. Use otherwise eligible teams and ensure the recipient armory starts empty for the piece being tested.

## Audit ledger

| Scope | Exact source or prerequisite | Review and validation status |
|---|---|---|
| Personality prototype | Reduced assistant base `73f02bbefe13330baf0e6e7d0093c0cb8c6cf30c` | Reviewed optional leader info loading, seller denial, incoming offers, both sides of counterproposals, balancing and automated equipment proposal selection. Scoped C++03 fixtures and XDR structure checks only. |
| AdvCiv baseline | `5970334b64a875b5cdb370c94fc9a98db4eacda6` | Read only. Source for schema and unchanged leader XML in structural regression checks. |
| User source | `FFHEquipmentTypes` at `d585bfd6a9a3315a0eb351d73d78c84d37cc37f5` | Still not merge-ready. Automatic acquisition/ownership, prerequisite contracts, and mountable equipment XML remain incomplete. No invented gameplay implementation. |
| Existing assistant refs | `EquipmentTradesSave-ChatGPT` at `73f02bbefe13330baf0e6e7d0093c0cb8c6cf30c`, `EquipmentGatesDraft-ChatGPT` at `1fc3d59b0807904187fb8e24909e9d6e3b1d920d` | Unchanged. The latter is a separate acquisition-gates draft, not a prior personality implementation or a superseded ref. |
| MSVC 7.1 DLL and live game | Actual build workflow at `dll-build` `60974194bd02d49e9acd81d31e6d929d921fcb6c` | Skipped for this scoped prototype. There is no live equipment integration to validate from this branch alone. Do not use the inherited workflow copy as evidence: it pins an older source and does not validate this prototype. |

From the prototype checkout, rerun the scoped checks with:

```sh
python3 tests/equipment-trades/check.py
python3 tests/equipment-trades/check_save_order.py
python3 tests/equipment-trades/check_leader_info.py
git show 5970334b64a875b5cdb370c94fc9a98db4eacda6:Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml > /tmp/pinned-advciv-leaders.xml
python3 tests/equipment-trades/check_leader_schema.py /tmp/pinned-advciv-leaders.xml
```

The tests passed for extracted AI and leader-info functions with strict C++03 and exceptions disabled, including all 28 prior save-order cases. The structural check accepted all 54 unchanged baseline leader records and all 1,728 optional tag combinations. These are not a Civ4 XML-load test, a full DLL link, or a live diplomacy test.
