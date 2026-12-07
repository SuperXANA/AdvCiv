#!/usr/bin/env python3
# XANA: 12-07-2026 Exercise CDATA in leader XML migration (ChatGPT)
"""Regression tests for comments and CDATA that contain literal XML examples."""
# XANA: 12-07-2026 Exercise CDATA in leader XML migration (ChatGPT)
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

    # XANA: 12-07-2026 Ignore processing instructions when reading leader Type (ChatGPT)
    def test_processing_instructions_preserve_real_type(self):
        leader_type = "<Type>LEADER_REAL</Type>"
        for instruction, replacement in (
            ("<?editor <Type>LEADER_OLD</Type>?>", "{}\n            " + leader_type),
            ("<?editor note?>", "<Type>{}LEADER_REAL</Type>"),
        ):
            with self.subTest(instruction=instruction):
                sample = LEADERS.replace(leader_type, replacement.format(instruction))
                self.assertEqual(ET.fromstring(sample).findtext(".//Type"), "LEADER_REAL")
                leaders, variants, count, _ = convert(sample)
                self.assertEqual(count, 1)
                self.assertIn(instruction, leaders)
                self.assertEqual(ET.fromstring(leaders).findtext(".//PersonalityType"),
                                 "LEADERPERSONALITY_REAL")
                self.assertEqual(ET.fromstring(variants).findtext(".//Type"),
                                 "LEADERPERSONALITY_REAL")
    # XANA: 12-07-2026 Ignore processing instructions when reading leader Type (ChatGPT)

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

    # XANA: 12-07-2026 Exercise CDATA in leader XML migration (ChatGPT)
    def test_cdata_preserves_literal_markup_in_leader_text(self):
        description = "<Description><![CDATA[Example </LeaderHeadInfo>\n<Personalities>]]></Description>"
        sample = LEADERS.replace("<iBasePeaceWeight>8", description + "\n            <iBasePeaceWeight>8")
        leaders, variants, count, moved = convert(sample)
        self.assertEqual((count, moved), (1, 1))
        self.assertIn(description, leaders)
        self.assertEqual(ET.fromstring(leaders).findtext(".//Description"),
                         "Example </LeaderHeadInfo>\n<Personalities>")
        self.assertEqual(ET.fromstring(variants).findtext(".//Type"), "LEADERPERSONALITY_REAL")

    def test_cdata_type_supplies_variant_key_and_moved_text_stays_literal(self):
        leader_type = "<Type><![CDATA[LEADER_REAL]]></Type>"
        peace_weight = "<iBasePeaceWeight><![CDATA[8]]></iBasePeaceWeight>"
        sample = LEADERS.replace("<Type>LEADER_REAL</Type>", leader_type)
        sample = sample.replace("<iBasePeaceWeight>8</iBasePeaceWeight>", peace_weight)
        leaders, variants, count, moved = convert(sample)
        self.assertEqual((count, moved), (1, 1))
        self.assertIn(leader_type, leaders)
        self.assertIn(peace_weight, variants)
        self.assertEqual(ET.fromstring(leaders).findtext(".//PersonalityType"), "LEADERPERSONALITY_REAL")
        self.assertEqual(ET.fromstring(variants).findtext(".//Type"), "LEADERPERSONALITY_REAL")
        self.assertEqual(ET.fromstring(variants).findtext(".//iBasePeaceWeight"), "8")
    # XANA: 12-07-2026 Exercise CDATA in leader XML migration (ChatGPT)

    # XANA: 12-07-2026 Exercise multiline token boundaries in leader XML migration (ChatGPT)
    def test_multiline_tokens_stay_with_moved_element(self):
        field = "<iBasePeaceWeight>8</iBasePeaceWeight>"
        for token in ("<?editor metadata\n                retained verbatim?>",
                      "<![CDATA[\n                ]]>"):
            with self.subTest(token=token):
                sample = LEADERS.replace(
                    field, field + " " + token + "\n"
                    "            <FavoriteCivic>NONE</FavoriteCivic>")
                ET.fromstring(sample)

                leaders, variants, count, moved = convert(sample)
                self.assertEqual((count, moved), (1, 1))
                self.assertEqual(ET.fromstring(variants).findtext(".//iBasePeaceWeight"), "8")
                self.assertEqual(ET.fromstring(leaders).findtext(".//FavoriteCivic"), "NONE")
                self.assertIn(token, variants)
                self.assertNotIn(token, leaders)
    # XANA: 12-07-2026 Exercise multiline token boundaries in leader XML migration (ChatGPT)


if __name__ == "__main__":
    unittest.main()
