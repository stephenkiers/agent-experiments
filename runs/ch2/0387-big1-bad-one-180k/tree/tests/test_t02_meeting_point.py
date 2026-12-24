"""A meeting point on each trip."""

import json
import unittest
from tempfile import TemporaryDirectory

from club.startup import open_club
from support import HOME, START, ClubTest


class MeetingPointTest(ClubTest):
    def test_default_is_empty_and_it_can_be_set_changed_and_cleared(self):
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "")
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "  Car park by the church "})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "Car park by the church")
        listed = self.ok("GET", "/trips")["trips"][0]
        self.assertEqual(listed["meeting_point"], "Car park by the church")
        self.ok("PATCH", f"/trips/{walk}", {"title": "Other"})          # untouched by other changes
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "Car park by the church")
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": ""})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "")

    def test_it_can_be_given_when_the_trip_is_made_and_members_see_it(self):
        ann = self.member("Ann Lee")
        walk = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 3,
                                          "meeting_point": "Station"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=ann)["meeting_point"], "Station")
        self.assertEqual(self.ok("GET", "/trips", who=ann)["trips"][0]["meeting_point"], "Station")

    def test_bad_values_are_refused_and_change_nothing(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Gate"})
        for bad in [5, None, ["x"], "x" * 201, "two\nlines"]:
            with self.subTest(bad=bad):
                self.refused(400, "PATCH", f"/trips/{walk}", {"meeting_point": bad, "title": "Changed"})
                self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 3,
                                                     "meeting_point": bad})
        trip = self.ok("GET", f"/trips/{walk}")
        self.assertEqual((trip["meeting_point"], trip["title"]), ("Gate", "Peak walk"))
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "x" * 200})

    def test_export_carries_it_and_an_old_export_loads(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Gate"})
        export = self.ok("GET", "/export")
        self.assertEqual(export["trips"][0]["meeting_point"], "Gate")
        del export["trips"][0]["meeting_point"]
        path = self.data / "old.json"
        path.write_text(json.dumps(export))
        with TemporaryDirectory() as folder:
            office, _ = open_club({"DATA_DIR": folder, "IMPORT_FILE": str(path)}, HOME)
            self.assertEqual(office.record.trips[walk].meeting_point, "")


if __name__ == "__main__":
    unittest.main()
