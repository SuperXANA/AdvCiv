"""Freeze the original MLPCiv split. Current XML may validate IDs, never remap them."""

import argparse
import hashlib
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

MANIFEST = Path(__file__).with_name("original_personalities.tsv")
# SuperXANA/MLPCiv 3127e5caf0231a839956b6d6efe51d76aada77d6
# Hash the sorted TSV with LF endings. Reordering XML records is harmless.
DIGEST = "2aa923469feab87d498b87ef796a5ccbfe44261a25d6b5bdc7c8771c8b2405e8"
HEADER = "legacy\toriginal\n"


def _check(text):
    if hashlib.sha256(text.encode("ascii")).hexdigest() != DIGEST:
        raise ValueError("identity map differs from the reviewed MLPCiv split")
    return text


def load_manifest(path=MANIFEST):
    text = _check(Path(path).read_text(encoding="ascii"))
    return dict(line.split("\t") for line in text.splitlines()[1:])


def _field(node, tag):
    fields = node.findall(tag)
    if len(fields) != 1 or len(fields[0]) or not fields[0].text:
        raise ValueError(f"expected one {tag} in {node.tag}")
    return fields[0].text.strip()


def _records(folder, kind, prefix):
    group = kind + "Infos"
    path = folder / ("CIV4" + group + ".xml")
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        raise ValueError(f"{path}: {error}") from error
    for node in root.iter():
        node.tag = node.tag.split("}")[-1]  # Civ4's x-schema default namespace
    if root.tag != "Civ4" + group or len(root) != 1 or root[0].tag != group:
        raise ValueError(f"unexpected structure in {path}")
    result = {}
    for record in root[0]:
        key = _field(record, "Type")
        if record.tag != kind + "Info" or not re.fullmatch(prefix + r"[A-Z0-9_]+", key):
            raise ValueError(f"unexpected {kind} record {key!r}")
        if key in result:
            raise ValueError(f"duplicate definition of {key}")
        result[key] = record
    if not result:
        raise ValueError(f"empty {path}")
    return result


def _inspect(xml_path, original):
    folder = Path(xml_path)
    if folder.is_file():
        folder = folder.parent
    heads = _records(folder, "LeaderHead", "LEADER_")
    variants = _records(folder, "LeaderPersonality", "LEADERPERSONALITY_")
    if original and (len(heads) != 146 or len(variants) != 146 or
                     "LEADER_DEFAULTS" not in heads or "LEADERPERSONALITY_DEFAULTS" not in variants):
        raise ValueError("expected the 146 original records including defaults in each file")
    ids = set()
    parents = {}
    for key, variant in variants.items():
        if variant.find("ParentPersonality") is not None:
            parent = _field(variant, "ParentPersonality")
            if original or parent not in ids or key.endswith("_DEFAULTS"):
                raise ValueError(f"unexpected or unavailable parent {parent} of {key}")
            parents[key] = parent
        if not key.endswith("_DEFAULTS"):
            ids.add(key)

    pairs = {}
    for key, head in heads.items():
        pools = head.findall("Personalities")
        if key.endswith("_DEFAULTS"):
            if pools:
                raise ValueError(f"{key} must not select a personality")
            continue
        if len(pools) != 1 or not len(pools[0]):
            raise ValueError(f"{key} needs one nonempty Personalities list")
        if original and len(pools[0]) != 1:
            raise ValueError(f"ambiguous original identity for {key}")
        for link in pools[0]:
            target = _field(link, "PersonalityType")
            if link.tag != "Personality" or target not in ids:
                raise ValueError(f"invalid personality link {key} -> {target}")
            weight = int(_field(link, "iWeight"))
            if weight < 1 or weight > 2147483647 or (original and weight != 1):
                raise ValueError(f"invalid personality weight for {key}")
            if original:
                if target in pairs.values():
                    raise ValueError(f"ambiguous original owner of {target}")
                pairs[key] = target
    if original and set(pairs.values()) != ids:
        raise ValueError("unlinked original personality")
    return ids, parents, pairs


def live_catalog(xml_path):
    """Current definitions and explicit behavior parents. Memory use is separate."""
    return _inspect(xml_path, original=False)[:2]


def live_parents(xml_path):
    return live_catalog(xml_path)[1]


def live_ids(xml_path):
    """Current definitions, including unassigned ones. A shared reference is legal."""
    return live_catalog(xml_path)[0]


def extract(xml_path):
    """Read actual one-to-one links, never the first entry of a variant pool."""
    pairs = _inspect(xml_path, original=True)[2]
    return _check(HEADER + "".join(f"{a}\t{b}\n" for a, b in sorted(pairs.items())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["emit", "verify", "live"])
    parser.add_argument("xml_path", help="MLPCiv Assets/XML/Civilizations directory")
    args = parser.parse_args()
    try:
        if args.mode == "emit":
            sys.stdout.buffer.write(extract(args.xml_path).encode("ascii"))
        elif args.mode == "verify":
            if extract(args.xml_path) != MANIFEST.read_text(encoding="ascii"):
                raise ValueError("bundled manifest differs from XML")
            print(f"Verified {len(load_manifest())} original identities")
        else:
            current = live_ids(args.xml_path)
            originals = set(load_manifest().values())
            print(f"{len(current)} current personalities")
            for label, keys in (("Missing", originals - current), ("New", current - originals)):
                for key in sorted(keys):
                    print(label, key)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
