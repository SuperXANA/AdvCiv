# Portal Mist unit technology prerequisites — 2026-12-05

Finding PORTAL-20261205-01. Read-only source: `mlp-portal-mist` at [c3f3970](https://github.com/SuperXANA/AdvCiv/commit/c3f39704d411a7f921a091646147cbc3d5eaf382), co-authored by Claude. Previous assistant head: [6ecc705](https://github.com/SuperXANA/AdvCiv/commit/6ecc705cce808ef7b4c05ca5626581486a8d175e).

[PortalNetwork::chooseUnit, original lines 887–917](https://github.com/SuperXANA/AdvCiv/blob/6ecc705cce808ef7b4c05ca5626581486a8d175e/CvGameCoreDLL/PortalNetwork.cpp#L887) promises units for which the recipient has the technology, but only checks `getPrereqAndTech()`. It omits `getPrereqAndTechs(i)`. [Pinned 1.14's CvPlayer::canTrain](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvPlayer.cpp#L5162) checks both.

The supplied world XML includes Maceman and Infantry in recruit and raider pools. Pinned 1.14's Maceman needs Civil Service plus Machinery; Infantry needs Assembly Line plus Rifling. Civil Service is reachable without Machinery and Assembly Line without Rifling. Thus a normally configured portal can select a unit before the recipient knows every required technology.

[Correction 301956e](https://github.com/SuperXANA/AdvCiv/commit/301956e2ee888560fbe6936a02d1b541211acdd0) adds a C++03 loop before candidate insertion. A missing additional technology excludes the candidate. Recruits and raiders both use the same existing recipient technology team. Resource, production, religion and other training requirements retain the original portal behavior; this does not substitute the broader `canTrain` policy. Valid pools retain their ordering, weights and RNG draws. Existing markers and all code outside the 14-line insertion are preserved. No explicit C++ exception syntax is added.

The [host regression](https://github.com/SuperXANA/AdvCiv/blob/301956e2ee888560fbe6936a02d1b541211acdd0/tests/portal/check_unit_techs.py) extracts the actual chooser body and compiles it with `-std=c++03 -pedantic-errors -Wall -Wextra -Werror -fno-exceptions -fsanitize=undefined -fno-sanitize-recover=all`. All 36 cases pass. Two original valid controls pass and four independently run missing-secondary controls fail on the original source. Coverage includes recruits/raiders, absent/known primary and secondary prerequisites, every required secondary prerequisite, recipient-team isolation, empty pools without an RNG draw, and all five boundaries of an unchanged 2:3 weighted choice. These are host results, separate from native DLL validation.

## Native verification

[Run 47508107459](https://github.com/SuperXANA/AdvCiv/actions/runs/47508107459), attempt 1, completed successfully on exact commit [e84a31b](https://github.com/SuperXANA/AdvCiv/commit/e84a31bf8243d6e82ba81fab359fa00b07f4a9da): `e84a31bf8243d6e82ba81fab359fa00b07f4a9da`.

Prepared from complete 1.14 commit `5970334b64a875b5cdb370c94fc9a98db4eacda6`, overlaid with selected feature commit `301956e2ee888560fbe6936a02d1b541211acdd0`. Every one of the 872 baseline files is retained; 353 root source inputs are present. The actual workflow from `dll-build` commit `60974194bd02d49e9acd81d31e6d929d921fcb6c` is copied exactly except the three provenance pins. The only DLL source delta from previously tested Portal head `6ecc705` is `PortalNetwork.cpp`.

| Configuration | Actual MSBuild result | Verified artifacts |
|---|---|---|
| Release | MSVC 7.1; 0 warnings, 0 errors | [DLL and Build.log](https://github.com/SuperXANA/AdvCiv/actions/runs/47508107459/artifacts/15927774272) · [source verification](https://github.com/SuperXANA/AdvCiv/actions/runs/47508107459/artifacts/15927838690) |
| Debug | MSVC 7.1; 0 warnings, 0 errors | [DLL, PDB and Build.log](https://github.com/SuperXANA/AdvCiv/actions/runs/47508107459/artifacts/15928122604) · [source verification](https://github.com/SuperXANA/AdvCiv/actions/runs/47508107459/artifacts/15928192276) |

All four ZIP sizes and SHA-256 digests matched GitHub metadata. Each archive was extracted and its file contents compared. Both actual MSBuild `Build.log` files were read; each shows `PortalNetwork.cpp` compiling and a successful Rebuild with zero warnings/errors. The Release job used `civ4-build-runner`; Debug used `civ4-build-runner-2`.

Both expected/Windows source manifests matched all 353 root names in the exact tested tree. Their SHA-256 is `70dfc142f35c914c19562e5e3c3ae9fba95fbf14707f85887699654156537e45`. All commit, configuration, run/attempt and compiler provenance fields match. The four Portal source files were independently checked against their Git blob IDs and SHA-256s. Comparing the previous Portal manifest confirms only `PortalNetwork.cpp` changed.

The downloaded logs and binaries match the builder's output checksums. Both DLLs are PE32 x86:

- Release: 6,602,752 bytes; SHA-256 `6c6bc223d042bcfd49215f11f61edb938149ec415924d63f0b1a31613b074283`.
- Debug: 25,337,856 bytes; SHA-256 `f1355534dc670d1ac89b743922f28b61ea3f5b405501d4d15861d827748002e3`.
- Debug PDB: 70,913,024 bytes; SHA-256 `cf02920e1579c3975a438a3e1575237d8cd390b9844d8e1494e9593de16c9d24`. Its MSF7 identity matches the DLL's RSDS GUID `20426fc4-4452-40c7-9c73-37ce348cd853`, age 1.

The earlier runner-allocation blocker is resolved. No compiler correction or duplicate build was required. This result validates the DLL build, not Civ IV gameplay. Exercise both a portal recruit and a raid with an additional unit technology missing and then known.
