"""A cost shared equally by some of the people going."""

import json
import unittest

from support import NOW, ClubTest


class SharedByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip()
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who, guest="Guest" if who == self.ann else None)
        self.url = f"/trips/{self.walk}/costs"

    def owes(self, who=1):
        got = self.ok("GET", f"/trips/{self.walk}/settlement", who=who)
        return {s["member_id"]: s["owes_pence"] for s in got["shares"] if s["member_id"] != 1}

    def test_example_guest_counts_and_penny_to_first(self):
        self.ok("POST", self.url, {"description": "Cable car", "amount": "10", "shared_by": [self.bob, self.ann]})
        self.assertEqual(self.owes(), {self.ann: 667, self.bob: 333})
        self.assertEqual(self.ok("GET", self.url)["costs"][0]["shared_by"], [self.bob, self.ann])

    def test_plain_costs_have_null(self):
        self.ok("POST", self.url, {"description": "Hut", "amount": "4"})
        self.assertIsNone(self.ok("GET", self.url)["costs"][0]["shared_by"])

    def test_bad_lists(self):
        for bad in ([], [self.dan], [self.bob, self.bob], ["1"], [True], [1.5], 5, "x", {"a": 1}, [999]):
            self.refused(400, "POST", self.url, {"description": "x", "amount": "1", "shared_by": bad})
        cost = self.ok("POST", self.url, {"description": "x", "amount": "1", "shared_by": [self.bob]})["id"]
        self.refused(400, "PATCH", f"{self.url}/{cost}", {"shared_by": [self.dan]})
        self.assertEqual(self.ok("GET", self.url)["costs"][0]["shared_by"], [self.bob])

    def test_both_refused_and_patch_swaps(self):
        both = {"shared_by": [self.bob], "split": [{"member_id": self.bob, "percent": 100}]}
        self.refused(400, "POST", self.url, {"description": "x", "amount": "1", **both})
        cost = self.ok("POST", self.url, {"description": "x", "amount": "10", "shared_by": [self.bob, self.cat]})["id"]
        self.refused(400, "PATCH", f"{self.url}/{cost}", both)
        self.ok("PATCH", f"{self.url}/{cost}", {"split": [{"member_id": self.cat, "percent": 100}]})
        got = self.ok("GET", self.url)["costs"][0]
        self.assertEqual((got["shared_by"], got["split"][0]["member_id"]), (None, self.cat))
        self.ok("PATCH", f"{self.url}/{cost}", {"shared_by": [self.bob]})
        got = self.ok("GET", self.url)["costs"][0]
        self.assertEqual((got["shared_by"], got["split"]), ([self.bob], None))
        self.ok("PATCH", f"{self.url}/{cost}", {"amount": "20"})
        self.assertEqual(self.ok("GET", self.url)["costs"][0]["shared_by"], [self.bob])
        self.assertEqual(self.owes()[self.bob], 2000)
        self.ok("PATCH", f"{self.url}/{cost}", {"shared_by": None})
        got = self.ok("GET", self.url)["costs"][0]
        self.assertEqual((got["shared_by"], got["split"]), (None, None))

    def test_odd_pennies_go_by_sign_up_order_whatever_the_list_order(self):
        self.ok("POST", self.url, {"description": "x", "amount": "0.05", "shared_by": [self.cat, self.bob, self.ann]})
        # heads in sign-up order: ann, guest, bob, cat -> 2,1,1,1 (5 pence: the first head gets the extra one)
        self.assertEqual(self.owes(), {self.ann: 3, self.bob: 1, self.cat: 1})

    def test_guest_joining_later_counts(self):
        self.ok("POST", self.url, {"description": "x", "amount": "9", "shared_by": [self.bob, self.cat]})
        self.assertEqual(self.owes(), {self.bob: 450, self.cat: 450})
        self.ok("POST", f"/trips/{self.walk}/signup", {"guest_name": "G"}, who=self.bob)
        self.assertEqual(self.owes(), {self.bob: 600, self.cat: 300})

    def test_member_who_left_still_shares_after_those_going(self):
        self.ok("POST", self.url, {"description": "x", "amount": "10", "shared_by": [self.cat, self.bob, self.ann]})
        self.leave(self.walk, self.cat)
        # ann, guest, bob, then cat as one head: 4 heads of 250
        self.assertEqual(self.owes(), {self.ann: 500, self.bob: 250, self.cat: 250})

    def test_left_members_come_after_those_going_in_list_order(self):
        self.ok("POST", self.url, {"description": "x", "amount": "0.05", "shared_by": [self.cat, self.bob, self.ann]})
        self.leave(self.walk, self.bob)
        self.leave(self.walk, self.cat)
        self.assertEqual(self.owes(), {self.ann: 3, self.bob: 1, self.cat: 1})

    def test_sharer_who_left_may_see_costs_and_settlement(self):
        self.refused(403, "GET", self.url, who=self.dan)
        cost = self.ok("POST", self.url, {"description": "x", "amount": "10", "shared_by": [self.cat, self.bob]})["id"]
        self.leave(self.walk, self.cat)
        self.assertEqual(len(self.ok("GET", self.url, who=self.cat)["costs"]), 1)
        mine = self.ok("GET", f"/trips/{self.walk}/settlement", who=self.cat)
        self.assertEqual([s["owes_pence"] for s in mine["shares"]], [500])
        self.refused(403, "GET", self.url, who=self.dan)
        self.refused(403, "GET", f"/trips/{self.walk}/settlement", who=self.dan)
        self.ok("DELETE", f"{self.url}/{cost}")
        self.refused(403, "GET", self.url, who=self.cat)

    def test_settling_and_mail(self):
        self.ok("POST", self.url, {"description": "Cable car", "amount": "9", "paid_by": self.ann,
                                   "shared_by": [self.bob, self.cat]})
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/settle")
        self.assertEqual(sorted(self.mailed("owe")), ["bob", "cat"])
        self.assertIn("£4.50", self.mails("owe")[0]["body"])
        self.assertEqual(self.owes(self.bob)[self.bob], 450)

    def test_pack_reflects_it(self):
        self.ok("POST", self.url, {"description": "x", "amount": "9", "paid_by": self.ann, "shared_by": [self.bob, self.cat]})
        pack = self.ok("GET", f"/trips/{self.walk}/pack", who=self.bob)
        self.assertEqual(pack["owes_pence"] if "owes_pence" in pack else None, 450)

    def test_export_and_old_import(self):
        self.ok("POST", self.url, {"description": "x", "amount": "9", "shared_by": [self.bob]})
        data = self.ok("GET", "/export")
        ledger = data["ledgers"][str(self.walk)]
        self.assertEqual(ledger["costs"][0]["shared_by"], [self.bob])
        for cost in ledger["costs"]:
            del cost["shared_by"]
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertIsNone(self.ok("GET", self.url)["costs"][0]["shared_by"])


if __name__ == "__main__":
    unittest.main()
