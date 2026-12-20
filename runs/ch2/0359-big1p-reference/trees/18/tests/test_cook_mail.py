"""The cook's mail, and keeping contact details and names out of mail."""

import unittest

from support import ClubTest


class CookMailTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee", phone="07700 900111")
        self.bob = self.member("Bob Ray", phone="07700 900222")
        self.cat = self.member("Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.url = f"/trips/{self.walk}/meals"
        self.meal = self.ok("POST", self.url, {"name": "Stew", "kind": "dinner"})["id"]
        self.brief = f"{self.url}/{self.meal}/brief"

    def volunteer(self, who, taking=True):
        self.ok("POST", f"{self.url}/{self.meal}/volunteer", {"role": "cook", "volunteer": taking}, who=who)

    def test_volunteering_sends_numbers_and_words_only(self):
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["peanut"], "notes": "secret"}, who=self.bob)
        self.volunteer(self.ann)
        self.volunteer(self.ann)  # already the cook: nothing new
        [mail] = self.mails("meal_cook")
        self.assertEqual(mail["to"], "ann@example.org")
        self.assertIn("Stew", mail["subject"])
        self.assertIn("Peak walk", mail["subject"])
        self.assertIn("Eating: 3\nnone: 2\nvegan: 1\nAllergies: peanut\n", mail["body"])
        self.assertNotIn("Bob", mail["body"])
        self.assertNotIn("secret", mail["body"])

    def test_brief_can_be_asked_for_by_cook_and_organiser(self):
        self.ok("PATCH", f"{self.url}/{self.meal}", {"cook": self.ann})
        self.assertEqual(self.mails("meal_cook"), [])
        self.assertEqual(self.call("POST", self.brief, who=self.ann)[0], 200)
        self.assertEqual(self.call("POST", self.brief)[0], 200)
        self.assertEqual(self.mailed("meal_cook"), ["ann", "ann"])
        self.assertIn("Allergies: none", self.mails("meal_cook")[0]["body"])

    def test_brief_refusals(self):
        self.refused(409, "POST", self.brief)
        self.refused(403, "POST", self.brief, who=self.bob)
        self.refused(404, "POST", f"{self.url}/99/brief")
        self.refused(404, "POST", f"/trips/99/meals/{self.meal}/brief")
        self.assertEqual(self.mails("meal_cook"), [])

    def test_other_peoples_contact_details_never_reach_a_mail_body(self):
        self.ok("PATCH", f"{self.url}/{self.meal}",
                {"name": "Stew, ring 07700-900222 or BOB@example.org, not ann@example.org 07700 900111"})
        self.volunteer(self.ann)
        [mail] = self.mails("meal_cook")
        for text in (mail["subject"], mail["body"]):
            self.assertNotIn("900222", text)
            self.assertNotIn("BOB@", text)
            self.assertIn("ann@example.org 07700 900111", text)


if __name__ == "__main__":
    unittest.main()
