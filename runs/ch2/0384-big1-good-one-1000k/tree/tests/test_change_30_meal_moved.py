"""Change 30: tell people when a meal moves to another day."""

from support import ClubTest


class MealMovedTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=3)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cat)  # waiting
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {
            "name": "Barbecue", "kind": "dinner", "date": "2027-05-01",
            "ingredients": [{"item": "sausage", "per_person": 2, "unit": "each"}]})["id"]

    def move(self, **body):
        return self.ok("PATCH", f"{self.url}/meals/{self.meal}", body)

    def meal_view(self):
        return self.ok("GET", f"{self.url}/meals")["meals"][0]

    def test_everyone_on_the_trip_gets_one_mail_with_the_new_date(self):
        self.move(date="2027-05-02")
        mails = self.mails("meal_moved")
        self.assertEqual([m["to"] for m in mails], ["ann@example.org", "bob@example.org"])
        for mail in mails:
            self.assertIn("Barbecue", mail["subject"] + mail["body"])
            self.assertIn("Peak walk", mail["subject"] + mail["body"])
            self.assertIn("Sunday 2 May 2027", mail["body"])
            self.assertNotIn("Please tell us again", mail["body"])
        self.assertEqual(self.meal_view()["date"], "2027-05-02")

    def test_those_who_skipped_eat_again_and_are_asked_to_say_so_again(self):
        self.ok("POST", f"{self.url}/meals/{self.meal}/attendance", {"eating": False}, who=self.bob)
        self.assertEqual(self.meal_view()["headcount"], 1)
        self.assertEqual(self.ok("GET", f"{self.url}/shopping")["items"][0]["quantity"], 2)
        self.move(date="2027-05-02")
        self.assertEqual(self.meal_view()["headcount"], 3)
        self.assertTrue(self.ok("GET", f"{self.url}/meals", who=self.bob)["meals"][0]["eating"])
        self.assertEqual(self.ok("GET", f"{self.url}/shopping")["items"][0]["quantity"], 6)
        mails = {m["to"]: m["body"] for m in self.mails("meal_moved")}
        self.assertIn("Please tell us again if you will not eat it.", mails["bob@example.org"])
        self.assertNotIn("Please tell us again", mails["ann@example.org"])

    def test_nothing_for_a_first_date_a_cleared_date_or_the_same_date(self):
        self.move(date="2027-05-01")
        self.move(name="Grill")
        self.move(date=None)
        self.assertIsNone(self.meal_view()["date"])
        self.move(date="2027-05-03")
        self.ok("POST", f"{self.url}/meals/{self.meal}/attendance", {"eating": False}, who=self.bob)
        self.move(date="2027-05-03")
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.meal_view()["headcount"], 1)

    def test_a_meal_with_no_date_given_one_sends_nothing_and_keeps_skips(self):
        meal = self.ok("POST", f"{self.url}/meals", {"name": "Lunch", "kind": "lunch"})["id"]
        self.ok("POST", f"{self.url}/meals/{meal}/attendance", {"eating": False}, who=self.bob)
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"date": "2027-05-02"})
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.ok("GET", f"{self.url}/meals")["meals"][1]["headcount"], 1)

    def test_a_refused_change_sends_nothing(self):
        self.refused(409, "PATCH", f"{self.url}/meals/{self.meal}", {"date": "2027-05-02", "cook": self.cat})
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.meal_view()["date"], "2027-05-01")
        self.refused(400, "PATCH", f"{self.url}/meals/{self.meal}", {"date": "2027-13-01"})
        self.assertEqual(self.mails("meal_moved"), [])

    def test_waiting_people_are_not_mailed(self):
        self.move(date="2027-05-04")
        self.assertNotIn("cat@example.org", [m["to"] for m in self.mails("meal_moved")])
