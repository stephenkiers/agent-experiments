"""Change 23: copy the rooms and the meals as well."""

import json

from support import ClubTest

NEXT = "2027-06-05T08:00:00Z"


def food(item, per_person, unit="g", allergens=()):
    return {"item": item, "per_person": per_person, "unit": unit, "allergens": list(allergens)}


class CopyPartsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=4)
        self.url = f"/trips/{self.walk}"
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [
            {"name": "Oak", "beds": 2, "accessible": True, "price": "9.00"}, {"name": "Elm", "beds": 2}]})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.bob, "room": "Elm"})
        self.ok("POST", f"{self.url}/cabins/together", {"member_ids": [self.ann, self.bob]})
        self.ok("POST", f"{self.url}/bunkmates", {"with": ["bob@example.org"]}, who=self.ann)
        self.ok("POST", f"{self.url}/cabins/hold")
        self.first = self.ok("POST", f"{self.url}/meals", {
            "name": "Stew", "kind": "dinner", "date": "2027-05-01", "ingredients": [food("Beef", 100, "g", ["x"])],
            "variants": {"vegan": [food("Beans", 80)]}, "cook": self.ann, "shopper": self.bob})["id"]
        self.second = self.ok("POST", f"{self.url}/meals", {"name": "Toast", "kind": "breakfast"})["id"]
        self.ok("POST", f"{self.url}/meals/{self.first}/attendance", {"eating": False}, who=self.bob)
        self.ok("POST", f"{self.url}/shopping/done")

    def copy(self, **extra):
        return self.ok("POST", f"{self.url}/copy", {"starts_at": NEXT, **extra})["id"]

    def test_by_default_no_rooms_and_no_meals(self):
        new = self.copy()
        self.assertEqual(self.ok("GET", f"/trips/{new}/cabins")["rooms"], [])
        self.assertEqual(self.ok("GET", f"/trips/{new}/meals")["meals"], [])
        new = self.copy(**{"with": []})
        self.assertEqual(self.ok("GET", f"/trips/{new}/meals")["meals"], [])

    def test_rooms_come_without_people_or_placements(self):
        new = self.copy(**{"with": ["rooms"]})
        view = self.ok("GET", f"/trips/{new}/cabins")
        self.assertFalse(view["held"])
        self.assertEqual([(r["name"], r["beds"], r["accessible"], r["price_pence"], r["occupants"])
                          for r in view["rooms"]], [("Oak", 2, True, 900, []), ("Elm", 2, False, None, [])])
        self.assertEqual(self.ok("POST", f"/trips/{new}/signup", {}, who=self.bob)["status"], "going")
        self.assertEqual(self.ok("GET", f"/trips/{new}/cabins", who=self.bob)["room"], "Oak")  # first bed, no pins
        hut = self.office.record.trips[new].hut
        self.assertEqual((hut.pins, hut.groups, hut.requests, hut.needs, hut.held), ({}, [], {}, [], False))

    def test_meals_come_with_new_ids_and_nothing_personal(self):
        self.ok("POST", f"{self.url}/meals", {"name": "Late", "kind": "snack"})
        self.ok("DELETE", f"{self.url}/meals/{self.second}")
        new = self.copy(**{"with": ["meals"]})
        meals = self.ok("GET", f"/trips/{new}/meals")["meals"]
        self.assertEqual([(m["id"], m["name"], m["kind"], m["date"], m["cook"], m["shopper"]) for m in meals],
                         [(1, "Stew", "dinner", None, None, None), (2, "Late", "snack", None, None, None)])
        stew = meals[0]
        self.assertEqual([i["item"] for i in stew["ingredients"]], ["Beef"])
        self.assertEqual(stew["ingredients"][0]["allergens"], ["x"])
        self.assertEqual([i["item"] for i in stew["variants"]["vegan"]], ["Beans"])
        self.assertEqual(stew["headcount"], 0)
        self.assertFalse(self.ok("GET", f"/trips/{new}/shopping")["shopped"])
        self.assertEqual(self.office.record.meal_plans[new].meals[0].skipped, [])
        self.assertEqual(self.ok("POST", f"/trips/{new}/meals", {"name": "More", "kind": "lunch"})["id"], 3)

    def test_both_and_the_original_is_unchanged(self):
        before = json.dumps(self.office.record.trips[self.walk].to_dict()), json.dumps(
            self.office.record.meal_plans[self.walk].to_dict())
        new = self.copy(**{"with": ["rooms", "meals"]})
        self.assertEqual(len(self.ok("GET", f"/trips/{new}/cabins")["rooms"]), 2)
        self.assertEqual(len(self.ok("GET", f"/trips/{new}/meals")["meals"]), 2)
        self.ok("PATCH", f"/trips/{new}/meals/1", {"name": "Changed"})
        self.ok("PUT", f"/trips/{new}/rooms", {"rooms": [{"name": "Z", "beds": 1}]})
        after = json.dumps(self.office.record.trips[self.walk].to_dict()), json.dumps(
            self.office.record.meal_plans[self.walk].to_dict())
        self.assertEqual(before, after)
        self.assertEqual(self.ok("GET", f"{self.url}/meals")["meals"][0]["name"], "Stew")

    def test_bad_with_values_are_refused(self):
        for bad in ["rooms", ["beds"], ["rooms", 5], 5, {"rooms": True}, [["rooms"]], None]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "POST", f"{self.url}/copy", {"starts_at": NEXT, "with": bad}))
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)

    def test_copying_a_trip_without_rooms_or_meals_works(self):
        walk = self.trip()
        new = self.ok("POST", f"/trips/{walk}/copy", {"starts_at": NEXT, "with": ["rooms", "meals"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{new}/cabins")["rooms"], [])
        self.assertEqual(self.ok("GET", f"/trips/{new}/meals")["meals"], [])
