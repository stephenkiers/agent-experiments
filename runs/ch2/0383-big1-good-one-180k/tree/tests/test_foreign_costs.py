"""Costs paid in another currency, and rounding of worked-out money."""

import json
import unittest
from fractions import Fraction

from club.money import convert, percent_of, round_half_down
from support import ClubTest


class RoundingTest(unittest.TestCase):
    def test_nearest_penny_with_half_going_down(self):
        for value, expected in [("1/2", 0), ("3/2", 1), ("5/2", 2), ("11/10", 1), ("19/10", 2),
                                ("1/3", 0), ("2/3", 1), ("0", 0), ("7", 7)]:
            with self.subTest(value=value):
                self.assertEqual(round_half_down(Fraction(value)), expected)

    def test_convert_and_percent(self):
        self.assertEqual(convert(150000, "0.0091"), 1365)
        self.assertEqual(convert(50, "1"), 50)
        self.assertEqual(convert(150, "0.5"), 75)
        self.assertEqual(convert(5, "0.5"), 2)          # 2.5 goes down
        self.assertEqual(percent_of(1005, 50), 502)     # 502.5 goes down


class ForeignCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, = self.members("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def post(self, **fields):
        return {"description": "Yurt", **fields}

    def costs(self):
        return self.ok("GET", self.url)["costs"]

    def test_foreign_cost_is_converted(self):
        made = self.ok("POST", self.url, self.post(foreign_amount="1500", currency="kgs", rate="0.0091"))
        cost = [c for c in self.costs() if c["id"] == made["id"]][0]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (1365, "1500.00", "KGS", "0.0091"))

    def test_numbers_are_taken_and_ordinary_cost_has_nulls(self):
        self.ok("POST", self.url, self.post(foreign_amount=25.5, currency="HNL", rate=0.031))
        self.ok("POST", self.url, self.post(amount="3"))
        first, second = self.costs()
        self.assertEqual((first["amount_pence"], first["foreign_amount"], first["rate"]), (79, "25.50", "0.031"))
        self.assertEqual((second["foreign_amount"], second["currency"], second["rate"]), (None, None, None))

    def test_bad_combinations_are_refused(self):
        full = {"foreign_amount": "10", "currency": "KGS", "rate": "1"}
        bad = [{**full, "amount": "5"}, {"foreign_amount": "10"}, {"currency": "KGS", "rate": "1"},
               {"foreign_amount": "10", "currency": "KGS"}, {**full, "currency": "KG"},
               {**full, "currency": "K1S"}, {**full, "rate": "0"}, {**full, "rate": "-1"},
               {**full, "rate": "abc"}, {**full, "rate": True}, {**full, "foreign_amount": "0"},
               {**full, "foreign_amount": "£5"}, {**full, "rate": "0.0001"}]
        for fields in bad:
            with self.subTest(fields=fields):
                self.refused(400, "POST", self.url, self.post(**fields))
        self.assertEqual(self.costs(), [])

    def test_patch_rules(self):
        made = self.ok("POST", self.url, self.post(foreign_amount="1500", currency="KGS", rate="0.0091"))["id"]
        url = f"{self.url}/{made}"
        self.refused(400, "PATCH", url, {"currency": "HNL"})
        self.refused(400, "PATCH", url, {"amount": "5", "rate": "1"})
        self.ok("PATCH", url, {"description": "Big yurt"})
        cost = self.costs()[0]
        self.assertEqual((cost["description"], cost["amount_pence"], cost["currency"]), ("Big yurt", 1365, "KGS"))
        self.ok("PATCH", url, {"foreign_amount": "100", "currency": "HNL", "rate": "0.03"})
        self.assertEqual(self.costs()[0]["amount_pence"], 300)
        self.ok("PATCH", url, {"amount": "7"})
        cost = self.costs()[0]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (700, None, None, None))

    def test_failed_patch_changes_nothing(self):
        made = self.ok("POST", self.url, self.post(amount="5"))["id"]
        self.refused(400, "PATCH", f"{self.url}/{made}", {"description": "New", "currency": "KGS"})
        self.assertEqual(self.costs()[0]["description"], "Yurt")

    def test_export_round_trip_and_old_export(self):
        self.ok("POST", self.url, self.post(foreign_amount="1500", currency="KGS", rate="0.0091"))
        data = self.ok("GET", "/export")
        exported = data["trips"][0] if "trips" in data else None
        text = json.dumps(data)
        self.assertIn('"foreign_amount": "1500.00"', text)
        self.assertIn('"amount_pence": 1365', text)
        for cost in _find_costs(data):
            for key in ("foreign_amount", "currency", "rate"):
                cost.pop(key)
        old = json.dumps(data)
        data.pop("exported_at")
        self.data = self.data / "fresh"
        self.data.mkdir()
        source = self.data.parent / "old.json"
        source.write_text(old)
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        cost = self.costs()[0]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"]), (1365, None, None))


def _find_costs(node):
    found = []
    if isinstance(node, dict):
        if "amount_pence" in node and "description" in node and "paid_by" in node:
            found.append(node)
        for value in node.values():
            found += _find_costs(value)
    elif isinstance(node, list):
        for value in node:
            found += _find_costs(value)
    return found


if __name__ == "__main__":
    unittest.main()
