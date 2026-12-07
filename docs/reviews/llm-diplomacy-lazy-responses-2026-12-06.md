# LLM diplomacy cache allocation

- Read-only base: `1.14` at `5970334b64a875b5cdb370c94fc9a98db4eacda6`.
- Read-only source: `LLMDiplomacyTextGeneration` at `5d12da1af2d4e6f9048d02f7e79eccb66c39051e`.
- Reviewed assistant parent: `LLMDiplomacyTextBuild-ChatGPT` at `06a80e3e4f1f43d420242209757b5cf5448dd425`.

[`CvGame::init`](https://github.com/SuperXANA/AdvCiv/blob/06a80e3e4f1f43d420242209757b5cf5448dd425/CvGameCoreDLL/CvGame.cpp#L65-L77) and [`CvGame::onAllGameDataRead`](https://github.com/SuperXANA/AdvCiv/blob/06a80e3e4f1f43d420242209757b5cf5448dd425/CvGameCoreDLL/CvGame.cpp#L9357-L9363) initialize the local response cache. [`CvDynamicDiploManager::setInitialItems`](https://github.com/SuperXANA/AdvCiv/blob/06a80e3e4f1f43d420242209757b5cf5448dd425/CvGameCoreDLL/CvDynamicDiploManager.cpp#L60-L69) constructed a separately allocated empty response object for every player/comment pair. The shipped `MAX_PLAYERS` of 19 and 110 `DiplomacyInfo` records yield 2,090 response objects on each startup or save load, even when dialogue stays entirely on XML. This is an allocation count, not a load-time benchmark.

The patch keeps the same pointer and request-state matrix dimensions, initially with NULL response objects. Only a valid main-thread reservation instantiates the response for that pair. Existing cold-slot read results are unchanged because the old object had no groups and returned zero, false, or empty. The worker still does not allocate. Repeat reservations preserve object identity and group order, and reset releases the live objects before clearing the old session. No XML, Python, transport, object layout, or save fields changed.

The existing strict C++03 actual-source fixture now checks allocation-free cold reads, worker rejection on a dormant slot, independent pairs, object reuse on repeated reservation, and reset deletion plus old-generation rejection. The Windows/game APIs remain stubs. No prompt producer or live Civ IV run is claimed.

## Native validation

[Exact tested commit f5e7b0f32f8bab5267b350cf7d570e178e5c340e](https://github.com/SuperXANA/AdvCiv/commit/f5e7b0f32f8bab5267b350cf7d570e178e5c340e) passed both configurations of the [MSVC 7.1 run](https://github.com/SuperXANA/AdvCiv/actions/runs/47720555774). The extracted MSBuild logs reported zero warnings and errors, both 352-entry manifests matched pinned inputs, and the Debug PDB matched its DLL.

| Configuration | DLL and MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47720555774/artifacts/16017122817) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47720555774/artifacts/16017721522) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47720555774/artifacts/16017681411) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47720555774/artifacts/16017756302) |
