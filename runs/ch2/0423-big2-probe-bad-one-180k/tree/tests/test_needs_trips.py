"""Walks for people who have done a few."""

import json
import unittest

from support import NOW, ClubTest

LATER = "2027-05-01T09:00:00Z"


class NeedsTripsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.old = [self.make(f"2027-04-1{n}T08:00:00Z", f"Old {n}", grade=g)
                    for n, g in ((0, "easy"), (2, "hard"), (4, None))]
        for walk in self.old:
            self.join(walk, self.ann)
        self.set_time(LATER)
        self.big = self.make("2027-06-01T08:00:00Z", "Ridge", needs_trips=3)

    def make(self, start, title, **extra):
        return self.ok("POST", "/trips", {"title": title, "starts_at": start, "places": 5, **extra})["id"]

    def test_details_and_validation(self):
        v = self.ok("GET", f"/trips/{self.big}")
        self.assertEqual((v["needs_trips"], v["needs_trips_grade"]), (3, None))
        plain = self.make("2027-06-02T08:00:00Z", "Plain")
        v = self.ok("GET", f"/trips/{plain}")
        self.assertEqual((v["needs_trips"], v["needs_trips_grade"], v["walks_missing"]), (0, None, 0))
        for bad in [{"needs_trips": -1}, {"needs_trips": "2"}, {"needs_trips": 1.5}, {"needs_trips": True},
                    {"needs_trips_grade": "extreme"}, {"needs_trips_grade": 3}]:
            self.refused(400, "POST", "/trips", {"title": "x", "starts_at": "2027-06-01T08:00:00Z", "places": 1, **bad})
            self.refused(400, "PATCH", f"/trips/{plain}", bad)
        self.ok("PATCH", f"/trips/{plain}", {"needs_trips": 2, "needs_trips_grade": "hard"})
        v = self.ok("GET", f"/trips/{plain}")
        self.assertEqual((v["needs_trips"], v["needs_trips_grade"]), (2, "hard"))

    def test_refused_when_too_few(self):
        got, reply = self.call("POST", f"/trips/{self.big}/signup", {}, who=self.bob)
        self.assertEqual(got, 409)
        self.assertIn("3", reply["message"])
        self.assertIn("0", reply["message"])
        self.assertEqual(self.standing(self.big, self.bob)["status"], "none")
        self.assertEqual(self.join(self.big, self.ann)["status"], "going")

    def test_waiting_would_be_refused_too(self):
        self.ok("PATCH", f"/trips/{self.big}", {"places": 1})
        self.join(self.big, self.ann)
        self.refused(409, "POST", f"/trips/{self.big}/signup", {}, who=self.bob)

    def test_grade_floor(self):
        self.ok("PATCH", f"/trips/{self.big}", {"needs_trips_grade": "moderate"})
        self.assertEqual(self.ok("GET", f"/trips/{self.big}", who=self.ann)["walks_missing"], 2)  # only the hard one
        self.ok("PATCH", f"/trips/{self.big}", {"needs_trips_grade": "easy", "needs_trips": 2})
        self.assertEqual(self.ok("GET", f"/trips/{self.big}", who=self.ann)["walks_missing"], 0)
        self.ok("PATCH", f"/trips/{self.big}", {"needs_trips_grade": "hard", "needs_trips": 2})
        self.assertEqual(self.ok("GET", f"/trips/{self.big}", who=self.ann)["walks_missing"], 1)
        self.ok("PATCH", f"/trips/{self.big}", {"needs_trips_grade": None})
        self.assertEqual(self.ok("GET", f"/trips/{self.big}", who=self.ann)["walks_missing"], 0)

    def test_organisers_and_guests_and_existing_bookings(self):
        self.ok("POST", f"/trips/{self.big}/signup", {"member_id": self.bob})
        self.assertEqual(self.standing(self.big, self.bob)["status"], "going")
        self.ok("POST", f"/trips/{self.big}/signup", {})  # the organiser for themselves
        self.assertEqual(self.standing(self.big, 1)["status"], "going")
        carol = self.member("Carol Fox")
        self.ok("PATCH", f"/trips/{self.big}", {"needs_trips": 1})
        self.join(self.big, self.ann, guest="Gus")  # a guest needs no walks
        self.ok("PATCH", f"/trips/{self.big}", {"needs_trips": 9})
        self.join(self.big, self.bob, guest="Bea")  # already booked: raising puts nobody off
        self.assertEqual(self.standing(self.big, self.bob)["status"], "going")
        self.refused(409, "POST", f"/trips/{self.big}/signup", {}, who=carol)

    def test_walks_missing_is_plain_for_organisers(self):
        self.assertEqual(self.ok("GET", f"/trips/{self.big}")["walks_missing"], 3)
        self.assertEqual(self.ok("GET", f"/trips/{self.big}", who=self.ann)["walks_missing"], 0)
        self.assertEqual(self.ok("GET", f"/trips/{self.big}", who=self.bob)["walks_missing"], 3)

    def test_for_me(self):
        ids = lambda who, q="": [t["id"] for t in self.ok("GET", "/trips?for_me=1" + q, who=who)["trips"]]
        self.assertNotIn(self.big, ids(self.bob))
        self.assertIn(self.big, ids(self.ann))
        self.assertIn(self.big, [t["id"] for t in self.ok("GET", "/trips", who=self.bob)["trips"]])
        self.assertEqual(ids(self.bob, "&grade=easy"), [])
        self.assertEqual(ids(self.bob, "&past=1"), self.old)
        self.ok("POST", f"/trips/{self.big}/signup", {"member_id": self.bob})
        self.assertIn(self.big, ids(self.bob))  # booked, so still listed

    def test_register_counts_at_once(self):
        self.assertEqual(self.ok("GET", f"/trips/{self.big}", who=self.ann)["walks_missing"], 0)
        self.ok("PUT", f"/trips/{self.old[2]}/register", {"absent": [self.ann]})
        self.assertEqual(self.ok("GET", f"/trips/{self.big}", who=self.ann)["walks_missing"], 1)
        self.assertEqual(self.ok("GET", "/me/history", who=self.ann)["count"], 2)

    def test_copy_and_export(self):
        copy = self.ok("POST", f"/trips/{self.big}/copy", {"starts_at": "2027-07-01T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}")["needs_trips"], 3)
        data = self.ok("GET", "/export")
        for trip in data["trips"]:
            self.assertIn("needs_trips", trip)
            self.assertIn("needs_trips_grade", trip)
            trip.pop("needs_trips")
            trip.pop("needs_trips_grade")
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.ok("GET", f"/trips/{self.big}")["needs_trips"], 0)


if __name__ == "__main__":
    unittest.main()
