from support import ClubTest


class Split(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dee = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dee Eve")
        self.walk = self.trip()
        self.join(self.walk, self.ann, guest="Gus")
        for m in (self.bob, self.cy):
            self.join(self.walk, m)
        self.url = f"/trips/{self.walk}/costs"

    def add(self, amount="10", **more):
        return self.ok("POST", self.url, {"description": "Taxi", "amount": amount, **more})["id"]

    def shares(self):
        return {s["member_id"]: s["owes_pence"] for s in self.ok("GET", f"/trips/{self.walk}/settlement")["shares"]
                if s["owes_pence"] or s["member_id"] == self.cy}

    def test_split_70_30_guest_takes_no_part(self):
        split = [{"member_id": self.bob, "percent": 70}, {"member_id": self.ann, "percent": 30}]
        c = self.add(split=split, paid_by=self.cy)
        cost = self.ok("GET", self.url)["costs"][0]
        self.assertEqual(cost["split"], split)
        self.assertEqual(self.shares(), {self.bob: 700, self.ann: 300, self.cy: 0})
        self.ok("PATCH", f"{self.url}/{c}", {"split": None})
        self.assertIsNone(self.ok("GET", self.url)["costs"][0]["split"])
        self.assertEqual(self.shares(), {self.ann: 500, self.bob: 250, self.cy: 250})

    def test_leftover_to_first_and_mixed_costs(self):
        self.add("3.33", split=[{"member_id": self.cy, "percent": 70}, {"member_id": self.bob, "percent": 30}])
        self.assertEqual(self.shares(), {self.cy: 234, self.bob: 99})
        self.add("4")  # usual way: 4 people, 100 each
        self.assertEqual(self.shares(), {self.cy: 334, self.bob: 199, self.ann: 200})

    def test_single_member_and_patch_other_fields_keep_split(self):
        c = self.add(split=[{"member_id": self.bob, "percent": 100}])
        self.ok("PATCH", f"{self.url}/{c}", {"amount": "20"})
        self.assertEqual(self.shares(), {self.bob: 2000})
        self.ok("PATCH", f"{self.url}/{c}", {"split": [{"member_id": self.ann, "percent": 100}]})
        self.assertEqual(self.shares(), {self.ann: 2000})

    def test_settle_mails_reflect_split(self):
        self.add("10", paid_by=self.ann, split=[{"member_id": self.bob, "percent": 60},
                                              {"member_id": self.cy, "percent": 40}])
        self.at("2027-05-02T08:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/settle", {})
        self.assertEqual(sorted(self.mailed("owe")), ["bob", "cy"])
        bodies = {m["to"]: m["body"] for m in self.mails("owe")}
        self.assertIn("6.00", bodies["bob@example.org"])
        self.assertIn("4.00", bodies["cy@example.org"])

    def test_bad_splits(self):
        b, c = self.bob, self.cy
        for bad in ([], "x", [1], [{"member_id": b, "percent": 99}], [{"member_id": b, "percent": 101}],
                    [{"member_id": b, "percent": 0}, {"member_id": c, "percent": 100}],
                    [{"member_id": b, "percent": 50}, {"member_id": b, "percent": 50}],
                    [{"member_id": self.dee, "percent": 100}], [{"member_id": 999, "percent": 100}],
                    [{"member_id": b, "percent": 50.0}, {"member_id": c, "percent": 50}],
                    [{"member_id": b, "percent": "100"}], [{"member_id": True, "percent": 100}],
                    [{"percent": 100}]):
            self.refused(400, "POST", self.url, {"description": "x", "amount": "1", "split": bad})
        c1 = self.add()
        self.refused(400, "PATCH", f"{self.url}/{c1}", {"split": [{"member_id": b, "percent": 10}]})
        self.assertEqual(len(self.ok("GET", self.url)["costs"]), 1)

    def test_export(self):
        self.add(split=[{"member_id": self.bob, "percent": 100}])
        led = self.ok("GET", "/export")["ledgers"]
        costs = next(iter(led.values()))["costs"] if isinstance(led, dict) else led[0]["costs"]
        self.assertEqual(costs[0]["split"], [{"member_id": self.bob, "percent": 100}])
        from club.ledger import Cost
        old = Cost.from_dict({"id": 1, "description": "x", "amount_pence": 5, "paid_by": 1, "entered_by": 1, "at": "t"})
        self.assertIsNone(old.split)
