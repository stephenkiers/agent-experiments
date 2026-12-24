"""Change 2: a meeting point for each trip."""

import json

from support import START, ClubTest


class MeetingPointTest(ClubTest):
    def test_default_is_empty(self):
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "")
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["meeting_point"], "")

    def test_set_on_create_and_change_and_clear(self):
        walk = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 3,
                                          "meeting_point": "Car park by the church"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "Car park by the church")
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Station"})
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["meeting_point"], "Station")
        self.ok("PATCH", f"/trips/{walk}", {"title": "U"})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "Station")
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": ""})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "")

    def test_bad_values_are_refused_and_change_nothing(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Gate"})
        for bad in [5, None, ["x"], "x" * 201, "two\nlines"]:
            with self.subTest(bad=bad):
                self.refused(400, "PATCH", f"/trips/{walk}", {"meeting_point": bad, "title": "Changed"})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["title"], "Peak walk")
        self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 3, "meeting_point": 4})
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "x" * 200})

    def test_export_carries_it_and_old_exports_load(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Gate"})
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["meeting_point"], "Gate")
        del data["trips"][0]["meeting_point"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "")
