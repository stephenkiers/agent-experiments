"""Ticket 10: the shopping receipt becomes a cost."""

import unittest

from support import AFTER, ClubTest


class ShoppingCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        for who in (self.ann, self.bob):
            self.join(self.walk, who)
        self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner", "shopper": self.ann,
                                                      "ingredients": [{"item": "rice", "per_person": 100, "unit": "g"}]})

    def done(self, body=None, who=None):
        return self.call("POST", f"/trips/{self.walk}/shopping/done", body or {}, who=who or self.ann)

    def costs(self):
        return self.ok("GET", f"/trips/{self.walk}/costs")["costs"]

    def test_without_an_amount_no_cost(self):
        self.assertEqual(self.done(), (200, {}))
        self.assertEqual(self.costs(), [])

    def test_with_an_amount_a_cost_paid_by_the_caller(self):
        got, reply = self.done({"amount": "23.50"})
        self.assertEqual(got, 200)
        cost = self.costs()[0]
        self.assertEqual(reply, {"cost_id": cost["id"]})
        self.assertEqual((cost["description"], cost["amount_pence"], cost["paid_by"]), ("Shopping", 2350, self.ann))
        log = self.ok("GET", f"/trips/{self.walk}/costs/log")["log"]
        self.assertEqual(log[0]["action"], "added")
        settled = self.ok("GET", f"/trips/{self.walk}/settlement")
        self.assertEqual(settled["total_pence"], 2350)

    def test_again_changes_the_same_cost(self):
        first = self.done({"amount": "20"})[1]["cost_id"]
        second = self.done({"amount": "£25.25"})[1]["cost_id"]
        self.assertEqual(first, second)
        self.assertEqual([(c["id"], c["amount_pence"]) for c in self.costs()], [(first, 2525)])
        self.assertEqual([e["action"] for e in self.ok("GET", f"/trips/{self.walk}/costs/log")["log"]],
                         ["added", "changed"])
        got, reply = self.done({"amount": "30"}, who=1)     # an organiser may also do it
        self.assertEqual((got, reply["cost_id"]), (200, first))
        self.assertEqual(self.costs()[0]["amount_pence"], 3000)

    def test_a_deleted_cost_is_made_again(self):
        first = self.done({"amount": "20"})[1]["cost_id"]
        self.ok("DELETE", f"/trips/{self.walk}/costs/{first}")
        second = self.done({"amount": "21"})[1]["cost_id"]
        self.assertNotEqual(first, second)
        self.assertEqual([c["amount_pence"] for c in self.costs()], [2100])

    def test_bad_amount_refuses_and_does_not_mark_done(self):
        for amount in ("abc", "12.505", "-3", "0", True, [1]):
            with self.subTest(amount=amount):
                got, reply = self.done({"amount": amount})
                self.assertEqual(got, 400, reply)
                self.assertTrue(reply["message"])
        self.assertEqual(self.costs(), [])
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}/shopping", who=self.ann)["shopped"])

    def test_settled_accounts_refuse_and_do_not_mark_done(self):
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": "5"})
        self.at(AFTER)
        self.ok("POST", f"/trips/{self.walk}/settle")
        got, reply = self.done({"amount": "10"})
        self.assertEqual(got, 409)
        self.assertTrue(reply["message"])
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}/shopping", who=self.ann)["shopped"])

    def test_only_shoppers_and_organisers(self):
        self.assertEqual(self.done({"amount": "5"}, who=self.bob)[0], 403)
        self.assertEqual(self.costs(), [])


if __name__ == "__main__":
    unittest.main()
