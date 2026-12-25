"""The club's own exchange rates."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest


class RatesTest(ClubTest):
    config = {"exchange_rates": {"KGS": 0.0091, "HNL": 0.0302, "EUR": 1, "JPY": 0.00001}}

    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}/costs"
        self.join(self.walk, self.ann)

    def costs(self):
        return self.ok("GET", self.url)["costs"]

    def test_rates_listed_as_text_for_anyone(self):
        want = {"rates": {"KGS": "0.0091", "HNL": "0.0302", "EUR": "1", "JPY": "0.00001"}}
        self.assertEqual(self.ok("GET", "/rates", who=self.ann), want)
        self.assertEqual(self.ok("GET", "/rates"), want)

    def test_club_rate_used_when_none_given(self):
        self.ok("POST", self.url, {"description": "Taxi", "foreign_amount": "1000.00", "currency": "kgs"})
        cost = self.costs()[0]
        self.assertEqual((cost["rate"], cost["currency"], cost["amount_pence"]), ("0.0091", "KGS", 910))

    def test_given_rate_still_wins(self):
        self.ok("POST", self.url, {"description": "Taxi", "foreign_amount": "1000.00", "currency": "KGS",
                                   "rate": "0.01"})
        self.assertEqual((self.costs()[0]["rate"], self.costs()[0]["amount_pence"]), ("0.01", 1000))

    def test_unknown_currency_refused(self):
        self.refused(400, "POST", self.url, {"description": "x", "foreign_amount": "5", "currency": "USD"})
        self.assertEqual(self.costs(), [])
        self.refused(400, "POST", self.url, {"description": "x", "foreign_amount": "5"})
        self.refused(400, "POST", self.url, {"description": "x", "currency": "KGS"})

    def test_patch_uses_club_rate_and_old_costs_keep_theirs(self):
        first = self.ok("POST", self.url, {"description": "Taxi", "foreign_amount": "1000.00", "currency": "KGS"})["id"]
        second = self.ok("POST", self.url, {"description": "Bus", "amount": "5"})["id"]
        self.ok("PATCH", f"{self.url}/{second}", {"foreign_amount": "100.00", "currency": "HNL"})
        got = {c["id"]: (c["rate"], c["amount_pence"]) for c in self.costs()}
        self.assertEqual(got, {first: ("0.0091", 910), second: ("0.0302", 302)})
        self.config = {"exchange_rates": {"KGS": 0.5}}
        self.open()
        got = {c["id"]: (c["rate"], c["amount_pence"]) for c in self.costs()}
        self.assertEqual(got[first], ("0.0091", 910))


class DefaultTest(ClubTest):
    def test_default_is_empty(self):
        self.assertEqual(self.ok("GET", "/rates"), {"rates": {}})
        walk = self.trip()
        self.refused(400, "POST", f"/trips/{walk}/costs",
                     {"description": "x", "foreign_amount": "5", "currency": "KGS"})


class BadRatesTest(ClubTest):
    def test_bad_values(self):
        bad = ([], "x", {"kgs": 1}, {"KG": 1}, {"KGSS": 1}, {"KGS": 0}, {"KGS": -1}, {"KGS": "0.5"},
               {"KGS": True}, {"KGS": None}, {"KGS": [1]}, {"K1S": 1}, None)
        for value in bad:
            (self.data / "config.json").write_text(json.dumps({"exchange_rates": value}))
            with self.assertRaises(StartupProblem):
                self.open()


if __name__ == "__main__":
    unittest.main()
