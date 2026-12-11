#!/usr/bin/env python3
"""Replay the compatibility CLI on local copies of the two pinned MLPCiv commits.

Usage: python3 tests/uwai-variant-compat/check_mlpciv.py LEGACY LEADERS PERSONALITIES
The synthetic settings are regression inputs. They are discarded after the run.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET

TOOLS = Path(__file__).resolve().parents[2] / "Tools"
sys.path.insert(0, str(TOOLS))
from uwai_compat.order import ORDER
from uwai_compat.roster import FIELDS


# Legacy: SuperXANA/MLPCiv 88b5f587. Leaders/personalities: 3127e5ca.
SHA256 = (
    "7f2f9b9b381a9c6dd87b2874d539536e6ee3f760cb0e2501761998bb27b057dc",
    "87ce15d039baee513befdd7c4520f56349e2661bbf6227b9fe60002789fcaa98",
    "fd2c4eaa9f2eecac96c372af3e1ce866e92179588364e576ae2d72196b7aa49f",
)
NS = "{x-schema:CIV4CivilizationsSchema.xml}"
BLENDS = tuple(range(101))


def run_cli(*args):
    command = [sys.executable, str(TOOLS / "UWAIPersonalityCompat.py")]
    proc = subprocess.run(command + [str(arg) for arg in args],
                          capture_output=True, text=True)
    if proc.returncode:
        raise AssertionError(proc.stderr or proc.stdout)
    return proc.stdout


def check_hashes(paths):
    for path, expected in zip(paths, SHA256):
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("expected the pinned MLPCiv bytes for %s" % path)


def compare(legacy, leaders, personalities):
    options = [token for blend in BLENDS for token in ("--blend", blend)]
    result = json.loads(run_cli("compare", legacy, leaders, personalities, *options))
    assert result["matched_records"] == 146 and not result["mismatches"], result
    assert result["blend_percents"] == list(BLENDS), result


def settings_with_all_spellings(legacy, path):
    # Add one optional field per record to avoid canonical/alias shadowing.
    # Use values that exercise different units, including previous spellings.
    sample = {
        "iAtWarAttitudeChange": "-100",
        "iUWAIBaseVengefulNemesisWeight": "-100",
        "iAcceptPleaRequestProb": "2147483647",
        "iOurWordsAreBackedWithNuclearWeaponsStrategyProb": "100",
        "iWonderConstructAnicentEmpireRand": "65535",
        "iUWAIWarPrideWeight": "55",
    }
    ET.register_namespace("", NS[1:-1])
    tree = ET.parse(legacy)
    rows = tree.getroot().findall(NS + "LeaderHeadInfos/" + NS + "LeaderHeadInfo")
    assert len(rows) == 146 and len(FIELDS) == 49
    expected = {}
    for name, row in zip(sorted(FIELDS), rows[2:]):
        token = sample.get(name, "0" if name.startswith("i") else "NONE")
        element = ET.Element(NS + name)
        element.text = token
        rank = ORDER.index(name)
        for index, child in enumerate(row):
            tag = child.tag.split("}")[-1]
            if tag in ORDER and ORDER.index(tag) > rank:
                row.insert(index, element)
                break
        else:
            row.append(element)
        expected[row.findtext(NS + "Type")] = (name, token)
    tree.write(path, encoding="utf-8", xml_declaration=True)
    return expected


def replay(legacy, leaders, personalities, temp):
    check_hashes((legacy, leaders, personalities))
    print(run_cli("validate", leaders, personalities).strip())
    compare(legacy, leaders, personalities)
    augmented = temp / "legacy-with-controls.xml"
    staged = temp / "staged.xml"
    repeated = temp / "repeated.xml"
    expected = settings_with_all_spellings(legacy, augmented)
    report = json.loads(run_cli("transfer", leaders, personalities, augmented, "--out", staged))
    assert len(report["local_changes"]) == len(expected)
    compare(augmented, leaders, staged)

    # Verify the destination using an independent parser and the actual selection links.
    profiles = {row.findtext(NS + "Type"): row for row in
                ET.parse(staged).iter(NS + "LeaderPersonalityInfo")}
    for leader in ET.parse(leaders).iter(NS + "LeaderHeadInfo"):
        key = leader.findtext(NS + "Type")
        if key in expected:
            name, token = expected[key]
            target = leader.findtext(NS + "Personalities/" + NS + "Personality/" +
                                     NS + "PersonalityType")
            assert profiles[target].findtext(NS + name) == token, (key, name)

    report = json.loads(run_cli("transfer", leaders, staged, augmented, "--out", repeated))
    assert all(not changes for changes in report["local_changes"].values())
    assert staged.read_bytes() == repeated.read_bytes()
    element_names = b"|".join(name.encode("ascii") for name in FIELDS)
    inserted_line = br"^[ \t]*<(" + element_names + br")>[^<]*</\1>\r?\n"
    recovered, count = re.subn(inserted_line, b"", staged.read_bytes(), flags=re.M)
    assert count == 49 and recovered == personalities.read_bytes()
    check_hashes((legacy, leaders, personalities))
    print("Matched 146 records at all 101 integer blends before and after transfer. "
          "Verified 49 spellings, original bytes and repeat-transfer identity.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("legacy", type=Path)
    parser.add_argument("leaders", type=Path)
    parser.add_argument("personalities", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        replay(args.legacy, args.leaders, args.personalities, Path(folder))


if __name__ == "__main__":
    main()
