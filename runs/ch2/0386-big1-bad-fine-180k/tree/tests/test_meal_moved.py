"""Telling people when a meal moves to another day."""

import unittest

from support import ClubTest


class MealMovedTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals",
                            {"name": "Barbecue", "kind": "dinner", "date": "2027-05-01"})["id"]
        self.ok("POST", f"{self.url}/meals/{self.meal}/attendance", {"eating": False}, who=self.bob)

    def patch(self, **body):
        return self.ok("PATCH", f"{self.url}/meals/{self.meal}", body)

    def view(self):
        return self.ok("GET", f"{self.url}/meals")["meals"][0]

    def test_move_mails_everyone_going_once(self):
        self.patch(date="2027-05-02")
        moved = self.mails("meal_moved")
        self.assertEqual(sorted(self.mailed("meal_moved")), ["ann", "bob"])
        for mail in moved:
            self.assertIn("Barbecue", mail["body"])
            self.assertIn("Peak walk", mail["body"])
            self.assertIn("Sunday 2 May 2027", mail["body"])
        line = "Please tell us again if you will not eat it."
        by = {m["to"].split("@")[0]: m["body"] for m in moved}
        self.assertIn(line, by["bob"])
        self.assertNotIn(line, by["ann"])

    def test_skippers_eat_again_and_counts_follow(self):
        self.assertEqual(self.view()["headcount"], 1)
        self.patch(date="2027-05-02")
        view = self.view()
        self.assertEqual(view["date"], "2027-05-02")
        self.assertEqual(view["headcount"], 3)

    def test_no_mail_when_date_not_really_changed(self):
        self.patch(date="2027-05-01")
        self.patch(name="Grill")
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.view()["headcount"], 1)

    def test_giving_or_clearing_a_date_sends_nothing(self):
        self.patch(date=None)
        other = self.ok("POST", f"{self.url}/meals", {"name": "Soup", "kind": "lunch"})["id"]
        self.assertEqual(self.mails("meal_moved"), [])
        self.ok("PATCH", f"{self.url}/meals/{other}", {"date": "2027-05-02"})
        self.assertEqual(self.mails("meal_moved"), [])


if __name__ == "__main__":
    unittest.main()
