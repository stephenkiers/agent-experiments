"""Ticket 29: the club's own exchange rates."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest


class ClubRatesTest(ClubTest):
    config = {"exchange_rates": {"KGS": 0.0091, "HNL": 0.0302, "EUR": 1}}

    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def add(self, **body):
        return self.call("POST", self.url, {"description": "Hut", **body})

    def costs(self):
        return self.ok("GET", self.url)["costs"]

    def test_rates_listing_as_text_for_anyone_logged_in(self):
        expected = {"rates": {"KGS": "0.0091", "HNL": "0.0302", "EUR": "1"}}
        self.assertEqual(self.ok("GET", "/rates", who=self.ann), expected)
        self.assertEqual(self.ok("GET", "/rates"), expected)
        self.assertEqual(self.call("GET", "/rates", who=None)[0], 401)

    def test_a_cost_without_a_rate_takes_the_clubs(self):
        status, reply = self.add(foreign_amount="1500", currency="KGS")
        self.assertEqual(status, 201)
        cost = self.costs()[0]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (1365, "1500.00", "KGS", "0.0091"))

    def test_lower_case_currency_and_null_rate(self):
        self.assertEqual(self.add(foreign_amount="100", currency="hnl", rate=None)[0], 201)
        cost = self.costs()[0]
        self.assertEqual((cost["currency"], cost["rate"], cost["amount_pence"]), ("HNL", "0.0302", 302))

    def test_a_rate_given_is_still_used(self):
        self.assertEqual(self.add(foreign_amount="100", currency="KGS", rate="0.5")[0], 201)
        cost = self.costs()[0]
        self.assertEqual((cost["rate"], cost["amount_pence"]), ("0.5", 5000))

    def test_no_club_rate_is_still_refused(self):
        status, reply = self.add(foreign_amount="100", currency="USD")
        self.assertEqual(status, 400)
        self.assertIn("USD", reply["message"])
        self.assertEqual(self.costs(), [])

    def test_amount_and_foreign_amount_together_still_refused(self):
        self.assertEqual(self.add(amount="5", foreign_amount="100", currency="KGS")[0], 400)

    def test_a_change_without_a_rate_takes_the_clubs_too(self):
        cost_id = self.ok("POST", self.url, {"description": "Hut", "amount": "5.00"})["id"]
        self.ok("PATCH", f"{self.url}/{cost_id}", {"foreign_amount": "1000", "currency": "KGS"})
        cost = self.costs()[0]
        self.assertEqual((cost["rate"], cost["amount_pence"]), ("0.0091", 910))

    def test_changing_the_setting_changes_no_recorded_cost(self):
        self.add(foreign_amount="1500", currency="KGS")
        (self.data / "config.json").write_text(json.dumps({"exchange_rates": {"KGS": 0.5}}))
        self.open()
        cost = self.costs()[0]
        self.assertEqual((cost["rate"], cost["amount_pence"]), ("0.0091", 1365))
        self.assertEqual(self.ok("GET", "/rates")["rates"], {"KGS": "0.5"})
        self.add(foreign_amount="100", currency="KGS")
        self.assertEqual(self.costs()[1]["rate"], "0.5")
        # editing the description of the old one keeps its rate
        self.ok("PATCH", f"{self.url}/{self.costs()[0]['id']}", {"description": "Hut and food"})
        self.assertEqual(self.costs()[0]["rate"], "0.0091")


class NoRatesTest(ClubTest):
    def test_default_is_empty_and_a_rate_is_still_needed(self):
        self.assertEqual(self.ok("GET", "/rates"), {"rates": {}})
        walk = self.trip()
        status, reply = self.call("POST", f"/trips/{walk}/costs",
                                  {"description": "Hut", "foreign_amount": "100", "currency": "KGS"})
        self.assertEqual(status, 400)
        self.assertTrue(reply["message"])

    def test_bad_settings_stop_the_start(self):
        for bad in ([], "KGS", 5, None, {"kgs": 1}, {"KG": 1}, {"KGSS": 1}, {"KGS": 0}, {"KGS": -1},
                    {"KGS": "0.0091"}, {"KGS": True}, {"KGS": None}, {"KGS": [1]}, {"KGS": 1, "X1Z": 2}):
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"exchange_rates": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))

    def test_non_finite_number_is_refused(self):
        (self.data / "config.json").write_text('{"exchange_rates": {"KGS": Infinity}}')
        with self.assertRaises(StartupProblem):
            self.open()
        (self.data / "config.json").write_text('{"exchange_rates": {"KGS": NaN}}')
        with self.assertRaises(StartupProblem):
            self.open()

    def test_small_rates_are_written_in_full(self):
        (self.data / "config.json").write_text('{"exchange_rates": {"IDR": 0.00005, "JPY": 0.0061}}')
        self.open()
        self.assertEqual(self.ok("GET", "/rates")["rates"], {"IDR": "0.00005", "JPY": "0.0061"})


if __name__ == "__main__":
    unittest.main()
