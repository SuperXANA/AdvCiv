# Portal Mist typed XML references

Read-only `mlp-portal-mist` at `c3f39704d411a7f921a091646147cbc3d5eaf382`. Reviewed existing assistant head `d73851a7194b224a39693d39b47329ff48f989ac`. The correction is [`fb2a440`](https://github.com/SuperXANA/AdvCiv/commit/fb2a440d6c101a358ab7fd9a8a1e60b3d015925e).

PORTAL-20261205-02. [CvInfo_Portal.cpp, lines 12–23](https://github.com/SuperXANA/AdvCiv/blob/d73851a7194b224a39693d39b47329ff48f989ac/CvGameCoreDLL/CvInfo_Portal.cpp#L12) uses the untyped key/value array loader for recruit, raider and world weights. [World trade tech and leader resolution, lines 42–44 and 77–79](https://github.com/SuperXANA/AdvCiv/blob/d73851a7194b224a39693d39b47329ff48f989ac/CvGameCoreDLL/CvInfo_Portal.cpp#L42) also cast an ID from the global map to a different enumerated category without checking the name. XML tags are text, so an unrelated type can select a valid but wrong entry. An index beyond the expected list can be used by the shared array reader or the [leader cache](https://github.com/SuperXANA/AdvCiv/blob/d73851a7194b224a39693d39b47329ff48f989ac/CvGameCoreDLL/PortalNetwork.cpp#L443).

The correction checks both range and canonical name in each expected registry. Invalid leader profiles are ignored. Invalid list entries are skipped while later entries load. An invalid trade prerequisite disables that trade link, without changing finds, recruits, raiders or events. Omitted, empty and explicit NONE prerequisites retain no-requirement behavior. Existing XML, list defaults, weights and prior unit technology eligibility checks remain unchanged.

`python3 tests/portal/check_typed_metadata.py` passed under strict C++03 with exceptions disabled and UBSan. The actual feature readers and trade gate were compiled with an XML cursor stand-in. The fixture checked two authored world records, all 34 supplied weight pairs and the five commented leader examples, adding fixture leader names for the latter. It also checked rejection, optional values, duplicates, comment traversal and cursor restoration. No invalid shipped literal was found. The actual XDR reader and Civ IV runtime remain untested.

The independent DLL overlay retains all 872 files of the pinned 1.14 baseline `5970334b64a875b5cdb370c94fc9a98db4eacda6`. The copied workflow from `dll-build` `60974194bd02d49e9acd81d31e6d929d921fcb6c` differs only in its three exact provenance pins.

The 36-case Portal unit-technology regression also passed against this source; the previous chooser fix is preserved.

The full MSVC 7.1 build at exact commit `14b86a40c05496e22c4ad63829e8152d6a4c727c` completed successfully in [run 47520647107](https://github.com/SuperXANA/AdvCiv/actions/runs/47520647107), attempt 1.

| Configuration | Actual MSBuild | DLL and logs | Source diagnostics |
|---|---|---|---|
| Release | 0 warnings, 0 errors | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47520647107/artifacts/15933651084) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47520647107/artifacts/15933221689) |
| Debug | 0 warnings, 0 errors | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47520647107/artifacts/15933401253) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47520647107/artifacts/15933750761) |

Downloaded and extracted all four archives with verified sizes and digests. Read MSBuild Build.log from each DLL archive. Compared actual and expected SHA-256 manifests with exact tested tree paths and checked modified source file hashes independently. Verified exact pins, builder checksums, PE32 x86 DLL headers and Debug PDB identity.

- Release DLL SHA-256 `1db90967724ae29d7e91002f140ed33a485d9cb7d3be95df8e568d27eb913775` (6602752 bytes).
- Debug DLL SHA-256 `97403fec1faa5a0b5cdef1cff0099a882cebb557f7bf3487b3164b16d3325f1a` (25341952 bytes).
- Debug PDB SHA-256 `da2f437e984d97d316dcdaf89c860c80a045a758b15721e2bcd691596d6e7069`; matches DLL GUID `5b87b6db-7ab9-474e-a345-98dfa93b5978`, age 1.
- Both 353-input manifests have SHA-256 `f9652b22c4457933b15e7f35f9e0bf485ac146a010ee541b5e45c5547be82ea6`.

Civ IV XML initialization, gameplay and save/reload remain unverified.
