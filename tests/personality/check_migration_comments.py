#!/usr/bin/env python3
"""Regression tests for comments that contain literal XML examples."""
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Tools"))
from SplitLeaderPersonalities import convert


LEADERS = """<Civ4LeaderHeadInfos>
    <LeaderHeadInfos>
        <LeaderHeadInfo>
            <!-- Old identifier: <Type>LEADER_OLD</Type> -->
            <Type>LEADER_REAL</Type>
            <iBasePeaceWeight>8</iBasePeaceWeight>
        </LeaderHeadInfo>
    </LeaderHeadInfos>
</Civ4LeaderHeadInfos>
"""


class MigrationComments(unittest.TestCase):
    def test_commented_type_does_not_rename_variant(self):
        leaders, variants, count, _ = convert(LEADERS)
        self.assertEqual(count, 1)
        self.assertIn("<!-- Old identifier: <Type>LEADER_OLD</Type> -->", leaders)
        expected = "LEADERPERSONALITY_REAL"
        self.assertEqual(ET.fromstring(leaders).findtext(".//PersonalityType"), expected)
        self.assertEqual(ET.fromstring(variants).findtext(".//Type"), expected)

    def test_commented_migration_examples_do_not_block_conversion(self):
        sample = LEADERS.replace(
            "<LeaderHeadInfos>",
            "<!-- Examples: <Personalities> and <LeaderPersonalityInfo> -->\n"
            "    <LeaderHeadInfos>")
        leaders, _, _, _ = convert(sample)
        self.assertIn("<!-- Examples: <Personalities> and <LeaderPersonalityInfo> -->",
                      leaders)
        with self.assertRaisesRegex(SystemExit, "already uses <Personalities>"):
            convert(leaders.replace("<Personalities>", "<Personalities >"))

    def test_commented_root_does_not_supply_schema(self):
        sample = '<!-- Old root: <Civ4LeaderHeadInfos xmlns="old"> -->\n' + LEADERS.replace(
            '<Civ4LeaderHeadInfos>', '<Civ4LeaderHeadInfos xmlns="x-schema:CIV4CivilizationsSchema.xml">')
        leaders, variants, _, _ = convert(sample)
        self.assertTrue(leaders.startswith("<!-- Old root:"))
        self.assertEqual(ET.fromstring(variants).tag,
                         "{x-schema:CIV4CivilizationsSchema.xml}Civ4LeaderPersonalityInfos")

    def test_commented_block_opener_does_not_set_head_boundary(self):
        sample = LEADERS.replace(
            "<LeaderHeadInfo>",
            "<!-- Old opener: <LeaderHeadInfo> --> <LeaderHeadInfo\n        >")
        leaders, variants, _, _ = convert(sample)
        self.assertIn("<!-- Old opener: <LeaderHeadInfo> -->", leaders)
        self.assertEqual(ET.fromstring(variants).findtext(".//Type"), "LEADERPERSONALITY_REAL")

    # XANA: 12-07-2026 Preserve adjacent leader XML records (ChatGPT)
    def test_adjacent_leader_records_preserve_their_shared_line(self):
        for separator in (" ", " <!-- shared boundary\n        comment --> "):
            with self.subTest(separator=separator):
                boundary = "</LeaderHeadInfo>" + separator + "<LeaderHeadInfo>"
                sample = LEADERS.replace(
                    "</LeaderHeadInfo>",
                    boundary + "\n"
                    "            <Type>LEADER_NEXT</Type>\n"
                    "            <iBasePeaceWeight>6</iBasePeaceWeight>\n"
                    "        </LeaderHeadInfo>")
                leaders, variants, count, moved = convert(sample)
                self.assertEqual((count, moved), (2, 2))
                self.assertEqual(leaders.count(boundary), 1)
                self.assertEqual(
                    [(e.findtext("Type"), e.findtext(".//PersonalityType"))
                     for e in ET.fromstring(leaders).findall("./LeaderHeadInfos/LeaderHeadInfo")],
                    [("LEADER_REAL", "LEADERPERSONALITY_REAL"),
                     ("LEADER_NEXT", "LEADERPERSONALITY_NEXT")])
                self.assertEqual(
                    [(e.findtext("Type"), e.findtext("iBasePeaceWeight"))
                     for e in ET.fromstring(variants).findall("./LeaderPersonalityInfos/LeaderPersonalityInfo")],
                    [("LEADERPERSONALITY_REAL", "8"), ("LEADERPERSONALITY_NEXT", "6")])
    # XANA: 12-07-2026 Preserve adjacent leader XML records (ChatGPT)


if __name__ == "__main__":
    unittest.main()
