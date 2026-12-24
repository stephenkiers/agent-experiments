"""Rooms with a price, and charging for beds."""

import json
import unittest

from support import ClubTest


class BedPriceTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()

    def rooms(self, *specs):
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [
            {"name": n, "beds": b, "price": p} for n, b, p in specs]})

    def charge(self, paid_by=None, who=1):
        return self.ok("POST", f"/trips/{self.walk}/cabins/charge", {"paid_by": paid_by}, who=who)

    def costs(self):
        return self.ok("GET", f"/trips/{self.walk}/costs")["costs"]

    def test_prices_are_shown_to_organiser_and_member(self):
        self.rooms(("Dorm", 2, "12.50"), ("Twin", 2, None))
        self.join(self.walk, self.ann)
        view = self.ok("GET", f"/trips/{self.walk}/cabins")
        self.assertEqual([r["price_pence"] for r in view["rooms"]], [1250, None])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.ann)["bed_price_pence"], 1250)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.assertIsNone(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.cat)["bed_price_pence"])

    def test_bad_price_refused(self):
        for bad in ("abc", "1.234", -5, True, 0, [1]):
            self.refused(400, "PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "A", "beds": 1, "price": bad}]})

    def test_charge_makes_one_cost_per_person_and_replaces(self):
        self.rooms(("Dorm", 2, "12.50"), ("Twin", 2, None))
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.rooms(("Dorm", 2, "12.50"), ("Twin", 2, None), ("Loft", 2, 5))
        got = self.charge(self.bob)
        costs = self.costs()
        self.assertEqual([c["id"] for c in costs], got["cost_ids"])
        self.assertEqual([(c["description"], c["amount_pence"], c["paid_by"]) for c in costs],
                         [("Bed in Dorm", 2500, self.bob)])
        self.assertEqual(costs[0]["split"], [{"member_id": self.ann, "percent": 100}])
        again = self.charge(self.cat)
        self.assertEqual(len(self.costs()), len(again["cost_ids"]))
        self.assertTrue(all(c["paid_by"] == self.cat for c in self.costs()))

    def test_other_costs_survive_and_refusals(self):
        self.rooms(("Dorm", 2, 10))
        self.join(self.walk, self.ann)
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": 10})
        self.charge(self.ann)
        self.charge(self.ann)
        self.assertEqual(sorted(c["description"] for c in self.costs()), ["Bed in Dorm", "Fuel"])
        path = f"/trips/{self.walk}/cabins/charge"
        self.refused(403, "POST", path, {"paid_by": self.ann}, who=self.ann)
        for body in ({}, {"paid_by": 999}, {"paid_by": "1"}, {"paid_by": True}):
            self.refused(400, "POST", path, body)
        self.at("2027-05-02T08:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/settle")
        self.refused(409, "POST", path, {"paid_by": self.ann})

    def test_price_survives_export_and_old_export_loads(self):
        self.rooms(("Dorm", 2, "3.00"))
        data = self.ok("GET", "/export")
        self.assertIn(300, [r["price"] for t in data["trips"] for r in t["hut"]["rooms"]])
        for trip in data["trips"]:
            for room in trip["hut"]["rooms"]:
                del room["price"]
        data.pop("exported_at")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        view = self.ok("GET", f"/trips/{self.walk}/cabins")
        self.assertIsNone(view["rooms"][0]["price_pence"])


if __name__ == "__main__":
    unittest.main()
