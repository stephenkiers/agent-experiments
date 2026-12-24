"""A cost shared unevenly: `split` on a cost."""

import unittest

from club.office import split_by_percent
from club.records import ClubRecord, Cost
from support import AFTER, ClubTest


class SplitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cat)
        self.url = f"/trips/{self.walk}"

    def add(self, amount, split, who=1, **extra):
        return self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": amount, "split": split,
                                                     **extra}, who=who)["id"]

    def parts(self, *pairs):
        return [{"member_id": m, "percent": p} for m, p in pairs]

    def owes(self):
        return {s["member_id"]: s["owes_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}

    def test_helper(self):
        self.assertEqual(split_by_percent(1000, self.parts((1, 70), (2, 30))), {1: 700, 2: 300})
        self.assertEqual(split_by_percent(101, self.parts((5, 33), (6, 33), (7, 34))), {5: 34, 6: 33, 7: 34})

    def test_settlement_uses_the_split(self):
        self.add("10.00", self.parts((self.ann, 70), (self.bob, 30)))
        shares = {s["member_id"]: s for s in self.ok("GET", f"{self.url}/settlement")["shares"]}
        self.assertEqual(shares[self.ann]["owes_pence"], 700)
        self.assertEqual(shares[self.bob]["owes_pence"], 300)
        self.assertNotIn(self.cat, shares)

    def test_leftover_penny_to_first_and_mixed_with_usual_costs(self):
        self.add("0.01", self.parts((self.cat, 50), (self.ann, 50)))
        self.assertEqual((self.owes()[self.cat], self.owes()[self.ann]), (1, 0))
        self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "40"}, who=self.ann)
        # four people (Ann, Bob, Gus, Cat) share 4000 usually
        self.assertEqual(self.owes()[self.bob], 2000)

    def test_refused_splits(self):
        a, b, c = self.ann, self.bob, self.cat
        outsider = self.member("Dee Poe")
        bad = [[], "x", [{"member_id": a, "percent": 50}], self.parts((a, 60), (b, 60)),
               self.parts((a, 100), (a, 0)), self.parts((a, 50), (a, 50)), self.parts((a, 0), (b, 100)),
               self.parts((a, 101)), self.parts((a, 50), (outsider, 50)), self.parts((a, 99.5), (b, 0.5)),
               [{"member_id": a, "percent": True}], [{"member_id": "1", "percent": 100}], [5],
               [{"member_id": a}], self.parts((a, 50), (b, 50), (c, 0))]
        for split in bad:
            with self.subTest(split=split):
                message = self.refused(400, "POST", f"{self.url}/costs",
                                       {"description": "Taxi", "amount": "5", "split": split})
                self.assertTrue(message)
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"], [])

    def test_patch_sets_changes_and_clears_split(self):
        cost = self.add("10", self.parts((self.ann, 70), (self.bob, 30)))
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"split": self.parts((self.cat, 100))})
        self.assertEqual(self.owes()[self.cat], 1000)
        self.refused(400, "PATCH", f"{self.url}/costs/{cost}", {"split": self.parts((self.cat, 90))})
        listed = self.ok("GET", f"{self.url}/costs")["costs"][0]
        self.assertEqual(listed["split"], self.parts((self.cat, 100)))
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"amount": "20"})   # split kept
        self.assertEqual(self.owes()[self.cat], 2000)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"split": None})
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"], None)
        self.assertEqual(self.owes()[self.bob], 1000)   # Bob and Gus: two of four heads of 2000

    def test_nights_settler_uses_the_split(self):
        from club.office import LegacyCostSettler
        settler = LegacyCostSettler(ClubRecord(), None)
        cost = Cost(1, "Taxi", 1000, 1, 1, "", split=self.parts((5, 70), (6, 30)))
        self.assertEqual(settler.cost_parts(cost, {5: 1, 6: 1, 7: 4}), {5: 700, 6: 300})
        cost.split = None
        self.assertEqual(settler.cost_parts(cost, {5: 1, 6: 1}), {5: 500, 6: 500})

    def test_cost_without_split_lists_null(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "4"}, who=self.ann)
        self.assertIsNone(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"])

    def test_settling_mails_by_split(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": "10", "split": self.parts(
            (self.ann, 70), (self.bob, 30)), "paid_by": self.cat})
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(sorted(m["subject"] for m in self.mails("owe")),
                         ["You owe £3.00 for Peak walk", "You owe £7.00 for Peak walk"])

    def test_export_carries_split_and_old_export_loads(self):
        split = self.parts((self.ann, 70), (self.bob, 30))
        self.add("10", split)
        exported = self.ok("GET", "/export")
        costs = exported["ledgers"][str(self.walk)]["costs"]
        self.assertEqual(costs[0]["split"], split)
        self.assertEqual(ClubRecord.from_dict(exported).to_dict()["ledgers"], exported["ledgers"])
        del costs[0]["split"]
        self.assertIsNone(Cost.from_dict(costs[0]).split)
        self.assertIsNone(ClubRecord.from_dict(exported).ledgers[self.walk].costs[0].split)

    def test_log_keeps_split(self):
        split = self.parts((self.ann, 100))
        self.add("10", split)
        self.assertEqual(self.ok("GET", f"{self.url}/costs/log")["log"][0]["after"]["split"], split)
        ledger = ClubRecord.from_dict(self.ok("GET", "/export")).ledgers[self.walk]
        self.assertEqual(ledger.replay_log()[0].split, split)


if __name__ == "__main__":
    unittest.main()
