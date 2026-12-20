"""Rooms with a price, and charging people for their beds."""

import json
import unittest

from support import ClubTest


class RoomPriceTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.rooms({"name": "Twin", "beds": 2, "price": "20"}, {"name": "Dorm", "beds": 3, "price": "£12.50"},
                   {"name": "Loft", "beds": 4})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")   # two beds, so the dormitory

    def rooms(self, *rooms):
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": list(rooms)})

    def charge(self, paid_by=1):
        return self.ok("POST", f"/trips/{self.walk}/cabins/charge", {"paid_by": paid_by})["cost_ids"]

    def costs(self, who=1):
        return self.ok("GET", f"/trips/{self.walk}/costs", who=who)["costs"]

    def seen(self):
        return [(c["description"], c["amount_pence"], c["paid_by"], c["split"]) for c in self.costs()]

    def test_prices_are_shown(self):
        view = self.ok("GET", f"/trips/{self.walk}/cabins")
        self.assertEqual([r["price_pence"] for r in view["rooms"]], [2000, 1250, None])
        mine = self.ok("GET", f"/trips/{self.walk}/cabins", who=self.bob)
        self.assertEqual(mine["bed_price_pence"], 1250)
        other = self.ok("GET", f"/trips/{self.walk}/cabins", who=self.cat)
        self.assertIsNone(other["bed_price_pence"])

    def test_bad_prices_are_refused(self):
        for price in ["free", "1.234", -1, 0, True, "9" * 5000, [1]]:
            with self.subTest(price=price):
                self.refused(400, "PUT", f"/trips/{self.walk}/rooms",
                             {"rooms": [{"name": "Oak", "beds": 1, "price": price}]})

    def test_charging_again_replaces_the_bed_costs(self):
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": 10})
        first = self.charge()
        self.assertEqual(len(first), 2)
        self.assertEqual(self.seen()[1:], [
            ("Bed in Twin", 2000, 1, [{"member_id": self.ann, "percent": 100}]),
            ("Bed in Dorm", 2500, 1, [{"member_id": self.bob, "percent": 100}])])
        self.ok("DELETE", f"/trips/{self.walk}/costs/{first[0]}")
        self.leave(self.walk, self.bob)
        self.assertEqual(len(self.charge(self.cat)), 1)
        self.assertEqual([c[:3] for c in self.seen()], [("Fuel", 1000, 1), ("Bed in Twin", 2000, self.cat)])

    def test_refusals(self):
        url = f"/trips/{self.walk}/cabins/charge"
        self.refused(403, "POST", url, {"paid_by": self.ann}, who=self.ann)
        for body in [{}, {"paid_by": 99}, {"paid_by": "1"}, {"paid_by": True}]:
            with self.subTest(body=body):
                self.refused(400, "POST", url, body)
        self.charge()
        self.at("2027-05-02T08:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/settle")
        before = self.costs()
        self.refused(409, "POST", url, {"paid_by": 1})
        self.assertEqual(self.costs(), before)

    def test_held_rooms_are_not_given_away(self):
        self.ok("POST", f"/trips/{self.walk}/cabins/hold")
        self.charge()
        self.assertEqual({c["description"] for c in self.costs(who=self.ann)}, {"Bed"})
        self.assertIsNone(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.ann)["bed_price_pence"])

    def test_export_keeps_prices_and_old_exports_load(self):
        self.charge()
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["hut"]["rooms"][0]["price_pence"], 2000)
        for room in data["trips"][0]["hut"]["rooms"]:
            del room["price_pence"]
        del data["ledgers"][str(self.walk)]["bed_cost_ids"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.open(DATA_DIR=str(self.data / "fresh"), IMPORT_FILE=str(source))
        self.assertEqual({r.price_pence for r in self.office.record.trips[self.walk].hut.rooms}, {None})


if __name__ == "__main__":
    unittest.main()
