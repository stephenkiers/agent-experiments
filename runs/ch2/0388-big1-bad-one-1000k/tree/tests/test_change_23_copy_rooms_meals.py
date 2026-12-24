"""Change 23: copy the rooms and the meals as well."""

from support import ClubTest

NEXT = "2027-08-01T08:00:00Z"


def food(item, per_person, unit="g", allergens=()):
    return {"item": item, "per_person": per_person, "unit": unit, "allergens": list(allergens)}


class CopyWithTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 3, "accessible": True, "price": "9.99"},
                                                       {"name": "Elm", "beds": 2}]})
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.ann, "room": "Elm"})
        self.ok("POST", f"{self.url}/cabins/together", {"member_ids": [self.ann, self.bob]})
        self.ok("POST", f"{self.url}/cabins/hold")
        self.ok("POST", f"{self.url}/bunkmates", {"with": ["bob@example.org"], "accessible": True}, who=self.ann)
        self.m1 = self.ok("POST", f"{self.url}/meals", {
            "name": "Stew", "kind": "dinner", "date": "2027-05-01", "ingredients": [food("beef", 100, allergens=["x"])],
            "variants": {"vegan": [food("beans", 80)]}})["id"]
        self.m2 = self.ok("POST", f"{self.url}/meals", {"name": "Toast", "kind": "breakfast"})["id"]
        self.ok("PATCH", f"{self.url}/meals/{self.m1}", {"cook": self.ann, "shopper": self.bob})
        self.ok("POST", f"{self.url}/meals/{self.m1}/attendance", {"eating": False}, who=self.bob)
        self.ok("POST", f"{self.url}/shopping/done")

    def copy(self, **body):
        return self.ok("POST", f"{self.url}/copy", {"starts_at": NEXT, **body})["id"]

    def meals(self, trip):
        return self.ok("GET", f"/trips/{trip}/meals")["meals"]

    def test_without_with_there_is_neither(self):
        new = self.copy()
        self.assertEqual(self.ok("GET", f"/trips/{new}/cabins")["rooms"], [])
        self.assertEqual(self.meals(new), [])

    def test_rooms_come_empty_and_not_held(self):
        new = self.copy(**{"with": ["rooms"]})
        plan = self.ok("GET", f"/trips/{new}/cabins")
        self.assertFalse(plan["held"])
        self.assertEqual([(r["name"], r["beds"], r["accessible"], r["price_pence"], r["occupants"])
                          for r in plan["rooms"]], [("Oak", 3, True, 999, []), ("Elm", 2, False, None, [])])
        self.assertEqual(plan["unplaced"], [])
        hut = self.office.record.trips[new].hut
        self.assertEqual((hut.pins, hut.groups, hut.requests, hut.needs, hut.assigned, hut.held),
                         ({}, [], {}, [], {}, False))
        self.assertEqual(self.meals(new), [])
        self.assertEqual(self.ok("POST", f"/trips/{new}/signup", {}, who=self.ann)["status"], "going")
        self.assertEqual(self.ok("GET", f"/trips/{new}/cabins", who=self.ann)["room"], "Oak")

    def test_meals_come_with_new_ids_and_none_of_the_people(self):
        new = self.copy(**{"with": ["meals"]})
        meals = self.meals(new)
        self.assertEqual([(m["id"], m["name"], m["kind"], m["date"], m["cook"], m["shopper"]) for m in meals],
                         [(1, "Stew", "dinner", None, None, None), (2, "Toast", "breakfast", None, None, None)])
        self.assertEqual(meals[0]["ingredients"][0]["allergens"], ["x"])
        self.assertEqual(list(meals[0]["variants"]), ["vegan"])
        self.assertEqual(self.ok("GET", f"/trips/{new}/cabins")["rooms"], [])
        self.assertEqual(self.office.record.meal_plans[new].meals[0].skipped, [])
        self.assertIsNone(self.office.record.meal_plans[new].shopped)
        self.assertFalse(self.ok("GET", f"/trips/{new}/shopping")["shopped"])

    def test_new_meal_ids_are_new_in_the_new_trip(self):
        self.ok("DELETE", f"{self.url}/meals/{self.m1}")      # the original now has ids {2} and next id 3
        new = self.copy(**{"with": ["meals"]})
        self.assertEqual([m["id"] for m in self.meals(new)], [1])
        self.assertEqual(self.ok("POST", f"/trips/{new}/meals", {"name": "More", "kind": "lunch"})["id"], 2)

    def test_both_and_the_original_is_unchanged(self):
        before = (self.ok("GET", f"{self.url}/cabins"), self.meals(self.walk), self.ok("GET", f"{self.url}/shopping"))
        new = self.copy(**{"with": ["rooms", "meals", "rooms"]})
        self.assertEqual(len(self.ok("GET", f"/trips/{new}/cabins")["rooms"]), 2)
        self.assertEqual(len(self.meals(new)), 2)
        self.assertEqual((self.ok("GET", f"{self.url}/cabins"), self.meals(self.walk),
                          self.ok("GET", f"{self.url}/shopping")), before)
        self.ok("PATCH", f"/trips/{new}/meals/1", {"name": "Changed"})
        self.assertEqual(self.meals(self.walk)[0]["name"], "Stew")
        self.ok("PUT", f"/trips/{new}/rooms", {"rooms": [{"name": "Only", "beds": 1}]})
        self.assertEqual(len(self.ok("GET", f"{self.url}/cabins")["rooms"]), 2)

    def test_empty_list_copies_neither(self):
        new = self.copy(**{"with": []})
        self.assertEqual((self.ok("GET", f"/trips/{new}/cabins")["rooms"], self.meals(new)), ([], []))

    def test_bad_values_are_refused_and_no_trip_is_made(self):
        for bad in ["rooms", ["huts"], ["rooms", "food"], [1], None, {"rooms": True}, [["rooms"]]]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", f"{self.url}/copy", {"starts_at": NEXT, "with": bad})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)

    def test_a_trip_with_no_rooms_or_meals_copies_cleanly(self):
        bare = self.trip()
        new = self.ok("POST", f"/trips/{bare}/copy", {"starts_at": NEXT, "with": ["rooms", "meals"]})["id"]
        self.assertEqual((self.ok("GET", f"/trips/{new}/cabins")["rooms"], self.meals(new)), ([], []))
