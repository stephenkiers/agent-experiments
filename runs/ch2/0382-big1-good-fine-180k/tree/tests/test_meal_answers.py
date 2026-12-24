"""Meal answers close at the end of the day before (`meal_answers_close_day_before`)."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest

# The meal is on 1 May; in London (BST) that date begins at 23:00 UTC on 30 April.
LAST_MOMENT = "2027-04-30T22:59:59Z"
MIDNIGHT = "2027-04-30T23:00:00Z"
CLOSED_FOR_BISHKEK = "2027-04-30T18:00:00Z"


class AnswerTest(ClubTest):
    config = {"meal_answers_close_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/meals"
        self.stew = self.add("Stew", date="2027-05-01")

    def add(self, name, **extra):
        return self.ok("POST", self.url, {"name": name, "kind": "dinner", **extra})["id"]

    def answer(self, meal, eating, who, **extra):
        return self.ok("POST", f"{self.url}/{meal}/attendance", {"eating": eating, **extra}, who=who)

    def refuse(self, status, meal, who, **extra):
        return self.refused(status, "POST", f"{self.url}/{meal}/attendance", {"eating": True, **extra}, who=who)

    def seen(self, who):
        return self.ok("GET", self.url, who=who)["meals"][0]

    def test_taken_until_the_day_before_ends(self):
        self.assertEqual(self.seen(self.ann)["answer_by"], MIDNIGHT)
        self.set_time(LAST_MOMENT)
        self.answer(self.stew, False, self.ann)
        self.set_time(MIDNIGHT)
        self.assertIn("closed", self.refuse(409, self.stew, self.ann))
        self.refuse(409, self.stew, self.ann, member_id=self.ann)
        self.assertFalse(self.seen(self.ann)["eating"])

    def test_meal_without_a_date_stays_open(self):
        soup = self.add("Soup")
        self.set_time(MIDNIGHT)
        self.answer(soup, False, self.ann)
        meals = self.ok("GET", self.url, who=self.ann)["meals"]
        self.assertIsNone(next(m for m in meals if m["id"] == soup)["answer_by"])

    def test_only_someone_going_is_told_the_time(self):
        self.assertNotIn("answer_by", self.seen(self.bob))

    def test_members_own_time_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.assertEqual(self.seen(self.ann)["answer_by"], CLOSED_FOR_BISHKEK)
        self.set_time(CLOSED_FOR_BISHKEK)
        self.refuse(409, self.stew, self.ann)

    def test_organiser_may_change_it_at_any_time(self):
        self.set_time(MIDNIGHT)
        self.answer(self.stew, False, 1, member_id=self.ann)
        self.assertFalse(self.seen(self.ann)["eating"])
        self.assertEqual(self.seen(1)["headcount"], 0)

    def test_organiser_without_member_id_is_held_to_the_time(self):
        self.join(self.walk, 1)
        self.set_time(MIDNIGHT)
        self.refuse(409, self.stew, 1)
        self.answer(self.stew, False, 1, member_id=1)

    def test_who_may_be_named(self):
        self.join(self.walk, self.bob)
        self.refuse(403, self.stew, self.ann, member_id=self.bob)
        self.refuse(404, self.stew, 1, member_id=999)
        self.refuse(400, self.stew, 1, member_id="2")
        self.leave(self.walk, self.bob)
        self.refuse(409, self.stew, 1, member_id=self.bob)

    def test_very_early_date_does_not_break_the_list(self):
        self.ok("PATCH", f"{self.url}/{self.stew}", {"date": "0001-01-01"})
        self.assertTrue(self.seen(self.ann)["answer_by"])


class SettingTest(ClubTest):
    def test_default_changes_nothing(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        url = f"/trips/{walk}/meals"
        meal = self.ok("POST", url, {"name": "Stew", "kind": "dinner", "date": "2027-05-01"})["id"]
        self.assertIsNone(self.ok("GET", url, who=ann)["meals"][0]["answer_by"])
        self.set_time("2027-05-03T12:00:00Z")
        self.ok("POST", f"{url}/{meal}/attendance", {"eating": False}, who=ann)

    def test_bad_values_stop_the_server(self):
        for value in ["true", 1, 0, None, []]:
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"meal_answers_close_day_before": value}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
