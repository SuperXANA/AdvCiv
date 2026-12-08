<!-- XANA: 12-08-2026 Preserve optional wonder personality controls (ChatGPT) -->
# Wonder personality controls

The source snapshot `f659fd7d5b0d0fd17e12b9a91498da91cb71eaa7` separates five existing decisions. This branch keeps that split without adding new wonder-production behavior to AdvCiv's stock leader roster.

The following optional `LeaderHeadInfo` elements go immediately after `iWonderConstructRand`, in the order below. They accept nonnegative integers through 65535, the native bound for the draw controls. Missing or invalid values keep an explicit `LEADER_DEFAULTS` value, including zero, otherwise they inherit the leader's legacy `iWonderConstructRand`. Set a tag to `0` to remove that control's variable contribution, not to disable all wonder construction. The RNG calls and their order are unchanged.

| Tag | Decision it controls |
| --- | --- |
| `iWonderConstructNewbornEmpireRand` | Turn window for the first opportunistic world-wonder pass, for small empires in a neutral area. |
| `iWonderConstructAncientEmpireRand` | Turn window for the second opportunistic pass, which applies the original safety, war, and value checks. This is not an era gate. `iWonderConstructAnicentEmpireRand` is an accepted legacy spelling and goes just after the canonical tag if both are present. A valid canonical setting wins. |
| `iWonderConstructAreaCompetitivenessRand` | The later wonder roll for highly productive cities, scaled by local city counts and war state. It is not a comparison to rival production. |
| `iWonderResearchRand` | The existing personality bonus for a technology enabling a wonder, separate from the value of the wonder itself. |
| `iWonderProductionCovetValue` | The wonder contribution to UWAI's peaceful building-production opportunity cost. It does not add a direct penalty for losing an existing wonder. |

The general world-wonder building score still uses the legacy setting. At the default `UWAI_PERSONALITY_PERCENT=100`, missing values use each leader's legacy value. Other percentages blend each configured column against its effective median, filling missing entries from each leader's original legacy value before blending. An entirely unconfigured column follows the original legacy blend exactly. No shipped leader XML record or game-save layout changes. The baseline's disabled XML file cache is not part of this validation.

See `tests/wonder-personality/` for focused checks. These cover fallback and standards compatibility, not live Firaxis XDR validation or an in-game AI comparison.
<!-- XANA: 12-08-2026 Preserve optional wonder personality controls (ChatGPT) -->
