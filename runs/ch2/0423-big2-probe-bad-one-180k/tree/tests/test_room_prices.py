"""Rooms with a price, and charging for the beds."""

import json
import unittest

from support import ClubTest


class RoomPriceTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.rooms([{"name": "Dorm", "beds": 4, "price": "12.50"}, {"name": "Twin", "beds": 2}])

    def rooms(self, rooms):
        for room in rooms:
            room.setdefault("accessible", False)
        self.ok("PUT", self.url + "/rooms", {"rooms": rooms})

    def cabins(self, who=1):
        return self.ok("GET", self.url + "/cabins", who=who)

    def test_prices_shown_to_organiser_and_member(self):
        self.join(self.walk, self.ann)
        rooms = {r["name"]: r["price_pence"] for r in self.cabins()["rooms"]}
        self.assertEqual(rooms, {"Dorm": 1250, "Twin": None})
        self.assertEqual(self.cabins(self.ann)["bed_price_pence"], 1250)
        self.assertIsNone(self.cabins(self.bob)["bed_price_pence"])

    def test_bad_prices(self):
        for bad in ("abc", "0", "-1", "1.234", True, [], ""):
            self.refused(400, "PUT", self.url + "/rooms",
                         {"rooms": [{"name": "A", "beds": 1, "price": bad}]})
        self.assertEqual(self.cabins()["rooms"][0]["price_pence"], 1250)

    def test_charge_makes_a_cost_per_person_and_replaces(self):
        self.join(self.walk, self.ann, guest="Guest")
        self.join(self.walk, self.bob)
        room = self.cabins(self.ann)["room"]
        self.assertEqual(room, "Dorm")
        got = self.ok("POST", self.url + "/cabins/charge", {"paid_by": self.cat})
        self.assertEqual(len(got["cost_ids"]), 2)
        costs = self.ok("GET", self.url + "/costs")["costs"]
        self.assertEqual([(c["description"], c["amount_pence"], c["paid_by"]) for c in costs],
                         [("Bed in Dorm", 2500, self.cat), ("Bed in Dorm", 1250, self.cat)])
        shares = {s["member_id"]: s["owes_pence"] for s in self.ok("GET", self.url + "/settlement")["shares"]}
        self.assertEqual((shares[self.ann], shares[self.bob]), (2500, 1250))
        self.join(self.walk, self.cat)
        again = self.ok("POST", self.url + "/cabins/charge", {"paid_by": self.bob})
        costs = self.ok("GET", self.url + "/costs")["costs"]
        self.assertEqual([c["id"] for c in costs], again["cost_ids"])
        self.assertEqual(len(costs), 3)
        self.assertTrue(all(c["paid_by"] == self.bob for c in costs))

    def test_refusals(self):
        self.join(self.walk, self.ann)
        self.refused(403, "POST", self.url + "/cabins/charge", {"paid_by": self.ann}, who=self.ann)
        for bad in ({}, {"paid_by": 99}, {"paid_by": "1"}, {"paid_by": True}):
            self.refused(400, "POST", self.url + "/cabins/charge", bad)
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", self.url + "/settle")
        self.refused(409, "POST", self.url + "/cabins/charge", {"paid_by": self.ann})

    def test_old_export_has_no_prices(self):
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["hut"]["rooms"][0]["price_pence"], 1250)
        for trip in data["trips"]:
            for room in (trip.get("hut") or {}).get("rooms", []):
                del room["price_pence"]
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(path))
        self.assertEqual([r["price_pence"] for r in self.cabins()["rooms"]], [None, None])


if __name__ == "__main__":
    unittest.main()
