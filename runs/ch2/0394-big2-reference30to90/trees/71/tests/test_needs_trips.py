"""`needs_trips` and `needs_trips_grade`: walks for people who have done a few."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest

LATER = "2027-06-01T08:00:00Z"
OLD = "2027-04-10T08:00:00Z"


class NeedsTripsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.boss2 = self.member("Ann Lee"), self.member("Bob Ray"), self.member("Cy Org", True)

    def done(self, member, grade=None, starts_at=OLD):
        trip = self.trip(starts_at=starts_at)
        if grade:
            self.ok("PATCH", f"/trips/{trip}", {"grade": grade})
        self.join(trip, member)
        return trip

    def finish(self):
        self.set_time("2027-05-01T12:00:00Z")

    def ridge(self, **extra):
        return self.ok("POST", "/trips", {"title": "Ridge", "starts_at": LATER, "places": 5, **extra})["id"]

    def test_defaults_and_validation(self):
        t = self.trip()
        got = self.ok("GET", f"/trips/{t}")
        self.assertEqual((got["needs_trips"], got["needs_trips_grade"], got["walks_missing"]), (0, None, 0))
        for bad in (-1, 1.5, "2", True, None):
            self.refused(400, "POST", "/trips", {"title": "x", "starts_at": LATER, "places": 2, "needs_trips": bad})
            self.refused(400, "PATCH", f"/trips/{t}", {"needs_trips": bad})
        for bad in ("steep", 3, ""):
            self.refused(400, "PATCH", f"/trips/{t}", {"needs_trips_grade": bad})
        self.ok("PATCH", f"/trips/{t}", {"needs_trips": 2, "needs_trips_grade": "moderate"})
        self.ok("PATCH", f"/trips/{t}", {"grade": "easy"})
        got = self.ok("GET", "/trips", who=self.ann)["trips"][0]
        self.assertEqual((got["needs_trips"], got["needs_trips_grade"]), (2, "moderate"))
        self.ok("PATCH", f"/trips/{t}", {"needs_trips_grade": None})
        self.assertIsNone(self.ok("GET", f"/trips/{t}")["needs_trips_grade"])

    def test_refused_below_the_number_whether_place_or_waiting(self):
        self.done(self.ann)
        full = self.ridge(needs_trips=2)
        self.finish()
        message = self.refused(409, "POST", f"/trips/{full}/signup", {}, who=self.ann)
        self.assertIn("2", message)
        self.assertIn("1", message)
        small = self.ridge(needs_trips=2)
        self.ok("PATCH", f"/trips/{small}", {"places": 1})
        self.join(small, self.boss2)
        self.refused(409, "POST", f"/trips/{small}/signup", {}, who=self.bob)

    def test_enough_walks_and_absent_do_not_count(self):
        first = self.done(self.ann)
        self.done(self.ann, starts_at="2027-04-11T08:00:00Z")
        trip = self.ridge(needs_trips=2)
        self.finish()
        self.ok("PUT", f"/trips/{first}/register", {"absent": [self.ann]})
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=self.ann)["walks_missing"], 1)
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=self.ann)
        self.ok("PUT", f"/trips/{first}/register", {"present": [self.ann]})
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=self.ann)["walks_missing"], 0)
        self.assertEqual(self.join(trip, self.ann)["status"], "going")

    def test_grade_or_harder(self):
        self.done(self.ann, "easy")
        self.done(self.ann, "moderate", "2027-04-11T08:00:00Z")
        self.done(self.ann, None, "2027-04-12T08:00:00Z")
        self.done(self.bob, "hard")
        self.done(self.bob, "hard", "2027-04-11T08:00:00Z")
        trip = self.ridge(needs_trips=2, needs_trips_grade="moderate")
        self.finish()
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=self.ann)["walks_missing"], 1)
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=self.bob)["walks_missing"], 0)
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=self.ann)
        self.join(trip, self.bob)

    def test_organisers_and_guests(self):
        trip = self.ridge(needs_trips=3)
        self.finish()
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=self.boss2)["walks_missing"], 3)
        self.assertEqual(self.join(trip, self.boss2)["status"], "going")
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": self.ann})
        self.assertEqual(self.standing(trip, self.ann)["status"], "going")
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=self.bob)
        self.assertEqual(self.join(trip, self.ann, guest="Gus")["status"], "going")  # guest to a booking

    def test_raising_the_number_puts_nobody_off(self):
        trip = self.ridge()
        self.join(trip, self.ann)
        self.ok("PATCH", f"/trips/{trip}", {"needs_trips": 5})
        self.assertEqual(self.standing(trip, self.ann)["status"], "going")
        self.assertEqual(self.join(trip, self.ann, guest="Gus")["status"], "going")
        small = self.ridge()
        self.ok("PATCH", f"/trips/{small}", {"places": 1})
        self.join(small, self.boss2)
        self.join(small, self.bob)
        self.ok("PATCH", f"/trips/{small}", {"needs_trips": 5})
        self.leave(small, self.boss2)
        self.assertEqual(self.standing(small, self.bob)["status"], "going")

    def test_for_me_filter(self):
        self.done(self.ann)
        open_trip = self.ridge()
        hard = self.ridge(needs_trips=3, grade="hard")
        booked = self.ridge()
        self.join(booked, self.bob)
        self.ok("PATCH", f"/trips/{booked}", {"needs_trips": 4})
        self.finish()
        ids = lambda who, q="": [t["id"] for t in self.ok("GET", "/trips?for_me=1" + q, who=who)["trips"]]
        self.assertEqual(ids(self.bob), [open_trip, booked])
        self.assertEqual(ids(self.ann), [open_trip])
        self.assertEqual(len(self.ok("GET", "/trips", who=self.ann)["trips"]), 3)
        self.assertEqual(ids(self.ann, "&grade=hard"), [])
        self.assertEqual(ids(self.boss2, "&grade=hard"), [])
        self.assertEqual(ids(self.ann, "&past=1"), [1, open_trip])
        self.assertEqual(ids(self.boss2, "&grade=hard"), [])  # organisers: the plain difference

    def test_transfer_is_a_sign_up(self):
        a = self.ridge()
        b = self.ridge(needs_trips=2)
        self.join(a, self.ann)
        self.refused(409, "POST", f"/trips/{a}/transfer", {"to": b}, who=self.ann)

    def test_export_and_older_export(self):
        trip = self.ridge(needs_trips=2, needs_trips_grade="hard")
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        self.assertEqual(data["trips"][str(trip)]["needs_trips"] if isinstance(data["trips"], dict)
                         else [t for t in data["trips"] if t["id"] == trip][0]["needs_trips"], 2)
        for item in (data["trips"].values() if isinstance(data["trips"], dict) else data["trips"]):
            del item["needs_trips"], item["needs_trips_grade"]
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        got = self.ok("GET", f"/trips/{trip}")
        self.assertEqual((got["needs_trips"], got["needs_trips_grade"]), (0, None))


if __name__ == "__main__":
    unittest.main()
