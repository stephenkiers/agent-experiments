"""Change 16: sign-ups close the day before."""

import json

from club.settings import StartupProblem
from support import ClubTest


class CloseDayBeforeTest(ClubTest):
    config = {"signup_closes_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def test_open_until_the_end_of_the_day_before_in_club_time(self):
        walk = self.trip()                       # Saturday 1 May, 09:00 London (08:00Z)
        self.set_time("2027-04-30T22:59:59Z")    # 23:59:59 on the Friday in London
        self.assertEqual(self.join(walk, self.ann)["status"], "going")
        self.set_time("2027-04-30T23:00:00Z")    # midnight: Saturday has begun
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.bob)
        self.assertEqual(self.standing(walk, self.bob)["status"], "none")

    def test_the_date_is_where_the_member_is(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)        # UTC+6
        walk = self.trip()                       # 14:00 on 1 May in Bishkek
        self.set_time("2027-04-30T18:00:00Z")    # midnight, 1 May in Bishkek
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.bob)
        self.assertEqual(self.join(walk, self.ann)["status"], "going")             # still Friday in London
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=self.bob)["signup_closes_at"], "2027-04-30T18:00:00Z")
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=self.ann)["signup_closes_at"], "2027-04-30T23:00:00Z")

    def test_a_trip_that_is_the_day_before_where_the_member_is(self):
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.cat)  # UTC-6
        walk = self.trip(starts_at="2027-05-01T03:00:00Z")   # 21:00 on 30 April there
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=self.cat)["signup_closes_at"], "2027-04-30T06:00:00Z")
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=self.ann)["signup_closes_at"], "2027-04-30T23:00:00Z")

    def test_dropping_out_and_accepting_still_work(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.at("2027-04-30T23:30:00Z")
        self.leave(walk, self.ann)
        self.assertEqual(self.standing(walk, self.bob)["status"], "offered")
        self.ok("POST", f"/trips/{walk}/accept", who=self.bob)
        self.leave(walk, self.bob)

    def test_listing_shows_it_too(self):
        self.trip()
        self.assertEqual(self.ok("GET", "/trips")["trips"][0]["signup_closes_at"], "2027-04-30T23:00:00Z")


class CloseWhicheverFirstTest(ClubTest):
    config = {"signup_closes_day_before": True, "signup_closes_hours": 48}

    def test_the_earlier_closing_applies(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()                                     # starts 2027-05-01T08:00Z
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["signup_closes_at"], "2027-04-29T08:00:00Z")
        self.set_time("2027-04-29T08:00:00Z")
        self.assertEqual(self.join(walk, ann)["status"], "going")
        self.set_time("2027-04-29T08:00:01Z")
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=bob)

    def test_when_the_day_comes_first(self):
        self.config = {"signup_closes_day_before": True, "signup_closes_hours": 2}
        (self.data / "config.json").write_text(json.dumps(self.config))
        self.open()
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["signup_closes_at"], "2027-04-30T23:00:00Z")


class OnlyHoursTest(ClubTest):
    config = {"signup_closes_hours": 24}

    def test_what_hours_alone_promised_still_holds(self):
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["signup_closes_at"], "2027-04-30T08:00:00Z")
        ann = self.member("Ann Lee")
        self.set_time("2027-04-30T20:00:00Z")      # the same day: only the hours rule applies
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=ann)


class NeitherTest(ClubTest):
    def test_null_when_neither_is_on(self):
        walk = self.trip()
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["signup_closes_at"])
        self.assertIsNone(self.ok("GET", "/trips")["trips"][0]["signup_closes_at"])
        ann = self.member("Ann Lee")
        self.set_time("2027-05-01T07:59:00Z")
        self.assertEqual(self.join(walk, ann)["status"], "going")

    def test_other_values_stop_the_start(self):
        for bad in ["yes", 1, 0, None]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"signup_closes_day_before": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertEqual(len(str(caught.exception).splitlines()), 1)
