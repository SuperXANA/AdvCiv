#!/usr/bin/env python3
# XANA: 12-07-2026 Verify signed City Bonus attitude totals (ChatGPT)
"""Verify full City Bonus attitude aggregation with Civ IV engine stand-ins."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).with_name("check_wide.cpp")


def read_source(path, revision=None):
    if revision:
        return subprocess.check_output(
            ["git", "show", f"{revision}:{path}"], cwd=ROOT
        ).decode("latin-1")
    return (ROOT / path).read_text(encoding="latin-1")


def declaration(header, name, parameters=""):
    return re.search(
        rf"^\s*((?:static )?\w+ {name}\({parameters}[^;]*?;)", header, re.MULTILINE
    ).group(1)


def definition(source, name, parameters=""):
    match = re.search(rf"^\w+ {name}\({parameters}", source, re.MULTILINE)
    end = source.index("\n}", match.start()) + 2
    return source[match.start():end]


def exercise(revision=None, case=None):
    ai_path = "CvGameCoreDLL/CvPlayerAI"
    ui_path = "CvGameCoreDLL/CvGameTextMgr"
    ai = read_source(ai_path + ".cpp", revision)
    ai_header = read_source(ai_path + ".h", revision)
    ui = read_source(ui_path + ".cpp", revision)
    ui_header = read_source(ui_path + ".h", revision)
    ai_methods = [
        ("AI_updateAttitude", "PlayerTypes"),
        ("AI_getWarAttitude", ""),
        ("AI_getAttitudeFromValue", ""),
    ]
    if "CvPlayerAI::AI_clampAttitude(" in ai:
        ai_methods.append(("AI_clampAttitude", ""))
    ui_methods = [
        ("appendToAttitudeBreakdown", ""),
        ("appendToAttitudeBreakdownWithExtraDescription", ""),
        ("getAttitudeString", ""),
    ]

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

    with tempfile.TemporaryDirectory(prefix="city-bonus-wide-") as temp:
        source = Path(temp) / "check.cpp"
        binary = Path(temp) / "check"
        source.write_text(fixture)
        subprocess.run([
            "g++", "-std=c++03", "-Wall", "-Wextra", "-Werror", "-pedantic",
            "-fno-exceptions", "-fsanitize=undefined", "-fno-sanitize-recover=all",
            str(source), "-o", str(binary),
        ], check=True)
        return subprocess.run([str(binary)] + ([case] if case else []), cwd=temp,
                              capture_output=True, text=True)


if __name__ == "__main__":
    result = exercise()
    assert result.returncode == 0, result.stderr
    print(result.stdout.strip())
    if len(sys.argv) == 2:
        revision = sys.argv[1]
        for case in ("ai-overflow", "tooltip-overflow", "war-order"):
            result = exercise(revision, case)
            assert result.returncode != 0, (case, result.stdout)
            diagnostic = "warCalls == 1" if case == "war-order" else "signed integer overflow"
            assert diagnostic in result.stderr, (case, result.stderr)
            print(f"{revision}: reproduced {case}")
# XANA: 12-07-2026 Verify signed City Bonus attitude totals (ChatGPT)
