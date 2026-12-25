"""Costs paid in another currency."""

import json
import unittest
from fractions import Fraction

from club.money import round_pence
from support import ClubTest

SOM = {"description": "Horses", "foreign_amount": "1500", "currency": "kgs", "rate": "0.0091"}
ORDINARY = (None, None, None)


class RoundingTest(unittest.TestCase):
    def test_nearest_penny_with_a_half_going_down(self):
        for exact, pence in [("2.4", 2), ("2.5", 2), ("2.500001", 3), ("3.5", 3), ("3.6", 4)]:
            with self.subTest(exact=exact):
                self.assertEqual(round_pence(Fraction(exact)), pence)


class CurrencyCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.trip()
        self.path = f"/trips/{self.walk}/costs"

    def cost(self):
        return self.ok("GET", self.path)["costs"][0]

    def seen(self):
        cost = self.cost()
        return cost["amount_pence"], (cost["foreign_amount"], cost["currency"], cost["rate"])

    def test_converted_and_kept(self):
        self.ok("POST", self.path, SOM)
        self.assertEqual(self.seen(), (1365, ("1500.00", "KGS", "0.0091")))

    def test_rate_as_a_number_and_half_penny_down(self):
        self.ok("POST", self.path, {**SOM, "foreign_amount": "25.50", "rate": 0.01})
        self.assertEqual(self.seen(), (25, ("25.50", "KGS", "0.01")))

    def test_refusals_change_nothing(self):
        self.ok("POST", self.path, SOM)
        before = self.cost()
        bad = [{"amount": 10, **SOM}, {"rate": "1"}, {"currency": "HNL", "rate": "1"},
               {**SOM, "foreign_amount": "1.005"}, {**SOM, "currency": "SOMS"}, {**SOM, "currency": 123},
               {**SOM, "rate": 0}, {**SOM, "rate": "-1"}, {**SOM, "rate": True}, {**SOM, "rate": "1/3"},
               {**SOM, "rate": "9" * 5000}, {**SOM, "rate": "0.000001"}]
        for body in bad:
            with self.subTest(body=body):
                body = {"description": "New", **body}
                self.assertTrue(self.refused(400, "POST", self.path, body))
                self.assertTrue(self.refused(400, "PATCH", f"{self.path}/1", body))
        self.assertEqual(self.ok("GET", self.path)["costs"], [before])

    def test_patch_between_kinds(self):
        self.ok("POST", self.path, {"description": "Bus", "amount": 10})
        self.assertEqual(self.seen(), (1000, ORDINARY))
        self.ok("PATCH", f"{self.path}/1", {k: v for k, v in SOM.items() if k != "description"})
        self.ok("PATCH", f"{self.path}/1", {"description": "Mules"})
        self.assertEqual(self.seen(), (1365, ("1500.00", "KGS", "0.0091")))
        self.ok("PATCH", f"{self.path}/1", {"amount": "12"})
        self.assertEqual(self.seen(), (1200, ORDINARY))

    def test_export_loads_and_so_does_one_from_before(self):
        self.ok("POST", self.path, SOM)
        new = self.ok("GET", "/export")
        old = json.loads(json.dumps(new))
        for name in ("foreign_amount", "currency", "rate"):
            del old["ledgers"][str(self.walk)]["costs"][0][name]
        for folder, data, expected in [("new", new, ("1500.00", "KGS", "0.0091")), ("old", old, ORDINARY)]:
            source = self.data / f"{folder}.json"
            source.write_text(json.dumps(data))
            self.open(DATA_DIR=str(self.data / folder), IMPORT_FILE=str(source))
            (self.data / folder / "now.txt").write_text("2027-04-01T12:00:00Z")
            self.assertEqual(self.seen(), (1365, expected))


if __name__ == "__main__":
    unittest.main()
