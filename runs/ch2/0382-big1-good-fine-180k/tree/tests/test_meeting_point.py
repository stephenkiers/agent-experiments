"""A trip's optional meeting point."""

import json
import unittest

from support import START, ClubTest


class MeetingPointTest(ClubTest):
    def create(self, **extra):
        return self.ok("POST", "/trips", {"title": "Walk", "starts_at": START, "places": 5, **extra})["id"]

    def test_default_is_empty_text(self):
        trip = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["meeting_point"], "")
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["meeting_point"], "")

    def test_set_on_create_and_read_back(self):
        trip = self.create(meeting_point="  Car park by the church ")
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["meeting_point"], "Car park by the church")
        (ann,) = self.members("Ann Lee")
        self.assertEqual(self.ok("GET", "/trips", who=ann)["trips"][0]["meeting_point"],
                         "Car park by the church")

    def test_change_keep_and_clear(self):
        trip = self.create(meeting_point="Church")
        self.ok("PATCH", f"/trips/{trip}", {"meeting_point": "Station"})
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["meeting_point"], "Station")
        self.ok("PATCH", f"/trips/{trip}", {"title": "New"})
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["meeting_point"], "Station")
        self.ok("PATCH", f"/trips/{trip}", {"meeting_point": ""})
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["meeting_point"], "")

    def test_refusals(self):
        trip = self.trip()
        for bad in (5, ["a"], True, None, "x" * 201, "two\nlines"):
            msg = self.refused(400, "PATCH", f"/trips/{trip}", {"meeting_point": bad})
            self.assertTrue(msg)
            self.refused(400, "POST", "/trips", {"title": "W", "starts_at": START, "places": 1,
                                                 "meeting_point": bad})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)
        self.ok("PATCH", f"/trips/{trip}", {"meeting_point": "x" * 200})

    def test_refused_change_changes_nothing(self):
        trip = self.trip()
        self.refused(400, "PATCH", f"/trips/{trip}", {"title": "Other", "meeting_point": "x" * 201})
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["title"], "Peak walk")

    def test_export_carries_it_and_old_export_loads(self):
        trip = self.create(meeting_point="Church")
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["meeting_point"], "Church")
        for t in data["trips"]:
            del t["meeting_point"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["meeting_point"], "")


if __name__ == "__main__":
    unittest.main()
