"""Sign-ups close at the end of the day before the trip's date."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest


class DayBeforeTest(ClubTest):
    config = {"signup_closes_day_before": True}

    def closes(self, trip, who=1):
        return self.ok("GET", f"/trips/{trip}", who=who)["signup_closes_at"]

    def test_closes_at_club_midnight_and_shows_it(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=1)
        self.assertEqual(self.closes(walk), "2027-04-30T23:00:00Z")
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["signup_closes_at"], "2027-04-30T23:00:00Z")
        self.at("2027-04-30T22:59:00Z")
        self.join(walk, ann)
        self.at("2027-04-30T23:00:00Z")
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=bob)
        self.refused(409, "POST", f"/trips/{walk}/signup", {"guest_name": "Gus"}, who=ann)
        self.leave(walk, ann)
        self.assertEqual(self.standing(walk, ann)["status"], "none")

    def test_the_callers_own_day(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=bob)
        walk = self.trip()
        self.assertEqual(self.closes(walk, ann), "2027-04-30T23:00:00Z")
        self.assertEqual(self.closes(walk, bob), "2027-04-30T18:00:00Z")
        self.at("2027-04-30T20:00:00Z")
        self.join(walk, ann)
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=bob)

    def test_the_earlier_of_hours_and_day_before_applies(self):
        self.config = {"signup_closes_day_before": True, "signup_closes_hours": 48}
        (self.data / "config.json").write_text(json.dumps(self.config))
        self.open()
        walk = self.trip()
        self.assertEqual(self.closes(walk), "2027-04-29T08:00:00Z")
        self.config = {"signup_closes_day_before": True, "signup_closes_hours": 2}
        (self.data / "config.json").write_text(json.dumps(self.config))
        self.open()
        self.assertEqual(self.closes(walk), "2027-04-30T23:00:00Z")

    def test_accepting_an_offer_still_works(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob)
        self.at("2027-05-01T00:30:00Z")
        self.leave(walk, ann)
        self.ok("POST", f"/trips/{walk}/accept", who=bob)
        self.assertEqual(self.standing(walk, bob)["status"], "going")

    def test_bad_values_stop_the_start(self):
        for value in ["true", 1, None, []]:
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"signup_closes_day_before": value}))
                with self.assertRaises(StartupProblem):
                    self.open()


class OffTest(ClubTest):
    def test_default_is_null_and_open(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["signup_closes_at"])
        self.at("2027-05-01T07:00:00Z")
        self.join(walk, ann)


if __name__ == "__main__":
    unittest.main()
