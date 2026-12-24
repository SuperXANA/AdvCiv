#!/usr/bin/env python3
"""Run the authoring compatibility regression suite with Python 3's standard library."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
CLI = HERE.parents[1] / "Tools" / "UWAIPersonalityCompat.py"
FIXTURES = HERE / "fixtures"
CANON = ("UWAIPreWarTributeMaxAttitude", "iUWAINemesisVengefulness",
         "iUWAIAllyLossConcernPercent", "iUWAIAngeredPartnerCostPercent",
         "iUWAIWarPridePercent")


class AuthoringTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for src in FIXTURES.glob("*.xml"):
            shutil.copyfile(src, self.root / src.name)

    def run_cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, str(CLI)] + list(args),
                                cwd=str(self.root), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(result.returncode == 0, ok, (args, result.stdout, result.stderr))
        if not ok:
            self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def read(self, name):
        return (self.root / name).read_bytes()

    def change(self, name, old, new):
        raw = self.read(name)
        self.assertIn(old, raw)
        (self.root / name).write_bytes(raw.replace(old, new, 1))

    def apply(self, leaders="leaders.xml", personalities="personalities.xml",
              settings="legacy.xml", output="preview.xml", *flags, ok=True):
        return self.run_cli("transfer", leaders, personalities, settings, "--out",
                            output, *flags, ok=ok)

    def report(self, leaders, personalities, profile, blend=100):
        text = self.run_cli("validate", leaders, personalities, "--report", "--blend", str(blend))
        return json.loads(text)["profiles"]["LEADERPERSONALITY_" + profile]["decisions"]

    def check_values(self, decisions, tribute, revenge, concern, diplo, pride):
        for key, expected in zip(CANON, (tribute, revenge, concern, diplo, pride)):
            # UWAI calculates fractional pride ratings in fixed point.
            self.assertAlmostEqual(decisions[key], expected, delta=0.02, msg=key)

    def test_equal_nominal_concern_can_differ_by_one_dll_tick(self):
        self.apply()
        for name in ("legacy.xml", "preview.xml"):
            self.change(name, b"<iWarmongerRespect>1<", b"<iWarmongerRespect>0<")
            self.change(name, b"ATTITUDE_PLEASED", b"ATTITUDE_FURIOUS")
        direct = b"<iUWAIAllyLossConcernPercent>130</iUWAIAllyLossConcernPercent>"
        self.change("legacy.xml", direct, b"")
        self.change("preview.xml", direct, direct.replace(b"130", b"170"))
        # Stock fixp(.9) + scaled(8,10) yields 3481/2048. Direct per100(170)
        # yields 3482/2048. Every other decision and the raw pride units agree.
        result = self.run_cli("compare", "legacy.xml", "leaders.xml", "preview.xml",
                              "--blend", "100", ok=False)
        mismatches = json.loads(result)["mismatches"]
        self.assertTrue(mismatches)
        self.assertTrue(all(row[-2:] == [3481, 3482] for row in mismatches), mismatches)

    def test_equal_personal_pride_does_not_imply_equal_team_input(self):
        self.apply()
        self.change("preview.xml", b"<iUWAIWarPrideWeight>110</iUWAIWarPrideWeight>",
                    b"<iUWAIWarPridePercent>91</iUWAIWarPridePercent>")
        result = self.run_cli("compare", "legacy.xml", "leaders.xml", "preview.xml",
                              "--blend", "100", ok=False)
        mismatches = json.loads(result)["mismatches"]
        self.assertEqual(len(mismatches), 1, mismatches)
        self.assertEqual(mismatches[0][-3:], ["team_pride_input", ["raw", 110], ["direct", 91]])

    def test_single_personality_transfer_and_compare(self):
        initial = {p.name: p.read_bytes() for p in self.root.glob("*.xml")}
        self.run_cli("transfer", "leaders.xml", "personalities.xml", "legacy.xml")
        self.assertEqual(initial, {p.name: p.read_bytes() for p in self.root.glob("*.xml")})
        self.apply()
        for name, data in initial.items():
            self.assertEqual(self.read(name), data)
        self.assertIn("<!-- Author’s note about the attack odds. -->".encode(), self.read("preview.xml"))
        self.assertIn(b"<![CDATA[Calibration <sample>]]>", self.read("preview.xml"))
        self.assertIn(b"<?editor saved?>", self.read("preview.xml"))
        self.assertNotIn(b"<iUWAIWarPridePercent>", self.read("preview.xml"))
        self.assertIn(b"<iUWAIWarPrideWeight>110</iUWAIWarPrideWeight>", self.read("preview.xml"))
        for blend in (0, 50, 100):
            with self.subTest(blend=blend):
                self.run_cli("compare", "legacy.xml", "leaders.xml", "preview.xml", "--blend", str(blend))
                decisions = self.report("leaders.xml", "preview.xml", "CALIBRATION", blend)
                self.check_values(decisions, -1, 0, 130, 0, 91)

        # A repeat derives an identical preview, including formatting.
        self.apply(personalities="preview.xml", output="again.xml")
        self.assertEqual(self.read("preview.xml"), self.read("again.xml"))
        self.change("preview.xml", b"<iUWAINemesisVengefulness>0<", b"<iUWAINemesisVengefulness>1<")
        self.run_cli("compare", "legacy.xml", "leaders.xml", "preview.xml", ok=False)

    def test_explicit_target_for_weighted_custom_variant(self):
        leaders = self.read("weighted-leaders.xml")
        original = self.read("weighted-personalities.xml")
        # A leader-keyed patch cannot guess which variant was intended.
        self.apply("weighted-leaders.xml", "weighted-personalities.xml", ok=False)
        self.assertFalse((self.root / "preview.xml").exists())
        self.apply("weighted-leaders.xml", "weighted-personalities.xml", "winter-settings.xml")
        self.assertEqual(self.read("weighted-leaders.xml"), leaders)
        self.assertEqual(self.read("weighted-personalities.xml"), original)
        result = self.read("preview.xml")
        start_of_winter = original.index(b"<Type>LEADERPERSONALITY_WINTER")
        self.assertEqual(result[:start_of_winter], original[:start_of_winter])
        self.assertIn(b"<![CDATA[Winter <test>]]>", result)
        self.assertIn(b"<!-- A winter-only setting with an inherited trade-tech entry. -->", result)
        self.assertIn(b"<iUWAIDiplomacyTradeValuedPartnerWeight>0</iUWAIDiplomacyTradeValuedPartnerWeight>", result)
        self.check_values(self.report("weighted-leaders.xml", "preview.xml", "SUMMER"), 2, 9, 110, 50, 75)
        self.check_values(self.report("weighted-leaders.xml", "preview.xml", "WINTER"), -1, 3, 0, 25, 41)

    def test_blend_stock_components_before_using_partial_draft(self):
        # Two eligible rows give a median refuse-to-talk threshold of 6.
        # The 7:3 selection weights do not enter this median.
        self.change("weighted-personalities.xml", b"<iBasePeaceWeight>4</iBasePeaceWeight>",
                    b"<iBasePeaceWeight>4</iBasePeaceWeight>\n      <iRefuseToTalkWarThreshold>2</iRefuseToTalkWarThreshold>")
        for blend, summer_revenge, winter_revenge in [(0, 5, 5), (50, 7, 3), (100, 9, 1)]:
            with self.subTest(blend=blend):
                for who, expected in [("SUMMER", summer_revenge), ("WINTER", winter_revenge)]:
                    values = self.report("weighted-leaders.xml", "weighted-personalities.xml", who, blend)
                    self.assertEqual(values["iUWAINemesisVengefulness"], expected)
                    self.assertEqual(values["iUWAIWarPridePercent"], 75)

    def test_all_canonical_minimums_and_maximums(self):
        for vals, expected in [
            (("NONE", 0, 0, 0, 0), (-1, 0, 0, 0, 0)),
            (("ATTITUDE_FRIENDLY", 12, 200, 200, 100), (4, 12, 200, 200, 100)),
        ]:
            with self.subTest(vals=vals):
                self.make_patch(dict(zip(CANON, vals)))
                self.apply(settings="patch.xml", output="bounds.xml")
                self.check_values(self.report("leaders.xml", "bounds.xml", "CALIBRATION"), *expected)
                (self.root / "bounds.xml").unlink()

    def make_patch(self, fields, target="LEADERPERSONALITY_CALIBRATION"):
        root = ET.Element("Civ4LeaderPersonalityInfos")
        root.set("xmlns", "x-schema:CIV4CivilizationsSchema.xml")
        record = ET.SubElement(ET.SubElement(root, "LeaderPersonalityInfos"), "LeaderPersonalityInfo")
        ET.SubElement(record, "Type").text = target
        # Canonical attitude occurs later in the XML sequence than the integers.
        for key, value in sorted(fields.items(), key=lambda pair: 1 if pair[0] == CANON[0] else 0):
            ET.SubElement(record, key).text = str(value)
        ET.ElementTree(root).write(str(self.root / "patch.xml"), encoding="utf-8", xml_declaration=True)

    def test_invalid_fields_are_all_or_nothing(self):
        for field, value in [
            ("UWAIPreWarTributeMaxAttitude", "NO_ATTITUDE"),
            ("iUWAINemesisVengefulness", 13),
            ("iUWAIAllyLossConcernPercent", -1),
            ("iUWAIAngeredPartnerCostPercent", 201),
            ("iUWAIWarPridePercent", "10.5"),
            ("iUWAIBaseVengefulNemesisWeight", -101),
            ("iUWAIPeaceDefenderRespect", 101),
            ("iUWAIDiplomacyTradeValuedPartnerWeight", 2147483648),
            ("iUWAIWarPrideWeight", 1001),
            ("UWAIProtectiveAllyAttitudeThreshold", "PLEASED"),
        ]:
            with self.subTest(field=field, value=value):
                self.make_patch({field: value})
                self.apply(settings="patch.xml", ok=False)
                self.assertFalse((self.root / "preview.xml").exists())

    def test_local_conflicts_require_replace_and_output_is_exclusive(self):
        self.apply()
        original = self.read("preview.xml")
        self.make_patch({"iUWAINemesisVengefulness": 9})
        self.apply(personalities="preview.xml", settings="patch.xml", output="revised.xml", ok=False)
        self.assertFalse((self.root / "revised.xml").exists())
        self.apply("leaders.xml", "preview.xml", "patch.xml", "revised.xml", "--replace")
        expected = original.replace(b"<iUWAINemesisVengefulness>0<", b"<iUWAINemesisVengefulness>9<")
        self.assertEqual(self.read("revised.xml"), expected)
        for dest in ("leaders.xml", "preview.xml", "legacy.xml", "revised.xml"):
            with self.subTest(dest=dest):
                before = self.read(dest)
                self.apply("leaders.xml", "preview.xml", "patch.xml", dest, "--replace", ok=False)
                self.assertEqual(self.read(dest), before)

    def test_other_branch_controls_keep_legacy_spelling_and_units(self):
        accepted = [
            ("iAtWarAttitudeChange", -100), ("iWonderConstructAnicentEmpireRand", 65535),
            ("iNuclearDeterrenceStrategyWeight", 43),
            ("iOurWordsAreBackedWithNuclearWeaponsStrategyProb", 100),
            ("iAcceptPleaRequestProb", 2147483647),
            ("NonStrategicBonusRefuseAttitudeThreshold", "NONE"),
        ]
        for field, literal in accepted:
            with self.subTest(field=field):
                self.make_patch({field: literal})
                self.apply(settings="patch.xml")
                fragment = "<{0}>{1}</{0}>".format(field, literal).encode("ascii")
                self.assertIn(fragment, self.read("preview.xml"))
                (self.root / "preview.xml").unlink()
        for field, value in [
            ("iAtWarAttitudeChange", -101), ("iWonderConstructAnicentEmpireRand", 65536),
            ("iNuclearDeterrenceStrategyWeight", 44), ("iAcceptPleaRequestProb", 2147483648),
            ("PiracyRaidThemAttitudeThreshold", "-1"),
        ]:
            with self.subTest(field=field):
                self.make_patch({field: value})
                self.apply(settings="patch.xml", ok=False)
                self.assertFalse((self.root / "preview.xml").exists())

    def test_same_level_canonical_wins_and_child_can_revive_pair(self):
        # Retain both dormant draft operands in a parent with a canonical override.
        # The child reopens the pair by changing just its attitude operand.
        self.change("weighted-personalities.xml", b"<iUWAIWarPridePercent>75",
                    b"<iUWAINemesisVengefulness>0</iUWAINemesisVengefulness><iUWAIWarPridePercent>75")
        self.change("weighted-personalities.xml", b"<UWAIProtectiveAllyAttitudeThreshold>",
                    b"<UWAIVengefulNemesisAttitudeThreshold>ATTITUDE_PLEASED</UWAIVengefulNemesisAttitudeThreshold>"
                    b"<UWAIProtectiveAllyAttitudeThreshold>")
        self.change("weighted-personalities.xml", b"<!-- A winter-only setting",
                    b"<UWAIVengefulNemesisAttitudeThreshold>ATTITUDE_FRIENDLY</UWAIVengefulNemesisAttitudeThreshold>"
                    b"<!-- A winter-only setting")
        for name, expected in [("SUMMER", 0), ("WINTER", 3)]:
            self.assertEqual(self.report("weighted-leaders.xml", "weighted-personalities.xml",
                                         name)["iUWAINemesisVengefulness"], expected)

    def test_unclamped_stock_concern_and_keyed_contact_zero(self):
        self.change("personalities.xml", b"<iWarmongerRespect>1<", b"<iWarmongerRespect>4<")
        self.change("personalities.xml", b"<?editor saved?>",
                    b"<ContactRands><ContactRand><ContactType>CONTACT_TRADE_TECH</ContactType>"
                    b"<iContactRand>0</iContactRand></ContactRand></ContactRands><?editor saved?>")
        stock = self.report("leaders.xml", "personalities.xml", "CALIBRATION")
        self.assertEqual(stock["iUWAIAllyLossConcernPercent"], -50)
        self.assertEqual(stock["iUWAIAngeredPartnerCostPercent"], 25)
        self.make_patch({"iUWAIPeaceDefenderRespect": 4})
        self.apply(settings="patch.xml")
        drafted = self.report("leaders.xml", "preview.xml", "CALIBRATION")
        self.assertEqual(drafted["iUWAIAllyLossConcernPercent"], 0)

    def test_team_pride_uses_the_pooled_raw_group(self):
        sys.path.insert(0, str(CLI.parent))
        try:
            from uwai_compat import model
        finally:
            sys.path.pop(0)
        raw_zero = model.read_state({}, {"iMakePeaceRand": 0})
        raw_high = model.read_state({"iUWAIWarPrideWeight": "220"}, {})
        direct = model.read_state({"iUWAIWarPridePercent": "30"}, {})
        self.assertAlmostEqual(model.team_pride_percent([raw_zero, raw_high]), 91, delta=0.02)
        self.assertAlmostEqual(model.team_pride_percent([raw_zero, raw_high, direct]),
                               (2 * 91 + 30) / 3, delta=0.02)

    def test_shared_profile_requires_an_explicit_target(self):
        another = (b"<LeaderHeadInfo><Type>LEADER_SECOND</Type><Personalities><Personality>"
                   b"<PersonalityType>LEADERPERSONALITY_CALIBRATION</PersonalityType><iWeight>1</iWeight>"
                   b"</Personality></Personalities></LeaderHeadInfo>")
        self.change("leaders.xml", b"</LeaderHeadInfos>", another + b"</LeaderHeadInfos>")
        self.apply(ok=False)
        self.assertFalse((self.root / "preview.xml").exists())
        self.make_patch({"iUWAIWarPridePercent": 55})
        plan = json.loads(self.apply(settings="patch.xml"))
        self.assertEqual(set(plan["leaders_selecting_these_profiles"]), {"LEADER_SAMPLE", "LEADER_SECOND"})
        retry = json.loads(self.apply(personalities="preview.xml", settings="patch.xml", output="again.xml"))
        self.assertFalse(any(retry["local_changes"].values()))
        self.assertEqual(self.read("preview.xml"), self.read("again.xml"))

    def test_conflicting_spelling_and_typos_never_publish(self):
        self.apply()
        original = self.read("preview.xml")
        # The target has draft pride. --replace permits a same-name scalar edit.
        # Silently adding canonical pride would change the mode of team pooling.
        for fields in [{"iUWAIWarPridePercent": 91}, {"iUWAIWarPriedPercent": 91}]:
            with self.subTest(fields=fields):
                self.make_patch(fields)
                self.apply("leaders.xml", "preview.xml", "patch.xml", "blocked.xml", "--replace", ok=False)
                self.assertFalse((self.root / "blocked.xml").exists())
                self.assertEqual(self.read("preview.xml"), original)

    def test_repeated_stock_contact_key_uses_last_entry_in_document_order(self):
        first = (b"<ContactRand><ContactType>CONTACT_TRADE_TECH</ContactType>"
                 b"<iContactRand>8</iContactRand></ContactRand>")
        last = first.replace(b">8<", b">1<")
        self.change("personalities.xml", first, first + last)
        for profile in ["DEFAULTS", "CALIBRATION"]:
            values = self.report("leaders.xml", "personalities.xml", profile)
            self.assertEqual(values["iUWAIAngeredPartnerCostPercent"], 175)

    def test_invalid_graphs_and_duplicate_settings(self):
        def reject(name, before, after):
            path = self.root / name
            raw = path.read_bytes()
            try:
                self.change(name, before, after)
                self.run_cli("validate", "weighted-leaders.xml", "weighted-personalities.xml", ok=False)
            finally:
                path.write_bytes(raw)

        reject("weighted-leaders.xml", b">LEADERPERSONALITY_WINTER<", b">LEADERPERSONALITY_MISSING<")
        reject("weighted-personalities.xml", b">LEADERPERSONALITY_SUMMER</ParentPersonality>",
               b">LEADERPERSONALITY_MISSING</ParentPersonality>")
        reject("weighted-personalities.xml", b"<iWarmongerRespect>2</iWarmongerRespect>",
               b"<ParentPersonality>LEADERPERSONALITY_WINTER</ParentPersonality>")
        reject("weighted-personalities.xml", b"<iUWAIWarPridePercent>75</iUWAIWarPridePercent>",
               b"<iUWAIWarPridePercent>75</iUWAIWarPridePercent><iUWAIWarPridePercent>45</iUWAIWarPridePercent>")
        reject("weighted-personalities.xml", b">LEADERPERSONALITY_WINTER</Type>",
               b">LEADERPERSONALITY_SUMMER</Type>")

    # XANA: 12-24-2026 Let leaders list event-only personality variants (Claude)
    def test_event_only_choice_needs_a_rollable_sibling(self):
        def weights(summer, winter):
            raw = (FIXTURES / "weighted-leaders.xml").read_bytes()
            for name, old, new in ((b"SUMMER", b"7", summer), (b"WINTER", b"3", winter)):
                entry = b"<PersonalityType>LEADERPERSONALITY_" + name + b"</PersonalityType><iWeight>"
                self.assertIn(entry + old + b"<", raw)
                raw = raw.replace(entry + old + b"<", entry + new + b"<")
            (self.root / "weighted-leaders.xml").write_bytes(raw)

        args = ("validate", "weighted-leaders.xml", "weighted-personalities.xml")
        weights(b"7", b"0")  # Weight 0: listed, but only assigned through Python.
        self.run_cli(*args)
        weights(b"0", b"3")  # ... also when it is listed first.
        self.run_cli(*args)
        weights(b"7", b"-1")
        self.run_cli(*args, ok=False)
        weights(b"0", b"0")  # At least one choice has to be rollable.
        self.run_cli(*args, ok=False)
    # XANA: 12-24-2026 Let leaders list event-only personality variants (Claude)

    # XANA: 12-24-2026 Let personality variants override leader traits (Claude)
    def test_trait_override_follows_the_parent_field(self):
        parent = b"<ParentPersonality>LEADERPERSONALITY_SUMMER</ParentPersonality>"
        traits = b"<Traits><Trait><TraitType>TRAIT_CREATIVE</TraitType><bTrait>1</bTrait></Trait></Traits>"
        args = ("validate", "weighted-leaders.xml", "weighted-personalities.xml")
        self.change("weighted-personalities.xml", parent, parent + b"\n      " + traits)
        self.run_cli(*args)
        # The list is not a setting; a transfer leaves it alone.
        self.apply("weighted-leaders.xml", "weighted-personalities.xml", "winter-settings.xml")
        self.assertIn(parent + b"\n      " + traits, self.read("preview.xml"))
        # The schema is a sequence: Traits can't go anywhere else.
        self.change("weighted-personalities.xml", parent + b"\n      " + traits, parent)
        peace = b"<iBasePeaceWeight>4</iBasePeaceWeight>"
        self.change("weighted-personalities.xml", peace, peace + traits)
        self.run_cli(*args, ok=False)
    # XANA: 12-24-2026 Let personality variants override leader traits (Claude)

    def test_encoding_and_crlf_preserved_for_unrelated_bytes(self):
        raw = self.read("personalities.xml").decode().replace("UTF-8", "iso-8859-1")
        raw = raw.replace("Author’s", "André's").replace("\n", "\r\n").encode("latin-1")
        (self.root / "personalities.xml").write_bytes(raw)
        self.apply()
        changed = self.read("preview.xml")
        self.assertIn(b"Andr\xe9's note", changed)
        self.assertNotIn(b"\n", changed.replace(b"\r\n", b""))
        fields = [b"iUWAIAllyLossConcernPercent", b"iUWAINemesisVengefulness",
                  b"iUWAIAngeredPartnerCostPercent", b"iUWAIWarPrideWeight",
                  b"UWAIPreWarTributeMaxAttitude"]
        stripped = b"".join(line for line in changed.splitlines(keepends=True)
                            if not any(b"<" + field + b">" in line for field in fields))
        self.assertEqual(stripped, raw)


if __name__ == "__main__":
    unittest.main(verbosity=2)
