"""Regression cases use only :memory: and private temporary v1 databases."""

from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from demo import A, N, FIRE, ICE, CHILD, complete, schema, weights, fire_and_ice
from experiment import offline, transaction, read_archive
from policy import Identity, summary, weighted
from saved_state import restore
from test_saved_state import frozen

FORWARD = FIRE, ICE
REVERSE = ICE, FIRE
ALT = "LEADERPERSONALITY_NERATH_EXPERIMENT"
SHARED = "LEADERPERSONALITY_SHARED"
WAR = A, N, 23, 17, 4, 40, 1, 0, 0
UNSCORED = N, A, 24, None, None, None, 0, 1, 1


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(self.db.close)
        schema(self.db)
        self.ids = Identity()

    def test_fire_and_ice_and_random_assignments(self):
        self.assertEqual(weights(), (20, 100))
        lore = fire_and_ice()
        self.assertEqual(lore, {(A, N): 8, (N, A): 8})
        complete(self.db, "g", [(A, N, 40)], [WAR, UNSCORED])
        old = read_archive(self.db)
        self.assertEqual(summary(old.evidence((A, N)), 20)["utility"], 8)
        report = transaction(self.db, self.ids, pair=FORWARD)
        self.assertEqual(report["separate"], dict(games=0, total=0, utility=0))
        self.assertEqual(report["aliases"], dict(games=1, total=40, utility=8))
        self.assertEqual(report["migrated"], report["aliases"])
        result = read_archive(self.db)
        self.assertEqual(result.wars, {("g", 0): FORWARD + WAR[2:],
                                       ("g", 1): REVERSE + UNSCORED[2:]})
        # Existing characters draw each other's personality. No defender inference.
        self.assertEqual(result.evidence(REVERSE), {})
        self.assertEqual(fire_and_ice(), lore)
        self.assertNotIn(FORWARD, lore)

    def test_current_game_exclusion_replay_and_repeat(self):
        complete(self.db, "g", [(A, ICE, 40), (ICE, A, -40)], [WAR])
        complete(self.db, "peace", [(FIRE, N, 0)])
        complete(self.db, "absent", [])
        report = transaction(self.db, self.ids, pair=FORWARD, current="g")
        self.assertEqual(report["aliases"], dict(games=1, total=0, utility=0))
        before = read_archive(self.db)
        complete(self.db, "g", [(FIRE, ICE, -50)], [UNSCORED])
        complete(self.db, "absent", [(FIRE, ICE, 50)])
        again = transaction(self.db, self.ids, pair=FORWARD)
        self.assertEqual(again["migrated"], dict(games=2, total=40, utility=4))
        self.assertEqual((again["rekeyed_events"], again["rekeyed_scores"]), (0, 0))
        self.assertEqual(before, read_archive(self.db))

    def test_equal_alias_collisions_keep_each_war_and_one_vote(self):
        complete(self.db, "g", [(A, N, 40), (FIRE, N, 40), (FIRE, ICE, 40)], [WAR, WAR])
        complete(self.db, "h", [(FIRE, ICE, 40)])
        report = transaction(self.db, self.ids, pair=FORWARD)
        self.assertEqual(report["equal_collisions"], 2)
        self.assertEqual(report["war_events"], 2)
        self.assertEqual(report["aliases"], dict(games=2, total=80, utility=8))

    def test_conflicting_alias_collisions_abort(self):
        complete(self.db, "g", [(A, N, 40), (FIRE, ICE, 0)], [WAR])
        before = read_archive(self.db)
        with self.assertRaisesRegex(ValueError, "conflicting votes"):
            transaction(self.db, self.ids)
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(before, read_archive(self.db))

    def test_failure_after_score_changes_rolls_back(self):
        complete(self.db, "g", [(A, N, 40)], [WAR])
        before = read_archive(self.db)
        # Force failure on the last write without changing the prototype schema.
        self.db.set_authorizer(lambda action, table, *args:
                               sqlite3.SQLITE_DENY if action == sqlite3.SQLITE_UPDATE and table == "rc_wars"
                               else sqlite3.SQLITE_OK)
        with self.assertRaises(sqlite3.DatabaseError):
            transaction(self.db, self.ids)
        self.db.set_authorizer(None)
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(before, read_archive(self.db))

    def test_unrecognized_versions_and_orphans_fail_closed(self):
        self.db.execute("PRAGMA user_version=2")
        with self.assertRaisesRegex(ValueError, "version"):
            transaction(self.db, self.ids)
        self.db.execute("PRAGMA user_version=1")
        self.db.execute("INSERT INTO rc_scores VALUES('lost','a','b',1)")
        with self.assertRaisesRegex(ValueError, "invalid score"):
            transaction(self.db, self.ids)

    def test_custom_schema_is_never_published(self):
        self.db.execute("CREATE INDEX added ON rc_scores(score)")
        with self.assertRaisesRegex(ValueError, "custom indexes"):
            transaction(self.db, self.ids)

    def test_retired_unknown_and_explicit_chain(self):
        complete(self.db, "g", [(A, N, 40), ("LEADER_UNMAPPED", N, -10)], [WAR])
        absent = Identity(live={ICE, CHILD})
        report = transaction(self.db, absent)
        self.assertEqual(report["dormant_ids"], [A, "LEADER_UNMAPPED"])
        self.assertEqual(read_archive(self.db).evidence((CHILD, ICE)), {})
        renamed = Identity(live={ICE, CHILD}, renames=[(FIRE, SHARED), (SHARED, CHILD)])
        report = transaction(self.db, renamed, pair=(CHILD, ICE))
        self.assertEqual(report["migrated"]["utility"], 8)
        self.assertEqual(report["dormant_ids"], ["LEADER_UNMAPPED"])
        self.assertEqual(read_archive(self.db).wars["g", 0][:2], (CHILD, ICE))

    def test_ambiguous_aliases(self):
        for changes in ([(FIRE, CHILD), (FIRE, ALT)], [(FIRE, CHILD), (ICE, CHILD)],
                        [(FIRE, ICE)], [(SHARED, "LEADERPERSONALITY_GONE")],
                        [(SHARED, FIRE)], [(CHILD, ALT)], [(A, CHILD)],
                        [(SHARED, "LEADERPERSONALITY_LOOP"), ("LEADERPERSONALITY_LOOP", SHARED)]):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                Identity(live={CHILD, ALT}, renames=changes)

    def test_distinct_teams_can_share_the_same_personality(self):
        complete(self.db, "g", [(A, FIRE, -25)])
        report = transaction(self.db, self.ids, pair=(FIRE, FIRE))
        self.assertEqual(report["aliases"], dict(games=1, total=-25, utility=-5))

    def test_frozen_history_is_independent_of_new_archive_and_weight(self):
        raw = frozen()
        snap = restore(29, raw, self.ids)
        complete(self.db, "later", [(A, N, -50)])
        self.assertEqual(transaction(self.db, self.ids, pair=FORWARD,
                                     weight=100)["migrated"]["utility"], -10)
        self.assertEqual(restore(29, snap, self.ids)["history"][FORWARD], 7)
        self.assertEqual(restore(29, raw, self.ids), snap)

    def test_child_exact_zero_unknown_and_fixed_donor_cohort(self):
        ids = Identity({FIRE, ICE, CHILD}, parents={CHILD: FIRE})
        pair = CHILD, ICE
        complete(self.db, "seed", [(A, N, 40)])
        complete(self.db, "overlap", [(FIRE, N, 45), (CHILD, N, 0)])
        complete(self.db, "unscored", [(A, N, 50)], [(N, CHILD) + UNSCORED[2:]])
        complete(self.db, "future", [(A, N, 50)])
        complete(self.db, "own", [(CHILD, N, -20)])
        seed = FORWARD, {"seed", "overlap", "unscored"}
        result = transaction(self.db, ids, pair=pair, seed=seed)
        self.assertEqual(result["aliases"], dict(games=2, total=-20, utility=-2))
        self.assertEqual(result["with_seed"], dict(games=3, total=20, utility=1))
        data = read_archive(self.db)
        self.assertEqual(data.evidence(pair, seed=seed), {"own": -20, "seed": 40, "overlap": 0})
        self.assertEqual(data.evidence(pair, current="seed", seed=seed), data.evidence(pair))
        self.assertNotIn(("seed", CHILD, ICE), data.scores)
        self.assertEqual(data.evidence(FORWARD)["overlap"], 45)

    def test_target_or_both_endpoints_require_one_explicit_donor(self):
        ids = Identity({FIRE, ICE, CHILD, ALT}, parents={CHILD: FIRE, ALT: ICE})
        complete(self.db, "g", [(A, N, 40), (N, A, -40), (CHILD, N, 20)])
        for pair in ((FIRE, ALT), (CHILD, ALT)):
            report = transaction(self.db, ids, pair=pair, seed=(FORWARD, {"g"}))
            self.assertEqual(report["with_seed"], dict(games=1, total=40, utility=8))
            self.assertEqual(report["migrated"]["games"], 0)
        for donor, cohort in ((REVERSE, {"g"}), (FORWARD, {"missing"}), (FORWARD, set())):
            with self.assertRaises(ValueError):
                transaction(self.db, ids, pair=(CHILD, ICE), seed=(donor, cohort))

    def test_weighting_signed_rounding_and_bounds(self):
        for total, n, weight, result in [(0, 0, 20, 0), (160, 4, 20, 8), (40, 4, 20, 2),
                                         (0, 4, 20, 0), (5, 2, 20, 1), (-5, 2, 20, -1),
                                         (4, 2, 20, 0), (-50, 1, 100, -10), (50, 1, 100, 10),
                                         (40, 1, -1, 0), (1, 1, 200, 1), (40, 1, 0, 0)]:
            self.assertEqual(weighted(total, n, weight), result)
        for total, n in ((51, 1), (0, 1 << 60), (1 << 58, 1 << 54)):
            with self.assertRaises(ValueError):
                weighted(total, n, 100)


class FileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name) / "old.sqlite"
        self.out = self.src.with_name("new.sqlite")
        with closing(sqlite3.connect(str(self.src), isolation_level=None)) as db:
            schema(db)
            complete(db, "g", [(A, N, 40)], [WAR])
        self.original = self.src.read_bytes()
        self.ids = Identity()

    def test_dry_run_copy_no_overwrite_and_second_pass(self):
        report = offline(self.src, self.ids, pair=FORWARD)
        self.assertIsNone(report["output"])
        self.assertEqual(list(self.src.parent.iterdir()), [self.src])
        offline(self.src, self.ids, self.out)
        migrated = self.out.read_bytes()
        for path in (self.src, self.out):
            with self.assertRaises(FileExistsError):
                offline(self.src, self.ids, path)
        again = self.src.with_name("again.sqlite")
        self.assertEqual(offline(self.out, self.ids, again)["rekeyed_scores"], 0)
        self.assertEqual(again.read_bytes(), migrated)
        self.assertEqual(self.src.read_bytes(), self.original)
        self.assertEqual(self.out.read_bytes(), migrated)

    def test_cannot_publish_into_a_database_sidecar(self):
        for suffix in ("-journal", "-WAL", "-shm"):
            reserved = Path(str(self.src) + suffix)
            with self.assertRaisesRegex(ValueError, "sidecar"):
                offline(self.src, self.ids, reserved)
            self.assertFalse(reserved.exists())

    def test_sidecars_and_conflicts_publish_nothing(self):
        for suffix in ("-journal", "-wal", "-shm"):
            marker = Path(str(self.src) + suffix)
            marker.touch()
            with self.assertRaisesRegex(ValueError, "sidecar"):
                offline(self.src, self.ids, self.out)
            marker.unlink()
        with closing(sqlite3.connect(str(self.src), isolation_level=None)) as db:
            complete(db, "bad", [(FIRE, ICE, -5), (A, N, 5)])
        bad = self.src.read_bytes()
        with self.assertRaisesRegex(ValueError, "conflicting votes"):
            offline(self.src, self.ids, self.out)
        self.assertFalse(self.out.exists())
        self.assertEqual(self.src.read_bytes(), bad)


if __name__ == "__main__":
    unittest.main()
