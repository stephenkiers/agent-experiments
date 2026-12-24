"""A trip's optional meeting point."""

import json

from support import START, ClubTest


class MeetingPointTest(ClubTest):
    def point(self, trip, who=1):
        return self.ok("GET", f"/trips/{trip}", who=who)["meeting_point"]

    def test_default_is_empty_everywhere(self):
        walk = self.trip()
        ann = self.member("Ann Lee")
        self.assertEqual(self.point(walk), "")
        self.assertEqual(self.point(walk, ann), "")
        for trip in self.ok("GET", "/trips")["trips"]:
            self.assertEqual(trip["meeting_point"], "")

    def test_set_on_create_change_and_clear(self):
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 3,
                                          "meeting_point": "  Car park by the church "})["id"]
        self.assertEqual(self.point(made), "Car park by the church")
        self.assertEqual([t["meeting_point"] for t in self.ok("GET", "/trips")["trips"]], ["Car park by the church"])
        self.ok("PATCH", f"/trips/{made}", {"title": "U"})
        self.assertEqual(self.point(made), "Car park by the church")
        self.ok("PATCH", f"/trips/{made}", {"meeting_point": "Station"})
        self.assertEqual(self.point(made), "Station")
        self.ok("PATCH", f"/trips/{made}", {"meeting_point": ""})
        self.assertEqual(self.point(made), "")

    def test_limit_of_200(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "x" * 200})
        self.refused(400, "PATCH", f"/trips/{walk}", {"meeting_point": "x" * 201})
        self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 3,
                                             "meeting_point": "x" * 201})
        self.assertEqual(self.point(walk), "x" * 200)

    def test_bad_values_refused(self):
        walk = self.trip()
        for value in (5, True, None, ["a"], {"a": 1}, "two\nlines"):
            with self.subTest(value=value):
                self.refused(400, "PATCH", f"/trips/{walk}", {"meeting_point": value})
                self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 3,
                                                     "meeting_point": value})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)

    def test_export_carries_it_and_old_export_still_loads(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Lay-by"})
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["meeting_point"], "Lay-by")
        for trip in data["trips"]:
            del trip["meeting_point"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.point(walk), "")
