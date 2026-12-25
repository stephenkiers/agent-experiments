"""A limit on the waiting list."""

import json
import unittest

from support import LATE, ClubTest


class ReserveLimitTest(ClubTest):
    def limited(self, limit, places=1):
        trip = self.trip(places=places)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": limit})
        return trip

    def full(self, trip, member, guest=None):
        body = {"guest_name": guest} if guest else {}
        return self.refused(409, "POST", f"/trips/{trip}/signup", body, who=member)

    def limit_of(self, trip):
        return self.ok("GET", f"/trips/{trip}")["reserve_limit"]

    def test_set_shown_and_removed(self):
        trip = self.trip()
        self.assertIsNone(self.limit_of(trip))
        body = {"title": "Ridge", "starts_at": "2027-06-01T08:00:00Z", "places": 2, "reserve_limit": 3}
        new = self.ok("POST", "/trips", body)["id"]
        self.assertEqual([t["reserve_limit"] for t in self.ok("GET", "/trips")["trips"]], [None, 3])
        self.ok("PATCH", f"/trips/{new}", {"title": "Ridge walk"})
        self.assertEqual(self.limit_of(new), 3)
        self.ok("PATCH", f"/trips/{new}", {"reserve_limit": None})
        self.assertIsNone(self.limit_of(new))

    def test_bad_values_are_refused(self):
        trip = self.limited(2)
        for value in (-1, 1.5, "3", True, []):
            with self.subTest(value=value):
                self.assertTrue(self.refused(400, "PATCH", f"/trips/{trip}", {"reserve_limit": value}))
                self.refused(400, "POST", "/trips", {"title": "A", "starts_at": "2027-06-01T08:00:00Z",
                                                     "places": 1, "reserve_limit": value})
        self.assertEqual(self.limit_of(trip), 2)
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)

    def test_full_list_refuses_and_lowering_keeps_those_waiting(self):
        ann, bob, cat, dan = self.members("Ann A", "Bob B", "Cat C", "Dan D")
        trip = self.limited(2)
        for member in (ann, bob, cat):
            self.join(trip, member)
        self.assertTrue(self.full(trip, dan))
        self.join(trip, cat)  # signing up again changes nothing
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 0})
        self.assertEqual(self.standing(trip, cat), {"status": "waiting", "position": 2})
        self.full(trip, dan)

    def test_zero_still_fills_free_places(self):
        ann, bob = self.members("Ann A", "Bob B")
        trip = self.limited(0)
        self.assertEqual(self.join(trip, ann), {"status": "going"})
        self.full(trip, bob)

    def test_single_may_take_a_place_no_pair_is_holding(self):
        ann, bob, cat, dan = self.members("Ann A", "Bob B", "Cat C", "Dan D")
        trip = self.limited(1, places=2)
        self.join(trip, ann)
        self.join(trip, bob)
        self.join(trip, cat, guest="Gus")
        self.leave(trip, bob)  # one place, held for the pair
        self.full(trip, dan)
        self.at("2027-04-10T12:00:00Z")  # the hold lapses
        self.assertEqual(self.join(trip, dan), {"status": "going"})
        self.assertEqual(self.standing(trip, cat), {"status": "waiting", "position": 1})

    def test_late_window_offer_counts_as_waiting(self):
        ann, bob, cat = self.members("Ann A", "Bob B", "Cat C")
        trip = self.limited(1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.at(LATE)
        self.leave(trip, ann)
        self.full(trip, cat)

    def test_copy_and_export_carry_the_limit_and_old_exports_load(self):
        trip = self.limited(4)
        new = self.ok("POST", f"/trips/{trip}/copy", {"starts_at": "2027-06-05T08:00:00Z"})["id"]
        self.assertEqual(self.limit_of(new), 4)
        data = self.ok("GET", "/export")
        self.assertEqual([t["reserve_limit"] for t in data["trips"]], [4, 4])
        del data["trips"][1]["reserve_limit"]  # as an export made before this change
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual((self.limit_of(trip), self.limit_of(new)), (4, None))


if __name__ == "__main__":
    unittest.main()
