"""Shared costs, who owes whom, and settling up."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

from club.money import BadAmount, parse_amount, show_amount
from club.settings import StartupProblem
from club.settling import fewest_payments, split_equally
from support import AFTER, LATE, NOW, ClubTest


class MoneyTest(unittest.TestCase):
    def test_amounts_as_typed(self):
        for typed, pence in [("12.50", 1250), ("£12.50", 1250), ("12,5", 1250), (" 12 ", 1200), (12.5, 1250)]:
            with self.subTest(typed=typed):
                self.assertEqual(parse_amount(typed), pence)
        for typed in ["12.505", "-1", "abc", "", True, None]:
            with self.subTest(typed=typed), self.assertRaises(BadAmount):
                parse_amount(typed)
        self.assertEqual((show_amount(5, "£"), show_amount(-1234, "€")), ("£0.05", "-€12.34"))

    def test_split_gives_odd_pennies_to_the_first(self):
        self.assertEqual(split_equally(100, [1, 2, 3]), [34, 33, 33])

    def test_fewest_payments_finds_groups_that_cancel(self):
        balances = {1: 500, 2: -500, 3: 300, 4: -200, 5: -100}
        payments = fewest_payments([{"member_id": m, "balance_pence": b} for m, b in balances.items()])
        self.assertEqual(len(payments), 3)
        for p in payments:
            balances[p["from"]] += p["amount_pence"]
            balances[p["to"]] -= p["amount_pence"]
        self.assertFalse(any(balances.values()))


class CostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.url = f"/trips/{self.walk}"

    def cost(self, amount, who, **extra):
        return self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": amount, **extra},
                       who=who)["id"]

    def settlement(self, who=1):
        return self.ok("GET", f"{self.url}/settlement", who=who)

    def balances(self):
        return {s["member_id"]: s["balance_pence"] for s in self.settlement()["shares"]}

    def test_guest_share_is_paid_by_the_member(self):
        self.cost("30", self.ann)
        self.assertEqual(self.balances(), {self.ann: 2000, self.bob: -2000})
        self.assertEqual([(p["from"], p["to"], p["amount"]) for p in self.settlement()["payments"]],
                         [(self.bob, self.ann, "£20.00")])

    def test_a_member_sees_only_their_own_side(self):
        self.cost("30", 1, paid_by=self.ann)
        mine = self.settlement(self.bob)
        self.assertEqual([s["member_id"] for s in mine["shares"]], [self.bob])
        self.assertEqual(mine["payments"][0]["to_name"], "Ann L.")
        costs = self.ok("GET", f"{self.url}/costs", who=self.bob)
        self.assertEqual((costs["total_pence"], costs["costs"][0]["paid_by_name"]), (3000, "Ann L."))
        self.refused(403, "GET", f"{self.url}/costs", who=self.cat)
        self.refused(403, "GET", f"{self.url}/settlement", who=self.cat)

    def test_who_may_record_and_change(self):
        cost = self.cost("10", self.ann)
        url = f"{self.url}/costs/{cost}"
        good = {"description": "x", "amount": 1}
        self.refused(403, "POST", f"{self.url}/costs", good, who=self.cat)
        self.refused(403, "POST", f"{self.url}/costs", {**good, "paid_by": self.bob}, who=self.ann)
        self.refused(403, "PATCH", url, {"amount": 2}, who=self.bob)
        self.refused(403, "DELETE", url, who=self.bob)
        self.refused(404, "DELETE", f"{self.url}/costs/99")
        self.refused(404, "POST", f"{self.url}/costs", {**good, "paid_by": 99})
        for body in [{"amount": 1}, {"description": "x"}, {**good, "amount": 0}, {**good, "amount": "1.234"},
                     {**good, "paid_by": "2"}]:
            with self.subTest(body=body):
                self.refused(400, "POST", f"{self.url}/costs", body)

    def test_changes_are_recorded(self):
        cost = self.cost("10", self.ann)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"amount": "12.34"}, who=self.ann)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"description": "Diesel"}, who=self.ann)
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["total_pence"], 1234)
        self.ok("DELETE", f"{self.url}/costs/{cost}", who=self.ann)
        log = self.ok("GET", f"{self.url}/costs/log")["log"]
        self.assertEqual([entry["action"] for entry in log], ["added", "changed", "changed", "deleted"])
        self.assertEqual(log[-1]["before"]["description"], "Diesel")
        self.refused(403, "GET", f"{self.url}/costs/log", who=self.ann)

    def test_settling_freezes_the_figures_and_mails_debtors(self):
        cost = self.cost("30", self.ann)
        self.refused(409, "POST", f"{self.url}/settle")
        self.set_time(AFTER)
        self.refused(403, "POST", f"{self.url}/settle", who=self.ann)
        self.ok("POST", f"{self.url}/settle")
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(self.mailed("owe"), ["bob"])
        self.assertEqual(self.mails("owe")[0]["subject"], "You owe £20.00 for Peak walk")
        self.assertTrue(self.settlement()["settled"])
        self.refused(409, "POST", f"{self.url}/costs", {"description": "x", "amount": 1})
        self.refused(409, "DELETE", f"{self.url}/costs/{cost}")
        self.ok("POST", f"{self.url}/reopen")
        self.assertFalse(self.settlement()["settled"])
        self.ok("DELETE", f"{self.url}/costs/{cost}")

    def test_late_drop_out_still_shares(self):
        self.cost("30", self.ann)
        self.set_time(LATE)
        self.leave(self.walk, self.bob)
        self.assertEqual(self.balances(), {self.ann: 2000, self.bob: -2000})
        self.assertEqual(self.settlement(self.bob)["shares"][0]["owes_pence"], 2000)

    def test_early_drop_out_does_not_share(self):
        self.cost("30", self.ann)
        self.leave(self.walk, self.bob)
        self.assertEqual(self.balances(), {self.ann: 0})
        self.assertEqual(self.settlement()["payments"], [])


class ForeignCostTest(CostTest):
    def abroad(self, who=None, **extra):
        body = {"description": "Hut", "foreign_amount": "1500", "currency": "kgs", "rate": "0.0091", **extra}
        return self.ok("POST", f"{self.url}/costs", body, who=who or self.ann)["id"]

    def listed(self):
        return {c["id"]: c for c in self.ok("GET", f"{self.url}/costs")["costs"]}

    def test_conversion_and_listing(self):
        cost = self.abroad()
        got = self.listed()[cost]
        self.assertEqual((got["amount_pence"], got["foreign_amount"], got["currency"], got["rate"]),
                         (1365, "1500.00", "KGS", "0.0091"))
        plain = self.cost("5", self.ann)
        got = self.listed()[plain]
        self.assertEqual((got["foreign_amount"], got["currency"], got["rate"]), (None, None, None))

    def test_rounding_half_down(self):
        for foreign, rate, pence in [("3", "0.005", 1), ("1", "0.015", 1), ("1", "0.016", 2),
                                     ("25.50", 2, 5100), ("10", 0.0155, 15), ("1", "0.025", 2),
                                     ("1", "0.035", 3)]:
            with self.subTest(foreign=foreign, rate=rate):
                cost = self.abroad(foreign_amount=foreign, rate=rate)
                self.assertEqual(self.listed()[cost]["amount_pence"], pence)

    def test_refused(self):
        url = f"{self.url}/costs"
        good = {"description": "x", "foreign_amount": "10", "currency": "HNL", "rate": "0.03"}
        for body in [{**good, "amount": 5}, {"description": "x", "foreign_amount": "10"},
                     {k: v for k, v in good.items() if k != "rate"},
                     {**good, "currency": "EURO"}, {**good, "currency": "12A"}, {**good, "rate": 0},
                     {**good, "rate": "abc"}, {**good, "rate": True}, {**good, "rate": "-1"},
                     {**good, "foreign_amount": "1.234"}, {**good, "rate": "0.0004"}]:
            with self.subTest(body=body):
                self.refused(400, "POST", url, body)

    def test_patch(self):
        cost = self.abroad()
        url = f"{self.url}/costs/{cost}"
        self.ok("PATCH", url, {"description": "Hut 2"}, who=self.ann)
        self.assertEqual(self.listed()[cost]["amount_pence"], 1365)
        self.refused(400, "PATCH", url, {"rate": "1"}, who=self.ann)
        self.refused(400, "PATCH", url, {"amount": 5, "currency": "HNL"}, who=self.ann)
        self.ok("PATCH", url, {"foreign_amount": "100", "currency": "HNL", "rate": "0.03"}, who=self.ann)
        self.assertEqual(self.listed()[cost]["amount_pence"], 300)
        self.ok("PATCH", url, {"amount": "7"}, who=self.ann)
        got = self.listed()[cost]
        self.assertEqual((got["amount_pence"], got["foreign_amount"], got["currency"], got["rate"]),
                         (700, None, None, None))

    def test_export_has_only_pence(self):
        self.abroad()
        self.cost("30", self.ann)
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        data = self.ok("GET", "/export")
        settled = data["ledgers"][str(self.walk)]["settled"]
        for payment in settled["payments"]:
            self.assertNotIn("amount", payment)
        self.assertEqual(data["ledgers"][str(self.walk)]["costs"][0]["currency"], "KGS")
        self.assertIn("amount", self.settlement()["payments"][0])


class ClubRateTest(CostTest):
    config = {"exchange_rates": {"KGS": 0.0091, "HNL": 0.00001}}

    def abroad(self, **extra):
        body = {"description": "Hut", "foreign_amount": "1500", "currency": "kgs", **extra}
        return self.ok("POST", f"{self.url}/costs", body, who=self.ann)["id"]

    def got(self, cost):
        found = {c["id"]: c for c in self.ok("GET", f"{self.url}/costs")["costs"]}[cost]
        return found["amount_pence"], found["currency"], found["rate"]

    def set_rates(self, rates):
        (self.data / "config.json").write_text(json.dumps({"exchange_rates": rates}))
        self.open()

    def test_rates_are_listed_as_text_to_anyone_logged_in(self):
        self.assertEqual(self.ok("GET", "/rates", who=self.cat),
                         {"rates": {"KGS": "0.0091", "HNL": "0.00001"}})
        self.refused(401, "GET", "/rates", who=None)

    def test_club_rate_fills_in_and_a_given_rate_wins(self):
        self.assertEqual(self.got(self.abroad()), (1365, "KGS", "0.0091"))
        self.assertEqual(self.got(self.abroad(rate=None)), (1365, "KGS", "0.0091"))
        self.assertEqual(self.got(self.abroad(rate="0.02")), (3000, "KGS", "0.02"))

    def test_no_club_rate_is_refused(self):
        body = {"description": "x", "foreign_amount": "10", "currency": "EUR"}
        self.assertIn("EUR", self.refused(400, "POST", f"{self.url}/costs", body))

    def test_a_recorded_cost_keeps_its_rate(self):
        cost = self.abroad()
        self.set_rates({"KGS": 0.02, "HNL": 0.03})
        self.assertEqual(self.got(cost), (1365, "KGS", "0.0091"))
        url = f"{self.url}/costs/{cost}"
        self.ok("PATCH", url, {"foreign_amount": "3000", "currency": "KGS"}, who=self.ann)
        self.assertEqual(self.got(cost), (2730, "KGS", "0.0091"))
        self.ok("PATCH", url, {"foreign_amount": "100", "currency": "HNL"}, who=self.ann)
        self.assertEqual(self.got(cost), (300, "HNL", "0.03"))

    def test_an_enormous_club_rate_is_refused_not_a_crash(self):
        self.set_rates({"KGS": 1e300})
        self.refused(400, "POST", f"{self.url}/costs",
                     {"description": "x", "foreign_amount": "10", "currency": "KGS"})


class RateSettingTest(ClubTest):
    def test_default_is_empty(self):
        self.assertEqual(self.ok("GET", "/rates"), {"rates": {}})

    def test_bad_setting_stops_the_server_with_one_line(self):
        for bad in ['null', '[]', '"KGS"', '{"kgs": 1}', '{"KGSX": 1}', '{"KGS": 0}', '{"KGS": -1}',
                    '{"KGS": "0.01"}', '{"KGS": true}', '{"KGS": NaN}', '{"KGS": Infinity}']:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text('{"exchange_rates": %s}' % bad)
                with self.assertRaises(StartupProblem) as stopped:
                    self.open()
                self.assertNotIn("\n", str(stopped.exception))


class CategoryTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}/costs"

    def add(self, amount, **extra):
        return self.ok("POST", self.url, {"description": "x", "amount": amount, **extra})["id"]

    def categories(self):
        return [c["category"] for c in self.ok("GET", self.url)["costs"]]

    def test_set_change_and_clear(self):
        cost = self.add(1)
        self.add(2, category="beds")
        self.add(3, category=None)
        self.assertEqual(self.categories(), [None, "beds", None])
        self.ok("PATCH", f"{self.url}/{cost}", {"category": "travel"})
        self.ok("PATCH", f"{self.url}/{cost}", {"description": "Bus"})
        self.assertEqual(self.categories(), ["travel", "beds", None])
        self.ok("PATCH", f"{self.url}/{cost}", {"category": None})
        self.assertEqual(self.categories(), [None, "beds", None])
        log = self.ok("GET", f"{self.url}/log")["log"]
        self.assertEqual((log[-1]["before"]["category"], log[-1]["after"]["category"]), ("travel", None))

    def test_unknown_category_is_refused_and_changes_nothing(self):
        cost = self.add(1, category="food")
        before = self.ok("GET", self.url)
        for bad in ["drink", "Food", "", "uncategorised", 1, True, ["food"], {}]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", self.url, {"description": "x", "amount": 1, "category": bad})
                self.refused(400, "PATCH", f"{self.url}/{cost}", {"description": "y", "category": bad})
        self.assertEqual(self.ok("GET", self.url), before)
        for query in ["drink", "", "uncategorised"]:
            with self.subTest(query=query):
                self.refused(400, "GET", f"{self.url}?category={query}")

    def test_totals_and_filter(self):
        self.assertEqual(self.ok("GET", self.url)["category_totals_pence"], {})
        for amount, category in [(1, "food"), (2, "food"), (4, "travel"), (8, None)]:
            self.add(amount, category=category)
        totals = {"food": 300, "travel": 400, "uncategorised": 800}
        every = self.ok("GET", self.url)
        self.assertEqual((every["total_pence"], every["category_totals_pence"]), (1500, totals))
        food = self.ok("GET", f"{self.url}?category=food")
        self.assertEqual((food["total_pence"], len(food["costs"]), food["category_totals_pence"]),
                         (300, 2, totals))
        beds = self.ok("GET", f"{self.url}?category=beds")
        self.assertEqual((beds["total_pence"], beds["costs"]), (0, []))

    def test_export_carries_category_and_older_exports_load(self):
        self.add(1, category="other")
        data = self.ok("GET", "/export")
        cost = data["ledgers"][str(self.walk)]["costs"][0]
        self.assertEqual(cost["category"], "other")
        for expected in ["other", None]:
            if expected is None:
                del cost["category"]
                for entry in data["ledgers"][str(self.walk)]["log"]:
                    del entry["after"]["category"]
            source = self.data / f"export-{expected}.json"
            source.write_text(json.dumps(data))
            fresh = self.data / f"fresh-{expected}"
            fresh.mkdir()
            old, self.data = self.data, fresh
            self.set_time(NOW)
            self.open(IMPORT_FILE=str(source))
            self.assertEqual(self.categories(), [expected])
            self.data = old


class LateDropOutFreeTest(ClubTest):
    config = {"late_dropout_pays": False}

    def test_late_drop_out_pays_nothing(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        self.join(walk, ann)
        self.join(walk, bob)
        self.ok("POST", f"/trips/{walk}/costs", {"description": "x", "amount": 10}, who=ann)
        self.set_time(LATE)
        self.leave(walk, bob)
        self.refused(403, "GET", f"/trips/{walk}/costs", who=bob)


class SwappedRulesTest(ClubTest):
    def test_splitter_can_be_swapped_and_must_be_exact(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        (Path(folder.name) / "club_test_splitter.py").write_text(
            "def split(amount, people):\n    return [amount] + [0] * (len(people) - 1)\n")
        sys.path.insert(0, folder.name)
        self.addCleanup(sys.path.remove, folder.name)
        self.addCleanup(sys.modules.pop, "club_test_splitter", None)
        self.open(COST_SPLITTER="club_test_splitter")
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        self.join(walk, ann)
        self.join(walk, bob)
        self.ok("POST", f"/trips/{walk}/costs", {"description": "x", "amount": 10}, who=bob)
        shares = self.ok("GET", f"/trips/{walk}/settlement")["shares"]
        self.assertEqual([s["owes_pence"] for s in shares], [1000, 0])

    def test_module_that_cannot_be_loaded_stops_the_start(self):
        for name in ("COST_SPLITTER", "SETTLEMENT_PLANNER", "MAIL_SENDER"):
            with self.subTest(name=name), self.assertRaises(StartupProblem):
                self.open(**{name: "no_such_module_here"})


if __name__ == "__main__":
    unittest.main()
