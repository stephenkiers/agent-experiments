"""Rooms with a price: setting it, seeing it, charging beds, export and import."""

import json
import unittest

from support import AFTER, ClubTest


class RoomPriceTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=6)
        self.rooms = f"/trips/{self.walk}/rooms"
        self.charge = f"/trips/{self.walk}/cabins/charge"
        self.ok("PUT", self.rooms, {"rooms": [
            {"name": "Dorm", "beds": 4, "price": "12.50"}, {"name": "Twin", "beds": 2, "price": 20},
            {"name": "Free", "beds": 2}]})

    def place(self, member, room):
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": member, "room": room})

    def costs(self):
        return self.ok("GET", f"/trips/{self.walk}/costs")["costs"]

    def test_price_is_shown_to_organisers_and_members(self):
        self.join(self.walk, self.ann)
        self.place(self.ann, "Dorm")
        rooms = self.ok("GET", f"/trips/{self.walk}/cabins")["rooms"]
        self.assertEqual([r["price_pence"] for r in rooms], [1250, 2000, None])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.ann)["bed_price_pence"], 1250)
        self.join(self.walk, self.bob)
        self.place(self.bob, "Free")
        self.assertIsNone(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.bob)["bed_price_pence"])

    def test_bad_prices_are_refused(self):
        for bad in ("abc", 0, "1.234", True, [], -3):
            msg = self.refused(400, "PUT", self.rooms, {"rooms": [{"name": "A", "beds": 1, "price": bad}]})
            self.assertTrue(msg)
        self.ok("PUT", self.rooms, {"rooms": [{"name": "A", "beds": 1, "price": None}]})

    def test_charge_makes_one_cost_per_person_and_replaces_the_last(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.place(self.ann, "Twin")
        self.place(self.bob, "Dorm")
        self.place(self.cat, "Free")
        reply = self.ok("POST", self.charge, {"paid_by": self.cat})
        self.assertEqual(len(reply["cost_ids"]), 2)
        costs = {c["description"]: c for c in self.costs()}
        self.assertEqual(costs["Bed in Twin"]["amount_pence"], 4000)
        self.assertEqual(costs["Bed in Dorm"]["amount_pence"], 1250)
        self.assertEqual(costs["Bed in Twin"]["paid_by"], self.cat)
        self.assertEqual(costs["Bed in Twin"]["split"], [{"member_id": self.ann, "percent": 100}])
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": 10})
        self.ok("PUT", self.rooms, {"rooms": [{"name": "Dorm", "beds": 4, "price": 5},
                                              {"name": "Twin", "beds": 2}, {"name": "Free", "beds": 2}]})
        again = self.ok("POST", self.charge, {"paid_by": self.bob})
        self.assertEqual(len(again["cost_ids"]), 1)
        after = self.costs()
        self.assertEqual(sorted(c["description"] for c in after), ["Bed in Dorm", "Fuel"])
        self.assertEqual([c["amount_pence"] for c in after if c["description"] == "Bed in Dorm"], [500])

    def test_refusals(self):
        self.refused(403, "POST", self.charge, {"paid_by": self.ann}, who=self.ann)
        self.refused(400, "POST", self.charge, {})
        self.refused(400, "POST", self.charge, {"paid_by": 999})
        self.refused(404, "POST", "/trips/99/cabins/charge", {"paid_by": self.ann})
        self.join(self.walk, self.ann)
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": 10})
        self.set_time(AFTER)
        self.ok("POST", f"/trips/{self.walk}/settle")
        self.refused(409, "POST", self.charge, {"paid_by": self.ann})

    def test_export_carries_price_and_old_exports_load(self):
        self.join(self.walk, self.ann)
        self.place(self.ann, "Dorm")
        self.ok("POST", self.charge, {"paid_by": self.ann})
        before = self.ok("GET", "/export")
        before.pop("exported_at")
        hut = next(t for t in before["trips"] if t["id"] == self.walk)["hut"]
        self.assertEqual([r["price"] for r in hut["rooms"]], [1250, 2000, None])
        text = json.dumps(before)

        def load(data):
            source = self.data / "export.json"
            source.write_text(json.dumps(data))
            fresh = self.data / f"fresh{len(list(self.data.iterdir()))}"
            fresh.mkdir()
            self.data = fresh
            self.set_time("2027-04-01T12:00:00Z")
            self.open(IMPORT_FILE=str(source))

        load(before)
        after = self.ok("GET", "/export")
        after.pop("exported_at")
        self.assertEqual(after, before)
        stripped = json.loads(text)
        for trip in stripped["trips"]:
            for room in (trip.get("hut") or {}).get("rooms", []):
                del room["price"]
        for ledger in stripped.get("ledgers", {}).values():
            ledger.pop("bed_costs", None)
        load(stripped)
        rooms = self.ok("GET", f"/trips/{self.walk}/cabins")["rooms"]
        self.assertEqual([r["price_pence"] for r in rooms], [1250, 2000, None])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.ann)["bed_price_pence"], 1250)
        self.join(self.walk, self.bob)
        self.place(self.bob, "Free")
        self.assertIsNone(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.bob)["bed_price_pence"])

    def test_bad_prices_are_refused(self):
        for bad in ("abc", 0, "1.234", True, [], -3):
            msg = self.refused(400, "PUT", self.rooms, {"rooms": [{"name": "A", "beds": 1, "price": bad}]})
            self.assertTrue(msg)
        self.ok("PUT", self.rooms, {"rooms": [{"name": "A", "beds": 1, "price": None}]})

    def test_charge_makes_one_cost_per_person_and_replaces_the_last(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.place(self.ann, "Twin")
        self.place(self.bob, "Dorm")
        self.place(self.cat, "Free")
        reply = self.ok("POST", self.charge, {"paid_by": self.cat})
        self.assertEqual(len(reply["cost_ids"]), 2)
        costs = {c["description"]: c for c in self.costs()}
        self.assertEqual(costs["Bed in Twin"]["amount_pence"], 4000)
        self.assertEqual(costs["Bed in Dorm"]["amount_pence"], 1250)
        self.assertEqual(costs["Bed in Twin"]["paid_by"], self.cat)
        self.assertEqual(costs["Bed in Twin"]["split"], [{"member_id": self.ann, "percent": 100}])
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": 10})
        self.ok("PUT", self.rooms, {"rooms": [{"name": "Dorm", "beds": 4, "price": 5},
                                              {"name": "Twin", "beds": 2}, {"name": "Free", "beds": 2}]})
        again = self.ok("POST", self.charge, {"paid_by": self.bob})
        self.assertEqual(len(again["cost_ids"]), 1)
        after = self.costs()
        self.assertEqual(sorted(c["description"] for c in after), ["Bed in Dorm", "Fuel"])
        self.assertEqual([c["amount_pence"] for c in after if c["description"] == "Bed in Dorm"], [500])

    def test_refusals(self):
        self.refused(403, "POST", self.charge, {"paid_by": self.ann}, who=self.ann)
        self.refused(400, "POST", self.charge, {})
        self.refused(400, "POST", self.charge, {"paid_by": 999})
        self.refused(404, "POST", "/trips/99/cabins/charge", {"paid_by": self.ann})
        self.join(self.walk, self.ann)
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": 10})
        self.set_time(AFTER)
        self.ok("POST", f"/trips/{self.walk}/settle")
        self.refused(409, "POST", self.charge, {"paid_by": self.ann})

    def test_export_carries_price_and_old_exports_load(self):
        self.join(self.walk, self.ann)
        self.place(self.ann, "Dorm")
        self.ok("POST", self.charge, {"paid_by": self.ann})
        before = self.ok("GET", "/export")
        before.pop("exported_at")
        hut = next(t for t in before["trips"] if t["id"] == self.walk)["hut"]
        self.assertEqual([r["price"] for r in hut["rooms"]], [1250, 2000, None])
        text = json.dumps(before)

        def load(data):
            source = self.data / "export.json"
            source.write_text(json.dumps(data))
            fresh = self.data / f"fresh{len(list(self.data.iterdir()))}"
            fresh.mkdir()
            self.data = fresh
            self.set_time("2027-04-01T12:00:00Z")
            self.open(IMPORT_FILE=str(source))

        load(before)
        after = self.ok("GET", "/export")
        after.pop("exported_at")
        self.assertEqual(after, before)
        stripped = json.loads(text.replace('"price": 1250', '"x": 1'))
        for trip in (stripped["trips"].values() if isinstance(stripped["trips"], dict) else stripped["trips"]):
            for room in (trip.get("hut") or {}).get("rooms", []):
                room.pop("price", None)
        for ledger in stripped.get("ledgers", {}).values():
            ledger.pop("bed_costs", None)
        self.data = self.data.parent
        load(stripped)
        rooms = self.ok("GET", f"/trips/{self.walk}/cabins")["rooms"]
        self.assertEqual([r["price_pence"] for r in rooms], [None, None, None])


if __name__ == "__main__":
    unittest.main()
