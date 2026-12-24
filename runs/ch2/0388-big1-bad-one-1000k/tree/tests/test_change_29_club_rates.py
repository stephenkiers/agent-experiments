"""Change 29: the club's own exchange rates."""

import json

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

    def cost(self, **body):
        return self.ok("POST", self.url, {"description": "Hut", **body})["id"]

    def costs(self):
        return {c["id"]: c for c in self.ok("GET", self.url)["costs"]}

    def test_a_missing_rate_takes_the_clubs(self):
        cost = self.cost(foreign_amount="1500", currency="KGS")
        shown = self.costs()[cost]
        self.assertEqual((shown["amount_pence"], shown["rate"], shown["currency"], shown["foreign_amount"]),
                         (1365, "0.0091", "KGS", "1500.00"))
        again = self.cost(foreign_amount="10", currency="hnl", rate=None)
        self.assertEqual((self.costs()[again]["rate"], self.costs()[again]["amount_pence"]), ("0.0302", 30))
        whole = self.cost(foreign_amount="10", currency="EUR")
        self.assertEqual((self.costs()[whole]["rate"], self.costs()[whole]["amount_pence"]), ("1", 1000))

    def test_a_rate_given_with_the_cost_is_used_as_before(self):
        cost = self.cost(foreign_amount="1500", currency="KGS", rate="0.01")
        self.assertEqual((self.costs()[cost]["rate"], self.costs()[cost]["amount_pence"]), ("0.01", 1500))

    def test_no_club_rate_is_still_refused(self):
        self.refused(400, "POST", self.url, {"description": "x", "foreign_amount": "10", "currency": "USD"})
        self.refused(400, "POST", self.url, {"description": "x", "foreign_amount": "10", "currency": "XXX"})
        self.assertEqual(self.costs(), {})

    def test_the_other_incomplete_forms_are_still_refused(self):
        for body in [{"foreign_amount": "10"}, {"currency": "KGS"}, {"currency": "KGS", "rate": "1"},
                     {"rate": "1"}, {"foreign_amount": "10", "rate": "1"},
                     {"amount": "5", "foreign_amount": "10", "currency": "KGS"}]:
            with self.subTest(body=body):
                self.refused(400, "POST", self.url, {"description": "x", **body})

    def test_patch_takes_the_clubs_rate_too(self):
        cost = self.cost(amount="5")
        self.ok("PATCH", f"{self.url}/{cost}", {"foreign_amount": "100", "currency": "KGS"})
        self.assertEqual((self.costs()[cost]["rate"], self.costs()[cost]["amount_pence"]), ("0.0091", 91))
        self.refused(400, "PATCH", f"{self.url}/{cost}", {"foreign_amount": "100", "currency": "USD"})
        self.refused(400, "PATCH", f"{self.url}/{cost}", {"foreign_amount": "100"})

    def test_a_cost_keeps_the_rate_it_was_recorded_with(self):
        cost = self.cost(foreign_amount="1500", currency="KGS")
        (self.data / "config.json").write_text(json.dumps({"exchange_rates": {"KGS": 0.5}}))
        self.open()
        self.assertEqual((self.costs()[cost]["rate"], self.costs()[cost]["amount_pence"]), ("0.0091", 1365))
        self.ok("PATCH", f"{self.url}/{cost}", {"description": "Beds"})
        self.assertEqual((self.costs()[cost]["rate"], self.costs()[cost]["amount_pence"]), ("0.0091", 1365))
        later = self.cost(foreign_amount="10", currency="KGS")
        self.assertEqual(self.costs()[later]["amount_pence"], 500)

    def test_the_rates_page(self):
        self.assertEqual(self.ok("GET", "/rates", who=self.ann), {"rates": {"EUR": "1", "HNL": "0.0302", "KGS": "0.0091"}})
        self.refused(401, "GET", "/rates", who=None)

    def test_no_rates_by_default(self):
        (self.data / "config.json").write_text("{}")
        self.open()
        self.assertEqual(self.ok("GET", "/rates"), {"rates": {}})


class ClubRatesSettingTest(ClubTest):
    def test_bad_values_stop_the_start_with_one_line(self):
        for bad in ["KGS", [], 5, None, {"kgs": 1}, {"KG": 1}, {"KGSS": 1}, {"KGS": 0}, {"KGS": -1},
                    {"KGS": "0.0091"}, {"KGS": True}, {"KGS": None}, {"K1S": 1}, {"KGS": [1]}]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"exchange_rates": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertEqual(len(str(caught.exception).splitlines()), 1)

    def test_good_ones_start(self):
        (self.data / "config.json").write_text(json.dumps({"exchange_rates": {"KGS": 0.0091, "AAA": 2}}))
        self.open()
        self.assertEqual(self.office.settings.exchange_rates, {"KGS": "0.0091", "AAA": "2"})
