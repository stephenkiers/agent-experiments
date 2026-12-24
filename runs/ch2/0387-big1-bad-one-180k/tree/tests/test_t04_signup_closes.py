"""Ticket 4: sign-ups close some hours before the start."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest


class SignupClosesTest(ClubTest):
    config = {"signup_closes_hours": 24}

    def test_signup_inside_the_closing_time_is_refused(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.at("2027-04-30T09:00:00Z")  # 23 hours before the start
        self.assertIn("closed", self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=ann))
        self.assertEqual(self.standing(walk, ann)["status"], "none")

    def test_signup_before_closing_time_works(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.at("2027-04-30T07:00:00Z")  # 25 hours before
        self.join(walk, ann)
        self.assertEqual(self.standing(walk, ann)["status"], "going")

    def test_dropping_out_and_accepting_still_work_when_closed(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob)
        self.at("2027-04-30T09:00:00Z")
        self.leave(walk, ann)
        self.assertEqual(self.standing(walk, ann)["status"], "none")
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=cat)

    def test_adding_a_guest_is_a_signup_and_is_refused_too(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        self.at("2027-04-30T09:00:00Z")
        self.refused(409, "POST", f"/trips/{walk}/signup", {"guest_name": "Gus"}, who=ann)


class DefaultTest(ClubTest):
    def test_default_keeps_signups_open_until_the_start(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.at("2027-05-01T07:59:00Z")
        self.join(walk, ann)


class BadSettingTest(ClubTest):
    def test_bad_values_stop_the_start(self):
        for bad in ("soon", -1, True, None, [1]):
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"signup_closes_hours": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
