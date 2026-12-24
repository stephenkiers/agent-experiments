"""Ticket 23: copy the rooms and the meals as well."""

import unittest

from support import ClubTest, START

NEXT = "2027-06-01T08:00:00Z"


class CopyWithTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=5)
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [
            {"name": "Dorm", "beds": 3, "accessible": True, "price": "9.50"}, {"name": "Twin", "beds": 2}]})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Twin"})
        self.ok("POST", f"/trips/{self.walk}/cabins/together", {"member_ids": [self.ann, self.bob]})
        self.meal = self.ok("POST", f"/trips/{self.walk}/meals", {
            "name": "Chilli", "kind": "dinner", "date": "2027-05-01", "cook": self.ann, "shopper": self.bob,
            "ingredients": [{"item": "beans", "per_person": 100, "unit": "g", "allergens": ["soy"]}],
            "variants": {"vegan": [{"item": "tofu", "per_person": 50, "unit": "g"}]}})
        self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Porridge", "kind": "breakfast",
                                                       "ingredients": [{"item": "oats", "per_person": 60, "unit": "g"}]})

    def copy(self, **extra):
        return self.call("POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT, **extra})

    def rooms(self, trip):
        return self.ok("GET", f"/trips/{trip}/cabins")

    def meals(self, trip):
        return self.ok("GET", f"/trips/{trip}/meals")["meals"]

    def test_plain_copy_has_no_rooms_or_meals(self):
        status, reply = self.copy()
        self.assertEqual(status, 201)
        self.assertEqual(self.rooms(reply["id"])["rooms"], [])
        self.assertEqual(self.meals(reply["id"]), [])

    def test_rooms_copied_empty_and_unheld(self):
        status, reply = self.copy(**{"with": ["rooms"]})
        self.assertEqual(status, 201)
        new = self.rooms(reply["id"])
        self.assertEqual([(r["name"], r["beds"], r["accessible"], r["price_pence"], r["occupants"])
                          for r in new["rooms"]],
                         [("Dorm", 3, True, 950, []), ("Twin", 2, False, None, [])])
        self.assertEqual(self.meals(reply["id"]), [])

    def test_rooms_copy_keeps_no_placements_and_groups(self):
        _, reply = self.copy(**{"with": ["rooms"]})
        new = reply["id"]
        self.join(new, self.bob)
        self.join(new, self.ann)
        plan = {r["name"]: [o["member_id"] for o in r["occupants"]] for r in self.rooms(new)["rooms"]}
        self.assertEqual(plan, {"Dorm": [self.bob, self.ann], "Twin": []})

    def test_meals_copied_with_new_ids_and_no_date_cook_shopper(self):
        status, reply = self.copy(**{"with": ["meals"]})
        self.assertEqual(status, 201)
        old, new = self.meals(self.walk), self.meals(reply["id"])
        self.assertEqual([m["name"] for m in new], ["Chilli", "Porridge"])
        self.assertEqual([m["kind"] for m in new], ["dinner", "breakfast"])
        chilli = new[0]
        self.assertEqual(chilli["ingredients"][0]["item"], "beans")
        self.assertEqual(chilli["ingredients"][0]["allergens"], ["soy"])
        self.assertEqual(list(chilli["variants"]), ["vegan"])
        for meal in new:
            self.assertIsNone(meal["date"])
            self.assertIsNone(meal["cook"])
            self.assertIsNone(meal["shopper"])
        self.assertEqual(self.rooms(reply["id"])["rooms"], [])
        self.assertEqual(old[0]["cook"], self.ann)       # the original is unchanged
        self.assertEqual(old[0]["date"], "2027-05-01")

    def test_both_and_original_unchanged(self):
        before_rooms, before_meals = self.rooms(self.walk), self.meals(self.walk)
        status, reply = self.copy(**{"with": ["rooms", "meals"]})
        self.assertEqual(status, 201)
        self.assertEqual(len(self.rooms(reply["id"])["rooms"]), 2)
        self.assertEqual(len(self.meals(reply["id"])), 2)
        self.assertEqual(self.rooms(self.walk), before_rooms)
        self.assertEqual(self.meals(self.walk), before_meals)

    def test_copied_meals_are_independent(self):
        _, reply = self.copy(**{"with": ["meals"]})
        new = self.meals(reply["id"])
        self.ok("DELETE", f"/trips/{reply['id']}/meals/{new[0]['id']}")
        self.assertEqual(len(self.meals(self.walk)), 2)

    def test_bad_with_is_refused_and_nothing_made(self):
        before = self.ok("GET", "/export")["trips"]
        for bad in (["beds"], "rooms", ["rooms", 3], 5, {"rooms": 1}):
            with self.subTest(bad=bad):
                status, reply = self.copy(**{"with": bad})
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
        self.assertEqual(self.ok("GET", "/export")["trips"], before)

    def test_trip_without_hut_or_meals_copies_fine(self):
        bare = self.trip()
        status, _ = self.call("POST", f"/trips/{bare}/copy", {"starts_at": NEXT, "with": ["rooms", "meals"]})
        self.assertEqual(status, 201)


if __name__ == "__main__":
    unittest.main()
