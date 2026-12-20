"""The `meal_answers_close_day_before` setting, and organisers answering for members."""

import unittest

from support import ClubTest

from club.settings import StartupProblem

DAY = "2027-05-01"
LAST_MOMENT = "2027-04-30T22:59:59Z"    # 23:59:59 the day before, in London (BST)
CLOSED = "2027-04-30T23:00:00Z"


class AnswerTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}/meals"
        self.dated = self.ok("POST", self.url, {"name": "Stew", "kind": "dinner", "date": DAY})["id"]
        self.undated = self.ok("POST", self.url, {"name": "Cake", "kind": "snack"})["id"]

    def answer(self, meal, eating, **kwargs):
        return self.ok("POST", f"{self.url}/{meal}/attendance", {"eating": eating}, **kwargs)

    def meals(self, who):
        return {m["id"]: m for m in self.ok("GET", self.url, who=who)["meals"]}


class ClosingTest(AnswerTest):
    config = {"meal_answers_close_day_before": True}

    def test_answers_are_taken_until_the_end_of_the_day_before(self):
        self.set_time(LAST_MOMENT)
        self.answer(self.dated, False, who=self.ann)
        self.set_time(CLOSED)
        message = self.refused(409, "POST", f"{self.url}/{self.dated}/attendance", {"eating": True}, who=self.ann)
        self.assertNotIn("\n", message)
        self.assertFalse(self.meals(self.ann)[self.dated]["eating"])
        self.answer(self.undated, False, who=self.ann)

    def test_answer_by_follows_the_members_time_zone(self):
        meals = self.meals(self.ann)
        self.assertEqual(meals[self.dated]["answer_by"], CLOSED)
        self.assertIsNone(meals[self.undated]["answer_by"])
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.assertEqual(self.meals(self.ann)[self.dated]["answer_by"], "2027-04-30T18:00:00Z")
        self.assertNotIn("answer_by", self.meals(1)[self.dated])    # the organiser is not going

    def test_the_first_day_of_the_calendar_does_not_break_the_list(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.ok("PATCH", f"{self.url}/{self.dated}", {"date": "0001-01-01"})
        self.assertIsNotNone(self.meals(self.ann)[self.dated]["answer_by"])

    def test_only_an_organiser_may_answer_for_someone_else(self):
        self.set_time(CLOSED)
        path = f"{self.url}/{self.dated}/attendance"
        self.ok("POST", path, {"eating": False, "member_id": self.bob})
        self.assertFalse(self.meals(self.bob)[self.dated]["eating"])
        self.refused(403, "POST", path, {"eating": True, "member_id": self.bob}, who=self.ann)
        self.refused(409, "POST", path, {"eating": True, "member_id": self.ann}, who=self.ann)
        self.refused(409, "POST", path, {"eating": False, "member_id": 1})    # not going
        self.refused(400, "POST", path, {"eating": False, "member_id": "2"})


class OpenByDefaultTest(AnswerTest):
    def test_answers_stay_open_and_answer_by_is_null(self):
        self.set_time(CLOSED)
        self.answer(self.dated, False, who=self.ann)
        self.assertIsNone(self.meals(self.ann)[self.dated]["answer_by"])


class SettingTest(ClubTest):
    def test_bad_values_stop_the_start(self):
        for text in ['"true"', "1", "0", "null"]:
            with self.subTest(value=text):
                (self.data / "config.json").write_text('{"meal_answers_close_day_before": %s}' % text)
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
