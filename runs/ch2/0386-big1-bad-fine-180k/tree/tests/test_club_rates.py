"""The club's own exchange rates (`exchange_rates` in config.json)."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest


class ClubRatesTest(ClubTest):
    config = {"exchange_rates": {"KGS": 0.0091, "HNL": 0.0302}}

    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip(places=5)
        self.join(self.walk, self.ann)
        self.path = f"/trips/{self.walk}/costs"

    def add(self, **body):
        return self.ok("POST", self.path, {"description": "Yurt", **body}, who=self.ann)["id"]

    def costs(self):
        return {c["id"]: c for c in self.ok("GET", self.path, who=self.ann)["costs"]}

    def test_rates_listed_as_text(self):
        self.assertEqual(self.ok("GET", "/rates", who=self.ann), {"rates": {"KGS": "0.0091", "HNL": "0.0302"}})
        self.refused(401, "GET", "/rates", who=None)

    def test_default_is_empty(self):
        (self.data / "config.json").unlink()
        self.open()
        self.assertEqual(self.ok("GET", "/rates", who=1), {"rates": {}})

    def test_club_rate_used_when_none_given(self):
        cost_id = self.add(foreign_amount="1500", currency="kgs")
        cost = self.costs()[cost_id]
        self.assertEqual((cost["amount_pence"], cost["currency"], cost["rate"]), (1365, "KGS", "0.0091"))

    def test_given_rate_still_wins(self):
        cost_id = self.add(foreign_amount="100", currency="KGS", rate="0.01")
        cost = self.costs()[cost_id]
        self.assertEqual((cost["amount_pence"], cost["rate"]), (100, "0.01"))

    def test_no_club_rate_is_refused(self):
        self.refused(400, "POST", self.path, {"description": "x", "foreign_amount": "10", "currency": "USD"},
                     who=self.ann)
        self.refused(400, "POST", self.path, {"description": "x", "currency": "KGS"}, who=self.ann)
        self.assertEqual(self.costs(), {})

    def test_patch_uses_club_rate(self):
        cost_id = self.add(amount="5")
        self.ok("PATCH", f"{self.path}/{cost_id}", {"foreign_amount": "100", "currency": "HNL"}, who=self.ann)
        cost = self.costs()[cost_id]
        self.assertEqual((cost["amount_pence"], cost["rate"]), (302, "0.0302"))

    def test_recorded_cost_keeps_its_rate(self):
        cost_id = self.add(foreign_amount="1500", currency="KGS")
        (self.data / "config.json").write_text(json.dumps({"exchange_rates": {"KGS": 1}}))
        self.open()
        cost = self.costs()[cost_id]
        self.assertEqual((cost["amount_pence"], cost["rate"]), (1365, "0.0091"))
        self.assertEqual(self.ok("GET", "/rates", who=1), {"rates": {"KGS": "1"}})


class BadRatesTest(ClubTest):
    def test_bad_settings_stop_the_start(self):
        bad = [[], "x", {"kgs": 1}, {"KG": 1}, {"KGS": 0}, {"KGS": -1}, {"KGS": "0.5"}, {"KGS": True},
               {"KGS": None}, {"KGS": float("nan")}, {"KGS": float("inf")}, {"KGSS": 1}, None]
        for value in bad:
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"exchange_rates": value}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
