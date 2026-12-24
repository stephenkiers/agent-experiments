"""GET /trips/{id}/pack: room, meals and money for someone going, on one page."""

from support import ClubTest


class TripPackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.join(self.walk, self.dan)  # waiting

    def pack(self, who):
        return self.ok("GET", f"{self.url}/pack", who=who)

    def test_refusals(self):
        self.refused(403, "GET", f"{self.url}/pack", who=self.dan)
        self.refused(403, "GET", f"{self.url}/pack")  # an organiser who is not going
        self.refused(404, "GET", "/trips/99/pack", who=self.ann)
        self.refused(401, "GET", f"{self.url}/pack", who=None)

    def test_plain_trip_has_empty_figures(self):
        pack = self.pack(self.ann)
        self.assertEqual(pack["title"], "Peak walk")
        self.assertEqual(pack["starts_at"], self.ok("GET", self.url)["starts_at"])
        self.assertEqual(pack["meeting_point"], self.ok("GET", self.url)["meeting_point"])
        self.assertEqual((pack["room"], pack["mates"], pack["meals"]), (None, [], []))
        self.assertEqual((pack["owes_pence"], pack["paid_pence"], pack["balance_pence"]), (0, 0, 0))
        self.assertEqual((pack["pays"], pack["gets"]), ([], []))

    def test_room_and_mates_match_cabins(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 2}]})
        for who in (self.ann, self.bob, self.cat):
            seen = self.ok("GET", f"{self.url}/cabins", who=who)
            pack = self.pack(who)
            self.assertEqual((pack["room"], pack["mates"]), (seen["room"], seen["mates"]))
        self.assertEqual(self.pack(self.ann)["mates"], [{"name": "Bob R."}])
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.ann, "room": "Elm"})
        self.assertEqual(self.pack(self.ann)["room"], "Elm")
        self.ok("POST", f"{self.url}/cabins/hold")
        self.assertEqual((self.pack(self.ann)["room"], self.pack(self.ann)["mates"]), (None, []))

    def test_meals_in_order_and_eating(self):
        late = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "date": "2027-05-02"})["id"]
        early = self.ok("POST", f"{self.url}/meals", {"name": "Eggs", "kind": "breakfast", "date": "2027-05-01"})["id"]
        self.ok("POST", f"{self.url}/meals/{early}/attendance", {"eating": False}, who=self.bob)
        self.ok("POST", f"{self.url}/meals/{late}/volunteer", {"role": "cook"}, who=self.ann)
        listed = self.ok("GET", f"{self.url}/meals", who=self.bob)["meals"]
        pack = self.pack(self.bob)["meals"]
        self.assertEqual([m["id"] for m in pack], [m["id"] for m in listed])
        self.assertEqual([m["id"] for m in pack], [early, late])
        self.assertEqual(set(pack[0]), {"id", "name", "kind", "date", "eating", "cook_name"})
        for got, want in zip(pack, listed):
            self.assertEqual({k: got[k] for k in got}, {k: want[k] for k in got})
        self.assertEqual([m["eating"] for m in pack], [False, True])
        self.assertEqual(pack[1]["cook_name"], "Ann L.")
        self.assertEqual(self.pack(self.cat)["meals"][0]["eating"], True)

    def cost(self, amount, who, **extra):
        return self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": amount, **extra}, who=who)["id"]

    def test_money_matches_settlement_and_follows_changes(self):
        self.cost(30, self.ann)
        for who in (self.ann, self.bob, self.cat):
            mine = self.ok("GET", f"{self.url}/settlement", who=who)["shares"][0]
            pack = self.pack(who)
            self.assertEqual([pack[k] for k in ("owes_pence", "paid_pence", "balance_pence")],
                             [mine[k] for k in ("owes_pence", "paid_pence", "balance_pence")])
        ann, bob = self.pack(self.ann), self.pack(self.bob)
        self.assertEqual(ann["paid_pence"], 3000)
        self.assertEqual(ann["balance_pence"], 2000)
        self.assertEqual(sorted(p["amount_pence"] for p in ann["gets"]), [1000, 1000])
        self.assertEqual(ann["pays"], [])
        self.assertEqual(bob["pays"], [{"to_name": "Ann L.", "amount_pence": 1000}])
        self.assertEqual(bob["gets"], [])
        self.cost(15, self.bob)
        self.assertEqual(self.pack(self.bob)["paid_pence"], 1500)
        self.assertEqual(self.pack(self.ann)["owes_pence"], 1500)

    def test_organiser_going_sees_only_own_figures(self):
        other = self.trip(places=5)
        self.join(other, 1)
        self.join(other, self.ann)
        self.ok("POST", f"/trips/{other}/costs", {"description": "Fuel", "amount": 20}, who=self.ann)
        pack = self.ok("GET", f"/trips/{other}/pack")
        self.assertEqual((pack["owes_pence"], pack["paid_pence"], pack["balance_pence"]), (1000, 0, -1000))
        self.assertEqual(pack["pays"], [{"to_name": "Ann Lee", "amount_pence": 1000}])
        self.assertEqual(pack["gets"], [])
