"""Volunteering to cook or shop, and what members see of each other."""

import unittest

from support import AFTER, LATE, ClubTest


class VolunteerTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.mary = self.member("Mary O'Brien", phone="07999")
        self.cat = self.member("Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.mary)
        self.url = f"/trips/{self.walk}/meals"
        self.meal = self.ok("POST", self.url, {"name": "Stew", "kind": "dinner"})["id"]
        self.path = f"{self.url}/{self.meal}/volunteer"

    def view(self, who=1):
        return self.ok("GET", self.url, who=who)["meals"][0]

    def jobs(self):
        view = self.view()
        return view["cook"], view["shopper"]

    def test_take_repeat_and_give_up(self):
        self.assertEqual((self.view()["cook_name"], self.view()["shopper_name"]), (None, None))
        for _ in range(2):
            self.ok("POST", self.path, {"role": "cook"}, who=self.mary)
        self.ok("POST", self.path, {"role": "shopper"}, who=self.ann)
        self.assertEqual(self.jobs(), (self.mary, self.ann))
        self.ok("POST", self.path, {"role": "cook", "volunteer": False}, who=self.ann)
        self.assertEqual(self.jobs(), (self.mary, self.ann))
        self.ok("POST", self.path, {"role": "cook", "volunteer": False}, who=self.mary)
        self.assertEqual(self.jobs(), (None, self.ann))

    def test_names_are_short_for_other_members(self):
        self.ok("POST", self.path, {"role": "cook"}, who=self.mary)
        self.assertEqual(self.view(self.ann)["cook_name"], "Mary O.")
        self.assertEqual(self.view(self.mary)["cook_name"], "Mary O'Brien")
        self.assertEqual(self.view()["cook_name"], "Mary O'Brien")

    def test_refusals(self):
        self.ok("POST", self.path, {"role": "cook"}, who=self.mary)
        for body in [{}, {"role": "chef"}, {"role": ["cook"]}, {"role": "cook", "volunteer": "no"}]:
            self.refused(400, "POST", self.path, body, who=self.ann)
        self.refused(409, "POST", self.path, {"role": "cook"}, who=self.ann)
        self.refused(409, "POST", self.path, {"role": "shopper"}, who=self.cat)
        self.refused(404, "POST", f"{self.url}/99/volunteer", {"role": "cook"}, who=self.ann)
        self.refused(404, "POST", f"/trips/99/meals/1/volunteer", {"role": "cook"}, who=self.ann)
        self.assertEqual(self.jobs(), (self.mary, None))

    def test_refused_once_started_or_cancelled(self):
        self.set_time(LATE)
        self.ok("POST", self.path, {"role": "cook"}, who=self.ann)
        self.set_time(AFTER)
        self.refused(409, "POST", self.path, {"role": "cook", "volunteer": False}, who=self.ann)
        self.set_time(LATE)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.refused(409, "POST", self.path, {"role": "shopper"}, who=self.ann)

    def test_mail_shows_members_short_names_only(self):
        boss = self.member("Olive Green", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [boss]})
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Bus", "amount": 10, "paid_by": self.mary})
        self.set_time(AFTER)
        self.ok("POST", f"/trips/{self.walk}/settle")
        body = self.mails("owe")[0]["body"]
        self.assertIn("Mary O.", body)
        self.assertIn("Olive G.", body)
        for hidden in ("O'Brien", "Green", "07999", "@"):
            self.assertNotIn(hidden, body)


if __name__ == "__main__":
    unittest.main()
