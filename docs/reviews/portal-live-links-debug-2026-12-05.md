# Portal Mist live-link correction, Debug validation

Follow-up to [the Release review](portal-live-links-2026-12-05.md). The exact tested correction was [535886be](https://github.com/SuperXANA/AdvCiv/commit/535886befce5be5d2451d7d9270c124d89413c9e) on the independent PortalMist-ChatGPT overlay of the read-only 1.14 baseline. No source changed in this follow-up.

- CIV4-BUILD-SYS2, direct SSH SDK script, Debug. Clean staging with no pre-existing object files. All 366 archived input hashes matched before the machine-specific Makefile.user override. The override used the builder's existing VC++ 2003 configuration, with compiler 13.10.6030.
- MSBuild console records PortalNetwork.cpp compilation and DLL linking, 0 warnings, 0 errors, exit 0, elapsed 00:03:46.21. The SDK script emits MSBuild output directly and no separate file log was generated. The prior workspace was restored. This direct run has no Actions URL.
- Downloaded PE32 x86 Debug DLL (25,341,952 bytes) and matching build's PDB (70,921,216 bytes) match the Windows-side SHA-256 hashes recorded in the ledger. The DLL also matched the fresh Project/Debug output byte-for-byte on the host.
- All four Portal Mist regression scripts passed against the exact correction. No Civilization IV runtime, real XML load, save/reload or multiplayer test was performed.
