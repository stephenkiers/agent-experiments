"""A meeting point for each trip."""

import json
import unittest

from support import START, ClubTest


class MeetingPointTest(ClubTest):
    def test_set_change_and_clear(self):
        ann = self.member("Ann Lee")
        walk = self.ok("POST", "/trips", {"title": "Walk", "starts_at": START, "places": 3,
                                          "meeting_point": "Car park by the church"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=ann)["meeting_point"], "Car park by the church")
        self.assertEqual(self.ok("GET", "/trips", who=ann)["trips"][0]["meeting_point"], "Car park by the church")
        self.ok("PATCH", f"/trips/{walk}", {"title": "Other"})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "Car park by the church")
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": ""})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "")

    def test_none_set_reads_empty(self):
        self.assertEqual(self.ok("GET", f"/trips/{self.trip()}")["meeting_point"], "")

    def test_bad_values_are_refused_and_change_nothing(self):
        walk = self.ok("POST", "/trips", {"title": "Walk", "starts_at": START, "places": 3,
                                          "meeting_point": "Gate"})["id"]
        for value in [5, None, ["x"], "x" * 201]:
            with self.subTest(value=value):
                self.refused(400, "PATCH", f"/trips/{walk}", {"title": "New", "meeting_point": value})
                self.refused(400, "POST", "/trips", {"title": "W", "starts_at": START, "places": 1,
                                                     "meeting_point": value})
        trip = self.ok("GET", f"/trips/{walk}")
        self.assertEqual((trip["title"], trip["meeting_point"]), ("Walk", "Gate"))
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "x" * 200})

    def test_export_and_old_export(self):
        walk = self.ok("POST", "/trips", {"title": "Walk", "starts_at": START, "places": 3,
                                          "meeting_point": "Gate"})["id"]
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


if __name__ == "__main__":
    unittest.main()
