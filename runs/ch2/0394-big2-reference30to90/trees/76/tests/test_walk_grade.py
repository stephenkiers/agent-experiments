"""The optional grade and distance of a trip."""

import json
import unittest

from support import START, ClubTest
from test_mail import REMINDER

NEXT = "2027-06-05T08:00:00Z"


class WalkTest(ClubTest):
    def body(self, **extra):
        return {"title": "Peak walk", "starts_at": START, "places": 5, **extra}

    def walk(self, trip, who=1):
        view = self.ok("GET", f"/trips/{trip}", who=who)
        return view["grade"], view["distance_km"]

    def test_none_by_default_everywhere(self):
        trip = self.trip()
        self.assertEqual(self.walk(trip), (None, None))
        listed = self.ok("GET", "/trips")["trips"][0]
        self.assertEqual((listed["grade"], listed["distance_km"]), (None, None))
        ann = self.member("Ann Lee")
        self.join(trip, ann)
        mine = self.ok("GET", "/me/trips", who=ann)["trips"][0]
        self.assertEqual((mine["grade"], mine["distance_km"]), (None, None))

    def test_set_keep_change_clear(self):
        trip = self.ok("POST", "/trips", self.body(grade="hard", distance_km=14.5))["id"]
        self.assertEqual(self.walk(trip), ("hard", 14.5))
        self.ok("PATCH", f"/trips/{trip}", {"places": 6})
        self.assertEqual(self.walk(trip), ("hard", 14.5))
        self.ok("PATCH", f"/trips/{trip}", {"grade": "easy", "distance_km": 12})
        self.assertEqual(self.walk(trip), ("easy", 12))
        self.ok("PATCH", f"/trips/{trip}", {"grade": None})
        self.assertEqual(self.walk(trip), (None, 12))
        self.ok("PATCH", f"/trips/{trip}", {"distance_km": None})
        self.assertEqual(self.walk(trip), (None, None))
        ann = self.member("Ann Lee")
        self.ok("PATCH", f"/trips/{trip}", {"grade": "moderate", "distance_km": 0.1})
        self.join(trip, ann)
        mine = self.ok("GET", "/me/trips", who=ann)["trips"][0]
        self.assertEqual((mine["grade"], mine["distance_km"]), ("moderate", 0.1))
        self.assertEqual(self.walk(trip, who=ann), ("moderate", 0.1))

    def test_bad_values_are_refused_and_change_nothing(self):
        trip = self.ok("POST", "/trips", self.body(grade="easy", distance_km=5))["id"]
        for key, values in [("grade", ["Hard", "steep", "", 1, True, ["hard"]]),
                            ("distance_km", ["14", "", 0, -1, 100.1, 14.55, 0.05, True, [1], float("nan")])]:
            for value in values:
                with self.subTest(key=key, value=value):
                    self.assertTrue(self.refused(400, "PATCH", f"/trips/{trip}", {"title": "Other", key: value}))
                    self.refused(400, "POST", "/trips", self.body(**{key: value}))
        self.assertEqual(self.walk(trip), ("easy", 5))
        self.assertEqual([t["title"] for t in self.ok("GET", "/trips")["trips"]], ["Peak walk"])
        self.ok("PATCH", f"/trips/{trip}", {"distance_km": 100})

    def test_changing_them_sends_no_mail(self):
        trip = self.trip()
        self.join(trip, self.member("Ann Lee"))
        before = len(self.mails())
        self.ok("PATCH", f"/trips/{trip}", {"grade": "hard", "distance_km": 3})
        self.assertEqual(len(self.mails()), before)

    def test_filter_by_grade(self):
        hard = self.ok("POST", "/trips", self.body(grade="hard", starts_at="2027-05-09T08:00:00Z"))["id"]
        hard_first = self.ok("POST", "/trips", self.body(grade="hard", starts_at="2027-05-02T08:00:00Z"))["id"]
        self.ok("POST", "/trips", self.body(grade="easy"))
        self.trip()
        ids = lambda path: [t["id"] for t in self.ok("GET", path)["trips"]]
        self.assertEqual(ids("/trips?grade=hard"), [hard_first, hard])
        self.assertEqual(len(ids("/trips?grade=moderate")), 0)
        self.at("2027-05-03T08:00:00Z")
        self.assertEqual(ids("/trips?grade=hard"), [hard])
        self.assertEqual(ids("/trips?grade=hard&past=1"), [hard_first, hard])
        for query in ["grade=", "grade=Hard", "grade=steep", "grade=hard&grade=easy"]:
            with self.subTest(query=query):
                self.refused(400, "GET", f"/trips?{query}")

    def test_reminder_line(self):
        ann = self.member("Ann Lee")
        cases = [({"grade": "hard", "distance_km": 14.5}, "Walk: hard, 14.5 km"),
                 ({"grade": "easy"}, "Walk: easy"), ({"distance_km": 12.0}, "Walk: 12 km"), ({}, None)]
        for number, (extra, line) in enumerate(cases):
            trip = self.ok("POST", "/trips", self.body(title=f"Walk {number}", **extra))["id"]
            self.join(trip, ann)
        self.at(REMINDER)
        bodies = {m["subject"].split()[1] + m["subject"].split()[2]: m["body"] for m in self.mails("reminder")}
        for number, (extra, line) in enumerate(cases):
            body = bodies[f"Walk{number}"]
            if line:
                self.assertIn(f"\n\n{line}\n\nIf you can no longer come", body)
            else:
                self.assertNotIn("Walk:", body)
                self.assertIn("1 May 2027 at 09:00.\n\nIf you can no longer come", body)

    def test_copy_brings_them_with_or_without_with(self):
        trip = self.ok("POST", "/trips", self.body(grade="hard", distance_km=14.5))["id"]
        for extra in ({}, {"with": ["rooms"]}):
            new = self.ok("POST", f"/trips/{trip}/copy", {"starts_at": NEXT, **extra})["id"]
            self.assertEqual(self.walk(new), ("hard", 14.5))
        plain = self.trip()
        new = self.ok("POST", f"/trips/{plain}/copy", {"starts_at": NEXT})["id"]
        self.assertEqual(self.walk(new), (None, None))

    def test_export_carries_them_and_an_old_export_still_loads(self):
        trip = self.ok("POST", "/trips", self.body(grade="hard", distance_km=14.5))["id"]
        data = self.ok("GET", "/export")
        self.assertEqual((data["trips"][0]["grade"], data["trips"][0]["distance_km"]), ("hard", 14.5))
        for number, expected in enumerate([("hard", 14.5), (None, None)]):
            if number:
                del data["trips"][0]["grade"], data["trips"][0]["distance_km"]
            source = self.data / f"export{number}.json"
            source.write_text(json.dumps(data))
            fresh = self.data / f"fresh{number}"
            fresh.mkdir()
            (fresh / "now.txt").write_text("2027-04-01T12:00:00Z")
            self.open(DATA_DIR=str(fresh), IMPORT_FILE=str(source))
            self.assertEqual(self.walk(trip), expected)


if __name__ == "__main__":
    unittest.main()
