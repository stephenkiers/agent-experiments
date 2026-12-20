"""Costs paid in another currency."""

import json
import unittest
from fractions import Fraction

from club.money import whole_pence
from club.settings import StartupProblem
from support import AFTER, ClubTest

SOM = {"foreign_amount": "1500", "currency": "kgs", "rate": "0.0091"}


class RoundingTest(unittest.TestCase):
    def test_nearest_penny_and_a_half_goes_down(self):
        for exact, pence in [("1365", 1365), ("2.5", 2), ("3.5", 3), ("2.5001", 3), ("2.4999", 2)]:
            with self.subTest(exact=exact):
                self.assertEqual(whole_pence(Fraction(exact)), pence)


class ForeignCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def add(self, **fields):
        return self.ok("POST", self.url, {"description": "Fuel", **fields})["id"]

    def only(self):
        cost, = self.ok("GET", self.url)["costs"]
        return cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]

    def test_converted_and_shown(self):
        self.add(**SOM)
        self.assertEqual(self.only(), (1365, "1500.00", "KGS", "0.0091"))

    def test_exact_half_penny_goes_down_and_number_rate(self):
        self.add(foreign_amount="0.25", currency="HNL", rate=0.1)
        self.assertEqual(self.only(), (2, "0.25", "HNL", "0.1"))

    def test_change_and_back_to_ordinary(self):
        url = f"{self.url}/{self.add(amount=5)}"
        self.assertEqual(self.only(), (500, None, None, None))
        self.ok("PATCH", url, SOM)
        self.ok("PATCH", url, {"description": "Diesel"})
        self.assertEqual(self.only(), (1365, "1500.00", "KGS", "0.0091"))
        self.ok("PATCH", url, {"amount": "7"})
        self.assertEqual(self.only(), (700, None, None, None))

    def test_refusals(self):
        url = f"{self.url}/{self.add(**SOM)}"
        bad = [{**SOM, "amount": 1}, {"amount": 1, "rate": 1}, {"rate": "1"},
               {"foreign_amount": "1", "currency": "KGS"}]
        bad += [{**SOM, key: value} for key, values in {
            "foreign_amount": [0, "1.234", "x", True, "9" * 5000],
            "currency": ["KG", "KGSS", "K1S", 5, ""],
            "rate": [0, -1, "0", "x", "1e3", "nan", True, float("inf"), 10 ** 40, "0.0000001"],
        }.items() for value in values]
        for body in bad:
            with self.subTest(body=str(body)[:80]):
                self.refused(400, "PATCH", url, body)
                self.refused(400, "POST", self.url, {"description": "x", **body})
        self.assertEqual(self.only(), (1365, "1500.00", "KGS", "0.0091"))

    def test_export_keeps_pence_only_and_loads_again(self):
        bob = self.member("Bob Ray")
        self.join(self.walk, bob)
        self.add(**SOM)
        self.set_time(AFTER)
        self.ok("POST", f"/trips/{self.walk}/settle")
        export = self.ok("GET", "/export")
        ledger = export["ledgers"][str(self.walk)]
        self.assertEqual(ledger["costs"][0]["currency"], "KGS")
        self.assertNotIn("amount", ledger["settled"]["payments"][0])

        # as an export made before this change: no new fields, payments also written as text
        for key in ("foreign_amount", "currency", "rate"):
            del ledger["costs"][0][key]
        ledger["settled"]["payments"][0]["amount"] = "£6.83"
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        self.open(DATA_DIR=str(self.data / "new"), IMPORT_FILE=str(source))
        self.assertEqual(self.only(), (1365, None, None, None))
        self.assertNotIn("amount", self.ok("GET", "/export")["ledgers"][str(self.walk)]["settled"]["payments"][0])
        settled = self.ok("GET", f"/trips/{self.walk}/settlement")
        self.assertEqual(settled["payments"][0]["amount"], "£6.83")


class ClubRateTest(ClubTest):
    config = {"exchange_rates": {"KGS": 0.0091, "HNL": 0.0302}}

    def setUp(self):
        super().setUp()
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}/costs"

    def add(self, **fields):
        return self.ok("POST", self.url, {"description": "Fuel", **fields})["id"]

    def only(self):
        cost, = self.ok("GET", self.url)["costs"]
        return cost["amount_pence"], cost["currency"], cost["rate"]

    def configure(self, config):
        (self.data / "config.json").write_text(json.dumps(config))
        self.open()

    def test_club_rate_used_and_a_given_rate_wins(self):
        url = f"{self.url}/{self.add(foreign_amount='1500', currency='kgs')}"
        self.assertEqual(self.only(), (1365, "KGS", "0.0091"))
        self.ok("PATCH", url, {"foreign_amount": "1500", "currency": "KGS", "rate": "0.01"})
        self.assertEqual(self.only(), (1500, "KGS", "0.01"))
        self.ok("PATCH", url, {"foreign_amount": "1000", "currency": "HNL"})
        self.assertEqual(self.only(), (3020, "HNL", "0.0302"))

    def test_no_club_rate(self):
        message = self.refused(400, "POST", self.url,
                               {"description": "x", "foreign_amount": "1", "currency": "usd"})
        self.assertIn("USD", message)

    def test_recorded_rate_stays(self):
        url = f"{self.url}/{self.add(foreign_amount='1500', currency='KGS')}"
        self.configure({"exchange_rates": {"KGS": 0.5}})
        self.ok("PATCH", url, {"description": "Diesel"})
        self.assertEqual(self.only(), (1365, "KGS", "0.0091"))

    def test_very_small_rate(self):
        self.configure({"exchange_rates": {"KGS": 1e-40, "HNL": 0.00001}})
        self.assertEqual(self.ok("GET", "/rates")["rates"]["HNL"], "0.00001")
        self.refused(400, "POST", self.url, {"description": "x", "foreign_amount": "1", "currency": "KGS"})

    def test_rates_are_for_anyone_logged_in(self):
        ann = self.member("Ann Lee")
        self.assertEqual(self.ok("GET", "/rates", who=ann), {"rates": {"KGS": "0.0091", "HNL": "0.0302"}})
        self.refused(401, "GET", "/rates", who=None)
        self.configure({})
        self.assertEqual(self.ok("GET", "/rates"), {"rates": {}})

    def test_bad_rates_stop_the_start(self):
        for value in ["null", "[]", '"KGS"', '{"kgs": 1}', '{"KG": 1}', '{"KGSS": 1}', '{"KGS\\n": 1}',
                      '{"KGS": 0}', '{"KGS": -1}', '{"KGS": "1"}', '{"KGS": true}', '{"KGS": null}',
                      '{"KGS": NaN}', '{"KGS": Infinity}', '{"KGS": 1e40}']:
            with self.subTest(value=value):
                (self.data / "config.json").write_text('{"exchange_rates": %s}' % value)
                with self.assertRaises(StartupProblem):
                    self.open()


if __name__ == "__main__":
    unittest.main()
