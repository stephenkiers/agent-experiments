"""The mail that tells a meal's cook how many eat and what to avoid."""

import unittest

from support import ClubTest


class CookBriefTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.out = self.members("Ann", "Bob", "Cat", "Out")
        self.walk = self.trip()
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.join(self.walk, self.bob, guest="Gus")
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.vol = f"{self.url}/meals/{self.meal}/volunteer"
        self.brief = f"{self.url}/meals/{self.meal}/brief"
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["Peanut", "soy"]}, who=self.bob)
        self.ok("PUT", "/diet", {"allergies": ["peanut", "egg"]}, who=self.cat)

    def body(self):
        return self.mails("meal_cook")[-1]["body"]

    def test_volunteering_sends_the_brief(self):
        self.ok("POST", self.vol, {"role": "cook"}, who=self.ann)
        mails = self.mails("meal_cook")
        self.assertEqual(len(mails), 1)
        self.assertIn("Stew", mails[0]["subject"])
        self.assertIn("Peak walk", mails[0]["subject"])
        self.assertTrue(mails[0]["to"].startswith("ann"))
        lines = self.body().splitlines()
        for line in ("Eating: 4", "none: 3", "vegan: 1", "Allergies: egg, peanut, soy"):
            self.assertIn(line, lines)

    def test_no_names_or_contact_details(self):
        self.ok("POST", self.vol, {"role": "cook"}, who=self.ann)
        body = self.body()
        for text in ("Bob", "Cat", "Gus", "@", "0700"):
            self.assertNotIn(text, body)

    def test_no_allergies_and_skips(self):
        self.ok("PUT", "/diet", {"allergies": []}, who=self.bob)
        self.ok("PUT", "/diet", {"allergies": []}, who=self.cat)
        self.ok("POST", f"{self.url}/meals/{self.meal}/attendance", {"eating": False}, who=self.cat)
        self.ok("POST", self.vol, {"role": "cook"}, who=self.ann)
        self.assertIn("Allergies: none", self.body().splitlines())
        self.assertIn("Eating: 3", self.body().splitlines())

    def test_only_taking_the_job_sends_and_shopper_sends_nothing(self):
        self.ok("POST", self.vol, {"role": "shopper"}, who=self.bob)
        self.assertEqual(self.mails("meal_cook"), [])
        self.ok("POST", self.vol, {"role": "cook"}, who=self.ann)
        self.ok("POST", self.vol, {"role": "cook", "volunteer": False}, who=self.ann)
        self.assertEqual(len(self.mails("meal_cook")), 1)

    def test_naming_a_cook_with_patch_sends_nothing(self):
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": self.ann})
        self.assertEqual(self.mails("meal_cook"), [])

    def test_brief_on_request(self):
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": self.ann})
        self.ok("POST", self.brief, {})
        self.ok("POST", self.brief, {}, who=self.ann)
        self.assertEqual(len(self.mails("meal_cook")), 2)
        self.assertTrue(all(m["to"].startswith("ann") for m in self.mails("meal_cook")))

    def test_brief_refusals(self):
        self.assertTrue(self.refused(409, "POST", self.brief, {}))
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": self.ann})
        self.assertTrue(self.refused(403, "POST", self.brief, {}, who=self.bob))
        self.refused(404, "POST", f"{self.url}/meals/99/brief", {})
        self.refused(404, "POST", f"/trips/99/meals/{self.meal}/brief", {})
        self.assertEqual(self.mails("meal_cook"), [])


if __name__ == "__main__":
    unittest.main()
