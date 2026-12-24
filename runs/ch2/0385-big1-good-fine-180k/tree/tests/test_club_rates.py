"""The club's own exchange rates (`exchange_rates` in config.json)."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest


class ClubRatesTest(ClubTest):
    config = {"exchange_rates": {"KGS": 0.0091, "HNL": 0.0302, "EUR": 1}}

    def setUp(self):
        super().setUp()
        self.ann, = self.members("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def add(self, **body):
        return self.ok("POST", self.url, {"description": "Yurt", **body}, who=self.ann)["id"]

    def listed(self):
        return {c["id"]: c for c in self.ok("GET", self.url, who=self.ann)["costs"]}

    def test_rates_listed_as_text(self):
        self.assertEqual(self.ok("GET", "/rates", who=self.ann)["rates"],
                         {"KGS": "0.0091", "HNL": "0.0302", "EUR": "1"})
        self.assertEqual(self.call("GET", "/rates", who=None)[0], 401)

    def test_no_rates_by_default(self):
        self.config = {}
        (self.data / "config.json").unlink()
        self.open()
        self.assertEqual(self.ok("GET", "/rates")["rates"], {})

    def test_cost_takes_club_rate(self):
        cid = self.add(foreign_amount="1500", currency="kgs")
        cost = self.listed()[cid]
        self.assertEqual((cost["amount_pence"], cost["currency"], cost["rate"]), (1365, "KGS", "0.0091"))

    def test_given_rate_wins(self):
        cid = self.add(foreign_amount="10", currency="KGS", rate="2")
        self.assertEqual((self.listed()[cid]["amount_pence"], self.listed()[cid]["rate"]), (2000, "2"))

    def test_no_club_rate_refused(self):
        message = self.refused(400, "POST", self.url,
                               {"description": "x", "foreign_amount": "5", "currency": "USD"}, who=self.ann)
        self.assertTrue(message)
        self.refused(400, "POST", self.url, {"description": "x", "currency": "KGS"}, who=self.ann)
        self.refused(400, "POST", self.url,
                     {"description": "x", "amount": "5", "foreign_amount": "5", "currency": "KGS"}, who=self.ann)

    def test_patch_uses_club_rate(self):
        cid = self.add(amount="5")
        self.ok("PATCH", f"{self.url}/{cid}", {"foreign_amount": "100", "currency": "HNL"}, who=self.ann)
        cost = self.listed()[cid]
        self.assertEqual((cost["amount_pence"], cost["rate"]), (302, "0.0302"))

    def test_recorded_cost_keeps_its_rate(self):
        cid = self.add(foreign_amount="1500", currency="KGS")
        (self.data / "config.json").write_text(json.dumps({"exchange_rates": {"KGS": 1}}))
        self.open()
        cost = self.listed()[cid]
        self.assertEqual((cost["amount_pence"], cost["rate"]), (1365, "0.0091"))
        self.assertEqual(self.ok("GET", "/rates", who=self.ann)["rates"], {"KGS": "1"})


class BadRatesTest(ClubTest):
    def test_bad_settings_stop_the_start(self):
        bad = [[], "KGS", {"kgs": 1}, {"KG": 1}, {"KGSS": 1}, {"KGS": 0}, {"KGS": -1}, {"KGS": "0.5"},
               {"KGS": True}, {"KGS": None}, {"KGS": [1]}, {"K1S": 1}, {"KGS": 1e999}]
        for value in bad:
            with self.subTest(value=value):
                (self.data / "config.json").write_text(
                    json.dumps({"exchange_rates": value}).replace("Infinity", "1e999"))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
