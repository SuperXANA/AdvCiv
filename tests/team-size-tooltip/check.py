#!/usr/bin/env python3
"""Run the extracted attitude term and tooltip call with minimal engine stand-ins."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
OLD_KEY = "TXT_KEY_MISC_ATTITUDE_TEAM_SIZE"
NEUTRAL_KEY = "TXT_KEY_MISC_ATTITUDE_TEAM_SIZE_PERSONALITY"


def read_source(path, revision=None):
    if revision:
        return subprocess.check_output(
            ["git", "show", f"{revision}:{path}"], cwd=ROOT
        ).decode("latin-1")
    return (ROOT / path).read_text(encoding="latin-1")


def check_localization():
    root = ET.parse(ROOT / "Assets/XML/Text/HiddenAttitudes_CIV4GameText.xml")
    ns = {"text": "http://www.firaxis.com"}
    languages = ("English", "French", "German", "Italian", "Spanish")
    for key in (OLD_KEY, NEUTRAL_KEY):
        row, = (
            record for record in root.findall("text:TEXT", ns)
            if record.findtext("text:Tag", namespaces=ns) == key
        )
        for language in languages:
            translation = row.findtext(f"text:{language}", namespaces=ns)
            assert translation and translation.startswith("%D1: "), (key, language)


def exercise(revision=None):
    header = read_source("CvGameCoreDLL/CvPlayerAI.h", revision)
    ai = read_source("CvGameCoreDLL/CvPlayerAI.cpp", revision)
    ui = read_source("CvGameCoreDLL/CvGameTextMgr.cpp", revision)
    declaration = re.search(r"int AI_getTeamSizeAttitude\([^;]+;", header).group()
    formula_start = ai.index("int CvPlayerAI::AI_getTeamSizeAttitude(")
    formula = ai[formula_start:ai.index("\n}", formula_start) + 2]
    assert "iAttitude += AI_getTeamSizeAttitude(ePlayer);" in ai

    tooltip_start = ui.index("void CvGameTextMgr::getAttitudeString(")
    visibility = re.search(
        r"bool bSHowHiddenAttitude\s*=.*?;.*?bool bObscurePersonality\s*=.*?;",
        ui[tooltip_start:], re.DOTALL,
    ).group()
    key = ui.index('"' + OLD_KEY + '"', tooltip_start)
    block_start = ui.rindex("if (bSHowHiddenAttitude)", tooltip_start, key)
    block_end = ui.index("if (!bObscurePersonality)", key)
    call = ui[block_start:block_end] + "}"

    fixture = r'''
#include <algorithm>
#include <cassert>
#include <iostream>
#include <string>

typedef int PlayerTypes;
struct Team {
    int members;
    int getNumMembers() const { return members; }
};
Team teams[2];
#define GET_TEAM(id) teams[id]
const int GAMEOPTION_RANDOM_PERSONALITIES = 0;

struct Globals {
    bool show;
    int modifier;
    int lookups;
    bool getDefineBOOL(const char*) const { return show; }
    const Globals& getInfo(int) { ++lookups; return *this; }
    int getTeamSizeAttitudeChange() const { return modifier; }
} GC;

struct Game {
    bool random;
    bool debug;
    bool isOption(int) const { return random; }
    bool isDebugMode() const { return debug; }
};

struct CvPlayerAI {
    int getTeam() const { return 0; }
    int getPersonalityType() const { return 0; }
    DECLARATION
};
FORMULA

void appendToAttitudeBreakdown(std::string& text, int pass, int change, int& total,
        const char* key) {
    if (pass == 0 ? change > 0 : change < 0) {
        assert(text.empty());
        text = key;
        total += change;
    }
}

void check(int own, int other, int modifier, bool show, bool random, bool debug) {
    teams[0].members = own;
    teams[1].members = other;
    GC.show = show;
    GC.modifier = modifier;
    CvPlayerAI kPlayer;
    const PlayerTypes ePlayer = 0;
    const PlayerTypes eTargetPlayer = 1;
    const Game kGame = {random, debug};
    const int sizeDifference = other - own;
    const int initialTotal = -4;
    int iTotal = initialTotal;
    std::string szBreakdown;
    VISIBILITY
    (void)bObscurePersonality;
    assert(kPlayer.AI_getTeamSizeAttitude(eTargetPlayer) ==
        std::min(0, modifier - sizeDifference));
    GC.lookups = 0;
    for (int iPass = 0; iPass < 2; ++iPass) {
        (void)ePlayer;
        CALL
    }
    const bool shown = show || debug;
    const bool fullyShown = shown && (!random || debug);
    int displayed = shown ? std::min(0, (fullyShown ? modifier : 0) - sizeDifference) : 0;
    const char* expected = displayed == 0 ? "" :
        (sizeDifference > 0 ? "OLD_KEY" : "NEUTRAL_KEY");
    assert(szBreakdown == expected);
    assert(iTotal == initialTotal + displayed);
    assert(GC.lookups == (fullyShown ? 2 : 0));
}

int main() {
    int cases = 0;
    for (int own = 1; own <= 18; ++own)
        for (int other = 1; other <= 18; ++other)
            for (int modifier = -3; modifier <= 3; ++modifier)
                for (int options = 0; options < 8; ++options) {
                    check(own, other, modifier, options & 1, options & 2, options & 4);
                    ++cases;
                }
    std::cout << cases << " team-size tooltip cases passed\n";
}
'''
    for placeholder, value in (
        ("DECLARATION", declaration), ("FORMULA", formula), ("VISIBILITY", visibility),
        ("CALL", call), ("OLD_KEY", OLD_KEY), ("NEUTRAL_KEY", NEUTRAL_KEY),
    ):
        fixture = fixture.replace(placeholder, value)
    with tempfile.TemporaryDirectory(prefix="team-size-tooltip-") as temp:
        source = Path(temp) / "check.cpp"
        binary = Path(temp) / "check"
        source.write_text(fixture)
        subprocess.run([
            "g++", "-std=c++03", "-Wall", "-Wextra", "-Werror", "-pedantic",
            "-fno-exceptions", "-fsanitize=undefined", "-fno-sanitize-recover=all",
            str(source), "-o", str(binary),
        ], check=True)
        return subprocess.run([str(binary)], cwd=temp).returncode


if __name__ == "__main__":
    check_localization()
    sys.exit(exercise(sys.argv[1] if len(sys.argv) == 2 else None))
