"""Volunteering to cook or shop, and who sees whose full name."""

import unittest

from support import BOSS, START, ClubTest


class VolunteerTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary, self.bob, self.cat = self.members("Mary O'Brien", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.mary)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.job = f"{self.url}/meals/{self.meal}/volunteer"

    def view(self, who=1):
        return self.ok("GET", f"{self.url}/meals", who=who)["meals"][0]

    def test_take_and_give_up_a_job(self):
        self.assertEqual((self.view()["cook_name"], self.view()["shopper_name"]), (None, None))
        for _ in range(2):
            self.ok("POST", self.job, {"role": "cook"}, who=self.mary)
        self.assertEqual((self.view()["cook"], self.view()["cook_name"]), (self.mary, "Mary O'Brien"))
        self.assertEqual(self.view(self.bob)["cook_name"], "Mary O.")
        self.ok("POST", self.job, {"role": "cook", "volunteer": False}, who=self.bob)
        self.assertEqual(self.view()["cook"], self.mary)
        self.ok("POST", self.job, {"role": "cook", "volunteer": False}, who=self.mary)
        self.assertIsNone(self.view()["cook"])
        self.ok("POST", self.job, {"role": "shopper"}, who=self.bob)
        self.assertEqual(self.view(self.mary)["shopper_name"], "Bob R.")

    def test_refusals(self):
        self.refused(400, "POST", self.job, {"role": "driver"}, who=self.mary)
        self.refused(400, "POST", self.job, {}, who=self.mary)
        self.refused(400, "POST", self.job, {"role": "cook", "volunteer": "no"}, who=self.mary)
        self.refused(409, "POST", self.job, {"role": "cook"}, who=self.cat)
        self.ok("POST", self.job, {"role": "cook"}, who=self.mary)
        self.refused(409, "POST", self.job, {"role": "cook"}, who=self.bob)
        self.refused(404, "POST", f"{self.url}/meals/99/volunteer", {"role": "cook"}, who=self.bob)
        self.refused(404, "POST", "/trips/99/meals/1/volunteer", {"role": "cook"}, who=self.bob)

    def test_refused_once_started_or_cancelled(self):
        self.set_time(START)
        self.refused(409, "POST", self.job, {"role": "cook"}, who=self.mary)
        self.set_time("2027-04-01T12:00:00Z")
        self.ok("POST", f"{self.url}/cancel")
        self.refused(409, "POST", self.job, {"role": "cook"}, who=self.mary)


class NamesInMailTest(ClubTest):
    def test_signature_and_room_mates_are_short_except_to_organisers(self):
        sam = self.member("Sam Van Dyke", organiser=True)
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"contacts": [sam]})
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Loft", "beds": 4}]})
        self.join(walk, ann)
        self.join(walk, 1)
        self.join(walk, sam)
        bodies = {mail["to"]: mail["body"] for mail in self.mails("room")}
        self.assertIn("Sam D.", bodies["ann@example.org"])
        self.assertNotIn("Van Dyke", bodies["ann@example.org"])
        self.assertIn("Ann Lee", bodies[BOSS])


if __name__ == "__main__":
    unittest.main()
