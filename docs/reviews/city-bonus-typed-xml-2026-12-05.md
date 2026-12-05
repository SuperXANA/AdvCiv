# City Bonus typed resource modifiers

Read-only `CityBonusLeaderDiplomacyModifiers` at `084726f21f44dda2f1e8b4e3906da7ae66ce4759`. Reviewed existing assistant head `1488899c9d040f00b772936137dbdb64b656bd22`. The correction is [`bc94cb1`](https://github.com/SuperXANA/AdvCiv/commit/bc94cb1015ebd0a160f1ed36bd2f8a57bc39531c).

CITYBONUS-20261205-04. [CvLeaderHeadInfo::read, line 1071](https://github.com/SuperXANA/AdvCiv/blob/1488899c9d040f00b772936137dbdb64b656bd22/CvGameCoreDLL/CvInfo_Civilization.cpp#L1071) passes the optional `BonusAttitudeChanges` list to the untyped array reader. A global info ID can belong to another category and still be a valid numeric bonus slot. [The reader at lines 282–295](https://github.com/SuperXANA/AdvCiv/blob/1488899c9d040f00b772936137dbdb64b656bd22/CvGameCoreDLL/CvXMLLoadUtility.h#L282) also reports an out-of-range key but does not skip the write. [The schema](https://github.com/SuperXANA/AdvCiv/blob/1488899c9d040f00b772936137dbdb64b656bd22/Assets/XML/Civilizations/CIV4CivilizationsSchema.xml#L204) accepts the key as text.

The feature-local reader checks that the ID is in the bonus registry and resolves back to the same canonical name before using it. It skips unknown, wrong-category or malformed entries and restores the leader cursor. Optional lists and inherited values are retained. Valid nonzero entries still allocate storage on demand. An explicit zero can clear an inherited value, and the last valid repeated entry wins. The shared SDK loader, original XANA markers and attitude calculation are unchanged. No live leader preference data was added.

`python3 tests/city-bonus/check_typed_bonus_list.py` passed 16 cases under strict C++03 with exceptions disabled and UBSan. Tests compile the actual revised local reader with engine cursor stand-ins. They cover comments, empty/absent lists, inheritance, zero values, duplicates, invalid keys and preserving a following entry. This does not run the original out-of-bounds write or exercise Civ IV's XML engine.

The independent DLL overlay retains all 872 files of the pinned 1.14 baseline `5970334b64a875b5cdb370c94fc9a98db4eacda6`. The copied workflow from `dll-build` `60974194bd02d49e9acd81d31e6d929d921fcb6c` differs only in its three exact provenance pins.

The full MSVC 7.1 build at exact commit `0c420b75b908791a6e70608ee959460aa584e642` completed successfully in [run 47520432245](https://github.com/SuperXANA/AdvCiv/actions/runs/47520432245), attempt 1.

| Configuration | Actual MSBuild | DLL and logs | Source diagnostics |
|---|---|---|---|
| Release | 0 warnings, 0 errors | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47520432245/artifacts/15932294994) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47520432245/artifacts/15933360850) |
| Debug | 0 warnings, 0 errors | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47520432245/artifacts/15932639761) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47520432245/artifacts/15933465058) |

Downloaded and extracted all four archives with verified sizes and digests. Read MSBuild Build.log from each DLL archive. Compared actual and expected SHA-256 manifests with exact tested tree paths and checked modified source file hashes independently. Verified exact pins, builder checksums, PE32 x86 DLL headers and Debug PDB identity.

- Release DLL SHA-256 `dd49f7326a5f6fc81d5c05e798793155d29e164c099d004247a68d8f2ee67e21` (6569984 bytes).
- Debug DLL SHA-256 `860687fda01160dfb4f765dfea0059a42242a36b2848949a87ce2ad103c4ff21` (25202688 bytes).
- Debug PDB SHA-256 `0b946698936a1001441afdc36afdc1b657d3ca56f8738ec2f467c2aab5a94364`; matches DLL GUID `b5360be1-a9f1-4777-ab94-55f90fab5ab7`, age 1.
- Both 349-input manifests have SHA-256 `d9092892f858654542c0398c1a64ea5577a3bf468712797b6f319eb4fa0118c3`.

Game startup, XDR validation, and live resource attitude changes remain unverified.
