from club.ledger import Cost
from support import ClubTest


class SharedBy(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy, self.di = self.members("Ann Lee", "Bo Ray", "Cy Dee", "Di Fox")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bo)
        self.join(self.walk, self.cy)

    def cost(self, **extra):
        return self.ok("POST", f"{self.url}/costs", {"description": "Cable car", "amount": "10", "paid_by": self.cy, **extra})["id"]

    def owes(self, who=1):
        shares = self.ok("GET", f"{self.url}/settlement", who=who)["shares"]
        return {s["member_id"]: s["owes_pence"] for s in shares}

    def test_example_from_the_ticket(self):
        cid = self.cost(shared_by=[self.bo, self.ann])      # list order does not matter
        owes = self.owes()
        self.assertEqual((owes[self.ann], owes[self.bo]), (667, 333))
        self.assertNotIn(self.cy, [k for k, v in owes.items() if v])
        listed = self.ok("GET", f"{self.url}/costs")["costs"][0]
        self.assertEqual((listed["id"], listed["shared_by"]), (cid, [self.bo, self.ann]))

    def test_default_null(self):
        self.cost()
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"][0]["shared_by"], None)
        self.cost(shared_by=None)

    def test_validation(self):
        for bad in ([], [self.bo, self.bo], [self.di], [99], ["1"], [True], "x", 5, [[1]], {}):
            with self.subTest(bad=bad):
                self.refused(400, "POST", f"{self.url}/costs", {"description": "x", "amount": "1", "shared_by": bad})
        self.refused(400, "POST", f"{self.url}/costs", {"description": "x", "amount": "1", "shared_by": [self.bo],
                                                         "split": [{"member_id": self.bo, "percent": 100}]})
        cid = self.cost(shared_by=[self.bo])
        self.refused(400, "PATCH", f"{self.url}/costs/{cid}", {"shared_by": [self.di]})
        self.refused(400, "PATCH", f"{self.url}/costs/{cid}", {"shared_by": [self.bo],
                                                               "split": [{"member_id": self.bo, "percent": 100}]})
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"][0]["shared_by"], [self.bo])

    def test_patch_swaps_with_split(self):
        cid = self.cost(split=[{"member_id": self.bo, "percent": 100}])
        self.ok("PATCH", f"{self.url}/costs/{cid}", {"description": "Still split"})
        c = self.ok("GET", f"{self.url}/costs")["costs"][0]
        self.assertEqual((c["split"], c["shared_by"]), ([{"member_id": self.bo, "percent": 100}], None))
        self.ok("PATCH", f"{self.url}/costs/{cid}", {"shared_by": [self.cy]})
        c = self.ok("GET", f"{self.url}/costs")["costs"][0]
        self.assertEqual((c["split"], c["shared_by"]), (None, [self.cy]))
        self.ok("PATCH", f"{self.url}/costs/{cid}", {"split": [{"member_id": self.bo, "percent": 100}]})
        c = self.ok("GET", f"{self.url}/costs")["costs"][0]
        self.assertEqual((c["split"] is not None, c["shared_by"]), (True, None))
        self.ok("PATCH", f"{self.url}/costs/{cid}", {"shared_by": None})
        self.assertIsNotNone(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"])

    def test_left_member_still_shares_after_the_going(self):
        self.cost(shared_by=[self.bo, self.cy, self.ann])      # 4 heads, 250 each
        self.leave(self.walk, self.bo)
        self.assertEqual(self.owes()[self.bo], 250)
        owes = self.owes()
        self.assertEqual((owes[self.ann], owes[self.cy]), (500, 250))

    def test_odd_pennies_in_sign_up_order_and_late_guest(self):
        self.cost(shared_by=[self.cy, self.bo, self.ann], amount="0.10")   # heads ann,ann,bo,cy: 10 -> 3,3,2,2
        owes = self.owes()
        self.assertEqual((owes[self.ann], owes[self.bo], owes[self.cy]), (6, 2, 2))
        self.join(self.walk, self.bo, guest="Bea")                         # guest joins later: counts now
        owes = self.owes()
        self.assertEqual((owes[self.ann], owes[self.bo], owes[self.cy]), (4, 4, 2))     # 2,2,2,2,2 -> 10/5 each

    def test_no_longer_going_may_see(self):
        self.cost(shared_by=[self.bo, self.ann])
        self.refused(403, "GET", f"{self.url}/costs", who=self.di)
        self.leave(self.walk, self.bo)
        self.assertEqual(len(self.ok("GET", f"{self.url}/costs", who=self.bo)["costs"]), 1)
        self.assertEqual(list(self.owes(self.bo)), [self.bo])
        self.refused(403, "GET", f"{self.url}/costs", who=self.di)

    def test_settlement_and_mail_reflect_it(self):
        self.cost(shared_by=[self.bo, self.ann])
        self.at("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle", {})
        pays = {m["to"].split("@")[0]: m["body"] for m in self.mails("owe")}
        self.assertEqual(sorted(pays), ["ann", "bo"])
        self.assertIn("£6.67", pays["ann"])
        self.assertIn("£3.33", pays["bo"])
        pack = self.ok("GET", f"{self.url}/pack", who=self.bo)
        self.assertEqual(pack["owes_pence"], 333)

    def test_export_roundtrip_and_old_costs(self):
        self.cost(shared_by=[self.bo])
        exported = self.ok("GET", "/export")["ledgers"][str(self.walk)]["costs"][0]
        self.assertEqual(exported["shared_by"], [self.bo])
        del exported["shared_by"]
        self.assertIsNone(Cost.from_dict(exported).shared_by)
