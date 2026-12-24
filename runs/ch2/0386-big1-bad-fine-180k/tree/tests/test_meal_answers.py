"""Members' meal answers can close at the end of the day before the meal."""

import json
import unittest

from support import ClubTest


class AnswersCloseTest(ClubTest):
    config = {"meal_answers_close_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}"
        self.dated = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "date": "2027-04-30"})["id"]
        self.undated = self.ok("POST", f"{self.url}/meals", {"name": "Soup", "kind": "lunch"})["id"]

    def answer(self, meal, eating, who, **extra):
        return self.call("POST", f"{self.url}/meals/{meal}/attendance", {"eating": eating, **extra}, who)[0]

    def views(self, who):
        meals = self.ok("GET", f"{self.url}/meals", who=who)["meals"]
        return {m["name"]: m for m in meals}

    def test_answer_taken_until_end_of_day_before(self):
        self.set_time("2027-04-29T22:59:59Z")   # 23:59:59 London on the 29th
        self.assertEqual(self.answer(self.dated, False, self.ann), 200)
        self.set_time("2027-04-29T23:00:00Z")
        self.assertEqual(self.answer(self.dated, True, self.ann), 409)
        self.assertIn("message", self.ok_or_reply(self.dated, self.ann))
        self.assertEqual(self.views(self.ann)["Stew"]["eating"], False)

    def ok_or_reply(self, meal, who):
        return self.call("POST", f"{self.url}/meals/{meal}/attendance", {"eating": True}, who)[1]

    def test_undated_meal_is_not_affected(self):
        self.set_time("2027-06-01T00:00:00Z")
        self.assertEqual(self.answer(self.undated, False, self.ann), 200)

    def test_answer_by_shown_to_those_going(self):
        self.assertEqual(self.views(self.ann)["Stew"]["answer_by"], "2027-04-29T23:00:00Z")
        self.assertIsNone(self.views(self.ann)["Soup"]["answer_by"])
        self.assertNotIn("answer_by", self.views(self.cat)["Stew"])

    def test_organiser_may_answer_for_a_member_late(self):
        self.set_time("2027-04-30T10:00:00Z")
        self.assertEqual(self.answer(self.dated, False, 1, member_id=self.ann), 200)
        self.assertEqual(self.views(self.ann)["Stew"]["eating"], False)
        self.assertEqual(self.answer(self.dated, True, 1, member_id=self.cat), 409)  # not going
        self.assertEqual(self.answer(self.dated, True, 1, member_id="x"), 400)

    def test_member_naming_someone_else_is_refused(self):
        self.assertEqual(self.answer(self.dated, False, self.ann, member_id=self.bob), 403)
        self.assertEqual(self.answer(self.dated, False, self.ann, member_id=self.ann), 200)

    def test_organiser_own_answer_follows_the_rule(self):
        self.join(self.walk, 1)
        self.set_time("2027-04-30T10:00:00Z")
        self.assertEqual(self.answer(self.dated, False, 1), 409)
        self.assertEqual(self.answer(self.dated, False, 1, member_id=1), 409)


class DefaultTest(ClubTest):
    def test_off_by_default_changes_nothing(self):
        ann, = self.members("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        meal = self.ok("POST", f"/trips/{walk}/meals", {"name": "Stew", "kind": "dinner", "date": "2027-04-30"})["id"]
        self.set_time("2027-04-30T10:00:00Z")
        self.ok("POST", f"/trips/{walk}/meals/{meal}/attendance", {"eating": False}, who=ann)
        view = self.ok("GET", f"/trips/{walk}/meals", who=ann)["meals"][0]
        self.assertIsNone(view["answer_by"])

    def test_bad_setting_stops_the_server(self):
        from club.settings import StartupProblem
        for text in ('"yes"', "1", "null"):
            with self.subTest(text):
                (self.data / "config.json").write_text('{"meal_answers_close_day_before": %s}' % text)
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))
        (self.data / "config.json").write_text('{"meal_answers_close_day_before": false}')
        self.open()


if __name__ == "__main__":
    unittest.main()
