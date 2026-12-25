"""Petrol money for a car."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest, NOW, START

LEAVES = "2027-05-01T06:00:00Z"


class FuelTest(ClubTest):
    config = {"mileage_rate": 0.45}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=8)
        self.url = f"/trips/{self.walk}"
        for who in (self.ann, self.bob, self.cat, self.dan):
            self.join(self.walk, who)
        self.car = self.ok("POST", self.url + "/cars", {"seats": 3, "from": "S", "leaves_at": LEAVES}, who=self.ann)["id"]
        self.fuel_url = f"{self.url}/cars/{self.car}/fuel"

    def ride(self, who, ride=True):
        self.ok("POST", f"{self.url}/cars/{self.car}/ride", {"ride": ride}, who=who)

    def fuel(self, who=None, **body):
        return self.ok("POST", self.fuel_url, body, who=who or self.ann)

    def costs(self):
        return self.ok("GET", self.url + "/costs")["costs"]

    def car_view(self):
        return self.ok("GET", self.url + "/cars")["cars"][0]

    def test_settings(self):
        for bad in (0, -1, "0.45", True, [], {}):
            (self.data / "config.json").write_text(json.dumps({"mileage_rate": bad}))
            with self.assertRaises(StartupProblem):
                self.open()
        (self.data / "config.json").write_text(json.dumps({"mileage_rate": None}))
        self.open()
        (self.data / "config.json").write_text(json.dumps({"mileage_rate": 1}))
        self.open()

    def test_amount_records_a_cost(self):
        self.ride(self.bob)
        self.ride(self.cat)
        got = self.fuel(amount="20.00")
        self.assertEqual(self.car_view()["fuel_cost_id"], got["cost_id"])
        cost = [c for c in self.costs() if c["id"] == got["cost_id"]][0]
        self.assertEqual(cost["description"], "Fuel")
        self.assertEqual(cost["category"], "travel")
        self.assertEqual(cost["amount_pence"], 2000)
        self.assertEqual(cost["paid_by"], self.ann)
        self.assertEqual(cost["shared_by"], [self.ann, self.bob, self.cat])

    def test_organiser_records_it_for_the_driver(self):
        self.ride(self.bob)
        before = len(self.ok("GET", "/log")["log"])
        got = self.fuel(who=1, amount="9.00")
        cost = [c for c in self.costs() if c["id"] == got["cost_id"]][0]
        self.assertEqual((cost["paid_by"], cost["shared_by"]), (self.ann, [self.ann, self.bob]))
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        self.fuel(who=1, amount="9.00")
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)  # nothing changed
        self.fuel(who=self.ann, amount="10.00")
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 2)  # the driver's own is logged too

    def test_miles(self):
        got = self.fuel(miles=12.5)
        cost = [c for c in self.costs() if c["id"] == got["cost_id"]][0]
        self.assertEqual(cost["amount_pence"], 562)   # 5.625, a half penny going down
        self.assertEqual(cost["shared_by"], [self.ann])
        other = self.ok("POST", self.url + "/cars", {"seats": 1, "from": "S", "leaves_at": LEAVES}, who=self.bob)["id"]
        made = self.ok("POST", f"{self.url}/cars/{other}/fuel", {"miles": 10}, who=self.bob)["cost_id"]
        self.assertEqual([c for c in self.costs() if c["id"] == made][0]["amount_pence"], 450)

    def test_bad_requests(self):
        for body in ({}, {"amount": "5.00", "miles": 3}, {"amount": None}, {"amount": "abc"}, {"amount": 0},
                     {"miles": 0}, {"miles": -2}, {"miles": 1.25}, {"miles": "3"}, {"miles": True},
                     {"miles": None}, {"foreign_amount": "5.00", "miles": 1}):
            self.refused(400, "POST", self.fuel_url, body, who=self.ann)
        self.assertEqual(self.costs(), [])
        self.assertIsNone(self.car_view()["fuel_cost_id"])

    def test_miles_under_a_penny(self):
        (self.data / "config.json").write_text(json.dumps({"mileage_rate": 0.05}))
        self.open()
        self.refused(400, "POST", self.fuel_url, {"miles": 0.1}, who=self.ann)
        self.assertEqual(self.costs(), [])
        got = self.fuel(miles=0.2)
        self.assertEqual(self.costs()[0]["amount_pence"], 1)

    def test_miles_without_a_rate(self):
        (self.data / "config.json").write_text("{}")
        self.open()
        self.refused(400, "POST", self.fuel_url, {"miles": 3}, who=self.ann)
        self.fuel(amount="3.00")

    def test_who_may(self):
        self.refused(403, "POST", self.fuel_url, {"amount": "5.00"}, who=self.bob)
        self.refused(403, "POST", self.fuel_url, {"amount": "5.00"}, who=self.dan)
        self.refused(404, "POST", f"{self.url}/cars/99/fuel", {"amount": "5.00"})
        self.refused(404, "POST", f"/trips/99/cars/{self.car}/fuel", {"amount": "5.00"})

    def test_again_changes_the_same_cost(self):
        self.ride(self.bob)
        first = self.fuel(amount="10.00")["cost_id"]
        self.ride(self.cat)
        self.assertEqual([c for c in self.costs() if c["id"] == first][0]["shared_by"], [self.ann, self.bob])
        second = self.fuel(amount="12.00")["cost_id"]
        self.assertEqual(second, first)
        cost = self.costs()[0]
        self.assertEqual((cost["amount_pence"], cost["shared_by"]), (1200, [self.ann, self.bob, self.cat]))
        self.ride(self.bob, ride=False)
        self.fuel(miles=10)
        self.assertEqual(self.costs()[0]["shared_by"], [self.ann, self.cat])
        self.assertEqual(len(self.costs()), 1)
        history = self.ok("GET", self.url + "/costs/log")
        self.assertEqual([e["action"] for e in list(history.values())[0]], ["added", "changed", "changed"])

    def test_deleted_cost_is_made_again(self):
        first = self.fuel(amount="10.00")["cost_id"]
        self.ok("DELETE", f"{self.url}/costs/{first}")
        self.assertIsNone(self.car_view()["fuel_cost_id"])
        second = self.fuel(amount="10.00")["cost_id"]
        self.assertNotEqual(first, second)
        self.assertEqual(self.car_view()["fuel_cost_id"], second)

    def test_settled_accounts(self):
        self.fuel(amount="10.00")
        self.set_time("2027-05-02T09:00:00Z")
        self.ok("POST", self.url + "/settle", {})
        self.refused(409, "POST", self.fuel_url, {"amount": "11.00"}, who=self.ann)
        self.assertEqual(self.costs()[0]["amount_pence"], 1000)

    def test_rate_change_leaves_old_costs(self):
        first = self.fuel(miles=10)["cost_id"]
        (self.data / "config.json").write_text(json.dumps({"mileage_rate": 1}))
        self.open()
        self.assertEqual([c for c in self.costs() if c["id"] == first][0]["amount_pence"], 450)

    def test_car_taken_away_leaves_the_cost(self):
        first = self.fuel(amount="10.00")["cost_id"]
        self.ok("DELETE", f"{self.url}/cars/{self.car}")
        self.assertEqual([c["id"] for c in self.costs()], [first])

    def test_riders_split_in_the_settlement(self):
        self.ride(self.bob)
        self.fuel(amount="9.00")
        self.set_time("2027-05-02T09:00:00Z")
        self.ok("POST", self.url + "/settle", {})
        settlement = self.ok("GET", self.url + "/settlement")
        self.assertIn("bob", json.dumps(settlement).lower())

    def test_works_after_the_trip(self):
        self.ride(self.bob)
        self.set_time("2027-05-02T09:00:00Z")
        got = self.fuel(amount="6.00")
        self.assertEqual(self.costs()[0]["shared_by"], [self.ann, self.bob])
        self.assertEqual(self.car_view()["fuel_cost_id"], got["cost_id"])

    def test_export_and_old_import(self):
        got = self.fuel(amount="6.00")
        data = self.ok("GET", "/export")
        trip = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertEqual(trip["cars"][0]["fuel_cost_id"], got["cost_id"])
        for item in data["trips"]:
            for car in item["cars"]:
                del car["fuel_cost_id"]
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertIsNone(self.car_view()["fuel_cost_id"])


if __name__ == "__main__":
    unittest.main()
