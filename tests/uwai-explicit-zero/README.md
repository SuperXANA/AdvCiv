# UWAI explicit zero experiment

This patch targets `UWAIWeightsDraft-ChatGPT` at `5fb0da33c9fb3a9fa51c39aea7042f338efbb98d`. It lets a leader deliberately suppress one war-utility contribution without changing the meaning of any existing valid `WarAspectWeightModifiers` row. The shipped leader and global weight XML records are unchanged.

## XML contract

<!-- XANA: 12-08-2026 Keep the installed UWAI leader roster compatible with AdvCiv -->
The installed leader registry uses AdvCiv 1.14's stock roster. The staged MLPCiv roster and schema go with MLPCiv's matching civilization and trait data. [Staged leader roster](../../XML/Civilizations/CIV4LeaderHeadInfos.xml) · [Staged XDR schema](../../XML/Civilizations/CIV4CivilizationsSchema.xml)
<!-- XANA: 12-08-2026 Keep the installed UWAI leader roster compatible with AdvCiv -->

Use the new optional `WarAspectWeightOverrides` container for an exact weight. It uses the same `WarAspectWeightModifier` rows as the legacy container. In a real `LeaderHeadInfo`, place it after `WarAspectWeightModifiers` if present and before `DiplomacyIntroMusicPeace`.

```xml
<WarAspectWeightOverrides>
  <WarAspectWeightModifier>
    <WarAspectType>WARUTILITYASPECTAI_GREED_FOR_CASH</WarAspectType>
    <iWeightModifier>0</iWeightModifier>
  </WarAspectWeightModifier>
</WarAspectWeightOverrides>
```

| Child leader's setting for this aspect | Effective weight |
| --- | --- |
| No row in either container, including an empty container | Inherited leader default if present, otherwise global |
| Legacy `WarAspectWeightModifiers` row with zero | Global, even if the inherited row was nonzero or explicitly disabled |
| Legacy row with a nonzero weight | The signed leader percentage |
| New `WarAspectWeightOverrides` row with zero | Disabled for this leader |
| New row with a nonzero weight | The signed leader percentage |

The loader applies the legacy list first and the exact list second. If a key appears in both, the exact row wins. Within either list, the last valid row for a key wins. Replacing a defaulted row affects only that key and that leader. Unknown keys, keys from a different info table and rows that fail to read a numeric value are skipped without clearing a valid inherited or earlier row.

A `25` weight gives a quarter of the raw contribution, subject to the existing fixed-point rounding. A `-100` weight reverses the sign of a reward **or** a penalty. For example, raw `+40` becomes `-40` while raw `-40` becomes `+40`. A negative weight is not a way to disable an aspect and can give the AI a positive incentive for the very cost that normally discourages a war. An explicit zero suppresses either sign. Negative weights retain the existing evaluation path and team aggregation behavior.

## Source trace and design choice

- `CvXMLLoadUtility::LoadPreMenuGlobals` registers global aspect names in `GameInfo/CIV4WarUtilityAspectAIInfos.xml` before loading leaders. `SetGlobalClassInfo` constructs each subsequent record from its current `*_DEFAULTS` copy before the record reads its own XML. The same default can carry into modular files. A duplicate modular leader record replaces the old record using the current default, not the previously loaded leader as a merge base. [XML registration and inheritance](../../CvGameCoreDLL/CvXMLLoadUtilitySet.cpp)
- The old generic pair loader accepted any global enum or info name and checked the upper bound without skipping the ensuing write. A wrong-domain key could also alias a legitimate aspect index. The scoped reader instead resolves the name, checks the aspect table bounds, and verifies that the aspect stored at that index has the same name before writing. Malformed reads do not reach the setter. The setter and accessor also guard the numeric index before accessing the array. The global weight and name accessors retain their existing invalid-ID guards. [Leader reader and accessors](../../CvGameCoreDLL/CvInfo_Civilization.cpp) · [Global accessors](../../CvGameCoreDLL/UWAI.h)
- The patch keeps one lazily allocated array of plain `{ int percentage, bool present }` entries. The presence bit represents an exact zero without consuming any signed weight. One indexed read resolves an aspect. The existing defaults copy constructor deep-copies the owned array through `allocCopy` after its byte copy of the derived members, and the destructor still frees it. A leader with no inherited storage allocates only when a row first assigns a present value. A sentinel would be compact but would collide with an otherwise valid signed integer, such as `-1`. Sparse storage could encode presence by key membership and save space on lightly customized leaders, but would require a search or indirection and separate ownership handling. An embedded nontrivial container would not work with the existing byte-copy constructor. [Member layout and ownership](../../CvGameCoreDLL/CvInfo_Civilization.h) · [Copy and release](../../CvGameCoreDLL/CvInfo_Civilization.cpp)
- `WarUtilityAspect::evaluate` uses the evaluated player's active `getPersonalityType()`, just as before. The global personality-smoothing code does not blend the aspect entries, and the experiment does not change the separate personality-variant branch or its schema. [UWAI personality blending](../../CvGameCoreDLL/UWAI.cpp) · [Aspect evaluation](../../CvGameCoreDLL/WarUtilityAspect.cpp)
- `WarEvaluator` reuses each aspect object across team members and aggregates its final cumulative utility in both the war and peace scenarios. Multiplying that cumulative score by zero would erase earlier teammates' contributions. The explicit-disabled path instead identifies the leader/aspect before evaluating it, logs a distinct disabled message in an active report, and returns the prior cumulative utility. A report can still show a nonzero aspect total from another teammate. The existing cumulative scaling of ordinary weights and the per-player report's accumulation of cumulative return values are outside this experiment. The military simulation and the other aspects still run. [Per-aspect evaluation](../../CvGameCoreDLL/WarUtilityAspect.cpp) · [Team aggregation](../../CvGameCoreDLL/WarEvaluator.cpp)

## Conditional XML file cache

`ENABLE_XML_FILE_CACHE` is `0` on the pinned branch. If enabled later, the generic class loader only hands the executable a cache factory when one is passed. The experiment removes the leader factory from that call so leaders always take the XML path. The generic cache's freshness check only names the leader XML, not the aspect table, and its `sizeof(T)` header is not a format version. In particular, the patch changes an array's element type but keeps one pointer in `CvLeaderHeadInfo`, so a class-size match cannot distinguish the old stream.

The conditional read/write methods now store the count of present entries, followed by stable aspect name and signed percentage for each entry. An explicit zero is serialized as a present entry and an absent weight is omitted. A cache-reader stand-in can remap names after reordering or skip a removed aspect without indexing another record. This format is intentionally incompatible with the old leader aspect cache layout. Re-enabling the leader cache would require stale-cache invalidation that covers leader data, the aspect registry and the format, plus real executable verification. This is not a savegame format change. [Cache selection and sizing](../../CvGameCoreDLL/CvXMLLoadUtilitySet.cpp) · [Global stream dispatch](../../CvGameCoreDLL/CvGlobals.cpp) · [Leader stream methods](../../CvGameCoreDLL/CvInfo_Civilization.cpp)

## Illustrative leader snippets

[example-leaders.xml](example-leaders.xml) is an offline example, not a game asset. Copy only a nested override block when trying an existing leader record. All unlisted aspects keep the inherited or global behavior, and the examples make no permanent balancing decisions.

| Leader | Aspects deliberately ignored in the illustration | Strategic considerations left intact |
| --- | --- | --- |
| Sweet Dreams | Greed for Cash and Bellicosity | Risk, Effort and Tactical Situation still help weigh whether an action keeps her foals safe |
| Nul-Marluk | Loathing and Hired Hand | Military Victory, Risk and Tactical Situation still matter under Yggdrasil's rules |
| Conventional Equestrian leader | Bellicosity | Fidelity, Border Disputes, Risk and Effort can still justify or discourage intervention |

## Offline regression

Run this command from the patched repository root.

```sh
python3 tests/uwai-explicit-zero/check.py
```

The command compiles production-extracted code as strict C++03 with stand-ins around the Civ4 interfaces. [regression.xml](regression.xml) covers omitted and empty lists, inherited values, legacy zero, exact zero, list and duplicate precedence, wrong-domain and unknown names, malformed values and signed weights including `-1` and `-100`. The bounded trial distinguishes the contribution of a disabled member from a teammate's score. The fixture's deliberately invalid rows are not for installation.

The 1,160 checks passed in the ordinary run and under ASan and UBSan. Leak detection was unavailable in the test environment. The three negative controls caught a legacy zero reinterpreted as a disable, a zero that erased earlier team utility, and an override written using a wrong-domain ID. The existing UWAI installation and border-dispute regression checks also passed.

```sh
python3 tests/uwai-explicit-zero/check.py --negative-controls
ASAN_OPTIONS=detect_leaks=0 python3 tests/uwai-explicit-zero/check.py --sanitize
```

This is an offline experiment. It does not run a DLL build, MSVC 7.1, Civ4's XML/XDR parser, an executable-backed warm-cache round trip, or actual AI gameplay. The patch is not published and is not part of the previously validated native build.
