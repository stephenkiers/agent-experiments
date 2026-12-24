"""Members never see another member's email or phone, and see only short names."""

import json
import unittest

from support import ClubTest


class PrivacyTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary, self.bob = self.member("Mary O'Brien", phone="0711"), self.member("Bob Ray", phone="0722")
        self.cher = self.member("Cher", phone="0733")
        self.walk = self.trip()
        for m in (self.mary, self.bob, self.cher):
            self.join(self.walk, m)

    def assert_clean(self, reply, *hidden):
        text = json.dumps(reply)
        for word in ("mary@", "bob@", "cher@", "0711", "0722", "0733", "Mary O'Brien", "Bob Ray", *hidden):
            self.assertNotIn(word, text)

    def test_trip_views(self):
        view = self.ok("GET", f"/trips/{self.walk}", who=self.bob)
        self.assertIn("Mary O.", json.dumps(view))
        self.assertIn("Cher", json.dumps(view))
        self.assert_clean({**view, "me": None})
        self.assertIn("Mary O'Brien", json.dumps(self.ok("GET", f"/trips/{self.walk}")))

    def test_meal_names(self):
        meal = self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner", "cook": self.mary,
                                                              "shopper": self.cher})["id"]
        meals = self.ok("GET", f"/trips/{self.walk}/meals", who=self.bob)
        self.assertEqual(meals["meals"][0]["cook_name"], "Mary O.")
        self.assertEqual(meals["meals"][0]["shopper_name"], "Cher")
        self.assert_clean(meals)

    def test_mail_signature_is_short_for_members(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [self.member("Olive Green", organiser=True)]})
        self.ok("PATCH", f"/trips/{self.walk}", {"title": "New title"})
        sent = [m for m in self.mails("changed") if m["to"].startswith("mary")][0]
        self.assertIn("Olive G.", sent["body"])
        self.assertNotIn("Olive Green", sent["body"])


if __name__ == "__main__":
    unittest.main()
