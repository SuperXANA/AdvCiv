# Authoring additional controls for leader personality variants

**Author against a stable personality Type.** Keep the identity's ordered profile choices and weights in `CIV4LeaderHeadInfos.xml`. Put the behavioral settings for a particular choice in its `LeaderPersonalityInfo`. Until the features are integrated, keep new settings in a sidecar or staged copy outside the active Assets tree. The published variant DLL and schema support the original split records. Loading the additional controls from a split record requires a future DLL and schema change.

The contract is pinned to the [additional-controls implementation](https://github.com/SuperXANA/AdvCiv/commit/0a746c3112cec63380638aa88995e83aa48ebed8) and the [variant implementation](https://github.com/SuperXANA/AdvCiv/commit/e5d854b57395112e3b69caed95349f01b42e8584). The companion inventory gives the XML names, ranges, previous spellings, insertion points and dependencies for **24 controls across 49 spellings**. The offline utility validates and transfers all 49. Its numerical model covers the five December 10 decisions. [Field inventory](uwai-variant-field-inventory.md) · [Projected XML order](../../Tools/uwai_compat/order.py)

## Stage settings for an existing roster

Run the tool using desktop Python 3.7 or later. The commands below use the fictional Summer and Winter fixtures and can be run from the root of the download or repository. The weighted identity selects Summer and Winter at 7:3. Winter inherits Summer. The sidecar targets only Winter by its actual `Type`.

```sh
f=tests/uwai-variant-compat/fixtures
python3 Tools/UWAIPersonalityCompat.py validate "$f/weighted-leaders.xml" "$f/weighted-personalities.xml"
python3 Tools/UWAIPersonalityCompat.py transfer "$f/weighted-leaders.xml" "$f/weighted-personalities.xml" "$f/winter-settings.xml"
python3 Tools/UWAIPersonalityCompat.py transfer "$f/weighted-leaders.xml" "$f/weighted-personalities.xml" "$f/winter-settings.xml" --out staged-personalities.xml
python3 Tools/UWAIPersonalityCompat.py validate "$f/weighted-leaders.xml" staged-personalities.xml --blend 50 --report
```

For a new sidecar, use the regular personality file wrapper. Each record contains a destination `Type` and just the fields to transfer. For example, this patch makes Winter's Assistance contribution zero while keeping its other settings.

```xml
<Civ4LeaderPersonalityInfos xmlns="x-schema:CIV4CivilizationsSchema.xml">
  <LeaderPersonalityInfos>
    <LeaderPersonalityInfo>
      <Type>LEADERPERSONALITY_WINTER</Type>
      <iUWAIAllyLossConcernPercent>0</iUWAIAllyLossConcernPercent>
    </LeaderPersonalityInfo>
  </LeaderPersonalityInfos>
</Civ4LeaderPersonalityInfos>
```

- **Preview.** Without `--out`, transfer prints each proposed local assignment, every profile in the affected inheritance chains, and the identities selecting them. Descendants with their own overrides can appear in this list. The global Random Personalities option can also assign profiles outside an identity's ordinary list.
- **Import a flat source.** Supply a separate, unsplit `Civ4LeaderHeadInfos` file as the settings argument to extract the 49 recognized local spellings. The transfer follows the actual target identity's selection reference. A leader with several candidate variants or a shared target requires a personality-keyed sidecar. `LEADER_DEFAULTS` maps to the destination defaults prototype. Review its descendant list before staging. Existing split identities are inputs for routing. The one-time splitter has no part in this workflow. [Original migration utility](https://github.com/SuperXANA/AdvCiv/blob/e5d854b57395112e3b69caed95349f01b42e8584/Tools/SplitLeaderPersonalities.py)
- **Apply to a new file.** The tool reparses the complete staged output before publishing it at a fresh pathname. The output filesystem must support local hard links for atomic creation. `--replace` authorizes a different local value under the same spelling. Supplying an incomplete conflicting group of canonical and draft spellings fails. If both spellings are intentional, include the relevant existing group in the sidecar so precedence is explicit.
- **Keep author intent.** Omitting a field from the sidecar leaves the destination field alone. To return an existing override to inheritance, remove that local element in a reviewed working copy. An explicit zero equal to today's inherited value is still written. A repeat transfer treats an equivalent existing literal as a no-op. A transfer edits scalar tokens or inserts elements in schema order. Comments and other markup already in the destination retain their bytes. Annotations made in the source sidecar stay there. If markup splits an existing scalar token, the tool asks for an explicit edit.
- **Read a report.** `validate --report` gives each profile's local settings, immediate source of inheritance, seven effective stock inputs, resolved UWAI overrides, five decision values, fixed-point multipliers and team-pride input. Missing or invalid profile links, forward parents, duplicate records or singleton fields, invalid literals and misplaced controls fail validation. A zero exit code means the offline contract passed. `compare` uses exit 1 for a behavioral difference and prints the blend, identity, selected profile, field and both values. Input and write errors use exit 2.

## Resolve the five decisions

Resolve records in file order. A named, earlier, registered parent supplies the initial copy. Without a named parent, use the defaults in force at this point, or constructor values before the first defaults. The defaults prototype is outside the registered table. Omit `ParentPersonality` to inherit it. Read local scalar assignments and overlay keyed contact entries. Repeated contact keys use the final local assignment. An explicit zero in an inherited list can clear just that key. [XML parent loader](https://github.com/SuperXANA/AdvCiv/blob/e5d854b57395112e3b69caed95349f01b42e8584/CvGameCoreDLL/CvXMLLoadUtilitySet.cpp#L1288-L1356) · [Keyed list reader](https://github.com/SuperXANA/AdvCiv/blob/e5d854b57395112e3b69caed95349f01b42e8584/CvGameCoreDLL/CvXMLLoadUtility.h#L270-L306)

| Decision | Effective fallback and meaning of zero |
| --- | --- |
| Prewar tribute ceiling | Use the selected profile's `DemandTributeAttitudeThreshold`. `NONE` routes a qualifying prewar contact to a help request at every ordinary attitude. Furious has ordinal zero and allows a tribute attempt at Furious. |
| Nemesis vengefulness | Use `max(0, iRefuseToTalkWarThreshold − iBasePeaceWeight)`. Direct 0 disables Loathing. The old grudge attitude and restraint integer replace their corresponding operands individually. A positive draft result may exceed the canonical maximum of 12. The draft calculation saturates at 10,485. |
| Ally loss concern | In percent, use `90 + 20 × (4 − pactRefusal) − 10 × warmongerRespect²`. Direct 0 removes the Assistance cost. The draft pair supplies the pact attitude and/or respect. Any active draft floors the result at zero. The stock-only expression can be negative. |
| Angered partner cost | Resolve the effective `CONTACT_TRADE_TECH` divisor. Values ≤0, 1, 2–3, 4–7, 8–15, and ≥16 give 25, 175, 150, 100, 50 and 25 percent. Draft 0 therefore means 25%. Canonical 0 sets a zero personality input. IllWill still applies amortization and other terms. |
| War pride | Raw `iMakePeaceRand` or draft pride uses the clamped curve `raw / 110 − 0.09` in multiplier units. Direct 0 sets zero personal pride and supplies a direct zero share on the team. Preserve the raw form for profiles intended to participate in legacy team pooling. |

A valid local canonical value takes priority for its decision. A valid local draft can replace a copied canonical value. A child that omits both inherits the raw mode and values. For the paired vengefulness and ally-loss drafts, the reader retains local operands even beneath a local canonical override. A descendant can reactivate one of those saved operands by supplying its partner. If an operand is missing throughout the chain, evaluate it from that child's effective stock field. A flattened number loses this behavior. The game reader can recover from invalid local values using a valid alternate or inherited setting. The authoring tool reports invalid input, including a malformed shadowed spelling, before producing a file. [Reader and precedence](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/CvInfo_Civilization.cpp#L1185-L1269) · [Decision consumers](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/UWAIAgent.cpp#L3022-L3104)

Apply `UWAI_PERSONALITY_PERCENT` after resolving the copied XML data. For each relevant stock column, interpolate each eligible record between its roster median (0%) and its own value (100%), then round to the nearest integer, with ties away from zero. Count each registered personality once, including an unreferenced parent. Exclude the defaults prototype and every profile listed for the barbarian identity. Variant selection weights do not weight the median. Direct UWAI values and draft operands retain their literals, even when copied from a parent. Adding a template can therefore affect a different leader's inherited choices at a partial blend. [Variant blend loop](https://github.com/SuperXANA/AdvCiv/blob/e5d854b57395112e3b69caed95349f01b42e8584/CvGameCoreDLL/UWAI.cpp#L115-L247)

For each living AI team member use its selected personality. Pool raw pride inputs, truncate their mean toward zero, and apply the curve once to that group. Give each raw member one share of the result and each direct member one share of its literal percent. A wholly raw group with negative mean uses the team leader's individual rating. A mixed group's negative raw mean contributes zero. For example, raw 0 and 220 yield a pooled raw 110. A third member with direct 30% brings the team's nominal rating to about 70.7%. A single raw 110 and a direct 91% have the same nominal personal rating, but they enter different pools on a team. [Team aggregation](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/UWAIAgent.cpp#L1220-L1251)

## Reproduce the checks

```sh
python3 tests/uwai-variant-compat/check.py
f=tests/uwai-variant-compat/fixtures
python3 Tools/UWAIPersonalityCompat.py transfer "$f/leaders.xml" "$f/personalities.xml" "$f/legacy.xml" --out staged-single.xml
python3 Tools/UWAIPersonalityCompat.py compare "$f/legacy.xml" "$f/leaders.xml" staged-single.xml
```

For the real roster, export these exact Git blobs from a local MLPCiv checkout to a temporary directory. The optional regression verifies their SHA-256 hashes, builds its augmented corpus in temporary storage, and runs offline.

```sh
d=$(mktemp -d)
repo=/path/to/MLPCiv
xml=Assets/XML/Civilizations
old=88b5f5873016bded54011abb09ee8744b043d99e
split=3127e5caf0231a839956b6d6efe51d76aada77d6
git -C "$repo" show "$old:$xml/CIV4LeaderHeadInfos.xml" > "$d/legacy.xml"
git -C "$repo" show "$split:$xml/CIV4LeaderHeadInfos.xml" > "$d/leaders.xml"
git -C "$repo" show "$split:$xml/CIV4LeaderPersonalityInfos.xml" > "$d/personalities.xml"
python3 tests/uwai-variant-compat/check_mlpciv.py "$d/legacy.xml" "$d/leaders.xml" "$d/personalities.xml"
```

| Test population | Verified result |
| --- | --- |
| Original MLPCiv roster and its existing migration | 146 matched records, including the defaults prototype, at every integer blend from 0% through 100% (14,746 comparisons). Each of the 145 selectable identities, including the barbarian identity, points to one profile. The barbarian precedes defaults. |
| The same corpus with temporary authoring samples | All 49 spellings transferred. All five decisions and team pride inputs matched at all 101 blends. Removing only the inserted XML lines recovered the original migrated bytes. A repeat transfer yielded an identical file. |
| Fictional parent/child and weighted fixtures | Checks cover inherited and explicit zero, `NONE`, both ends of the authoring ranges, partial and dormant drafts, shared profiles, repeat contact keys, conflicting data, one-tick differences and preservation of comments, CDATA, processing instructions, CRLF and Latin-1 text. |

The compare command checks the five individual AI decisions and the raw/direct input for team pride. It also checks the three personal utility multipliers in signed units of 1/2048. For example, stock concern with pact refusal Furious and respect 0 and direct concern 170% both display as 170%. The stock calculation rounds its two terms separately to a combined 3481 ticks. The direct percentage gives 3482 ticks. Keeping an omission preserves the original rounding as well as the inheritance. [Fixed-point implementation](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/ScaledNum.h#L1272-L1289)

The tool accepts a single resolved pair of roster documents with the stock MLPCiv naming conventions and ASCII-compatible XML encodings, including UTF-8 and ISO-8859-1. It checks the projected direct-child order and the fields required by this contract. Modular load order, complete game XDR validation, AI contact eligibility, human-specific models and simulated war outcomes belong to game integration. The blend report supports 0–100% interpolation, ordinary representable stock inputs and a first initialization with the stock flavor layout. The game define can also extrapolate. An unallocated contact array keeps its zero getter. The native shared scratch array can produce different medians on unusual flavor layouts or repeat initialization. All eligible contact arrays in the verified MLPCiv blend were allocated.

## Eventual DLL integration

1. Add the optional elements in the inventory's order to the variant record schema. Move the raw members, presence indicators, validated readers, copy behavior and effective getters into `CvLeaderPersonalityInfo`. Preserve signed draft operands, all accepted aliases and the distinction between unset, direct and draft. Update the XML-cache read/write paths and cache versioning together if enabled.
2. Read `GC.getInfo(player.getPersonalityType())` at the personal call sites and for *each* living member in the team path. Keep the fallback getters on the same object. Preserve contact timers, AI/human checks and existing outcome gates. Preserve the selected personality's stable save key, the ordered first-profile fallback and randomized personality-source rules. [Selection](https://github.com/SuperXANA/AdvCiv/blob/e5d854b57395112e3b69caed95349f01b42e8584/CvGameCoreDLL/CvPlayer.cpp#L639-L757)
3. Preserve the variant blend population, stock keyed overlays and the five decisions' literal overrides. Carry over the separate wonder-specific blending rule from the inventory. Review Python bindings that expose leader behavior for ownership and compatibility. Run the Buildkite native MSVC 7.1 build and game checks for normal selection, random personalities, save/reload, per-member team pride and partial blends when a combined DLL is developed.
