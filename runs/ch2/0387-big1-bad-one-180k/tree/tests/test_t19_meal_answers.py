"""Ticket 19: say by the day before whether you eat."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest


class AnswersCloseTest(ClubTest):
    config = {"meal_answers_close_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.far = self.member("Far Away", timezone="Asia/Bishkek")
        self.walk = self.trip()          # starts 1 May 08:00Z
        for who in (self.ann, self.bob, self.far):
            self.join(self.walk, who)
        self.url = f"/trips/{self.walk}/meals"
        self.dated = self.ok("POST", self.url, {"name": "Dinner", "kind": "dinner", "date": "2027-05-01"})["id"]
        self.undated = self.ok("POST", self.url, {"name": "Snack", "kind": "snack"})["id"]

    def answer(self, who, eating=False, meal=None, **extra):
        return self.call("POST", f"{self.url}/{meal or self.dated}/attendance", {"eating": eating, **extra}, who=who)

    def meal_view(self, who, meal=None):
        meals = self.ok("GET", self.url, who=who)["meals"]
        return [m for m in meals if m["id"] == (meal or self.dated)][0]

    def test_answers_are_taken_until_the_end_of_the_day_before(self):
        self.at("2027-04-30T22:59:00Z")
        self.assertEqual(self.answer(self.ann)[0], 200)
        self.at("2027-04-30T23:01:00Z")
        status, reply = self.answer(self.ann, True)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertFalse(self.meal_view(self.ann)["eating"])

    def test_answer_by_is_per_member_zone(self):
        self.assertEqual(self.meal_view(self.ann)["answer_by"], "2027-04-30T23:00:00Z")
        self.assertEqual(self.meal_view(self.far)["answer_by"], "2027-04-30T18:00:00Z")
        self.at("2027-04-30T19:00:00Z")
        self.assertEqual(self.answer(self.far)[0], 409)
        self.assertEqual(self.answer(self.ann)[0], 200)

    def test_undated_meals_are_not_affected(self):
        self.assertIsNone(self.meal_view(self.ann, self.undated)["answer_by"])
        self.at("2027-05-01T07:00:00Z")
        self.assertEqual(self.answer(self.ann, False, self.undated)[0], 200)

    def test_answer_by_only_for_people_going(self):
        self.assertNotIn("answer_by", self.meal_view(self.cat))
        self.assertIn("answer_by", self.meal_view(self.bob))

    def test_organiser_can_change_anyones_answer_at_any_time(self):
        self.at("2027-05-01T07:00:00Z")
        self.assertEqual(self.answer(1, False, member_id=self.ann)[0], 200)
        self.assertFalse(self.meal_view(self.ann)["eating"])
        self.assertEqual(self.answer(1, True, member_id=self.ann)[0], 200)
        self.assertTrue(self.meal_view(self.ann)["eating"])
        self.assertEqual(self.answer(1, False, member_id=self.cat)[0], 409)    # not going
        self.assertEqual(self.answer(1, False, member_id=999)[0], 404)
        self.assertEqual(self.answer(1, False, member_id="2")[0], 400)

    def test_member_naming_someone_else_is_refused(self):
        self.assertEqual(self.answer(self.ann, False, member_id=self.bob)[0], 403)
        self.assertTrue(self.meal_view(self.bob)["eating"])
        self.assertEqual(self.answer(self.ann, False, member_id=self.ann)[0], 200)

    def test_organiser_who_is_going_is_bound_for_their_own_answer(self):
        self.join(self.walk, 1)
        self.at("2027-05-01T07:00:00Z")
        self.assertEqual(self.answer(1)[0], 409)
        self.assertEqual(self.answer(1, False, member_id=1)[0], 409)


class OffTest(ClubTest):
    def test_default_changes_nothing(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        meal = self.ok("POST", f"/trips/{walk}/meals", {"name": "D", "kind": "dinner", "date": "2027-05-01"})["id"]
        self.at("2027-05-01T07:00:00Z")
        view = self.ok("GET", f"/trips/{walk}/meals", who=ann)["meals"][0]
        self.assertIsNone(view["answer_by"])
        self.ok("POST", f"/trips/{walk}/meals/{meal}/attendance", {"eating": False}, who=ann)


class BadSettingTest(ClubTest):
    def test_bad_values_stop_the_start(self):
        for bad in ("yes", 1, 0, None, [True]):
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"meal_answers_close_day_before": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
