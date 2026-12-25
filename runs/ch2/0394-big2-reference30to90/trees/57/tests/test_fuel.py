"""Petrol money: a cost for a car, by amount or by miles at the club's mileage rate."""

import json
import unittest

from club.settings import StartupProblem
from club.startup import open_club
from support import AFTER, HOME, ClubTest

LEAVES = "2027-05-01T06:00:00Z"


class FuelTest(ClubTest):
    config = {"mileage_rate": 0.45}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.di = self.members("Ann Lee", "Bob Ray", "Cy Poe", "Di Fox")
        self.walk = self.trip()
        for who in (self.ann, self.bob, self.cy):
            self.join(self.walk, who)
        self.car = self.ok("POST", self.url(), {"seats": 3, "from": "Pub", "leaves_at": LEAVES},
                           who=self.ann)["id"]

    def url(self, *more):
        return "/".join([f"/trips/{self.walk}/cars", *map(str, more)])

    def fuel(self, body, who=None, car=None):
        return self.call("POST", self.url(car or self.car, "fuel"), body, who=who or self.ann)

    def costs(self):
        return self.ok("GET", f"/trips/{self.walk}/costs")["costs"]

    def ride(self, who):
        self.ok("POST", self.url(self.car, "ride"), {}, who=who)

    def test_amount_makes_a_cost_for_the_driver_alone(self):
        status, reply = self.fuel({"amount": "12.50"})
        self.assertEqual(status, 200)
        [cost] = self.costs()
        self.assertEqual(reply, {"cost_id": cost["id"]})
        self.assertEqual((cost["description"], cost["category"], cost["amount_pence"], cost["paid_by"],
                          cost["shared_by"]), ("Fuel", "travel", 1250, self.ann, [self.ann]))

    def test_miles_at_the_rate_shared_by_driver_then_riders_in_order(self):
        self.ride(self.cy)
        self.ride(self.bob)
        self.assertEqual(self.fuel({"miles": 10.5})[0], 200)
        [cost] = self.costs()
        self.assertEqual(cost["amount_pence"], 472)  # 4.725 -> half a penny goes down
        self.assertEqual(cost["shared_by"], [self.ann, self.cy, self.bob])

    def test_an_organiser_may_and_the_driver_still_pays(self):
        self.assertEqual(self.fuel({"amount": 5}, who=1)[0], 200)
        self.assertEqual(self.costs()[0]["paid_by"], self.ann)

    def test_others_get_403(self):
        self.ride(self.bob)
        self.refused(403, "POST", self.url(self.car, "fuel"), {"amount": 5}, who=self.bob)
        self.refused(403, "POST", self.url(self.car, "fuel"), {"amount": 5}, who=self.di)
        self.assertEqual(self.costs(), [])

    def test_again_changes_the_same_cost_with_the_people_now(self):
        _, first = self.fuel({"amount": 10})
        self.ride(self.bob)
        self.assertEqual(self.costs()[0]["shared_by"], [self.ann])  # nothing changes until asked
        self.assertEqual(self.cars()[0]["fuel_cost_id"], first["cost_id"])
        _, second = self.fuel({"miles": 20})
        self.assertEqual(second, first)
        [cost] = self.costs()
        self.assertEqual((cost["amount_pence"], cost["shared_by"]), (900, [self.ann, self.bob]))
        log = self.ok("GET", f"/trips/{self.walk}/costs/log")["log"]
        self.assertEqual([entry["action"] for entry in log], ["added", "changed"])

    def test_deleted_cost_is_made_anew(self):
        _, first = self.fuel({"amount": 10})
        self.ok("DELETE", f"/trips/{self.walk}/costs/{first['cost_id']}")
        self.assertIsNone(self.cars()[0]["fuel_cost_id"])
        _, second = self.fuel({"amount": 10})
        self.assertNotEqual(second, first)
        self.assertEqual(self.cars()[0]["fuel_cost_id"], second["cost_id"])

    def test_bad_requests_are_400_and_record_nothing(self):
        bad = [{}, {"amount": 5, "miles": 5}, {"amount": "x"}, {"amount": 0}, {"amount": True},
               {"miles": 0}, {"miles": -3}, {"miles": 1.25}, {"miles": "5"}, {"miles": True},
               {"miles": [5]}, {"miles": 0.01}]
        for body in bad:
            with self.subTest(body=body):
                self.assertTrue(self.refused(400, "POST", self.url(self.car, "fuel"), body, who=self.ann))
        self.assertEqual(self.costs(), [])
        self.assertIsNone(self.cars()[0]["fuel_cost_id"])

    def test_miles_with_one_figure_are_fine(self):
        self.assertEqual(self.fuel({"miles": 10})[0], 200)
        self.assertEqual(self.fuel({"miles": 0.5})[0], 200)
        self.assertEqual(self.costs()[0]["amount_pence"], 22)  # 22.5 pence: the half goes down

    def test_not_found(self):
        self.refused(404, "POST", self.url(99, "fuel"), {"amount": 5}, who=self.ann)
        self.refused(404, "POST", f"/trips/99/cars/{self.car}/fuel", {"amount": 5}, who=self.ann)

    def test_settled_accounts_409_and_works_after_the_trip(self):
        self.at(AFTER)
        self.assertEqual(self.fuel({"amount": 5})[0], 200)
        self.ok("POST", f"/trips/{self.walk}/settle", {})
        self.refused(409, "POST", self.url(self.car, "fuel"), {"amount": 6}, who=self.ann)
        self.assertEqual(self.costs()[0]["amount_pence"], 500)

    def test_taking_the_car_away_leaves_the_cost_and_it_is_settled_with_the_rest(self):
        self.ride(self.bob)
        self.fuel({"amount": 10})
        self.ok("DELETE", self.url(self.car), who=self.ann)
        self.assertEqual(len(self.costs()), 1)
        shares = {s["member_id"]: s["owes_pence"]
                  for s in self.ok("GET", f"/trips/{self.walk}/settlement")["shares"]}
        self.assertEqual(shares, {self.ann: 500, self.bob: 500})

    def test_changing_the_rate_later_changes_no_cost(self):
        self.fuel({"miles": 10})
        (self.data / "config.json").write_text(json.dumps({"mileage_rate": 1}))
        self.open()
        self.assertEqual(self.costs()[0]["amount_pence"], 450)
        self.assertEqual(self.cars()[0]["fuel_cost_id"], self.costs()[0]["id"])

    def test_export_carries_it_and_an_old_export_loads(self):
        self.fuel({"amount": 10})
        export = self.ok("GET", "/export")
        self.assertEqual(export["trips"][0]["cars"][0]["fuel_cost_id"], 1)
        for trip in export["trips"]:
            for car in trip["cars"]:
                del car["fuel_cost_id"]
        old = self.data / "old.json"
        old.write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(old))
        self.assertIsNone(self.cars()[0]["fuel_cost_id"])

    def cars(self):
        return self.ok("GET", self.url())["cars"]


class NoRateTest(ClubTest):
    def test_miles_without_a_rate_is_400_but_amount_works(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        car = self.ok("POST", f"/trips/{walk}/cars", {"seats": 2, "from": "Pub", "leaves_at": LEAVES},
                      who=ann)["id"]
        url = f"/trips/{walk}/cars/{car}/fuel"
        self.refused(400, "POST", url, {"miles": 5}, who=ann)
        self.ok("POST", url, {"amount": 5}, who=ann)

    def test_miles_worth_less_than_a_penny(self):
        self.config = {}
        (self.data / "config.json").write_text(json.dumps({"mileage_rate": 0.01}))
        self.open()
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        car = self.ok("POST", f"/trips/{walk}/cars", {"seats": 2, "from": "Pub", "leaves_at": LEAVES},
                      who=ann)["id"]
        url = f"/trips/{walk}/cars/{car}/fuel"
        self.refused(400, "POST", url, {"miles": 0.4}, who=ann)
        self.ok("POST", url, {"miles": 0.6}, who=ann)


class RateSettingTest(ClubTest):
    def test_bad_rates_stop_the_server(self):
        for bad in [0, -1, "0.45", True, [], {}, float("nan"), float("inf")]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"mileage_rate": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    open_club({"DATA_DIR": str(self.data), **self.environ}, HOME)
                self.assertNotIn("\n", str(caught.exception))

    def test_null_and_numbers_are_fine(self):
        for good in [None, 1, 0.45]:
            (self.data / "config.json").write_text(json.dumps({"mileage_rate": good}))
            open_club({"DATA_DIR": str(self.data), **self.environ}, HOME)


if __name__ == "__main__":
    unittest.main()
