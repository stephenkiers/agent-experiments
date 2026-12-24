"""Telling people when a meal moves to another day."""

import unittest

from support import ClubTest

ASK = "Please tell us again if you will not eat it."


class MealMovedTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Orr")
        self.walk = self.trip(places=3)
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)  # waiting
        self.url = f"/trips/{self.walk}/meals"
        self.meal = self.ok("POST", self.url, {"name": "Barbecue", "kind": "dinner", "date": "2027-05-01",
                                               "ingredients": [{"item": "bun", "per_person": 1, "unit": "each"}]})["id"]
        self.ok("POST", f"{self.url}/{self.meal}/attendance", {"eating": False}, who=self.ann)

    def patch(self, body):
        return self.ok("PATCH", f"{self.url}/{self.meal}", body)

    def headcount(self):
        return self.ok("GET", self.url)["meals"][0]["headcount"]

    def buns(self):
        return self.ok("GET", f"/trips/{self.walk}/shopping")["items"][0]["quantity"]

    def test_everyone_going_is_told_and_eats_again(self):
        self.assertEqual((self.headcount(), self.buns()), (1, 1))
        self.patch({"date": "2027-05-02"})
        self.assertEqual(sorted(self.mailed("meal_moved")), ["ann", "bob"])
        for mail in self.mails("meal_moved"):
            for part in ("Barbecue", "Peak walk", "Sunday 2 May 2027"):
                self.assertIn(part, mail["body"])
            self.assertEqual(ASK in mail["body"].splitlines(), mail["to"].startswith("ann"))
        self.assertEqual(self.ok("GET", self.url)["meals"][0]["date"], "2027-05-02")
        self.assertEqual((self.headcount(), self.buns()), (3, 3))

    def test_nothing_sent_and_answers_kept_otherwise(self):
        self.patch({"date": "2027-05-01"})
        self.patch({"name": "Grill"})
        self.patch({"date": None})
        self.patch({"date": "2027-05-02"})
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.headcount(), 1)

    def test_refused_change_does_not_move_the_meal(self):
        self.refused(409, "PATCH", f"{self.url}/{self.meal}", {"date": "2027-05-02", "cook": self.cat})
        self.assertEqual(self.ok("GET", self.url)["meals"][0]["date"], "2027-05-01")
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.headcount(), 1)


if __name__ == "__main__":
    unittest.main()
