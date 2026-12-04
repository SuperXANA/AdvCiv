# Optional preference fields — 2026-12-03

Source `LeaderCivilizationDecisionPreferences` is unchanged at
[`c245f5c`](https://github.com/SuperXANA/AdvCiv/commit/c245f5c3d205437ca6db26c9b74d5e6f121de1f6).
This correction builds on assistant parent
[`ed82835`](https://github.com/SuperXANA/AdvCiv/commit/ed82835e39c69b86b59a1b74275a58b6eac83d7a)
and read-only AdvCiv 1.14
[`5970334`](https://github.com/SuperXANA/AdvCiv/commit/5970334b64a875b5cdb370c94fc9a98db4eacda6).

The [Tech](https://github.com/SuperXANA/AdvCiv/blob/ed82835e39c69b86b59a1b74275a58b6eac83d7a/XML/Civilizations/CIV4CivilizationsSchema.xml#L556),
[Event](https://github.com/SuperXANA/AdvCiv/blob/ed82835e39c69b86b59a1b74275a58b6eac83d7a/XML/Events/CIV4EventSchema.xml#L442)
and [Unit](https://github.com/SuperXANA/AdvCiv/blob/ed82835e39c69b86b59a1b74275a58b6eac83d7a/XML/Units/CIV4UnitSchema.xml#L709)
schemas allow a preference record to omit its modifier and either choice flag.
The five readers in
[CvXMLStructs.cpp](https://github.com/SuperXANA/AdvCiv/blob/ed82835e39c69b86b59a1b74275a58b6eac83d7a/CvGameCoreDLL/CvXMLStructs.cpp#L63)
used the two-argument XML reader calls. The pinned
[declarations](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvXMLLoadUtility.h#L73)
make those scalar fields mandatory by default. Omission can therefore emit a
[missing integer diagnostic](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvXMLLoadUtilityGet.cpp#L718)
or a [missing boolean assertion](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvXMLLoadUtilityGet.cpp#L809)
on a valid schema record.

The readers now pass explicit zero for the missing modifier and make both
choice flags optional with false defaults. This matches the existing record
constructors and leaves explicit values, key validation, marker boundaries,
XML schemas and scoring order unchanged.

The existing actual-source category fixture models the mandatory overload
defaults and exercises all eight presence combinations for each of the five
record types. Each case reads a populated record before rereading it with
selected fields omitted. Three negative controls restore the prior mandatory
default for one scalar at a time. The authored XML structural checker and
existing event preference scoring fixture were also run. These host checks do
not validate Firaxis/MSXML parsing, MSVC 7.1 compilation or gameplay.

The Unit schema is already supplied and corrected on the assistant branch.
The two authored profile files remain absent from the reviewed AdvCiv trees
(`CIV4EventPreferenceInfos.xml` and `CIV4UnitPreferenceInfos.xml`). No
placeholder data or full DLL run was added for this bounded correction.

Separate follow-up: the optional owner tags still use
`SetInfoIDFromChildXmlVal` in
[Tech](https://github.com/SuperXANA/AdvCiv/blob/ed82835e39c69b86b59a1b74275a58b6eac83d7a/CvGameCoreDLL/CvInfo_Civilization.cpp#L1623),
[Event](https://github.com/SuperXANA/AdvCiv/blob/ed82835e39c69b86b59a1b74275a58b6eac83d7a/CvGameCoreDLL/CvInfo_RandomEvent.cpp#L2158)
and [Unit](https://github.com/SuperXANA/AdvCiv/blob/ed82835e39c69b86b59a1b74275a58b6eac83d7a/CvGameCoreDLL/CvInfo_Unit.cpp#L2660).
For a defaults clone carrying owner ID zero and an omitted owner tag, the
[baseline helper](https://github.com/SuperXANA/AdvCiv/blob/5970334b64a875b5cdb370c94fc9a98db4eacda6/CvGameCoreDLL/CvXMLLoadUtilityGet.cpp#L814)
uses the mandatory string-read default. Owner handling is outside this scalar
fix. A follow-up should preserve inherited owner selection when the child
omits its tag and independently validate the info category for supplied tags.
