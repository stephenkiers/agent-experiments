"""What our leaders have done, and thanking them."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest


class LeadersTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Day", "Dan Fox")
        self.one = self.make("2027-05-01T08:00:00Z", "One", distance_km=10.5)
        for who, guest in ((self.ann, None), (self.bob, "Gus"), (self.cat, None), (self.dan, None)):
            self.join(self.one, who, guest)
        self.ok("PUT", f"/trips/{self.one}/leader", {"member_id": self.ann})
        self.two = self.make("2027-05-08T08:00:00Z", "Two", distance_km=4)
        self.join(self.two, self.bob)
        self.join(self.two, self.ann)
        self.ok("PUT", f"/trips/{self.two}/leader", {"member_id": self.bob})
        self.three = self.make("2027-05-15T08:00:00Z", "Three")
        self.cancelled = self.make("2027-05-16T08:00:00Z", "Four")
        self.ok("POST", f"/trips/{self.cancelled}/cancel", {})
        self.set_time("2027-05-01T09:00:00Z")
        self.ok("PUT", f"/trips/{self.one}/register",
                {"present": [self.ann, self.bob, self.cat], "absent": [self.dan], "guests_absent": [self.bob]})
        for who, stars in ((self.bob, 5), (self.cat, 4)):
            self.ok("PUT", f"/trips/{self.one}/feedback", {"stars": stars}, who=who)
        self.set_time("2027-05-20T09:00:00Z")

    def make(self, start, title, **extra):
        return self.ok("POST", "/trips", {"title": title, "starts_at": start, "places": 10, **extra})["id"]

    def test_leaders(self):
        got = self.ok("GET", "/leaders?year=2027")
        self.assertEqual(got["year"], 2027)
        self.assertEqual(got["no_leader"], 1)
        self.assertEqual(got["leaders"], [
            {"member_id": self.ann, "name": "Ann Lee", "trips": 1, "people": 2, "no_shows": 2,
             "distance_km": 10.5, "average": 4.5},
            {"member_id": self.bob, "name": "Bob Ray", "trips": 1, "people": 1, "no_shows": 0,
             "distance_km": 4, "average": None}])

    def test_default_year_and_other_year(self):
        self.assertEqual(self.ok("GET", "/leaders")["year"], 2027)
        self.assertEqual(self.ok("GET", "/leaders")["no_leader"], 1)
        self.assertEqual(self.ok("GET", "/leaders?year=2026"),
                         {"year": 2026, "leaders": [], "no_leader": 0})

    def test_refusals(self):
        self.refused(403, "GET", "/leaders", who=self.ann)
        for bad in ("27", "20277", "abcd", "2027x"):
            self.refused(400, "GET", f"/leaders?year={bad}")

    def test_absent_leader_belongs_to_nobody(self):
        self.ok("PUT", f"/trips/{self.one}/register", {"present": [self.bob, self.cat], "absent": [self.ann]})
        got = self.ok("GET", "/leaders?year=2027")
        self.assertEqual(got["no_leader"], 2)
        self.assertEqual([row["member_id"] for row in got["leaders"]], [self.bob])

    def test_me_leading(self):
        later = self.make("2027-06-01T08:00:00Z", "Later")
        self.join(later, self.ann)
        self.ok("PUT", f"/trips/{later}/leader", {"member_id": self.ann})
        mine = self.ok("GET", "/me/leading", who=self.ann)
        self.assertEqual({k: v for k, v in mine.items() if k != "to_come"}, {
            "trips": 1, "people": 2, "no_shows": 2, "distance_km": 10.5, "average": None})
        self.assertEqual(mine["to_come"], [{"id": later, "title": "Later", "starts_at": "2027-06-01T08:00:00Z",
                                             "date": "2027-06-01", "people_going": 1}])
        self.assertEqual(self.ok("GET", "/me/leading?year=2026", who=self.ann)["trips"], 0)
        nothing = self.ok("GET", "/me/leading", who=self.cat)
        self.assertEqual(nothing, {"trips": 0, "people": 0, "no_shows": 0, "distance_km": 0, "average": None,
                                   "to_come": []})
        self.refused(400, "GET", "/me/leading?year=99", who=self.ann)

    def test_organiser_sees_average_of_few_stars(self):
        self.office.record.member(self.ann).organiser = True
        self.assertEqual(self.ok("GET", "/me/leading", who=self.ann)["average"], 4.5)


class ThanksTest(ClubTest):
    config = {"leader_thanks_days": 2}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Day", "Dan Fox")
        self.walk = self.ok("POST", "/trips", {"title": "Peak", "starts_at": "2027-05-01T08:00:00Z",
                                                "places": 10})["id"]
        for who in (self.ann, self.bob, self.cat, self.dan):
            self.join(self.walk, who)
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})

    def rate(self, stars):
        self.at("2027-05-01T09:00:00Z")
        for who, count in zip((self.bob, self.cat, self.dan), stars):
            self.ok("PUT", f"/trips/{self.walk}/feedback", {"stars": count}, who=who)

    def test_sent_once_at_the_hour(self):
        self.rate((5, 4, 4))
        self.at("2027-05-03T07:59:00Z")  # 09:00 in London is 08:00 UTC
        self.assertEqual(self.mails("leader_thanks"), [])
        self.at("2027-05-03T08:00:00Z")
        sent = self.mails("leader_thanks")
        self.assertEqual(self.mailed("leader_thanks"), ["ann"])
        self.assertIn("Peak", sent[0]["subject"])
        self.assertIn("People: 3", sent[0]["body"])
        self.assertIn("Stars: 4.3", sent[0]["body"])
        self.ok("PUT", f"/trips/{self.walk}/feedback", {"stars": 1}, who=self.bob)
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.ann, self.bob, self.cat], "absent": [self.dan]})
        self.at("2027-05-10T08:00:00Z")
        self.assertEqual(len(self.mails("leader_thanks")), 1)
        self.assertIn("thanked", json.dumps(self.ok("GET", "/export")))

    def test_few_stars_no_stars_line(self):
        self.rate((5, 4))
        self.at("2027-05-03T08:00:00Z")
        body = self.mails("leader_thanks")[0]["body"]
        self.assertIn("People: 3", body)
        self.assertNotIn("Stars:", body)

    def test_not_for_absent_leader_or_late(self):
        self.at("2027-05-01T09:00:00Z")
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.bob], "absent": [self.ann]})
        self.at("2027-05-03T08:00:00Z")
        self.assertEqual(self.mails("leader_thanks"), [])

    def test_not_when_more_than_30_days_late(self):
        self.at("2027-06-05T08:00:00Z")
        self.assertEqual(self.mails("leader_thanks"), [])

    def test_not_for_cancelled_or_left_leader(self):
        self.ok("DELETE", f"/members/{self.ann}")
        self.at("2027-05-03T08:00:00Z")
        self.assertEqual(self.mails("leader_thanks"), [])

    def test_old_export_loads(self):
        data = self.ok("GET", "/export")
        data.pop("exported_at", None)
        for trip in data["trips"]:
            trip.pop("thanked", None)
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.ok("GET", "/leaders")["leaders"], [])


class NoSettingTest(ClubTest):
    def test_nothing_sent_by_default(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        self.join(walk, ann)
        self.ok("PUT", f"/trips/{walk}/leader", {"member_id": ann})
        self.at("2027-06-01T10:00:00Z")
        self.assertEqual(self.mails("leader_thanks"), [])


class ThanksSettingTest(ClubTest):
    def test_bad_values(self):
        for bad in (0, 31, 1.5, "3", True, -1, [3]):
            (self.data / "config.json").write_text(json.dumps({"leader_thanks_days": bad}))
            with self.assertRaises(StartupProblem):
                self.open()
        for good in (None, 1, 30):
            (self.data / "config.json").write_text(json.dumps({"leader_thanks_days": good}))
            self.open()


if __name__ == "__main__":
    unittest.main()
