"""A limit on the waiting list."""

import json
import unittest

from support import LATE, START, ClubTest


class ReserveLimitTest(ClubTest):
    def create(self, places=1, **extra):
        body = {"title": "Peak walk", "starts_at": START, "places": places, **extra}
        return self.ok("POST", "/trips", body)["id"]

    def shown(self, trip):
        one = self.ok("GET", f"/trips/{trip}")["reserve_limit"]
        listed = [t for t in self.ok("GET", "/trips")["trips"] if t["id"] == trip]
        self.assertEqual(listed[0]["reserve_limit"], one)
        return one

    def full(self, trip, member, guest=None):
        body = {"guest_name": guest} if guest else {}
        self.assertTrue(self.refused(409, "POST", f"/trips/{trip}/signup", body, who=member))
        self.assertEqual(self.standing(trip, member), {"status": "none"})

    def test_set_change_keep_and_clear(self):
        self.assertIsNone(self.shown(self.create()))
        trip = self.create(reserve_limit=3)
        self.assertEqual(self.shown(trip), 3)
        self.ok("PATCH", f"/trips/{trip}", {"title": "Dale walk"})
        self.assertEqual(self.shown(trip), 3)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 0})
        self.assertEqual(self.shown(trip), 0)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": None})
        self.assertIsNone(self.shown(trip))

    def test_bad_values_are_refused_and_change_nothing(self):
        trip = self.create(reserve_limit=2)
        for bad in [-1, 1.5, 2.0, True, "3", [], {}]:
            with self.subTest(bad=bad):
                body = {"title": "Other", "starts_at": START, "places": 5, "reserve_limit": bad}
                self.assertTrue(self.refused(400, "POST", "/trips", body))
                self.assertTrue(self.refused(400, "PATCH", f"/trips/{trip}", body))
        trips = self.ok("GET", "/trips")["trips"]
        self.assertEqual([(t["title"], t["reserve_limit"]) for t in trips], [("Peak walk", 2)])

    def test_full_list_refuses_and_lowering_keeps_those_waiting(self):
        ann, bob, cat, dan = self.members("Ann A", "Bob B", "Cat C", "Dan D")
        trip = self.create(reserve_limit=2)
        for member in (ann, bob, cat):
            self.join(trip, member)
        self.full(trip, dan)
        self.assertEqual(self.join(trip, cat), {"status": "waiting", "position": 2})  # repeat
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 0})
        self.assertEqual(self.standing(trip, cat), {"status": "waiting", "position": 2})
        self.full(trip, dan)

    def test_no_waiting_list(self):
        ann, bob = self.members("Ann A", "Bob B")
        trip = self.create(reserve_limit=0)
        self.full(trip, ann, guest="Gus")  # a pair does not fit one place
        self.assertEqual(self.join(trip, ann), {"status": "going"})
        self.full(trip, bob)

    def test_single_may_still_take_a_place_the_waiting_pair_cannot(self):
        ann, bob, cat, dan = self.members("Ann A", "Bob B", "Cat C", "Dan D")
        trip = self.create(places=2, reserve_limit=1)
        self.join(trip, ann, guest="Gus")
        self.join(trip, bob, guest="Gil")
        self.ok("PATCH", f"/trips/{trip}", {"places": 3})  # one place held for Bob's pair
        self.full(trip, cat)
        self.ok("POST", f"/trips/{trip}/dropout", {}, who=ann)  # Bob's pair moves up
        self.assertEqual(self.join(trip, cat), {"status": "going"})
        self.assertEqual(self.join(trip, dan), {"status": "waiting", "position": 1})

    def test_place_is_taken_when_everyone_asked_has_left(self):
        ann, bob, cat = self.members("Ann A", "Bob B", "Cat C")
        trip = self.create(reserve_limit=1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.at(LATE)
        self.leave(trip, ann)  # Bob is asked, then leaves too
        self.leave(trip, bob)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 0})
        self.assertEqual(self.join(trip, cat), {"status": "going"})

    def test_copy_export_and_import(self):
        trip = self.create(reserve_limit=4)
        copy = self.ok("POST", f"/trips/{trip}/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertEqual(self.shown(copy), 4)
        self.open()
        self.assertEqual(self.shown(trip), 4)
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["reserve_limit"], 4)
        self.import_and_check(data, trip, 4)
        for saved in data["trips"]:
            del saved["reserve_limit"]  # as exported before the limit existed
        self.import_and_check(data, trip, None)

    def import_and_check(self, data, trip, expected):
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.shown(trip), expected)


if __name__ == "__main__":
    unittest.main()
