#!/usr/bin/env python3
# XANA: 12-08-2026 Check installed Hated Diplomacy leader XML fields (ChatGPT)
"""Check Hated leader fields against the installed schema's element sequence."""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET


ASSETS = Path(__file__).resolve().parents[2] / "Assets" / "XML" / "Civilizations"
XDR = "{urn:schemas-microsoft-com:xml-data}"
DATATYPE = "{urn:schemas-microsoft-com:datatypes}type"
FIELDS = {
    "iDifferentReligionAttitudeChangeLimit": [
        ("iHateReligionAttitudeChange", "-3", "int"),
        ("iHateReligionAttitudeDivisor", "-10", "int"),
        ("iHateReligionAttitudeChangeLimit", "-4", "int"),
    ],
    "iFavoriteCivicAttitudeChangeLimit": [
        ("iHateCivicAttitudeChange", "-2", "int"),
        ("iHateCivicAttitudeDivisor", "-8", "int"),
        ("iHateCivicAttitudeChangeLimit", "-3", "int"),
    ],
    "FavoriteReligion": [
        ("HateCivic", "CIVIC_DESPOTISM", None),
        ("HateReligion", "RELIGION_BUDDHISM", None),
    ],
}


def check_record(record, references):
    names = [child.tag.split("}", 1)[1] for child in record]
    counts = Counter(names)
    assert counts.keys() <= references.keys(), sorted(counts.keys() - references.keys())
    order = {name: index for index, name in enumerate(references)}
    assert names == sorted(names, key=order.__getitem__), record[0].text
    for name, reference in references.items():
        assert int(reference.get("minOccurs", "1")) <= counts[name] <= 1, name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", type=Path, help="Use a prior schema as a negative control.")
    args = parser.parse_args()
    leaders = ET.parse(ASSETS / "CIV4LeaderHeadInfos.xml").getroot()
    namespace = leaders.tag.split("}", 1)[0] + "}"
    assert namespace == "{x-schema:CIV4CivilizationsSchema.xml}"
    schema = ET.parse(args.schema or ASSETS / "CIV4CivilizationsSchema.xml").getroot()
    types = {child.attrib["name"]: child for child in schema.findall(XDR + "ElementType")}
    leader_type = types["LeaderHeadInfo"]
    assert leader_type.get("content") == "eltOnly"
    assert leader_type.get("order", "seq") == "seq"
    references = {child.attrib["type"]: child for child in leader_type.findall(XDR + "element")}
    records = leaders.findall(f"{namespace}LeaderHeadInfos/{namespace}LeaderHeadInfo")
    assert records
    for record in records:
        check_record(record, references)

    configured = deepcopy(records[0])
    for anchor, fields in FIELDS.items():
        index = next(
            index for index, child in enumerate(configured)
            if child.tag == namespace + anchor
        )
        for offset, (name, value, _) in enumerate(fields, 1):
            new_child = ET.Element(namespace + name)
            new_child.text = value
            configured.insert(index + offset, new_child)
    check_record(configured, references)
    for fields in FIELDS.values():
        for name, _, datatype in fields:
            assert references[name].get("minOccurs") == "0", name
            assert references[name].get("maxOccurs", "1") == "1", name
            assert types[name].get("content") == "textOnly", name
            assert types[name].get(DATATYPE) == datatype, name

    print(f"Checked {len(records)} stock leader records and one record with all eight Hated fields.")


if __name__ == "__main__":
    main()
# XANA: 12-08-2026 Check installed Hated Diplomacy leader XML fields (ChatGPT)
