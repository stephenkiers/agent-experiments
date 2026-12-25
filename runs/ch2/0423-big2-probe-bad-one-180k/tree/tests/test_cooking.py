"""Who is cooking: names beside the jobs, volunteering, and short names for other members."""

import unittest

from support import START, ClubTest


class CookingTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Mary O'Brien")
        self.bob = self.member("Bob Ray")
        self.cat = self.member("Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.vol = f"{self.url}/meals/{self.meal}/volunteer"

    def view(self, who):
        return self.ok("GET", f"{self.url}/meals", who=who)["meals"][0]

    def test_names_are_null_until_someone_takes_the_job(self):
        view = self.view(self.bob)
        self.assertIsNone(view["cook_name"])
        self.assertIsNone(view["shopper_name"])

    def test_volunteering_and_short_names(self):
        self.ok("POST", self.vol, {"role": "cook"}, who=self.ann)
        self.ok("POST", self.vol, {"role": "cook"}, who=self.ann)
        self.ok("POST", self.vol, {"role": "shopper"}, who=self.bob)
        self.join(self.walk, self.cat)
        view = self.view(self.cat)
        self.assertEqual((view["cook"], view["cook_name"]), (self.ann, "Mary O."))
        self.assertEqual(view["shopper_name"], "Bob R.")
        self.assertEqual(self.view(self.ann)["cook_name"], "Mary O'Brien")
        self.assertEqual(self.view(1)["cook_name"], "Mary O'Brien")

    def test_giving_up(self):
        self.ok("POST", self.vol, {"role": "cook"}, who=self.ann)
        self.ok("POST", self.vol, {"role": "cook", "volunteer": False}, who=self.bob)
        self.assertEqual(self.view(1)["cook"], self.ann)
        self.ok("POST", self.vol, {"role": "cook", "volunteer": False}, who=self.ann)
        self.assertIsNone(self.view(1)["cook"])

    def test_refusals(self):
        self.refused(400, "POST", self.vol, {"role": "chef"}, who=self.ann)
        self.refused(400, "POST", self.vol, {}, who=self.ann)
        self.ok("POST", self.vol, {"role": "cook"}, who=self.ann)
        self.refused(409, "POST", self.vol, {"role": "cook"}, who=self.bob)
        self.refused(409, "POST", self.vol, {"role": "shopper"}, who=self.cat)
        self.refused(404, "POST", f"{self.url}/meals/99/volunteer", {"role": "cook"}, who=self.ann)
        self.refused(404, "POST", f"/trips/99/meals/1/volunteer", {"role": "cook"}, who=self.ann)

    def test_cancelled_or_started_trip(self):
        self.ok("POST", f"{self.url}/cancel")
        self.refused(409, "POST", self.vol, {"role": "cook"}, who=self.ann)

    def test_started_trip(self):
        self.at(START)
        self.refused(409, "POST", self.vol, {"role": "cook"}, who=self.ann)

    def test_other_members_are_short_everywhere_for_members(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "10.00", "paid_by": self.ann},
                who=1)
        costs = self.ok("GET", f"{self.url}/costs", who=self.bob)["costs"]
        self.assertEqual(costs[0]["paid_by_name"], "Mary O.")
        costs = self.ok("GET", f"{self.url}/costs", who=1)["costs"]
        self.assertEqual(costs[0]["paid_by_name"], "Mary O'Brien")


class BriefTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.brief = f"{self.url}/meals/{self.meal}/brief"

    def test_volunteer_sends_numbers_only(self):
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["peanut"]}, who=self.bob)
        self.ok("PUT", "/diet", {"allergies": ["milk", "egg"]}, who=self.cat)
        self.ok("POST", f"{self.url}/meals/{self.meal}/volunteer", {"role": "cook"}, who=self.ann)
        sent = self.mails("meal_cook")
        self.assertEqual(len(sent), 1)
        text = sent[0]["subject"] + "\n" + sent[0]["body"]
        self.assertIn("Stew", sent[0]["subject"])
        self.assertIn("Peak walk", sent[0]["subject"])
        self.assertIn("Eating: 3", text)
        self.assertIn("none: 2", text)
        self.assertIn("vegan: 1", text)
        self.assertIn("Allergies: egg, milk, peanut", text)
        for word in ("Bob", "Cat", "bob@", "0700"):
            self.assertNotIn(word, sent[0]["body"])

    def test_no_allergies_and_a_guest(self):
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": self.ann})
        self.assertEqual(self.mails("meal_cook"), [])
        self.ok("POST", self.brief)
        self.ok("POST", self.brief, who=self.ann)
        sent = self.mails("meal_cook")
        self.assertEqual(len(sent), 2)
        self.assertIn("Allergies: none", sent[0]["body"])

    def test_refusals(self):
        self.refused(409, "POST", self.brief)
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": self.ann})
        self.refused(403, "POST", self.brief, who=self.bob)
        self.refused(404, "POST", f"{self.url}/meals/99/brief")
        self.refused(404, "POST", "/trips/99/meals/1/brief")


if __name__ == "__main__":
    unittest.main()
