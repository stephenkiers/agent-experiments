"""Ticket 17: a limit on the waiting list."""

import json
import unittest
from tempfile import TemporaryDirectory

from club.startup import open_club
from support import HOME, ClubTest


class ReserveLimitTest(ClubTest):
    def make(self, **extra):
        return self.ok("POST", "/trips", {"title": "Walk", "starts_at": "2027-05-01T08:00:00Z",
                                          "places": 1, **extra})["id"]

    def signup_status(self, walk, who):
        return self.call("POST", f"/trips/{walk}/signup", {}, who=who)[0]

    def test_default_null_in_both_views(self):
        walk = self.make()
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["reserve_limit"])
        self.assertIsNone(self.ok("GET", "/trips")["trips"][0]["reserve_limit"])

    def test_set_on_create_and_patch_and_cleared(self):
        walk = self.make(reserve_limit=2)
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["reserve_limit"], 2)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": 0})
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["reserve_limit"], 0)
        self.ok("PATCH", f"/trips/{walk}", {"title": "Other"})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["reserve_limit"], 0)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": None})
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["reserve_limit"])

    def test_bad_values_are_refused(self):
        walk = self.make(reserve_limit=1)
        for bad in (-1, 1.5, "2", True, [1], {}):
            with self.subTest(bad=bad):
                status, reply = self.call("POST", "/trips", {"title": "W", "starts_at": "2027-05-01T08:00:00Z",
                                                             "places": 1, "reserve_limit": bad})
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
                self.refused(400, "PATCH", f"/trips/{walk}", {"title": "Changed", "reserve_limit": bad})
        view = self.ok("GET", f"/trips/{walk}")
        self.assertEqual((view["title"], view["reserve_limit"]), ("Walk", 1))

    def test_full_waiting_list_refuses_a_new_waiter(self):
        a, b, c, d = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        walk = self.make(reserve_limit=2)
        self.join(walk, a)
        self.join(walk, b)
        self.join(walk, c)
        self.assertIn("full", self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=d))
        self.assertEqual(self.standing(walk, d)["status"], "none")
        self.leave(walk, c)
        self.join(walk, d)
        self.assertEqual(self.standing(walk, d), {"status": "waiting", "position": 2})

    def test_zero_means_no_waiting_list_but_places_still_work(self):
        a, b = self.members("Ann Lee", "Bob Ray")
        walk = self.make(reserve_limit=0)
        self.join(walk, a)
        self.assertEqual(self.signup_status(walk, b), 409)

    def test_lowering_keeps_people_already_waiting(self):
        a, b, c, d = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        walk = self.make()
        for who in (a, b, c):
            self.join(walk, who)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": 1})
        self.assertEqual(self.standing(walk, c)["position"], 2)
        self.assertEqual(self.signup_status(walk, d), 409)

    def test_a_guest_who_does_not_fit_counts_as_waiting(self):
        a, b = self.members("Ann Lee", "Bob Ray")
        walk = self.ok("POST", "/trips", {"title": "W", "starts_at": "2027-05-01T08:00:00Z", "places": 2,
                                          "reserve_limit": 0})["id"]
        self.join(walk, a)
        self.assertEqual(self.call("POST", f"/trips/{walk}/signup", {"guest_name": "G"}, who=b)[0], 409)

    def test_copy_keeps_it(self):
        walk = self.make(reserve_limit=3)
        new = self.ok("POST", f"/trips/{walk}/copy", {"starts_at": "2027-08-01T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{new}")["reserve_limit"], 3)

    def test_export_carries_it_and_an_old_export_loads(self):
        self.make(reserve_limit=4)
        export = self.ok("GET", "/export")
        trips = export["trips"]
        trips = list(trips.values()) if isinstance(trips, dict) else trips
        self.assertEqual(trips[0]["reserve_limit"], 4)
        for item in trips:
            del item["reserve_limit"]
        path = self.data / "old.json"
        path.write_text(json.dumps(export))
        with TemporaryDirectory() as folder:
            office, _ = open_club({"DATA_DIR": folder, "ORGANISER_EMAIL": "boss@example.org",
                                   "IMPORT_FILE": str(path), "AUTH": "header"}, HOME)
            self.assertIsNone(next(iter(office.record.trips.values())).reserve_limit)


if __name__ == "__main__":
    unittest.main()
