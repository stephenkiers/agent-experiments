"""The optional meeting point of a trip."""

import json
import unittest

from support import START, ClubTest


class MeetingPointTest(ClubTest):
    def point(self, trip):
        full = self.ok("GET", f"/trips/{trip}")["meeting_point"]
        listed = {t["id"]: t["meeting_point"] for t in self.ok("GET", "/trips")["trips"]}
        self.assertEqual(listed[trip], full)
        return full

    def body(self, **extra):
        return {"title": "Peak walk", "starts_at": START, "places": 5, **extra}

    def test_set_keep_change_and_clear(self):
        trip = self.ok("POST", "/trips", self.body(meeting_point=" Car park by the church "))["id"]
        self.assertEqual(self.point(trip), "Car park by the church")
        self.ok("PATCH", f"/trips/{trip}", {"places": 6})
        self.assertEqual(self.point(trip), "Car park by the church")
        self.ok("PATCH", f"/trips/{trip}", {"meeting_point": "x" * 200})
        self.assertEqual(self.point(trip), "x" * 200)
        self.ok("PATCH", f"/trips/{trip}", {"meeting_point": ""})
        self.assertEqual(self.point(trip), "")

    def test_none_given_and_visible_to_members(self):
        trip = self.trip()
        ann = self.member("Ann Lee")
        self.assertEqual(self.point(trip), "")
        self.ok("PATCH", f"/trips/{trip}", {"meeting_point": "Station"})
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=ann)["meeting_point"], "Station")

    def test_bad_values_are_refused_and_change_nothing(self):
        trip = self.trip()
        for value in [None, 5, True, ["a"], "x" * 201, "Car park\nby the church", "a\u2028b"]:
            with self.subTest(value=value):
                self.refused(400, "PATCH", f"/trips/{trip}", {"title": "Other", "meeting_point": value})
                self.refused(400, "POST", "/trips", self.body(meeting_point=value))
        self.assertEqual([t["title"] for t in self.ok("GET", "/trips")["trips"]], ["Peak walk"])

    def test_export_carries_it_and_an_old_export_still_loads(self):
        trip = self.ok("POST", "/trips", self.body(meeting_point="Station"))["id"]
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["meeting_point"], "Station")
        for number, expected in enumerate(["Station", ""]):
            if not expected:
                del data["trips"][0]["meeting_point"]
            source = self.data / f"export{number}.json"
            source.write_text(json.dumps(data))
            fresh = self.data / f"fresh{number}"
            fresh.mkdir()
            (fresh / "now.txt").write_text("2027-04-01T12:00:00Z")
            self.open(DATA_DIR=str(fresh), IMPORT_FILE=str(source))
            self.assertEqual(self.point(trip), expected)


if __name__ == "__main__":
    unittest.main()
