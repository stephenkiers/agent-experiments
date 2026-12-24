import json

from club.settings import StartupProblem
from support import ClubTest, LATE

CLOSED_AT = "2027-04-29T08:00:00Z"   # 48 hours before START
JUST_BEFORE = "2027-04-29T07:59:00Z"
AFTER_CLOSING = "2027-04-29T08:01:00Z"


class SignupClosesTest(ClubTest):
    config = {"signup_closes_hours": 48}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def test_open_until_the_cut_off(self):
        walk = self.trip()
        self.set_time(JUST_BEFORE)
        self.assertEqual(self.join(walk, self.ann)["status"], "going")

    def test_refused_after_the_cut_off(self):
        walk = self.trip()
        self.set_time(AFTER_CLOSING)
        message = self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.ann)
        self.assertTrue(message)
        self.assertEqual(self.standing(walk, self.ann)["status"], "none")

    def test_adding_a_guest_is_refused_but_booking_stays(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.set_time(AFTER_CLOSING)
        self.refused(409, "POST", f"/trips/{walk}/signup", {"guest_name": "Gus"}, who=self.ann)
        self.assertEqual(self.standing(walk, self.ann)["status"], "going")

    def test_dropping_out_still_works(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.set_time(AFTER_CLOSING)
        self.leave(walk, self.ann)
        self.assertEqual(self.standing(walk, self.ann)["status"], "none")

    def test_accepting_an_offered_place_still_works(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.at(LATE)   # signing up has closed, and a freed place is offered to the waiting
        self.leave(walk, self.ann)
        self.assertEqual(self.standing(walk, self.bob)["status"], "offered")
        self.ok("POST", f"/trips/{walk}/accept", who=self.bob)
        self.assertEqual(self.standing(walk, self.bob)["status"], "going")

    def test_started_trip_keeps_its_own_refusal(self):
        walk = self.trip()
        self.set_time("2027-05-02T08:00:00Z")
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.ann)


class DefaultTest(ClubTest):
    def test_default_keeps_signups_open_until_the_start(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.set_time("2027-05-01T07:59:00Z")
        self.assertEqual(self.join(walk, ann)["status"], "going")

    def test_zero_keeps_signups_open(self):
        (self.data / "config.json").write_text(json.dumps({"signup_closes_hours": 0}))
        self.open()
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.set_time("2027-05-01T07:59:00Z")
        self.assertEqual(self.join(walk, ann)["status"], "going")


class BadSettingTest(ClubTest):
    def test_bad_values_stop_the_server_with_one_line(self):
        for text in ('"soon"', "-1", "true", "null", "NaN", "[1]"):
            with self.subTest(value=text):
                (self.data / "config.json").write_text('{"signup_closes_hours": %s}' % text)
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))
                self.assertIn("signup closes hours", str(caught.exception))

    def test_fractions_are_fine(self):
        (self.data / "config.json").write_text('{"signup_closes_hours": 1.5}')
        self.open()


DAY_BEFORE_END = "2027-04-30T23:00:00Z"   # midnight starting 1 May in London (BST)


class DayBeforeTest(ClubTest):
    config = {"signup_closes_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")

    def test_open_until_the_end_of_the_day_before(self):
        walk = self.trip()
        self.set_time("2027-04-30T22:59:00Z")
        self.assertEqual(self.join(walk, self.ann)["status"], "going")

    def test_refused_on_the_day_itself(self):
        walk = self.trip()
        self.set_time("2027-04-30T23:01:00Z")
        self.assertTrue(self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.ann))

    def test_guest_refused_dropping_out_allowed(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.set_time("2027-04-30T23:01:00Z")
        self.refused(409, "POST", f"/trips/{walk}/signup", {"guest_name": "Gus"}, who=self.ann)
        self.leave(walk, self.ann)
        self.assertEqual(self.standing(walk, self.ann)["status"], "none")

    def test_accepting_an_offered_place_still_works(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.at(LATE)
        self.leave(walk, self.ann)
        self.ok("POST", f"/trips/{walk}/accept", who=self.bob)
        self.assertEqual(self.standing(walk, self.bob)["status"], "going")

    def test_closing_time_is_shown(self):
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=self.ann)["signup_closes_at"], DAY_BEFORE_END)
        listed = self.ok("GET", "/trips", who=self.ann)["trips"]
        self.assertEqual(listed[0]["signup_closes_at"], DAY_BEFORE_END)


class DayBeforeWithHoursTest(ClubTest):
    config = {"signup_closes_day_before": True, "signup_closes_hours": 48}

    def test_the_earlier_one_applies(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=ann)["signup_closes_at"], CLOSED_AT)
        self.set_time(AFTER_CLOSING)
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=ann)


class DayBeforeOffTest(ClubTest):
    def test_default_has_null_closing_time(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.assertIsNone(self.ok("GET", f"/trips/{walk}", who=ann)["signup_closes_at"])
        self.assertIsNone(self.ok("GET", "/trips", who=ann)["trips"][0]["signup_closes_at"])
        self.set_time("2027-05-01T07:59:00Z")
        self.assertEqual(self.join(walk, ann)["status"], "going")

    def test_hours_alone_is_shown(self):
        (self.data / "config.json").write_text('{"signup_closes_hours": 48}')
        self.open()
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=ann)["signup_closes_at"], CLOSED_AT)

    def test_bad_values_stop_the_server(self):
        for text in ('"yes"', "1", "null", "[]"):
            with self.subTest(value=text):
                (self.data / "config.json").write_text('{"signup_closes_day_before": %s}' % text)
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))
