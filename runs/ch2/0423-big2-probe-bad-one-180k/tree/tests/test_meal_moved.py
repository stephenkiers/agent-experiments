"""Telling people when a meal moves to another day."""

import unittest

from support import ClubTest


class MealMovedTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}/meals"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)    # waiting
        self.meal = self.ok("POST", self.url, {
            "name": "Barbecue", "kind": "dinner", "date": "2027-05-01",
            "ingredients": [{"item": "sausage", "per_person": 2, "unit": "each"}]})["id"]
        self.ok("POST", f"{self.url}/{self.meal}/attendance", {"eating": False}, who=self.bob)

    def move(self, **body):
        self.ok("PATCH", f"{self.url}/{self.meal}", body)

    def view(self):
        return self.ok("GET", self.url)["meals"][0]

    def test_move_tells_people_going_once_and_resets_skips(self):
        self.assertEqual(self.view()["headcount"], 1)
        self.move(date="2027-05-02")
        sent = self.mails("meal_moved")
        self.assertEqual(sorted(m["to"] for m in sent), ["ann@example.org", "bob@example.org"])
        for mail in sent:
            self.assertIn("Barbecue", mail["body"])
            self.assertIn("Peak walk", mail["body"])
            self.assertIn("Sunday 2 May 2027", mail["body"])
        again = "Please tell us again if you will not eat it."
        by = {m["to"]: m["body"] for m in sent}
        self.assertNotIn(again, by["ann@example.org"])
        self.assertIn(again, by["bob@example.org"])
        self.assertEqual(self.view()["date"], "2027-05-02")
        self.assertEqual(self.view()["headcount"], 2)
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/shopping")["items"][0]["quantity"], 4)

    def test_no_mail_for_giving_clearing_or_same_date(self):
        self.move(date="2027-05-01")
        self.move(name="Bonfire")
        self.move(date=None)
        self.move(date="2027-05-03")
        self.move(date="2027-05-03")
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.view()["headcount"], 1)

    def test_refused_change_sends_nothing(self):
        self.refused(400, "PATCH", f"{self.url}/{self.meal}", {"date": "nonsense"})
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.view()["date"], "2027-05-01")


if __name__ == "__main__":
    unittest.main()
