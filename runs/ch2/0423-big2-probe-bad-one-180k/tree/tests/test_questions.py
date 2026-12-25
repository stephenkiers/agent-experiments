"""Questions asked when people book."""

import json
import unittest

from support import NOW, START, ClubTest

QS = [{"text": "Car?", "choices": ["Yes", "No"], "required": True}, {"text": "Anything else?"}]


class QuestionsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.ok("POST", "/trips", {"title": "Q", "starts_at": START, "places": 1, "questions": QS})["id"]
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)  # waiting

    def view(self):
        return self.ok("GET", self.url)

    def test_shown_with_ids(self):
        view = self.view()
        self.assertEqual(view["questions"], [
            {"id": 1, "text": "Car?", "choices": ["Yes", "No"], "required": True},
            {"id": 2, "text": "Anything else?", "choices": None, "required": False}])
        self.assertIsNone(view["answers_by"])

    def test_bad_questions(self):
        bad = [None, "x", [1], [{"text": ""}], [{"text": "a" * 201}], [{"text": "a", "choices": ["x"]}],
               [{"text": "a", "choices": ["x", "x"]}], [{"text": "a", "choices": ["x", ""]}],
               [{"text": "a", "required": "yes"}], [{"text": "a"}] * 11, [{"id": 1, "text": "a"}],
               [{"text": "a", "choices": [str(n) for n in range(11)]}]]
        for value in bad:
            self.refused(400, "POST", "/trips", {"title": "Q", "starts_at": START, "places": 1, "questions": value})
        for value in [[{"id": 9, "text": "a"}], [{"id": 1, "text": "a"}, {"id": 1, "text": "b"}], [{"id": True, "text": "a"}]]:
            self.refused(400, "PATCH", self.url, {"questions": value})
        self.refused(400, "PATCH", self.url, {"answers_by": "2027-13-01"})
        self.assertEqual(len(self.view()["questions"]), 2)

    def test_ids_never_reused_and_answers_kept(self):
        self.ok("PUT", self.url + "/answers", {"answers": {"1": "Yes", "2": "Tea"}}, who=self.ann)
        self.ok("PATCH", self.url, {"questions": [
            {"id": 1, "text": "Lift?", "choices": ["Yes", "Maybe"], "required": False}, {"text": "New"}]})
        qs = self.view()["questions"]
        self.assertEqual([q["id"] for q in qs], [1, 3])
        self.assertEqual(self.ok("GET", self.url + "/answers", who=self.ann), {"answers": {"1": "Yes"}})
        self.ok("PATCH", self.url, {"questions": [{"id": 1, "text": "Lift?", "choices": ["No", "Maybe"]}]})
        self.assertEqual(self.ok("GET", self.url + "/answers", who=self.ann), {"answers": {}})
        self.ok("PATCH", self.url, {"questions": [{"text": "Again"}]})
        self.assertEqual([q["id"] for q in self.view()["questions"]], [4])

    def test_answering(self):
        url = self.url + "/answers"
        self.ok("PUT", url, {"answers": {"1": "Yes"}}, who=self.bob)  # waiting may answer
        self.ok("PUT", url, {"answers": {"2": "  Tea  "}}, who=self.bob)
        self.assertEqual(self.ok("GET", url, who=self.bob), {"answers": {"1": "Yes", "2": "Tea"}})
        self.ok("PUT", url, {"answers": {"1": None}}, who=self.bob)
        self.assertEqual(self.ok("GET", url, who=self.bob), {"answers": {"2": "Tea"}})
        for answers in [{"1": "Maybe"}, {"9": "x"}, {"x": "y"}, {"2": ""}, {"2": "a" * 501}, {"2": 5}, [], {"2": "ok", "1": "zz"}]:
            self.refused(400, "PUT", url, {"answers": answers}, who=self.bob)
        self.assertEqual(self.ok("GET", url, who=self.bob), {"answers": {"2": "Tea"}})
        self.refused(403, "GET", url, who=self.cat)
        self.refused(409, "PUT", url, {"answers": {"2": "x"}}, who=self.cat)

    def test_organiser_view_and_counts(self):
        url = self.url + "/answers"
        self.ok("PUT", url, {"answers": {"1": "Yes"}}, who=self.ann)
        self.ok("PUT", url, {"answers": {"1": "No"}}, who=self.bob)
        got = self.ok("GET", url)
        self.assertEqual([(p["member_id"], p["status"], p["missing"]) for p in got["people"]],
                         [(self.ann, "going", []), (self.bob, "waiting", [])])
        self.assertEqual(got["counts"], {"1": {"Yes": 1, "No": 0}})
        self.ok("PUT", url, {"answers": {"1": None}}, who=self.ann)
        self.assertEqual(self.ok("GET", url)["people"][0]["missing"], [1])

    def test_waiting_moves_up_and_leaving_clears(self):
        url = self.url + "/answers"
        self.ok("PUT", url, {"answers": {"2": "Tea"}}, who=self.bob)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.ok("GET", url)["people"][0]["status"], "going")
        self.assertEqual(self.ok("GET", url, who=self.bob), {"answers": {"2": "Tea"}})
        self.leave(self.walk, self.bob)
        self.join(self.walk, self.bob)
        self.assertEqual(self.ok("GET", url, who=self.bob), {"answers": {}})

    def test_answers_by_in_member_zone(self):
        self.ok("PATCH", self.url, {"answers_by": "2027-04-01"})
        self.assertEqual(self.view()["answers_by"], "2027-04-01")
        url = self.url + "/answers"
        self.set_time("2027-04-01T20:00:00Z")
        self.ok("PUT", url, {"answers": {"2": "a"}}, who=self.ann)
        self.ok("PATCH", "/me", {"timezone": "Asia/Tokyo"}, who=self.ann)  # already 2 April there
        self.refused(409, "PUT", url, {"answers": {"2": "b"}}, who=self.ann)
        self.ok("PUT", url, {"answers": {"2": "c"}, "member_id": self.ann})  # organiser: after the day too
        self.assertEqual(self.ok("GET", url, who=self.ann), {"answers": {"2": "c"}})
        self.ok("PATCH", self.url, {"answers_by": None})
        self.ok("PUT", url, {"answers": {"2": "d"}}, who=self.ann)

    def test_organiser_for_member_and_log(self):
        url = self.url + "/answers"
        self.refused(403, "PUT", url, {"answers": {"2": "x"}, "member_id": self.ann}, who=self.bob)
        self.refused(409, "PUT", url, {"answers": {"2": "x"}, "member_id": self.cat})
        before = len(self.ok("GET", "/log")["log"])
        self.ok("PUT", url, {"answers": {"2": "x"}, "member_id": self.ann})
        self.ok("PUT", url, {"answers": {"2": "x"}, "member_id": self.ann})  # no change
        self.ok("PUT", url, {"answers": {"2": "y"}}, who=self.ann)  # own: logged as such
        log = self.ok("GET", "/log")["log"]
        self.assertEqual(len(log), before + 2)
        self.assertEqual([e["own"] for e in log[before:]], [False, True])

    def test_cancelled(self):
        self.ok("POST", self.url + "/cancel")
        self.refused(409, "PUT", self.url + "/answers", {"answers": {"2": "x"}}, who=self.ann)

    def test_copy_and_export(self):
        self.ok("PATCH", self.url, {"questions": [{"id": 2, "text": "Else"}, {"text": "Third"}], "answers_by": "2027-04-20"})
        self.ok("PUT", self.url + "/answers", {"answers": {"2": "Tea"}}, who=self.ann)
        new = self.ok("POST", self.url + "/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        copy = self.ok("GET", f"/trips/{new}")
        self.assertEqual([(q["id"], q["text"]) for q in copy["questions"]], [(1, "Else"), (2, "Third")])
        self.assertEqual(copy["answers_by"], "2027-05-21")
        self.assertEqual(self.ok("GET", f"/trips/{new}/answers")["people"], [])
        data = self.ok("GET", "/export")
        saved = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertEqual(saved["answers"], {str(self.ann): {"2": "Tea"}})
        self.assertEqual(saved["next_question_id"], 4)

    def test_old_export_loads(self):
        data = self.ok("GET", "/export")
        for t in data["trips"]:
            for key in ("questions", "next_question_id", "answers_by", "answers"):
                t.pop(key, None)
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        view = self.ok("GET", self.url)
        self.assertEqual(view["questions"], [])
        self.ok("PATCH", self.url, {"questions": [{"text": "n"}]})
        self.assertEqual(self.view()["questions"][0]["id"], 1)


if __name__ == "__main__":
    unittest.main()
