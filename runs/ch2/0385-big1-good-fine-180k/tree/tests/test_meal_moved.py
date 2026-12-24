"""The mail that says a meal has moved to another day."""

import unittest

from support import ClubTest


class MealMovedTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.wait = self.members("Ann", "Bob", "Cat", "Wes")
        self.walk = self.trip(places=3)
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.join(self.walk, self.wait)
        self.url = f"/trips/{self.walk}/meals"
        self.meal = self.ok("POST", self.url, {"name": "Barbecue", "kind": "dinner", "date": "2027-05-01"})["id"]
        self.path = f"{self.url}/{self.meal}"

    def headcount(self):
        return self.ok("GET", self.url)["meals"][0]["headcount"]

    def test_move_mails_each_person_going_once(self):
        self.ok("PATCH", self.path, {"date": "2027-05-02"})
        mails = self.mails("meal_moved")
        self.assertEqual(sorted(self.mailed("meal_moved")), ["ann", "bob", "cat"])
        body = mails[0]["body"]
        self.assertIn("Barbecue", body)
        self.assertIn("Peak walk", body)
        self.assertIn("Sunday 2 May 2027", body)
        self.assertNotIn("Please tell us again", body)
        self.assertEqual(self.ok("GET", self.url)["meals"][0]["date"], "2027-05-02")

    def test_skippers_eat_again_and_are_told(self):
        self.ok("POST", f"{self.path}/attendance", {"eating": False}, who=self.bob)
        self.assertEqual(self.headcount(), 2)
        self.ok("PATCH", self.path, {"date": "2027-05-02"})
        self.assertEqual(self.headcount(), 3)
        line = "Please tell us again if you will not eat it."
        for mail in self.mails("meal_moved"):
            self.assertEqual(line in mail["body"], mail["to"].startswith("bob"))

    def test_no_mail_without_a_change_of_day(self):
        self.ok("POST", f"{self.path}/attendance", {"eating": False}, who=self.bob)
        self.ok("PATCH", self.path, {"date": "2027-05-01"})
        self.ok("PATCH", self.path, {"name": "BBQ"})
        self.ok("PATCH", self.path, {"date": None})
        self.ok("PATCH", self.path, {"date": "2027-05-03"})  # had none: nothing
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.headcount(), 2)


if __name__ == "__main__":
    unittest.main()
