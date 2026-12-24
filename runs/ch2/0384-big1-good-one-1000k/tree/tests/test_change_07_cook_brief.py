"""Change 7: tell the cook what to cook for."""

from support import ClubTest


class CookBriefTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["Peanut"]}, who=self.bob)
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.meal_url = f"{self.url}/meals/{self.meal}"

    def test_taking_the_job_sends_the_brief(self):
        self.ok("POST", f"{self.meal_url}/volunteer", {"role": "cook"}, who=self.ann)
        mails = self.mails("meal_cook")
        self.assertEqual([m["to"] for m in mails], ["ann@example.org"])
        self.assertIn("Stew", mails[0]["subject"])
        self.assertIn("Peak walk", mails[0]["subject"])
        self.assertIn("Eating: 3\nnone: 2\nvegan: 1\nAllergies: peanut", mails[0]["body"])

    def test_taking_it_again_or_being_the_shopper_sends_nothing(self):
        self.ok("POST", f"{self.meal_url}/volunteer", {"role": "cook"}, who=self.ann)
        self.ok("POST", f"{self.meal_url}/volunteer", {"role": "cook"}, who=self.ann)
        self.ok("POST", f"{self.meal_url}/volunteer", {"role": "shopper"}, who=self.bob)
        self.assertEqual(len(self.mails("meal_cook")), 1)

    def test_naming_a_cook_with_patch_sends_nothing(self):
        self.ok("PATCH", self.meal_url, {"cook": self.ann})
        self.assertEqual(self.mails("meal_cook"), [])

    def test_brief_on_request(self):
        self.ok("PATCH", self.meal_url, {"cook": self.ann})
        self.ok("POST", f"{self.meal_url}/brief")
        self.ok("POST", f"{self.meal_url}/brief", who=self.ann)
        self.assertEqual(self.mailed("meal_cook"), ["ann", "ann"])

    def test_brief_follows_skips(self):
        self.ok("PATCH", self.meal_url, {"cook": self.ann})
        self.ok("POST", f"{self.meal_url}/attendance", {"eating": False}, who=self.bob)
        self.ok("POST", f"{self.meal_url}/brief")
        body = self.mails("meal_cook")[0]["body"]
        self.assertIn("Eating: 1\nnone: 1\nAllergies: none", body)

    def test_allergies_are_sorted_words(self):
        self.ok("PUT", "/diet", {"allergies": ["soy", "Peanut", "egg"]}, who=self.ann)
        self.ok("PUT", "/diet", {"allergies": ["peanut", "milk"]}, who=self.bob)
        self.ok("PATCH", self.meal_url, {"cook": self.ann})
        self.ok("POST", f"{self.meal_url}/brief")
        self.assertIn("Allergies: egg, milk, peanut, soy", self.mails("meal_cook")[0]["body"])

    def test_refusals(self):
        self.assertTrue(self.refused(403, "POST", f"{self.meal_url}/brief", who=self.bob))
        self.assertTrue(self.refused(409, "POST", f"{self.meal_url}/brief"))
        self.ok("PATCH", self.meal_url, {"cook": self.ann})
        self.assertTrue(self.refused(403, "POST", f"{self.meal_url}/brief", who=self.bob))
        self.refused(404, "POST", f"{self.url}/meals/99/brief")
        self.refused(404, "POST", "/trips/99/meals/1/brief")

    def test_no_mail_holds_anyone_elses_address_or_phone_or_who_has_a_diet(self):
        self.ok("PATCH", self.meal_url, {"cook": self.ann})
        self.ok("POST", f"{self.meal_url}/brief")
        self.ok("POST", f"{self.url}/cancel")
        for mail in self.mails():
            if mail["to"] == "ann@example.org":
                for other in ("bob@example.org", "cat@example.org", "0700"):
                    self.assertNotIn(other, mail["body"])
        brief = self.mails("meal_cook")[0]["body"]
        self.assertNotIn("Bob", brief)
        self.assertNotIn("Gus", brief)
