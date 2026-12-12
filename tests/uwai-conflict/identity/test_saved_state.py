"""Exercise decoded CvGame and CvPlayer fields independently."""

from copy import deepcopy
import unittest

from policy import Identity
from saved_state import assignment, restore

A, N = "LEADER_AQASHA", "LEADER_NERATH"
FIRE, ICE = "LEADERPERSONALITY_AQASHA", "LEADERPERSONALITY_NERATH"
NEW = "LEADERPERSONALITY_NEW"


def frozen():
    return {
        "game_id": "b2" * 16, "closed": False, "published": False,
        "history": {(A, N): 7, (ICE, A): -2},  # Already weighted.
        "contacts": {(A, N): True, (N, A): True},
        "plans": {(3, 1): {"personalities": (A, ICE), "goal": 4,
                           "turn": 91, "baseUtility": -77}},
        "events": [{"personalities": (A, N), "declarationTurn": 51,
                    "evaluationTurn": None, "utility": None, "sponsored": True},
                   {"personalities": (FIRE, N), "declarationTurn": 78,
                    "evaluationTurn": 67, "utility": 124, "sponsored": False}]
    }


class SavedStateTests(unittest.TestCase):
    def test_translate_frozen_and_pending_fields_once(self):
        ids = Identity()
        raw = frozen()
        result = restore(29, raw, ids)
        self.assertEqual(raw, frozen())
        expected = frozen()
        expected["history"] = {(FIRE, ICE): 7, (ICE, FIRE): -2}
        expected["contacts"] = {(FIRE, ICE): True, (ICE, FIRE): True}
        expected["plans"][3, 1]["personalities"] = (FIRE, ICE)
        for event in expected["events"]:
            event["personalities"] = (FIRE, ICE)
        self.assertEqual(result, expected)
        self.assertEqual(restore(29, result, ids), result)

    def test_old_game_multiplayer_and_publication_flags(self):
        ids = Identity()
        self.assertIsNone(restore(28, None, ids))
        self.assertIsNone(restore(29, frozen(), ids, multiplayer=True))
        for published in (False, True):
            state = dict(frozen(), closed=True, published=published, plans={})
            result = restore(29, state, ids)
            for field in ("game_id", "closed", "published"):
                self.assertEqual(result[field], state[field])

    def test_equal_duplicates_collapse_conflicts_abort(self):
        ids = Identity()
        for field, value, other in (("history", 7, -1), ("contacts", True, False)):
            raw = frozen()
            raw[field] = [((A, N), value), ((FIRE, ICE), value)]
            self.assertEqual(restore(29, raw, ids)[field], {(FIRE, ICE): value})
            raw[field].append(((A, ICE), other))
            before = deepcopy(raw)
            with self.assertRaises(ValueError):
                restore(29, raw, ids)
            self.assertEqual(raw, before)

    def test_renamed_removed_and_unseeded_personalities(self):
        ids = Identity(live={NEW, ICE}, renames=[(FIRE, NEW)])
        self.assertEqual(assignment(25, FIRE, ids), NEW)
        self.assertEqual(restore(29, frozen(), ids)["history"][NEW, ICE], 7)
        ids = Identity(live={ICE})
        dormant = restore(29, frozen(), ids)
        self.assertEqual(dormant["history"], {(A, ICE): 7, (ICE, A): -2})
        self.assertIsNone(assignment(25, FIRE, ids))
        ids = Identity(live={FIRE, ICE, NEW}, parents={NEW: FIRE})
        self.assertEqual(restore(29, dormant, ids)["history"],
                         {(FIRE, ICE): 7, (ICE, FIRE): -2})

    def test_invalid_last_event_cannot_publish_a_partial_translation(self):
        raw = dict(frozen(), closed=True, plans={})
        for malformed in ((A, ""), "ab", (N,), (None, N)):
            raw["events"][-1]["personalities"] = malformed
            before = deepcopy(raw)
            with self.assertRaises(ValueError):
                restore(29, raw, Identity())
            self.assertEqual(raw, before)

    def test_random_personalities_use_saved_assignment(self):
        ids = Identity()
        # Two visible Aqashas drew different identities. The first drew Nerath.
        slots = [(A, 1), (A, 0)]
        assigned = [assignment(23, ordinal, ids, [A, N]) for _, ordinal in slots]
        self.assertEqual(assigned, [ICE, FIRE])
        history = restore(29, frozen(), ids)["history"]
        self.assertEqual(history[tuple(assigned)], -2)
        self.assertEqual(history[tuple(reversed(assigned))], 7)

    def test_ordinal_provenance_and_named_fields(self):
        ids = Identity()
        self.assertEqual(assignment(24, 1, ids, [ICE, FIRE]), FIRE)
        self.assertEqual(assignment(25, FIRE, ids, [FIRE, ICE]), FIRE)
        self.assertEqual(assignment(25, FIRE, ids, [ICE, FIRE]), FIRE)
        for version, value in ((23, -1), (24, -1), (25, "")):
            self.assertIsNone(assignment(version, value, ids))
        for version, value, order in ((23, 0, None), (24, 0, None), (23, 1, [A]),
                                      (24, 0, [A]), (24, 0, [ICE, ICE]), (25, A, None)):
            with self.assertRaises(ValueError):
                assignment(version, value, ids, order)


if __name__ == "__main__":
    unittest.main()
