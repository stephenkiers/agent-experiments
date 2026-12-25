from support import ClubTest

ALL = ["kit", "questions", "deposit", "places_kept", "needs_at_least", "cancel_if_short", "duties",
       "budget", "leader_extra"]


class CopyArrangements(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.ok("POST", "/trips", {
            "title": "Ice weekend", "starts_at": "2027-05-01T08:00:00Z", "places": 10, "grade": "hard",
            "distance_km": 12, "days": 2, "timezone": "Europe/Paris", "needs_trips": 3, "needs_trips_grade": "easy",
            "kit": [{"name": "Ice axe", "count": 12}], "questions": [{"text": "Crampons?"}],
            "deposit": "10", "deposit_by": "2027-04-20", "places_kept": 2, "needs_at_least": 4,
            "cancel_if_short": True, "decide_by": "2027-04-25", "duties": [{"name": "Cook", "people": 1}],
            "budget": "50", "leader_extra": True, "opens_on": "2027-04-05",
            "answers_by": "2027-04-22"})["id"]

    def copy(self, **more):
        return self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-06-01T08:00:00Z", **more})

    def shown(self, trip):
        return self.ok("GET", f"/trips/{trip}")

    def test_plain_copy_keeps_only_the_walk(self):
        reply = self.copy()
        v = self.shown(reply["id"])
        self.assertEqual((v["grade"], v["distance_km"], v["days"], v["timezone"], v["needs_trips"],
                          v["needs_trips_grade"]), ("hard", 12, 2, "Europe/Paris", 3, "easy"))
        self.assertEqual((v["deposit_pence"], v["places_kept"], v["needs_at_least"], v["cancel_if_short"],
                          v["budget_pence"], v["leader_extra"]), (None, 0, None, False, None, False))
        self.assertEqual((v["opens_on"], v["answers_by"], v["deposit_by"], v["decide_by"]), (None,) * 4)
        self.assertEqual(self.ok("GET", f"/trips/{reply['id']}/kit")["kit"], [])
        self.assertEqual(v["questions"], [])
        self.assertEqual(reply["dates"], {})
        self.assertEqual(reply["left_out"], ALL + ["opens_on", "answers_by", "deposit_by", "decide_by"])

    def test_dates_makes_no_difference_without_the_word(self):
        self.assertEqual(self.copy(dates=True)["dates"], {})
        self.assertEqual(self.copy(dates=False)["left_out"][-4:],
                         ["opens_on", "answers_by", "deposit_by", "decide_by"])

    def test_with_arrangements(self):
        reply = self.copy(**{"with": ["arrangements"]})
        v = self.shown(reply["id"])
        self.assertEqual((v["deposit_pence"], v["places_kept"], v["needs_at_least"], v["cancel_if_short"],
                          v["budget_pence"], v["leader_extra"]), (1000, 2, 4, True, 5000, True))
        self.assertEqual(self.ok("GET", f"/trips/{reply['id']}/kit")["kit"][0]["name"], "Ice axe")
        self.assertEqual([q["text"] for q in v["questions"]], ["Crampons?"])
        self.assertEqual(v["deposit_by"], "2027-05-21")
        self.assertEqual(reply["left_out"], [])
        self.assertEqual(reply["dates"]["deposit_by"], "2027-05-21")

    def test_dates_false_with_the_word(self):
        reply = self.copy(**{"with": ["arrangements"], "dates": False})
        v = self.shown(reply["id"])
        self.assertEqual((v["deposit_pence"], v["deposit_by"]), (1000, None))
        self.assertEqual(reply["dates"], {})
        self.assertEqual(reply["left_out"], ["opens_on", "answers_by", "deposit_by", "decide_by"])

    def test_example_and_only_what_is_set(self):
        t = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-05-01T08:00:00Z", "places": 5,
                                       "grade": "hard", "kit": [{"name": "A", "count": 1}],
                                       "deposit": "5"})["id"]
        reply = self.ok("POST", f"/trips/{t}/copy", {"starts_at": "2027-06-01T08:00:00Z"})
        self.assertEqual(reply["left_out"], ["kit", "deposit"])
        self.assertEqual(self.shown(reply["id"])["grade"], "hard")

    def test_with_words_together_and_bad(self):
        reply = self.copy(**{"with": ["rooms", "meals", "arrangements"]})
        self.assertEqual(reply["left_out"], [])
        before = len(self.ok("GET", "/trips"))
        for bad in (["stuff"], ["arrangement"], "arrangements", ["arrangements", 3]):
            self.refused(400, "POST", f"/trips/{self.walk}/copy",
                         {"starts_at": "2027-06-01T08:00:00Z", "with": bad})
        self.assertEqual(len(self.ok("GET", "/trips")), before)

    def test_old_copy_stays(self):
        reply = self.copy(**{"with": ["arrangements"]})
        self.copy()
        self.assertEqual(self.shown(reply["id"])["deposit_pence"], 1000)
