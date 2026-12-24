"""Change 29: the club's own exchange rates."""

import json

from club.settings import StartupProblem
from support import ClubTest


class ExchangeRateTest(ClubTest):
    config = {"exchange_rates": {"KGS": 0.0091, "HNL": 0.0302, "EUR": 2}}

    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def costs(self):
        return self.ok("GET", self.url)["costs"]

    def test_rates_are_listed_as_text_for_anyone_logged_in(self):
        self.assertEqual(self.ok("GET", "/rates", who=self.ann), {"rates": {"KGS": "0.0091", "HNL": "0.0302",
                                                                           "EUR": "2"}})
        self.refused(401, "GET", "/rates", who=None)

    def test_no_rate_given_uses_the_clubs_rate(self):
        self.ok("POST", self.url, {"description": "Hut", "foreign_amount": "1500", "currency": "kgs"})
        cost = self.costs()[0]
        self.assertEqual((cost["amount_pence"], cost["rate"], cost["currency"], cost["foreign_amount"]),
                         (1365, "0.0091", "KGS", "1500.00"))

    def test_a_rate_given_with_the_cost_wins(self):
        self.ok("POST", self.url, {"description": "Hut", "foreign_amount": "1500", "currency": "KGS", "rate": "0.01"})
        self.assertEqual((self.costs()[0]["amount_pence"], self.costs()[0]["rate"]), (1500, "0.01"))

    def test_an_unknown_currency_without_a_rate_is_refused(self):
        self.assertTrue(self.refused(400, "POST", self.url, {"description": "x", "foreign_amount": "5",
                                                              "currency": "USD"}))
        self.ok("POST", self.url, {"description": "x", "foreign_amount": "5", "currency": "USD", "rate": "0.8"})
        self.refused(400, "POST", self.url, {"description": "x", "foreign_amount": "5", "rate": "0.8"})
        self.refused(400, "POST", self.url, {"description": "x", "currency": "KGS"})
        self.assertEqual(len(self.costs()), 1)

    def test_patching_takes_the_clubs_rate_too(self):
        cost = self.ok("POST", self.url, {"description": "x", "amount": "3"})["id"]
        self.ok("PATCH", f"{self.url}/{cost}", {"foreign_amount": "100", "currency": "HNL"})
        self.assertEqual((self.costs()[0]["amount_pence"], self.costs()[0]["rate"]), (302, "0.0302"))
        self.refused(400, "PATCH", f"{self.url}/{cost}", {"foreign_amount": "100", "currency": "USD"})

    def test_a_recorded_cost_keeps_its_rate_when_the_setting_changes(self):
        self.ok("POST", self.url, {"description": "Hut", "foreign_amount": "1500", "currency": "KGS"})
        (self.data / "config.json").write_text(json.dumps({"exchange_rates": {"KGS": 0.02}}))
        self.open()
        self.assertEqual((self.costs()[0]["amount_pence"], self.costs()[0]["rate"]), (1365, "0.0091"))
        self.assertEqual(self.ok("GET", "/rates")["rates"], {"KGS": "0.02"})
        self.ok("PATCH", f"{self.url}/{self.costs()[0]['id']}", {"description": "Hut stay"})
        self.assertEqual(self.costs()[0]["amount_pence"], 1365)

    def test_default_has_no_rates(self):
        (self.data / "config.json").write_text("{}")
        self.open()
        self.assertEqual(self.ok("GET", "/rates"), {"rates": {}})
        self.refused(400, "POST", self.url, {"description": "x", "foreign_amount": "5", "currency": "KGS"})

    def test_bad_settings_stop_the_server(self):
        for bad in [[], "KGS", 5, None, {"kgs": 1}, {"KG": 1}, {"KGS": 0}, {"KGS": -1}, {"KGS": "0.01"},
                    {"KGS": True}, {"KGS": None}, {"KGSX": 1}, {"K1S": 1}, {"KGS": [1]}]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"exchange_rates": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))
