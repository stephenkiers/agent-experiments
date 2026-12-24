"""Change 22: rooms with a price."""

import json

from support import ClubTest


class RoomPriceTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"

    def rooms(self, *rooms):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": list(rooms)})

    def fill(self):
        self.rooms({"name": "Dorm", "beds": 3, "price": "12.50"}, {"name": "Twin", "beds": 2, "price": 30},
                   {"name": "Loft", "beds": 4})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")      # two beds, one room: Dorm (3 beds: Ann 1 + Bob 2)
        self.join(self.walk, self.cat)                    # Twin
        self.join(self.walk, self.dan)                    # Twin

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def test_prices_are_shown_to_organisers_and_members(self):
        self.fill()
        rooms = {r["name"]: r["price_pence"] for r in self.ok("GET", f"{self.url}/cabins")["rooms"]}
        self.assertEqual(rooms, {"Dorm": 1250, "Twin": 3000, "Loft": None})
        self.assertEqual(self.ok("GET", f"{self.url}/cabins", who=self.ann)["bed_price_pence"], 1250)
        self.assertEqual(self.ok("GET", f"{self.url}/cabins", who=self.cat)["bed_price_pence"], 3000)
        outsider = self.member("Eve Fox")
        self.assertIsNone(self.ok("GET", f"{self.url}/cabins", who=outsider)["bed_price_pence"])

    def test_bad_prices_are_refused(self):
        for bad in ["abc", "1.234", -5, "0", True, [1], {"a": 1}]:
            with self.subTest(bad=bad):
                self.refused(400, "PUT", f"{self.url}/rooms", {"rooms": [{"name": "A", "beds": 1, "price": bad}]})
        self.assertEqual(self.ok("GET", f"{self.url}/cabins")["rooms"], [])
        self.rooms({"name": "A", "beds": 1, "price": None}, {"name": "B", "beds": 1})
        self.assertEqual([r["price_pence"] for r in self.ok("GET", f"{self.url}/cabins")["rooms"]], [None, None])

    def test_charging_makes_a_cost_for_each_person_with_a_priced_room(self):
        self.fill()
        eve = self.member("Eve Fox")
        reply = self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": eve})
        costs = {c["id"]: c for c in self.costs()}
        self.assertEqual(sorted(costs), sorted(reply["cost_ids"]))
        self.assertEqual(len(costs), 4)
        by_description = {}
        for cost in costs.values():
            by_description.setdefault(cost["description"], []).append(cost)
        self.assertEqual(sorted(by_description), ["Bed in Dorm", "Bed in Twin"])
        self.assertEqual(sorted((c["amount_pence"], c["split"][0]["member_id"]) for c in by_description["Bed in Dorm"]),
                         sorted([(1250, self.ann), (2500, self.bob)]))      # a booking with a guest takes two beds
        self.assertEqual(sorted(c["amount_pence"] for c in by_description["Bed in Twin"]), [3000, 3000])
        self.assertEqual({c["paid_by"] for c in costs.values()}, {eve})
        self.assertTrue(all(c["split"] == [{"member_id": c["split"][0]["member_id"], "percent": 100}]
                            for c in costs.values()))

    def test_each_person_owes_only_their_own_bed(self):
        self.fill()
        eve = self.member("Eve Fox")
        self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": eve})
        shares = {s["member_id"]: s["owes_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}
        self.assertEqual(shares, {self.ann: 1250, self.bob: 2500, self.cat: 3000, self.dan: 3000, eve: 0})

    def test_charging_again_replaces_the_last_charge(self):
        self.fill()
        first = self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.ann})["cost_ids"]
        self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "5"})
        self.rooms({"name": "Dorm", "beds": 3, "price": "10"}, {"name": "Twin", "beds": 2}, {"name": "Loft", "beds": 4})
        second = self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.bob})["cost_ids"]
        self.assertFalse(set(first) & set(second))
        costs = self.costs()
        self.assertEqual(sorted(c["description"] for c in costs), ["Bed in Dorm", "Bed in Dorm", "Fuel"])
        self.assertEqual(sorted(c["amount_pence"] for c in costs if c["description"].startswith("Bed")), [1000, 2000])
        self.assertEqual({c["paid_by"] for c in costs if c["description"].startswith("Bed")}, {self.bob})
        self.ok("DELETE", f"{self.url}/costs/{second[0]}")                      # a deleted one is not a problem
        self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.bob})
        self.assertEqual(len([c for c in self.costs() if c["description"].startswith("Bed")]), 2)

    def test_nobody_in_a_priced_room_means_nothing_is_made(self):
        self.rooms({"name": "Dorm", "beds": 3})
        self.join(self.walk, self.ann)
        self.assertEqual(self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.ann}), {"cost_ids": []})

    def test_refusals(self):
        self.fill()
        self.refused(403, "POST", f"{self.url}/cabins/charge", {"paid_by": self.ann}, who=self.ann)
        for body in [{}, {"paid_by": 99}, {"paid_by": "x"}, {"paid_by": True}, {"paid_by": None}]:
            with self.subTest(body=body):
                self.refused(400, "POST", f"{self.url}/cabins/charge", body)
        self.ok("DELETE", f"/members/{self.dan}")
        self.refused(400, "POST", f"{self.url}/cabins/charge", {"paid_by": self.dan})
        self.refused(404, "POST", "/trips/99/cabins/charge", {"paid_by": self.ann})
        self.assertEqual(self.costs(), [])
        self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.ann})
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle")
        self.refused(409, "POST", f"{self.url}/cabins/charge", {"paid_by": self.ann})
        self.assertEqual(len(self.costs()), 3)

    def test_export_carries_prices_and_old_exports_load(self):
        self.fill()
        data = self.ok("GET", "/export")
        self.assertEqual([r["price_pence"] for r in data["trips"][0]["hut"]["rooms"]], [1250, 3000, None])
        for room in data["trips"][0]["hut"]["rooms"]:
            del room["price_pence"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual([r["price_pence"] for r in self.ok("GET", f"{self.url}/cabins")["rooms"]], [None] * 3)
