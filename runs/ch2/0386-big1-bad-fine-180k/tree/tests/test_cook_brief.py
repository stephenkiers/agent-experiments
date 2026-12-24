"""The mail that tells a meal's cook how many eat and what to avoid."""

import unittest

from support import ClubTest


class CookBriefTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary O'Brien", phone="0711223344")
        self.bob, self.cat, self.cher = self.members("Bob Ray", "Cat Fox", "Cher")
        self.walk = self.trip()
        self.join(self.walk, self.mary)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cher)
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["Peanut", "soy"]}, who=self.cher)
        self.ok("PUT", "/diet", {"allergies": ["soy", "egg"]}, who=self.bob)
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.path = f"{self.url}/meals/{self.meal}"

    def cook(self, who=None):
        self.ok("POST", f"{self.path}/volunteer", {"role": "cook"}, who=who or self.mary)

    def test_volunteering_sends_the_brief(self):
        self.cook()
        [mail] = self.mails("meal_cook")
        self.assertEqual(mail["to"], "mary@example.org")
        self.assertIn("Stew", mail["subject"])
        self.assertIn("Peak walk", mail["subject"])
        lines = mail["body"].splitlines()
        for line in ("Eating: 4", "none: 3", "vegan: 1", "Allergies: egg, peanut, soy"):
            self.assertIn(line, lines)

    def test_no_names_or_contact_details_in_the_brief(self):
        self.cook()
        body = self.mails("meal_cook")[0]["body"]
        for text in ("Bob", "Cher", "Gus", "cher@", "bob@", "Fox"):
            self.assertNotIn(text, body)

    def test_skipping_and_no_allergies(self):
        self.ok("POST", f"{self.path}/attendance", {"eating": False}, who=self.cher)
        self.ok("POST", f"{self.path}/attendance", {"eating": False}, who=self.bob)
        self.cook()
        body = self.mails("meal_cook")[0]["body"]
        self.assertIn("Eating: 1", body.splitlines())
        self.assertNotIn("vegan", body)
        self.assertIn("Allergies: none", body.splitlines())

    def test_taking_it_again_or_giving_up_or_patch_sends_nothing(self):
        self.ok("PATCH", f"{self.path}", {"cook": self.mary})
        self.assertEqual(self.mails("meal_cook"), [])
        self.ok("PATCH", f"{self.path}", {"cook": None})
        self.cook()
        self.cook()
        self.assertEqual(len(self.mails("meal_cook")), 1)
        self.ok("POST", f"{self.path}/volunteer", {"role": "cook", "volunteer": False}, who=self.mary)
        self.ok("POST", f"{self.path}/volunteer", {"role": "shopper"}, who=self.bob)
        self.assertEqual(len(self.mails("meal_cook")), 1)

    def test_brief_on_request(self):
        self.ok("PATCH", f"{self.path}", {"cook": self.mary})
        self.ok("POST", f"{self.path}/brief")  # an organiser
        self.ok("POST", f"{self.path}/brief", who=self.mary)  # the cook
        self.assertEqual(self.mailed("meal_cook"), ["mary", "mary"])
        self.ok("POST", f"{self.path}/attendance", {"eating": False}, who=self.cher)
        self.ok("POST", f"{self.path}/brief")
        self.assertIn("Eating: 3", self.mails("meal_cook")[-1]["body"].splitlines())

    def test_brief_refusals(self):
        self.assertIn("cook", self.refused(409, "POST", f"{self.path}/brief"))
        self.refused(403, "POST", f"{self.path}/brief", who=self.bob)
        self.cook()
        self.refused(403, "POST", f"{self.path}/brief", who=self.bob)
        self.refused(404, "POST", f"{self.url}/meals/99/brief")
        self.refused(404, "POST", f"/trips/99/meals/{self.meal}/brief")
        self.assertEqual(len(self.mails("meal_cook")), 1)

    def test_other_mail_never_carries_contact_details(self):
        self.cook()
        self.ok("POST", f"{self.path}/brief")
        others = {"mary@example.org": "0711223344", "bob@example.org": "0700", "cher@example.org": "0700"}
        for mail in self.mails():
            for address, phone in others.items():
                if mail["to"] != address:
                    self.assertNotIn(address, mail["body"])
                    if len(phone) > 4:
                        self.assertNotIn(phone, mail["body"])

    def test_contact_details_are_removed_from_a_body(self):
        meal = self.ok("POST", f"{self.url}/meals", {"name": "Mary's 0711223344 / bob@example.org", "kind": "lunch"})["id"]
        self.ok("POST", f"{self.url}/meals/{meal}/volunteer", {"role": "cook"}, who=self.cher)
        mail = self.mails("meal_cook")[-1]
        self.assertEqual(mail["to"], "cher@example.org")
        self.assertNotIn("0711223344", mail["body"])
        self.assertNotIn("bob@example.org", mail["body"])


if __name__ == "__main__":
    unittest.main()
