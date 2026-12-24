"""The shopping receipt becomes a cost."""

from support import ClubTest


class ShoppingReceiptTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        meal = self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner", "ingredients": [
            {"item": "beans", "per_person": 80, "unit": "g"}]})["id"]
        self.ok("POST", f"/trips/{self.walk}/meals/{meal}/volunteer", {"role": "shopper"}, who=self.ann)
        self.done = f"/trips/{self.walk}/shopping/done"

    def costs(self):
        return self.ok("GET", f"/trips/{self.walk}/costs")["costs"]

    def test_amount_records_a_cost_paid_by_the_caller(self):
        reply = self.ok("POST", self.done, {"amount": "23.40"}, who=self.ann)
        [cost] = self.costs()
        self.assertEqual(reply, {"cost_id": cost["id"]})
        self.assertEqual((cost["description"], cost["amount_pence"], cost["paid_by"]), ("Shopping", 2340, self.ann))
        shares = self.ok("GET", f"/trips/{self.walk}/settlement")["shares"]
        self.assertEqual({s["member_id"]: s["owes_pence"] for s in shares}, {self.ann: 1170, self.bob: 1170})

    def test_without_amount_nothing_is_recorded(self):
        self.assertEqual(self.ok("POST", self.done, {}, who=self.ann), {})
        self.assertEqual(self.costs(), [])

    def test_again_changes_the_same_cost_and_a_deleted_one_is_made_again(self):
        first = self.ok("POST", self.done, {"amount": 10}, who=self.ann)["cost_id"]
        again = self.ok("POST", self.done, {"amount": 12}, who=self.ann)["cost_id"]
        self.assertEqual(first, again)
        self.assertEqual([c["amount_pence"] for c in self.costs()], [1200])
        self.ok("POST", self.done, {}, who=self.ann)
        self.assertEqual(len(self.costs()), 1)
        self.ok("DELETE", f"/trips/{self.walk}/costs/{first}")
        new = self.ok("POST", self.done, {"amount": 5}, who=self.ann)["cost_id"]
        self.assertNotEqual(new, first)
        self.assertEqual([c["amount_pence"] for c in self.costs()], [500])

    def test_bad_amount_or_settled_accounts_leave_the_shopping_undone(self):
        for bad in ["abc", "0", -1, None, True, "1.234"]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", self.done, {"amount": bad}, who=self.ann)
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}/shopping", who=self.ann)["shopped"])
        self.assertEqual(self.costs(), [])
        self.at("2027-05-02T12:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/settle")
        self.refused(409, "POST", self.done, {"amount": 5}, who=self.ann)
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}/shopping", who=self.ann)["shopped"])

    def test_who_may_mark_it(self):
        self.refused(403, "POST", self.done, {"amount": 5}, who=self.bob)
