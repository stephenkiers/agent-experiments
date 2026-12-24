"""The mail that tells a meal's cook how many eat and what to avoid."""

import unittest

from support import ClubTest


class CookBriefTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["Peanut", "soy"]}, who=self.bob)
        self.ok("PUT", "/diet", {"allergies": ["peanut", "Celery"]}, who=self.ann)
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.path = f"{self.url}/meals/{self.meal}"

    def lines(self, mail):
        return mail["body"].splitlines()

    def test_volunteering_sends_the_brief(self):
        self.ok("POST", f"{self.path}/volunteer", {"role": "cook"}, who=self.ann)
        [mail] = self.mails("meal_cook")
        self.assertEqual(mail["to"], "ann@example.org")
        self.assertIn("Stew", mail["subject"])
        self.assertIn("Peak walk", mail["subject"])
        for line in ("Eating: 3", "none: 2", "vegan: 1", "Allergies: celery, peanut, soy"):
            self.assertIn(line, self.lines(mail))
        self.assertLess(mail["body"].index("Eating"), mail["body"].index("none: 2"))
        self.assertLess(mail["body"].index("vegan: 1"), mail["body"].index("Allergies"))

    def test_no_names_or_contacts_in_the_mail(self):
        self.ok("POST", f"{self.url}/meals/{self.meal}/volunteer", {"role": "cook"}, who=self.ann)
        body = self.mails("meal_cook")[0]["body"]
        for word in ("Bob", "bob@", "Gus", "0700", "Cat"):
            self.assertNotIn(word, body)

    def test_no_allergies(self):
        self.ok("PUT", "/diet", {"allergies": []}, who=self.ann)
        self.ok("PUT", "/diet", {"allergies": []}, who=self.bob)
        self.ok("POST", f"{self.path}/volunteer", {"role": "cook"}, who=self.ann)
        self.assertIn("Allergies: none", self.lines(self.mails("meal_cook")[0]))

    def test_skipping_eaters_change_the_numbers(self):
        self.ok("POST", f"{self.path}/attendance", {"eating": False}, who=self.bob)
        self.ok("POST", f"{self.path}/volunteer", {"role": "cook"}, who=self.ann)
        lines = self.lines(self.mails("meal_cook")[0])
        self.assertIn("Eating: 1", lines)
        self.assertIn("Allergies: celery, peanut", lines)

    def test_shopper_and_patch_send_nothing(self):
        self.ok("POST", f"{self.path}/volunteer", {"role": "shopper"}, who=self.ann)
        self.ok("PATCH", self.path, {"cook": self.ann})
        self.assertEqual(self.mails("meal_cook"), [])

    def test_brief_on_request(self):
        self.ok("PATCH", self.path, {"cook": self.ann})
        self.ok("POST", f"{self.path}/brief", who=self.ann)
        self.ok("POST", f"{self.path}/brief")
        self.assertEqual(self.mailed("meal_cook"), ["ann", "ann"])

    def test_refusals(self):
        self.refused(409, "POST", f"{self.path}/brief")
        self.ok("PATCH", self.path, {"cook": self.ann})
        self.refused(403, "POST", f"{self.path}/brief", who=self.bob)
        self.refused(404, "POST", f"{self.url}/meals/99/brief")
        self.refused(404, "POST", "/trips/99/meals/1/brief")
        self.assertEqual(self.mails("meal_cook"), [])


if __name__ == "__main__":
    unittest.main()
