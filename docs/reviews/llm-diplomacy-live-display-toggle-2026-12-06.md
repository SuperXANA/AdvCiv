# Honor the live LLM diplomacy display toggle

Reviewed user-authored assistant-branch head [`0e21925b`](https://github.com/SuperXANA/AdvCiv/commit/0e21925b7e917852c9801e7805da182303dc2e40) and kept its existing transport settings, text wrapper, loopback mock, and defaults. The independent 1.14 baseline is unchanged.

[`CyGlobalContext.setDefineINT`](https://github.com/SuperXANA/AdvCiv/blob/0e21925b7e917852c9801e7805da182303dc2e40/CvGameCoreDLL/CyGlobalContextInterface2.cpp#L19-L22) changes the active define through [`CvGlobals::setDefineINT`](https://github.com/SuperXANA/AdvCiv/blob/0e21925b7e917852c9801e7805da182303dc2e40/CvGameCoreDLL/CvGlobals.cpp#L880-L886). Setting `LLM_DIPLOMACY_ENABLED` to zero through that API already prevented new requests. The [native display getter](https://github.com/SuperXANA/AdvCiv/blob/0e21925b7e917852c9801e7805da182303dc2e40/CvGameCoreDLL/CvInfo_Civilization.cpp#L1564-L1571) still returned cached text and spent a display use and asynchronous RNG draw.

The getter now preserves its nonblocking completion poll, then returns empty when disabled so Python uses authored XML. It neither starts new requests nor changes existing cache, lifetime, or generation rules. Work already in progress can be reaped while display is disabled.

The strict C++03 test builds the actual display getter and manager, using stand-ins for the game and worker completion. The old-source control fails on the first disabled display. The patched test covers a live zero-to-one transition, continued polling, no disabled RNG draws, all three uses retained for re-enabled display, and selection of an already-completed response only after re-enabling. No actual network or Civ IV executable is required or claimed.
