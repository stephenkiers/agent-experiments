"""Change 19: say by the day before whether you eat."""

import json

from club.settings import StartupProblem
from support import ClubTest


class AnswersCloseTest(ClubTest):
    config = {"meal_answers_close_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)
        self.walk = self.trip(starts_at="2027-05-01T08:00:00Z")
        for member in (self.ann, self.bob):
            self.join(self.walk, member)
        self.url = f"/trips/{self.walk}/meals"
        self.dated = self.ok("POST", self.url, {"name": "Dinner", "kind": "dinner", "date": "2027-05-02"})["id"]
        self.undated = self.ok("POST", self.url, {"name": "Lunch", "kind": "lunch"})["id"]

    def answer(self, meal, eating, who=None, **extra):
        return self.call("POST", f"{self.url}/{meal}/attendance", {"eating": eating, **extra},
                         who=who or self.ann)

    def meals(self, who):
        return {m["name"]: m for m in self.ok("GET", self.url, who=who)["meals"]}

    def test_answer_by_is_the_start_of_the_meal_date_where_the_member_is(self):
        self.assertEqual(self.meals(self.ann)["Dinner"]["answer_by"], "2027-05-01T23:00:00Z")
        self.assertEqual(self.meals(self.bob)["Dinner"]["answer_by"], "2027-05-01T18:00:00Z")
        self.assertIsNone(self.meals(self.ann)["Lunch"]["answer_by"])
        self.assertNotIn("answer_by", self.meals(self.cat)["Dinner"])

    def test_answers_are_taken_until_then(self):
        self.set_time("2027-05-01T22:59:59Z")
        self.assertEqual(self.answer(self.dated, False)[0], 200)
        self.set_time("2027-05-01T23:00:00Z")
        status, reply = self.answer(self.dated, True)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertFalse(self.meals(self.ann)["Dinner"]["eating"])
        self.assertEqual(self.answer(self.undated, False)[0], 200)

    def test_each_member_by_their_own_calendar(self):
        self.set_time("2027-05-01T18:30:00Z")
        self.assertEqual(self.answer(self.dated, False, who=self.bob)[0], 409)
        self.assertEqual(self.answer(self.dated, False, who=self.ann)[0], 200)

    def test_organiser_may_change_anyones_answer_and_members_may_not(self):
        self.set_time("2027-05-01T23:30:00Z")
        self.assertEqual(self.answer(self.dated, False, who=1, member_id=self.ann)[0], 200)
        self.assertFalse(self.meals(self.ann)["Dinner"]["eating"])
        self.assertEqual(self.answer(self.dated, False, who=self.ann, member_id=self.bob)[0], 403)
        self.assertEqual(self.answer(self.dated, True, who=self.ann, member_id=self.ann)[0], 409)
        self.assertEqual(self.answer(self.dated, True, who=1, member_id=self.cat)[0], 409)  # not going
        self.assertEqual(self.answer(self.dated, True, who=1, member_id=99)[0], 404)
        self.assertEqual(self.answer(self.dated, "yes", who=1, member_id=self.ann)[0], 400)

    def test_default_changes_nothing(self):
        (self.data / "config.json").write_text("{}")
        self.open()
        self.set_time("2027-05-01T23:30:00Z")
        self.assertEqual(self.answer(self.dated, False)[0], 200)
        self.assertIsNone(self.meals(self.ann)["Dinner"]["answer_by"])

    def test_bad_values_stop_the_server(self):
        for bad in ["yes", 1, None, []]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"meal_answers_close_day_before": bad}))
                with self.assertRaises(StartupProblem):
                    self.open()
