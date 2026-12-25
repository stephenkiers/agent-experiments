"""Saying by the day before whether you eat."""

import json
import unittest

from support import ClubTest
from club.settings import StartupProblem


class MealAnswerTest(ClubTest):
    config = {"meal_answers_close_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}/meals"
        for who in (self.ann, self.bob):
            self.join(self.walk, who)
        self.dated = self.ok("POST", self.url, {"name": "A", "kind": "dinner", "date": "2027-05-02"})["id"]
        self.plain = self.ok("POST", self.url, {"name": "B", "kind": "dinner"})["id"]

    def say(self, meal, eating, who, **extra):
        return f"{self.url}/{meal}/attendance", {"eating": eating, **extra}

    def answer_by(self, who, name="A"):
        meals = self.ok("GET", self.url, who=who)["meals"]
        return {m["name"]: m["answer_by"] for m in meals if "answer_by" in m}.get(name, "missing")

    def test_open_until_end_of_day_before_club_time(self):
        self.assertEqual(self.answer_by(self.ann), "2027-05-01T23:00:00Z")
        self.assertIsNone(self.answer_by(self.ann, "B"))
        self.at("2027-05-01T22:59:00Z")
        path, body = self.say(self.dated, False, self.ann)
        self.ok("POST", path, body, who=self.ann)
        self.at("2027-05-01T23:00:00Z")
        self.refused(409, "POST", path, {"eating": True}, who=self.ann)
        path, body = self.say(self.plain, False, self.ann)
        self.ok("POST", path, body, who=self.ann)

    def test_own_timezone_and_not_going(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)
        self.assertEqual(self.answer_by(self.bob), "2027-05-01T18:00:00Z")
        self.assertEqual(self.answer_by(self.cat), "missing")

    def test_organiser_may_answer_for_others_late(self):
        self.at("2027-05-02T09:00:00Z")
        path = f"{self.url}/{self.dated}/attendance"
        self.ok("POST", path, {"eating": False, "member_id": self.bob})
        meal = [m for m in self.ok("GET", self.url, who=self.bob)["meals"] if m["name"] == "A"][0]
        self.assertFalse(meal["eating"])
        self.refused(403, "POST", path, {"eating": True, "member_id": self.bob}, who=self.ann)
        self.refused(404, "POST", path, {"eating": True, "member_id": 99})
        self.refused(400, "POST", path, {"eating": True, "member_id": "x"})
        self.refused(409, "POST", path, {"eating": True, "member_id": self.cat})


class SettingOffTest(ClubTest):
    def test_default_never_closes(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        meal = self.ok("POST", f"/trips/{walk}/meals", {"name": "A", "kind": "dinner", "date": "2027-05-02"})["id"]
        self.at("2027-05-02T09:00:00Z")
        self.ok("POST", f"/trips/{walk}/meals/{meal}/attendance", {"eating": False}, who=ann)
        got = self.ok("GET", f"/trips/{walk}/meals", who=ann)["meals"][0]
        self.assertIsNone(got["answer_by"])


class BadSettingTest(ClubTest):
    def test_bad_values_stop_startup(self):
        for bad in ("yes", 1, None):
            (self.data / "config.json").write_text(json.dumps({"meal_answers_close_day_before": bad}))
            with self.assertRaises(StartupProblem):
                self.open()


if __name__ == "__main__":
    unittest.main()
