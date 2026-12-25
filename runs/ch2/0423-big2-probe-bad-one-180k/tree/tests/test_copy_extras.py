"""Copying a trip with its rooms and meals."""

import unittest

from support import ClubTest

NEXT = "2027-06-01T08:00:00Z"


class CopyExtrasTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.ok("PUT", self.url + "/rooms", {"rooms": [
            {"name": "Dorm", "beds": 4, "accessible": True, "price": "10"}, {"name": "Twin", "beds": 2}]})
        for who in (self.ann, self.bob):
            self.join(self.walk, who)
        self.ok("POST", self.url + "/cabins/place", {"member_id": self.ann, "room": "Twin"})
        self.ok("POST", self.url + "/cabins/together", {"member_ids": [self.ann, self.bob]})
        self.ok("POST", self.url + "/cabins/hold")
        self.m1 = self.ok("POST", self.url + "/meals", {
            "name": "Stew", "kind": "dinner", "date": "2027-05-01", "cook": self.ann, "shopper": self.bob,
            "ingredients": [{"item": "beans", "unit": "g", "per_person": 100}],
            "variants": {"vegan": [{"item": "tofu", "unit": "g", "per_person": 100}]}})["id"]
        self.ok("POST", f"{self.url}/meals/{self.m1}/attendance", {"eating": False}, who=self.bob)

    def copy(self, **extra):
        return self.ok("POST", self.url + "/copy", {"starts_at": NEXT, **extra})["id"]

    def test_default_has_neither(self):
        new = self.copy()
        self.assertEqual(self.ok("GET", f"/trips/{new}/cabins")["rooms"], [])
        self.assertEqual(self.ok("GET", f"/trips/{new}/meals")["meals"], [])

    def test_rooms_only(self):
        new = self.copy(**{"with": ["rooms"]})
        cabins = self.ok("GET", f"/trips/{new}/cabins")
        self.assertFalse(cabins["held"])
        self.assertEqual([(r["name"], r["beds"], r["accessible"], r["price_pence"], r["occupants"])
                          for r in cabins["rooms"]], [("Dorm", 4, True, 1000, []), ("Twin", 2, False, None, [])])
        self.assertEqual(self.ok("GET", f"/trips/{new}/meals")["meals"], [])
        old = self.ok("GET", self.url + "/cabins")
        self.assertTrue(old["held"])

    def test_meals_only_with_new_ids_and_cleared_fields(self):
        extra = self.ok("POST", self.url + "/meals", {"name": "Eggs", "kind": "breakfast"})["id"]
        new = self.copy(**{"with": ["meals"]})
        meals = self.ok("GET", f"/trips/{new}/meals")["meals"]
        self.assertEqual([(m["id"], m["name"], m["kind"], m["date"], m["cook"], m["shopper"]) for m in meals],
                         [(1, "Stew", "dinner", None, None, None), (2, "Eggs", "breakfast", None, None, None)])
        self.assertEqual(meals[0]["ingredients"][0]["item"], "beans")
        self.assertIn("vegan", meals[0]["variants"])
        self.assertEqual(self.ok("GET", f"/trips/{new}/cabins")["rooms"], [])
        self.assertEqual(self.ok("POST", f"/trips/{new}/meals", {"name": "N", "kind": "lunch"})["id"], 3)
        self.assertEqual(self.ok("GET", f"/trips/{new}/shopping")["shopped"], False)
        # the original is unchanged
        old = self.ok("GET", self.url + "/meals")["meals"]
        self.assertEqual([m["id"] for m in old], [self.m1, extra])
        self.assertEqual(old[0]["date"], "2027-05-01")
        self.assertEqual(old[0]["cook"], self.ann)

    def test_both_and_nobody_skips(self):
        new = self.copy(**{"with": ["rooms", "meals"]})
        meal = self.ok("GET", f"/trips/{new}/meals")["meals"][0]
        self.assertEqual(meal["headcount"], 0)
        self.assertEqual(len(self.ok("GET", f"/trips/{new}/cabins")["rooms"]), 2)

    def test_bad_with(self):
        for bad in (["beds"], "rooms", None, [1], ["rooms", "x"], {"a": 1}):
            self.refused(400, "POST", self.url + "/copy", {"starts_at": NEXT, "with": bad})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)


if __name__ == "__main__":
    unittest.main()
