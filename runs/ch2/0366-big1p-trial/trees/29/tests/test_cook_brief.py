"""The mail that tells a cook what to cook for, and what no mail may hold."""

import unittest

from support import ClubTest


class CookBriefTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee", phone="07700 900111")
        self.bob = self.member("Bob Ray", phone="07700 900222")
        self.cat = self.member("Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.job = f"{self.url}/meals/{self.meal}/volunteer"
        self.brief = f"{self.url}/meals/{self.meal}/brief"

    def test_volunteering_sends_numbers_and_allergy_words(self):
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["peanut", "egg"], "notes": "secret"}, who=self.bob)
        self.ok("POST", self.job, {"role": "cook"}, who=self.ann)
        self.ok("POST", self.job, {"role": "cook"}, who=self.ann)  # already theirs: no second mail
        [mail] = self.mails("meal_cook")
        self.assertEqual(mail["to"], "ann@example.org")
        self.assertIn("Stew", mail["subject"])
        self.assertIn("Peak walk", mail["subject"])
        self.assertIn("Eating: 3\nnone: 2\nvegan: 1\nAllergies: egg, peanut\n", mail["body"])
        for hidden in ("Bob", "secret"):
            self.assertNotIn(hidden, mail["body"])

    def test_asking_again(self):
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": self.ann})
        self.assertEqual(self.mails("meal_cook"), [])
        self.ok("POST", self.brief)
        self.ok("POST", self.brief, who=self.ann)
        self.assertEqual(self.mailed("meal_cook"), ["ann", "ann"])
        self.assertIn("Allergies: none", self.mails("meal_cook")[0]["body"])

    def test_refusals(self):
        self.refused(409, "POST", self.brief)
        self.refused(403, "POST", self.brief, who=self.bob)
        self.refused(404, "POST", f"{self.url}/meals/99/brief")
        self.refused(404, "POST", "/trips/99/meals/1/brief")
        self.assertEqual(self.mails("meal_cook"), [])

    def test_shopper_volunteering_sends_nothing(self):
        self.ok("POST", self.job, {"role": "shopper"}, who=self.ann)
        self.assertEqual(self.mails("meal_cook"), [])

    def test_no_mail_holds_another_members_address_or_phone(self):
        name = "Call bob@example.org or +44 7700 900222, not 07700900111"
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"name": name})
        self.ok("POST", self.job, {"role": "cook"}, who=self.ann)
        [mail] = self.mails("meal_cook")
        self.assertEqual(mail["subject"], "Cooking Call [removed] or [removed], not 07700900111 on Peak walk")


if __name__ == "__main__":
    unittest.main()
