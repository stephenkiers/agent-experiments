"""A limit on the waiting list (`reserve_limit`)."""

import json
import unittest

from support import ClubTest, LATE, START


class ReserveLimitTest(ClubTest):
    def limited(self, limit, places=1):
        return self.ok("POST", "/trips", {"title": "Peak walk", "starts_at": START, "places": places,
                                          "reserve_limit": limit})["id"]

    def shown(self, trip):
        limit = self.ok("GET", f"/trips/{trip}")["reserve_limit"]
        listed = {t["id"]: t["reserve_limit"] for t in self.ok("GET", "/trips")["trips"]}
        self.assertEqual(listed[trip], limit)
        return limit

    def full(self, trip, who, guest=None):
        body = {"guest_name": guest} if guest else {}
        self.assertIn("waiting list", self.refused(409, "POST", f"/trips/{trip}/signup", body, who=who))
        self.assertEqual(self.standing(trip, who), {"status": "none"})

    def test_default_set_change_and_clear(self):
        trip = self.trip()
        self.assertIsNone(self.shown(trip))
        for value in [3, 0, None]:
            self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": value})
            self.assertEqual(self.shown(trip), value)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 2})
        self.ok("PATCH", f"/trips/{trip}", {"title": "Other"})
        self.assertEqual(self.shown(trip), 2)

    def test_bad_values_are_refused_and_change_nothing(self):
        trip = self.limited(2)
        for value in [-1, 1.5, 2.0, "3", True, [], {}]:
            with self.subTest(value=value):
                self.refused(400, "PATCH", f"/trips/{trip}", {"title": "Other", "reserve_limit": value})
                self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 1,
                                                     "reserve_limit": value})
        self.assertEqual(self.shown(trip), 2)
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)

    def test_full_list_refuses_members_and_organisers(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.limited(1)
        self.join(trip, ann)
        self.assertEqual(self.join(trip, bob), {"status": "waiting", "position": 1})
        self.full(trip, cat)
        self.refused(409, "POST", f"/trips/{trip}/signup", {"member_id": cat})
        self.assertEqual(self.join(trip, bob), {"status": "waiting", "position": 1})

    def test_zero_means_no_waiting_list(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.limited(0)
        self.assertEqual(self.join(trip, ann), {"status": "going"})
        self.full(trip, bob)

    def test_lowering_keeps_those_waiting(self):
        ann, bob, cat, dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        trip = self.trip(places=1)
        for who in (ann, bob, cat):
            self.join(trip, who)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 0})
        self.assertEqual(self.standing(trip, cat), {"status": "waiting", "position": 2})
        self.full(trip, dan)

    def test_a_single_who_fits_passes_a_full_list_of_pairs(self):
        ann, bob, cat, dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        trip = self.limited(1, places=2)
        self.join(trip, ann)
        self.join(trip, bob, guest="Gus")
        self.full(trip, cat)  # the free place is held for the pair
        self.set_time("2027-04-05T12:00:00Z")  # their claim has lapsed
        self.office.tick()
        self.assertEqual(self.join(trip, dan), {"status": "going"})

    def test_late_free_place_with_nobody_waiting_is_given_at_once(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.limited(1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.at(LATE)
        self.leave(trip, ann)
        self.full(trip, cat)  # bob has first call
        self.leave(trip, bob)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 0})
        self.assertEqual(self.join(trip, cat), {"status": "going"})

    def test_copy_export_and_import(self):
        trip = self.limited(4)
        copy = self.ok("POST", f"/trips/{trip}/copy", {"starts_at": START})["id"]
        self.assertEqual(self.shown(copy), 4)
        export = self.ok("GET", "/export")
        self.assertEqual([t["reserve_limit"] for t in export["trips"]], [4, 4])

        del export["trips"][1]["reserve_limit"]  # as a file from before this change
        path = self.data / "old.json"
        path.write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.shown(trip), 4)
        self.assertIsNone(self.shown(copy))


if __name__ == "__main__":
    unittest.main()
