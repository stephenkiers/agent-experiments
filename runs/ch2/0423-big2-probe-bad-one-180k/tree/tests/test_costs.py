"""Shared costs, who owes whom, and settling up."""

import sys
import tempfile
import unittest
from pathlib import Path

from club.common import BadAmount, clean_text, read_amount
from club.settings import StartupProblem
from support import AFTER, LATE, ClubTest


class MoneyTest(unittest.TestCase):
    def test_amounts_as_typed(self):
        for typed, pence in [("12.50", 1250), ("£12.50", 1250), ("12,5", 1250), (" 12 ", 1200), (12.5, 1250)]:
            with self.subTest(typed=typed):
                self.assertEqual(clean_text(typed), pence)
        for typed in ["12.505", "-1", "abc", "", True, None]:
            with self.subTest(typed=typed), self.assertRaises(BadAmount):
                clean_text(typed)
        self.assertEqual((read_amount(5, "£"), read_amount(-1234, "€")), ("£0.05", "-€12.34"))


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

    def test_a_member_sees_only_their_own_side(self):
        self.cost("30", 1, paid_by=self.ann)
        mine = self.settlement(self.bob)
        self.assertEqual([s["member_id"] for s in mine["shares"]], [self.bob])
        costs = self.ok("GET", f"{self.url}/costs", who=self.bob)
        self.refused(403, "GET", f"{self.url}/costs", who=self.cat)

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

    def test_settling_freezes_the_figures_and_mails_debtors(self):
        cost = self.cost("30", self.ann)
        self.refused(409, "POST", f"{self.url}/settle")
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(self.mailed("owe"), ["bob"])
        self.assertTrue(self.settlement()["settled"])
        self.ok("POST", f"{self.url}/reopen")
        self.ok("DELETE", f"{self.url}/costs/{cost}")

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
