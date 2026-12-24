"""Change 30: tell people when a meal moves to another day."""

from support import ClubTest

AGAIN = "Please tell us again if you will not eat it."


class MealMovedTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Poe")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.base = f"/trips/{self.walk}/meals"
        self.meal = self.ok("POST", self.base, {"name": "Barbecue", "kind": "dinner", "date": "2027-05-01"})["id"]
        self.url = f"{self.base}/{self.meal}"

    def view(self):
        return {m["id"]: m for m in self.ok("GET", self.base)["meals"]}[self.meal]

    def test_move_mails_everyone_going_once(self):
        self.ok("PATCH", self.url, {"date": "2027-05-02"})
        self.assertEqual(sorted(self.mailed("meal_moved")), ["ann", "bob"])
        for mail in self.mails("meal_moved"):
            self.assertIn("Barbecue", mail["body"])
            self.assertIn("Peak walk", mail["body"])
            self.assertIn("Sunday 2 May 2027", mail["body"])
            self.assertNotIn(AGAIN, mail["body"])
        self.assertEqual(self.view()["date"], "2027-05-02")

    def test_waiting_person_not_mailed(self):
        small = self.trip(places=1)
        self.join(small, self.ann)
        self.join(small, self.bob)
        meal = self.ok("POST", f"/trips/{small}/meals", {"name": "Stew", "kind": "dinner", "date": "2027-05-01"})["id"]
        self.ok("PATCH", f"/trips/{small}/meals/{meal}", {"date": "2027-05-02"})
        self.assertEqual(self.mailed("meal_moved"), ["ann"])

    def test_no_mail_for_other_changes(self):
        undated = self.ok("POST", self.base, {"name": "Soup", "kind": "lunch"})["id"]
        self.ok("PATCH", f"{self.base}/{undated}", {"date": "2027-05-02"})
        self.ok("PATCH", self.url, {"date": "2027-05-01"})
        self.ok("PATCH", self.url, {"name": "Grill"})
        self.ok("PATCH", self.url, {"date": None})
        self.assertEqual(self.mailed("meal_moved"), [])
        self.assertIsNone(self.view()["date"])

    def test_skipper_eats_again_and_is_told(self):
        self.ok("POST", f"{self.url}/attendance", {"eating": False}, who=self.bob)
        self.assertEqual(self.view()["headcount"], 1)
        self.ok("PATCH", self.url, {"date": "2027-05-02"})
        self.assertEqual(self.view()["headcount"], 2)
        by_name = {m["body"].split()[1].strip(","): m["body"] for m in self.mails("meal_moved")}
        self.assertIn(AGAIN, by_name["Bob"])
        self.assertNotIn(AGAIN, by_name["Ann"])
        self.assertTrue(self.ok("GET", self.base, who=self.bob)["meals"][0]["eating"])
