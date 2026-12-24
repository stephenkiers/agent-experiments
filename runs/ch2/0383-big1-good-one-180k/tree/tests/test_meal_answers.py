"""Meal answers close at the end of the day before the meal."""

import json

from support import ClubTest, NOW


class AnswersCloseTest(ClubTest):
    config = {"meal_answers_close_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        base = f"/trips/{self.walk}/meals"
        self.dated = self.ok("POST", base, {"name": "Stew", "kind": "dinner", "date": "2027-04-05"})["id"]
        self.undated = self.ok("POST", base, {"name": "Soup", "kind": "lunch"})["id"]
        self.base = base

    def answer(self, meal, eating, who, **extra):
        return self.call("POST", f"{self.base}/{meal}/attendance", {"eating": eating, **extra}, who=who)

    def views(self, who):
        return {m["id"]: m for m in self.ok("GET", self.base, who=who)["meals"]}

    def test_answer_by_is_shown(self):
        views = self.views(self.ann)
        self.assertEqual(views[self.dated]["answer_by"], "2027-04-04T23:00:00Z")   # London is on BST
        self.assertIsNone(views[self.undated]["answer_by"])

    def test_open_before_and_closed_after(self):
        self.assertEqual(self.answer(self.dated, False, self.ann)[0], 200)
        self.at("2027-04-04T22:59:00Z")
        self.assertEqual(self.answer(self.dated, True, self.ann)[0], 200)
        self.at("2027-04-04T23:00:00Z")
        status, reply = self.answer(self.dated, False, self.ann)[:2]
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertTrue(self.views(self.ann)[self.dated]["eating"])

    def test_undated_meal_never_closes(self):
        self.at("2027-04-20T10:00:00Z")
        self.assertEqual(self.answer(self.undated, False, self.ann)[0], 200)

    def test_organiser_may_change_anyones_answer_late(self):
        self.at("2027-04-20T10:00:00Z")
        self.assertEqual(self.answer(self.dated, False, 1, member_id=self.bob)[0], 200)
        self.assertFalse(self.views(self.bob)[self.dated]["eating"])

    def test_member_naming_someone_else_is_refused(self):
        self.assertEqual(self.answer(self.dated, False, self.ann, member_id=self.bob)[0], 403)
        self.assertTrue(self.views(self.bob)[self.dated]["eating"])

    def test_organiser_names_someone_not_going(self):
        cat, = self.members("Cat Fox")
        self.assertEqual(self.answer(self.dated, False, 1, member_id=cat)[0], 409)


class AnswersDefaultTest(ClubTest):
    def test_default_changes_nothing(self):
        ann, = self.members("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        meal = self.ok("POST", f"/trips/{walk}/meals", {"name": "Stew", "kind": "dinner", "date": "2027-04-05"})["id"]
        self.at("2027-04-20T10:00:00Z")
        self.ok("POST", f"/trips/{walk}/meals/{meal}/attendance", {"eating": False}, who=ann)
        self.assertIsNone(self.ok("GET", f"/trips/{walk}/meals", who=ann)["meals"][0]["answer_by"])


class AnswersSettingTest(ClubTest):
    def test_bad_value_stops_start(self):
        for bad in ("yes", 1, None):
            (self.data / "config.json").write_text(json.dumps({"meal_answers_close_day_before": bad}))
            with self.assertRaises(Exception) as caught:
                self.open()
            self.assertIn("meal answers close day before", str(caught.exception))
