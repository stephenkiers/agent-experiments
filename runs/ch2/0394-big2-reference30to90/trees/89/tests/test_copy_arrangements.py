"""A copy has what the walk is like; the arrangements come only with "arrangements"."""

import unittest

from support import ClubTest

NEXT = "2028-04-29T08:00:00Z"


class CopyArrangementsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.trip()
        self.ok("PATCH", f"/trips/{self.walk}", {
            "grade": "hard", "distance_km": 12.5, "days": 2, "deposit": "5.00",
            "budget": "30.00", "needs_at_least": 4, "cancel_if_short": True, "leader_extra": True,
            "deposit_by": "2027-04-10", "needs_trips": 2, "needs_trips_grade": "moderate"})

    def copy(self, **extra):
        status, reply = self.call("POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT, **extra})
        return status, reply

    def test_plain_copy_keeps_the_walk_and_drops_arrangements(self):
        status, reply = self.copy()
        self.assertEqual(status, 201)
        self.assertEqual(reply["dates"], {})
        self.assertEqual(reply["left_out"], ["deposit", "needs_at_least", "cancel_if_short", "budget",
                                             "leader_extra", "deposit_by"])
        view = self.ok("GET", f"/trips/{reply['id']}")
        self.assertEqual((view["grade"], view["distance_km"], view["days"]), ("hard", 12.5, 2))
        self.assertEqual((view["needs_trips"], view["needs_trips_grade"]), (2, "moderate"))
        for key in ("deposit_pence", "budget_pence", "needs_at_least", "deposit_by"):
            self.assertIsNone(view[key], key)
        self.assertFalse(view["cancel_if_short"])
        self.assertFalse(view["leader_extra"])

    def test_with_the_word_they_come_and_nothing_is_left_out(self):
        status, reply = self.copy(**{"with": ["arrangements"]})
        self.assertEqual(status, 201)
        self.assertEqual(reply["dates"], {"deposit_by": "2028-04-08"})
        self.assertEqual(reply["left_out"], [])
        view = self.ok("GET", f"/trips/{reply['id']}")
        self.assertEqual((view["deposit_pence"], view["budget_pence"], view["needs_at_least"]), (500, 3000, 4))

    def test_with_the_word_and_dates_false_dates_are_left_out(self):
        status, reply = self.copy(**{"with": ["arrangements", "rooms"], "dates": False})
        self.assertEqual(status, 201)
        self.assertEqual(reply["dates"], {"deposit_by": None})
        self.assertEqual(reply["left_out"], ["deposit_by"])

    def test_rooms_alone_does_not_bring_arrangements(self):
        status, reply = self.copy(**{"with": ["rooms"]})
        self.assertEqual(status, 201)
        self.assertIn("deposit", reply["left_out"])

    def test_nothing_set_nothing_left_out(self):
        other = self.trip()
        status, reply = self.call("POST", f"/trips/{other}/copy", {"starts_at": NEXT})
        self.assertEqual((status, reply["left_out"]), (201, []))

    def test_other_word_refused(self):
        before = self.ok("GET", "/trips")["trips"]
        status, reply = self.copy(**{"with": ["arrangements", "tents"]})
        self.assertEqual(status, 400)
        self.assertIn("message", reply)
        self.assertEqual(self.ok("GET", "/trips")["trips"], before)


if __name__ == "__main__":
    unittest.main()
