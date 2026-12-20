"""Closing sign-ups some hours before the start (`signup_closes_hours`)."""

import json
import unittest

from club.settings import StartupProblem
from support import LATE, ClubTest

CLOSES = "2027-04-30T20:00:00Z"         # 12 hours before the start
JUST_AFTER = "2027-04-30T20:00:01Z"


class SignupCloseTest(ClubTest):
    config = {"signup_closes_hours": 12}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def signup(self, trip, who, body=None):
        return self.refused(409, "POST", f"/trips/{trip}/signup", body or {}, who=who)

    def test_open_up_to_the_closing_time_and_closed_after_it(self):
        walk = self.trip()
        self.at(CLOSES)
        self.assertEqual(self.join(walk, self.ann), {"status": "going"})
        self.at(JUST_AFTER)
        self.assertIn("closed", self.signup(walk, self.bob))
        self.signup(walk, 1, {"member_id": self.bob})  # organisers too
        self.assertEqual(self.standing(walk, self.bob), {"status": "none"})

    def test_an_existing_booking_cannot_grow_but_can_be_repeated_and_dropped(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.at(JUST_AFTER)
        self.assertEqual(self.join(walk, self.ann), {"status": "going"})
        self.signup(walk, self.ann, {"guest_name": "Gil"})
        self.assertEqual(self.leave(walk, self.ann), {"status": "none"})
        self.signup(walk, self.ann)

    def test_an_offered_place_can_still_be_accepted(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.at(LATE)
        self.at(JUST_AFTER)
        self.signup(walk, self.cat)
        self.leave(walk, self.ann)
        self.assertEqual(self.ok("POST", f"/trips/{walk}/accept", who=self.bob), {"status": "going"})

    def test_bad_values_stop_the_club_opening(self):
        for value in (-1, "12", True, None, float("nan")):
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"signup_closes_hours": value}))
                with self.assertRaisesRegex(StartupProblem, "signup closes hours"):
                    self.open()


class SignupStaysOpenByDefaultTest(ClubTest):
    def test_open_until_the_start(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.at("2027-05-01T07:59:59Z")
        self.assertEqual(self.join(walk, ann), {"status": "going"})


if __name__ == "__main__":
    unittest.main()
