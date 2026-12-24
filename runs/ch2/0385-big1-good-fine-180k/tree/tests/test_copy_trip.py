"""Copying a trip."""

from support import NOW, START, ClubTest

LATER = "2027-06-05T08:00:00Z"


class CopyTripTest(ClubTest):
    def test_copy_carries_details_but_nobody_booked(self):
        ann = self.member("Ann Lee", organiser=True)
        bob = self.member("Bob Ray")
        walk = self.ok("POST", "/trips", {"title": "Ridge", "starts_at": START, "places": 4,
                                          "meeting_point": "Car park"})["id"]
        self.ok("PATCH", f"/trips/{walk}", {"contacts": [1, ann]})
        self.join(walk, bob)
        made = self.ok("POST", f"/trips/{walk}/copy", {"starts_at": LATER})
        self.assertNotEqual(made["id"], walk)
        new = self.ok("GET", f"/trips/{made['id']}")
        old = self.ok("GET", f"/trips/{walk}")
        self.assertEqual(new["title"], "Ridge")
        self.assertEqual(new["places"], 4)
        self.assertEqual(new["meeting_point"], "Car park")
        self.assertEqual(new["contacts"], old["contacts"])
        self.assertEqual(new["starts_at"], LATER)
        self.assertEqual(self.standing(made["id"], bob)["status"], "none")
        self.assertEqual(old["starts_at"], START)
        self.assertEqual(self.standing(walk, bob)["status"], "going")

    def test_status_201(self):
        walk = self.trip()
        status, _ = self.call("POST", f"/trips/{walk}/copy", {"starts_at": LATER}, 1)
        self.assertEqual(status, 201)

    def test_cancelled_trip_copies_as_not_cancelled(self):
        walk = self.trip()
        self.ok("POST", f"/trips/{walk}/cancel")
        new = self.ok("POST", f"/trips/{walk}/copy", {"starts_at": LATER})["id"]
        self.assertFalse(self.ok("GET", f"/trips/{new}")["cancelled"])
        self.assertTrue(self.ok("GET", f"/trips/{walk}")["cancelled"])

    def test_members_refused(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.refused(403, "POST", f"/trips/{walk}/copy", {"starts_at": LATER}, who=ann)
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)

    def test_bad_start_times(self):
        walk = self.trip()
        for body in ({}, {"starts_at": ""}, {"starts_at": NOW}, {"starts_at": "2027-03-01T08:00:00Z"},
                     {"starts_at": "soon"}, {"starts_at": 5}):
            with self.subTest(body=body):
                self.refused(400, "POST", f"/trips/{walk}/copy", body)
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)

    def test_unknown_trip(self):
        self.refused(404, "POST", "/trips/99/copy", {"starts_at": LATER})


class CopyWithTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [
            {"name": "Oak", "beds": 2, "accessible": True, "price": 1500},
            {"name": "Elm", "beds": 3}]})
        self.bob = self.member("Bob Ray")
        self.join(self.walk, self.bob)
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.bob, "room": "Elm"})
        self.ok("POST", f"/trips/{self.walk}/cabins/together", {"member_ids": [self.ann, self.bob]})
        self.ok("POST", f"/trips/{self.walk}/cabins/hold")
        food = {"item": "Beef", "per_person": 100, "unit": "g", "allergens": ["soy"]}
        self.meal = self.ok("POST", f"/trips/{self.walk}/meals", {
            "name": "Stew", "kind": "dinner", "ingredients": [food],
            "variants": {"vegan": [{"item": "Beans", "per_person": 90, "unit": "g"}]}})["id"]
        self.ok("PATCH", f"/trips/{self.walk}/meals/{self.meal}", {"cook": self.ann})
        self.ok("POST", f"/trips/{self.walk}/meals/{self.meal}/attendance", {"eating": False}, who=self.ann)

    def copy(self, **body):
        return self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": LATER, **body})["id"]

    def rooms(self, trip):
        return self.ok("GET", f"/trips/{trip}/cabins")

    def meals(self, trip):
        return self.ok("GET", f"/trips/{trip}/meals")["meals"]

    def test_default_copies_neither(self):
        new = self.copy()
        self.assertEqual(self.rooms(new)["rooms"], [])
        self.assertEqual(self.meals(new), [])

    def test_rooms_copied_empty_and_not_held(self):
        before = self.rooms(self.walk)
        new = self.copy(**{"with": ["rooms"]})
        got = self.rooms(new)
        self.assertEqual([(r["name"], r["beds"], r["accessible"], r["price_pence"]) for r in got["rooms"]],
                         [("Oak", 2, True, 150000), ("Elm", 3, False, None)])
        self.assertTrue(all(r["occupants"] == [] for r in got["rooms"]))
        self.assertFalse(got["held"])
        self.assertEqual(got["unplaced"], [])
        self.join(new, self.ann)
        self.join(new, self.bob)
        again = self.rooms(new)
        self.assertEqual([[o["member_id"] for o in r["occupants"]] for r in again["rooms"]], [[self.ann, self.bob], []])
        self.assertFalse(any(o["pinned"] for r in again["rooms"] for o in r["occupants"]))
        self.assertEqual(self.meals(new), [])
        self.assertEqual(self.rooms(self.walk), before)

    def test_meals_copied_clean(self):
        before = self.meals(self.walk)
        new = self.copy(**{"with": ["meals"]})
        got = self.meals(new)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["name"], "Stew")
        self.assertEqual(got[0]["kind"], "dinner")
        self.assertEqual(got[0]["ingredients"][0]["item"], "Beef")
        self.assertIn("vegan", got[0]["variants"])
        self.assertIsNone(got[0]["cook"])
        self.assertIsNone(got[0]["shopper"])
        self.assertIsNone(got[0]["date"])
        self.assertEqual(self.rooms(new)["rooms"], [])
        self.assertEqual(self.meals(self.walk), before)
        # the new trip's meals can be changed without touching the old ones
        self.ok("PATCH", f"/trips/{new}/meals/{got[0]['id']}", {"name": "Soup"})
        self.assertEqual(self.meals(self.walk), before)

    def test_both(self):
        new = self.copy(**{"with": ["rooms", "meals"]})
        self.assertEqual(len(self.rooms(new)["rooms"]), 2)
        self.assertEqual(len(self.meals(new)), 1)

    def test_bad_with_refused(self):
        for value in (["beds"], ["rooms", "x"], "rooms", 5, {"rooms": True}, [["rooms"]]):
            with self.subTest(value=value):
                status, body = self.call("POST", f"/trips/{self.walk}/copy",
                                         {"starts_at": LATER, "with": value}, 1)
                self.assertEqual(status, 400)
                self.assertTrue(body["message"])
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)
