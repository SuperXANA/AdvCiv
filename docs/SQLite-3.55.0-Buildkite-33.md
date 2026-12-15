# SQLite 3.55.0 on the AdvCiv NetMessage branch

[Buildkite #33](https://buildkite.com/xana/advciv/builds/33) · December 15, 2026 · GitHub push · **Passed**

The automatic build produced both Win32 DLLs. Release ran on the second Windows builder. Debug used the same Windows host as the manual tests. Buildkite cleared the previous project outputs and used the pinned PowerShell and NMAKE build steps on each host.

| Configuration | Windows host | MSBuild time | Warnings | Errors | DLL bytes |
|---|---|---:|---:|---:|---:|
| [Release](https://buildkite.com/xana/advciv/builds/33#01a2783c-97a8-485c-a452-39a174644657) | `CIV4-BUILD-SYS2` | 00:04:27.90 | 0 | 0 | 7,262,208 |
| [Debug](https://buildkite.com/xana/advciv/builds/33#01a2783c-97ad-45a5-a21f-d6005a8440cb) | `CIV4-BUILD-SYS` | 00:04:02.81 | 0 | 0 | 26,476,544 |

## What ran

Both jobs compiled all 87 SQLite translation units and the standalone checker. The C and C++ probes required `_MSC_VER == 1310` (MSVC 7.1). The checker executed before the DLL link and reported the same source ID as the local builds.

```text
SQLite runtime 3.55.0, threadsafe=0, source 2026-12-07 14:18:39 c63252be05c68d554991a6c822b67595ea358916c16f2c27d1c611000e56a985
SQLite static check PASS 3.55.0 (UPSERT, JSON, window functions, serialization, numeric checks)
```

The native tests covered UPSERT, scalar and virtual-table JSON, window functions, serialization, deserialization, signed zero and numeric limits. The DLL link used the configuration-specific `sqlite35x\sqlite3.lib` with the NetMessage and SQL command objects. Buildkite checked the copied outputs against the Windows checksums before upload.

## Reproducible inputs

The [pins-only checkout](https://github.com/SuperXANA/AdvCiv/blob/9be3969b45b7f908767cf932a1bb1399cee68d71/.buildkite/dll/pins.env) on `SQLiteNetMessage-3231-ChatGPT` points to the integrated feature commit. The branch name retains its historical version label.

```text
BASE_COMMIT_SHA=5970334b64a875b5cdb370c94fc9a98db4eacda6
FEATURE_COMMIT_SHA=0a8a48fcacb3416446cbd1816c96c878bcc99dc8
WORKFLOW_COMMIT_SHA=28e934c0908f14e9a4d6067f80a9002208e8ed53
FEATURE_SOURCE_REF=pinned-snapshot
```

- [AISurvivor donor · `0a045bc5121a543ec7607e1ba2b5cecc03264e94`](https://github.com/SuperXANA/AdvCiv/commit/0a045bc5121a543ec7607e1ba2b5cecc03264e94)
- [Previous NetMessage commit · `c06eaadafed88ac46bc9b587790055608bbba630`](https://github.com/SuperXANA/AdvCiv/commit/c06eaadafed88ac46bc9b587790055608bbba630)
- [Combined feature · `0a8a48fcacb3416446cbd1816c96c878bcc99dc8`](https://github.com/SuperXANA/AdvCiv/commit/0a8a48fcacb3416446cbd1816c96c878bcc99dc8)
- [Buildkite checkout · `9be3969b45b7f908767cf932a1bb1399cee68d71`](https://github.com/SuperXANA/AdvCiv/commit/9be3969b45b7f908767cf932a1bb1399cee68d71)

The 140 files in `sqlite` and four in `BuildSQLite` match the AISurvivor Git trees. The remaining 380 files in `CvGameCoreDLL` match the earlier NetMessage checkout. An independent reconstruction of the combined tree produced the same Git object ID. The workflow checks the full Git tree before transfer. Its Windows SHA-256 source manifest covers root-level C/C++ files only. Nested files use checksum-based synchronization.

| Git tree | Object ID |
|---|---|
| `CvGameCoreDLL/BuildSQLite` | `9aba2a9fac33959e6fd657dc1a76936b6febe3c1` |
| `CvGameCoreDLL/sqlite` | `5fc1b95e0495f57d0ca090541d61f4b8aa2393d5` |
| `CvGameCoreDLL` | `f1daf5944954667a9518cbaa5650ea1727a9f94b` |

## Build outputs

Both provenance files show the same expected and actual root manifest SHA-256, `cb2f6719f3de5a3a7fbd56d128b389e45e492e949a14e2fbc43749423fe43212`. Both source diffs, warning logs and error logs are empty.

| Configuration | Artifact | SHA-256 from Buildkite output manifest |
|---|---|---|
| Release | `CvGameCoreDLL.dll` | `eb1480a20a08e85ec1358b8a13dc56d21eb0a94aef3af324125df6c26dbd9632` |
| Debug | `CvGameCoreDLL.dll` | `7b09df87d801a7eac4e599bc2579ba46a472bc09986f4e2e066f3682e7dda92f` |
| Debug | `CvGameCoreDLL.pdb` | `5d3a6770ae422d9cc2befc176f8000f83cf67261dcf2a027b5b4e0fa2088691a` |

## Scope

Five Linux test scripts passed separately, including the simulated NetMessage round trip and 14 persistence tests. Address and undefined-behavior sanitizer runs on the wrappers and message tests passed with leak detection disabled because LeakSanitizer could not run in this environment. The Windows CI run covers compilation, static linking and the native SQLite checker. In-game loading and multiplayer delivery remain untested.
