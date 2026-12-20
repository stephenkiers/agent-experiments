"""Answering by the end of the day before (`meal_answers_close_day_before`)."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest

MIDNIGHT = "2027-04-30T23:00:00Z"       # 1 May 00:00 in London (BST)
JUST_BEFORE = "2027-04-30T22:59:59Z"


class Shared(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}/meals"

    def meal(self, date="2027-05-01"):
        return self.ok("POST", self.url, {"name": "Stew", "kind": "dinner", "date": date})["id"]

    def answer(self, meal, eating, who, **extra):
        return self.ok("POST", f"{self.url}/{meal}/attendance", {"eating": eating, **extra}, who=who)

    def refuse(self, status, meal, who, **extra):
        return self.refused(status, "POST", f"{self.url}/{meal}/attendance", {"eating": True, **extra}, who=who)

    def seen(self, who):
        return self.ok("GET", self.url, who=who)["meals"][0]


class AnswersCloseTest(Shared):
    config = {"meal_answers_close_day_before": True}

    def test_taken_until_midnight_and_refused_from_then(self):
        stew = self.meal()
        self.assertEqual(self.seen(self.ann)["answer_by"], MIDNIGHT)
        self.assertNotIn("answer_by", self.seen(1))  # not going
        self.at(JUST_BEFORE)
        self.answer(stew, False, self.ann)
        self.at(MIDNIGHT)
        self.assertIn("closed", self.refuse(409, stew, self.ann))
        self.refuse(409, stew, self.ann, member_id=self.ann)
        self.assertFalse(self.seen(self.ann)["eating"])

    def test_the_day_is_the_members_own(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        stew = self.meal()
        self.assertEqual(self.seen(self.ann)["answer_by"], "2027-04-30T18:00:00Z")
        self.assertEqual(self.seen(self.bob)["answer_by"], MIDNIGHT)
        self.at("2027-04-30T18:00:00Z")
        self.refuse(409, stew, self.ann)
        self.answer(stew, False, self.bob)

    def test_a_meal_without_a_date_is_not_affected(self):
        stew = self.meal(date=None)
        self.assertIsNone(self.seen(self.ann)["answer_by"])
        self.at("2027-05-02T08:00:00Z")
        self.answer(stew, False, self.ann)

    def test_an_organiser_may_change_an_answer_at_any_time(self):
        stew = self.meal()
        self.at(MIDNIGHT)
        self.answer(stew, False, 1, member_id=self.ann)
        self.assertFalse(self.seen(self.ann)["eating"])
        self.assertTrue(self.seen(self.bob)["eating"])

    def test_who_may_be_named(self):
        stew = self.meal()
        self.refuse(403, stew, self.ann, member_id=self.bob)
        self.refuse(403, stew, self.ann, member_id=999)
        self.refuse(404, stew, 1, member_id=999)
        self.refuse(409, stew, 1, member_id=1)  # not going
        for bad in ("2", True, 2.0):
            self.refuse(400, stew, 1, member_id=bad)

    def test_bad_values_stop_the_club_opening(self):
        for value in (1, 0, "true", None, []):
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"meal_answers_close_day_before": value}))
                with self.assertRaisesRegex(StartupProblem, "meal answers close day before"):
                    self.open()


class AnswersStayOpenByDefaultTest(Shared):
    def test_no_closing_time(self):
        stew = self.meal()
        self.assertIsNone(self.seen(self.ann)["answer_by"])
        self.at("2027-05-02T08:00:00Z")
        self.answer(stew, False, self.ann)


if __name__ == "__main__":
    unittest.main()
