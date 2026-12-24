"""Taking a meal job, and what members may see of each other."""

from support import ClubTest, NOW


class VolunteerTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary, self.bob, self.out = self.members("Mary O'Brien", "Bob Ray", "Eve Out")
        self.walk = self.trip()
        self.join(self.walk, self.mary)
        self.join(self.walk, self.bob)
        self.meal = self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.url = f"/trips/{self.walk}/meals/{self.meal}/volunteer"

    def meal_view(self, who):
        return self.ok("GET", f"/trips/{self.walk}/meals", who=who)["meals"][0]

    def test_names_are_short_for_members_and_full_for_organisers(self):
        self.ok("POST", self.url, {"role": "cook"}, who=self.mary)
        self.ok("POST", self.url, {"role": "shopper"}, who=self.bob)
        view = self.meal_view(self.bob)
        self.assertEqual((view["cook"], view["cook_name"], view["shopper_name"]), (self.mary, "Mary O.", "Bob R."))
        self.assertEqual(self.meal_view(1)["cook_name"], "Mary O'Brien")

    def test_nobody_is_null(self):
        view = self.meal_view(1)
        self.assertEqual((view["cook_name"], view["shopper_name"]), (None, None))

    def test_take_hold_and_give_up(self):
        self.ok("POST", self.url, {"role": "cook"}, who=self.mary)
        self.ok("POST", self.url, {"role": "cook"}, who=self.mary)
        self.assertEqual(self.meal_view(1)["cook"], self.mary)
        self.refused(409, "POST", self.url, {"role": "cook"}, who=self.bob)
        self.ok("POST", self.url, {"role": "cook", "volunteer": False}, who=self.bob)
        self.assertEqual(self.meal_view(1)["cook"], self.mary)
        self.ok("POST", self.url, {"role": "cook", "volunteer": False}, who=self.mary)
        self.assertIsNone(self.meal_view(1)["cook"])
        self.ok("POST", self.url, {"role": "cook", "volunteer": False}, who=self.mary)

    def test_refusals(self):
        self.refused(400, "POST", self.url, {"role": "chef"}, who=self.mary)
        self.refused(400, "POST", self.url, {}, who=self.mary)
        self.refused(400, "POST", self.url, {"role": "cook", "volunteer": "no"}, who=self.mary)
        self.refused(409, "POST", self.url, {"role": "cook"}, who=self.out)
        self.refused(404, "POST", f"/trips/{self.walk}/meals/99/volunteer", {"role": "cook"}, who=self.mary)
        self.refused(404, "POST", f"/trips/99/meals/{self.meal}/volunteer", {"role": "cook"}, who=self.mary)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.refused(409, "POST", self.url, {"role": "cook"}, who=self.mary)

    def test_started_trip(self):
        from support import AFTER
        self.at(AFTER)
        self.refused(409, "POST", self.url, {"role": "cook"}, who=self.mary)


class CookBriefTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(title="Ridge")
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.join(self.walk, self.bob, guest="Gus")
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["peanut", "egg"]}, who=self.bob)
        self.ok("PUT", "/diet", {"allergies": ["Egg"]}, who=self.cat)
        self.meal = self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.base = f"/trips/{self.walk}/meals/{self.meal}"

    def test_taking_the_cook_job_sends_the_brief(self):
        self.ok("POST", f"{self.base}/volunteer", {"role": "cook"}, who=self.ann)
        [mail] = self.mails("meal_cook")
        self.assertEqual(mail["to"], "ann@example.org")
        self.assertIn("Stew", mail["subject"])
        self.assertIn("Ridge", mail["subject"])
        lines = mail["body"].splitlines()
        self.assertIn("Eating: 4", lines)
        self.assertIn("none: 3", lines)
        self.assertIn("vegan: 1", lines)
        self.assertIn("Allergies: egg, peanut", lines)
        self.assertNotIn("Bob", mail["body"])
        self.assertNotIn("example.org", mail["body"])

    def test_shopper_and_patch_send_nothing(self):
        self.ok("POST", f"{self.base}/volunteer", {"role": "shopper"}, who=self.ann)
        self.ok("PATCH", self.base, {"cook": self.bob})
        self.assertEqual(self.mails("meal_cook"), [])

    def test_brief_on_request(self):
        self.refused(409, "POST", f"{self.base}/brief")
        self.ok("PATCH", self.base, {"cook": self.ann})
        self.refused(403, "POST", f"{self.base}/brief", who=self.bob)
        self.ok("POST", f"{self.base}/brief")
        self.ok("POST", f"{self.base}/brief", who=self.ann)
        self.assertEqual(len(self.mails("meal_cook")), 2)
        self.refused(404, "POST", f"{self.base}0/brief")
        self.refused(404, "POST", f"/trips/99/meals/{self.meal}/brief")

    def test_no_allergies(self):
        self.ok("PUT", "/diet", {"allergies": []}, who=self.bob)
        self.ok("PUT", "/diet", {"allergies": []}, who=self.cat)
        self.ok("PATCH", self.base, {"cook": self.ann})
        self.ok("POST", f"{self.base}/brief")
        self.assertIn("Allergies: none", self.mails("meal_cook")[0]["body"])
