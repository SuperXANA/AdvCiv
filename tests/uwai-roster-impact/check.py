#!/usr/bin/env python3
"""Focused unit checks. Add two paths to replay every pinned MLPCiv experiment."""

from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "Tools"
sys.path.insert(0, str(TOOLS))
from uwai_compat import matrix, model
from uwai_compat.experiments import EXAMPLES, EXPECTED, PREFIX, experiment
from uwai_compat.impact import (BLENDS, FIELDS, POLICIES, STOCK, Population,
                                interpolate, sensitivity, twice_median)
from uwai_compat.report import Reference, Report


FIXTURES = ROOT / "tests" / "uwai-variant-compat" / "fixtures"
ANNOYED = "NoWarAttitudeProbs.ATTITUDE_ANNOYED"
CAUTIOUS = "NoWarAttitudeProbs.ATTITUDE_CAUTIOUS"
DOM, LIMIT = "iDominationVictoryWeight", "iLimitedWarRand"
FILES = tuple(Path(arg) for arg in sys.argv[1:] if not arg.startswith("-")) if __name__ == "__main__" else ()


def pair(links, rows):
    def leader(name, choices):
        choices = "".join("<Personality><PersonalityType>%s%s</PersonalityType>"
                          "<iWeight>%d</iWeight></Personality>" % (PREFIX, profile, weight)
                          for profile, weight in choices)
        return ("<LeaderHeadInfo><Type>LEADER_%s</Type><Personalities>%s</Personalities>"
                "</LeaderHeadInfo>") % (name, choices)

    identities = "".join(leader(name, choices) for name, choices in links.items())
    profiles = "".join("<LeaderPersonalityInfo><Type>%s%s</Type>%s</LeaderPersonalityInfo>"
                       % (PREFIX, name, xml) for name, xml in rows.items())
    return (("<Civ4LeaderHeadInfos><LeaderHeadInfos>%s</LeaderHeadInfos>"
             "</Civ4LeaderHeadInfos>" % identities).encode(),
            ("<Civ4LeaderPersonalityInfos><LeaderPersonalityInfos>%s</LeaderPersonalityInfos>"
             "</Civ4LeaderPersonalityInfos>" % profiles).encode())


class Mechanics(unittest.TestCase):
    def test_exact_half_and_split_equal_values(self):
        self.assertEqual(twice_median([(0, 1), (10, 1)]), 10)
        self.assertEqual(twice_median([(0, 2), (10, 1), (10, 1)]), 10)
        self.assertEqual(twice_median([(-4, 0), (7, 10), (1, 9)]), 14)
        self.assertEqual(twice_median([(-2, 3), (-1, 3)]), -3)
        with self.assertRaises(ValueError):
            twice_median([])

    def test_signed_rounding_and_no_pre_rounding(self):
        self.assertEqual(interpolate(-3, 0, 50, LIMIT), -2)
        self.assertEqual(interpolate(3, 0, 50, LIMIT), 2)
        self.assertEqual(interpolate(0, 35, 25, ANNOYED), 13)
        self.assertEqual(interpolate(0, 35, 0, ANNOYED), 18)
        with self.assertRaises(ValueError):
            interpolate(1000000, 1, 75, LIMIT)
        self.assertEqual(interpolate(1000000, 1, 100, LIMIT), 1000000)

    def test_exclusions_shared_links_and_unlisted_template(self):
        pop = Population(*pair(
            {"BARBARIAN": [("X", 1), ("Y", 3)], "ONE": [("X", 1), ("A", 2), ("A", 1), ("B", 1)],
             "TWO": [("B", 1)]},
            dict.fromkeys(["DEFAULTS", "X", "Y", "TEMPLATE", "A", "B"], "")))
        self.assertEqual(set(pop.keys), {PREFIX + n for n in ("TEMPLATE", "A", "B")})
        self.assertEqual(pop.masses["probability"][PREFIX + "A"], Fraction(3, 4))
        self.assertEqual(pop.masses["probability"][PREFIX + "B"], Fraction(5, 4))
        self.assertEqual(pop.masses["leader"][PREFIX + "B"], Fraction(3, 2))
        self.assertEqual(pop.masses["pooled"][PREFIX + "A"], 3)
        self.assertEqual(pop.masses["leader"][PREFIX + "TEMPLATE"], 0)

    def test_invalid_staging_is_rejected(self):
        for links, rows in [
            ({"ONE": [("A", 0)]}, {"A": ""}),
            ({"ONE": [("A", 65535), ("B", 1)]}, {"A": "", "B": ""}),
            ({"ONE": [("A", 1)]}, {"A": "<ParentPersonality>LEADERPERSONALITY_B</ParentPersonality>",
                                   "B": ""}),
            ({"ONE": [("A", 1)]}, {"A": "<iLimitedWarRand>1.5</iLimitedWarRand>"}),
        ]:
            with self.assertRaises(ValueError):
                Population(*pair(links, rows))

    def test_native_scratch_alias_is_not_an_allocated_getter(self):
        # Two allocated flavors make the shared scratch slot 8 at 0%.
        # Two allocated contact lists then see the third slot as 8, not 0.
        sample = ("<Flavors><Flavor><FlavorType>FLAVOR_MILITARY</FlavorType>"
                  "<iFlavor>8</iFlavor></Flavor></Flavors>"
                  "<ContactRands><ContactRand><ContactType>CONTACT_RELIGION_PRESSURE</ContactType>"
                  "<iContactRand>%d</iContactRand></ContactRand></ContactRands>")
        pop = Population(*pair({"ONE": [("A", 1), ("B", 1), ("C", 1)]},
                               {"A": sample % 2, "B": sample % 12, "C": ""}))
        name = "ContactRands.CONTACT_RELIGION_PRESSURE"
        centers, rows = pop.blend(0, "registered", pop)
        self.assertEqual(centers[name], 16)
        self.assertEqual(rows[PREFIX + "C"][name], 0)
        self.assertEqual(rows[PREFIX + "C"]["MemoryDecays.MEMORY_DECLARED_WAR"], -1)
        self.assertEqual(pop.blend(0, "fixed", pop)[0][name], 4)
        self.assertEqual(pop.blend(100, "registered", pop)[1][PREFIX + "A"][name], 2)

    def test_fixed_is_a_snapshot_even_after_editing_a_reference_profile(self):
        links = {"ONE": [("A", 1)]}
        base = Population(*pair(links, {"A": "<iLimitedWarRand>30</iLimitedWarRand>"}))
        new = Population(*pair(links, {"A": "<iLimitedWarRand>10</iLimitedWarRand>"}))
        ref = Reference(json.loads(json.dumps(Reference.freeze(base).data)))
        self.assertEqual(new.blend(50, "fixed", ref)[1][PREFIX + "A"][LIMIT], 20)
        self.assertEqual(new.blend(50, "registered", ref)[1][PREFIX + "A"][LIMIT], 10)
        del ref.data["twice_median"][LIMIT]
        with self.assertRaises(ValueError):
            Reference(ref.data)

    def test_existing_weighted_fixture_matches_toolkit(self):
        pop = Population(*[(FIXTURES / ("weighted-" + n + ".xml")).read_bytes()
                           for n in ("leaders", "personalities")])
        for b in BLENDS:
            old = pop.roster.blended(b)
            rows = pop.blend(b, "registered", pop)[1]
            for p in pop.keys:
                for key, value in model.evaluate(old[p]).items():
                    self.assertEqual(rows[p][key], value)
                for key, value in model.fixed_utilities(old[p]).items():
                    self.assertEqual(rows[p][key + ".ticks"], value)

    def test_cli_read_only_and_reference_replay(self):
        args = [str(FIXTURES / ("weighted-" + name + ".xml"))
                for name in ("leaders", "personalities")]
        original = [Path(p).read_bytes() for p in args]
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "report"
            cmd = [sys.executable, str(TOOLS / "UWAIRosterImpact.py"), *args, "--after", *args]
            subprocess.run(cmd + ["--out", str(dest)], check=True, capture_output=True)
            self.assertEqual(len((dest / "changes.csv").read_text().splitlines()), 1)
            second = Path(temp) / "replay"
            subprocess.run(cmd + ["--out", str(second), "--reference", str(dest / "reference.json")],
                           check=True, capture_output=True)
            self.assertEqual((second / "values.json").read_bytes(), (dest / "values.json").read_bytes())
            self.assertEqual(subprocess.run(cmd + ["--out", str(dest)], capture_output=True).returncode, 2)
            self.assertEqual([Path(p).read_bytes() for p in args], original)

    def test_equal_display_percent_still_counts_ticks_and_team_mode(self):
        links = {"ONE": [("A", 1)]}
        raw = ("<iMakePeaceRand>110</iMakePeaceRand>"
               "<DefensivePactRefuseAttitudeThreshold>ATTITUDE_FURIOUS</DefensivePactRefuseAttitudeThreshold>")
        pop = Population(*pair(links, {"A": raw}))
        for xml, control in (("<iUWAIWarPridePercent>91</iUWAIWarPridePercent>", model.PRIDE),
                             ("<iUWAIAllyLossConcernPercent>170</iUWAIAllyLossConcernPercent>", model.CONCERN)):
            report = Report(pop, Reference.freeze(pop))
            candidate = raw.replace("<Defensive", xml + "<Defensive")
            report.add("case", "Compare equivalent human-readable values", pair(links, {"A": candidate}))
            self.assertFalse(any(row[5] == control for row in report.changes))
            self.assertTrue(all(row[11] == 1 for row in report.summary))
            self.assertTrue(all(row[12 + model.CANONICAL.index(control)] == 1 for row in report.summary))


@unittest.skipUnless(FILES, "supply pinned leader and personality XML to replay MLPCiv")
class RealRoster(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = tuple(p.read_bytes() for p in FILES)
        base = cls.base = Population(*cls.raw)
        if base.hashes != EXPECTED:
            raise ValueError("use the exact 3127e5ca XML blobs")
        cls.report = Report(base, Reference.freeze(base))
        for key, description in EXAMPLES.items():
            cls.report.add(key, description, experiment(cls.raw, key))

    def run_at(self, scenario, percent=50, policy="registered"):
        return self.report.data["runs"][scenario][str(percent)][policy]

    def value(self, run, name, field, side="after"):
        index = run[side][PREFIX + name] if name else run["median_" + side]
        return self.report.data["vectors"][index][FIELDS.index(field)]

    def test_population_and_original_decisions(self):
        self.assertEqual((len(self.base.rows), len(self.base.keys), len(matrix.SCALARS),
                          len(STOCK), len(set(STOCK))), (146, 144, 79, 261, 261))
        self.assertEqual(sum(bool(self.base.missing[p]) for p in self.base.keys), 13)
        for b in BLENDS:
            run = self.run_at("six_duplicates", b)
            for p, state in self.base.roster.blended(b).items():
                if p in self.base.keys:
                    for k, v in model.evaluate(state).items():
                        self.assertEqual(self.value(run, p[len(PREFIX):], k, "before"), v)

    def test_breakpoints(self):
        thresholds = {r[0]: r[-2:] for r in sensitivity(self.base)}
        self.assertEqual(thresholds[ANNOYED], (1, 1))
        self.assertEqual(thresholds[DOM][1], 2)
        self.assertEqual(thresholds[LIMIT][0], 6)
        self.assertEqual(thresholds[model.PEACE_WEIGHT][1], 6)
        self.assertEqual(thresholds[model.MAKE_PEACE][0], 14)

    def test_published_result_tables_and_snapshot(self):
        golden = ROOT / "docs" / "reviews" / "uwai-roster"
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "results"
            self.report.save(output)
            for name in ("reference.json", "summary.csv", "median-changes.csv", "sensitivity.csv"):
                self.assertEqual((golden / name).read_text(encoding="utf-8"),
                                 (output / name).read_text(encoding="utf-8"), name)

    def test_all_duplicate_deltas_and_per_blend_counts(self):
        expected = {DOM: (15, 20), LIMIT: (120, 115), ANNOYED: (17.5, 15), CAUTIOUS: (70, 65)}
        for b, cells in zip(BLENDS, (576, 576, 576, 498, 0)):
            run = self.run_at("six_duplicates", b)
            self.assertEqual(run["changed_stock_cells"], cells)
            actual = {f: (self.value(run, None, f, "before"), self.value(run, None, f))
                      for f in STOCK}
            self.assertEqual({k: v for k, v in actual.items() if v[0] != v[1]}, expected)
            for policy in ("leader", "probability", "fixed"):
                self.assertEqual(self.run_at("six_duplicates", b, policy)["changed_medians"], 0)
        run = self.run_at("six_duplicates")
        for leader, expected in (("LUNA", (18, 118, 13, 63)), ("RUSA", (38, 98, 33, 43)),
                                 ("AQASHA", (35, 88, 8, 48)), ("NERATH", (35, 108, 8, 48))):
            self.assertEqual(tuple(self.value(run, leader, k) for k in (DOM, LIMIT, ANNOYED, CAUTIOUS)),
                             expected)

    def test_template_and_unequal_weights(self):
        self.assertEqual(self.run_at("unused_parent", 75)["changed_profiles"], 66)
        for p in ("leader", "probability", "fixed", "pooled"):
            self.assertEqual(self.run_at("unused_parent", 50, p)["changed_medians"], 0)
        for p, result in zip(POLICIES, (15, 17.5, 20, 17.5, 20)):
            self.assertEqual(self.value(self.run_at("strategic_weighted", 50, p), None, ANNOYED), result)
        self.assertEqual(self.value(self.run_at("strategic_reversed", 50, "probability"), None, ANNOYED), 15)
        for p in ("registered", "leader", "probability", "fixed"):
            self.assertEqual(self.run_at("strategic_weighted", 50, p), self.run_at("strategic_rescaled", 50, p))
        self.assertEqual(self.run_at("strategic_rescaled", 50, "pooled")["changed_medians"], 49)

    def test_inherited_decisions_and_wonder_rule(self):
        self.assertEqual([row[13] for row in self.report.summary if row[:2] == ("six_peace", "registered")],
                         [144, 36, 0, 0, 0])
        run = self.run_at("fifteen_peace")
        self.assertEqual(self.value(run, "LUNA", model.VENGEANCE), 2)
        self.assertEqual(self.value(run, "RUSA", model.PRIDE + ".ticks"), 468)
        for b in BLENDS:
            r = self.run_at("override_chain", b, "fixed")
            for k in (model.PRIDE, model.CONCERN):
                self.assertEqual(self.value(r, "RUSA_CUSTOM", k), 0)
            self.assertEqual(self.value(r, "RUSA_CUSTOM", "TeamPrideInput"), "direct 0")
            self.assertEqual(self.value(r, "RUSA_CUSTOM", "iUWAILimitedWarBaseConfidencePercent"), 115)
        r = self.run_at("override_chain", 50, "fixed")
        self.assertEqual(self.value(r, "RUSA_CUSTOM", model.PARTNER_COST), 150)
        self.assertEqual(self.value(r, "RUSA_CUSTOM", model.VENGEANCE), 8)
        self.assertEqual(self.value(r, "RUSA_CUSTOM", "iUWAIWonderOpportunityCostWeight"), 30)

    def test_fixed_invariance_and_100_percent_bypass(self):
        for scenario in EXAMPLES:
            for b in BLENDS:
                for policy in POLICIES if b == 100 else ("fixed",):
                    run = self.run_at(scenario, b, policy)
                    for p, vector in run["before"].items():
                        self.assertEqual(vector, run["after"][p], (scenario, b, policy, p))
        r = self.run_at("strategic_weighted", 50, "fixed")
        self.assertEqual(self.value(r, "RUSA_BORDER_WAR", LIMIT), 85)
        self.assertEqual(self.value(r, "RUSA", LIMIT), 100)
        self.assertEqual(tuple(p.read_bytes() for p in FILES), self.raw)


if __name__ == "__main__":
    if len(FILES) not in (0, 2):
        sys.exit("usage: check.py [LEADERS PERSONALITIES]")
    unittest.main(argv=[sys.argv[0]], verbosity=2)
