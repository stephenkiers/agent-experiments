"""A cost shared unevenly."""

import unittest

from support import ClubTest


class SplitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip()
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who, guest="Guest" if who == self.ann else None)
        self.url = f"/trips/{self.walk}/costs"

    def split(self, *pairs):
        return [{"member_id": m, "percent": p} for m, p in pairs]

    def balances(self, who=1):
        got = self.ok("GET", f"/trips/{self.walk}/settlement", who=who)
        return {s["member_id"]: (s["owes_pence"], s["paid_pence"]) for s in got["shares"]}

    def test_shared_only_by_those_listed_with_leftover_to_first(self):
        self.ok("POST", self.url, {"description": "Taxi", "amount": "10.01", "paid_by": self.ann,
                                   "split": self.split((self.bob, 70), (self.cat, 30))})
        owes = {k: v[0] for k, v in self.balances().items()}
        self.assertEqual(owes, {self.ann: 0, self.bob: 701, self.cat: 300})
        self.assertEqual(self.balances()[self.ann], (0, 1001))
        costs = self.ok("GET", self.url)["costs"]
        self.assertEqual(costs[0]["split"], self.split((self.bob, 70), (self.cat, 30)))

    def test_example_and_own_view(self):
        self.ok("POST", self.url, {"description": "Taxi", "amount": "10", "split": self.split((self.bob, 70), (self.cat, 30))})
        self.assertEqual(self.balances()[self.bob][0], 700)
        mine = self.ok("GET", f"/trips/{self.walk}/settlement", who=self.bob)
        self.assertEqual(mine["shares"][0]["owes_pence"], 700)
        self.assertEqual(self.balances()[self.cat][0], 300)

    def test_mixed_with_ordinary_costs_and_settling(self):
        self.ok("POST", self.url, {"description": "Taxi", "amount": "10", "split": self.split((self.bob, 100))})
        self.ok("POST", self.url, {"description": "Hut", "amount": "4"})
        # ann + guest + bob + cat = 4 heads, 100 each
        owes = {k: v[0] for k, v in self.balances().items()}
        self.assertEqual(owes[self.ann], 200)
        self.assertEqual(owes[self.bob], 1100)
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/settle")
        self.assertEqual(self.mails("owe")[0]["to"] if self.mails("owe") else None, "bob@example.org")

    def test_patch_sets_and_clears(self):
        cost = self.ok("POST", self.url, {"description": "Taxi", "amount": "10"})["id"]
        self.ok("PATCH", f"{self.url}/{cost}", {"split": self.split((self.bob, 50), (self.cat, 50))})
        self.assertEqual(self.balances()[self.bob][0], 500)
        self.ok("PATCH", f"{self.url}/{cost}", {"amount": "20"})
        self.assertEqual(self.balances()[self.bob][0], 1000)
        self.ok("PATCH", f"{self.url}/{cost}", {"split": None})
        self.assertEqual(self.ok("GET", self.url)["costs"][0]["split"], None)
        self.assertEqual(self.balances()[self.bob][0], 500)

    def test_bad_splits(self):
        bad = [[], "x", [1], [{"member_id": self.bob, "percent": 99}],
               self.split((self.bob, 50), (self.bob, 50)), self.split((self.dan, 100)),
               self.split((self.bob, 0), (self.cat, 100)), self.split((self.bob, 101)),
               self.split((self.bob, 50.0), (self.cat, 50)), self.split((self.bob, True)),
               [{"member_id": "2", "percent": 100}], self.split((self.bob, 60), (self.cat, 60)),
               [{"member_id": self.bob}]]
        for value in bad:
            self.refused(400, "POST", self.url, {"description": "x", "amount": "1", "split": value})
        cost = self.ok("POST", self.url, {"description": "x", "amount": "1"})["id"]
        self.refused(400, "PATCH", f"{self.url}/{cost}", {"split": self.split((self.dan, 100))})
        self.assertEqual(len(self.ok("GET", self.url)["costs"]), 1)

    def test_old_export_loads_and_export_carries_split(self):
        self.ok("POST", self.url, {"description": "Taxi", "amount": "10", "split": self.split((self.bob, 100))})
        data = self.ok("GET", "/export")
        self.assertEqual(data["ledgers"][str(self.walk)]["costs"][0]["split"], self.split((self.bob, 100)))
        for ledger in data["ledgers"].values():
            for cost in ledger["costs"]:
                del cost["split"]
        import json
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(path))
        self.assertIsNone(self.ok("GET", self.url)["costs"][0]["split"])


if __name__ == "__main__":
    unittest.main()
