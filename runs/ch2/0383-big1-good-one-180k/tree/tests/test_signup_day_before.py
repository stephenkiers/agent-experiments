"""Sign-ups that close the day before the trip."""

import json

from club.settings import StartupProblem
from support import ClubTest

# The trip is on 2027-05-01 08:00Z: 09:00 in London (BST), so the day before ends 2027-04-30T23:00Z.


class DayBeforeTest(ClubTest):
    config = {"signup_closes_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()

    def closes(self, who=1, trip=None):
        return self.ok("GET", f"/trips/{trip or self.walk}", who=who)["signup_closes_at"]

    def test_closes_at_the_end_of_the_day_before_club_time(self):
        self.assertEqual(self.closes(), "2027-04-30T23:00:00Z")
        listed = self.ok("GET", "/trips")["trips"][0]
        self.assertEqual(listed["signup_closes_at"], "2027-04-30T23:00:00Z")
        self.at("2027-04-30T23:00:00Z")
        self.join(self.walk, self.ann)
        self.at("2027-04-30T23:00:01Z")
        self.refused(409, "POST", f"/trips/{self.walk}/signup", {}, who=self.bob)

    def test_the_members_own_zone_decides_the_day(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)     # 14:00 on the 1st there
        self.assertEqual(self.closes(self.bob), "2027-04-30T18:00:00Z")
        self.at("2027-04-30T18:00:01Z")
        self.refused(409, "POST", f"/trips/{self.walk}/signup", {}, who=self.bob)
        self.join(self.walk, self.ann)

    def test_dropping_out_and_accepting_still_work(self):
        self.join(self.walk, self.ann)
        self.at("2027-04-30T23:30:00Z")
        self.leave(self.walk, self.ann)

    def test_guest_cannot_be_added_after_closing(self):
        self.join(self.walk, self.ann)
        self.at("2027-04-30T23:30:00Z")
        self.refused(409, "POST", f"/trips/{self.walk}/signup", {"guest_name": "Gus"}, who=self.ann)
        self.join(self.walk, self.ann)

    def test_the_earlier_of_the_two_settings_applies(self):
        self.config = {"signup_closes_day_before": True, "signup_closes_hours": 48}
        self.setUp()
        self.assertEqual(self.closes(), "2027-04-29T08:00:00Z")
        self.config = {"signup_closes_day_before": True, "signup_closes_hours": 2}
        self.setUp()
        self.assertEqual(self.closes(), "2027-04-30T23:00:00Z")

    def test_hours_alone_and_neither(self):
        self.config = {"signup_closes_hours": 2}
        self.setUp()
        self.assertEqual(self.closes(), "2027-05-01T06:00:00Z")
        self.config = {}
        self.setUp()
        self.assertIsNone(self.closes())
        self.at("2027-05-01T07:59:00Z")
        self.join(self.walk, self.ann)

    def test_bad_values_stop_the_start(self):
        for bad in ["true", 1, None, []]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"signup_closes_day_before": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))
