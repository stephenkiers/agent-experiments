"""How hard and how long a walk is."""

import json
import unittest

from support import NOW, START, ClubTest


class GradeDistanceTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")

    def trip_with(self, **extra):
        body = {"title": "Ridge", "starts_at": START, "places": 5, **extra}
        return self.ok("POST", "/trips", body)["id"]

    def view(self, trip, who=None):
        return self.ok("GET", f"/trips/{trip}", who=who or self.ann)

    def test_default_null_everywhere(self):
        walk = self.trip()
        for shown in (self.view(walk), self.ok("GET", "/trips", who=self.ann)["trips"][0]):
            self.assertEqual((shown["grade"], shown["distance_km"]), (None, None))
        self.join(walk, self.ann)
        mine = self.ok("GET", "/me/trips", who=self.ann)["trips"][0]
        self.assertEqual((mine["grade"], mine["distance_km"]), (None, None))

    def test_create_patch_clear(self):
        walk = self.trip_with(grade="hard", distance_km=14.5)
        self.assertEqual((self.view(walk)["grade"], self.view(walk)["distance_km"]), ("hard", 14.5))
        self.ok("PATCH", f"/trips/{walk}", {"grade": "easy"})
        self.assertEqual((self.view(walk)["grade"], self.view(walk)["distance_km"]), ("easy", 14.5))
        self.ok("PATCH", f"/trips/{walk}", {"distance_km": 12.0})
        self.assertEqual(self.view(walk)["distance_km"], 12)
        self.ok("PATCH", f"/trips/{walk}", {"grade": None, "distance_km": None})
        self.assertEqual((self.view(walk)["grade"], self.view(walk)["distance_km"]), (None, None))
        self.join(walk, self.ann)
        self.ok("PATCH", f"/trips/{walk}", {"grade": "moderate", "distance_km": 3})
        mine = self.ok("GET", "/me/trips", who=self.ann)["trips"][0]
        self.assertEqual((mine["grade"], mine["distance_km"]), ("moderate", 3))

    def test_bad_values_change_nothing(self):
        walk = self.trip_with(grade="hard", distance_km=10)
        for body in ({"grade": "steep"}, {"grade": 3}, {"grade": "Hard"}, {"distance_km": "12"}, {"distance_km": 0},
                     {"distance_km": -1}, {"distance_km": 100.1}, {"distance_km": 12.25}, {"distance_km": True},
                     {"distance_km": [1]}):
            self.refused(400, "PATCH", f"/trips/{walk}", {"title": "Changed", **body})
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 3, **body})
        shown = self.view(walk)
        self.assertEqual((shown["title"], shown["grade"], shown["distance_km"]), ("Ridge", "hard", 10))
        self.ok("PATCH", f"/trips/{walk}", {"distance_km": 100})
        self.ok("PATCH", f"/trips/{walk}", {"distance_km": 0.1})

    def test_no_mail_when_changed(self):
        walk = self.trip()
        self.join(walk, self.ann)
        before = len(self.mails())
        self.ok("PATCH", f"/trips/{walk}", {"grade": "hard", "distance_km": 5})
        self.assertEqual(len(self.mails()), before)

    def test_filter_by_grade(self):
        easy = self.trip_with(grade="easy")
        hard = self.trip_with(grade="hard", starts_at="2027-05-03T08:00:00Z")
        none = self.trip_with()
        later = self.trip_with(grade="hard", starts_at="2027-05-02T08:00:00Z")
        ids = lambda query: [t["id"] for t in self.ok("GET", "/trips" + query, who=self.ann)["trips"]]
        self.assertEqual(ids("?grade=hard"), [later, hard])
        self.assertEqual(ids("?grade=easy"), [easy])
        self.assertEqual(ids("?grade=moderate"), [])
        self.assertEqual(ids(""), [easy, none, later, hard])
        self.refused(400, "GET", "/trips?grade=steep", who=self.ann)
        self.set_time("2027-05-01T09:00:00Z")
        self.assertEqual(ids("?grade=easy"), [])
        self.assertEqual(ids("?grade=easy&past=1"), [easy])

    def test_reminder_line(self):
        cases = [({"grade": "hard", "distance_km": 14.5}, "Walk: hard, 14.5 km"),
                 ({"grade": "easy"}, "Walk: easy"),
                 ({"distance_km": 12}, "Walk: 12 km"),
                 ({}, None)]
        for number, (extra, line) in enumerate(cases):
            walk = self.trip_with(title=f"Walk {number}", **extra)
            self.join(walk, self.ann)
        self.at("2027-05-01T07:00:00Z")
        mails = {m["subject"]: m["body"] for m in self.mails("reminder")}
        self.assertEqual(len(mails), 4)
        for number, (extra, line) in enumerate(cases):
            body = [b for s, b in mails.items() if f"Walk {number}" in s][0]
            if line:
                self.assertIn("\n" + line + "\n", body)
            else:
                self.assertNotIn("Walk:", body)
                self.assertIn("1 May 2027 at 09:00.\n\nIf you can no longer", body)

    def test_copy_carries_them(self):
        walk = self.trip_with(grade="hard", distance_km=14.5, meeting_point="Car park")
        for extra in ({}, {"with": ["rooms"]}):
            copy = self.ok("POST", f"/trips/{walk}/copy", {"starts_at": "2027-06-01T08:00:00Z", **extra})["id"]
            shown = self.view(copy)
            self.assertEqual((shown["grade"], shown["distance_km"]), ("hard", 14.5))

    def test_export_and_old_import(self):
        walk = self.trip_with(grade="hard", distance_km=14.5)
        data = self.ok("GET", "/export")
        self.assertEqual((data["trips"][0]["grade"], data["trips"][0]["distance_km"]), ("hard", 14.5))
        for item in data["trips"]:
            del item["grade"], item["distance_km"]
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        shown = self.view(walk)
        self.assertEqual((shown["grade"], shown["distance_km"]), (None, None))


if __name__ == "__main__":
    unittest.main()
