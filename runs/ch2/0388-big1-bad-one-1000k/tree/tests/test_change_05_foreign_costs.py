"""Change 5: costs paid in another currency, and whole-pence money everywhere."""

import json
import unittest
from fractions import Fraction

from club.office import LegacyCostSettler
from club.records import ClubRecord, round_pence
from support import ClubTest


class ForeignCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}/costs"

    def costs(self, who=1):
        return {c["id"]: c for c in self.ok("GET", self.url, who=who)["costs"]}

    def foreign(self, amount="1500", currency="KGS", rate="0.0091", **extra):
        return {"description": "Hut", "foreign_amount": amount, "currency": currency, "rate": rate, **extra}

    def test_example_and_how_it_is_shown(self):
        cost = self.ok("POST", self.url, self.foreign(currency="kgs"), who=self.ann)["id"]
        shown = self.costs()[cost]
        self.assertEqual((shown["amount_pence"], shown["foreign_amount"], shown["currency"], shown["rate"]),
                         (1365, "1500.00", "KGS", "0.0091"))
        self.assertEqual(self.ok("GET", self.url)["total_pence"], 1365)

    def test_a_number_rate_works_and_an_ordinary_cost_shows_nulls(self):
        cost = self.ok("POST", self.url, self.foreign("25.50", "HNL", 0.0302), who=self.ann)["id"]
        shown = self.costs()[cost]
        self.assertEqual((shown["amount_pence"], shown["foreign_amount"], shown["rate"]), (77, "25.50", "0.0302"))
        plain = self.ok("POST", self.url, {"description": "Fuel", "amount": "10"}, who=self.ann)["id"]
        self.assertEqual([self.costs()[plain][k] for k in ("foreign_amount", "currency", "rate")], [None] * 3)

    def test_nearest_penny_with_an_exact_half_going_down(self):
        for amount, pence in [("1.50", 1), ("2.50", 2), ("1.51", 2), ("1.49", 1), ("3.50", 3)]:
            with self.subTest(amount=amount):
                cost = self.ok("POST", self.url, self.foreign(amount, "XXX", "0.01"))["id"]
                self.assertEqual(self.costs()[cost]["amount_pence"], pence)
        self.refused(400, "POST", self.url, self.foreign("0.40", "XXX", "0.01"))   # less than a penny

    def test_bad_combinations_and_values_are_refused(self):
        base = {"description": "Hut"}
        bad = [
            {**base, "amount": "5", "foreign_amount": "10", "currency": "KGS", "rate": "1"},
            {**base, "foreign_amount": "10"},
            {**base, "foreign_amount": "10", "currency": "KGS"},
            {**base, "currency": "KGS", "rate": "1"},
            {**base, "rate": "1"},
            {**base, "amount": "5", "currency": "KGS"},
            self.foreign(rate=0), self.foreign(rate="0"), self.foreign(rate=-1), self.foreign(rate="abc"),
            self.foreign(rate=True), self.foreign(rate=None, currency="KGS"), self.foreign(rate="1e400x"),
            self.foreign(currency="KG"), self.foreign(currency="K1G"), self.foreign(currency=5),
            self.foreign(amount="abc"), self.foreign(amount="0"), self.foreign(amount="1.005"),
        ]
        for body in bad:
            with self.subTest(body=body):
                self.refused(400, "POST", self.url, body)
        self.assertEqual(self.ok("GET", self.url)["costs"], [])

    def test_patch_rules(self):
        cost = self.ok("POST", self.url, self.foreign())["id"]
        self.refused(400, "PATCH", f"{self.url}/{cost}", {"foreign_amount": "10"})
        self.refused(400, "PATCH", f"{self.url}/{cost}", {"currency": "HNL", "rate": "0.03"})
        self.refused(400, "PATCH", f"{self.url}/{cost}", {"amount": "5", "foreign_amount": "10",
                                                          "currency": "KGS", "rate": "1"})
        self.assertEqual(self.costs()[cost]["amount_pence"], 1365)
        self.ok("PATCH", f"{self.url}/{cost}", {"foreign_amount": "100", "currency": "hnl", "rate": "0.03"})
        self.assertEqual((self.costs()[cost]["amount_pence"], self.costs()[cost]["currency"]), (300, "HNL"))
        self.ok("PATCH", f"{self.url}/{cost}", {"description": "Beds"})       # nothing about money: kept
        self.assertEqual((self.costs()[cost]["amount_pence"], self.costs()[cost]["foreign_amount"]), (300, "100.00"))
        self.ok("PATCH", f"{self.url}/{cost}", {"amount": "12.34"})            # ordinary again
        self.assertEqual([self.costs()[cost][k] for k in ("amount_pence", "foreign_amount", "currency", "rate")],
                         [1234, None, None, None])
        self.ok("PATCH", f"{self.url}/{cost}", {"foreign_amount": "1500", "currency": "KGS", "rate": "0.0091"})
        self.assertEqual(self.costs()[cost]["amount_pence"], 1365)

    def test_a_refused_patch_changes_nothing(self):
        cost = self.ok("POST", self.url, {"description": "Fuel", "amount": "10"})["id"]
        self.refused(400, "PATCH", f"{self.url}/{cost}", {"description": "Taxi", "paid_by": "x"})
        self.refused(404, "PATCH", f"{self.url}/{cost}", {"description": "Taxi", "paid_by": 99})
        self.refused(400, "PATCH", f"{self.url}/{cost}", {"description": "Taxi", "amount": "x"})
        self.assertEqual(self.costs()[cost]["description"], "Fuel")

    def test_unchanged_pence_survive_a_description_change(self):
        for typed in ["0.07", "0.29", "123456789.99"]:
            cost = self.ok("POST", self.url, {"description": "x", "amount": typed})["id"]
            self.ok("PATCH", f"{self.url}/{cost}", {"description": "y"})
            self.assertEqual(self.costs()[cost]["amount_pence"], round(float(typed) * 100))

    def test_the_log_remembers_foreign_details(self):
        cost = self.ok("POST", self.url, self.foreign())["id"]
        self.ok("PATCH", f"{self.url}/{cost}", {"amount": "3"})
        log = self.ok("GET", f"{self.url}/log")["log"]
        self.assertEqual(log[0]["after"]["currency"], "KGS")
        self.assertEqual(log[1]["before"]["foreign_amount_pence"], 150000)
        self.assertIsNone(log[1]["after"]["currency"])

    def test_foreign_costs_are_shared_and_settled_like_any_other(self):
        self.ok("POST", self.url, self.foreign(), who=self.ann)       # 1365 pence between two
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/settle")
        shares = {s["member_id"]: s for s in self.ok("GET", f"/trips/{self.walk}/settlement")["shares"]}
        self.assertEqual((shares[self.ann]["owes_pence"], shares[self.bob]["owes_pence"]), (683, 682))

    def test_export_holds_money_as_pence_only_and_loads_back(self):
        self.ok("POST", self.url, self.foreign(), who=self.ann)
        self.ok("POST", self.url, {"description": "Fuel", "amount": "10"}, who=self.bob)
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/settle")
        data = self.ok("GET", "/export")
        cost = data["ledgers"][str(self.walk)]["costs"][0]
        self.assertEqual((cost["foreign_amount_pence"], cost["currency"], cost["rate"]), (150000, "KGS", "0.0091"))
        seen = set()

        def walk(node):
            if isinstance(node, dict):
                for key, value in node.items():
                    seen.add(key)
                    walk(value)
            elif isinstance(node, list):
                for item in node:
                    walk(item)
        walk(data)
        self.assertFalse({"amount", "foreign_amount", "price"} & seen, seen)
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        before = self.ok("GET", f"/trips/{self.walk}/settlement")
        self.assertIn("amount", before["payments"][0])      # the written amount is made on reading
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.set_time("2027-05-02T08:00:00Z")
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/settlement"), before)

    def test_an_export_from_before_still_loads_its_costs_as_ordinary(self):
        self.ok("POST", self.url, self.foreign())
        data = self.ok("GET", "/export")
        for cost in data["ledgers"][str(self.walk)]["costs"]:
            for key in ("foreign_amount_pence", "currency", "rate"):
                del cost[key]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        cost = self.costs()[1]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (1365, None, None, None))


class RoundingTest(unittest.TestCase):
    def test_nearest_penny_half_down(self):
        for value, pence in [(Fraction(1, 2), 0), (Fraction(3, 2), 1), (Fraction(5, 2), 2), (Fraction(51, 100), 1),
                             (Fraction(149, 100), 1), (Fraction(151, 100), 2), (0, 0), (7, 7)]:
            self.assertEqual(round_pence(value), pence, value)

    def test_the_old_nights_split_rounds_half_down_too(self):
        settler = LegacyCostSettler(ClubRecord(), None)
        self.assertEqual(settler.split_by_nights(1, {1: 1, 2: 1}), {1: 0, 2: 1})
        self.assertEqual(settler.split_by_nights(3, {1: 1, 2: 1}), {1: 1, 2: 2})
