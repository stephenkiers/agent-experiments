"""Change 10: the shopping receipt goes into the costs."""

from support import ClubTest


class ShoppingReceiptTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "ingredients": [
            {"item": "beef", "per_person": 100, "unit": "g"}]})["id"]
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"shopper": self.ann})

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def test_without_an_amount_nothing_is_recorded(self):
        self.assertEqual(self.ok("POST", f"{self.url}/shopping/done", {}, who=self.ann), {})
        self.assertEqual(self.costs(), [])
        self.assertTrue(self.ok("GET", f"{self.url}/shopping")["shopped"])

    def test_with_an_amount_a_cost_is_paid_by_the_caller(self):
        reply = self.ok("POST", f"{self.url}/shopping/done", {"amount": "£23.40"}, who=self.ann)
        [cost] = self.costs()
        self.assertEqual(reply, {"cost_id": cost["id"]})
        self.assertEqual((cost["description"], cost["amount_pence"], cost["paid_by"]), ("Shopping", 2340, self.ann))
        self.assertTrue(self.ok("GET", f"{self.url}/shopping")["shopped"])
        self.assertEqual(self.ok("GET", f"{self.url}/costs/log")["log"][0]["action"], "added")
        shares = {s["member_id"]: s["balance_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}
        self.assertEqual(shares, {self.ann: 1170, self.bob: -1170})

    def test_an_organiser_may_do_it_too(self):
        reply = self.ok("POST", f"{self.url}/shopping/done", {"amount": 10})
        self.assertEqual(self.costs()[0]["paid_by"], 1)
        self.assertEqual(reply["cost_id"], self.costs()[0]["id"])

    def test_doing_it_again_changes_the_same_cost(self):
        first = self.ok("POST", f"{self.url}/shopping/done", {"amount": "10"}, who=self.ann)["cost_id"]
        again = self.ok("POST", f"{self.url}/shopping/done", {"amount": "12.50"}, who=self.ann)["cost_id"]
        self.assertEqual(first, again)
        self.assertEqual([c["amount_pence"] for c in self.costs()], [1250])
        self.ok("POST", f"{self.url}/shopping/done", {}, who=self.ann)               # no amount: link kept
        self.assertEqual(self.ok("POST", f"{self.url}/shopping/done", {"amount": "3"}, who=self.ann)["cost_id"], first)
        self.assertEqual([c["amount_pence"] for c in self.costs()], [300])
        actions = [entry["action"] for entry in self.ok("GET", f"{self.url}/costs/log")["log"]]
        self.assertEqual(actions, ["added", "changed", "changed"])

    def test_a_deleted_cost_is_made_again_new(self):
        first = self.ok("POST", f"{self.url}/shopping/done", {"amount": "10"}, who=self.ann)["cost_id"]
        self.ok("DELETE", f"{self.url}/costs/{first}")
        second = self.ok("POST", f"{self.url}/shopping/done", {"amount": "11"}, who=self.ann)["cost_id"]
        self.assertNotEqual(first, second)
        self.assertEqual([c["amount_pence"] for c in self.costs()], [1100])

    def test_a_bad_amount_or_settled_accounts_stop_it_all(self):
        for bad in ["abc", "0", -3, "1.234", True, [1]]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", f"{self.url}/shopping/done", {"amount": bad}, who=self.ann)
        self.assertFalse(self.ok("GET", f"{self.url}/shopping")["shopped"])
        self.assertEqual(self.costs(), [])
        self.refused(400, "POST", f"{self.url}/shopping/done", {"amount": "5", "bought": "lots"}, who=self.ann)
        self.assertEqual(self.costs(), [])
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle")
        self.refused(409, "POST", f"{self.url}/shopping/done", {"amount": "5"}, who=self.ann)
        self.assertFalse(self.ok("GET", f"{self.url}/shopping")["shopped"])
        self.ok("POST", f"{self.url}/shopping/done", {}, who=self.ann)   # no amount: as it always was

    def test_others_may_not(self):
        self.refused(403, "POST", f"{self.url}/shopping/done", {"amount": "5"}, who=self.bob)
