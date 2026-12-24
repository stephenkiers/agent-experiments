"""Ticket 6: who is cooking, volunteering, and what members may see of each other."""

import json
import unittest

from support import AFTER, ClubTest


class CookingTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary, self.bob, self.out = self.members("Mary O'Brien", "Bob Ray", "Cher")
        self.walk = self.trip()
        self.join(self.walk, self.mary)
        self.join(self.walk, self.bob)
        self.meal = self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner"})["id"]

    def volunteer(self, who, role="cook", **extra):
        return self.call("POST", f"/trips/{self.walk}/meals/{self.meal}/volunteer", {"role": role, **extra}, who=who)

    def meal_view(self, who):
        return self.ok("GET", f"/trips/{self.walk}/meals", who=who)["meals"][0]

    def test_names_are_null_when_nobody_has_the_job(self):
        view = self.meal_view(1)
        self.assertEqual((view["cook"], view["cook_name"], view["shopper"], view["shopper_name"]),
                         (None, None, None, None))

    def test_volunteering_and_names_by_viewer(self):
        self.assertEqual(self.volunteer(self.mary)[0], 200)
        self.assertEqual(self.volunteer(self.bob, "shopper")[0], 200)
        for who, cook in ((1, "Mary O'Brien"), (self.bob, "Mary O."), (self.mary, "Mary O.")):
            view = self.meal_view(who)
            self.assertEqual((view["cook"], view["cook_name"]), (self.mary, cook))
        self.assertEqual(self.meal_view(1)["shopper_name"], "Bob Ray")
        self.assertEqual(self.meal_view(self.mary)["shopper_name"], "Bob R.")

    def test_taking_again_changes_nothing_and_giving_up(self):
        self.volunteer(self.mary)
        self.assertEqual(self.volunteer(self.mary)[0], 200)
        self.assertEqual(self.meal_view(1)["cook"], self.mary)
        self.assertEqual(self.volunteer(self.bob, volunteer=False)[0], 200)   # not theirs: nothing happens
        self.assertEqual(self.meal_view(1)["cook"], self.mary)
        self.assertEqual(self.volunteer(self.mary, volunteer=False)[0], 200)
        self.assertEqual(self.meal_view(1)["cook"], None)
        self.assertEqual(self.volunteer(self.mary, volunteer=False)[0], 200)

    def test_refusals(self):
        self.volunteer(self.mary)
        for role in ("chef", None, 5, ""):
            got, reply = self.volunteer(self.bob, role)
            self.assertEqual(got, 400, reply)
        got, reply = self.volunteer(self.bob, volunteer="no")
        self.assertEqual(got, 400)
        for who in (self.bob, self.out):
            got, reply = self.volunteer(who)
            self.assertEqual(got, 409)
            self.assertTrue(reply["message"])
        self.assertEqual(self.volunteer(self.out, "shopper")[0], 409)
        self.assertEqual(self.call("POST", f"/trips/{self.walk}/meals/99/volunteer", {"role": "cook"}, who=self.bob)[0], 404)
        self.assertEqual(self.call("POST", f"/trips/99/meals/{self.meal}/volunteer", {"role": "cook"}, who=self.bob)[0], 404)

    def test_cancelled_or_started_trip(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(self.volunteer(self.mary)[0], 409)
        other = self.trip(starts_at="2027-04-20T08:00:00Z")
        self.join(other, self.mary)
        meal = self.ok("POST", f"/trips/{other}/meals", {"name": "Tea", "kind": "dinner"})["id"]
        self.at("2027-04-20T09:00:00Z")
        got, _ = self.call("POST", f"/trips/{other}/meals/{meal}/volunteer", {"role": "cook"}, who=self.mary)
        self.assertEqual(got, 409)

    def test_organisers_still_name_a_cook(self):
        self.ok("PATCH", f"/trips/{self.walk}/meals/{self.meal}", {"cook": self.bob})
        self.assertEqual(self.meal_view(self.mary)["cook_name"], "Bob R.")


class PrivacyTest(ClubTest):
    def test_members_never_see_other_peoples_contact_details_or_long_names(self):
        mary, bob = self.member("Mary O'Brien", phone="07111222333"), self.member("Bob Ray", phone="07444555666")
        walk = self.trip()
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 4}]})
        self.join(walk, mary)
        self.join(walk, bob)
        meal = self.ok("POST", f"/trips/{walk}/meals", {"name": "Stew", "kind": "dinner", "cook": bob})["id"]
        self.ok("POST", f"/trips/{walk}/costs", {"description": "Food", "amount": "10"}, who=bob)
        self.ok("POST", f"/trips/{walk}/costs", {"description": "Fuel", "amount": "6", "paid_by": mary})
        self.at(AFTER)
        self.ok("POST", f"/trips/{walk}/settle")
        paths = [f"/trips/{walk}", "/trips", f"/trips/{walk}/cabins", f"/trips/{walk}/meals",
                 f"/trips/{walk}/costs", f"/trips/{walk}/settlement", f"/trips/{walk}/costs/log", f"/trips/{walk}/shopping", "/me", "/diet"]
        for path in paths:
            status, reply = self.call("GET", path, who=mary)
            text = json.dumps(reply)
            with self.subTest(path=path):
                for secret in ("bob@example.org", "07444555666", "Bob Ray", "boss@example.org"):
                    self.assertNotIn(secret, text)
        self.assertIn("mary@example.org", json.dumps(self.ok("GET", "/me", who=mary)))


if __name__ == "__main__":
    unittest.main()
