"""Identity-only XML fixtures generated locally from the frozen manifest."""

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from identity_map import MANIFEST, extract, live_ids, live_parents, load_manifest


def record(group, name):
    row = ET.SubElement(group, group.tag[:-1])
    ET.SubElement(row, "Type").text = name
    return row


def link(pool, name, weight="1"):
    item = ET.SubElement(pool, "Personality")
    ET.SubElement(item, "PersonalityType").text = name
    ET.SubElement(item, "iWeight").text = weight
    return item


class IdentityMapTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.pairs = load_manifest()
        self.heads = ET.Element("LeaderHeadInfos")
        self.variants = ET.Element("LeaderPersonalityInfos")
        record(self.heads, "LEADER_DEFAULTS")
        record(self.variants, "LEADERPERSONALITY_DEFAULTS")
        self.pools = {}
        for leader, variant in self.pairs.items():
            self.pools[leader] = ET.SubElement(record(self.heads, leader), "Personalities")
            link(self.pools[leader], variant)
            record(self.variants, variant)
        self.fire = self.pools["LEADER_AQASHA"]
        self.ice = self.pools["LEADER_NERATH"]

    def write_fixture(self):
        for group in (self.heads, self.variants):
            root = ET.Element("Civ4" + group.tag, xmlns="x-schema:CIV4CivilizationsSchema.xml")
            root.append(group)
            ET.ElementTree(root).write(self.folder / ("CIV4" + group.tag + ".xml"))

    def test_frozen_manifest_and_reordering(self):
        self.assertEqual(len(self.pairs), 145)
        self.assertEqual(len(set(self.pairs.values())), 145)
        self.assertNotIn("LEADER_DEFAULTS", self.pairs)
        self.assertNotIn("LEADERPERSONALITY_DEFAULTS", self.pairs.values())
        self.assertEqual(self.pairs["LEADER_AQASHA"], "LEADERPERSONALITY_AQASHA")
        self.assertEqual(self.pairs["LEADER_NERATH"], "LEADERPERSONALITY_NERATH")
        self.heads[:] = self.heads[::-1]
        self.variants[:] = self.variants[10:] + self.variants[:10]
        self.write_fixture()
        self.assertEqual(extract(self.folder), MANIFEST.read_text(encoding="ascii"))

    def test_current_child_first_and_shared_variant_cannot_redirect_history(self):
        child = "LEADERPERSONALITY_AQASHA_EXPERIMENT"
        row = record(self.variants, child)
        ET.SubElement(row, "ParentPersonality").text = self.pairs["LEADER_AQASHA"]
        link(self.fire, child, "99")
        self.fire[:] = self.fire[::-1]
        link(self.ice, child)
        self.write_fixture()
        self.assertEqual(live_ids(self.folder), set(self.pairs.values()) | {child})
        self.assertEqual(live_parents(self.folder), {child: self.pairs["LEADER_AQASHA"]})
        self.assertNotIn(child, load_manifest().values())
        with self.assertRaises(ValueError):
            extract(self.folder)

    def test_multiple_original_candidates(self):
        link(self.fire, self.pairs["LEADER_NERATH"])
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "ambiguous original"):
            extract(self.folder)

    def test_shared_original_vs_shared_current(self):
        self.fire[0][0].text = self.ice[0][0].text
        self.write_fixture()
        self.assertEqual(live_ids(self.folder), set(self.pairs.values()))
        with self.assertRaisesRegex(ValueError, "ambiguous original owner"):
            extract(self.folder)

    def test_swapped_one_to_one_links_are_not_the_split(self):
        self.fire[0][0].text, self.ice[0][0].text = self.ice[0][0].text, self.fire[0][0].text
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "reviewed MLPCiv split"):
            extract(self.folder)

    def test_duplicate_definition_or_dangling_link(self):
        self.fire[0][0].text = "LEADERPERSONALITY_MISSING"
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "invalid personality link"):
            live_ids(self.folder)
        record(self.variants, self.pairs["LEADER_AQASHA"])
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "duplicate definition"):
            live_ids(self.folder)

    def test_duplicate_manifest_row(self):
        copy = self.folder / "bad.tsv"
        copy.write_bytes(MANIFEST.read_bytes() + b"LEADER_NERATH\tLEADERPERSONALITY_AQASHA\n")
        with self.assertRaises(ValueError):
            load_manifest(copy)


if __name__ == "__main__":
    unittest.main()
