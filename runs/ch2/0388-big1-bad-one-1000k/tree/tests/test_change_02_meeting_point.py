"""Change 2: a meeting point for each trip."""

import json

from support import START, ClubTest


class MeetingPointTest(ClubTest):
    def test_none_by_default_and_set_on_create(self):
        plain = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{plain}")["meeting_point"], "")
        made = self.ok("POST", "/trips", {"title": "Hill", "starts_at": START, "places": 4,
                                          "meeting_point": "  Car park by the church "})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{made}")["meeting_point"], "Car park by the church")
        listed = {t["id"]: t["meeting_point"] for t in self.ok("GET", "/trips")["trips"]}
        self.assertEqual(listed, {plain: "", made: "Car park by the church"})

    def test_patch_sets_changes_and_clears(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Station"})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "Station")
        self.ok("PATCH", f"/trips/{walk}", {"title": "Other"})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "Station")
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": ""})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "")

    def test_bad_values_are_refused_and_change_nothing(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Station"})
        for bad in [5, None, ["x"], "x" * 201, "two\nlines"]:
            with self.subTest(bad=bad):
                self.refused(400, "PATCH", f"/trips/{walk}", {"meeting_point": bad, "title": "Changed"})
                self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 1,
                                                     "meeting_point": bad})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "Station")
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["title"], "Peak walk")
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "x" * 200})

    def test_export_carries_it_and_old_exports_load(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Station"})
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["meeting_point"], "Station")
        for trip in data["trips"]:
            del trip["meeting_point"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "")
