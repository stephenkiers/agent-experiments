"""Closing sign-ups at the end of the day before (`signup_closes_day_before`)."""

import json
import unittest

from club.settings import StartupProblem
from support import LATE, ClubTest

MIDNIGHT = "2027-04-30T23:00:00Z"       # 1 May 00:00 in London (BST)
JUST_BEFORE = "2027-04-30T22:59:59Z"


class DayBeforeTest(ClubTest):
    config = {"signup_closes_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def signup(self, trip, who, body=None):
        return self.refused(409, "POST", f"/trips/{trip}/signup", body or {}, who=who)

    def closes(self, trip, who):
        one = self.ok("GET", f"/trips/{trip}", who=who)["signup_closes_at"]
        listed = self.ok("GET", "/trips", who=who)["trips"][0]["signup_closes_at"]
        self.assertEqual(one, listed)
        return one

    def test_open_through_the_day_before_and_closed_from_midnight(self):
        walk = self.trip()
        self.assertEqual(self.closes(walk, self.ann), MIDNIGHT)
        self.at(JUST_BEFORE)
        self.join(walk, self.ann)
        self.at(MIDNIGHT)
        self.assertIn("closed", self.signup(walk, self.bob))
        self.signup(walk, 1, {"member_id": self.bob})
        self.signup(walk, self.ann, {"guest_name": "Gil"})
        self.assertEqual(self.join(walk, self.ann), {"status": "going"})
        self.assertEqual(self.leave(walk, self.ann), {"status": "none"})

    def test_an_offered_place_can_still_be_accepted(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.at(LATE)
        self.leave(walk, self.ann)
        self.at(MIDNIGHT)
        self.assertEqual(self.ok("POST", f"/trips/{walk}/accept", who=self.bob), {"status": "going"})

    def test_the_date_is_the_members_own(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        walk = self.trip()
        self.assertEqual(self.closes(walk, self.ann), "2027-04-30T18:00:00Z")
        self.assertEqual(self.closes(walk, self.bob), MIDNIGHT)
        self.at("2027-04-30T18:00:00Z")
        self.signup(walk, self.ann)
        self.signup(walk, 1, {"member_id": self.ann})
        self.join(walk, self.bob)

    def test_whichever_closes_first_applies(self):
        walk = self.trip()  # starts 08:00Z, nine hours after midnight
        for hours, closes in ((2, MIDNIGHT), (12, "2027-04-30T20:00:00Z")):
            (self.data / "config.json").write_text(json.dumps(
                {"signup_closes_day_before": True, "signup_closes_hours": hours}))
            self.open()
            self.assertEqual(self.closes(walk, self.ann), closes)
        self.at("2027-04-30T20:00:01Z")
        self.signup(walk, self.ann)

    def test_bad_values_stop_the_club_opening(self):
        for value in (1, 0, "true", None, []):
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"signup_closes_day_before": value}))
                with self.assertRaisesRegex(StartupProblem, "signup closes day before"):
                    self.open()


class ClosingTimeWithoutDayBeforeTest(ClubTest):
    def test_null_when_neither_setting_is_on(self):
        walk = self.trip()
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["signup_closes_at"])
        self.assertIsNone(self.ok("GET", "/trips")["trips"][0]["signup_closes_at"])

    def test_hours_alone(self):
        (self.data / "config.json").write_text(json.dumps({"signup_closes_hours": 12}))
        self.open()
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["signup_closes_at"], "2027-04-30T20:00:00Z")


if __name__ == "__main__":
    unittest.main()
