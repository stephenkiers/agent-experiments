"""Ticket 30: tell people when a meal moves to another day."""

import unittest

from support import ClubTest


class MealMovedTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=2)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)          # waiting
        self.url = f"/trips/{self.walk}/meals"
        self.meal = self.ok("POST", self.url, {
            "name": "Barbecue", "kind": "dinner", "date": "2027-05-01",
            "ingredients": [{"item": "sausages", "per_person": 2, "unit": "each"}]})["id"]

    def move(self, **body):
        return self.ok("PATCH", f"{self.url}/{self.meal}", body)

    def meal_view(self, who=1):
        return self.ok("GET", self.url, who=who)["meals"][0]

    def test_everyone_going_gets_one_mail_naming_meal_trip_and_date(self):
        self.move(date="2027-05-02")
        self.assertEqual(sorted(self.mailed("meal_moved")), ["ann", "bob"])
        mail = self.mails("meal_moved")[0]
        self.assertIn("Barbecue", mail["body"])
        self.assertIn("Peak walk", mail["body"])
        self.assertIn("Sunday 2 May 2027", mail["body"])
        self.assertNotIn("Please tell us again", mail["body"])
        self.assertEqual(self.meal_view()["date"], "2027-05-02")

    def test_nothing_for_first_date_clearing_or_no_change(self):
        undated = self.ok("POST", self.url, {"name": "Lunch", "kind": "lunch"})["id"]
        self.ok("PATCH", f"{self.url}/{undated}", {"date": "2027-05-01"})
        self.move(date="2027-05-01")                     # same day
        self.move(name="Big barbecue")                   # date untouched
        self.move(date=None)                             # cleared
        self.assertEqual(self.mails("meal_moved"), [])
        self.move(date="2027-05-02")                     # none to a date: still nothing
        self.assertEqual(self.mails("meal_moved"), [])
        self.move(date="2027-05-01")                     # now a real move
        self.assertEqual(len(self.mails("meal_moved")), 2)

    def test_those_who_skipped_eat_again_and_are_asked_to_say_so(self):
        self.ok("POST", f"{self.url}/{self.meal}/attendance", {"eating": False}, who=self.ann)
        self.assertEqual(self.meal_view()["headcount"], 1)
        self.move(date="2027-05-02")
        self.assertEqual(self.meal_view()["headcount"], 2)
        self.assertTrue(self.meal_view(who=self.ann)["eating"])
        by = {m["to"].split("@")[0]: m["body"] for m in self.mails("meal_moved")}
        self.assertIn("Please tell us again if you will not eat it.", by["ann"])
        self.assertNotIn("Please tell us again", by["bob"])

    def test_the_shopping_list_counts_them_again(self):
        self.ok("POST", f"{self.url}/{self.meal}/attendance", {"eating": False}, who=self.ann)
        before = self.ok("GET", f"/trips/{self.walk}/shopping")["items"]
        self.move(date="2027-05-02")
        after = self.ok("GET", f"/trips/{self.walk}/shopping")["items"]
        self.assertEqual(before[0]["quantity"], 2)
        self.assertEqual(after[0]["quantity"], 4)

    def test_a_refused_change_sends_nothing_and_changes_nothing(self):
        self.ok("POST", f"{self.url}/{self.meal}/attendance", {"eating": False}, who=self.ann)
        status, _ = self.call("PATCH", f"{self.url}/{self.meal}", {"date": "2027-05-02", "cook": 999})
        self.assertNotEqual(status, 200)
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.meal_view()["date"], "2027-05-01")
        self.assertFalse(self.meal_view(who=self.ann)["eating"])

    def test_a_dropped_out_member_and_a_waiting_one_are_not_mailed(self):
        self.leave(self.walk, self.bob)          # Cat moves up from the waiting list
        dan = self.member("Dan Poe")
        self.join(self.walk, dan)                # waiting
        self.move(date="2027-05-03")
        self.assertEqual(sorted(self.mailed("meal_moved")), ["ann", "cat"])


if __name__ == "__main__":
    unittest.main()
