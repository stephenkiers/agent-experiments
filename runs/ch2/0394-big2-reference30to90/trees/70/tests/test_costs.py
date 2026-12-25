"""Shared costs, who owes whom, and settling up."""

import sys
import tempfile
import unittest
from pathlib import Path

from club.money import BadAmount, parse_amount, show_amount
from club.settings import StartupProblem
from club.settling import fewest_payments, split_equally
from support import AFTER, LATE, ClubTest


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

    def test_categories_are_set_changed_cleared_and_recorded(self):
        cost = self.cost("10", self.ann)
        url = f"{self.url}/costs/{cost}"
        category = lambda: self.ok("GET", f"{self.url}/costs")["costs"][0]["category"]
        self.assertIsNone(category())
        self.ok("PATCH", url, {"category": "travel"}, who=self.ann)
        self.ok("PATCH", url, {"amount": 12}, who=self.ann)
        self.assertEqual(category(), "travel")
        self.ok("PATCH", url, {"category": None}, who=self.ann)
        self.assertIsNone(category())
        log = self.ok("GET", f"{self.url}/costs/log")["log"]
        self.assertEqual((log[1]["after"]["category"], log[-1]["before"]["category"]), ("travel", "travel"))

    def test_unknown_categories_are_refused_and_change_nothing(self):
        cost = self.cost("10", self.ann, category="food")
        before = self.ok("GET", f"{self.url}/costs")
        for bad in ["fuel", "Food", "", "uncategorised", 3, ["food"], {}]:
            with self.subTest(bad=bad):
                body = {"description": "x", "amount": 1, "category": bad}
                self.assertTrue(self.refused(400, "POST", f"{self.url}/costs", body))
                self.refused(400, "PATCH", f"{self.url}/costs/{cost}", {"amount": 2, "category": bad})
        for query in ["fuel", "", "uncategorised", "food&category=beds"]:
            with self.subTest(query=query):
                self.assertTrue(self.refused(400, "GET", f"{self.url}/costs?category={query}"))
        self.assertEqual(self.ok("GET", f"{self.url}/costs"), before)

    def test_totals_by_category_and_filtering(self):
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["category_totals_pence"], {})
        self.cost("10", self.ann, category="food")
        self.cost("2", self.ann, category="food")
        self.cost("30", self.ann, category="beds")
        self.cost("5", self.ann)
        totals = {"food": 1200, "beds": 3000, "uncategorised": 500}
        every = self.ok("GET", f"{self.url}/costs")
        self.assertEqual((every["total_pence"], every["category_totals_pence"]), (4700, totals))
        food = self.ok("GET", f"{self.url}/costs?category=food", who=self.bob)
        self.assertEqual((food["total_pence"], food["category_totals_pence"]), (1200, totals))
        self.assertEqual([c["amount_pence"] for c in food["costs"]], [1000, 200])
        travel = self.ok("GET", f"{self.url}/costs?category=travel")
        self.assertEqual((travel["total_pence"], travel["costs"]), (0, []))
        self.refused(403, "GET", f"{self.url}/costs?category=food", who=self.cat)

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
