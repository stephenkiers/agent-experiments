"""Shared costs, who owes whom, and settling up."""

import sys
import tempfile
import unittest
from pathlib import Path

from club.records import BadAmount, parse_pounds, amount_as_float
from club.settings import StartupProblem
from club.office import LegacyCostSettler, greedy_payments, split_by_weight
from club.records import ClubRecord
from support import AFTER, LATE, ClubTest


class MoneyTest(unittest.TestCase):
    def test_amounts_as_typed(self):
        for typed, pence in [("12.50", 1250), ("£12.50", 1250), ("12,5", 1250), (" 12 ", 1200), (12.5, 1250)]:
            with self.subTest(typed=typed):
                self.assertEqual(parse_pounds(typed), pence)
        for typed in ["12.505", "-1", "abc", "", True, None]:
            with self.subTest(typed=typed), self.assertRaises(BadAmount):
                parse_pounds(typed)
        self.assertEqual((amount_as_float(5, "£"), amount_as_float(-1234, "€")), ("£0.05", "-€12.34"))

    def test_split_gives_odd_pennies_to_the_first(self):
        self.assertEqual(split_by_weight(100, [1, 2, 3]), [34, 33, 33])


class NightsTest(unittest.TestCase):
    def settler(self):
        settings = type("Settings", (), {"currency_symbol": "£", "late_dropout_pays": True})()
        return LegacyCostSettler(ClubRecord(), settings)

    def test_shares_by_nights_add_up(self):
        self.assertEqual(self.settler().split_by_nights(1000, {1: 2, 2: 1}), {1: 667, 2: 333})
        self.assertEqual(self.settler().split_by_nights(1000, {}), {})

    def test_biggest_debt_pays_first(self):
        shares = [{"member_id": 1, "balance_pence": 500}, {"member_id": 2, "balance_pence": -300},
                  {"member_id": 3, "balance_pence": -200}]
        payments = self.settler().pay_largest_first(shares)
        self.assertEqual([(p["from"], p["to"], p["amount"]) for p in payments], [(2, 1, "£3.00"), (3, 1, "£2.00")])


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
        self.assertEqual([(p["from"], p["to"], p["amount"]) for p in self.settlement()["payments"]],
                         [(self.bob, self.ann, "£20.00")])

    def test_a_member_sees_only_their_own_side(self):
        self.cost("30", 1, paid_by=self.ann)
        mine = self.settlement(self.bob)
        self.assertEqual(mine["payments"][0]["to_name"], "Ann L.")
        costs = self.ok("GET", f"{self.url}/costs", who=self.bob)
        self.refused(403, "GET", f"{self.url}/costs", who=self.cat)
        self.refused(403, "GET", f"{self.url}/settlement", who=self.cat)

    def test_changes_are_recorded(self):
        cost = self.cost("10", self.ann)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"amount": "12.34"}, who=self.ann)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"description": "Diesel"}, who=self.ann)
        self.ok("GET", f"{self.url}/costs")["total_pence"]
        self.ok("DELETE", f"{self.url}/costs/{cost}", who=self.ann)
        log = self.ok("GET", f"{self.url}/costs/log")["log"]
        self.assertEqual([entry["action"] for entry in log], ["added", "changed", "changed", "deleted"])
        self.refused(403, "GET", f"{self.url}/costs/log", who=self.ann)

    def test_settling_freezes_the_figures_and_mails_debtors(self):
        cost = self.cost("30", self.ann)
        self.refused(409, "POST", f"{self.url}/settle")
        self.set_time(AFTER)
        self.refused(403, "POST", f"{self.url}/settle", who=self.ann)
        self.ok("POST", f"{self.url}/settle")
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(self.mails("owe")[0]["subject"], "You owe £20.00 for Peak walk")
        self.refused(409, "POST", f"{self.url}/costs", {"description": "x", "amount": 1})
        self.refused(409, "DELETE", f"{self.url}/costs/{cost}")
        self.ok("POST", f"{self.url}/reopen")
        self.assertFalse(self.settlement()["settled"])
        self.ok("DELETE", f"{self.url}/costs/{cost}")

    def test_early_drop_out_does_not_share(self):
        self.cost("30", self.ann)
        self.leave(self.walk, self.bob)
        self.assertEqual(self.settlement()["payments"], [])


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

    def test_module_that_cannot_be_loaded_stops_the_start(self):
        for name in ("COST_SPLITTER", "SETTLEMENT_PLANNER", "MAIL_SENDER"):
            with self.subTest(name=name), self.assertRaises(StartupProblem):
                self.open(**{name: "no_such_module_here"})


if __name__ == "__main__":
    unittest.main()


class ForeignCostTest(ClubTest):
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

    def test_conversion_and_listing(self):
        cost_id = self.add(foreign_amount="1500", currency="kgs", rate="0.0091")
        cost = self.costs()[cost_id]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (1365, "1500.00", "KGS", "0.0091"))
        other = self.add(foreign_amount="25.50", currency="HNL", rate=0.03)
        self.assertEqual(self.costs()[other]["amount_pence"], 76)   # exactly 76.5 pence: the half goes down

    def test_half_penny_rounds_down(self):
        for foreign, rate, pence in [("3", "0.175", 52), ("3", "0.1751", 53), ("1", "0.015", 1), ("10", "0.0605", 60)]:
            with self.subTest(foreign=foreign, rate=rate):
                cost_id = self.add(foreign_amount=foreign, currency="HNL", rate=rate)
                self.assertEqual(self.costs()[cost_id]["amount_pence"], pence)

    def test_refused(self):
        trio = {"foreign_amount": "10", "currency": "KGS", "rate": "0.01"}
        bad = [{**trio, "amount": "5"}, {"foreign_amount": "10"}, {"foreign_amount": "10", "currency": "KGS"},
               {"currency": "KGS", "rate": "0.01"}, {**trio, "rate": 0}, {**trio, "rate": "-1"},
               {**trio, "rate": "abc"}, {**trio, "rate": True}, {**trio, "currency": "KG"},
               {**trio, "currency": "K1S"}, {**trio, "foreign_amount": "1.234"}, {**trio, "rate": "nan"},
               {**trio, "foreign_amount": "1", "rate": "0.001"}]
        for body in bad:
            with self.subTest(body=body):
                reply = self.refused(400, "POST", self.path, {"description": "Yurt", **body}, who=self.ann)
                self.assertTrue(reply)
        self.assertEqual(self.costs(), {})

    def test_patch(self):
        cost_id = self.add(foreign_amount="1500", currency="KGS", rate="0.0091")
        url = f"{self.path}/{cost_id}"
        for body in [{"amount": "5", "foreign_amount": "1", "currency": "KGS", "rate": "1"},
                     {"currency": "HNL"}, {"foreign_amount": "1", "rate": "1"}]:
            with self.subTest(body=body):
                self.refused(400, "PATCH", url, body, who=self.ann)
        self.ok("PATCH", url, {"description": "Tent"}, who=self.ann)
        self.assertEqual(self.costs()[cost_id]["amount_pence"], 1365)
        self.ok("PATCH", url, {"foreign_amount": "100", "currency": "hnl", "rate": 0.04}, who=self.ann)
        cost = self.costs()[cost_id]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (400, "100.00", "HNL", "0.04"))
        self.ok("PATCH", url, {"amount": "7.50"}, who=self.ann)
        cost = self.costs()[cost_id]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (750, None, None, None))

    def test_ordinary_cost_has_nulls(self):
        cost_id = self.add(amount="3.00")
        cost = self.costs()[cost_id]
        self.assertEqual((cost["foreign_amount"], cost["currency"], cost["rate"]), (None, None, None))

    def test_export_round_trip_and_old_export(self):
        cost_id = self.add(foreign_amount="1500", currency="KGS", rate="0.0091")
        exported = self.ok("GET", "/export")
        cost = exported["ledgers"][str(self.walk)]["costs"][0]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount_pence"], cost["currency"], cost["rate"]),
                         (1365, 150000, "KGS", "0.0091"))
        from club.records import ClubRecord
        again = ClubRecord.from_dict(exported)
        self.assertEqual(again.to_dict()["ledgers"], exported["ledgers"])
        for old in exported["ledgers"].values():
            for item in old["costs"]:
                for key in ("foreign_amount_pence", "currency", "rate"):
                    item.pop(key)
        loaded = ClubRecord.from_dict(exported).ledgers[self.walk].costs[0]
        self.assertEqual((loaded.amount_pence, loaded.foreign_amount_pence, loaded.currency), (1365, None, None))

    def test_nights_split_rounds_half_down(self):
        from club.records import round_pence
        from fractions import Fraction
        self.assertEqual([round_pence(Fraction(n, 2)) for n in (1, 3, 5, -1)], [0, 1, 2, -1])
        settler = LegacyCostSettler(ClubRecord(), None)
        # 5 pence over weights 1:1 -> 2.5 each: first person's half goes down, the last takes the rest
        self.assertEqual(settler.split_by_nights(5, {1: 1, 2: 1}), {1: 2, 2: 3})


class CostCategoryTest(CostTest):
    def test_default_is_none_and_totals(self):
        plain = self.cost("5", self.ann)
        self.cost("10", self.ann, category="food")
        self.cost("20", self.ann, category="travel")
        self.cost("1", self.ann, category="food")
        reply = self.ok("GET", f"{self.url}/costs")
        self.assertEqual([c["category"] for c in reply["costs"]], [None, "food", "travel", "food"])
        self.assertEqual(reply["category_totals_pence"], {"uncategorised": 500, "food": 1100, "travel": 2000})
        self.assertEqual(plain, reply["costs"][0]["id"])
        empty = self.ok("GET", f"/trips/{self.trip()}/costs")
        self.assertEqual(empty["category_totals_pence"], {})

    def test_bad_category_refused(self):
        for bad in ("fun", "Food", "", 3, ["food"]):
            with self.subTest(bad=bad):
                self.refused(400, "POST", f"{self.url}/costs",
                             {"description": "x", "amount": 1, "category": bad}, who=self.ann)
        cost = self.cost("5", self.ann, category="beds")
        self.refused(400, "PATCH", f"{self.url}/costs/{cost}", {"category": "fun", "amount": 9}, who=self.ann)
        shown = self.ok("GET", f"{self.url}/costs")["costs"][0]
        self.assertEqual((shown["category"], shown["amount_pence"]), ("beds", 500))

    def test_patch_sets_and_clears(self):
        cost = self.cost("5", self.ann)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"category": "other"}, who=self.ann)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"amount": "6"}, who=self.ann)
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"][0]["category"], "other")
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"category": None}, who=self.ann)
        self.assertIsNone(self.ok("GET", f"{self.url}/costs")["costs"][0]["category"])
        log = self.ok("GET", f"{self.url}/costs/log")["log"]
        self.assertEqual(log[1]["after"]["category"], "other")

    def test_filter(self):
        self.cost("10", self.ann, category="food")
        self.cost("20", self.ann, category="travel")
        self.cost("5", self.ann)
        reply = self.ok("GET", f"{self.url}/costs?category=food")
        self.assertEqual((len(reply["costs"]), reply["total_pence"]), (1, 1000))
        self.assertEqual(reply["category_totals_pence"], {"food": 1000, "travel": 2000, "uncategorised": 500})
        self.assertEqual(self.ok("GET", f"{self.url}/costs?category=beds")["costs"], [])
        self.refused(400, "GET", f"{self.url}/costs?category=fun")

    def test_export_carries_category_and_old_export_loads(self):
        from club.records import Cost
        self.cost("10", self.ann, category="food")
        exported = self.ok("GET", "/export")
        costs = next(iter(exported["ledgers"].values()))["costs"]
        self.assertEqual(costs[0]["category"], "food")
        del costs[0]["category"]
        self.assertIsNone(Cost.from_dict(costs[0]).category)
