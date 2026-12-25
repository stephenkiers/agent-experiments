"""Moving a meal to another day."""

import unittest

from support import ClubTest

ASK = "Please tell us again if you will not eat it."


class MealMovedTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=3)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cat)     # waiting
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {
            "name": "Barbecue", "kind": "dinner", "date": "2027-05-01",
            "ingredients": [{"item": "Bun", "per_person": 1, "unit": "each"}]})["id"]
        self.ok("POST", f"{self.url}/meals/{self.meal}/attendance", {"eating": False}, who=self.bob)

    def patch(self, body):
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", body)

    def view(self):
        return self.ok("GET", f"{self.url}/meals")["meals"][0]

    def buns(self):
        return self.ok("GET", f"{self.url}/shopping")["items"][0]["quantity"]

    def test_moving_tells_those_going_and_counts_skippers_again(self):
        self.assertEqual((self.view()["headcount"], self.buns()), (1, 1))
        self.patch({"date": "2027-05-02"})
        self.assertEqual(self.mailed("meal_moved"), ["ann", "bob"])
        ann, bob = self.mails("meal_moved")
        for mail in (ann, bob):
            for text in ("Barbecue", "Peak walk", "Sunday 2 May 2027"):
                self.assertIn(text, mail["body"])
        self.assertNotIn(ASK, ann["body"])
        self.assertIn(ASK, bob["body"].splitlines())
        self.assertEqual(self.view()["date"], "2027-05-02")
        self.assertEqual((self.view()["headcount"], self.buns()), (3, 3))

    def test_other_changes_send_nothing_and_keep_answers(self):
        for body in ({"date": "2027-05-01"}, {"name": "Grill"}, {"date": None}, {"date": "2027-05-02"}):
            with self.subTest(body=body):
                self.patch(body)
                self.assertEqual(self.mails("meal_moved"), [])
                self.assertEqual(self.view()["headcount"], 1)


if __name__ == "__main__":
    unittest.main()
