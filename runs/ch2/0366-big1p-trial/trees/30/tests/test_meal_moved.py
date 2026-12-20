"""Telling people when a meal moves to another day."""

import unittest

from support import ClubTest

AGAIN = "Please tell us again if you will not eat it."


class MealMovedTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=3)
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)  # waiting
        self.meals = f"/trips/{self.walk}/meals"
        sausage = {"item": "sausage", "per_person": 2, "unit": "each"}
        meal = self.ok("POST", self.meals, {"name": "Barbecue", "kind": "dinner", "date": "2027-05-01",
                                            "ingredients": [sausage]})["id"]
        self.url = f"{self.meals}/{meal}"
        self.ok("POST", self.url + "/attendance", {"eating": False}, who=self.bob)

    def headcount_and_sausages(self):
        meal = self.ok("GET", self.meals)["meals"][0]
        items = self.ok("GET", f"/trips/{self.walk}/shopping")["items"]
        return meal["headcount"], items[0]["quantity"]

    def test_moving_tells_those_going_and_counts_everyone_again(self):
        self.assertEqual(self.headcount_and_sausages(), (2, 4))
        self.ok("PATCH", self.url, {"date": "2027-05-02", "name": "Cookout"})
        self.assertEqual(sorted(self.mailed("meal_moved")), ["ann", "bob"])
        for mail in self.mails("meal_moved"):
            for words in ("Cookout", "Peak walk", "Sunday 2 May 2027"):
                self.assertIn(words, mail["body"])
            self.assertEqual(AGAIN in mail["body"].splitlines(), mail["to"].startswith("bob"))
            self.assertNotIn("$", mail["body"])
        self.assertEqual(self.ok("GET", self.meals)["meals"][0]["date"], "2027-05-02")
        self.assertEqual(self.headcount_and_sausages(), (3, 6))

    def test_nothing_is_sent_and_answers_stand_otherwise(self):
        for body in ({"date": "2027-05-01"}, {"name": "Cookout"}, {"date": None}, {"date": None},
                     {"date": "2027-05-02"}):
            self.ok("PATCH", self.url, body)
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.headcount_and_sausages(), (2, 4))

    def test_a_refused_move_tells_nobody(self):
        self.refused(409, "PATCH", self.url, {"date": "2027-05-02", "cook": self.cat})
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.headcount_and_sausages(), (2, 4))


if __name__ == "__main__":
    unittest.main()
