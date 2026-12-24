"""Copying a trip with its rooms and meals."""

from support import ClubTest

NEXT = "2027-06-05T08:00:00Z"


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
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [
            {"name": "Oak", "beds": 2, "accessible": True, "price": "9.50"}, {"name": "Elm", "beds": 4}]})
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.ann, "room": "Oak"})
        self.ok("POST", f"{self.url}/cabins/together", {"member_ids": [self.ann, self.bob]})
        self.ok("POST", f"{self.url}/cabins/hold")
        self.meal = self.ok("POST", f"{self.url}/meals", {
            "name": "Stew", "kind": "dinner", "date": "2027-05-01", "cook": self.ann, "shopper": self.bob,
            "ingredients": [food("Beef", 100, allergens=["gluten"])],
            "variants": {"vegan": [food("Beans", 80)]}})["id"]
        self.ok("POST", f"{self.url}/meals/{self.meal}/attendance", {"eating": False}, who=self.bob)
        self.ok("POST", f"{self.url}/shopping/done", {})

    def copy(self, **body):
        return self.ok("POST", f"{self.url}/copy", {"starts_at": NEXT, **body})["id"]

    def test_default_copies_neither(self):
        new = self.copy()
        self.assertEqual(self.ok("GET", f"/trips/{new}/meals")["meals"], [])
        self.assertEqual(self.ok("GET", f"/trips/{new}/cabins")["rooms"], [])

    def test_rooms_only(self):
        new = self.copy(**{"with": ["rooms"]})
        view = self.ok("GET", f"/trips/{new}/cabins")
        self.assertEqual([(r["name"], r["beds"], r["accessible"], r["price_pence"], r["occupants"])
                          for r in view["rooms"]], [("Oak", 2, True, 950, []), ("Elm", 4, False, None, [])])
        self.assertFalse(view["held"])
        self.assertEqual(self.ok("GET", f"/trips/{new}/meals")["meals"], [])

    def test_rooms_start_clean_even_when_people_join(self):
        new = self.copy(**{"with": ["rooms"]})
        self.join(new, self.ann)
        self.join(new, self.bob)
        view = self.ok("GET", f"/trips/{new}/cabins")
        placed = {r["name"]: [o["member_id"] for o in r["occupants"]] for r in view["rooms"]}
        self.assertEqual(sorted(sum(placed.values(), [])), sorted([self.ann, self.bob]))

    def test_meals_only(self):
        new = self.copy(**{"with": ["meals"]})
        meals = self.ok("GET", f"/trips/{new}/meals")["meals"]
        self.assertEqual(len(meals), 1)
        meal = meals[0]
        self.assertNotEqual(meal["id"], self.meal)
        self.assertEqual((meal["name"], meal["kind"], meal["date"], meal["cook"], meal["shopper"]),
                         ("Stew", "dinner", None, None, None))
        self.assertEqual(meal["ingredients"][0]["allergens"], ["gluten"])
        self.assertEqual(list(meal["variants"]), ["vegan"])
        self.assertEqual(self.ok("GET", f"/trips/{new}/cabins")["rooms"], [])
        self.join(new, self.bob)
        self.assertTrue(self.ok("GET", f"/trips/{new}/meals", who=self.bob)["meals"][0]["eating"])
        self.assertFalse(self.ok("GET", f"/trips/{new}/shopping")["shopped"])

    def test_both_and_original_unchanged(self):
        before_meals = self.ok("GET", f"{self.url}/meals")
        before_rooms = self.ok("GET", f"{self.url}/cabins")
        new = self.copy(**{"with": ["rooms", "meals"]})
        self.assertEqual(len(self.ok("GET", f"/trips/{new}/meals")["meals"]), 1)
        self.assertEqual(len(self.ok("GET", f"/trips/{new}/cabins")["rooms"]), 2)
        self.assertEqual(self.ok("GET", f"{self.url}/meals"), before_meals)
        self.assertEqual(self.ok("GET", f"{self.url}/cabins"), before_rooms)
        # changing the copy leaves the original alone
        self.ok("PUT", f"/trips/{new}/rooms", {"rooms": [{"name": "Only", "beds": 1}]})
        self.assertEqual(self.ok("GET", f"{self.url}/cabins"), before_rooms)

    def test_bad_with_is_refused_and_creates_nothing(self):
        for bad in ["rooms", ["rooms", "beds"], [1], {"rooms": True}, None, [["rooms"]]]:
            with self.subTest(bad=bad):
                status, reply = self.call("POST", f"{self.url}/copy", {"starts_at": NEXT, "with": bad})[:2]
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
        self.refused(404, "GET", f"/trips/{self.walk + 1}")

    def test_empty_with_copies_nothing(self):
        new = self.copy(**{"with": []})
        self.assertEqual(self.ok("GET", f"/trips/{new}/meals")["meals"], [])
