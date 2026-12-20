"""Where a trip meets."""

import json
import unittest

from support import START, ClubTest

PLACE = "Car park by the church"


class MeetingPointTest(ClubTest):
    def create(self, **extra):
        body = {"title": "Peak walk", "starts_at": START, "places": 5, **extra}
        return self.ok("POST", "/trips", body)["id"]

    def shown(self, trip, who=1):
        one = self.ok("GET", f"/trips/{trip}", who=who)["meeting_point"]
        listed = [t for t in self.ok("GET", "/trips", who=who)["trips"] if t["id"] == trip]
        self.assertEqual(listed[0]["meeting_point"], one)
        return one

    def test_set_change_keep_and_clear(self):
        ann = self.member("Ann Lee")
        trip = self.create(meeting_point=f"  {PLACE}  ")
        self.assertEqual(self.shown(trip, who=ann), PLACE)
        self.ok("PATCH", f"/trips/{trip}", {"title": "Dale walk"})
        self.assertEqual(self.shown(trip), PLACE)
        self.ok("PATCH", f"/trips/{trip}", {"meeting_point": "Station"})
        self.assertEqual(self.shown(trip), "Station")
        self.ok("PATCH", f"/trips/{trip}", {"meeting_point": ""})
        self.assertEqual(self.shown(trip), "")

    def test_none_given_is_empty(self):
        self.assertEqual(self.shown(self.create()), "")

    def test_two_hundred_characters_are_allowed(self):
        self.assertEqual(self.shown(self.create(meeting_point="x" * 200)), "x" * 200)

    def test_bad_values_are_refused_and_change_nothing(self):
        trip = self.create(meeting_point=PLACE)
        for bad in [None, 5, True, ["a"], {}, "x" * 201, "one\ntwo", "one\rtwo"]:
            with self.subTest(bad=bad):
                body = {"title": "Other", "starts_at": START, "places": 5, "meeting_point": bad}
                self.assertTrue(self.refused(400, "POST", "/trips", body))
                self.assertTrue(self.refused(400, "PATCH", f"/trips/{trip}", body))
        trips = self.ok("GET", "/trips")["trips"]
        self.assertEqual([(t["title"], t["meeting_point"]) for t in trips], [("Peak walk", PLACE)])

    def test_export_restart_and_import(self):
        trip = self.create(meeting_point=PLACE)
        self.open()
        self.assertEqual(self.shown(trip), PLACE)
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["meeting_point"], PLACE)
        self.import_and_check(data, trip, PLACE)
        del data["trips"][0]["meeting_point"]  # as exported before meeting points existed
        self.import_and_check(data, trip, "")

    def import_and_check(self, data, trip, expected):
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.shown(trip), expected)


if __name__ == "__main__":
    unittest.main()
