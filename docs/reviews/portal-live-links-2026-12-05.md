# Portal Mist disruption between turn updates

PORTAL-20261205-LIVE-LINK. Read-only Claude co-authored source: [c3f39704](https://github.com/SuperXANA/AdvCiv/commit/c3f39704d411a7f921a091646147cbc3d5eaf382). Prior assistant overlay: [babace6b](https://github.com/SuperXANA/AdvCiv/commit/babace6bd27ccf967008ec49832b70d9aab15076). Correction and tested commit: [535886be](https://github.com/SuperXANA/AdvCiv/commit/535886befce5be5d2451d7d9270c124d89413c9e).

The turn update caches the mist's link state, player, and managing city. Before the next update, the previous player's cached active flag could continue to qualify a mist for events or portal-related attitude after losing the site or the managing city. Trade already checked some of those transitions but still counted a cached link on a severed network or on a site blocked by a visible enemy. A fresh query now validates the cached manager against current ownership, feature, network, enemy visibility, and city disorder. This does not assign a new manager, rebuild player caches, or change the owning team's trade-tech gate. Newly eligible links are still assigned by the existing lifecycle.

- [PortalNetwork.cpp:331–371](https://github.com/SuperXANA/AdvCiv/blob/535886befce5be5d2451d7d9270c124d89413c9e/CvGameCoreDLL/PortalNetwork.cpp#L331) — active-manager, active-link count, and plot eligibility.
- [PortalNetwork.cpp:386–409](https://github.com/SuperXANA/AdvCiv/blob/535886befce5be5d2451d7d9270c124d89413c9e/CvGameCoreDLL/PortalNetwork.cpp#L386) — commerce query.
- [check_live_link.py](https://github.com/SuperXANA/AdvCiv/blob/535886befce5be5d2451d7d9270c124d89413c9e/tests/portal/check_live_link.py) — executes the extracted production queries in C++03 against stand-ins. The original source fails the ownership-change case, the correction passes all disruption cases, and all three prior portal checks pass.

## Windows MSVC 7.1 Release

The tested branch descends from pinned AdvCiv 1.14 at 5970334b64a875b5cdb370c94fc9a98db4eacda6 and retains all 362 baseline DLL paths. All 366 tracked DLL-subtree inputs were byte-verified before compilation. The SHA-256 of the complete source manifest is 45b69789496b783a04a6356708783fda87f100016eb9c5ae2ba677ccc8c1c634. Generated logfile configuration and the host's existing Makefile.user are not tracked inputs.

1. The initial direct SSH attempt on CIV4-BUILD-SYS ended with 0 warnings and 2 errors in MSBuild. The archived bin/fastdep.exe had identical bytes to the starting host copy but lacked Windows execute access. NMAKE reported U1077 with return code 0x1 from fastdep.exe, followed by MSB3073. This was a staging failure, so its output DLL is not a verified build.
2. The retry on CIV4-BUILD-SYS2 restored execute permissions on the unchanged tools in the isolated staging directory. The SDK script's Release invocation completed in 00:04:16.49 with 0 warnings and 0 errors, exit 0, using VC++ 13.10.6030. The actual MSBuild file log records PortalNetwork.cpp compilation and linking. The downloaded output matches the Windows-side hash and is a 6,606,848-byte PE32 x86 DLL, SHA-256 5e35a9161388c894dde1305a61bff7357c4da675b94f82b880418cc44159d581.

Both previous workspaces were restored. These were direct SSH runs, so there is no Actions run ID or URL. The conversation links the actual MSBuild logs and the verified DLL. This exact commit was validated in Release only, and the Civ IV runtime, real XML loading, multiplayer, and save/reload were not exercised.

For an installed test, start a new game with a configured source leader and a linked mist, play several turns, then save and reload with the same feature DLL. After reload, cut the route, trigger managing-city disorder, or move a visible enemy onto the mist without ending the turn. Revisit the event eligibility and trade/attitude refresh paths, then restore the route and verify the normal next-turn relink. Keep the city screen's cached display and fresh trade query distinct when observing results.
