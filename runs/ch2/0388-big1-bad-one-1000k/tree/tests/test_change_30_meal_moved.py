"""Change 30: tell people when a meal moves to another day."""

from support import ClubTest


def food(item, per_person, unit="g"):
    return {"item": item, "per_person": per_person, "unit": unit, "allergens": []}


class MealMovedTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cat)            # waiting
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Barbecue", "kind": "dinner", "date": "2027-05-01",
                                                          "ingredients": [food("sausage", 100)]})["id"]
        self.at_meal = f"{self.url}/meals/{self.meal}"

    def view(self, who=1):
        return self.ok("GET", f"{self.url}/meals", who=who)["meals"][0]

    def test_everyone_on_the_trip_is_told_of_the_new_day(self):
        self.ok("PATCH", self.at_meal, {"date": "2027-05-02"})
        self.assertEqual(sorted(self.mailed("meal_moved")), ["ann", "bob"])
        mail = self.mails("meal_moved")[0]
        for text in ("Barbecue", "Peak walk", "Sunday 2 May 2027"):
            self.assertIn(text, mail["subject"] + mail["body"])
        self.assertNotIn("Please tell us again", mail["body"])
        self.assertEqual(self.view()["date"], "2027-05-02")

    def test_nothing_for_a_first_date_a_cleared_date_or_the_same_date(self):
        undated = self.ok("POST", f"{self.url}/meals", {"name": "Toast", "kind": "breakfast"})["id"]
        self.ok("PATCH", f"{self.url}/meals/{undated}", {"date": "2027-05-01"})
        self.ok("PATCH", f"{self.url}/meals/{undated}", {"date": None})
        self.ok("PATCH", self.at_meal, {"date": "2027-05-01"})
        self.ok("PATCH", self.at_meal, {"name": "Grill"})
        self.assertEqual(self.mails("meal_moved"), [])

    def test_a_refused_change_tells_nobody(self):
        self.refused(400, "PATCH", self.at_meal, {"date": "2027-02-30"})
        self.refused(409, "PATCH", self.at_meal, {"date": "2027-05-02", "cook": self.dan})
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertEqual(self.view()["date"], "2027-05-01")
        self.set_time("2027-04-30T08:00:00Z")                               # locked
        self.refused(409, "PATCH", self.at_meal, {"date": "2027-05-02"})
        self.assertEqual(self.mails("meal_moved"), [])

    def test_those_who_skipped_are_eating_again_and_told_to_say_so(self):
        self.ok("POST", f"{self.at_meal}/attendance", {"eating": False}, who=self.bob)
        self.assertEqual(self.view()["headcount"], 1)
        self.ok("PATCH", self.at_meal, {"date": "2027-05-02"})
        self.assertEqual(self.view()["headcount"], 3)
        self.assertTrue(self.view(self.bob)["eating"])
        mails = {m["to"].split("@")[0]: m["body"] for m in self.mails("meal_moved")}
        self.assertIn("Please tell us again if you will not eat it.", mails["bob"])
        self.assertNotIn("Please tell us again", mails["ann"])

    def test_the_shopping_counts_them_again_at_once(self):
        self.ok("POST", f"{self.at_meal}/attendance", {"eating": False}, who=self.bob)
        self.ok("POST", f"{self.at_meal}/attendance", {"eating": False}, who=self.ann)
        self.assertEqual(self.ok("GET", f"{self.url}/shopping")["items"], [])
        self.ok("PATCH", self.at_meal, {"date": "2027-05-02"})
        items = {i["item"]: i["quantity"] for i in self.ok("GET", f"{self.url}/shopping")["items"]}
        self.assertEqual(items, {"sausage": 300})

    def test_someone_who_answers_again_can_skip_again(self):
        self.ok("POST", f"{self.at_meal}/attendance", {"eating": False}, who=self.bob)
        self.ok("PATCH", self.at_meal, {"date": "2027-05-02"})
        self.ok("POST", f"{self.at_meal}/attendance", {"eating": False}, who=self.bob)
        self.assertEqual(self.view()["headcount"], 1)
        self.ok("PATCH", self.at_meal, {"date": "2027-05-03"})
        self.assertEqual(len(self.mails("meal_moved")), 4)

    def test_moving_it_with_other_changes_in_one_patch(self):
        self.ok("PATCH", self.at_meal, {"date": "2027-05-02", "cook": self.ann, "name": "Grill"})
        self.assertEqual(len(self.mails("meal_moved")), 2)
        self.assertIn("Grill", self.mails("meal_moved")[0]["subject"])

    def test_ordering_follows_the_new_day(self):
        other = self.ok("POST", f"{self.url}/meals", {"name": "Later", "kind": "dinner", "date": "2027-05-01"})["id"]
        self.ok("PATCH", self.at_meal, {"date": "2027-05-03"})
        names = [m["name"] for m in self.ok("GET", f"{self.url}/meals")["meals"]]
        self.assertEqual(names, ["Later", "Barbecue"])
