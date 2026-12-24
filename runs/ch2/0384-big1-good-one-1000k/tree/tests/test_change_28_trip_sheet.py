"""Change 28: the trip sheet the evening before."""

import json

from club.settings import StartupProblem
from support import ClubTest

# Trip on Saturday 1 May 2027 at 08:00 UTC (09:00 London); the sheet goes on the evening of 30 April.
SHEET_AT = "2027-04-30T18:00:00Z"   # 19:00 London


class TripSheetTest(ClubTest):
    config = {"trip_sheet_hour": 19}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"meeting_point": "Car park"})
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["Nuts"]}, who=self.bob)
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)  # waiting

    def test_sent_once_to_the_contacts_at_the_hour_the_day_before(self):
        self.at("2027-04-30T17:59:59Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(SHEET_AT)
        self.at("2027-04-30T22:00:00Z")
        mails = self.mails("trip_sheet")
        self.assertEqual([m["to"] for m in mails], ["boss@example.org"])
        self.assertIn("Peak walk", mails[0]["subject"])
        self.open()
        self.office.tick()
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_the_body(self):
        text = self.ok("GET", f"{self.url}/sheet")["text"]
        lines = text.splitlines()
        self.assertEqual(lines[0], "Peak walk")
        self.assertIn("Saturday 1 May 2027 at 09:00", text)
        self.assertIn("Meeting point: Car park", text)
        going = [line for line in lines if line.startswith(("Ann Lee", "Bob Ray", "Cat Fox"))]
        self.assertEqual(len(going), 2)  # the waiting list is not on the sheet
        self.assertTrue(going[0].startswith("Ann Lee + Gus") and going[0].endswith("Oak"))
        self.assertTrue(going[1].startswith("Bob Ray") and going[1].endswith("no room"))
        self.assertIn("Diets: none 2, vegan 1", lines)
        self.assertIn("Allergies: nuts", lines)
        self.at(SHEET_AT)
        self.assertEqual(self.mails("trip_sheet")[0]["body"].strip(), text.strip())

    def test_allergies_none_and_guest_diets(self):
        walk = self.trip()
        self.ok("POST", f"/trips/{walk}/signup", {"guest_name": "Hal", "guest_diet": "vegetarian"}, who=self.cat)
        text = self.ok("GET", f"/trips/{walk}/sheet")["text"]
        self.assertIn("Diets: none 1, vegetarian 1", text)
        self.assertIn("Allergies: none", text)

    def test_only_organisers_may_ask(self):
        self.refused(403, "GET", f"{self.url}/sheet", who=self.ann)
        self.refused(404, "GET", "/trips/99/sheet")

    def test_a_cancelled_trip_gets_none(self):
        self.ok("POST", f"{self.url}/cancel")
        self.at("2027-04-30T22:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_a_trip_made_or_moved_after_its_sheet_time_gets_none(self):
        self.set_time("2027-04-30T19:00:00Z")
        late = self.trip(starts_at="2027-05-01T08:00:00Z")
        moved = self.trip(starts_at="2027-05-20T08:00:00Z")
        self.ok("PATCH", f"/trips/{moved}", {"starts_at": "2027-05-01T10:00:00Z"})
        self.ok("POST", f"/trips/{late}/copy", {"starts_at": "2027-05-01T12:00:00Z"})
        self.at("2027-04-30T23:00:00Z")
        subjects = [m["subject"] for m in self.mails("trip_sheet")]
        self.assertEqual(len(subjects), 1)  # only the original trip's

    def test_moved_before_its_time_still_gets_one(self):
        self.ok("PATCH", self.url, {"starts_at": "2027-05-03T08:00:00Z"})
        self.at("2027-05-01T10:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 0)
        self.at("2027-05-02T18:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_it_is_the_club_zone_whoever_reads(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=1)
        self.at("2027-04-30T17:59:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(SHEET_AT)
        self.assertIn("(Asia/Bishkek)", self.mails("trip_sheet")[0]["body"])

    def test_default_sends_nothing_and_bad_values_stop_the_server(self):
        (self.data / "config.json").write_text("{}")
        self.open()
        self.at("2027-04-30T22:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        for bad in [24, -1, 1.5, "9", True, [], {}]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": bad}))
                with self.assertRaises(StartupProblem):
                    self.open()
        (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": 0}))
        self.open()
