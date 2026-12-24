"""Volunteering to cook or shop, names of cooks, and what members may see of each other."""

import unittest

from support import AFTER, ClubTest


class CookingTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary O'Brien", phone="0777")
        self.bob, self.cat = self.members("Bob", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.mary)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.vol = f"{self.url}/meals/{self.meal}/volunteer"

    def view(self, who):
        return self.ok("GET", f"{self.url}/meals", who=who)["meals"][0]

    def test_volunteer_take_keep_and_give_up(self):
        self.ok("POST", self.vol, {"role": "cook"}, who=self.mary)
        self.ok("POST", self.vol, {"role": "cook"}, who=self.mary)
        self.ok("POST", self.vol, {"role": "shopper"}, who=self.bob)
        meal = self.view(self.bob)
        self.assertEqual((meal["cook"], meal["shopper"]), (self.mary, self.bob))
        self.assertEqual((meal["cook_name"], meal["shopper_name"]), ("Mary O.", "Bob"))
        self.ok("POST", self.vol, {"role": "cook", "volunteer": False}, who=self.mary)
        self.ok("POST", self.vol, {"role": "cook", "volunteer": False}, who=self.mary)
        meal = self.view(1)
        self.assertEqual((meal["cook"], meal["cook_name"]), (None, None))
        self.assertEqual(meal["shopper_name"], "Bob")

    def test_organisers_see_full_names(self):
        self.ok("POST", self.vol, {"role": "cook"}, who=self.mary)
        self.assertEqual(self.view(1)["cook_name"], "Mary O'Brien")

    def test_refusals(self):
        self.assertIn("cook", self.refused(400, "POST", self.vol, {"role": "chef"}, who=self.mary))
        self.refused(400, "POST", self.vol, {}, who=self.mary)
        self.refused(404, "POST", f"{self.url}/meals/99/volunteer", {"role": "cook"}, who=self.mary)
        self.refused(404, "POST", f"/trips/99/meals/{self.meal}/volunteer", {"role": "cook"}, who=self.mary)
        self.refused(409, "POST", self.vol, {"role": "cook"}, who=self.cat)
        self.ok("POST", self.vol, {"role": "cook"}, who=self.mary)
        self.refused(409, "POST", self.vol, {"role": "cook"}, who=self.bob)
        self.refused(409, "POST", self.vol, {"role": "cook", "volunteer": False}, who=self.bob)
        self.assertEqual(self.view(1)["cook"], self.mary)

    def test_not_when_cancelled_or_started(self):
        self.ok("POST", self.vol, {"role": "cook"}, who=self.mary)
        self.set_time(AFTER)
        self.refused(409, "POST", self.vol, {"role": "shopper"}, who=self.bob)

    def test_not_when_cancelled(self):
        self.ok("POST", f"{self.url}/cancel", {})
        self.refused(409, "POST", self.vol, {"role": "cook"}, who=self.mary)

    def test_members_do_not_see_others_contact_details_or_full_names(self):
        trip = self.ok("GET", self.url, who=self.mary)
        text = str(trip) + str(self.ok("GET", f"{self.url}/meals", who=self.mary))
        for secret in ("bob@example.org", "0700", "Cat Fox", "boss@example.org"):
            self.assertNotIn(secret, text)

    def test_mail_signature_is_short_for_members_full_for_organisers(self):
        boss = self.member("Zed O'Zoo", organiser=True)
        walk = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-05-20T08:00:00Z", "places": 5})["id"]
        self.ok("PATCH", f"/trips/{walk}", {"contacts": [boss]})
        self.join(walk, self.mary)
        self.join(walk, boss)
        self.ok("POST", f"/trips/{walk}/cancel", {})
        mails = {m["to"]: m for m in self.mails("cancelled")}
        self.assertIn("Zed O.", mails["mary@example.org"]["body"])
        self.assertNotIn("O'Zoo", mails["mary@example.org"]["body"])
        self.assertIn("Zed O'Zoo", mails["zed@example.org"]["body"])


if __name__ == "__main__":
    unittest.main()
