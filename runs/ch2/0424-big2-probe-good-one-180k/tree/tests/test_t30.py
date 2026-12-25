from support import ClubTest


class MealMoved(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)   # waiting
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "date": "2027-05-01",
                                                          "ingredients": [{"item": "beef", "per_person": 100, "unit": "g"}]})["id"]
        self.ok("POST", f"{self.url}/meals/{self.meal}/attendance", {"eating": False}, who=self.bob)

    def move(self, date):
        return self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"date": date})

    def test_move_mails_everyone_going_once(self):
        self.move("2027-05-02")
        mails = self.mails("meal_moved")
        self.assertEqual(sorted(self.mailed("meal_moved")), ["ann", "bob"])
        ann = [m for m in mails if m["to"].startswith("ann")][0]
        bob = [m for m in mails if m["to"].startswith("bob")][0]
        self.assertIn("Stew", ann["body"])
        self.assertIn("Sunday 2 May 2027", ann["body"])
        self.assertNotIn("tell us again", ann["body"])
        self.assertIn("Please tell us again if you will not eat it.", bob["body"])

    def test_skips_cleared_and_views_reflect(self):
        self.assertFalse(self.ok("GET", f"{self.url}/meals", who=self.bob)["meals"][0]["eating"])
        self.move("2027-05-02")
        meal = self.ok("GET", f"{self.url}/meals", who=self.bob)["meals"][0]
        self.assertTrue(meal["eating"])
        self.assertEqual(meal["date"], "2027-05-02")

    def test_nothing_for_other_changes(self):
        self.move("2027-05-01")             # same date
        self.move(None)                     # cleared
        self.assertEqual(self.mails("meal_moved"), [])
        self.assertTrue(self.ok("GET", f"{self.url}/meals", who=self.bob)["meals"][0]["eating"] is False)
        self.move("2027-05-03")             # none -> date
        self.assertEqual(self.mails("meal_moved"), [])
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"name": "Big stew"})
        self.assertEqual(self.mails("meal_moved"), [])
