"""Rooms with a price, and charging each person for their bed."""

import json
import unittest

from support import AFTER, ClubTest


class RoomPriceTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.rooms(("Twin", 2, "20"), ("Dorm", 4, "£12,50"))
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)

    def rooms(self, *rooms):
        self.ok("PUT", f"{self.url}/rooms",
                {"rooms": [{"name": n, "beds": b, "price": p} for n, b, p in rooms]})

    def charge(self):
        return self.ok("POST", f"{self.url}/cabins/charge", {"paid_by": self.cat})["cost_ids"]

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def test_views_show_prices(self):
        shown = self.ok("GET", f"{self.url}/cabins")["rooms"]
        self.assertEqual([r["price_pence"] for r in shown], [2000, 1250])
        self.assertEqual(self.ok("GET", f"{self.url}/cabins", who=self.bob)["bed_price_pence"], 1250)
        self.ok("POST", f"{self.url}/cabins/hold")
        self.assertIsNone(self.ok("GET", f"{self.url}/cabins", who=self.bob)["bed_price_pence"])

    def test_bad_prices_are_refused(self):
        for bad in ["x", "1.234", -1, 0, True, [], ""]:
            self.refused(400, "PUT", f"{self.url}/rooms", {"rooms": [{"name": "A", "beds": 1, "price": bad}]})
        self.assertEqual(len(self.ok("GET", f"{self.url}/cabins")["rooms"]), 2)

    def test_charge_and_charge_again(self):
        other = self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": "9"})["id"]
        first = self.charge()
        made = [(c["description"], c["amount_pence"], c["paid_by"], c["split"])
                for c in self.costs() if c["id"] in first]
        self.assertEqual(made, [
            ("Bed in Twin", 4000, self.cat, [{"member_id": self.ann, "percent": 100}]),
            ("Bed in Dorm", 1250, self.cat, [{"member_id": self.bob, "percent": 100}])])
        self.rooms(("Twin", 2, "25"), ("Dorm", 4, None))
        second = self.charge()
        self.assertEqual([(c["id"], c["amount_pence"]) for c in self.costs()],
                         [(other, 900), (second[0], 5000)])
        self.assertNotIn(second[0], first)

    def test_refusals(self):
        url = f"{self.url}/cabins/charge"
        self.refused(403, "POST", url, {"paid_by": self.bob}, who=self.bob)
        for body in [{}, {"paid_by": None}, {"paid_by": 99}, {"paid_by": "1"}, {"paid_by": True}]:
            self.refused(400, "POST", url, body)
        self.charge()
        before = self.costs()
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.refused(409, "POST", url, {"paid_by": self.cat})
        self.assertEqual(self.costs(), before)

    def test_export_carries_prices_and_old_exports_load(self):
        self.charge()
        export = self.ok("GET", "/export")
        self.assertEqual([r["price_pence"] for r in export["trips"][0]["hut"]["rooms"]], [2000, 1250])
        for price_kept in (True, False):
            if not price_kept:
                for room in export["trips"][0]["hut"]["rooms"]:
                    del room["price_pence"]
            path = self.data / "export.json"
            path.write_text(json.dumps(export))
            (self.data / "state.json").unlink()
            self.open(IMPORT_FILE=str(path))
            shown = self.ok("GET", f"{self.url}/cabins")["rooms"]
            self.assertEqual([r["price_pence"] for r in shown], [2000, 1250] if price_kept else [None, None])
            if price_kept:
                self.assertEqual(len(self.charge()), 2)
                self.assertEqual(len(self.costs()), 2)


if __name__ == "__main__":
    unittest.main()
