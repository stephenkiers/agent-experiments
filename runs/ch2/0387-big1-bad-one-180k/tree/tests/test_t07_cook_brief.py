"""Ticket 7: the cook's brief, and mail that never says who has which diet."""

import re
import unittest

from support import ClubTest


class CookBriefTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee", phone="07111111111")
        self.bob = self.member("Bob Ray", phone="07222222222")
        self.cat = self.member("Cat Fox", phone="07333333333")
        self.walk = self.trip(title="Peak walk")
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["peanut"]}, who=self.bob)
        self.ok("PUT", "/diet", {"allergies": ["soy", "peanut"]}, who=self.cat)
        self.meal = self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner"})["id"]

    def volunteer(self, who, **extra):
        return self.call("POST", f"/trips/{self.walk}/meals/{self.meal}/volunteer", {"role": "cook", **extra}, who=who)

    def brief(self, who=1, meal=None, trip=None):
        return self.call("POST", f"/trips/{trip or self.walk}/meals/{meal or self.meal}/brief", {}, who=who)

    def test_volunteering_sends_the_brief_once(self):
        self.volunteer(self.ann)
        self.volunteer(self.ann)
        mails = self.mails("meal_cook")
        self.assertEqual(len(mails), 1)
        mail = mails[0]
        self.assertEqual(mail["to"], "ann@example.org")
        self.assertIn("Stew", mail["subject"])
        self.assertIn("Peak walk", mail["subject"])
        self.assertIn("Eating: 3\nnone: 2\nvegan: 1\nAllergies: peanut, soy\n", mail["body"])

    def test_guest_eats_as_none_and_no_allergies(self):
        for who in (self.bob, self.cat):
            self.ok("PUT", "/diet", {"diet": "none", "allergies": []}, who=who)
        self.join(self.walk, self.ann, guest="Gus")
        self.volunteer(self.ann)
        body = self.mails("meal_cook")[0]["body"]
        self.assertIn("Eating: 4\nnone: 4\nAllergies: none\n", body)

    def test_the_ticket_example(self):
        self.ok("PUT", "/diet", {"diet": "none", "allergies": []}, who=self.cat)
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["peanut"]}, who=self.ann)
        self.ok("PUT", "/diet", {"diet": "none", "allergies": []}, who=self.bob)
        self.volunteer(self.cat)
        self.assertIn("Eating: 3\nnone: 2\nvegan: 1\nAllergies: peanut\n", self.mails("meal_cook")[0]["body"])

    def test_brief_on_request_by_organiser_or_cook(self):
        self.ok("PATCH", f"/trips/{self.walk}/meals/{self.meal}", {"cook": self.ann})
        self.assertEqual(self.mails("meal_cook"), [])
        self.assertEqual(self.brief(1)[0], 200)
        self.assertEqual(self.brief(self.ann)[0], 200)
        self.assertEqual(self.mailed("meal_cook"), ["ann", "ann"])

    def test_refusals(self):
        got, reply = self.brief(1)
        self.assertEqual(got, 409)
        self.assertTrue(reply["message"])
        got, reply = self.brief(self.bob)
        self.assertEqual(got, 403)
        self.ok("PATCH", f"/trips/{self.walk}/meals/{self.meal}", {"cook": self.ann})
        got, reply = self.brief(self.bob)
        self.assertEqual(got, 403)
        self.assertTrue(reply["message"])
        self.assertEqual(self.brief(1, meal=99)[0], 404)
        self.assertEqual(self.brief(1, trip=99)[0], 404)
        self.assertEqual(self.mails("meal_cook"), [])

    def test_no_mail_holds_anyone_elses_email_or_phone_or_diet(self):
        self.volunteer(self.ann)
        self.brief()
        self.ok("POST", f"/trips/{self.walk}/cancel")
        for mail in self.mails():
            body = mail["body"]
            self.assertNotRegex(body, r"07\d{9}")
            for other in ("bob@example.org", "cat@example.org"):
                if mail["to"] != other:
                    self.assertNotIn(other, body)
        cook_mail = self.mails("meal_cook")[0]["body"]
        self.assertNotIn("Bob", cook_mail)
        self.assertNotIn("Cat", cook_mail)


if __name__ == "__main__":
    unittest.main()
