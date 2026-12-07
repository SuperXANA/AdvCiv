# Portal Mist gold payout range validation

Tested `PortalMist-ChatGPT` at `8d75b48f68c4da2839b2adafbcf5fc80b931f896` against AdvCiv 1.14
`5970334b64a875b5cdb370c94fc9a98db4eacda6`. The source fix uses two synchronized draws only
when the XML gold range covers all 65,536 signed-short values. Stock ranges keep
their original bound and draw. The offline C++03/UBSan regression passed all
65,536 draw pairs and six ordinary cases, and the prior code reproduced the oversized
bound. All eight Portal regression scripts passed.

Both builds used MSVC 7.1 (_MSC_VER 1310) and full MSBuild Rebuild targets. The
Windows root source hashes match all 353 pinned Git blobs.
Both Build.log files show that NMake compiled CvInfo_Portal.cpp and
PortalNetwork.cpp. The configured Windows project supplies the toolchain
settings. The repository project changes only add IDE entries for those sources
and their headers.

| Configuration | Local run | Elapsed | Warnings | Errors | PE32 DLL SHA-256 |
| --- | --- | --- | ---: | ---: | --- |
| Release | `local-20261207063332` | 00:04:15.42 | 0 | 0 | `8acf6386bd13befe1107d89cf44d8aa8f63ef07b40cfc2f4a62d86968e07f83b` |
| Debug | `local-20261207063255` | 00:04:08.99 | 0 | 0 | `fb71c1a852e65e5deb72db063c0ac12a0d1777f81c4579c77c660d457087d064` |

The verified DLLs, actual Build.log files, and source manifests are under
`/home/vmuser/local-builds/` in these directories.

- `PortalMist-ChatGPT_8d75b48f68c4da2839b2adafbcf5fc80b931f896_Release_runlocal-20261207063332-1`
- `PortalMist-ChatGPT_8d75b48f68c4da2839b2adafbcf5fc80b931f896_Debug_runlocal-20261207063255-1`

The Debug DLL matches PDB GUID `61de5fa0-9670-4bb7-8fdb-e8f2b25d32d8`, age 1. No Civ IV session was run.
