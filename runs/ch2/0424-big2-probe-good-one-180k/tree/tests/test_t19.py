import json
from support import ClubTest, HOME
from club.settings import StartupProblem
from club.startup import open_club


class Answers(ClubTest):
    config = {"meal_answers_close_day_before": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.dated = self.ok("POST", f"{self.url}/meals", {"name": "Lunch", "kind": "lunch", "date": "2027-05-02"})["id"]
        self.free = self.ok("POST", f"{self.url}/meals", {"name": "Snack", "kind": "lunch"})["id"]

    def answer(self, meal, eating, who, **more):
        return self.call("POST", f"{self.url}/meals/{meal}/attendance", {"eating": eating, **more}, who=who)

    def view(self, who):
        return {m["id"]: m for m in self.ok("GET", f"{self.url}/meals", who=who)["meals"]}

    def test_answer_by(self):
        v = self.view(self.ann)
        self.assertEqual(v[self.dated]["answer_by"], "2027-05-01T23:00:00Z")
        self.assertIsNone(v[self.free]["answer_by"])
        self.assertNotIn("answer_by", self.view(1)[self.dated])

    def test_refused_after_close(self):
        self.set_time("2027-05-01T22:59:00Z")
        self.assertEqual(self.answer(self.dated, False, self.ann)[0], 200)
        self.set_time("2027-05-01T23:00:00Z")
        status, reply = self.answer(self.dated, True, self.ann)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertFalse(self.view(self.ann)[self.dated]["eating"])
        self.assertEqual(self.answer(self.free, False, self.ann)[0], 200)

    def test_organiser_overrides_and_member_cannot_name_others(self):
        self.set_time("2027-05-02T10:00:00Z")
        self.assertEqual(self.answer(self.dated, False, self.bob, member_id=self.ann)[0], 403)
        self.assertEqual(self.answer(self.dated, False, self.bob, member_id=self.bob)[0], 409)
        self.assertEqual(self.answer(self.dated, False, 1, member_id=self.ann)[0], 200)
        self.assertFalse(self.view(self.ann)[self.dated]["eating"])
        self.assertEqual(self.answer(self.dated, False, 1, member_id=999)[0], 404)
        self.assertEqual(self.answer(self.dated, False, 1, member_id=self.ann + 50)[0], 404)

    def test_member_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.ann)
        self.assertEqual(self.view(self.ann)[self.dated]["answer_by"], "2027-05-01T12:00:00Z")


class Off(ClubTest):
    def test_default_never_closes(self):
        ann = self.member("Ann Lee")
        t = self.trip()
        self.join(t, ann)
        m = self.ok("POST", f"/trips/{t}/meals", {"name": "L", "kind": "lunch", "date": "2027-05-01"})["id"]
        self.set_time("2027-05-01T07:00:00Z")
        self.assertIsNone(self.ok("GET", f"/trips/{t}/meals", who=ann)["meals"][0]["answer_by"])
        self.ok("POST", f"/trips/{t}/meals/{m}/attendance", {"eating": False}, who=ann)

    def test_bad_values(self):
        for bad in ("yes", 1, None):
            (self.data / "config.json").write_text(json.dumps({"meal_answers_close_day_before": bad}))
            with self.assertRaises(StartupProblem):
                open_club({"DATA_DIR": str(self.data)}, HOME)
