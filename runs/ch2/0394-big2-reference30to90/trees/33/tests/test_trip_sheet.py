"""The trip sheet mailed to the contacts the evening before, and the call that shows it."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest

# The trip is on Saturday 1 May 2027; 18:00 the day before in London (BST) is 17:00 UTC.
BEFORE = "2027-04-30T16:59:00Z"
DUE = "2027-04-30T17:00:00Z"


class TripSheetTest(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()

    def test_sent_once_at_the_hour_with_everything(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"meeting_point": "Station car park"})
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["nuts"]}, who=self.ann)
        self.join(self.walk, self.ann, guest="Sam Poe")
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.join(self.walk, self.bob)
        self.at(BEFORE)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(DUE)
        self.open()
        self.office.tick()
        self.assertEqual(self.mailed("trip_sheet"), ["boss"])
        body = self.mails("trip_sheet")[0]["body"]
        self.assertEqual(body, "Peak walk\nSaturday 1 May 2027 at 09:00\nMeeting point: Station car park\n\n"
                               "Ann Lee + Sam Poe, Oak\nBob Ray, no room\n\n"
                               "Diets: none 2, vegan 1\nAllergies: nuts\n")
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/sheet"), {"text": body})

    def test_not_for_cancelled_trips_or_trips_made_or_moved_too_late(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        moved = self.trip(starts_at="2027-06-01T08:00:00Z")
        self.set_time("2027-04-30T17:01:00Z")
        self.ok("PATCH", f"/trips/{moved}", {"starts_at": "2027-05-01T09:00:00Z"})
        self.trip()
        self.office.tick()
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_moved_before_the_new_time_is_sent_but_never_twice(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.set_time("2027-04-30T17:01:00Z")
        late = self.trip()
        self.ok("PATCH", f"/trips/{late}", {"starts_at": "2027-06-01T08:00:00Z"})
        self.at("2027-05-31T17:00:00Z")
        self.ok("PATCH", f"/trips/{late}", {"starts_at": "2027-07-01T08:00:00Z"})
        self.at("2027-06-30T17:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_organisers_only(self):
        self.refused(403, "GET", f"/trips/{self.walk}/sheet", who=self.ann)
        self.refused(404, "GET", "/trips/99/sheet")
        self.assertIn("Allergies: none", self.ok("GET", f"/trips/{self.walk}/sheet")["text"])


class TripSheetSettingTest(ClubTest):
    def test_off_by_default(self):
        self.trip()
        self.at(DUE)
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_a_bad_value_stops_the_start(self):
        for value in (-1, 24, 1.5, "18", True):
            (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": value}))
            with self.assertRaises(StartupProblem):
                self.open()


if __name__ == "__main__":
    unittest.main()
