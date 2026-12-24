"""The shopping receipt recorded as a cost when the shopping is marked done."""

import unittest

from support import AFTER, ClubTest


class ShoppingCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}"
        self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "shopper": self.ann,
                                              "ingredients": [{"item": "Beef", "per_person": 100, "unit": "g",
                                                               "allergens": []}]})

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def test_amount_records_a_cost_paid_by_the_shopper(self):
        reply = self.ok("POST", f"{self.url}/shopping/done", {"amount": "23.40"}, who=self.ann)
        costs = self.costs()
        self.assertEqual(len(costs), 1)
        self.assertEqual(costs[0]["id"], reply["cost_id"])
        self.assertEqual(costs[0]["description"], "Shopping")
        self.assertEqual(costs[0]["amount_pence"], 2340)
        self.assertEqual(costs[0]["paid_by"], self.ann)
        self.assertEqual(self.ok("GET", f"{self.url}/costs/log")["log"][0]["action"], "added")
        self.assertTrue(self.shopping_done())

    def shopping_done(self):
        return self.ok("GET", f"{self.url}/shopping")["shopped"]

    def test_without_amount_nothing_changes(self):
        self.assertEqual(self.ok("POST", f"{self.url}/shopping/done"), {})
        self.assertEqual(self.costs(), [])

    def test_again_changes_the_same_cost(self):
        first = self.ok("POST", f"{self.url}/shopping/done", {"amount": "10"}, who=self.ann)["cost_id"]
        second = self.ok("POST", f"{self.url}/shopping/done", {"amount": "12.50"})["cost_id"]
        self.assertEqual(first, second)
        self.assertEqual([c["amount_pence"] for c in self.costs()], [1250])
        # marking done again without an amount leaves it, and a later amount still finds it
        self.ok("POST", f"{self.url}/shopping/done")
        third = self.ok("POST", f"{self.url}/shopping/done", {"amount": "5"})["cost_id"]
        self.assertEqual(third, first)
        self.assertEqual(len(self.costs()), 1)
        actions = [entry["action"] for entry in self.ok("GET", f"{self.url}/costs/log")["log"]]
        self.assertEqual(actions, ["added", "changed", "changed"])

    def test_deleted_cost_is_made_again(self):
        first = self.ok("POST", f"{self.url}/shopping/done", {"amount": "10"})["cost_id"]
        self.ok("DELETE", f"{self.url}/costs/{first}")
        second = self.ok("POST", f"{self.url}/shopping/done", {"amount": "11"})["cost_id"]
        self.assertNotEqual(first, second)
        self.assertEqual([c["amount_pence"] for c in self.costs()], [1100])

    def test_bad_amount_is_refused_and_shopping_not_done(self):
        for amount in ["abc", "0", "-3", None, True]:
            with self.subTest(amount=amount):
                self.refused(400, "POST", f"{self.url}/shopping/done", {"amount": amount})
        self.assertFalse(self.shopping_done())
        self.assertEqual(self.costs(), [])

    def test_settled_accounts_refuse_and_shopping_not_done(self):
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.refused(409, "POST", f"{self.url}/shopping/done", {"amount": "10"})
        self.assertFalse(self.shopping_done())
        self.ok("POST", f"{self.url}/shopping/done")

    def test_others_are_still_refused(self):
        self.refused(403, "POST", f"{self.url}/shopping/done", {"amount": "10"}, who=self.bob)
        self.assertEqual(self.costs(), [])

    def test_the_cost_is_in_the_settlement(self):
        self.ok("POST", f"{self.url}/shopping/done", {"amount": "10"}, who=self.ann)
        self.assertIn("Shopping", str(self.ok("GET", f"{self.url}/costs")))
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["total_pence"], 1000)


if __name__ == "__main__":
    unittest.main()
