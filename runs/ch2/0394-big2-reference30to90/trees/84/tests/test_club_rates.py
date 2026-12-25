"""The club's own exchange rates."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest

HORSES = {"description": "Horses", "foreign_amount": "1500", "currency": "kgs"}


class ClubRatesTest(ClubTest):
    config = {"exchange_rates": {"KGS": 0.0091, "HNL": 0.0302}}

    def setUp(self):
        super().setUp()
        self.path = f"/trips/{self.trip()}/costs"

    def change_rates(self, rates):
        (self.data / "config.json").write_text(json.dumps({"exchange_rates": rates}))
        self.open()

    def seen(self):
        cost = self.ok("GET", self.path)["costs"][0]
        return cost["amount_pence"], cost["currency"], cost["rate"]

    def test_club_rate_used_and_given_rate_preferred(self):
        self.ok("POST", self.path, HORSES)
        self.assertEqual(self.seen(), (1365, "KGS", "0.0091"))
        self.ok("PATCH", f"{self.path}/1", {**HORSES, "rate": "0.01"})
        self.assertEqual(self.seen(), (1500, "KGS", "0.01"))

    def test_no_club_rate_is_refused(self):
        self.assertIn("EUR", self.refused(400, "POST", self.path, {**HORSES, "currency": "EUR"}))
        self.assertEqual(self.ok("GET", self.path)["costs"], [])

    def test_recorded_cost_keeps_its_rate(self):
        self.ok("POST", self.path, HORSES)
        self.change_rates({"KGS": 0.02, "HNL": 0.03})
        self.assertEqual(self.seen(), (1365, "KGS", "0.0091"))
        self.ok("PATCH", f"{self.path}/1", {"foreign_amount": "3000", "currency": "KGS"})
        self.assertEqual(self.seen(), (2730, "KGS", "0.0091"))
        self.ok("PATCH", f"{self.path}/1", {"foreign_amount": "100", "currency": "HNL"})
        self.assertEqual(self.seen(), (300, "HNL", "0.03"))

    def test_rates_for_anyone_logged_in(self):
        ann = self.member("Ann Ames")
        self.assertEqual(self.ok("GET", "/rates", who=ann), {"rates": {"KGS": "0.0091", "HNL": "0.0302"}})
        self.refused(401, "GET", "/rates", who=None)

    def test_default_is_no_rates(self):
        (self.data / "config.json").unlink()
        self.open()
        self.assertEqual(self.ok("GET", "/rates"), {"rates": {}})

    def test_bad_settings_stop_the_server(self):
        bad = [None, [], "KGS", {"kgs": 1}, {"KGSS": 1}, {"KG1": 1}, {"KGS\n": 1}, {"KGS": 0}, {"KGS": -1},
               {"KGS": "1"}, {"KGS": True}, {"KGS": None}, {"KGS": float("nan")}, {"KGS": float("inf")}]
        for rates in bad:
            with self.subTest(rates=rates):
                with self.assertRaises(StartupProblem) as stopped:
                    self.change_rates(rates)
                self.assertNotIn("\n", str(stopped.exception))


if __name__ == "__main__":
    unittest.main()
