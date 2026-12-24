"""Change 16: sign-ups close the day before."""

import json

from club.settings import StartupProblem
from support import ClubTest

TRIP = "2027-05-01T03:00:00Z"   # 04:00 in London on 1 May; 09:00 in Bishkek; 21:00 on 30 April in Roatan


class DayBeforeTest(ClubTest):
    config = {"signup_closes_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.cat)
        self.walk = self.trip(starts_at=TRIP)

    def closes(self, who):
        return self.ok("GET", f"/trips/{self.walk}", who=who)["signup_closes_at"]

    def test_closing_time_is_the_start_of_the_trips_date_where_the_member_is(self):
        self.assertEqual(self.closes(self.ann), "2027-04-30T23:00:00Z")   # midnight London (BST)
        self.assertEqual(self.closes(self.bob), "2027-04-30T18:00:00Z")   # midnight Bishkek
        self.assertEqual(self.closes(self.cat), "2027-04-30T06:00:00Z")   # midnight on 30 April in Roatan
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["signup_closes_at"], "2027-04-30T23:00:00Z")

    def test_signup_is_refused_from_that_moment(self):
        self.set_time("2027-04-30T22:59:59Z")
        self.assertEqual(self.join(self.walk, self.ann)["status"], "going")
        self.set_time("2027-04-30T18:00:00Z")
        self.assertTrue(self.refused(409, "POST", f"/trips/{self.walk}/signup", {}, who=self.bob))
        self.set_time("2027-04-30T23:00:00Z")
        self.refused(409, "POST", f"/trips/{self.walk}/signup", {}, who=self.cat)

    def test_dropping_out_and_accepting_still_work(self):
        walk = self.trip(places=1, starts_at=TRIP)
        self.join(walk, self.ann)
        self.join(walk, self.cat)
        self.set_time("2027-04-30T23:30:00Z")
        self.leave(walk, self.ann)
        self.assertEqual(self.standing(walk, self.cat)["status"], "offered")
        self.assertEqual(self.ok("POST", f"/trips/{walk}/accept", who=self.cat)["status"], "going")

    def test_the_earlier_of_the_two_settings_applies(self):
        (self.data / "config.json").write_text(json.dumps({"signup_closes_day_before": True,
                                                           "signup_closes_hours": 48}))
        self.open()
        self.assertEqual(self.closes(self.ann), "2027-04-29T03:00:00Z")
        self.set_time("2027-04-29T03:00:01Z")
        self.refused(409, "POST", f"/trips/{self.walk}/signup", {}, who=self.ann)
        (self.data / "config.json").write_text(json.dumps({"signup_closes_day_before": True,
                                                           "signup_closes_hours": 1}))
        self.open()
        self.assertEqual(self.closes(self.ann), "2027-04-30T23:00:00Z")

    def test_hours_alone_still_works_and_reports_its_time(self):
        (self.data / "config.json").write_text(json.dumps({"signup_closes_hours": 12}))
        self.open()
        self.assertEqual(self.closes(self.ann), "2027-04-30T15:00:00Z")
        self.set_time("2027-04-30T15:00:00Z")
        self.assertEqual(self.join(self.walk, self.ann)["status"], "going")
        self.set_time("2027-04-30T15:00:01Z")
        self.refused(409, "POST", f"/trips/{self.walk}/signup", {}, who=self.bob)

    def test_nothing_set_means_null_and_nothing_changes(self):
        (self.data / "config.json").write_text("{}")
        self.open()
        self.assertIsNone(self.closes(self.ann))
        self.set_time("2027-05-01T02:59:00Z")
        self.assertEqual(self.join(self.walk, self.ann)["status"], "going")

    def test_bad_values_stop_the_server(self):
        for bad in ["yes", 1, None, []]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"signup_closes_day_before": bad}))
                with self.assertRaises(StartupProblem):
                    self.open()
