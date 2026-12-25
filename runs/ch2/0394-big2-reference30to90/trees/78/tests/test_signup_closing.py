"""The `signup_closes_hours` and `signup_closes_day_before` settings: when new sign-ups stop."""

import json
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

    def test_day_before_must_be_true_or_false(self):
        for text in ["1", "0", '"true"', "null", "[]"]:
            with self.subTest(value=text):
                (self.data / "config.json").write_text('{"signup_closes_day_before": %s}' % text)
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))


MIDNIGHT = "2027-04-30T23:00:00Z"      # the start of 1 May in London
JUST_BEFORE = "2027-04-30T22:59:59Z"


class DayBeforeTest(ClubTest):
    config = {"signup_closes_day_before": True}

    def closes_at(self, trip, who=1):
        shown = self.ok("GET", f"/trips/{trip}", who=who)["signup_closes_at"]
        listed = self.ok("GET", "/trips", who=who)["trips"][0]["signup_closes_at"]
        self.assertEqual(shown, listed)
        return shown

    def test_closes_as_the_trips_date_begins(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.assertEqual(self.closes_at(trip, ann), MIDNIGHT)
        self.at(JUST_BEFORE)
        self.join(trip, ann)
        self.at(MIDNIGHT)
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=bob)
        self.refused(409, "POST", f"/trips/{trip}/signup", {"member_id": bob})
        self.refused(409, "POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, who=ann)
        self.assertEqual(self.join(trip, ann), {"status": "going"})

    def test_dropping_out_and_accepting_still_work(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.at(MIDNIGHT)
        self.leave(trip, ann)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", who=bob), {"status": "going"})

    def test_the_date_is_the_members_own(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        trip = self.trip()
        self.assertEqual(self.closes_at(trip, ann), "2027-04-30T18:00:00Z")
        self.assertEqual(self.closes_at(trip), MIDNIGHT)
        self.at("2027-04-30T18:00:00Z")
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=ann)
        self.refused(409, "POST", f"/trips/{trip}/signup", {"member_id": ann})

    def test_the_earlier_of_the_two_settings_applies(self):
        for hours, line in ((2, MIDNIGHT), (12, ON_THE_LINE), (1e300, "1000-01-01T00:00:00Z")):
            with self.subTest(hours=hours):
                (self.data / "config.json").write_text(json.dumps(
                    {"signup_closes_day_before": True, "signup_closes_hours": hours}))
                self.open()
                trip = self.trip()
                self.assertEqual(self.ok("GET", f"/trips/{trip}")["signup_closes_at"], line)


class ClosingTimeShownTest(ClubTest):
    def test_null_when_neither_setting_is_on_and_the_line_for_hours(self):
        trip = self.trip()
        self.assertIsNone(self.ok("GET", f"/trips/{trip}")["signup_closes_at"])
        (self.data / "config.json").write_text('{"signup_closes_hours": 12}')
        self.open()
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["signup_closes_at"], ON_THE_LINE)


if __name__ == "__main__":
    unittest.main()
