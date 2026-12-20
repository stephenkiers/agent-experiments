"""The trip sheet mail the evening before, and `GET /trips/{id}/sheet`."""

import json
import unittest

from support import START, ClubTest

from club.settings import StartupProblem

BEFORE = "2027-04-30T16:59:00Z"
DUE = "2027-04-30T17:00:00Z"            # 30 April, 18:00 in London


class TripSheetTest(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.bob = self.member("Bob Ray")
        self.walk = self.trip()

    def sheet(self, trip=None):
        return self.ok("GET", f"/trips/{trip or self.walk}/sheet")["text"]

    def test_sent_once_at_the_hour_with_the_text_of_the_call(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"meeting_point": "Car park"})
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["nuts"]}, who=self.bob)
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Sam")
        self.at(BEFORE)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(DUE)
        self.open()
        self.at("2027-05-01T07:00:00Z")
        self.assertEqual(self.mailed("trip_sheet"), ["boss"])
        body = self.mails("trip_sheet")[0]["body"]
        self.assertEqual(body, self.sheet())
        self.assertIn("Peak walk\nSaturday 1 May 2027 at 09:00\nMeeting point: Car park\n", body)
        self.assertIn("Ann Lee, Oak\nBob Ray + Sam, no room\n", body)
        self.assertIn("Diets: none 2, vegan 1\nAllergies: nuts\n", body)

    def test_the_club_zone_decides_when(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"})
        self.at(BEFORE)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(DUE)
        self.assertEqual(self.mailed("trip_sheet"), ["boss"])

    def test_not_for_a_cancelled_trip(self):
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.at(DUE)
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_not_for_a_trip_created_or_moved_after_its_sheet_time(self):
        later = self.trip(starts_at="2027-06-01T08:00:00Z")
        self.set_time("2027-04-30T18:00:00Z")
        self.trip()
        self.ok("PATCH", f"/trips/{later}", {"starts_at": START})
        self.office.tick()
        self.assertEqual(len(self.mails("trip_sheet")), 1)  # only the walk made in time

    def test_a_late_trip_moved_to_a_later_day_gets_its_sheet(self):
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.set_time("2027-04-30T18:00:00Z")
        late = self.trip()
        self.ok("PATCH", f"/trips/{late}", {"starts_at": "2027-05-03T08:00:00Z"})
        self.at("2027-05-02T17:00:00Z")
        self.assertEqual(self.mailed("trip_sheet"), ["boss"])

    def test_organisers_only(self):
        self.refused(403, "GET", f"/trips/{self.walk}/sheet", who=self.ann)
        self.assertIn("Diets: none\nAllergies: none", self.sheet())


class TripSheetOffTest(ClubTest):
    def test_nothing_is_sent_by_default(self):
        self.trip()
        self.at(DUE)
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_a_bad_hour_stops_the_start(self):
        for bad in (24, -1, 1.5, True, "18"):
            (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": bad}))
            with self.assertRaises(StartupProblem, msg=repr(bad)):
                self.open()


if __name__ == "__main__":
    unittest.main()
