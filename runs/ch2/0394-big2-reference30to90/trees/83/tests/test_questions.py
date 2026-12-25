"""Questions asked when people book: setting them, answering, who sees what, and the export."""

import json
import unittest

from support import ClubTest, START

CRAMPONS = {"text": "Crampons?", "choices": ["Yes", "No"], "required": True}
TRAIN = {"text": "Which train?"}


class QuestionsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Poe")
        self.walk = self.trip()

    def shown(self, trip=None, who=1):
        return self.ok("GET", f"/trips/{trip or self.walk}", who=who)

    def ask(self, questions, trip=None, **extra):
        return self.call("PATCH", f"/trips/{trip or self.walk}", {"questions": questions, **extra})

    def put(self, answers, who, **extra):
        return self.call("PUT", f"/trips/{self.walk}/answers", {"answers": answers, **extra}, who=who)

    def mine(self, who):
        return self.ok("GET", f"/trips/{self.walk}/answers", who=who)["answers"]

    def test_none_by_default(self):
        shown = self.shown()
        self.assertEqual((shown["questions"], shown["answers_by"]), ([], None))

    def test_create_with_questions_and_listing(self):
        trip = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 5,
                                          "questions": [CRAMPONS, TRAIN], "answers_by": "2027-04-20"})["id"]
        for who in (1, self.ann):
            shown = self.shown(trip, who)
            self.assertEqual(shown["questions"], [
                {"id": 1, "text": "Crampons?", "choices": ["Yes", "No"], "required": True},
                {"id": 2, "text": "Which train?", "choices": None, "required": False}])
            self.assertEqual(shown["answers_by"], "2027-04-20")
        listed = {t["id"]: t for t in self.ok("GET", "/trips")["trips"]}
        self.assertEqual(listed[trip]["questions"][1]["id"], 2)
        self.assertEqual(listed[self.walk]["questions"], [])

    def test_bad_questions(self):
        long_text = "x" * 201
        bad = [None, "x", {}, [CRAMPONS] * 11, ["text"], [{}], [{"text": ""}], [{"text": "  "}],
               [{"text": long_text}], [{"text": 5}], [{"text": "a", "choices": ["x"]}],
               [{"text": "a", "choices": "xy"}], [{"text": "a", "choices": ["x", "x"]}],
               [{"text": "a", "choices": ["x", ""]}], [{"text": "a", "choices": ["x", "y" * 51]}],
               [{"text": "a", "choices": [str(n) for n in range(11)]}], [{"text": "a", "choices": ["x", 3]}],
               [{"text": "a", "required": "yes"}], [{"text": "a", "required": None}],
               [{"text": "a", "id": 1}], [{"text": "a", "id": "1"}]]
        for questions in bad:
            self.assertEqual(self.ask(questions)[0], 400, questions)
        self.assertEqual(self.ask([{"text": "a", "choices": [str(n) for n in range(10)]}] * 10)[0], 200)
        self.assertEqual(self.ask([{"text": "x" * 200, "choices": ["a", "b" * 50]}])[0], 200)
        for day in ("2027-13-01", "2027-4-1", "tomorrow", 5, True):
            self.assertEqual(self.call("PATCH", f"/trips/{self.walk}", {"answers_by": day})[0], 400, day)
        self.assertEqual(self.call("POST", "/trips", {"title": "T", "starts_at": START, "places": 5,
                                                      "questions": "no"})[0], 400)

    def test_patch_keeps_ids_and_answers(self):
        self.ask([CRAMPONS, TRAIN, {"text": "Lift?", "choices": ["Yes", "No", "Maybe"]}])
        self.join(self.walk, self.ann)
        self.assertEqual(self.put({"1": "Yes", "2": "8:15", "3": "Maybe"}, self.ann)[0], 200)
        # 1 stays but loses "Yes"; 2 goes; 3 stays whole; a new one comes first.
        status, reply = self.ask([{"text": "New"}, {"id": 3, "text": "Lift home?", "choices": ["Yes", "Maybe"]},
                                  {"id": 1, "text": "Spikes?", "choices": ["No", "Perhaps"]}])
        self.assertEqual(status, 200, reply)
        shown = self.shown()["questions"]
        self.assertEqual([(q["id"], q["text"]) for q in shown], [(4, "New"), (3, "Lift home?"), (1, "Spikes?")])
        self.assertEqual(self.mine(self.ann), {"3": "Maybe"})
        # Ids are never reused, even for what was dropped.
        self.ask([{"id": 4, "text": "New"}, {"text": "Again"}])
        self.assertEqual([q["id"] for q in self.shown()["questions"]], [4, 5])
        self.assertEqual(self.mine(self.ann), {})

    def test_patch_without_questions_leaves_them(self):
        self.ask([CRAMPONS], answers_by="2027-04-20")
        self.ok("PATCH", f"/trips/{self.walk}", {"title": "New title"})
        shown = self.shown()
        self.assertEqual((len(shown["questions"]), shown["answers_by"]), (1, "2027-04-20"))
        self.ok("PATCH", f"/trips/{self.walk}", {"answers_by": None})
        self.assertEqual(self.shown()["answers_by"], None)
        self.assertEqual(len(self.shown()["questions"]), 1)

    def test_patch_refused_changes_nothing(self):
        self.ask([CRAMPONS])
        self.join(self.walk, self.ann)
        self.put({"1": "Yes"}, self.ann)
        for questions in ([{"id": 1, "text": "x"}, {"id": 1, "text": "y"}], [{"id": 9, "text": "x"}],
                          [{"id": 1, "text": "ok"}, {"text": ""}]):
            self.assertEqual(self.ask(questions, title="Other")[0], 400)
        self.assertEqual(self.shown()["title"], "Peak walk")
        self.assertEqual(self.shown()["questions"][0]["text"], "Crampons?")
        self.assertEqual(self.mine(self.ann), {"1": "Yes"})

    def test_questions_only_by_organisers(self):
        self.refused(403, "PATCH", f"/trips/{self.walk}", {"questions": [TRAIN]}, who=self.ann)

    def test_answering(self):
        self.ask([CRAMPONS, TRAIN])
        self.join(self.walk, self.ann)
        self.assertEqual(self.put({"1": "Yes", "2": "  8:15 "}, self.ann)[0], 200)
        self.assertEqual(self.mine(self.ann), {"1": "Yes", "2": "8:15"})
        self.put({"1": "No"}, self.ann)          # the other stays
        self.assertEqual(self.mine(self.ann), {"1": "No", "2": "8:15"})
        self.put({"2": None}, self.ann)          # null clears
        self.assertEqual(self.mine(self.ann), {"1": "No"})
        self.put({}, self.ann)
        self.assertEqual(self.mine(self.ann), {"1": "No"})

    def test_bad_answers_keep_nothing(self):
        self.ask([CRAMPONS, TRAIN])
        self.join(self.walk, self.ann)
        self.put({"1": "Yes"}, self.ann)
        for answers in ({"1": "No", "3": "x"}, {"1": "No", "2": ""}, {"1": "No", "2": "x" * 501},
                        {"1": "Maybe"}, {"1": 5}, {"2": ["a"]}, {"x": "a"}, {"01": "a"}, {"0": "a"}, [], "Yes", None):
            self.assertEqual(self.put(answers, self.ann)[0], 400, answers)
        self.assertEqual(self.put({"2": "x" * 500}, self.ann)[0], 200)
        self.assertEqual(self.mine(self.ann)["1"], "Yes")

    def test_who_may_answer(self):
        self.ask([CRAMPONS])
        self.assertEqual(self.put({"1": "Yes"}, self.ann)[0], 409)      # no booking
        self.join(self.walk, self.ann)
        self.assertEqual(self.put({"1": "Yes"}, self.ann, member_id=self.bob)[0], 403)
        self.assertEqual(self.put({"1": "Yes"}, 1, member_id=self.bob)[0], 409)  # organiser: bob not booked
        self.assertEqual(self.put({"1": "Yes"}, 1, member_id=self.ann)[0], 200)
        self.assertEqual(self.mine(self.ann), {"1": "Yes"})
        self.assertEqual(self.put({"1": "Yes"}, self.ann, member_id=self.ann)[0], 200)
        self.assertEqual(self.put({"1": "Yes"}, 1, member_id=99)[0], 404)
        self.assertEqual(self.put({"1": "Yes"}, None)[0], 401)

    def test_waiting_may_answer_and_keep_answers_on_a_place(self):
        small = self.trip(places=1)
        self.join(small, self.ann)
        self.join(small, self.bob)
        self.ask([CRAMPONS], trip=small)
        url = f"/trips/{small}/answers"
        self.ok("PUT", url, {"answers": {"1": "No"}}, who=self.bob)
        self.ok("POST", f"/trips/{small}/dropout", {}, who=self.ann)
        self.assertTrue(self.shown(small, self.bob)["me"]["status"] == "going")
        self.assertEqual(self.ok("GET", url, who=self.bob)["answers"], {"1": "No"})

    def test_answers_go_when_booking_ends(self):
        self.ask([CRAMPONS])
        self.join(self.walk, self.ann)
        self.put({"1": "Yes"}, self.ann)
        self.ok("POST", f"/trips/{self.walk}/dropout", {}, who=self.ann)
        self.join(self.walk, self.ann)
        self.assertEqual(self.mine(self.ann), {})
        self.put({"1": "Yes"}, self.ann)
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/answers")["people"], [])

    def test_cancelled_trip(self):
        self.ask([CRAMPONS])
        self.join(self.walk, self.ann)
        self.put({"1": "Yes"}, self.ann)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(self.put({"1": "No"}, self.ann)[0], 409)
        self.assertEqual(self.put({"1": "No"}, 1, member_id=self.ann)[0], 409)
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(self.mine(self.ann), {"1": "Yes"})

    def test_last_day(self):
        self.ask([CRAMPONS], answers_by="2027-04-01")
        self.join(self.walk, self.ann)
        self.assertEqual(self.put({"1": "Yes"}, self.ann)[0], 200)      # the last day itself
        self.at("2027-04-02T00:30:00Z")
        self.assertEqual(self.put({"1": "No"}, self.ann)[0], 409)
        self.assertEqual(self.put({"1": "No"}, 1, member_id=self.ann)[0], 200)
        self.assertEqual(self.mine(self.ann), {"1": "No"})
        self.assertEqual(self.ask([{**CRAMPONS, "id": 1}], answers_by="2027-04-03")[0], 200)
        self.assertEqual(self.put({"1": "Yes"}, self.ann)[0], 200)

    def test_member_sees_only_own_answers(self):
        self.ask([CRAMPONS])
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.put({"1": "Yes"}, self.ann)
        self.assertEqual(self.mine(self.bob), {})
        self.refused(403, "GET", f"/trips/{self.walk}/answers", who=self.cy)
        self.refused(404, "GET", "/trips/99/answers")

    def test_organiser_view(self):
        small = self.trip(places=2)
        self.ask([CRAMPONS, TRAIN, {"text": "Lift?", "choices": ["A", "B"], "required": True}], trip=small)
        self.join(small, self.ann, guest="Gus")      # two places, going
        self.join(small, self.bob)                   # waiting
        self.join(small, self.cy)                    # waiting
        url = f"/trips/{small}/answers"
        self.ok("PUT", url, {"answers": {"1": "Yes", "2": "9:00", "3": "A"}}, who=self.ann)
        self.ok("PUT", url, {"answers": {"1": "Yes"}}, who=self.bob)
        view = self.ok("GET", url)
        self.assertEqual(view["people"], [
            {"member_id": self.ann, "name": "Ann Lee", "status": "going",
             "answers": {"1": "Yes", "2": "9:00", "3": "A"}, "missing": []},
            {"member_id": self.bob, "name": "Bob Ray", "status": "waiting", "answers": {"1": "Yes"},
             "missing": [3]},
            {"member_id": self.cy, "name": "Cy Poe", "status": "waiting", "answers": {}, "missing": [1, 3]}])
        self.assertEqual(view["counts"], {"1": {"Yes": 1, "No": 0}, "3": {"A": 1, "B": 0}})

    def test_going_listed_before_waiting_after_moving_up(self):
        small = self.trip(places=1)
        self.join(small, self.ann)
        self.join(small, self.bob)
        names = [p["name"] for p in self.ok("GET", f"/trips/{small}/answers")["people"]]
        self.assertEqual(names, ["Ann Lee", "Bob Ray"])

    def test_copy_takes_questions_not_answers(self):
        self.ask([CRAMPONS], answers_by="2027-04-20")
        self.join(self.walk, self.ann)
        self.put({"1": "Yes"}, self.ann)
        copy = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        shown = self.shown(copy)
        self.assertEqual([q["text"] for q in shown["questions"]], ["Crampons?"])
        self.assertEqual(shown["answers_by"], "2027-05-21")  # Change 70: moved 31 days with the copy

    def test_export_and_import(self):
        self.ask([CRAMPONS, TRAIN], answers_by="2027-04-20")
        self.ask([{"id": 2, "text": "Which train?"}, {"text": "Last"}])
        self.join(self.walk, self.ann)
        self.put({"2": "8:15"}, self.ann)
        exported = self.ok("GET", "/export")
        (self.data / "import.json").write_text(json.dumps(exported))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(self.data / "import.json"))
        self.assertEqual(self.mine(self.ann), {"2": "8:15"})
        self.assertEqual([q["id"] for q in self.shown()["questions"]], [2, 3])
        self.ask([{"text": "More"}])
        self.assertEqual(self.shown()["questions"][0]["id"], 4)   # numbers still never come again

    def test_old_export_loads(self):
        exported = self.ok("GET", "/export")
        for trip in exported["trips"]:
            for key in ("questions", "next_question_id", "answers_by"):
                trip.pop(key, None)
        (self.data / "import.json").write_text(json.dumps(exported))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(self.data / "import.json"))
        shown = self.shown()
        self.assertEqual((shown["questions"], shown["answers_by"]), ([], None))
        self.ask([TRAIN])
        self.assertEqual(self.shown()["questions"][0]["id"], 1)


if __name__ == "__main__":
    unittest.main()
