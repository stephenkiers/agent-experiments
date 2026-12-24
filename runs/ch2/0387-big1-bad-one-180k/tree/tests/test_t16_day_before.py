"""Ticket 16: sign-ups close at the end of the day before."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest


class DayBeforeTest(ClubTest):
    config = {"signup_closes_day_before": True}

    def signup(self, walk, who, status=200):
        return self.call("POST", f"/trips/{walk}/signup", {}, who=who)[0]

    def test_london_trip_closes_at_midnight_local(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()   # 1 May 09:00 in London
        self.at("2027-04-30T22:59:00Z")
        self.join(walk, ann)
        self.at("2027-04-30T23:01:00Z")
        self.assertIn("closed", self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=bob))
        self.assertEqual(self.standing(walk, bob)["status"], "none")

    def test_closing_time_is_in_trip_views(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=ann)["signup_closes_at"], "2027-04-30T23:00:00Z")
        listed = self.ok("GET", "/trips", who=ann)["trips"][0]
        self.assertEqual(listed["signup_closes_at"], "2027-04-30T23:00:00Z")

    def test_members_own_zone_decides_the_day(self):
        far = self.member("Far Away", timezone="Asia/Bishkek")      # 14:00 on 1 May there
        west = self.member("West Away", timezone="America/Tegucigalpa")  # 02:00 on 1 May there
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=far)["signup_closes_at"], "2027-04-30T18:00:00Z")
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=west)["signup_closes_at"], "2027-05-01T06:00:00Z")
        self.at("2027-04-30T19:00:00Z")
        self.assertEqual(self.signup(walk, far), 409)
        self.assertEqual(self.signup(walk, west), 200)

    def test_dropping_out_and_accepting_still_work(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob)
        self.at("2027-04-30T23:30:00Z")
        self.leave(walk, ann)
        self.assertEqual(self.standing(walk, bob)["status"], "offered")
        self.ok("POST", f"/trips/{walk}/accept", who=bob)
        self.assertEqual(self.standing(walk, bob)["status"], "going")

    def test_guest_cannot_be_added_after_close(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        self.at("2027-04-30T23:30:00Z")
        self.refused(409, "POST", f"/trips/{walk}/signup", {"guest_name": "G"}, who=ann)


class WithHoursTest(ClubTest):
    config = {"signup_closes_day_before": True, "signup_closes_hours": 48}

    def test_the_earlier_one_applies(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=ann)["signup_closes_at"], "2027-04-29T08:00:00Z")
        self.at("2027-04-29T09:00:00Z")
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=ann)


class HoursOnlyTest(ClubTest):
    config = {"signup_closes_hours": 24}

    def test_hours_alone_reports_its_time(self):
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["signup_closes_at"], "2027-04-30T08:00:00Z")


class OffTest(ClubTest):
    def test_null_when_neither_is_on_and_signup_works_late(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["signup_closes_at"])
        self.assertIsNone(self.ok("GET", "/trips")["trips"][0]["signup_closes_at"])
        self.at("2027-04-30T23:30:00Z")
        self.join(walk, ann)


class BadSettingTest(ClubTest):
    def test_bad_values_stop_the_start(self):
        for bad in ("yes", 1, 0, None, [True]):
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"signup_closes_day_before": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
