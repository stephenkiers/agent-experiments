from support import ClubTest


class RoomPrices(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [
            {"name": "Dorm", "beds": 3, "price": "12.50"},
            {"name": "Twin", "beds": 2, "price": "£20"},
            {"name": "Loft", "beds": 4}]})

    def rooms(self, who=1):
        return self.ok("GET", f"{self.url}/cabins", who=who)

    def where(self):
        return {o["member_id"]: r["name"] for r in self.rooms()["rooms"] for o in r["occupants"]}

    def test_views(self):
        prices = {r["name"]: r["price_pence"] for r in self.rooms()["rooms"]}
        self.assertEqual(prices, {"Dorm": 1250, "Twin": 2000, "Loft": None})
        where = self.where()
        for m in (self.ann, self.bob):
            expect = {"Dorm": 1250, "Twin": 2000, "Loft": None}[where[m]]
            self.assertEqual(self.rooms(m)["bed_price_pence"], expect)

    def test_bad_price(self):
        for bad in ("abc", -1, True, [1], "1.234"):
            self.refused(400, "PUT", f"{self.url}/rooms", {"rooms": [{"name": "A", "beds": 1, "price": bad}]})
        self.assertEqual(len(self.rooms()["rooms"]), 3)

    def pin(self):
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.ann, "room": "Twin"})
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.bob, "room": "Dorm"})

    def costs(self):
        return {c["id"]: c for c in self.ok("GET", f"{self.url}/costs")["costs"]}

    def test_charge_and_replace(self):
        self.pin()
        r = self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.cat})
        costs = self.costs()
        self.assertEqual(sorted(costs), sorted(r["cost_ids"]))
        got = sorted((c["description"], c["amount_pence"], c["paid_by"], c["split"][0]["member_id"], c["split"][0]["percent"])
                     for c in costs.values())
        self.assertEqual(got, [("Bed in Dorm", 1250, self.cat, self.bob, 100),
                               ("Bed in Twin", 4000, self.cat, self.ann, 100)])
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.bob, "room": "Loft"})
        r2 = self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.cat})
        self.assertEqual([c["description"] for c in self.costs().values()], ["Bed in Twin"])
        self.assertEqual(len(r2["cost_ids"]), 1)
        self.assertEqual(self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.cat})["cost_ids"].__len__(), 1)
        self.assertEqual(len(self.costs()), 1)

    def test_charge_leaves_other_costs_alone(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": "5"})
        self.pin()
        self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.ann})
        self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.ann})
        self.assertEqual(sorted(c["description"] for c in self.costs().values()), ["Bed in Dorm", "Bed in Twin", "Taxi"])
        shares = {s["member_id"]: s["owes_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}
        self.assertEqual(shares[self.ann], 4000 + 334)  # taxi: 500p over three heads, two of them hers

    def test_refusals(self):
        self.refused(403, "POST", f"{self.url}/cabins/charge", {"paid_by": self.ann}, who=self.ann)
        self.refused(400, "POST", f"{self.url}/cabins/charge", {})
        self.refused(400, "POST", f"{self.url}/cabins/charge", {"paid_by": 999})
        self.refused(400, "POST", f"{self.url}/cabins/charge", {"paid_by": "x"})
        self.pin()
        self.at("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle", {})
        self.refused(409, "POST", f"{self.url}/cabins/charge", {"paid_by": self.ann})

    def test_export_and_old_rooms(self):
        data = self.ok("GET", "/export")["trips"][0]["hut"]["rooms"]
        self.assertEqual([r["price_pence"] for r in data], [1250, 2000, None])
        from club.cabin_records import Room
        self.assertIsNone(Room.from_dict({"name": "A", "beds": 1}).price_pence)
