"""Ticket 22: rooms with a price."""

import json
import unittest
from tempfile import TemporaryDirectory

from club.startup import open_club
from support import AFTER, HOME, ClubTest


class RoomPriceTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=6)
        self.url = f"/trips/{self.walk}"

    def rooms(self, *rooms):
        return self.call("PUT", f"{self.url}/rooms", {"rooms": [dict(r) for r in rooms]})

    def room(self, name, beds, price=None):
        return {"name": name, "beds": beds, "price": price}

    def charge(self, who=1, **body):
        return self.call("POST", f"{self.url}/cabins/charge", body, who=who)

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def test_prices_are_typed_as_costs_and_shown_to_organisers_and_members(self):
        self.assertEqual(self.rooms(self.room("Dorm", 2, "12.50"), self.room("Twin", 2))[0], 200)
        self.join(self.walk, self.ann)
        rooms = self.ok("GET", f"{self.url}/cabins")["rooms"]
        self.assertEqual({r["name"]: r["price_pence"] for r in rooms}, {"Dorm": 1250, "Twin": None})
        self.assertEqual(self.ok("GET", f"{self.url}/cabins", who=self.ann)["bed_price_pence"], 1250)

    def test_a_member_in_an_unpriced_room_or_none_sees_null(self):
        self.rooms(self.room("Dorm", 1, "12.50"), self.room("Twin", 1))
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.assertEqual(self.ok("GET", f"{self.url}/cabins", who=self.bob)["bed_price_pence"], None)
        self.assertEqual(self.ok("GET", f"{self.url}/cabins", who=self.cat)["bed_price_pence"], None)

    def test_bad_prices_are_refused(self):
        for bad in ("lots", "-1", "12.505", True, [], ""):
            with self.subTest(bad=bad):
                status, reply = self.rooms(self.room("Dorm", 2, bad))
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
        self.assertEqual(self.ok("GET", f"{self.url}/cabins")["rooms"], [])

    def test_numbers_are_allowed_and_price_can_be_cleared(self):
        self.rooms(self.room("Dorm", 2, 8))
        self.assertEqual(self.ok("GET", f"{self.url}/cabins")["rooms"][0]["price_pence"], 800)
        self.rooms(self.room("Dorm", 2))
        self.assertIsNone(self.ok("GET", f"{self.url}/cabins")["rooms"][0]["price_pence"])

    def test_charge_makes_one_cost_per_person_with_a_room_price(self):
        self.rooms(self.room("Dorm", 3, "10.00"), self.room("Twin", 1))
        self.join(self.walk, self.ann, guest="Gus")      # two beds in Dorm
        self.join(self.walk, self.bob)                    # Dorm
        self.join(self.walk, self.cat)                    # Twin, no price
        status, reply = self.charge(paid_by=self.bob)
        self.assertEqual(status, 200)
        costs = self.costs()
        self.assertEqual(reply["cost_ids"], [c["id"] for c in costs])
        self.assertEqual([(c["description"], c["amount_pence"], c["paid_by"], c["category"], c["split"])
                          for c in costs],
                         [("Bed in Dorm", 2000, self.bob, "beds", [{"member_id": self.ann, "percent": 100}]),
                          ("Bed in Dorm", 1000, self.bob, "beds", [{"member_id": self.bob, "percent": 100}])])
        owes = {s["member_id"]: s["owes_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}
        self.assertEqual(owes[self.ann], 2000)
        self.assertEqual(owes[self.bob], 1000)
        self.assertNotIn(self.cat, owes)

    def test_charging_again_replaces_the_last_charge_only(self):
        self.rooms(self.room("Dorm", 3, "10.00"))
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        other = self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "5.00"})["id"]
        first = self.charge(paid_by=self.ann)[1]["cost_ids"]
        self.rooms(self.room("Dorm", 3, "11.00"))
        second = self.charge(paid_by=self.ann)[1]["cost_ids"]
        self.assertEqual(len(second), 2)
        self.assertFalse(set(first) & set(second))
        costs = self.costs()
        self.assertEqual(sorted(c["id"] for c in costs), sorted([other] + second))
        self.assertEqual(sorted(c["amount_pence"] for c in costs if c["id"] != other), [1100, 1100])

    def test_charging_with_no_priced_rooms_clears_the_old_beds(self):
        self.rooms(self.room("Dorm", 3, "10.00"))
        self.join(self.walk, self.ann)
        self.charge(paid_by=self.ann)
        self.rooms(self.room("Dorm", 3))
        self.assertEqual(self.charge(paid_by=self.ann), (200, {"cost_ids": []}))
        self.assertEqual(self.costs(), [])

    def test_refusals(self):
        self.rooms(self.room("Dorm", 3, "10.00"))
        self.join(self.walk, self.ann)
        self.assertEqual(self.charge(who=self.ann, paid_by=self.ann)[0], 403)
        for body in ({}, {"paid_by": 999}, {"paid_by": "2"}, {"paid_by": None}, {"paid_by": True}):
            with self.subTest(body=body):
                status, reply = self.charge(**body)
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
        self.assertEqual(self.call("POST", "/trips/999/cabins/charge", {"paid_by": 1})[0], 404)
        self.assertEqual(self.costs(), [])
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        status, reply = self.charge(paid_by=self.ann)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])

    def test_export_carries_the_price_and_an_old_export_loads(self):
        self.rooms(self.room("Dorm", 3, "10.00"))
        export = self.ok("GET", "/export")
        trips = export["trips"]
        trips = list(trips.values()) if isinstance(trips, dict) else trips
        self.assertEqual(trips[0]["hut"]["rooms"][0]["price_pence"], 1000)
        for room in trips[0]["hut"]["rooms"]:
            del room["price_pence"]
        del trips[0]["hut"]["charged"]
        path = self.data / "old.json"
        path.write_text(json.dumps(export))
        with TemporaryDirectory() as folder:
            office, _ = open_club({"DATA_DIR": folder, "ORGANISER_EMAIL": "boss@example.org",
                                   "IMPORT_FILE": str(path), "AUTH": "header"}, HOME)
            hut = next(iter(office.record.trips.values())).hut
            self.assertIsNone(hut.rooms[0].price_pence)


if __name__ == "__main__":
    unittest.main()
