"""Rooms with a price, and charging the beds."""

import json

from support import ClubTest, NOW


class RoomPriceTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [
            {"name": "Twin", "beds": 2, "price": "25.50"},
            {"name": "Dorm", "beds": 6, "price": "12"},
            {"name": "Barn", "beds": 6}]})

    def rooms(self):
        return {r["name"]: r for r in self.ok("GET", f"{self.url}/cabins")["rooms"]}

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def test_prices_shown_to_organiser_and_member(self):
        rooms = self.rooms()
        self.assertEqual([rooms[n]["price_pence"] for n in ("Twin", "Dorm", "Barn")], [2550, 1200, None])
        mine = self.ok("GET", f"{self.url}/cabins", who=self.bob)
        self.assertEqual(mine["bed_price_pence"], {r["name"]: r["price_pence"] for r in rooms.values()}[mine["room"]])
        self.assertNotIn("price_pence", mine)

    def test_bad_prices(self):
        for bad in ["abc", "-1", "0", True, [], "1.234", {}]:
            with self.subTest(bad=bad):
                status, reply = self.call("PUT", f"{self.url}/rooms", {"rooms": [
                    {"name": "X", "beds": 1, "price": bad}]})[:2]
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
        self.assertEqual(len(self.rooms()), 3)

    def test_null_price_means_none(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "X", "beds": 9, "price": None}]})
        self.assertIsNone(self.rooms()["X"]["price_pence"])
        self.assertIsNone(self.ok("GET", f"{self.url}/cabins", who=self.bob)["bed_price_pence"])

    def test_charge_makes_costs_for_priced_rooms(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [
            {"name": "Twin", "beds": 3, "price": "25.50"}, {"name": "Barn", "beds": 6}]})
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.cat, "room": "Barn"})
        reply = self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.cat})
        costs = {c["id"]: c for c in self.costs()}
        self.assertEqual(len(reply["cost_ids"]), len(costs))
        by_member = {c["split"][0]["member_id"]: c for c in costs.values()}
        self.assertEqual(sorted(by_member), [self.ann, self.bob])
        self.assertEqual(by_member[self.ann]["amount_pence"], 5100)      # two beds with the guest
        self.assertEqual(by_member[self.bob]["amount_pence"], 2550)
        self.assertEqual({c["description"] for c in costs.values()}, {"Bed in Twin"})
        self.assertEqual({c["paid_by"] for c in costs.values()}, {self.cat})
        owes = {s["member_id"]: s["owes_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}
        self.assertEqual((owes[self.ann], owes[self.bob]), (5100, 2550))

    def test_charging_again_replaces(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Dorm", "beds": 6, "price": "12"}]})
        self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": "5"})
        first = self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": 1})["cost_ids"]
        second = self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.bob})["cost_ids"]
        self.assertTrue(set(first).isdisjoint(second))
        costs = self.costs()
        self.assertEqual(sorted(c["description"] for c in costs), ["Bed in Dorm"] * 3 + ["Taxi"])
        self.assertEqual({c["paid_by"] for c in costs if c["description"] != "Taxi"}, {self.bob})

    def test_nothing_to_charge(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Barn", "beds": 9}]})
        self.assertEqual(self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": 1}), {"cost_ids": []})

    def test_refusals(self):
        self.refused(403, "POST", f"{self.url}/cabins/charge", {"paid_by": 1}, who=self.ann)
        self.refused(404, "POST", "/trips/99/cabins/charge", {"paid_by": 1})
        for bad in [{}, {"paid_by": 99}, {"paid_by": "1"}, {"paid_by": True}, {"paid_by": None}]:
            with self.subTest(bad=bad):
                status, reply = self.call("POST", f"{self.url}/cabins/charge", bad)[:2]
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
        self.assertEqual(self.costs(), [])

    def test_settled_accounts_refuse_with_409(self):
        self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": 1})
        self.at("2027-05-02T12:00:00Z")
        self.ok("POST", f"{self.url}/settle")
        status, reply = self.call("POST", f"{self.url}/cabins/charge", {"paid_by": 1})[:2]
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])

    def test_export_has_prices_and_old_exports_load(self):
        exported = self.ok("GET", "/export")
        rooms = exported["trips"][0]["hut"]["rooms"] if "hut" in exported["trips"][0] else None
        self.assertIsNotNone(rooms)
        self.assertEqual([r["price_pence"] for r in rooms], [2550, 1200, None])
        for room in rooms:
            del room["price_pence"]
        exported.pop("exported_at", None)
        source = self.data.parent / "old.json"
        source.write_text(json.dumps(exported))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertEqual([r["price_pence"] for r in self.rooms().values()], [None, None, None])
