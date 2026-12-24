"""Change 10: the shopping receipt goes into the costs."""

from support import AFTER, ClubTest


class ShoppingCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "ingredients": [
            {"item": "beans", "per_person": 80, "unit": "g"}]})["id"]
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"shopper": self.ann})

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")

    def test_without_an_amount_nothing_changes(self):
        self.assertEqual(self.ok("POST", f"{self.url}/shopping/done", who=self.ann), {})
        self.assertEqual(self.costs()["costs"], [])
        self.assertTrue(self.ok("GET", f"{self.url}/shopping")["shopped"])

    def test_amount_makes_a_cost_paid_by_the_caller(self):
        reply = self.ok("POST", f"{self.url}/shopping/done", {"amount": "23.40"}, who=self.ann)
        costs = self.costs()["costs"]
        self.assertEqual(reply, {"cost_id": costs[0]["id"]})
        self.assertEqual((costs[0]["description"], costs[0]["amount_pence"], costs[0]["paid_by"]),
                         ("Shopping", 2340, self.ann))
        log = self.ok("GET", f"{self.url}/costs/log")["log"]
        self.assertEqual([entry["action"] for entry in log], ["added"])
        balances = {s["member_id"]: s["balance_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}
        self.assertEqual(balances, {self.ann: 1170, self.bob: -1170})

    def test_organiser_may_record_it_too(self):
        reply = self.ok("POST", f"{self.url}/shopping/done", {"amount": 5})
        self.assertEqual(self.costs()["costs"][0]["paid_by"], 1)
        self.assertIn("cost_id", reply)

    def test_doing_it_again_changes_the_same_cost(self):
        first = self.ok("POST", f"{self.url}/shopping/done", {"amount": "10"}, who=self.ann)["cost_id"]
        second = self.ok("POST", f"{self.url}/shopping/done", {"amount": "12.50"}, who=1)["cost_id"]
        self.assertEqual(first, second)
        costs = self.costs()["costs"]
        self.assertEqual((len(costs), costs[0]["amount_pence"], costs[0]["paid_by"]), (1, 1250, self.ann))
        log = self.ok("GET", f"{self.url}/costs/log")["log"]
        self.assertEqual([entry["action"] for entry in log], ["added", "changed"])
        self.ok("POST", f"{self.url}/shopping/done", who=self.ann)
        self.assertEqual(self.costs()["costs"][0]["amount_pence"], 1250)

    def test_a_deleted_shopping_cost_is_made_again(self):
        first = self.ok("POST", f"{self.url}/shopping/done", {"amount": "10"}, who=self.ann)["cost_id"]
        self.ok("DELETE", f"{self.url}/costs/{first}")
        second = self.ok("POST", f"{self.url}/shopping/done", {"amount": "11"}, who=self.ann)["cost_id"]
        self.assertNotEqual(first, second)
        self.assertEqual([c["amount_pence"] for c in self.costs()["costs"]], [1100])

    def test_bad_amounts_and_settled_accounts_refuse_everything(self):
        for bad in ["abc", "-4", "0", "1.234", True, []]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "POST", f"{self.url}/shopping/done", {"amount": bad}, who=self.ann))
        self.assertFalse(self.ok("GET", f"{self.url}/shopping")["shopped"])
        self.assertEqual(self.costs()["costs"], [])
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.assertTrue(self.refused(409, "POST", f"{self.url}/shopping/done", {"amount": "5"}, who=self.ann))
        self.assertFalse(self.ok("GET", f"{self.url}/shopping")["shopped"])

    def test_others_still_cannot_mark_it(self):
        self.refused(403, "POST", f"{self.url}/shopping/done", {"amount": "5"}, who=self.bob)
