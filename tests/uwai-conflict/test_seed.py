"""Run this file directly for the original scope tests and the late-join tests."""
import hashlib
import sqlite3
import unittest
from contextlib import closing
from itertools import product
from unittest.mock import patch

import scope_lab as scope
import seed_lab as lab
from leader_filter import historical_selection
from seed_lab import A, N, R, DEFAULT_CONTEXT as CTX, MODES, Utility, Loop

AN, NR, RN = (A[1], N[1]), (N[1], R[1]), (R[1], N[1])
ALT = (N[0], "LEADERPERSONALITY_NERATH_LAB_VARIANT")  # synthetic


def receipt(i, **changes):
    return CTX._replace(game_id=f"{i:016x}", **changes)


class FrozenSeedTests(unittest.TestCase):
    def setUp(self):
        self.db = lab.example_archive()
        self.addCleanup(self.db.close)

    def game(self, mode="compact", **kwargs):
        game = lab.open_loop(kwargs.pop("db", self.db), mode=mode, **kwargs)
        self.addCleanup(game.db.close)
        return game

    def restore(self, image):
        game = Loop.restore(image)
        self.addCleanup(game.db.close)
        return game

    def test_exact_example_and_reverse(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                g = self.game(mode)
                self.assertIsNone(g.evaluate(0, 1))
                self.assertEqual(g.join(1, N, 30), 1)
                self.assertIsNone(g.evaluate(1, 2))
                self.assertEqual(g.evaluate(0, 1), Utility(8, 8))
                self.assertEqual(g.evaluate(0, 1).total, 16)
                self.assertEqual(g.evaluate(1, 0), Utility(0, 8))
                self.assertEqual(g.evaluate(0, 1, war=False), Utility(0, 0))
                g.join(2, R, 65)
                self.assertEqual(g.evaluate(1, 2), Utility(0 if mode == "start" else -8, 0))
                self.assertEqual(g.evaluate(2, 1), Utility(0, 0))

    def test_literal_historical_leader_filter(self):
        gid = receipt(1).game_id
        rows = [(gid, *AN, A[0], N[0]), (gid, *NR, N[0], R[0])]
        for mode, roster, n in (("start", (N, R), 1), ("either", (N,), 2),
                                ("both", (N,), 1), ("both", (N, R), 2)):
            chosen = historical_selection(self.db, rows, (A,), roster, mode)
            self.assertEqual(len(chosen), n)
            self.assertEqual(chosen[0], (*AN, gid, 40))
        # In a Random Personalities archive Aqasha could have played Nerath's
        # personality. Its history is transferable to Nerath, its lore is not.
        more = rows + [(gid, *NR, A[0], R[0]), (gid, *NR, A[0], N[0])]
        chosen = historical_selection(self.db, more, (A,), (), "start")
        self.assertEqual(chosen, [(*AN, gid, 40), (*NR, gid, -40)])
        self.assertEqual(self.game("start").evidence(*NR), (0, 0))

    def test_missed_rosters(self):
        for mode, possible in product(MODES, [(), (N,), (R,), (N, R)]):
            g = self.game(mode, summonable=possible)
            g.join(9, R, 4)
            g.join(1, N, 10)
            present = (mode in ("hybrid", "all", "compact") or
                       (mode == "either" and bool(possible)) or
                       (mode == "both" and len(possible) == 2))
            self.assertEqual(g.evaluate(1, 9).remembered, -8 if present else 0,
                             (mode, possible))
            self.assertEqual(g.evaluate(0, 1).multiversal, 8)
            self.assertEqual(g.evaluate(0, 1).remembered,
                             0 if mode == "both" and N not in possible else 8)

    def test_frozen_before_between_after_joins_even_if_archive_changes(self):
        for mode in MODES:
            with self.subTest(mode=mode), closing(lab.example_archive()) as archive:
                g = self.game(mode, db=archive)
                before = g.image()
                g.join(1, N, 30)
                between = g.image()
                self.assertEqual(lab.record(archive, receipt(2), [(*NR, 40)]), "recorded")
                g.join(2, R, 65)
                after = g.image()
                new_loop = self.game(mode, db=archive, ctx=receipt(90))
                self.assertEqual(new_loop.evidence(*NR), (0, 0 if mode == "start" else 2))
                archive.close()
                for checkpoint in (before, between, after):
                    replay = self.restore(checkpoint)
                    self.assertEqual(replay.image(), checkpoint)
                    if replay.active(1) is None:
                        replay.join(1, N, 30)
                    if replay.active(2) is None:
                        replay.join(2, R, 65)
                    self.assertEqual(g.evaluate(1, 2), replay.evaluate(1, 2))
                    self.assertEqual(replay.image(), after)
                    self.assertEqual(replay.evaluate(1, 2).total, 0 if mode == "start" else -8)

    def test_variant_and_leader_are_independent(self):
        lab.record(self.db, receipt(2), [(ALT[1], R[1], 30), (R[1], ALT[1], -5)])
        for mode in ("both", "either", "all", "compact", "hybrid"):
            g = self.game(mode, summonable=(N, ALT, ALT, R))
            g.join(1, ALT, 10)
            g.join(2, R, 12)
            self.assertEqual(g.evaluate(0, 1), Utility(0, 8))
            self.assertEqual(g.evaluate(1, 2), Utility(6, 0))
            self.assertEqual(g.evaluate(2, 1), Utility(-1, 0))
            self.assertEqual(g.evidence(*NR), (-40, 1))
            self.assertEqual(g.join(1, N, 14), 3)
            self.assertEqual(g.evaluate(1, 2), Utility(-8, 0))
            self.assertEqual(g.db.execute("SELECT personality FROM IdentityAtJoin WHERE pid=1")
                             .fetchone(), (ALT[1],))
        with self.assertRaises(ValueError):
            self.game(starters=((A[0], A[0]),))

    def test_distinct_participants_with_one_personality(self):
        twin = (R[0], N[1])
        lab.record(self.db, receipt(2), [(N[1], N[1], 25)])
        g = self.game("both", summonable=(N, twin, N))
        g.join(1, N, 10)
        g.join(2, twin, 11)
        self.assertEqual(g.evaluate(1, 2), Utility(5, 0))
        self.assertIsNone(g.evaluate(1, 1))
        self.assertEqual(g.evaluate(0, 2), Utility(8, 0))
        self.assertEqual(g.evidence(N[1], N[1]), (25, 1))

    def test_scopes_match_original_oracle(self):
        for ctx, score in [(receipt(2, season_id="A2"), 19),
                           (receipt(3, series_id="B", pool_id="group"), 29),
                           (receipt(4, pool_id="group"), -5),
                           (receipt(5, series_id="B"), 30),
                           (receipt(6, rules_key="other", pool_id="group"), 45),
                           (receipt(7, domain_id="sandbox", pool_id="group"), 50),
                           (CTX._replace(pool_id="group"), 49)]:
            lab.record(self.db, ctx, [(*NR, score), (*AN, score)])
        for ctx in (CTX, CTX._replace(season_id=None)):
            for choice in ["local", "hybrid", "series", "shared", "series+shared"] + (
                    ["season", "season+shared"] if ctx.season_id else []):
                pol = scope.Policy(choice, "group" if choice == "hybrid" or
                                   "shared" in choice else None, 17)
                wanted = scope.aggregates(self.db, ctx, pol)
                for mode in MODES:
                    g = self.game(mode, ctx=ctx, policy=pol)
                    for pair in (AN, NR, RN):
                        expected = (0, 0) if mode == "start" and pair == NR else wanted.get(pair, (0, 0))
                        self.assertEqual(g.evidence(*pair), expected, (ctx, choice, mode, pair))
        # g4 is eligible by both paths. g3 is shared across series. Self is excluded.
        g = self.game(policy=scope.Policy("hybrid", "group"))
        self.assertEqual(g.evidence(*NR), (-16, 3))

    def test_bad_scope_rejected_before_copy(self):
        for policy in [scope.Policy("shared"), scope.Policy("season", "unexpected"),
                       scope.Policy("not-a-scope")]:
            with self.assertRaises(ValueError):
                self.game(policy=policy)
        with self.assertRaises(ValueError):
            self.game(ctx=CTX._replace(season_id=None), policy=scope.Policy("season"))

    def test_zero_votes_unknown_wars_and_frozen_weight(self):
        lab.record(self.db, receipt(2), [(*NR, 0)])
        with scope.writer(self.db):
            scope.append_or_compare(self.db, receipt(3), "unknown", *scope.observation([None], pair=NR))
        g = self.game(policy=scope.Policy(weight=25))
        self.assertEqual(g.evidence(*NR), (-40, 2))
        self.assertEqual(g.evidence(*RN), (0, 0))
        h = self.restore(g.image())
        h.join(1, N, 3)
        h.join(2, R, 4)
        self.assertEqual(h.evaluate(1, 2), Utility(-5, 0))
        self.assertEqual(h.evaluate(0, 1), Utility(10, 8))
        self.assertEqual(h.policy.weight, 25)

    def test_no_seed_recursion_or_replayed_ending(self):
        g = self.game()
        lab.record(self.db, g.ctx, [(*RN, 10)])
        self.assertEqual(lab.record(self.db, g.ctx, [(*RN, 10)]), "duplicate")
        self.assertEqual(lab.record(self.db, g.ctx, [(*RN, 20)]), "conflict")
        later = self.game(ctx=receipt(7))
        self.assertEqual(later.evidence(*AN), (40, 1))
        self.assertEqual(later.evidence(*NR), (-40, 1))
        self.assertEqual(later.evidence(*RN), (10, 1))
        self.assertEqual(g.evidence(*RN), (0, 0))

    def test_order_independent_and_no_archive_writes(self):
        lab.record(self.db, receipt(2), [(*RN, -12), (*AN, 13)])
        with closing(scope.database()) as reversed_db:
            lab.record(reversed_db, receipt(2), [(*AN, 13), (*RN, -12)])
            lab.record(reversed_db, receipt(1), [(*NR, -40), (*AN, 40)])
            original = self.db.serialize()
            for mode in MODES:
                self.assertEqual(self.game(mode).image(),
                                 self.game(mode, db=reversed_db, summonable=(R, N, N)).image())
            self.assertEqual(self.db.serialize(), original)
            self.assertEqual(self.db.execute("SELECT count(*) FROM sqlite_temp_schema").fetchone(), (0,))

    def test_failed_second_pass_discards_first_pass(self):
        # Fail after hybrid has already copied starter scores.
        with patch.object(lab, "AGG", "SELECT * FROM missing_table"):
            g = self.game("hybrid")
        self.assertEqual((g.mode, g.status), ("neutral", "archive-error"))
        self.assertEqual(g.evidence(*AN), (0, 0))
        g.join(1, N, 1)
        self.assertEqual(g.evaluate(0, 1), Utility(0, 8))
        self.assertTrue(self.game().evidence(*AN)[1])

    def test_archive_absent_or_wrong_version_is_neutral_forever(self):
        with closing(scope.database(1)) as old:
            for archive in (None, old):
                g = self.game(db=archive)
                self.assertEqual(g.mode, "neutral")
                h = self.restore(g.image())
                h.join(1, N, 20)
                self.assertEqual(h.evaluate(0, 1), Utility(0, 8))
        self.assertEqual(self.game().evidence(*AN), (40, 1))

    def test_full_detail_retries_compact_then_neutral(self):
        for i in range(2, 801):
            lab.record(self.db, receipt(i), [(*NR, -40)])
        g = self.game("all", ceiling=24 * lab.PAGE)
        self.assertEqual((g.mode, g.status), ("compact", "fallback"))
        self.assertEqual(g.evidence(*NR), (-32000, 800))
        self.assertEqual(g.db.execute("SELECT count(*) FROM SeedScore").fetchone(), (0,))
        self.assertLessEqual(len(g.image()), 24 * lab.PAGE)
        # Force overflow even after compaction using distinct synthetic identities.
        lab.record(self.db, receipt(999), [(f"LEADERPERSONALITY_X{i}", R[1], 20)
                                           for i in range(1200)])
        h = self.game("all", ceiling=24 * lab.PAGE)
        self.assertEqual((h.mode, h.status), ("neutral", "over-budget"))
        self.assertEqual(h.evidence(*NR), (0, 0))
        self.assertEqual(h.db.execute("SELECT count(*) FROM SeedPair").fetchone(), (0,))
        self.assertEqual(h.active(0)[1], A[0])

    def test_compaction_never_widens_an_eligibility_filter(self):
        for i in range(2, 401):
            lab.record(self.db, receipt(i), [(*AN, 40)])
        for mode, roster in (("start", (N, R)), ("either", ()), ("both", (N,))):
            g = self.game(mode, summonable=roster, ceiling=24 * lab.PAGE)
            self.assertEqual((g.mode, g.status), ("compact", "fallback"))
            self.assertEqual(g.evidence(*AN), (16000, 400))
            self.assertEqual(g.evidence(*NR), (0, 0))
            self.assertEqual(self.restore(g.image()).requested, mode)

    def test_image_limit_legacy_and_v1_hash(self):
        self.assertEqual(hashlib.sha256(lab.BASE_SQL.encode("ascii")).hexdigest(), lab.V1_HASH)
        self.assertIn("#define SQL_SCHEMA_VERSION (1)",
                      (lab.DLL / "CvDatabaseSchema.h").read_text(encoding="utf8"))
        with closing(sqlite3.connect(":memory:")) as v1:
            v1.executescript("PRAGMA page_size=1024;" + lab.BASE_SQL + "PRAGMA user_version=1;")
            with self.assertRaises(ValueError):
                Loop.restore(v1.serialize())
        g = self.game()
        self.assertLessEqual(len(g.image()), lab.CAP)
        self.assertEqual(g.db.execute("PRAGMA max_page_count").fetchone(), (16384,))
        for image in (b"", g.image()[:-1], bytes(lab.CAP + lab.PAGE)):
            with self.assertRaises(ValueError):
                Loop.restore(image)
        with scope.writer(g.db), self.assertRaises(ValueError):
            g.image()


def load_tests(loader, tests, pattern):
    tests.addTests(loader.loadTestsFromTestCase(scope.ScopeTests))
    return tests


if __name__ == "__main__":
    unittest.main(verbosity=2)
