import json

from support import ClubTest

QS = [{"text": "Crampons?", "choices": ["Yes", "No"], "required": True},
      {"text": "Which train?", "choices": None},
      {"text": "Anything else?", "required": False}]


class Questions(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"questions": QS})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)   # waiting

    def answer(self, who, answers, **more):
        return self.ok("PUT", f"{self.url}/answers", {"answers": answers, **more}, who=who)

    def mine(self, who):
        return self.ok("GET", f"{self.url}/answers", who=who)["answers"]

    def test_listing_and_numbers(self):
        shown = self.ok("GET", self.url, who=self.ann)["questions"]
        self.assertEqual(shown, [{"id": 1, "text": "Crampons?", "choices": ["Yes", "No"], "required": True},
                                 {"id": 2, "text": "Which train?", "choices": None, "required": False},
                                 {"id": 3, "text": "Anything else?", "choices": None, "required": False}])
        self.assertEqual(self.ok("GET", "/trips", who=self.ann)["trips"][0]["questions"], shown)
        self.assertIsNone(self.ok("GET", self.url)["answers_by"])
        other = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{other}")["questions"], [])

    def test_validation(self):
        big = [{"text": str(i)} for i in range(11)]
        for bad in (big, "x", None, [3], [{"text": ""}], [{"text": "x" * 201}], [{}], [{"text": 4}],
                    [{"text": "A", "choices": ["a"]}], [{"text": "A", "choices": ["a", "a"]}],
                    [{"text": "A", "choices": ["a", "b"] + ["c"] * 9}], [{"text": "A", "choices": "ab"}],
                    [{"text": "A", "choices": ["a", ""]}], [{"text": "A", "choices": ["a", "b" * 51]}],
                    [{"text": "A", "choices": [1, 2]}], [{"text": "A", "required": "yes"}],
                    [{"text": "A", "id": 9}], [{"text": "A", "id": True}], [{"text": "A", "id": "1"}],
                    [{"text": "A", "id": 1}, {"text": "B", "id": 1}]):
            self.refused(400, "PATCH", self.url, {"questions": bad})
        self.assertEqual(len(self.ok("GET", self.url)["questions"]), 3)
        self.ok("PATCH", self.url, {"questions": [{"text": str(i)} for i in range(10)]})
        self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-06-01T08:00:00Z", "places": 3,
                                              "questions": [{"text": ""}]})
        self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-06-01T08:00:00Z", "places": 3,
                                              "questions": [{"text": "A", "id": 1}]})
        for bad in ("2027-02-30", "tomorrow", 5, "2027-5-1"):
            self.refused(400, "PATCH", self.url, {"answers_by": bad})

    def test_create_with_questions(self):
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-06-01T08:00:00Z", "places": 3,
                                          "questions": QS, "answers_by": "2027-05-20"})["id"]
        shown = self.ok("GET", f"/trips/{made}")
        self.assertEqual([q["id"] for q in shown["questions"]], [1, 2, 3])
        self.assertEqual(shown["answers_by"], "2027-05-20")
        self.ok("PATCH", f"/trips/{made}", {"answers_by": None})
        self.assertIsNone(self.ok("GET", f"/trips/{made}")["answers_by"])

    def test_patch_keeps_ids_and_answers(self):
        self.answer(self.ann, {"1": "Yes", "2": "9:15", "3": "no"})
        self.ok("PATCH", self.url, {"questions": [
            {"id": 2, "text": "Train?", "choices": None},
            {"text": "New one"},
            {"id": 1, "text": "Crampons?", "choices": ["No", "Maybe"], "required": True}]})
        shown = self.ok("GET", self.url)["questions"]
        self.assertEqual([(q["id"], q["text"]) for q in shown], [(2, "Train?"), (4, "New one"), (1, "Crampons?")])
        self.assertEqual(self.mine(self.ann), {"2": "9:15"})   # 3 is gone, "Yes" is no longer a choice
        self.ok("PATCH", self.url, {"questions": [{"text": "Again"}]})
        self.assertEqual([q["id"] for q in self.ok("GET", self.url)["questions"]], [5])   # never reused
        self.assertEqual(self.mine(self.ann), {})
        self.refused(400, "PATCH", self.url, {"questions": [{"id": 3, "text": "Old"}]})
        self.refused(400, "PATCH", self.url, {"questions": [{"id": 1, "text": "Gone"}]})
        self.assertEqual([q["id"] for q in self.ok("GET", self.url)["questions"]], [5])

    def test_choice_kept_when_still_a_choice(self):
        self.answer(self.ann, {"1": "No"})
        self.ok("PATCH", self.url, {"questions": [{"id": 1, "text": "C?", "choices": ["No", "Maybe"]}]})
        self.assertEqual(self.mine(self.ann), {"1": "No"})

    def test_answering(self):
        self.answer(self.ann, {"1": "Yes", "2": "  8:40 "})
        self.assertEqual(self.mine(self.ann), {"1": "Yes", "2": "8:40"})
        self.answer(self.ann, {"2": None, "3": "Hi"})
        self.assertEqual(self.mine(self.ann), {"1": "Yes", "3": "Hi"})
        self.answer(self.cy, {"1": "No"})            # waiting can answer
        self.assertEqual(self.mine(self.cy), {"1": "No"})
        self.assertEqual(self.mine(self.bob), {})

    def test_bad_answers_keep_nothing(self):
        self.answer(self.ann, {"1": "Yes"})
        for bad in ({"1": "Maybe", "3": "x"}, {"9": "x"}, {"3": ""}, {"3": "x" * 501}, {"3": 4}, {"3": "ok", "1": 1},
                    {"3": "ok", "x": "y"}, "x", None, [1]):
            self.refused(400, "PUT", f"{self.url}/answers", {"answers": bad}, who=self.ann)
        self.refused(400, "PUT", f"{self.url}/answers", {}, who=self.ann)
        self.assertEqual(self.mine(self.ann), {"1": "Yes"})
        self.answer(self.ann, {"3": "x" * 500})

    def test_not_booked_cancelled_and_missing(self):
        self.refused(409, "PUT", f"{self.url}/answers", {"answers": {"1": "Yes"}}, who=self.dan)
        self.refused(404, "PUT", "/trips/99/answers", {"answers": {}}, who=self.ann)
        self.refused(403, "GET", f"{self.url}/answers", who=self.dan)
        self.ok("POST", f"{self.url}/cancel")
        self.refused(409, "PUT", f"{self.url}/answers", {"answers": {"1": "Yes"}}, who=self.ann)
        self.refused(409, "PUT", f"{self.url}/answers", {"answers": {"1": "Yes"}, "member_id": self.ann})
        self.assertEqual(self.mine(self.ann), {})

    def test_last_day(self):
        self.ok("PATCH", self.url, {"answers_by": "2027-04-10"})
        self.at("2027-04-10T22:00:00Z")           # still the 10th in London (BST: 23:00)
        self.answer(self.ann, {"3": "yes"})
        self.at("2027-04-10T23:30:00Z")           # the 11th in London
        self.refused(409, "PUT", f"{self.url}/answers", {"answers": {"3": "late"}}, who=self.ann)
        self.answer(1, {"3": "organiser"}, member_id=self.ann)
        self.assertEqual(self.mine(self.ann), {"3": "organiser"})
        self.ok("PATCH", self.url, {"answers_by": None})
        self.answer(self.ann, {"3": "again"})

    def test_last_day_in_the_members_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.ann)
        self.ok("PATCH", self.url, {"answers_by": "2027-04-10"})
        self.at("2027-04-10T12:30:00Z")           # the 11th in Auckland, the 10th in London
        self.refused(409, "PUT", f"{self.url}/answers", {"answers": {"3": "late"}}, who=self.ann)
        self.answer(self.bob, {"3": "on time"})

    def test_for_someone_else(self):
        self.refused(403, "PUT", f"{self.url}/answers", {"answers": {"3": "x"}, "member_id": self.bob}, who=self.ann)
        self.refused(409, "PUT", f"{self.url}/answers", {"answers": {"3": "x"}, "member_id": self.dan})
        self.refused(404, "PUT", f"{self.url}/answers", {"answers": {"3": "x"}, "member_id": 99})
        self.refused(400, "PUT", f"{self.url}/answers", {"answers": {"3": "x"}, "member_id": "1"})
        self.assertEqual(self.mine(self.bob), {})
        self.answer(self.ann, {"3": "mine"}, member_id=self.ann)
        before = len(self.ok("GET", "/log")["log"]) if False else len(self.export()["log"])
        self.answer(1, {"1": "No"}, member_id=self.bob)
        self.assertEqual(self.mine(self.bob), {"1": "No"})
        self.assertEqual(len(self.export()["log"]), before + 1)
        self.answer(self.ann, {"3": "again"})
        self.assertEqual(len(self.export()["log"]), before + 2)     # own answers are logged too (Change 65)

    def export(self):
        return self.ok("GET", "/export")

    def test_organiser_report(self):
        self.answer(self.ann, {"1": "Yes", "2": "8:40"})
        self.answer(self.cy, {"1": "No"})
        report = self.ok("GET", f"{self.url}/answers")
        self.assertEqual([(p["member_id"], p["name"], p["status"]) for p in report["people"]],
                         [(self.ann, "Ann Lee", "going"), (self.bob, "Bob Ray", "going"),
                          (self.cy, "Cy Dee", "waiting")])
        self.assertEqual(report["people"][0]["answers"], {"1": "Yes", "2": "8:40"})
        self.assertEqual(report["people"][0]["missing"], [])
        self.assertEqual(report["people"][1]["missing"], [1])
        self.assertEqual(report["counts"], {"1": {"Yes": 1, "No": 0}})   # waiting is not counted

    def test_guest_not_counted_and_promotion_keeps_answers(self):
        self.join(self.walk, self.dan, guest="Zed")
        self.answer(self.cy, {"1": "No"})
        self.leave(self.walk, self.bob)           # cy moves up
        self.assertEqual(self.mine(self.cy), {"1": "No"})
        report = self.ok("GET", f"{self.url}/answers")
        self.assertEqual(report["counts"], {"1": {"Yes": 0, "No": 1}})

    def test_answers_go_when_booking_ends(self):
        self.answer(self.ann, {"1": "Yes"})
        self.answer(self.cy, {"1": "No"})
        self.leave(self.walk, self.ann)
        self.leave(self.walk, self.cy)
        self.assertEqual(self.export()["trips"][0]["answers"], {})
        self.join(self.walk, self.ann)
        self.assertEqual(self.mine(self.ann), {})

    def test_removed_member_answers_go(self):
        self.answer(self.bob, {"1": "Yes"})
        self.ok("DELETE", f"/members/{self.bob}")
        self.assertEqual(self.export()["trips"][0]["answers"], {})

    def test_copy_takes_questions_not_answers(self):
        self.ok("PATCH", self.url, {"answers_by": "2027-04-20"})
        self.answer(self.ann, {"1": "Yes"})
        self.ok("PATCH", self.url, {"questions": QS[:2] + [{"text": "Last"}]})
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-09-01T08:00:00Z", "with": ["arrangements"], "dates": False})["id"]
        shown = self.ok("GET", f"/trips/{copy}")
        self.assertEqual([(q["id"], q["text"]) for q in shown["questions"]],
                         [(1, "Crampons?"), (2, "Which train?"), (3, "Last")])
        self.assertIsNone(shown["answers_by"])
        self.assertEqual(self.export()["trips"][1]["answers"], {})

    def test_export_and_old_export(self):
        self.answer(self.ann, {"1": "Yes"})
        self.ok("PATCH", self.url, {"answers_by": "2027-04-20"})
        export = self.export()
        trip = export["trips"][0]
        self.assertEqual(trip["answers"], {str(self.ann): {"1": "Yes"}})
        self.assertEqual(trip["answers_by"], "2027-04-20")
        self.assertEqual(len(trip["questions"]), 3)
        for key in ("questions", "questions_made", "answers_by", "answers"):
            del trip[key]
        (self.data / "old.json").write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        shown = self.ok("GET", self.url)
        self.assertEqual(shown["questions"], [])
        self.assertIsNone(shown["answers_by"])
        self.assertEqual(self.mine(self.ann), {})

    def test_state_survives_restart(self):
        self.answer(self.ann, {"1": "Yes"})
        self.open()
        self.assertEqual(self.mine(self.ann), {"1": "Yes"})
        self.ok("PATCH", self.url, {"questions": [{"text": "n"}]})
        self.assertEqual(self.ok("GET", self.url)["questions"][0]["id"], 4)
