# Random personality labels in live leader help

> The December 7 correction supersedes the label-concealment decision below. The authored variant name is visible under Random Personalities as specified in the December 3 design.

## December 7 correction

The tooltip now prints the assigned AI variant's authored description during ordinary Random Personalities games. AdvCiv's existing attitude-detail rules still apply. The ten-case tooltip fixture reproduced both missing labels on the old source and verified both on the corrected source. [Correction](https://github.com/SuperXANA/AdvCiv/commit/5301e87c4330c4b10503d8d31fe9159ab3a954a4)

Full local MSVC 7.1 builds used the exact correction commit. Actual Build.log, the PE32 DLLs, the Debug PDB identity, and the 349 Windows root source hashes were verified.

| Configuration | Local run | Rebuild time | Warnings | Errors | DLL SHA-256 |
|---|---|---|---|---|---|
| Release | `local-20261207080407` | 00:04:26.68 | 0 | 0 | `4a9e09a7cb82060d5004a97ec825cbe98888fcc439c811b58974b1a1269be1b8` |
| Debug | `local-20261207080756` | 00:03:55.21 | 0 | 0 | `3824ccb38a0b1bb27e8e9699a7245654fa1293647cd3de3853dfc7f668750667` |

The associated migration CLI change allows a retry after a handled output failure. Nine migration tests passed. A dry run against the current MLPCiv leader XML produced two parseable 146-entry files and moved 8,852 behavior elements. No live Civ IV run. [Migration correction](https://github.com/SuperXANA/AdvCiv/commit/4eeae23d98d6fbe3071a60bb5b41a88cdbf9326f)

## December 6 review record

Reviewed assistant head [`b7146dc3`](https://github.com/SuperXANA/AdvCiv/commit/b7146dc3c6a2753b1cb49e951b2dd62e57d8ca9c) on `LeaderPersonalityVariantSystem-ChatGPT`. Read-only feature source is `LeaderPersonalityVariantSystem` at `092fc12eae758bed5cd49c683a00080beeb74c93`. No other feature branch is involved.

### Result

[`CvGameTextMgr::parsePlayerPersonality`, lines 17324–17338](https://github.com/SuperXANA/AdvCiv/blob/b7146dc3c6a2753b1cb49e951b2dd62e57d8ca9c/CvGameCoreDLL/CvGameTextMgr.cpp#L17324-L17338) emitted any assigned AI personality's authored description, even when Random Personalities was meant to conceal the assignment. This occurs in ordinary authored data, not just a malformed configuration. Pericles's [randomized leader pool](https://github.com/SuperXANA/AdvCiv/blob/b7146dc3c6a2753b1cb49e951b2dd62e57d8ca9c/Assets/XML/Civilizations/CIV4LeaderHeadInfos.xml#L2396-L2408) includes Alexander, whose two stock variants are labelled [the Conqueror and the Statesman](https://github.com/SuperXANA/AdvCiv/blob/b7146dc3c6a2753b1cb49e951b2dd62e57d8ca9c/Assets/XML/Text/CIV4GameText_mlp_personality.xml#L15-L31). An assigned Alexander label can expose Pericles's profile on the [relations hover](https://github.com/SuperXANA/AdvCiv/blob/b7146dc3c6a2753b1cb49e951b2dd62e57d8ca9c/CvGameCoreDLL/CvGameTextMgr.cpp#L20345-L20366) or the [met or unmet contact hover](https://github.com/SuperXANA/AdvCiv/blob/b7146dc3c6a2753b1cb49e951b2dd62e57d8ca9c/CvGameCoreDLL/CvDLLWidgetData.cpp#L3490-L3518).

The single label helper now follows this file's pre-existing [Random Personalities concealment condition](https://github.com/SuperXANA/AdvCiv/blob/b7146dc3c6a2753b1cb49e951b2dd62e57d8ca9c/CvGameCoreDLL/CvGameTextMgr.cpp#L16183-L16188). Non-debug random games omit the assignment label, while ordinary play and explicit Debug retain it. The helper does not alter the displayed player name, including custom names, or the ordinary traits appended afterward. The [Civilopedia](https://github.com/SuperXANA/AdvCiv/blob/b7146dc3c6a2753b1cb49e951b2dd62e57d8ca9c/Assets/Python/Contrib/Sevopedia/SevoPediaLeader.py#L88-L94) uses the separate static leader-traits helper and is unchanged. No RNG, AI behavior, XML, saves or public interface change.

### Checks

`python3 tests/personality/check_tooltip_visibility.py --sanitize --negative-control /path/to/original/CvGameTextMgr.cpp` ran the two extracted production tooltip methods in strict C++03 with UBSan and no exceptions. The old control displayed both named demo personalities in non-debug random play. The corrected source passed ten cases, including normal labels, Random Personalities, explicit Debug, custom player names with unchanged traits, and human, barbarian, empty-description and missing-personality exclusions. The fixture also checks the shipped Pericles pool, the weighted Alexander variants and both descriptions from the installed XML. The fixture does not run the Civ IV UI.

### Native validation

[Exact tested commit e85e6e3a0110ef9acc6a7f3b4a99c2281e2779cc](https://github.com/SuperXANA/AdvCiv/commit/e85e6e3a0110ef9acc6a7f3b4a99c2281e2779cc) passed both configurations of the [MSVC 7.1 run](https://github.com/SuperXANA/AdvCiv/actions/runs/47727955990). The extracted MSBuild logs reported zero warnings and errors, both 349-entry manifests matched pinned inputs, and the Debug PDB matched its DLL.

| Configuration | DLL and MSBuild log | Source diagnostics |
|---|---|---|
| Release | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47727955990/artifacts/16020871260) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47727955990/artifacts/16020327652) |
| Debug | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47727955990/artifacts/16021155608) | [archive](https://github.com/SuperXANA/AdvCiv/actions/runs/47727955990/artifacts/16020901120) |
