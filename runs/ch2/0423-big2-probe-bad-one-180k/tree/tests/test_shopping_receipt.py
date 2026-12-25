"""The shopping receipt goes into the costs."""

import unittest

from support import ClubTest


class ReceiptTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "shopper": self.ann})["id"]

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def test_without_an_amount_no_cost(self):
        self.assertEqual(self.ok("POST", f"{self.url}/shopping/done", {}, who=self.ann), {})
        self.assertEqual(self.costs(), [])

    def test_amount_records_a_cost_paid_by_the_caller(self):
        reply = self.ok("POST", f"{self.url}/shopping/done", {"amount": "23.50"}, who=self.ann)
        costs = self.costs()
        self.assertEqual([c["id"] for c in costs], [reply["cost_id"]])
        self.assertEqual((costs[0]["description"], costs[0]["amount_pence"], costs[0]["paid_by"]),
                         ("Shopping", 2350, self.ann))
        self.assertTrue(any(line["cost_id"] == reply["cost_id"] for line in self.ok("GET", f"{self.url}/costs/log")["log"]))

    def test_again_changes_the_same_cost_until_it_is_deleted(self):
        first = self.ok("POST", f"{self.url}/shopping/done", {"amount": "10"}, who=self.ann)["cost_id"]
        again = self.ok("POST", f"{self.url}/shopping/done", {"amount": "12.00"}, who=1)["cost_id"]
        self.assertEqual(again, first)
        self.assertEqual([(c["id"], c["amount_pence"], c["paid_by"]) for c in self.costs()], [(first, 1200, self.ann)])
        self.ok("POST", f"{self.url}/shopping/done", {}, who=self.ann)
        self.assertEqual(len(self.costs()), 1)
        self.ok("DELETE", f"{self.url}/costs/{first}")
        new = self.ok("POST", f"{self.url}/shopping/done", {"amount": "5"}, who=self.ann)["cost_id"]
        self.assertNotEqual(new, first)
        self.assertEqual([c["id"] for c in self.costs()], [new])

    def test_bad_amount_refused_and_shopping_not_done(self):
        for bad in ("abc", "0", None, -3):
            self.refused(400, "POST", f"{self.url}/shopping/done", {"amount": bad}, who=self.ann)
        self.assertFalse(self.ok("GET", f"{self.url}/shopping", who=self.ann)["shopped"])

    def test_settled_accounts_refuse_and_shopping_not_done(self):
        self.at("2027-05-02T12:00:00Z")
        self.ok("POST", f"{self.url}/settle")
        self.refused(409, "POST", f"{self.url}/shopping/done", {"amount": "5"}, who=1)
        self.assertFalse(self.ok("GET", f"{self.url}/shopping", who=self.ann)["shopped"])


if __name__ == "__main__":
    unittest.main()
