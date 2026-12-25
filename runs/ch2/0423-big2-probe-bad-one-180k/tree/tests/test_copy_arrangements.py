"""A copy has the walk, not the arrangements, unless it asks for them."""

import unittest

from support import START, ClubTest

ALL = ["kit", "questions", "deposit", "places_kept", "needs_at_least", "cancel_if_short", "duties", "budget",
       "leader_extra", "opens_on", "answers_by", "deposit_by", "decide_by"]


class CopyArrangementsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.ok("POST", "/trips", {
            "title": "Ice", "starts_at": START, "places": 10, "grade": "hard", "distance_km": 12, "days": 2,
            "timezone": "Europe/Paris", "needs_trips": 2, "needs_trips_grade": "easy",
            "kit": [{"name": "Axe", "count": 12}, {"name": "Rope", "count": 2}],
            "questions": [{"text": "Lift?", "choices": ["Yes", "No"]}], "deposit": "20", "places_kept": 2,
            "needs_at_least": 3, "cancel_if_short": True, "duties": [{"name": "Fire", "people": 1}],
            "budget": "30", "leader_extra": True, "opens_on": "2027-04-10", "answers_by": "2027-04-20",
            "deposit_by": "2027-04-15", "decide_by": "2027-04-25"})["id"]
        self.url = f"/trips/{self.walk}/copy"

    def copy(self, **body):
        return self.ok("POST", self.url, {"starts_at": "2027-06-01T08:00:00Z", **body})

    def view(self, trip):
        return self.ok("GET", f"/trips/{trip}")

    def test_without_the_word_only_the_walk_comes(self):
        reply = self.copy()
        self.assertEqual(reply["left_out"], ALL)
        self.assertEqual(reply["dates"], {})
        view = self.view(reply["id"])
        self.assertEqual((view["grade"], view["distance_km"], view["days"], view["timezone"], view["needs_trips"],
                          view["needs_trips_grade"]), ("hard", 12, 2, "Europe/Paris", 2, "easy"))
        self.assertEqual(view["kit"], [])
        self.assertEqual(view["questions"], [])
        self.assertIsNone(view["deposit_pence"])
        self.assertEqual(view["places_kept"], 0)
        self.assertIsNone(view["needs_at_least"])
        self.assertFalse(view["cancel_if_short"])
        self.assertEqual(self.ok("GET", f"/trips/{reply['id']}/duties")["duties"], [])
        self.assertIsNone(view["budget_pence"])
        self.assertFalse(view["leader_extra"])
        for key in ("opens_on", "answers_by", "deposit_by", "decide_by"):
            self.assertIsNone(view[key])

    def test_the_example(self):
        plain = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 5, "grade": "hard",
                                           "kit": [{"name": "Axe", "count": 1}, {"name": "Rope", "count": 1}],
                                           "deposit": "5"})["id"]
        reply = self.ok("POST", f"/trips/{plain}/copy", {"starts_at": "2027-06-01T08:00:00Z"})
        self.assertEqual(reply["left_out"], ["kit", "deposit"])
        self.assertEqual(self.view(reply["id"])["grade"], "hard")

    def test_with_the_word_all_comes_as_before(self):
        reply = self.copy(**{"with": ["arrangements"]})
        self.assertEqual(reply["left_out"], [])
        self.assertEqual(reply["dates"], {"opens_on": "2027-05-11", "answers_by": "2027-05-21",
                                          "deposit_by": "2027-05-16", "decide_by": "2027-05-26"})
        view = self.view(reply["id"])
        self.assertEqual([k["name"] for k in view["kit"]], ["Axe", "Rope"])
        self.assertEqual(len(view["questions"]), 1)
        self.assertEqual((view["deposit_pence"], view["places_kept"], view["needs_at_least"],
                          view["cancel_if_short"], view["budget_pence"], view["leader_extra"]),
                         (2000, 2, 3, True, 3000, True))
        self.assertEqual([d["name"] for d in self.ok("GET", f"/trips/{reply['id']}/duties")["duties"]], ["Fire"])

    def test_dates_false_leaves_dates_out_and_says_so(self):
        reply = self.copy(**{"with": ["arrangements"]}, dates=False)
        self.assertEqual(reply["dates"], {})
        self.assertEqual(reply["left_out"], ["opens_on", "answers_by", "deposit_by", "decide_by"])
        self.assertIsNone(self.view(reply["id"])["decide_by"])

    def test_dates_makes_no_difference_without_the_word(self):
        self.assertEqual(self.copy(dates=True)["left_out"], ALL)
        self.assertEqual(self.copy(dates=False)["left_out"], ALL)

    def test_with_the_other_words_beside_it(self):
        reply = self.copy(**{"with": ["rooms", "meals", "arrangements"]})
        self.assertEqual(reply["left_out"], [])
        reply = self.copy(**{"with": ["rooms", "meals"]})
        self.assertEqual(reply["left_out"], ALL)

    def test_left_out_lists_only_what_is_set(self):
        bare = self.trip()
        self.assertEqual(self.ok("POST", f"/trips/{bare}/copy", {"starts_at": "2027-06-01T08:00:00Z"})["left_out"], [])
        self.ok("PATCH", f"/trips/{bare}", {"leader_extra": True, "decide_by": "2027-04-20"})
        reply = self.ok("POST", f"/trips/{bare}/copy", {"starts_at": "2027-06-01T08:00:00Z"})
        self.assertEqual(reply["left_out"], ["leader_extra", "decide_by"])

    def test_other_words_are_refused_and_no_trip_is_made(self):
        before = len(self.ok("GET", "/trips")["trips"])
        for bad in (["everything"], ["Arrangements"], "arrangements", [1]):
            self.refused(400, "POST", self.url, {"starts_at": "2027-06-01T08:00:00Z", "with": bad})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), before)


if __name__ == "__main__":
    unittest.main()
