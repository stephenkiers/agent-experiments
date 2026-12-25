from support import ClubTest


def food(item, per_person, allergens=()):
    return {"item": item, "per_person": per_person, "unit": "g", "allergens": list(allergens)}


class CopyMore(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [
            {"name": "Oak", "beds": 2, "accessible": True, "price": "10"}, {"name": "Elm", "beds": 2}]})
        self.ok("POST", f"{self.url}/cabins/together", {"member_ids": [self.ann, self.bob]})
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.ann, "room": "Oak"})
        self.ok("POST", f"{self.url}/cabins/hold", {})
        self.m1 = self.ok("POST", f"{self.url}/meals", {
            "name": "Stew", "kind": "dinner", "date": "2027-05-01", "cook": self.ann, "shopper": self.bob,
            "ingredients": [food("Beef", 100, ["egg"])], "variants": {"vegan": [food("Beans", 80)]}})["id"]
        self.m2 = self.ok("POST", f"{self.url}/meals", {"name": "Porridge", "kind": "breakfast"})["id"]
        self.ok("POST", f"{self.url}/meals/{self.m1}/attendance", {"eating": False}, who=self.bob)
        self.ok("POST", f"{self.url}/shopping/done", {})

    def copy(self, **body):
        return self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-06-01T08:00:00Z", **body})["id"]

    def test_default_copies_neither(self):
        c = self.copy()
        self.assertEqual(self.ok("GET", f"/trips/{c}/meals")["meals"], [])
        self.assertEqual(self.ok("GET", f"/trips/{c}/cabins")["rooms"], [])

    def test_rooms(self):
        c = self.copy(**{"with": ["rooms"]})
        view = self.ok("GET", f"/trips/{c}/cabins")
        self.assertFalse(view["held"])
        self.assertEqual([(r["name"], r["beds"], r["accessible"], r["price_pence"], r["occupants"])
                          for r in view["rooms"]], [("Oak", 2, True, 1000, []), ("Elm", 2, False, None, [])])
        self.assertEqual(self.ok("GET", f"/trips/{c}/meals")["meals"], [])
        hut = next(t for t in self.ok("GET", "/export")["trips"] if t["id"] == c)["hut"]
        self.assertEqual((hut["pins"], hut["groups"], hut["held"], hut["assigned"]), ({}, [], False, {}))

    def test_meals(self):
        c = self.copy(**{"with": ["meals"]})
        meals = self.ok("GET", f"/trips/{c}/meals")["meals"]
        self.assertEqual([(m["id"], m["name"], m["kind"], m["date"], m["cook"], m["shopper"]) for m in meals],
                         [(1, "Stew", "dinner", None, None, None), (2, "Porridge", "breakfast", None, None, None)])
        self.assertEqual(meals[0]["ingredients"][0]["allergens"], ["egg"])
        self.assertEqual(meals[0]["variants"]["vegan"][0]["item"], "Beans")
        self.assertEqual(self.ok("GET", f"/trips/{c}/cabins")["rooms"], [])
        plan = self.ok("GET", "/export")["meal_plans"][str(c)]
        self.assertEqual((plan["shopped"], [m["skipped"] for m in plan["meals"]], plan["next_id"]), (None, [[], []], 3))
        self.ok("POST", f"/trips/{c}/meals", {"name": "More", "kind": "lunch"})

    def test_original_unchanged_and_both(self):
        before = self.ok("GET", "/export")
        c = self.copy(**{"with": ["rooms", "meals"]})
        after = self.ok("GET", "/export")
        for key in ("meal_plans",):
            self.assertEqual({k: v for k, v in after[key].items() if k != str(c)}, before[key])
        orig = next(t for t in after["trips"] if t["id"] == self.walk)
        self.assertEqual(orig, next(t for t in before["trips"] if t["id"] == self.walk))
        self.assertEqual(len(self.ok("GET", f"/trips/{c}/meals")["meals"]), 2)
        self.assertEqual(len(self.ok("GET", f"/trips/{c}/cabins")["rooms"]), 2)

    def test_bad_with(self):
        for bad in ("rooms", ["beds"], ["rooms", 3], {"rooms": True}, 5):
            self.refused(400, "POST", f"{self.url}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": bad})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)
        self.copy(**{"with": []})
        self.copy(**{"with": None})
