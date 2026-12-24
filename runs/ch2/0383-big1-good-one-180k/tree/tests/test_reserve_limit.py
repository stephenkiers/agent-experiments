"""A limit on the waiting list."""

import json

from support import ClubTest


class ReserveLimitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")

    def new(self, **extra):
        return self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-05-01T08:00:00Z", "places": 1,
                                          **extra})["id"]

    def limit(self, trip):
        return self.ok("GET", f"/trips/{trip}")["reserve_limit"]

    def test_default_and_shown_in_both_views(self):
        trip = self.new()
        self.assertIsNone(self.limit(trip))
        self.assertIsNone(self.ok("GET", "/trips")["trips"][0]["reserve_limit"])

    def test_waiting_list_stops_at_the_limit(self):
        trip = self.new(reserve_limit=1)
        self.join(trip, self.ann)
        self.join(trip, self.bob)
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=self.cat)
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=self.cat)["me"]["status"], "none")
        self.leave(trip, self.bob)
        self.join(trip, self.cat)

    def test_zero_means_no_waiting_list(self):
        trip = self.new(reserve_limit=0)
        self.join(trip, self.ann)
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=self.bob)

    def test_places_that_are_free_are_not_refused(self):
        trip = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-05-01T08:00:00Z", "places": 2,
                                          "reserve_limit": 0})["id"]
        self.join(trip, self.ann)
        self.join(trip, self.bob)

    def test_lowering_keeps_those_waiting_and_null_removes_the_limit(self):
        trip = self.new()
        self.join(trip, self.ann)
        self.join(trip, self.bob)
        self.join(trip, self.cat)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": 1})
        self.assertEqual(len(self.ok("GET", f"/trips/{trip}")["waiting"]), 2)
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=self.dan)
        self.ok("PATCH", f"/trips/{trip}", {"title": "Other"})
        self.assertEqual(self.limit(trip), 1)
        self.ok("PATCH", f"/trips/{trip}", {"reserve_limit": None})
        self.join(trip, self.dan)

    def test_bad_values(self):
        trip = self.new()
        for bad in [-1, 1.5, "2", True, [1]]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-05-01T08:00:00Z",
                                                     "places": 1, "reserve_limit": bad})
                self.refused(400, "PATCH", f"/trips/{trip}", {"reserve_limit": bad})

    def test_copy_and_export(self):
        trip = self.new(reserve_limit=3)
        copy = self.ok("POST", f"/trips/{trip}/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertEqual(self.limit(copy), 3)
        data = self.ok("GET", "/export")
        self.assertIn('"reserve_limit": 3', json.dumps(data))
        for item in data["trips"].values() if isinstance(data["trips"], dict) else data["trips"]:
            item.pop("reserve_limit")
        data.pop("exported_at")
        self.data = self.data / "fresh"
        self.data.mkdir()
        source = self.data.parent / "old.json"
        source.write_text(json.dumps(data))
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.limit(trip))
