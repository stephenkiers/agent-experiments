"""The trip sheet the evening before."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest

SHEET_TIME = "2027-04-30T17:00:00Z"   # 18:00 in London, the day before


class TripSheetTest(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=5)
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"meeting_point": "Station"})
        self.ok("PUT", self.url + "/rooms", {"rooms": [{"name": "Dorm", "beds": 2}]})
        self.join(self.walk, self.ann, guest="Zed")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)

    def test_sent_once_at_the_hour_to_contacts(self):
        self.at("2027-04-30T16:59:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(SHEET_TIME)
        sent = self.mails("trip_sheet")
        self.assertEqual([m["to"] for m in sent], ["boss@example.org"])
        body = sent[0]["body"]
        self.assertIn("Peak walk", body)
        self.assertIn("Saturday 1 May 2027 at 09:00", body)
        self.assertIn("Meeting point: Station", body)
        self.assertIn("Ann Lee + Zed: Dorm", body)
        self.assertIn("Bob Ray: no room", body)
        self.assertLess(body.index("Ann Lee"), body.index("Bob Ray"))
        self.assertLess(body.index("Bob Ray"), body.index("Cat Fox"))
        self.assertIn("Diets: none 4", body)
        self.assertIn("Allergies: none", body)
        self.at("2027-04-30T20:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_diets_and_allergies_counted(self):
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["nuts"]}, who=self.bob)
        text = self.ok("GET", self.url + "/sheet")["text"]
        self.assertIn("Diets: none 3, vegan 1", text)
        self.assertIn("Allergies: nuts", text)

    def test_get_matches_the_mail_and_members_refused(self):
        self.at(SHEET_TIME)
        self.assertEqual(self.ok("GET", self.url + "/sheet")["text"] + "\n", self.mails("trip_sheet")[0]["body"])
        self.refused(403, "GET", self.url + "/sheet", who=self.ann)
        self.refused(404, "GET", "/trips/99/sheet")

    def test_not_for_cancelled(self):
        self.ok("POST", self.url + "/cancel")
        self.at(SHEET_TIME)
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_not_for_trip_created_or_moved_after_its_time(self):
        self.at("2027-04-30T18:00:00Z")
        late = self.trip(starts_at="2027-05-01T08:00:00Z", title="Latecomer")
        self.assertEqual([m for m in self.mails("trip_sheet") if "Latecomer" in m["body"]], [])
        self.at("2027-05-01T02:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)    # only the first trip's
        moved = self.trip(starts_at="2027-06-10T08:00:00Z", title="Moved")
        self.at("2027-06-01T18:00:00Z")
        self.ok("PATCH", f"/trips/{moved}", {"starts_at": "2027-06-02T08:00:00Z"})
        self.at("2027-06-02T00:00:00Z")
        self.assertEqual([m for m in self.mails("trip_sheet") if "Moved" in m["body"]], [])

    def test_moved_before_its_time_follows_the_new_time(self):
        self.ok("PATCH", self.url, {"starts_at": "2027-05-03T08:00:00Z"})
        self.at(SHEET_TIME)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at("2027-05-02T17:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_club_zone_decides_the_day(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=1)
        late_night = self.trip(starts_at="2027-05-05T23:30:00Z", title="Night")   # the 6th in London
        self.at("2027-05-05T17:00:00Z")   # 18:00 on the 5th in London
        self.assertEqual(len([m for m in self.mails("trip_sheet") if "Night" in m["body"]]), 1)
        self.assertTrue(late_night)


class OffTest(ClubTest):
    def test_default_sends_nothing(self):
        walk = self.trip()
        self.at("2027-04-30T20:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        self.assertTrue(walk)


class BadHourTest(ClubTest):
    def test_bad_values(self):
        for bad in (24, -1, 1.5, "9", True, [], 18.0):
            (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": bad}))
            with self.assertRaises(StartupProblem):
                self.open()

    def test_null_and_zero_start(self):
        for good in (None, 0, 23):
            (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": good}))
            self.open()


if __name__ == "__main__":
    unittest.main()
