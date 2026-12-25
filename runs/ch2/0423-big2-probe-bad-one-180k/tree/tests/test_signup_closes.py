"""Closing sign-ups some hours before the start."""

import unittest

from club.settings import StartupProblem
from support import START, ClubTest


class SignupClosesTest(ClubTest):
    config = {"signup_closes_hours": 24}

    def test_signing_up_is_refused_inside_the_window_but_dropping_out_works(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.at("2027-04-30T07:00:00Z")      # 25 hours before
        self.join(walk, bob)
        self.at("2027-04-30T08:00:00Z")      # exactly 24 hours before: closed
        cat = self.member("Cat Fox")
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=cat)
        self.refused(409, "POST", f"/trips/{walk}/signup", {"guest_name": "Gus"}, who=bob)
        self.assertEqual(self.standing(walk, cat)["status"], "none")
        self.join(walk, bob)                 # signing up again changes nothing
        self.leave(walk, ann)
        self.assertEqual(self.standing(walk, bob)["status"], "offered")
        self.ok("POST", f"/trips/{walk}/accept", who=bob)
        self.assertEqual(self.standing(walk, bob)["status"], "going")

    def test_default_keeps_sign_ups_open_until_the_start(self):
        self.config = {}
        (self.data / "config.json").unlink()
        self.open()
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.at("2027-05-01T07:00:00Z")
        self.join(walk, ann)

    def test_bad_values_stop_the_start(self):
        for value in ["24", -1, True, None, [1]]:
            with self.subTest(value=value):
                (self.data / "config.json").write_text('{"signup_closes_hours": %s}' % __import__("json").dumps(value))
                with self.assertRaises(StartupProblem):
                    self.open()


if __name__ == "__main__":
    unittest.main()
