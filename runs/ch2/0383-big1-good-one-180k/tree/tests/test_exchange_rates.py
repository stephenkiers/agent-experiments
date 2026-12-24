"""Change 29: the club's own exchange rates."""

import json

from club.settings import StartupProblem
from support import ClubTest


class ExchangeRatesTest(ClubTest):
    config = {"exchange_rates": {"KGS": 0.0091, "HNL": 0.0302}}

    def setUp(self):
        super().setUp()
        self.ann, = self.members("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def costs(self):
        return self.ok("GET", self.url)["costs"]

    def test_missing_rate_uses_club_rate(self):
        self.ok("POST", self.url, {"description": "Yurt", "foreign_amount": "1500", "currency": "KGS"})
        cost = self.costs()[0]
        self.assertEqual((cost["rate"], cost["amount_pence"]), ("0.0091", 1365))

    def test_given_rate_wins(self):
        self.ok("POST", self.url, {"description": "Yurt", "foreign_amount": "1500", "currency": "KGS", "rate": "0.01"})
        self.assertEqual(self.costs()[0]["rate"], "0.01")

    def test_no_club_rate_refused(self):
        body = self.refused(400, "POST", self.url, {"description": "Y", "foreign_amount": "5", "currency": "EUR"})
        self.assertTrue(body)

    def test_patch_uses_club_rate(self):
        made = self.ok("POST", self.url, {"description": "Y", "amount": "5"})["id"]
        self.ok("PATCH", f"{self.url}/{made}", {"foreign_amount": "100", "currency": "HNL"})
        self.assertEqual(self.costs()[0]["rate"], "0.0302")

    def test_recorded_cost_keeps_rate(self):
        self.ok("POST", self.url, {"description": "Y", "foreign_amount": "1500", "currency": "KGS"})
        self.config = {"exchange_rates": {"KGS": 5}}
        (self.data / "config.json").write_text(json.dumps(self.config))
        self.open()
        self.assertEqual(self.costs()[0]["rate"], "0.0091")
        self.assertEqual(self.ok("GET", "/rates")["rates"], {"KGS": "5"})

    def test_rates_listing(self):
        self.assertEqual(self.ok("GET", "/rates", who=self.ann)["rates"], {"KGS": "0.0091", "HNL": "0.0302"})

    def test_bad_settings_stop_startup(self):
        for bad in ([1], {"kgs": 1}, {"KGSX": 1}, {"KGS": 0}, {"KGS": -1}, {"KGS": "1"}, {"KGS": True}, "x"):
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"exchange_rates": bad}))
                with self.assertRaises(StartupProblem):
                    self.open()


class NoRatesTest(ClubTest):
    def test_default_empty(self):
        self.assertEqual(self.ok("GET", "/rates")["rates"], {})
