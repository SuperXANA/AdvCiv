#!/usr/bin/env python3
"""Exercise the actual leader personality/trait tooltip methods in C++03."""

import argparse
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET


HARNESS = r'''
#include <cassert>
#include <cwchar>
#include <string>

enum PlayerTypes { PERICLES };
enum LeaderPersonalityTypes { NO_LEADERPERSONALITY = -1, ALEXANDER, STATESMAN, UNNAMED };
enum TraitTypes { CREATIVE, PHILOSOPHICAL };
enum { GAMEOPTION_RANDOM_PERSONALITIES };

struct CvWStringBuffer : std::wstring
{
	explicit CvWStringBuffer(wchar_t const* text) : std::wstring(text) {}
};

struct CvGame
{
	bool random, debug;
	bool isOption(int option) const { assert(option == GAMEOPTION_RANDOM_PERSONALITIES); return random; }
	bool isDebugMode() const { return debug; }
};

struct CvLeaderPersonalityInfo
{
	wchar_t const* key;
	wchar_t const* getTextKeyWide() const { return key; }
};

struct Trait
{
	wchar_t const* label;
	wchar_t const* getDescription() const { return label; }
};

struct Globals
{
	CvGame game;
	CvLeaderPersonalityInfo variants[3];
	Trait traits[2];
	mutable int personalityLookups;
	CvGame const& getGame() const { return game; }
	CvLeaderPersonalityInfo const& getInfo(LeaderPersonalityTypes which) const
	{
		assert(which >= ALEXANDER && which <= UNNAMED);
		++personalityLookups;
		return variants[which];
	}
	Trait const& getInfo(TraitTypes which) const { return traits[which]; }
	int getNumTraitInfos() const { return 2; }
} GC;

struct CvPlayer
{
	bool human, barbarian;
	LeaderPersonalityTypes personality;
	bool isHuman() const { return human; }
	bool isBarbarian() const { return barbarian; }
	LeaderPersonalityTypes getPersonalityType() const { return personality; }
	bool hasTrait(TraitTypes) const { return true; }
} player;

CvPlayer const& GET_PLAYER(PlayerTypes which) { assert(which == PERICLES); return player; }

struct Dll
{
	std::wstring getText(char const* key, wchar_t const* personalityKey) const
	{
		assert(std::string(key) == "TXT_KEY_MISC_LEADER_PERSONALITY_VARIANT");
		// Preserve the key for assertions without emulating the UI localizer.
		return std::wstring(L", ") + personalityKey;
	}
} dll;
Dll* gDLL = &dll;

struct CvGameTextMgr
{
	void parsePlayerPersonality(CvWStringBuffer&, PlayerTypes);
	void parsePlayerTraits(CvWStringBuffer&, PlayerTypes);
};

#include "tooltip-under-test.inc"

void expect(LeaderPersonalityTypes personality, bool random, bool debug, bool human,
		bool barbarian, int lookups, wchar_t const* label = L"")
{
	GC.game.random = random;
	GC.game.debug = debug;
	GC.personalityLookups = 0;
	player.personality = personality;
	player.human = human;
	player.barbarian = barbarian;
	CvWStringBuffer hover(L"Custom Pericles");
	CvGameTextMgr().parsePlayerTraits(hover, PERICLES);
	assert(hover == std::wstring(L"Custom Pericles") + label + L" (Creative, Philosophical)");
	assert(GC.personalityLookups == lookups);
}

int main(int argc, char** argv)
{
	bool const concealedControl = argc == 2 && std::string(argv[1]) == "concealed-control";
	GC.variants[ALEXANDER].key = L"TXT_KEY_LEADERPERSONALITY_ALEXANDER";
	GC.variants[STATESMAN].key = L"TXT_KEY_LEADERPERSONALITY_ALEXANDER_STATESMAN";
	GC.variants[UNNAMED].key = L"";
	GC.traits[CREATIVE].label = L"Creative";
	GC.traits[PHILOSOPHICAL].label = L"Philosophical";
	expect(ALEXANDER, false, false, false, false, 1, L", TXT_KEY_LEADERPERSONALITY_ALEXANDER");
	expect(STATESMAN, false, false, false, false, 1, L", TXT_KEY_LEADERPERSONALITY_ALEXANDER_STATESMAN");
	expect(ALEXANDER, true, false, false, false, concealedControl ? 0 : 1,
			concealedControl ? L"" : L", TXT_KEY_LEADERPERSONALITY_ALEXANDER");
	expect(STATESMAN, true, false, false, false, concealedControl ? 0 : 1,
			concealedControl ? L"" : L", TXT_KEY_LEADERPERSONALITY_ALEXANDER_STATESMAN");
	expect(STATESMAN, true, true, false, false, 1, L", TXT_KEY_LEADERPERSONALITY_ALEXANDER_STATESMAN");
	expect(ALEXANDER, false, true, false, false, 1, L", TXT_KEY_LEADERPERSONALITY_ALEXANDER");
	expect(ALEXANDER, false, false, true, false, 0);
	expect(ALEXANDER, false, false, false, true, 0);
	expect(NO_LEADERPERSONALITY, false, false, false, false, 0);
	expect(UNNAMED, false, false, false, false, 1);
}
'''


def extract(source, method):
    marker = "void CvGameTextMgr::" + method + "("
    start = source.index(marker)
    end = source.index("\n}\n", start) + 3
    return source[start:end]


def verify_shipped_case(root):
    civilization = root / "Assets" / "XML" / "Civilizations"
    leaders = ET.parse(civilization / "CIV4LeaderHeadInfos.xml")
    types = {row.findtext("{*}Type"): row for row in leaders.findall(".//{*}LeaderHeadInfo")}
    assert "LEADER_ALEXANDER" in {
        row.findtext("{*}LeaderType") for row in
        types["LEADER_PERICLES"].findall("{*}RandomPersonalityLeaders/{*}RandomPersonalityLeader")
        if int(row.findtext("{*}iWeight")) > 0
    }
    alexander_choices = {
        row.findtext("{*}PersonalityType") for row in
        types["LEADER_ALEXANDER"].findall("{*}Personalities/{*}Personality")
        if int(row.findtext("{*}iWeight")) > 0
    }
    personalities = ET.parse(civilization / "CIV4LeaderPersonalityInfos.xml")
    descriptions = {
        row.findtext("{*}Type"): row.findtext("{*}Description") for row in
        personalities.findall(".//{*}LeaderPersonalityInfo")
    }
    for variant in ("LEADERPERSONALITY_ALEXANDER", "LEADERPERSONALITY_ALEXANDER_STATESMAN"):
        assert variant in alexander_choices
        assert descriptions[variant] == "TXT_KEY_" + variant
    text = ET.parse(root / "Assets" / "XML" / "Text" / "CIV4GameText_mlp_personality.xml")
    english = {row.findtext("{*}Tag"): row.findtext("{*}English") for row in text.findall(".//{*}TEXT")}
    assert english["TXT_KEY_LEADERPERSONALITY_ALEXANDER"] == "the Conqueror"
    assert english["TXT_KEY_LEADERPERSONALITY_ALEXANDER_STATESMAN"] == "the Statesman"


def run_cpp(actual, compiler, sanitize, concealed_control):
    source = actual.read_text(encoding="latin1")
    methods = "".join(extract(source, method) for method in ("parsePlayerPersonality", "parsePlayerTraits"))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "tooltip-under-test.inc").write_text(methods, encoding="latin1")
        (root / "check.cpp").write_text(HARNESS, encoding="utf8")
        flags = ["-std=c++03", "-Wall", "-Wextra", "-Werror", "-pedantic", "-fno-exceptions"]
        if sanitize:
            flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
        binary = root / "check"
        subprocess.run([compiler] + flags + [str(root / "check.cpp"), "-o", str(binary)], check=True)
        subprocess.run([str(binary)] + (["concealed-control"] if concealed_control else []), check=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cxx", default="g++")
    cli.add_argument("--sanitize", action="store_true")
    cli.add_argument("--negative-control", type=Path, help="CvGameTextMgr.cpp with the label-concealment regression")
    args = cli.parse_args()
    root = Path(__file__).resolve().parents[2]
    verify_shipped_case(root)
    if args.negative_control:
        run_cpp(args.negative_control, args.cxx, args.sanitize, concealed_control=True)
        print("Parent control reproduces both missing descriptions in non-debug Random Personalities.")
    run_cpp(root / "CvGameCoreDLL" / "CvGameTextMgr.cpp", args.cxx, args.sanitize, concealed_control=False)
    print("PASS: ten tooltip cases preserve ordinary traits and names and show rolled variant labels.")


if __name__ == "__main__":
    main()
