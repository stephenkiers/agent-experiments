"""A cost shared unevenly: split by percent between named members."""

import json
import unittest

from support import AFTER, ClubTest


class CostSplitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.url = f"/trips/{self.walk}/costs"

    def split(self, *pairs):
        return [{"member_id": member, "percent": percent} for member, percent in pairs]

    def add(self, pence, split):
        body = {"description": "Taxi", "amount": f"{pence // 100}.{pence % 100:02d}", "split": split}
        return self.ok("POST", self.url, body)["id"]

    def owed(self):
        shares = self.ok("GET", f"/trips/{self.walk}/settlement")["shares"]
        return {share["member_id"]: share["owes_pence"] for share in shares if share["owes_pence"]}

    def test_shared_by_percent_and_shown(self):
        split = self.split((self.ann, 70), (self.bob, 30))
        self.add(1000, split)
        self.assertEqual(self.owed(), {self.ann: 700, self.bob: 300})
        self.assertEqual(self.ok("GET", self.url)["costs"][0]["split"], split)

    def test_odd_pennies_go_to_the_first_listed(self):
        self.add(101, self.split((self.cat, 33), (self.ann, 33), (self.bob, 34)))
        self.assertEqual(self.owed(), {self.cat: 34, self.ann: 33, self.bob: 34})

    def test_patch_keeps_changes_and_clears(self):
        url = f"{self.url}/{self.add(1000, self.split((self.bob, 100)))}"
        self.ok("PATCH", url, {"amount": 20})
        self.assertEqual(self.owed(), {self.bob: 2000})
        self.ok("PATCH", url, {"split": self.split((self.cat, 100))})
        self.assertEqual(self.owed(), {self.cat: 2000})
        self.ok("PATCH", url, {"split": None})
        self.assertEqual(self.owed(), {self.ann: 1000, self.bob: 500, self.cat: 500})
        self.assertIsNone(self.ok("GET", self.url)["costs"][0]["split"])

    def test_bad_splits_change_nothing(self):
        url = f"{self.url}/{self.add(100, None)}"
        outsider = self.member("Dee Poe")
        a, b = self.ann, self.bob
        bad = [[], "x", {}, [1], self.split((a, 99)), self.split((a, 60), (b, 60)),
               self.split((a, 50), (a, 50)), self.split((a, 100), (b, 0)), self.split((a, 50.0), (b, 50)),
               self.split((a, "100")), self.split((True, 100)), self.split((outsider, 100)),
               self.split((999, 100)), [{"percent": 100}], [{"member_id": a}]]
        for split in bad:
            with self.subTest(split=split):
                self.refused(400, "POST", self.url, {"description": "x", "amount": 1, "split": split})
                self.refused(400, "PATCH", url, {"amount": 9, "split": split})
        cost, = self.ok("GET", self.url)["costs"]
        self.assertEqual((cost["amount_pence"], cost["split"]), (100, None))

    def test_named_member_who_drops_out_still_owes_and_can_see(self):
        self.add(1000, self.split((self.bob, 100)))
        self.leave(self.walk, self.bob)
        reply = self.ok("GET", f"/trips/{self.walk}/settlement", who=self.bob)
        self.assertEqual(reply["shares"][0]["owes_pence"], 1000)

    def test_settling_mails_the_split_amounts(self):
        self.add(1000, self.split((self.ann, 70), (self.bob, 30)))
        self.at(AFTER)
        self.ok("POST", f"/trips/{self.walk}/settle")
        bodies = {m["to"].split("@")[0]: m["body"] for m in self.mails("owe")}
        self.assertEqual(sorted(bodies), ["ann", "bob"])
        self.assertIn("£7.00", bodies["ann"])
        self.assertIn("£3.00", bodies["bob"])

    def test_export_carries_it_and_an_older_export_loads(self):
        split = self.split((self.bob, 100))
        self.add(1000, split)
        export = self.ok("GET", "/export")
        cost = export["ledgers"][str(self.walk)]["costs"][0]
        self.assertEqual(cost["split"], split)
        source = self.data / "export.json"
        for folder, expected in [("new", split), ("old", None)]:
            if expected is None:
                del cost["split"]
            source.write_text(json.dumps(export))
            self.open(DATA_DIR=str(self.data / folder), IMPORT_FILE=str(source))
            self.assertEqual(self.ok("GET", self.url)["costs"][0]["split"], expected)


if __name__ == "__main__":
    unittest.main()
