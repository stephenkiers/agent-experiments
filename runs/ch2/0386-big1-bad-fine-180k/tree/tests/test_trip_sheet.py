"""Change 28: the trip sheet the evening before."""

import unittest

from club.settings import StartupProblem
from support import AFTER, BOSS, ClubTest, START

# START is Saturday 1 May 2027, 09:00 in London (BST): the sheet falls on 30 April, here at 18:00 BST.
BEFORE_SHEET = "2027-04-30T16:59:00Z"
SHEET_TIME = "2027-04-30T17:00:00Z"


class TripSheetTest(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.ok("PATCH", f"/trips/{self.walk}", {"meeting_point": "Car park"})

    def test_sent_once_at_the_hour_to_contacts(self):
        self.join(self.walk, self.ann)
        self.at(BEFORE_SHEET)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(SHEET_TIME)
        mails = self.mails("trip_sheet")
        self.assertEqual([m["to"] for m in mails], [BOSS])
        self.assertIn("Peak walk", mails[0]["body"])
        self.assertIn("Car park", mails[0]["body"])
        self.at("2027-04-30T20:00:00Z")
        self.ok("GET", "/trips")
        self.assertEqual(len(self.mails("trip_sheet")), 1)
        self.open()  # a restart does not send it again
        self.at("2027-04-30T21:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_body_lines_diets_and_allergies(self):
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Loft", "beds": 2}, {"name": "Den", "beds": 1}]})
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["Nuts"]}, who=self.bob)
        self.ok("PUT", "/diet", {"allergies": ["soy", "nuts"]}, who=self.cat)
        self.join(self.walk, self.ann, guest="Gus")
        self.ok("POST", f"/trips/{self.walk}/signup", {"guest_name": "Gus", "guest_diet": "vegan",
                                                       "guest_allergies": ["Gluten"]}, who=self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.at(SHEET_TIME)
        body = self.mails("trip_sheet")[0]["body"]
        lines = body.splitlines()
        people = lines[lines.index("Going:") + 1:lines.index("Going:") + 4]
        self.assertEqual(people, ["Ann Lee + Gus: Loft", "Bob Ray: Den", "Cat Fox: no room"])
        self.assertIn("Diets: none 2, vegan 2", lines[lines.index("Going:") + 5:])
        self.assertIn("Allergies: gluten, nuts, soy", lines)
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/sheet")["text"], body)

    def test_none_when_no_allergies(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        text = self.ok("GET", f"/trips/{self.walk}/sheet")["text"]
        self.assertIn("Diets: none 2", text)
        self.assertIn("Allergies: none", text)
        self.assertIn("Ann Lee: no room", text)

    def test_endpoint_is_for_organisers_and_works_when_unset(self):
        self.refused(403, "GET", f"/trips/{self.walk}/sheet", who=self.ann)
        self.refused(404, "GET", "/trips/99/sheet")
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_endpoint_without_setting(self):
        self.data.joinpath("config.json").write_text("{}")
        self.open()
        self.assertIn("Peak walk", self.ok("GET", f"/trips/{self.walk}/sheet")["text"])
        self.at(AFTER)
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_cancelled_trip_gets_none(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.at(SHEET_TIME)
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_trip_created_after_its_sheet_time_gets_none(self):
        self.at("2027-04-30T18:00:00Z")
        late = self.trip(starts_at="2027-05-01T10:00:00Z", title="Late one")
        self.at("2027-05-01T07:00:00Z")
        self.assertEqual([m["body"] for m in self.mails("trip_sheet") if "Late one" in m["body"]], [])
        self.assertEqual(len([m for m in self.mails("trip_sheet") if "Peak walk" in m["body"]]), 1)

    def test_trip_moved_after_its_sheet_time_gets_none_but_moved_earlier_still_does(self):
        self.at("2027-04-30T18:00:00Z")
        other = self.trip(starts_at="2027-05-10T08:00:00Z", title="Other")
        self.ok("PATCH", f"/trips/{other}", {"starts_at": "2027-05-01T12:00:00Z"})  # sheet time 30 Apr 17:00: past
        third = self.trip(starts_at="2027-05-10T08:00:00Z", title="Third")
        self.ok("PATCH", f"/trips/{third}", {"starts_at": "2027-05-02T08:00:00Z"})  # sheet time 1 May 17:00Z: ahead
        self.at("2027-05-01T17:30:00Z")
        titles = [m["body"] for m in self.mails("trip_sheet")]
        self.assertFalse(any("Other" in b for b in titles))
        self.assertTrue(any("Third" in b for b in titles))

    def test_day_is_taken_in_the_club_zone(self):
        self.data.joinpath("config.json").write_text('{"trip_sheet_hour": 0, "timezone": "Asia/Tokyo"}')
        self.open()
        # 2027-05-01T08:00Z is 17:00 on 1 May in Tokyo: sheet at 00:00 on 30 April Tokyo = 29 April 15:00Z
        self.at("2027-04-29T14:59:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at("2027-04-29T15:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_member_zone_does_not_move_it(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=1)
        self.at(BEFORE_SHEET)
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(SHEET_TIME)
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_not_after_the_trip_started(self):
        self.at(AFTER)
        self.assertEqual(self.mails("trip_sheet"), [])


class TripSheetSettingTest(ClubTest):
    def test_bad_values_stop_the_start(self):
        for bad in ("24", "-1", '"18"', "7.5", "true", "[]", "7.0"):
            self.data.joinpath("config.json").write_text('{"trip_sheet_hour": %s}' % bad)
            with self.assertRaises(StartupProblem, msg=bad) as caught:
                self.open()
            self.assertNotIn("\n", str(caught.exception))

    def test_good_values(self):
        for good in ("0", "23", "null"):
            self.data.joinpath("config.json").write_text('{"trip_sheet_hour": %s}' % good)
            self.open()


if __name__ == "__main__":
    unittest.main()
