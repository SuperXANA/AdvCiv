# Promotion expiry across unit conversion

Read-only [feature source `5f0e1235780e19a81a09aba91234bb0487489fcf`](https://github.com/SuperXANA/AdvCiv/commit/5f0e1235780e19a81a09aba91234bb0487489fcf), prior [assistant snapshot `e93b2b6090cf2baa6146503bc58dc8819f02f0ab`](https://github.com/SuperXANA/AdvCiv/commit/e93b2b6090cf2baa6146503bc58dc8819f02f0ab).

[Original source line 366](https://github.com/SuperXANA/AdvCiv/blob/e93b2b6090cf2baa6146503bc58dc8819f02f0ab/CvGameCoreDLL/CvUnit.cpp#L366) · [Scoped source correction](https://github.com/SuperXANA/AdvCiv/commit/beeaff8387e888464ab721142b19417f3f2293f2).

CvUnit::convert called setHasPromotion on the new instance for every carried flag but did not carry its absolute deadline. Upgrading or gifting a unit could restart a metadata timer or lose a finite event timer. The fix restores the source deadline for held promotions only, preserving zero, infinite and finite values. Newly granted destination-type free promotions keep their normal timers. No saved field or format changed.

## Focused verification

`python3 tests/promotion-expiry/convert-check.py`

480 strict C++03 exception-disabled ASan/UBSan cases (original 216 deadline mismatches, corrected zero, no changes to target-only rules). Carried values retain zero, infinite and finite absolute deadlines. Destination-only built-in free promotion timing remains unchanged. No installed Civ4 XML, UI, or gameplay was exercised.

## Full DLL build

[Run 47557842547, attempt 1](https://github.com/SuperXANA/AdvCiv/actions/runs/47557842547) built exact [`e608c132e643b9850f247d99bf1d73f53f157632`](https://github.com/SuperXANA/AdvCiv/commit/e608c132e643b9850f247d99bf1d73f53f157632). Both configurations used MSVC 7.1 and their extracted MSBuild logs reported zero warnings and zero errors. Checked all four ZIPs, exact pins, 349-file manifests, seven independently checked feature input hashes, and the Debug DLL/PDB identity.

| Configuration | DLL archive | Source diagnostics |
| --- | --- | --- |
| Release | [15948104860](https://github.com/SuperXANA/AdvCiv/actions/runs/47557842547/artifacts/15948104860) | [15949245801](https://github.com/SuperXANA/AdvCiv/actions/runs/47557842547/artifacts/15949245801) |
| Debug | [15949620959](https://github.com/SuperXANA/AdvCiv/actions/runs/47557842547/artifacts/15949620959) | [15948744717](https://github.com/SuperXANA/AdvCiv/actions/runs/47557842547/artifacts/15948744717) |

This validates the conversion correction. The event XML default is a separate source commit and build. Actual gift, upgrade and game saves have not been exercised.
