"""The `signup_closes_hours` setting: no new sign-ups shortly before a trip starts."""

import unittest

from support import LATE, NOW, START, ClubTest

from club.settings import StartupProblem

ON_THE_LINE = "2027-04-30T20:00:00Z"    # exactly 12 hours before
CLOSED = "2027-04-30T20:00:01Z"


class SignupClosingTest(ClubTest):
    config = {"signup_closes_hours": 12}

    def test_sign_up_is_allowed_until_the_line_and_refused_after_it(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.trip()
        self.at(ON_THE_LINE)
        self.assertEqual(self.join(trip, ann), {"status": "going"})
        self.at(CLOSED)
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=bob)
        self.refused(409, "POST", f"/trips/{trip}/signup", {"member_id": cat})  # organisers too
        self.assertEqual(self.standing(trip, bob), {"status": "none"})

    def test_existing_booking_may_repeat_but_not_add_a_guest(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.join(trip, ann)
        self.at(CLOSED)
        self.assertEqual(self.join(trip, ann), {"status": "going"})
        self.refused(409, "POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, who=ann)

    def test_dropping_out_and_accepting_still_work(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.at(CLOSED)
        self.leave(trip, ann)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", who=bob), {"status": "going"})


class SignupOpenByDefaultTest(ClubTest):
    def test_sign_up_stays_open_until_the_start(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.at(LATE)
        self.assertEqual(self.join(trip, ann), {"status": "going"})


class SignupClosingSettingTest(ClubTest):
    def test_bad_values_stop_the_start(self):
        for text in ["-1", '"12"', "true", "null", "NaN", "Infinity"]:
            with self.subTest(value=text):
                (self.data / "config.json").write_text('{"signup_closes_hours": %s}' % text)
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))

    def test_a_very_large_value_closes_sign_ups_at_once(self):
        (self.data / "config.json").write_text('{"signup_closes_hours": 1e300}')
        self.open()
        ann = self.member("Ann Lee")
        trip = self.trip(starts_at=START)
        self.set_time(NOW)
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=ann)


if __name__ == "__main__":
    unittest.main()
