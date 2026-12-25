from support import ClubTest


class ShoppingReceipt(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.meal = self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner", "shopper": self.ann})["id"]
        self.done = f"/trips/{self.walk}/shopping/done"

    def costs(self):
        return self.ok("GET", f"/trips/{self.walk}/costs")["costs"]

    def test_no_amount_no_cost(self):
        self.assertEqual(self.ok("POST", self.done, {}, who=self.ann), {})
        self.assertEqual(self.costs(), [])

    def test_amount_makes_one_cost_and_updates_it(self):
        r = self.ok("POST", self.done, {"amount": "42.50"}, who=self.ann)
        self.assertEqual([(c["id"], c["description"], c["amount_pence"], c["paid_by"]) for c in self.costs()],
                         [(r["cost_id"], "Shopping", 4250, self.ann)])
        r2 = self.ok("POST", self.done, {"amount": "40"}, who=self.ann)
        self.assertEqual(r2, r)
        self.assertEqual([c["amount_pence"] for c in self.costs()], [4000])
        log = self.ok("GET", f"/trips/{self.walk}/costs/log")["log"]
        self.assertEqual([e["action"] for e in log], ["added", "changed"])
        self.ok("DELETE", f"/trips/{self.walk}/costs/{r['cost_id']}")
        r3 = self.ok("POST", self.done, {"amount": "5"}, who=self.ann)
        self.assertNotEqual(r3["cost_id"], r["cost_id"])
        self.assertEqual([c["amount_pence"] for c in self.costs()], [500])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/settlement")["total_pence"], 500)

    def test_refusals_leave_shopping_undone(self):
        self.refused(400, "POST", self.done, {"amount": "abc"}, who=self.ann)
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}/shopping")["shopped"])
        self.at("2027-05-02T08:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/settle", {})
        self.refused(409, "POST", self.done, {"amount": "5"}, who=self.ann)
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}/shopping")["shopped"])
        self.ok("POST", self.done, {}, who=self.ann)
