"""Change 2: a meeting point for each trip."""

import json

from support import ClubTest


class MeetingPointTest(ClubTest):
    def test_none_by_default(self):
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "")
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["meeting_point"], "")

    def test_set_on_creation_and_shown_to_members(self):
        ann = self.member("Ann Lee")
        walk = self.ok("POST", "/trips", {"title": "Walk", "starts_at": "2027-05-01T08:00:00Z", "places": 3,
                                          "meeting_point": "Car park by the church"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=ann)["meeting_point"], "Car park by the church")
        self.assertEqual(self.ok("GET", "/trips", who=ann)["trips"][0]["meeting_point"], "Car park by the church")

    def test_change_and_clear(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Station"})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "Station")
        self.ok("PATCH", f"/trips/{walk}", {"title": "Other"})          # not mentioned: kept
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "Station")
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": ""})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "")

    def test_two_hundred_characters_are_fine_more_are_not(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "x" * 200})
        for bad in ["x" * 201, 5, True, ["a"], None, "two\nlines"]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "PATCH", f"/trips/{walk}", {"meeting_point": bad}))
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "x" * 200)

    def test_a_bad_meeting_point_on_creation_creates_nothing(self):
        self.refused(400, "POST", "/trips", {"title": "Walk", "starts_at": "2027-05-01T08:00:00Z",
                                             "places": 3, "meeting_point": "x" * 201})
        self.assertEqual(self.ok("GET", "/trips")["trips"], [])

    def test_a_refused_change_changes_nothing_else(self):
        walk = self.trip()
        self.refused(400, "PATCH", f"/trips/{walk}", {"title": "New", "meeting_point": 4})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["title"], "Peak walk")

    def test_export_carries_it_and_old_exports_load(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Station"})
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["meeting_point"], "Station")
        del data["trips"][0]["meeting_point"]
        data.pop("exported_at")
        (self.data / "old.json").write_text(json.dumps(data))
        (self.data / "fresh").mkdir()
        self.data = self.data / "fresh"
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(self.data.parent / "old.json"))
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["meeting_point"], "")
