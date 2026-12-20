"""The shopping receipt goes into the costs when the shopping is marked done."""

import unittest

from support import AFTER, ClubTest


class ShoppingCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {
            "name": "Stew", "kind": "dinner", "shopper": self.ann,
            "ingredients": [{"item": "beef", "per_person": 100, "unit": "g"}]})["id"]

    def done(self, body, who=None):
        return self.ok("POST", f"{self.url}/shopping/done", body, who=who or self.ann)

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def shopped(self):
        return self.ok("GET", f"{self.url}/shopping")["shopped"]

    def test_without_an_amount_no_cost_is_recorded(self):
        self.assertEqual(self.done({}), {})
        self.assertEqual(self.costs(), [])
        self.assertTrue(self.shopped())

    def test_amount_is_recorded_as_a_cost_paid_by_the_caller(self):
        cost_id = self.done({"amount": "£12.50"})["cost_id"]
        [cost] = self.costs()
        self.assertEqual((cost["id"], cost["description"], cost["amount_pence"], cost["paid_by"]),
                         (cost_id, "Shopping", 1250, self.ann))
        shares = self.ok("GET", f"{self.url}/settlement")["shares"]
        self.assertEqual({s["member_id"]: s["balance_pence"] for s in shares},
                         {self.ann: 625, self.bob: -625})

    def test_again_changes_the_same_cost(self):
        first = self.done({"amount": "10"})
        self.done({})
        self.assertEqual(self.done({"amount": "11"}, who=1), first)
        [cost] = self.costs()
        self.assertEqual((cost["amount_pence"], cost["paid_by"]), (1100, self.ann))
        log = self.ok("GET", f"{self.url}/costs/log")["log"]
        self.assertEqual([entry["action"] for entry in log], ["added", "changed"])

    def test_again_after_a_restart_changes_the_same_cost(self):
        first = self.done({"amount": "10"})
        self.open()
        self.assertEqual(self.done({"amount": "11"}), first)
        self.assertEqual(len(self.costs()), 1)

    def test_a_deleted_cost_is_replaced(self):
        first = self.done({"amount": "10"})["cost_id"]
        self.ok("DELETE", f"{self.url}/costs/{first}")
        second = self.done({"amount": "11"})["cost_id"]
        self.assertNotEqual(first, second)
        self.assertEqual([cost["id"] for cost in self.costs()], [second])

    def test_bad_amount_leaves_the_shopping_not_done(self):
        for amount in ["", "abc", "0", "1.234", -1, True]:
            with self.subTest(amount=amount):
                self.refused(400, "POST", f"{self.url}/shopping/done", {"amount": amount}, who=self.ann)
        self.assertFalse(self.shopped())
        self.assertEqual(self.costs(), [])

    def test_settled_accounts_leave_the_shopping_not_done(self):
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.refused(409, "POST", f"{self.url}/shopping/done", {"amount": "10"}, who=self.ann)
        self.assertFalse(self.shopped())
        self.assertEqual(self.costs(), [])


if __name__ == "__main__":
    unittest.main()
