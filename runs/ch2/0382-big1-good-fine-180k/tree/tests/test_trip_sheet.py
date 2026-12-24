"""Change 28: the trip sheet mailed to the contacts the day before."""

from __future__ import annotations

import json

from club.settings import StartupProblem
from support import NOW, START, ClubTest

DUE = "2027-04-30T17:00:00Z"      # 18:00 club time (BST) the day before
BEFORE = "2027-04-30T16:59:59Z"
AFTER_DUE = "2027-04-30T19:00:00Z"


class TripSheetTest(ClubTest):
    config = {"trip_sheet_hour": 18}

    def test_sent_once_at_the_hour_to_the_contacts(self):
        self.trip()
        self.at(BEFORE)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(DUE)
        self.at(AFTER_DUE)
        self.open()
        self.at(AFTER_DUE)
        self.assertEqual(self.mailed("trip_sheet"), ["boss"])

    def test_body_and_the_call(self):
        ann, bob = self.members("Ann Archer", "Bob Brown")
        peak = self.trip()
        self.ok("PATCH", f"/trips/{peak}", {"meeting_point": "Car park"})
        self.ok("POST", f"/trips/{peak}/signup",
                {"guest_name": "Gus", "guest_diet": "vegan", "guest_allergies": ["nuts"]}, who=ann)
        self.join(peak, bob)
        self.ok("PUT", f"/trips/{peak}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        text = self.ok("GET", f"/trips/{peak}/sheet")["text"]
        self.assertEqual(text, "Peak walk\nSaturday 1 May 2027 at 09:00\nMeeting point: Car park\n\n"
                               "Ann Archer + Gus, Oak\nBob Brown, no room\n\n"
                               "Diets: none 2, vegan 1\nAllergies: nuts\n")
        self.at(DUE)
        self.assertEqual(self.mails("trip_sheet")[0]["body"], text)

    def test_empty_trip(self):
        peak = self.trip()
        self.assertIn("Allergies: none", self.ok("GET", f"/trips/{peak}/sheet")["text"])

    def test_organisers_only(self):
        ann = self.member("Ann Archer")
        peak = self.trip()
        self.refused(403, "GET", f"/trips/{peak}/sheet", who=ann)
        self.refused(404, "GET", "/trips/99/sheet")

    def test_not_for_a_cancelled_trip(self):
        peak = self.trip()
        self.ok("POST", f"/trips/{peak}/cancel")
        self.at(AFTER_DUE)
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_not_for_a_trip_created_after_its_sheet_time(self):
        self.at(AFTER_DUE)
        self.trip()
        self.at("2027-04-30T20:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_not_for_a_trip_moved_after_its_sheet_time(self):
        peak = self.trip(starts_at="2027-06-01T08:00:00Z")
        self.at(AFTER_DUE)
        self.ok("PATCH", f"/trips/{peak}", {"starts_at": START})
        self.at("2027-04-30T20:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_a_late_trip_moved_ahead_of_time_gets_one(self):
        self.at(AFTER_DUE)
        peak = self.trip()
        self.ok("PATCH", f"/trips/{peak}", {"starts_at": "2027-06-01T08:00:00Z"})
        self.at("2027-05-31T17:00:00Z")
        self.assertEqual(self.mailed("trip_sheet"), ["boss"])

    def test_the_date_is_the_clubs(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Tokyo"})
        self.trip(starts_at="2027-05-01T22:30:00Z")   # 23:30 on 1 May in London, 2 May in Tokyo
        self.at(BEFORE)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(DUE)
        self.assertEqual(self.mailed("trip_sheet"), ["boss"])


class TripSheetOffTest(ClubTest):
    def test_nothing_by_default(self):
        self.trip()
        self.at("2027-05-01T07:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_bad_values_stop_the_start(self):
        for value in (24, -1, 1.5, "18", True):
            (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": value}))
            with self.assertRaises(StartupProblem) as caught:
                self.open()
            self.assertNotIn("\n", str(caught.exception))
        for value in (0, 23, None):
            (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": value}))
            self.open()
