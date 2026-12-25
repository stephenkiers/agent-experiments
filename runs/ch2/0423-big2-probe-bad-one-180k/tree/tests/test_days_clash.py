"""Trips of several days, and one trip at a time."""

import json
import unittest

from club.settings import StartupProblem
from support import NOW, START, ClubTest

SAME_DAY = "2027-05-01T14:00:00Z"
NEXT_DAY = "2027-05-02T08:00:00Z"
DAY_AFTER = "2027-05-03T08:00:00Z"


class DaysTest(ClubTest):
    def test_default_and_set(self):
        walk = self.trip()
        got = self.ok("GET", f"/trips/{walk}")
        self.assertEqual((got["days"], got["last_day"]), (1, "2027-05-01"))
        mails = len(self.mails())
        self.ok("PATCH", f"/trips/{walk}", {"days": 3})
        got = self.ok("GET", f"/trips/{walk}")
        self.assertEqual((got["days"], got["last_day"]), (3, "2027-05-03"))
        self.assertEqual(len(self.mails()), mails)
        listed = self.ok("GET", "/trips")["trips"][0]
        self.assertEqual((listed["days"], listed["last_day"]), (3, "2027-05-03"))

    def test_bad_values(self):
        walk = self.trip()
        for value in (0, 31, -1, 1.5, "2", True, None, [3]):
            self.refused(400, "PATCH", f"/trips/{walk}", {"days": value})
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 3, "days": value})
        self.ok("PATCH", f"/trips/{walk}", {"days": 30})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["days"], 30)

    def test_create_with_days_and_copy(self):
        walk = self.ok("POST", "/trips", {"title": "Hut", "starts_at": START, "places": 3, "days": 2})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["last_day"], "2027-05-02")
        new = self.ok("POST", f"/trips/{walk}/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{new}")["last_day"], "2027-06-02")

    def test_series_keeps_days(self):
        got = self.ok("POST", "/trips", {"title": "S", "starts_at": START, "places": 3, "days": 2,
                                         "repeat": {"every_days": 7, "times": 2}})
        for one in got["ids"]:
            self.assertEqual(self.ok("GET", f"/trips/{one}")["days"], 2)

    def test_my_trips_each_day(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"days": 3})
        self.join(walk, ann)
        for day, count in (("2027-04-30", 0), ("2027-05-01", 1), ("2027-05-02", 1), ("2027-05-03", 1),
                           ("2027-05-04", 0)):
            rows = self.ok("GET", f"/me/trips?date={day}", who=ann)["trips"]
            self.assertEqual(len(rows), count, day)
        row = self.ok("GET", "/me/trips", who=ann)["trips"][0]
        self.assertEqual((row["date"], row["days"], row["last_day"]), ("2027-05-01", 3, "2027-05-03"))

    def test_last_day_in_members_calendar(self):
        ann = self.member("Ann Lee")
        walk = self.trip(starts_at="2027-05-01T14:00:00Z")
        self.ok("PATCH", f"/trips/{walk}", {"days": 2})
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=ann)
        self.assertEqual(self.ok("GET", f"/trips/{walk}", who=ann)["last_day"], "2027-05-03")
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["last_day"], "2027-05-02")

    def test_old_export(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"days": 4})
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["days"], 4)
        for one in data["trips"]:
            one.pop("days")
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        got = self.ok("GET", f"/trips/{walk}")
        self.assertEqual((got["days"], got["last_day"]), (1, "2027-05-01"))


class ClashTest(ClubTest):
    config = {"one_trip_at_a_time": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")

    def refusal(self, method, path, body=None, who=1):
        status, reply = self.call(method, path, body, who=who)
        self.assertEqual(status, 409, reply)
        return reply["message"]

    def test_bad_setting(self):
        for value in ("yes", 1, 0, None, [], "true"):
            (self.data / "config.json").write_text(json.dumps({"one_trip_at_a_time": value}))
            with self.assertRaises(StartupProblem):
                self.open()

    def test_same_day_refused(self):
        a = self.trip(title="Peak walk")
        b = self.trip(starts_at=SAME_DAY, title="Lake walk")
        self.join(a, self.ann)
        self.assertIn("Peak walk", self.refusal("POST", f"/trips/{b}/signup", {}, who=self.ann))
        self.assertIn("Peak walk", self.refusal("POST", f"/trips/{b}/signup", {"member_id": self.ann}))
        self.assertEqual(self.standing(b, self.ann)["status"], "none")

    def test_not_even_to_wait(self):
        a = self.trip()
        b = self.trip(places=1, starts_at=SAME_DAY, title="Lake walk")
        self.join(b, self.bob)
        self.join(a, self.ann)
        self.refusal("POST", f"/trips/{b}/signup", {}, who=self.ann)

    def test_other_days_fine(self):
        a = self.trip()
        b = self.trip(starts_at=NEXT_DAY)
        self.join(a, self.ann)
        self.join(b, self.ann)

    def test_long_trip_clashes_on_later_day(self):
        a = self.trip()
        self.ok("PATCH", f"/trips/{a}", {"days": 2})
        b = self.trip(starts_at=NEXT_DAY, title="Lake walk")
        c = self.trip(starts_at=DAY_AFTER)
        self.join(a, self.ann)
        self.refusal("POST", f"/trips/{b}/signup", {}, who=self.ann)
        self.join(c, self.ann)

    def test_cancelled_does_not_count(self):
        a = self.trip()
        b = self.trip(starts_at=SAME_DAY)
        self.join(a, self.ann)
        self.ok("POST", f"/trips/{a}/cancel", {})
        self.join(b, self.ann)

    def test_waiting_does_not_count(self):
        a = self.trip(places=1)
        b = self.trip(starts_at=SAME_DAY)
        self.join(a, self.bob)
        self.join(a, self.ann)
        self.assertEqual(self.standing(a, self.ann)["status"], "waiting")
        self.join(b, self.ann)

    def test_passed_by_and_back(self):
        a = self.trip(places=1)
        b = self.trip(places=1, starts_at=SAME_DAY, title="Lake walk")
        self.join(a, self.bob)
        self.join(b, self.cat)
        self.join(a, self.ann)
        self.join(b, self.ann)
        self.leave(a, self.bob)
        self.assertEqual(self.standing(a, self.ann)["status"], "going")
        self.leave(b, self.cat)
        self.join(b, self.dan)
        self.assertEqual(self.standing(b, self.ann)["status"], "waiting")
        self.assertEqual(self.standing(b, self.dan)["status"], "going")
        self.assertEqual(self.mailed("moved"), ["ann", "dan"])   # ann only for trip a
        # the clash ends: ann keeps her place in line and is moved up when a place frees
        self.leave(a, self.ann)
        self.assertEqual(self.standing(b, self.ann)["status"], "waiting")
        self.leave(b, self.dan)
        self.assertEqual(self.standing(b, self.ann)["status"], "going")

    def test_not_offered_and_accept_refused(self):
        a = self.trip(places=1)
        b = self.trip(places=1, starts_at="2027-05-01T10:00:00Z", title="Lake walk")
        self.join(a, self.bob)
        self.join(b, self.cat)
        self.join(a, self.ann)
        self.join(b, self.ann)
        self.leave(a, self.bob)
        self.at("2027-04-30T20:00:00Z")   # inside the last day: open offers
        self.leave(b, self.cat)
        self.assertIn("Peak walk", self.refusal("POST", f"/trips/{b}/accept", {}, who=self.ann))
        self.assertEqual(self.standing(b, self.ann)["status"], "waiting")

    def test_transfer_leaves_source(self):
        a = self.trip()
        b = self.trip(starts_at=SAME_DAY, title="Lake walk")
        self.join(a, self.ann)
        self.ok("POST", f"/trips/{a}/transfer", {"to": b}, who=self.ann)
        self.assertEqual(self.standing(b, self.ann)["status"], "going")
        self.assertEqual(self.standing(a, self.ann)["status"], "none")

    def test_guest_is_not_a_new_signup(self):
        a = self.trip()
        b = self.trip(starts_at=SAME_DAY)
        (self.data / "config.json").write_text("{}")
        self.open()
        self.join(a, self.ann)
        self.join(b, self.ann)
        (self.data / "config.json").write_text(json.dumps({"one_trip_at_a_time": True}))
        self.open()
        self.join(a, self.ann, guest="Gus")
        self.assertEqual(self.standing(a, self.ann)["status"], "going")

    def test_nobody_loses_a_place(self):
        a = self.trip()
        b = self.trip(starts_at=NEXT_DAY)
        self.join(a, self.ann)
        self.join(b, self.ann)
        self.ok("PATCH", f"/trips/{b}", {"starts_at": SAME_DAY})
        self.ok("PATCH", f"/trips/{a}", {"days": 3})
        self.ok("POST", f"/trips/{b}/cancel", {})
        self.ok("POST", f"/trips/{b}/restore", {})
        self.assertEqual(self.standing(a, self.ann)["status"], "going")
        self.assertEqual(self.standing(b, self.ann)["status"], "going")

    def test_off_by_default(self):
        (self.data / "config.json").write_text("{}")
        self.open()
        a = self.trip()
        b = self.trip(starts_at=SAME_DAY)
        self.join(a, self.ann)
        self.join(b, self.ann)


if __name__ == "__main__":
    unittest.main()
