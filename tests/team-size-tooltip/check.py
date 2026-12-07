#!/usr/bin/env python3
"""Exercise production attitude calculations with stand-ins for the Civ IV engine."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).with_name("check.cpp")
TEXT_PATH = "Assets/XML/Text/HiddenAttitudes_CIV4GameText.xml"
ADVC_TEXT_PATH = "Assets/XML/Text/CIV4GameText_advc.xml"
BUG_PATH = "Assets/Python/BUG/AttitudeUtil.py"
TEAM_KEYS = ("TXT_KEY_MISC_ATTITUDE_TEAM_SIZE", "TXT_KEY_MISC_ATTITUDE_TEAM_SIZE_PERSONALITY")
LANGUAGES = ("English", "French", "German", "Italian", "Spanish")


def read_source(path, revision=None):
    if revision:
        return subprocess.check_output(
            ["git", "show", f"{revision}:{path}"], cwd=ROOT
        ).decode("latin-1")
    return (ROOT / path).read_text(encoding="latin-1")


def translations(path):
    text = ET.parse(ROOT / path)
    return {
        row.findtext("{*}Tag"): [row.findtext("{*}" + lang) for lang in LANGUAGES]
        for row in text.findall("{*}TEXT")
    }


def check_localization():
    hidden = translations(TEXT_PATH)
    advc = translations(ADVC_TEXT_PATH)
    bug_source = read_source(BUG_PATH)
    pattern = re.search(r'^\s+pMatch = re.match\("(.*)", sLine, re.UNICODE\)',
                        bug_source, re.MULTILINE).group(1)
    config = read_source("Assets/Config/init.xml").split('<init module="AttitudeUtil">', 1)[1]
    config = config.split("</init>", 1)[0]
    for key in TEAM_KEYS:
        assert f'"{key}"' in config and f'"{key}"' in bug_source, key
        for ordinary, wide in zip(hidden[key], hidden[key + "_WIDE"]):
            assert ordinary.startswith("%D1: "), (key, ordinary)
            assert wide == ordinary.replace("%D1", "%s1", 1), (key, wide)
            line = wide.replace("%s1", "-2147483665", 1)
            match = re.match(pattern, f"<negative>{line}</negative>")
            assert match and int(match[1]) == -2147483665, (key, line)

    for value in hidden["TXT_KEY_MISC_ATTITUDE_WAR_WIDE"]:
        assert value.startswith("%s1"), value
    wide_towards = hidden.get("TXT_KEY_WIDE_ATTITUDE_TOWARDS") or advc["TXT_KEY_WIDE_ATTITUDE_TOWARDS"]
    for value in wide_towards:
        assert all(token in value for token in ("%s1", "%s2", "%s3")), value


def declaration(header, name, parameters=""):
    return re.search(
        rf"^\s*((?:static )?\w+ {name}\({parameters}[^;]*?;)", header, re.MULTILINE
    ).group(1)


def definition(source, name, parameters=""):
    match = re.search(rf"^\w+ {name}\({parameters}", source, re.MULTILINE)
    end = source.index("\n}", match.start()) + 2
    return source[match.start():end]


def exercise(revision=None):
    ai_path = "CvGameCoreDLL/CvPlayerAI"
    ui_path = "CvGameCoreDLL/CvGameTextMgr"
    ai = read_source(ai_path + ".cpp", revision)
    ai_header = read_source(ai_path + ".h", revision)
    ui = read_source(ui_path + ".cpp", revision)
    ui_header = read_source(ui_path + ".h", revision)
    ai_methods = [
        ("AI_updateAttitude", "PlayerTypes"),
        ("AI_getTeamSizeAttitude", ""),
        ("AI_getWarAttitude", ""),
        ("AI_getAttitudeFromValue", ""),
    ]
    if "CvPlayerAI::AI_clampAttitude(" in ai:
        ai_methods.append(("AI_clampAttitude", ""))
    ui_methods = [("appendToAttitudeBreakdown", ""), ("getAttitudeString", "")]

    fixture = FIXTURE.read_text()
    for placeholder, methods, header, source, cls in (
        ("PLAYER", ai_methods, ai_header, ai, "CvPlayerAI"),
        ("TEXT", ui_methods, ui_header, ui, "CvGameTextMgr"),
    ):
        fixture = fixture.replace(
            f"{placeholder}_DECLARATIONS",
            "\n    ".join(declaration(header, name, params) for name, params in methods),
        )
        fixture = fixture.replace(
            f"{placeholder}_DEFINITIONS",
            "\n\n".join(definition(source, f"{cls}::{name}", params) for name, params in methods),
        )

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
    revision = sys.argv[1] if len(sys.argv) == 2 else None
    if revision is None:
        check_localization()
    sys.exit(exercise(revision))
