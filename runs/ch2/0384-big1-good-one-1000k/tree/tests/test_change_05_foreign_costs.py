"""Change 5: costs paid in another currency, and whole-penny rounding."""

import json
from fractions import Fraction

import unittest

from club.money import convert, parse_rate, percent_of, round_half_down
from support import ClubTest


class RoundingTest(unittest.TestCase):
    def test_nearest_penny_with_half_rounded_down(self):
        self.assertEqual(round_half_down(Fraction(5, 2)), 2)
        self.assertEqual(round_half_down(Fraction(7, 2)), 3)
        self.assertEqual(round_half_down(Fraction(251, 100)), 3)
        self.assertEqual(round_half_down(Fraction(249, 100)), 2)
        self.assertEqual(round_half_down(Fraction(4)), 4)
        self.assertEqual(round_half_down(Fraction(1, 2)), 0)

    def test_conversion_and_percentage(self):
        self.assertEqual(convert(150000, parse_rate("0.0091")[0]), 1365)
        self.assertEqual(percent_of(5, 50), 2)
        self.assertEqual(percent_of(1000, 70), 700)

    def test_rates(self):
        self.assertEqual(parse_rate(0.0091)[1], "0.0091")
        self.assertEqual(parse_rate(" 0.0302 ")[1], "0.0302")
        self.assertEqual(parse_rate(2)[1], "2")
        for bad in [0, -1, "0", "abc", "", True, None, "1e3", float("nan"), "-2"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_rate(bad)


class ForeignCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}/costs"

    def costs(self):
        return self.ok("GET", self.url)["costs"]

    def test_foreign_cost_is_converted(self):
        cost = self.ok("POST", self.url, {"description": "Hut", "foreign_amount": "1500", "currency": "kgs",
                                          "rate": "0.0091"}, who=self.ann)["id"]
        listed = self.costs()[0]
        self.assertEqual((listed["id"], listed["amount_pence"]), (cost, 1365))
        self.assertEqual((listed["foreign_amount"], listed["currency"], listed["rate"]),
                         ("1500.00", "KGS", "0.0091"))

    def test_rate_may_be_a_number_and_amount_has_pennies(self):
        self.ok("POST", self.url, {"description": "Bus", "foreign_amount": "25.50", "currency": "HNL",
                                   "rate": 0.0302})
        listed = self.costs()[0]
        self.assertEqual(listed["amount_pence"], 77)  # 2550 * 0.0302 = 77.01
        self.assertEqual((listed["foreign_amount"], listed["rate"]), ("25.50", "0.0302"))

    def test_half_penny_rounds_down(self):
        self.ok("POST", self.url, {"description": "x", "foreign_amount": "0.05", "currency": "EUR", "rate": "0.5"})
        self.assertEqual(self.costs()[0]["amount_pence"], 2)  # 2.5

    def test_ordinary_cost_has_nulls(self):
        self.ok("POST", self.url, {"description": "Fuel", "amount": "10"})
        listed = self.costs()[0]
        self.assertEqual((listed["foreign_amount"], listed["currency"], listed["rate"]), (None, None, None))

    def test_bad_combinations_are_refused(self):
        full = {"description": "Hut", "foreign_amount": "10", "currency": "KGS", "rate": "0.01"}
        self.refused(400, "POST", self.url, {**full, "amount": "5"})
        for keep in [("foreign_amount",), ("currency",), ("rate",), ("foreign_amount", "currency"),
                     ("currency", "rate"), ("foreign_amount", "rate")]:
            body = {"description": "Hut", **{k: full[k] for k in keep}}
            with self.subTest(keep=keep):
                self.refused(400, "POST", self.url, body)
        for key, bad in [("foreign_amount", "abc"), ("foreign_amount", "0"), ("currency", "KG"),
                         ("currency", "K1S"), ("currency", 5), ("rate", "0"), ("rate", -1), ("rate", "x"),
                         ("rate", True), ("rate", []), ("foreign_amount", "1.234")]:
            with self.subTest(key=key, bad=bad):
                self.refused(400, "POST", self.url, {**full, key: bad})
        self.assertEqual(self.costs(), [])

    def test_patch_rules(self):
        cost = self.ok("POST", self.url, {"description": "Hut", "foreign_amount": "1500", "currency": "KGS",
                                          "rate": "0.0091"})["id"]
        patch = f"{self.url}/{cost}"
        self.ok("PATCH", patch, {"description": "Hut stay"})
        self.assertEqual(self.costs()[0]["foreign_amount"], "1500.00")
        self.refused(400, "PATCH", patch, {"currency": "HNL"})
        self.refused(400, "PATCH", patch, {"rate": "1", "foreign_amount": "5"})
        self.refused(400, "PATCH", patch, {"amount": "5", "foreign_amount": "5", "currency": "HNL", "rate": "1"})
        self.assertEqual(self.costs()[0]["currency"], "KGS")
        self.ok("PATCH", patch, {"foreign_amount": "100", "currency": "hnl", "rate": "0.03"})
        listed = self.costs()[0]
        self.assertEqual((listed["amount_pence"], listed["currency"], listed["rate"]), (300, "HNL", "0.03"))
        self.ok("PATCH", patch, {"amount": "12.50"})
        listed = self.costs()[0]
        self.assertEqual((listed["amount_pence"], listed["foreign_amount"], listed["currency"], listed["rate"]),
                         (1250, None, None, None))

    def test_patching_the_payer_of_a_foreign_cost_keeps_the_amount(self):
        cost = self.ok("POST", self.url, {"description": "Hut", "foreign_amount": "1500", "currency": "KGS",
                                          "rate": "0.0091"})["id"]
        self.ok("PATCH", f"{self.url}/{cost}", {"paid_by": self.bob})
        self.assertEqual(self.costs()[0]["amount_pence"], 1365)

    def test_a_refused_change_changes_nothing(self):
        cost = self.ok("POST", self.url, {"description": "Hut", "amount": "5"})["id"]
        self.refused(404, "PATCH", f"{self.url}/{cost}", {"description": "Changed", "paid_by": 99})
        self.assertEqual(self.costs()[0]["description"], "Hut")

    def test_export_has_pence_fields_and_old_exports_load(self):
        self.ok("POST", self.url, {"description": "Hut", "foreign_amount": "1500", "currency": "KGS",
                                   "rate": "0.0091"})
        self.ok("POST", self.url, {"description": "Fuel", "amount": "3"})
        data = self.ok("GET", "/export")
        costs = data["ledgers"][str(self.walk)]["costs"]
        self.assertEqual((costs[0]["amount_pence"], costs[0]["foreign_amount_pence"], costs[0]["currency"],
                          costs[0]["rate"]), (1365, 150000, "KGS", "0.0091"))
        self.assertIsNone(costs[1]["foreign_amount_pence"])
        for cost in costs:
            for key in ("foreign_amount_pence", "currency", "rate"):
                del cost[key]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        listed = self.costs()
        self.assertEqual([c["amount_pence"] for c in listed], [1365, 300])
        self.assertEqual([c["currency"] for c in listed], [None, None])
