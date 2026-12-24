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
