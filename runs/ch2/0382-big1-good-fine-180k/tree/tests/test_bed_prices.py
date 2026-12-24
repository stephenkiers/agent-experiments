"""Rooms with a price, and charging each person for their bed."""

import json
import unittest

from test_rooms import RoomBase


class BedPriceTest(RoomBase):
    def priced(self, *specs):
        self.ok("PUT", f"/trips/{self.walk}/rooms",
                {"rooms": [{"name": n, "beds": b, "price": p} for n, b, p in specs]})

    def charge(self, paid_by):
        return self.ok("POST", f"/trips/{self.walk}/cabins/charge", {"paid_by": paid_by})["cost_ids"]

    def costs(self):
        return self.ok("GET", f"/trips/{self.walk}/costs")["costs"]

    def figures(self):
        return [(c["description"], c["amount_pence"], c["paid_by"], c["split"]) for c in self.costs()]

    def test_prices_are_shown_to_organiser_and_occupant(self):
        self.priced(("Dorm", 1, "£12,5"), ("Twin", 2, None))
        self.going(self.ann, self.bob)
        rooms = self.ok("GET", f"/trips/{self.walk}/cabins")["rooms"]
        self.assertEqual([r["price_pence"] for r in rooms], [1250, None])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.ann)["bed_price_pence"], 1250)
        self.assertIsNone(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.bob)["bed_price_pence"])

    def test_bad_prices_are_refused(self):
        for price in ("free", "1.234", -1, 0, True, "", "9" * 20):
            self.refused(400, "PUT", f"/trips/{self.walk}/rooms",
                         {"rooms": [{"name": "Dorm", "beds": 1, "price": price}]})

    def test_charging_is_per_bed_and_replaces_the_last_charge(self):
        self.priced(("Dorm", 1, "10"), ("Twin", 2, "25"), ("Loft", 1, None))
        self.going(self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.going(self.cat)
        other = self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": "5"})["id"]
        first = self.charge(self.dan)
        second = self.charge(self.ann)
        self.assertEqual(len(second), 2)
        self.assertFalse(set(first) & set(second))
        self.assertEqual([c["id"] for c in self.costs()], [other] + second)
        self.assertEqual(self.figures()[1:], [
            ("Bed in Dorm", 1000, self.ann, [{"member_id": self.ann, "percent": 100}]),
            ("Bed in Twin", 5000, self.ann, [{"member_id": self.bob, "percent": 100}])])

    def test_who_may_charge_and_with_what(self):
        url = f"/trips/{self.walk}/cabins/charge"
        self.refused(403, "POST", url, {"paid_by": self.ann}, who=self.ann)
        for body in ({}, {"paid_by": 99}, {"paid_by": "1"}, {"paid_by": True}):
            self.refused(400, "POST", url, body)
        self.at("2027-05-02T08:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/settle")
        self.refused(409, "POST", url, {"paid_by": self.ann})

    def test_export_keeps_prices_and_the_last_charge(self):
        self.priced(("Dorm", 1, "10"))
        self.going(self.ann)
        self.charge(self.ann)
        export = self.ok("GET", "/export")
        path = self.data / "export.json"
        path.write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(path))
        self.charge(self.ann)
        self.assertEqual(len(self.costs()), 1)

    def test_an_export_from_before_prices_still_loads(self):
        self.priced(("Dorm", 1, "10"))
        export = self.ok("GET", "/export")
        for trip in export["trips"]:
            for room in trip["hut"]["rooms"]:
                del room["price_pence"]
        path = self.data / "export.json"
        path.write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(path))
        self.assertIsNone(self.ok("GET", f"/trips/{self.walk}/cabins")["rooms"][0]["price_pence"])


if __name__ == "__main__":
    unittest.main()
