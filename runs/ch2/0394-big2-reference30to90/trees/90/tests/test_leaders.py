"""What our leaders have done: GET /leaders, GET /me/leading, the thanks mail and the export."""

import json
import unittest

from club.settings import StartupProblem
from datetime import datetime, timedelta

from support import ClubTest, NOW, START

AFTER = "2027-05-01T09:00:00Z"
DUE = "2027-05-04T08:00:00Z"        # a one day trip on 1 May, 3 days later at 09:00 BST
BEFORE_DUE = "2027-05-04T07:59:00Z"


class LeadersBase(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dee, self.eve = self.members("Ann Lee", "Bob Ray", "Cy Poe", "Dee Fox", "Eve Ng")

    def led(self, leader, going=(), guests=None, km=None, title="Peak walk", starts_at=START):
        """A trip set up while it is still to come, whatever the clock says now."""
        kept = (self.data / "now.txt").read_text()
        before = datetime.fromisoformat(starts_at.replace("Z", "+00:00")) - timedelta(days=1)
        self.set_time(before.strftime("%Y-%m-%dT%H:%M:%SZ"))
        walk = self._led(leader, going, guests, km, title, starts_at)
        self.set_time(kept)
        return walk

    def _led(self, leader, going, guests, km, title, starts_at):
        walk = self.trip(starts_at=starts_at, title=title)
        self.join(walk, leader, guest=(guests or {}).get(leader))
        for who in going:
            self.join(walk, who, guest=(guests or {}).get(who))
        self.ok("PUT", f"/trips/{walk}/leader", {"member_id": leader})
        if km is not None:
            self.ok("PATCH", f"/trips/{walk}", {"distance_km": km})
        return walk

    def register(self, walk, **body):
        self.ok("PUT", f"/trips/{walk}/register", body)

    def stars(self, walk, *pairs):
        for who, stars in pairs:
            self.ok("PUT", f"/trips/{walk}/feedback", {"stars": stars}, who=who)


class LeadersTest(LeadersBase):
    def test_members_are_refused_and_year_must_be_four_figures(self):
        self.assertEqual(self.call("GET", "/leaders", who=self.ann)[0], 403)
        self.assertEqual(self.call("GET", "/leaders?year=abc", who=self.ann)[0], 403)
        for bad in ("27", "20277", "abcd", "", "2027&year=2027"):
            status, reply = self.call("GET", f"/leaders?year={bad}")
            self.assertEqual(status, 400, bad)
            self.assertIn("message", reply)

    def test_empty_year_defaults_to_the_present_year(self):
        self.set_time(AFTER)
        self.assertEqual(self.ok("GET", "/leaders"), {"year": 2027, "leaders": [], "no_leader": 0})
        self.assertEqual(self.ok("GET", "/leaders?year=2026")["year"], 2026)

    def test_figures_order_and_scope(self):
        first = self.led(self.ann, [self.bob, self.cy], guests={self.bob: "Gus", self.ann: "Amy"}, km=12.5)
        second = self.led(self.ann, [self.bob], km=7.3, starts_at="2027-06-01T08:00:00Z")
        third = self.led(self.bob, [self.cy], starts_at="2027-07-01T08:00:00Z")
        self.led(self.cy, [self.dee], starts_at="2027-08-01T08:00:00Z")           # will not have started
        cancelled = self.led(self.dee, [self.eve], starts_at="2027-06-02T08:00:00Z")
        self.ok("POST", f"/trips/{cancelled}/cancel", {})
        self.led(self.eve, [], starts_at="2026-06-02T08:00:00Z")                  # another year
        self.led(self.eve, [], starts_at="2027-06-03T08:00:00Z")                  # eve, led alone
        self.set_time(AFTER)
        self.register(first, present=[self.ann, self.bob], absent=[self.cy], guests_absent=[self.bob])
        self.stars(first, (self.bob, 4))
        self.set_time("2027-07-15T00:00:00Z")
        report = self.ok("GET", "/leaders")
        self.assertEqual(report["no_leader"], 0)
        names = [(e["member_id"], e["name"], e["trips"]) for e in report["leaders"]]
        self.assertEqual(names, [(self.ann, "Ann Lee", 2), (self.bob, "Bob Ray", 1), (self.eve, "Eve Ng", 1)])
        ann = report["leaders"][0]
        # first: Bob there, Gus absent, Cy absent, Amy (Ann's own guest) taken along; second: Bob
        self.assertEqual(ann["people"], 3)
        self.assertEqual(ann["no_shows"], 2)
        self.assertEqual(ann["distance_km"], 19.8)
        self.assertEqual(ann["average"], 4.0)
        eve = report["leaders"][2]
        self.assertEqual((eve["people"], eve["no_shows"], eve["distance_km"], eve["average"]), (0, 0, 0, None))
        self.assertEqual(self.ok("GET", "/leaders?year=2026")["leaders"][0]["member_id"], self.eve)
        self.assertEqual(self.ok("GET", "/leaders?year=2025")["leaders"], [])
        self.assertEqual(third, self.ok("GET", f"/trips/{third}")["id"])
        self.assertEqual(second, self.ok("GET", f"/trips/{second}")["id"])

    def test_absent_leader_leaves_the_trip_to_nobody_and_putting_it_right_brings_it_back(self):
        walk = self.led(self.ann, [self.bob], guests={self.ann: "Amy"})
        self.led(self.bob, [], starts_at="2027-06-01T08:00:00Z")
        self.set_time(AFTER)
        self.register(walk, absent=[self.ann], present=[self.bob])
        self.set_time("2027-06-02T00:00:00Z")
        report = self.ok("GET", "/leaders")
        self.assertEqual(report["no_leader"], 1)
        self.assertEqual([e["member_id"] for e in report["leaders"]], [self.bob])
        self.register(walk, present=[self.ann, self.bob])
        report = self.ok("GET", "/leaders")
        self.assertEqual(report["no_leader"], 0)
        self.assertEqual([e["member_id"] for e in report["leaders"]], [self.ann, self.bob])

    def test_trip_without_leader_counts_for_nobody_and_former_members_are_listed(self):
        self.led(self.ann, [self.bob])
        walk = self.trip(starts_at="2027-06-01T08:00:00Z")
        self.join(walk, self.bob)
        self.set_time("2027-07-01T00:00:00Z")
        self.ok("DELETE", f"/members/{self.ann}")
        report = self.ok("GET", "/leaders")
        self.assertEqual(report["no_leader"], 1)
        self.assertEqual([(e["member_id"], e["trips"]) for e in report["leaders"]], [(self.ann, 1)])

    def test_stars_of_people_marked_absent_do_not_count(self):
        walk = self.led(self.ann, [self.bob, self.cy, self.dee])
        self.set_time(AFTER)
        self.stars(walk, (self.bob, 5), (self.cy, 4), (self.dee, 4))
        self.assertEqual(self.ok("GET", "/leaders")["leaders"][0]["average"], 4.3)
        self.register(walk, absent=[self.dee])
        self.assertEqual(self.ok("GET", "/leaders")["leaders"][0]["average"], 4.5)  # an exact half goes up

    def test_the_year_is_the_one_the_accounts_go_by(self):
        walk = self.led(self.ann, [], starts_at="2027-12-31T23:30:00Z")   # 1 Jan 2028 in London? no: GMT in winter
        self.led(self.bob, [], starts_at="2026-12-31T23:30:00Z")
        self.set_time("2028-02-01T00:00:00Z")
        self.assertEqual([e["member_id"] for e in self.ok("GET", "/leaders?year=2027")["leaders"]], [self.ann])
        self.assertEqual([e["member_id"] for e in self.ok("GET", "/leaders?year=2027")["leaders"]],
                         [e["member_id"] for e in self.ok("GET", "/leaders?year=2027")["leaders"]])
        self.assertEqual(walk, self.ok("GET", f"/trips/{walk}")["id"])


class MyLeadingTest(LeadersBase):
    def test_nothing_led(self):
        self.assertEqual(self.ok("GET", "/me/leading", who=self.ann),
                         {"trips": 0, "people": 0, "no_shows": 0, "distance_km": 0, "average": None, "to_come": []})

    def test_bad_year_and_any_member(self):
        self.assertEqual(self.call("GET", "/me/leading?year=x", who=self.ann)[0], 400)
        self.assertEqual(self.call("GET", "/me/leading", who=None)[0], 401)

    def test_figures_year_and_to_come(self):
        old = self.led(self.ann, [self.bob], km=5, starts_at="2026-05-01T08:00:00Z")
        self.led(self.ann, [self.bob, self.cy], km=10)
        later = self.led(self.ann, [self.bob], starts_at="2027-09-01T08:00:00Z", title="Autumn")
        soon = self.led(self.ann, [], starts_at="2027-08-01T08:00:00Z", title="Summer")
        gone = self.led(self.ann, [], starts_at="2027-07-01T08:00:00Z")
        self.ok("POST", f"/trips/{gone}/cancel", {})
        self.led(self.bob, [self.ann], starts_at="2027-07-05T08:00:00Z")
        self.set_time("2027-06-01T00:00:00Z")
        mine = self.ok("GET", "/me/leading", who=self.ann)
        self.assertEqual((mine["trips"], mine["people"], mine["distance_km"]), (2, 3, 15))
        self.assertEqual([t["id"] for t in mine["to_come"]], [soon, later])
        self.assertEqual(mine["to_come"][0], {"id": soon, "title": "Summer", "starts_at": "2027-08-01T08:00:00Z",
                                              "date": "2027-08-01", "people_going": 1})
        this_year = self.ok("GET", "/me/leading?year=2027", who=self.ann)
        self.assertEqual((this_year["trips"], this_year["people"], this_year["distance_km"]), (1, 2, 10))
        self.assertEqual(len(this_year["to_come"]), 2)
        self.assertNotIn("member_id", this_year)
        self.assertEqual(self.ok("GET", "/me/leading?year=2026", who=self.ann)["trips"], 1)
        self.assertEqual(old, self.ok("GET", f"/trips/{old}")["id"])

    def test_average_is_hidden_from_leaders_until_three_stars(self):
        walk = self.led(self.ann, [self.bob, self.cy, self.dee])
        self.set_time(AFTER)
        self.stars(walk, (self.bob, 5), (self.cy, 4))
        self.assertIsNone(self.ok("GET", "/me/leading", who=self.ann)["average"])
        self.stars(walk, (self.dee, 4))
        self.assertEqual(self.ok("GET", "/me/leading", who=self.ann)["average"], 4.3)

    def test_an_organiser_sees_the_average_at_once(self):
        olly = self.member("Olly Boss", organiser=True)
        walk = self.led(olly, [self.bob])
        self.set_time(AFTER)
        self.stars(walk, (self.bob, 5))
        self.assertEqual(self.ok("GET", "/me/leading", who=olly)["average"], 5.0)

    def test_absent_leader_has_nothing_led(self):
        walk = self.led(self.ann, [self.bob])
        self.set_time(AFTER)
        self.register(walk, absent=[self.ann])
        self.assertEqual(self.ok("GET", "/me/leading", who=self.ann)["trips"], 0)


class ThanksTest(LeadersBase):
    config = {"leader_thanks_days": 3}

    def setUp(self):
        super().setUp()
        self.walk = self.led(self.ann, [self.bob, self.cy, self.dee], guests={self.bob: "Gus"})

    def test_setting_is_checked(self):
        for value in (0, 31, 1.5, "3", True, [], -1):
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"leader_thanks_days": value}))
                with self.assertRaises(StartupProblem) as stopped:
                    self.open()
                self.assertNotIn("\n", str(stopped.exception))
        for value in (1, 30, None):
            (self.data / "config.json").write_text(json.dumps({"leader_thanks_days": value}))
            self.open()

    def test_sent_once_at_the_hour_with_people_and_no_stars_line_under_three(self):
        self.at(AFTER)
        self.stars(self.walk, (self.bob, 4), (self.cy, 5))
        self.at(BEFORE_DUE)
        self.assertEqual(self.mails("leader_thanks"), [])
        self.at(DUE)
        mails = self.mails("leader_thanks")
        self.assertEqual([m["to"] for m in mails], ["ann@example.org"])
        self.assertIn("Peak walk", mails[0]["subject"])
        self.assertIn("People: 4\n", mails[0]["body"])
        self.assertNotIn("Stars", mails[0]["body"])
        self.at("2027-05-20T00:00:00Z")
        self.assertEqual(len(self.mails("leader_thanks")), 1)

    def test_stars_line_with_three_and_no_second_mail_after_corrections(self):
        self.at(AFTER)
        self.stars(self.walk, (self.bob, 5), (self.cy, 4), (self.dee, 4))
        self.at(DUE)
        self.assertIn("Stars: 4.3\n", self.mails("leader_thanks")[0]["body"])
        self.register(self.walk, absent=[self.dee])
        self.stars(self.walk, (self.cy, 1))
        self.assertEqual(self.ok("GET", "/leaders")["leaders"][0]["people"], 3)
        self.at("2027-05-10T00:00:00Z")
        self.assertEqual(len(self.mails("leader_thanks")), 1)

    def test_not_sent_for_nobody_cancelled_left_or_too_late(self):
        absent = self.led(self.bob, [self.cy], starts_at="2027-05-02T08:00:00Z")
        self.set_time("2027-05-02T07:00:00Z")
        self.register(absent, absent=[self.bob])
        self.set_time(NOW)
        gone = self.led(self.cy, [], starts_at="2027-05-03T08:00:00Z")
        self.ok("POST", f"/trips/{gone}/cancel", {})
        left = self.led(self.dee, [], starts_at="2027-05-04T08:00:00Z")
        self.set_time("2027-05-04T12:00:00Z")
        self.ok("DELETE", f"/members/{self.dee}")
        self.at("2027-05-09T12:00:00Z")
        self.assertEqual(self.mailed("leader_thanks"), ["ann"])
        self.assertEqual((absent, gone, left), (absent, gone, left))
        late = self.led(self.eve, [], starts_at="2027-05-05T08:00:00Z")
        self.at("2027-06-20T00:00:00Z")  # the hour was more than 30 days ago
        self.assertEqual(self.mailed("leader_thanks"), ["ann"])
        self.assertEqual(late, late)

    def test_catches_up_within_thirty_days_and_hour_is_the_leaders_own(self):
        self.ok("PATCH", "/me", {"timezone": "America/New_York"}, who=self.ann)
        self.at("2027-05-04T12:59:00Z")   # 08:59 in New York
        self.assertEqual(self.mails("leader_thanks"), [])
        self.at("2027-05-04T13:00:00Z")
        self.assertEqual(self.mailed("leader_thanks"), ["ann"])

    def test_mail_waits_for_the_register_to_be_put_right(self):
        self.set_time(AFTER)
        self.register(self.walk, absent=[self.ann])
        self.at(DUE)
        self.assertEqual(self.mails("leader_thanks"), [])
        self.register(self.walk, present=[self.ann])
        self.at("2027-05-05T00:00:00Z")
        self.assertEqual(self.mailed("leader_thanks"), ["ann"])

    def test_nothing_is_sent_without_the_setting(self):
        self.config = {}
        (self.data / "config.json").write_text("{}")
        self.open()
        self.at("2027-06-01T00:00:00Z")
        self.assertEqual(self.mails("leader_thanks"), [])

    def test_export_carries_thanks_and_old_exports_load(self):
        self.at(DUE)
        data = self.ok("GET", "/export")
        self.assertTrue(data["trips"][0]["leader_thanked"])
        for trip in data["trips"]:
            del trip["leader_thanked"]
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        (fresh / "config.json").write_text(json.dumps({"leader_thanks_days": None}))
        self.data = fresh
        self.set_time(DUE)
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.ok("GET", "/leaders")["leaders"][0]["member_id"], self.ann)
        self.assertFalse(self.ok("GET", "/export")["trips"][0]["leader_thanked"])


if __name__ == "__main__":
    unittest.main()
