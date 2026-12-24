"""Closing members' meal answers at the end of the day before the meal."""

import json
import unittest

from support import ClubTest

DAY = "2027-04-30"
CLOSE = "2027-04-29T23:00:00Z"      # midnight starting 30 April in London (BST)
LAST = "2027-04-29T22:59:59Z"


class AnswersBase(ClubTest):
    config = {"meal_answers_close_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}"

    def meal(self, **extra):
        body = {"name": "Stew", "kind": "dinner", "date": DAY, **extra}
        return self.ok("POST", f"{self.url}/meals", body)["id"]

    def answer(self, meal, eating, who, **extra):
        return self.call("POST", f"{self.url}/meals/{meal}/attendance", {"eating": eating, **extra}, who=who)

    def view(self, who):
        return self.ok("GET", f"{self.url}/meals", who=who)["meals"][0]


class ClosingTest(AnswersBase):
    def test_answer_taken_until_end_of_day_before(self):
        meal = self.meal()
        self.assertEqual(self.view(self.ann)["answer_by"], CLOSE)
        self.set_time(LAST)
        self.assertEqual(self.answer(meal, False, self.bob)[0], 200)
        self.set_time(CLOSE)
        status, reply = self.answer(meal, True, self.bob)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.view(self.bob)["eating"], False)

    def test_organiser_may_change_anyones_answer_after_close(self):
        meal = self.meal()
        self.set_time(CLOSE)
        self.assertEqual(self.answer(meal, False, 1, member_id=self.bob)[0], 200)
        self.assertEqual(self.view(self.bob)["eating"], False)
        self.assertEqual(self.answer(meal, True, 1, member_id=1)[0], 409)  # 1 is not going: still refused

    def test_member_naming_someone_else_is_refused(self):
        meal = self.meal()
        self.assertEqual(self.answer(meal, False, self.bob, member_id=self.ann)[0], 403)
        self.assertEqual(self.view(self.ann)["eating"], True)
        self.assertEqual(self.answer(meal, False, self.bob, member_id=self.bob)[0], 200)

    def test_organiser_naming_someone_not_going(self):
        meal = self.meal()
        self.assertEqual(self.answer(meal, False, 1, member_id=self.cat)[0], 409)
        self.assertEqual(self.answer(meal, False, 1, member_id=999)[0], 404)
        self.assertEqual(self.answer(meal, False, 1, member_id="x")[0], 400)

    def test_meal_without_date_is_never_closed(self):
        meal = self.ok("POST", f"{self.url}/meals", {"name": "Soup", "kind": "lunch"})["id"]
        self.set_time("2027-06-01T00:00:00Z")
        self.assertIsNone(self.view(self.ann)["answer_by"])
        self.assertEqual(self.answer(meal, False, self.ann)[0], 200)

    def test_answer_by_only_for_those_going(self):
        self.meal()
        self.assertNotIn("answer_by", self.view(self.cat))
        self.assertNotIn("answer_by", self.view(1))

    def test_members_own_zone_sets_the_day(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        meal = self.meal()
        self.assertEqual(self.view(self.ann)["answer_by"], "2027-04-29T18:00:00Z")
        self.assertEqual(self.view(self.bob)["answer_by"], CLOSE)
        self.set_time("2027-04-29T19:00:00Z")
        self.assertEqual(self.answer(meal, False, self.ann)[0], 409)
        self.assertEqual(self.answer(meal, False, self.bob)[0], 200)

    def test_changing_the_date_moves_the_close(self):
        meal = self.meal()
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"date": "2027-05-01"})
        self.assertEqual(self.view(self.ann)["answer_by"], "2027-04-30T23:00:00Z")


class SettingOffTest(AnswersBase):
    config = {}

    def test_default_changes_nothing(self):
        meal = self.meal()
        self.set_time("2027-04-30T20:00:00Z")
        self.assertIsNone(self.view(self.ann)["answer_by"])
        self.assertEqual(self.answer(meal, False, self.ann)[0], 200)

    def test_explicit_false_is_the_same(self):
        (self.data / "config.json").write_text(json.dumps({"meal_answers_close_day_before": False}))
        self.open()
        self.meal()
        self.assertIsNone(self.view(self.ann)["answer_by"])


class BadSettingTest(ClubTest):
    def test_other_values_stop_the_server(self):
        from club.settings import StartupProblem
        for bad in ("true", 1, 0, None, [], "yes"):
            (self.data / "config.json").write_text(json.dumps({"meal_answers_close_day_before": bad}))
            with self.assertRaises(StartupProblem) as caught:
                self.open()
            self.assertNotIn("\n", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
