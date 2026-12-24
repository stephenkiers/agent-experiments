"""Change 4: close sign-ups a number of hours before the start."""

import json

from club.settings import StartupProblem
from support import START, ClubTest


class SignupClosesTest(ClubTest):
    config = {"signup_closes_hours": 24}

    def test_sign_up_refused_inside_the_last_hours_but_not_before(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        walk = self.trip()
        self.set_time("2027-04-30T08:00:00Z")          # exactly 24 hours before: still fine
        self.assertEqual(self.join(walk, ann)["status"], "going")
        self.set_time("2027-04-30T08:00:01Z")
        message = self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=bob)
        self.assertTrue(message)
        self.assertEqual(self.standing(walk, bob)["status"], "none")
        self.refused(409, "POST", f"/trips/{walk}/signup", {"member_id": cat})  # organisers too

    def test_adding_a_guest_late_is_a_sign_up_but_repeating_is_not(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        self.set_time("2027-04-30T12:00:00Z")
        self.assertEqual(self.join(walk, ann)["status"], "going")
        self.refused(409, "POST", f"/trips/{walk}/signup", {"guest_name": "Gus"}, who=ann)

    def test_dropping_out_and_accepting_an_offer_still_work(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob)
        self.at("2027-04-30T12:00:00Z")
        self.leave(walk, ann)
        self.assertEqual(self.standing(walk, bob)["status"], "offered")
        self.ok("POST", f"/trips/{walk}/accept", who=bob)
        self.assertEqual(self.standing(walk, bob)["status"], "going")
        self.leave(walk, bob)
        self.assertEqual(self.standing(walk, bob)["status"], "none")

    def test_zero_means_open_until_the_start(self):
        self.config = {}
        (self.data / "config.json").write_text("{}")
        self.open()
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.set_time("2027-05-01T07:59:00Z")
        self.assertEqual(self.join(walk, ann)["status"], "going")


class SignupClosesSettingTest(ClubTest):
    def start_with(self, config):
        (self.data / "config.json").write_text(json.dumps(config))
        self.open()

    def test_bad_values_stop_the_start_with_one_line(self):
        for bad in ["soon", -1, None, True, [1], {"a": 1}]:
            with self.subTest(bad=bad):
                with self.assertRaises(StartupProblem) as caught:
                    self.start_with({"signup_closes_hours": bad})
                self.assertEqual(len(str(caught.exception).splitlines()), 1)

    def test_not_a_finite_number_stops_the_start(self):
        (self.data / "config.json").write_text('{"signup_closes_hours": NaN}')
        with self.assertRaises(StartupProblem):
            self.open()

    def test_good_values_start(self):
        for good in [0, 0.5, 48]:
            self.start_with({"signup_closes_hours": good})
            self.assertEqual(self.office.settings.signup_closes_hours, good)
