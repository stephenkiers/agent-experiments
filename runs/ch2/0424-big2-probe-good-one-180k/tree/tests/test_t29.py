import json

from club.settings import StartupProblem
from support import ClubTest


class ClubRates(ClubTest):
    config = {"exchange_rates": {"KGS": 0.0091, "HNL": 0.0302, "EUR": 2}}

    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}/costs"
        self.join(self.walk, self.ann)

    def cost(self, cid):
        costs = self.ok("GET", self.url)["costs"]
        return [c for c in costs if c["id"] == cid][0]

    def test_rates_listed_as_text(self):
        self.assertEqual(self.ok("GET", "/rates", who=self.ann)["rates"],
                         {"KGS": "0.0091", "HNL": "0.0302", "EUR": "2"})
        self.refused(401, "GET", "/rates", who=None)

    def test_club_rate_used_when_none_given(self):
        cid = self.ok("POST", self.url, {"description": "Taxi", "foreign_amount": "1000", "currency": "kgs"},
                      who=self.ann)["id"]
        c = self.cost(cid)
        self.assertEqual((c["rate"], c["currency"], c["amount_pence"]), ("0.0091", "KGS", 910))

    def test_given_rate_wins_and_unknown_currency_refused(self):
        cid = self.ok("POST", self.url, {"description": "Taxi", "foreign_amount": "1000", "currency": "KGS",
                                         "rate": "0.01"}, who=self.ann)["id"]
        self.assertEqual(self.cost(cid)["rate"], "0.01")
        status, reply = self.call("POST", self.url, {"description": "Taxi", "foreign_amount": "10",
                                                     "currency": "USD"}, who=self.ann)
        self.assertEqual(status, 400)
        self.assertTrue(reply["message"])
        self.refused(400, "POST", self.url, {"description": "x", "foreign_amount": "10", "rate": "1"}, who=self.ann)
        self.refused(400, "POST", self.url, {"description": "x", "currency": "KGS"}, who=self.ann)

    def test_recorded_cost_keeps_its_rate(self):
        cid = self.ok("POST", self.url, {"description": "Taxi", "foreign_amount": "1000", "currency": "KGS"},
                      who=self.ann)["id"]
        (self.data / "config.json").write_text(json.dumps({"exchange_rates": {"KGS": 0.5}}))
        self.open()
        self.assertEqual(self.cost(cid)["rate"], "0.0091")
        self.assertEqual(self.cost(cid)["amount_pence"], 910)
        self.assertEqual(self.ok("GET", "/rates")["rates"], {"KGS": "0.5"})

    def test_bad_setting(self):
        for bad in ([], "x", {"kgs": 1}, {"KGSS": 1}, {"KGS": 0}, {"KGS": -1}, {"KGS": "0.5"},
                    {"KGS": True}, {"KGS": None}):
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"exchange_rates": bad}))
                with self.assertRaises(StartupProblem):
                    self.open()


class NoClubRates(ClubTest):
    def test_default_empty(self):
        self.assertEqual(self.ok("GET", "/rates")["rates"], {})
