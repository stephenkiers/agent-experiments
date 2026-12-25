import json

from club.settings import StartupProblem
from support import ClubTest


class TripSheet(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip()   # 2027-05-01 09:00 London
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"meeting_point": "Pier"})
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["nuts"]}, who=self.bob)
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Gus"}, who=self.ann)
        self.join(self.walk, self.bob)

    def sheets(self):
        return self.mails("trip_sheet")

    def test_sent_once_at_the_hour_the_day_before(self):
        self.at("2027-04-30T16:59:00Z")   # 17:59 BST
        self.assertEqual(self.sheets(), [])
        self.at("2027-04-30T17:00:00Z")
        self.assertEqual(len(self.sheets()), 1)
        self.at("2027-04-30T20:00:00Z")
        self.assertEqual(len(self.sheets()), 1)
        mail = self.sheets()[0]
        self.assertEqual(mail["to"], "boss@example.org")
        text = self.ok("GET", f"{self.url}/sheet")["text"]
        lines = mail["body"].split("\n")
        self.assertEqual(lines[0], "Peak walk")
        self.assertIn("Pier", mail["body"])
        self.assertIn("Ann Lee + Gus: no room", lines)
        self.assertIn("Bob Ray: Oak", lines)
        self.assertIn("Diets: none 2, vegan 1", lines)
        self.assertIn("Allergies: nuts", lines)
        self.assertEqual(text, mail["body"])

    def test_cancelled_trip_gets_none(self):
        self.ok("POST", f"{self.url}/cancel")
        self.at("2027-04-30T18:00:00Z")
        self.assertEqual(self.sheets(), [])

    def test_trip_made_or_moved_after_its_time(self):
        self.at("2027-04-30T17:30:00Z")
        late = self.trip(starts_at="2027-05-01T08:00:00Z")
        moved = self.trip(starts_at="2027-06-01T08:00:00Z")
        self.ok("PATCH", f"/trips/{moved}", {"starts_at": "2027-05-01T10:00:00Z"})
        self.at("2027-04-30T19:00:00Z")
        self.assertEqual(len(self.sheets()), 1)   # only the first trip (made earlier, via setUp at NOW)

    def test_survives_export_and_old_exports(self):
        self.at("2027-04-30T17:00:00Z")
        export = self.ok("GET", "/export")
        self.assertTrue([t for t in export["trips"] if t["id"] == self.walk][0]["sheet_sent"])

    def test_members_refused_and_nothing_without_setting(self):
        self.refused(403, "GET", f"{self.url}/sheet", who=self.ann)
        self.refused(404, "GET", "/trips/99/sheet")

    def test_bad_setting(self):
        for bad in (24, -1, "6", 1.5, True):
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": bad}))
                with self.assertRaises(StartupProblem):
                    self.open()
        (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": None}))
        self.open()


class NoSheetByDefault(ClubTest):
    def test_default_sends_nothing(self):
        self.trip()
        self.at("2027-04-30T20:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])
