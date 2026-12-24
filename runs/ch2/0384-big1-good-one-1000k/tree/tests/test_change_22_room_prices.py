"""Change 22: rooms with a price."""

import json

from support import AFTER, ClubTest


class RoomPriceTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=6)
        self.url = f"/trips/{self.walk}"
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [
            {"name": "Dorm", "beds": 4, "price": "12.50"},
            {"name": "Twin", "beds": 2, "price": 20},
            {"name": "Barn", "beds": 2}]})

    def occupants(self):
        return {r["name"]: [o["member_id"] for o in r["occupants"]]
                for r in self.ok("GET", f"{self.url}/cabins")["rooms"]}

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def test_prices_are_shown_in_the_right_places(self):
        self.join(self.walk, self.ann)
        rooms = {r["name"]: r["price_pence"] for r in self.ok("GET", f"{self.url}/cabins")["rooms"]}
        self.assertEqual(rooms, {"Dorm": 1250, "Twin": 2000, "Barn": None})
        self.assertEqual(self.ok("GET", f"{self.url}/cabins", who=self.ann)["bed_price_pence"], 1250)
        self.assertIsNone(self.ok("GET", f"{self.url}/cabins", who=self.bob)["bed_price_pence"])

    def test_bad_prices_are_refused(self):
        for bad in ["abc", "-1", "0", 0, True, [], "1.234", {}]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "PUT", f"{self.url}/rooms",
                                             {"rooms": [{"name": "X", "beds": 1, "price": bad}]}))
        self.assertEqual(len(self.ok("GET", f"{self.url}/cabins")["rooms"]), 3)

    def test_charge_makes_one_cost_per_priced_bed_holder(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.bob, "room": "Twin"})
        self.join(self.walk, self.cat)
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.cat, "room": "Barn"})
        reply = self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": 1})
        costs = self.costs()
        self.assertEqual(reply, {"cost_ids": [c["id"] for c in costs]})
        self.assertEqual([(c["description"], c["amount_pence"], c["paid_by"], c["split"]) for c in costs],
                         [("Bed in Dorm", 2500, 1, [{"member_id": self.ann, "percent": 100}]),
                          ("Bed in Twin", 2000, 1, [{"member_id": self.bob, "percent": 100}])])
        shares = {s["member_id"]: s["owes_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}
        self.assertEqual(shares, {self.ann: 2500, self.bob: 2000, 1: 0})

    def test_charging_again_replaces_the_last_charge(self):
        self.join(self.walk, self.ann)
        first = self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": 1})["cost_ids"]
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Dorm", "beds": 4, "price": 10}]})
        self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "3"})
        second = self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.bob})["cost_ids"]
        self.assertEqual(len(second), 1)
        self.assertNotEqual(first, second)
        costs = self.costs()
        self.assertEqual([(c["description"], c["amount_pence"], c["paid_by"]) for c in costs],
                         [("Fuel", 300, 1), ("Bed in Dorm", 1000, self.bob)])
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Dorm", "beds": 4}]})
        self.assertEqual(self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": 1}), {"cost_ids": []})
        self.assertEqual([c["description"] for c in self.costs()], ["Fuel"])

    def test_refusals(self):
        self.refused(403, "POST", f"{self.url}/cabins/charge", {"paid_by": 1}, who=self.ann)
        self.refused(404, "POST", "/trips/99/cabins/charge", {"paid_by": 1})
        for body in [{}, {"paid_by": 99}, {"paid_by": "1"}, {"paid_by": True}, {"paid_by": None}]:
            with self.subTest(body=body):
                self.assertTrue(self.refused(400, "POST", f"{self.url}/cabins/charge", body))
        self.ok("DELETE", f"/members/{self.cat}")
        self.refused(400, "POST", f"{self.url}/cabins/charge", {"paid_by": self.cat})
        self.join(self.walk, self.ann)
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.assertTrue(self.refused(409, "POST", f"{self.url}/cabins/charge", {"paid_by": 1}))

    def test_export_carries_prices_and_old_exports_load(self):
        data = self.ok("GET", "/export")
        rooms = data["trips"][0]["hut"]["rooms"]
        self.assertEqual([r["price_pence"] for r in rooms], [1250, 2000, None])
        for room in rooms:
            del room["price_pence"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual([r["price_pence"] for r in self.ok("GET", f"{self.url}/cabins")["rooms"]], [None] * 3)
