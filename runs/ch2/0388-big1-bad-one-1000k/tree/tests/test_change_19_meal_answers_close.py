"""Change 19: say by the day before whether you eat."""

import json

from club.settings import StartupProblem
from support import ClubTest


class AnswersCloseTest(ClubTest):
    config = {"meal_answers_close_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}/meals"
        self.dated = self.ok("POST", self.url, {"name": "Sat", "kind": "dinner", "date": "2027-05-01"})["id"]
        self.undated = self.ok("POST", self.url, {"name": "Any", "kind": "dinner"})["id"]

    def answer(self, meal, eating, who, **extra):
        return self.call("POST", f"{self.url}/{meal}/attendance", {"eating": eating, **extra}, who=who)

    def view(self, who):
        return {m["id"]: m for m in self.ok("GET", self.url, who=who)["meals"]}

    def test_answers_are_taken_until_the_end_of_the_day_before_in_club_time(self):
        self.set_time("2027-04-30T22:59:59Z")                      # 23:59:59 on the Friday in London
        self.assertEqual(self.answer(self.dated, False, self.ann)[0], 200)
        self.set_time("2027-04-30T23:00:00Z")
        status, reply = self.answer(self.dated, True, self.ann)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertFalse(self.view(self.ann)[self.dated]["eating"])      # nothing changed

    def test_meals_without_a_date_are_not_affected(self):
        self.set_time("2027-04-30T23:30:00Z")
        self.assertEqual(self.answer(self.undated, False, self.ann)[0], 200)

    def test_answer_by_is_shown_to_those_going(self):
        mine = self.view(self.ann)
        self.assertEqual(mine[self.dated]["answer_by"], "2027-04-30T23:00:00Z")
        self.assertIsNone(mine[self.undated]["answer_by"])
        self.assertNotIn("answer_by", self.view(1)[self.dated])           # the organiser is not going
        outsider = self.member("Cat Fox")
        self.assertNotIn("answer_by", self.view(outsider)[self.dated])

    def test_the_day_is_where_the_member_is(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)
        self.assertEqual(self.view(self.bob)[self.dated]["answer_by"], "2027-04-30T18:00:00Z")
        self.set_time("2027-04-30T18:00:00Z")
        self.assertEqual(self.answer(self.dated, False, self.bob)[0], 409)
        self.assertEqual(self.answer(self.dated, False, self.ann)[0], 200)

    def test_an_organiser_can_still_answer_for_a_member(self):
        self.set_time("2027-04-30T23:30:00Z")
        self.assertEqual(self.answer(self.dated, False, 1, member_id=self.ann)[0], 200)
        self.assertFalse(self.view(self.ann)[self.dated]["eating"])
        self.assertEqual(self.answer(self.dated, True, 1, member_id=self.ann)[0], 200)
        self.assertTrue(self.view(self.ann)[self.dated]["eating"])

    def test_a_member_may_not_answer_for_another(self):
        self.assertEqual(self.answer(self.dated, False, self.ann, member_id=self.bob)[0], 403)
        self.assertEqual(self.answer(self.undated, False, self.ann, member_id=self.bob)[0], 403)
        self.assertEqual(self.answer(self.dated, False, self.ann, member_id=self.ann)[0], 200)
        self.assertTrue(self.view(self.bob)[self.dated]["eating"])

    def test_organiser_answers_for_others_need_a_member_who_is_going(self):
        cat = self.member("Cat Fox")
        self.assertEqual(self.answer(self.dated, False, 1, member_id=cat)[0], 409)
        self.assertEqual(self.answer(self.dated, False, 1, member_id=99)[0], 404)
        self.assertEqual(self.answer(self.dated, False, 1, member_id="x")[0], 400)

    def test_off_by_default(self):
        self.config = {}
        (self.data / "config.json").write_text("{}")
        self.open()
        self.set_time("2027-05-01T07:00:00Z")
        self.assertEqual(self.answer(self.dated, False, self.ann)[0], 200)
        self.assertIsNone(self.view(self.ann)[self.dated]["answer_by"])

    def test_other_values_stop_the_start(self):
        for bad in ["yes", 1, 0, None]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"meal_answers_close_day_before": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertEqual(len(str(caught.exception).splitlines()), 1)
