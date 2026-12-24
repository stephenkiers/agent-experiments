from support import ClubTest, START

LATER = "2027-06-01T08:00:00Z"


class CopyTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.ok("POST", "/trips", {"title": "Ridge", "starts_at": START, "places": 7,
                                               "meeting_point": "Car park"})["id"]
        self.join(self.walk, self.ann)

    def copy(self, body=None, **kw):
        return self.call("POST", f"/trips/{self.walk}/copy", {"starts_at": LATER} if body is None else body, **kw)

    def test_copies_details_without_bookings(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1]})
        status, reply = self.copy()
        self.assertEqual(status, 201)
        new = self.ok("GET", f"/trips/{reply['id']}")
        old = self.ok("GET", f"/trips/{self.walk}")
        self.assertNotEqual(reply["id"], self.walk)
        for key in ("title", "places", "meeting_point", "contacts"):
            self.assertEqual(new[key], old[key])
        self.assertEqual(new["starts_at"], LATER)
        self.assertEqual(self.standing(reply["id"], self.ann)["status"], "none")
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")

    def test_cancelled_trip_copies_as_not_cancelled(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        _, reply = self.copy()
        self.assertFalse(self.ok("GET", f"/trips/{reply['id']}")["cancelled"])

    def test_members_refused(self):
        self.refused(403, "POST", f"/trips/{self.walk}/copy", {"starts_at": LATER}, who=self.bob)

    def test_bad_times(self):
        for body in ({}, {"starts_at": "2027-03-01T08:00:00Z"}, {"starts_at": "2027-04-01T12:00:00Z"},
                     {"starts_at": "soon"}):
            self.assertTrue(self.refused(400, "POST", f"/trips/{self.walk}/copy", body))

    def test_unknown_trip(self):
        self.refused(404, "POST", "/trips/999/copy", {"starts_at": LATER})


class CopyRoomsAndMealsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.ok("POST", "/trips", {"title": "Ridge", "starts_at": START, "places": 7})["id"]
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [
            {"name": "Oak", "beds": 2, "accessible": True, "price": 15}, {"name": "Elm", "beds": 3}]})
        self.join(self.walk, self.ann)
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Elm"})
        self.ok("POST", f"/trips/{self.walk}/cabins/hold")
        self.meal = self.ok("POST", f"/trips/{self.walk}/meals", {
            "name": "Stew", "kind": "dinner", "date": "2027-04-01",
            "ingredients": [{"item": "beans", "per_person": 1, "unit": "each"}],
            "variants": {"vegan": [{"item": "lentils", "per_person": 1, "unit": "each"}]}})["id"]
        self.ok("PATCH", f"/trips/{self.walk}/meals/{self.meal}", {"cook": self.ann, "shopper": self.ann})
        self.ok("POST", f"/trips/{self.walk}/meals/{self.meal}/attendance", {"eating": False}, who=self.ann)

    def copy(self, with_=None):
        body = {"starts_at": LATER}
        if with_ is not None:
            body["with"] = with_
        return self.call("POST", f"/trips/{self.walk}/copy", body)

    def rooms_of(self, trip):
        return self.ok("GET", f"/trips/{trip}/cabins")

    def meals_of(self, trip):
        return self.ok("GET", f"/trips/{trip}/meals")["meals"]

    def test_default_copies_neither(self):
        _, reply = self.copy()
        self.assertEqual(self.rooms_of(reply["id"])["rooms"], [])
        self.assertEqual(self.meals_of(reply["id"]), [])

    def test_rooms_copied_empty_and_unheld(self):
        status, reply = self.copy(["rooms"])
        self.assertEqual(status, 201)
        view = self.rooms_of(reply["id"])
        self.assertEqual([(r["name"], r["beds"], r["accessible"], r["price_pence"]) for r in view["rooms"]],
                         [("Oak", 2, True, 1500), ("Elm", 3, False, None)])
        self.assertTrue(all(not r["occupants"] for r in view["rooms"]))
        self.assertFalse(view["held"])
        self.assertEqual(self.meals_of(reply["id"]), [])
        self.assertTrue(self.rooms_of(self.walk)["held"])

    def test_meals_copied_bare_with_new_ids(self):
        _, reply = self.copy(["meals"])
        new = self.meals_of(reply["id"])
        old = self.meals_of(self.walk)
        self.assertEqual(len(new), 1)
        self.assertEqual((new[0]["name"], new[0]["kind"], new[0]["ingredients"], new[0]["variants"]),
                         (old[0]["name"], old[0]["kind"], old[0]["ingredients"], old[0]["variants"]))
        self.assertIsNone(new[0]["date"])
        self.assertIsNone(new[0]["cook"])
        self.assertIsNone(new[0]["shopper"])
        mine = lambda trip: self.ok("GET", f"/trips/{trip}/meals", who=self.ann)["meals"][0]["eating"]
        self.join(reply["id"], self.ann)
        self.assertTrue(mine(reply["id"]))
        self.assertEqual(old[0]["cook"], self.ann)
        self.assertFalse(mine(self.walk))
        self.assertEqual(self.rooms_of(reply["id"])["rooms"], [])

    def test_both(self):
        _, reply = self.copy(["rooms", "meals"])
        self.assertEqual(len(self.rooms_of(reply["id"])["rooms"]), 2)
        self.assertEqual(len(self.meals_of(reply["id"])), 1)

    def test_bad_with_is_refused_and_creates_nothing(self):
        before = len(self.ok("GET", "/trips"))
        for bad in (["beds"], "rooms", ["rooms", 3], {"rooms": 1}, None):
            got, reply = self.call("POST", f"/trips/{self.walk}/copy", {"starts_at": LATER, "with": bad})
            self.assertEqual(got, 400)
            self.assertTrue(reply["message"])
        self.assertEqual(len(self.ok("GET", "/trips")), before)
