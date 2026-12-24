"""A cost shared unevenly, by percent."""

import json

from support import ClubTest, NOW


class CostSplitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.out = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Out Man")
        self.walk = self.trip()
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.url = f"/trips/{self.walk}"

    def add(self, amount="10.00", split=None, **extra):
        body = {"description": "Taxi", "amount": amount, **extra}
        if split is not None:
            body["split"] = split
        return self.ok("POST", f"{self.url}/costs", body)["id"]

    def owes(self):
        return {s["member_id"]: s["owes_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}

    def test_seventy_thirty(self):
        parts = [{"member_id": self.bob, "percent": 70}, {"member_id": self.cat, "percent": 30}]
        self.add(split=parts)
        self.assertEqual(self.owes()[self.bob], 700)
        self.assertEqual(self.owes()[self.cat], 300)
        self.assertEqual(self.owes().get(self.ann, 0), 0)
        listed = self.ok("GET", f"{self.url}/costs")["costs"][0]
        self.assertEqual(listed["split"], parts)

    def test_guest_takes_no_part_and_ordinary_cost_unchanged(self):
        self.add("12.00")   # four heads: ann, gus, bob, cat
        self.assertEqual(self.owes()[self.ann], 600)
        self.assertIsNone(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"])

    def test_leftover_goes_to_first_listed(self):
        self.add("0.10", split=[{"member_id": self.cat, "percent": 50}, {"member_id": self.bob, "percent": 50}])
        self.assertEqual((self.owes()[self.cat], self.owes()[self.bob]), (5, 5))
        self.add("0.03", split=[{"member_id": self.cat, "percent": 50}, {"member_id": self.bob, "percent": 50}])
        self.assertEqual((self.owes()[self.cat], self.owes()[self.bob]), (5 + 2, 5 + 1))

    def test_leftover_can_be_negative(self):
        # 0.05 over 33/33/34: each share rounds up to 2 (1.65, 1.65, 1.7), so the first gives one back
        self.add("0.05", split=[{"member_id": self.ann, "percent": 33}, {"member_id": self.bob, "percent": 33},
                                {"member_id": self.cat, "percent": 34}])
        self.assertEqual((self.owes()[self.ann], self.owes()[self.bob], self.owes()[self.cat]), (1, 2, 2))

    def test_bad_splits_are_refused_and_change_nothing(self):
        ok = {"member_id": self.bob, "percent": 50}
        bads = [[], "x", [ok], [ok, ok], [ok, {"member_id": self.cat, "percent": 60}],
                [ok, {"member_id": self.out, "percent": 50}],
                [ok, {"member_id": 99, "percent": 50}],
                [ok, {"member_id": self.cat, "percent": 0}], [{"member_id": self.bob, "percent": 101}],
                [ok, {"member_id": self.cat, "percent": 50.0}], [ok, {"member_id": self.cat, "percent": "50"}],
                [ok, {"member_id": self.cat, "percent": True}], [ok, {"member_id": True, "percent": 50}],
                [ok, {"member_id": self.cat}], [ok, 5]]
        for bad in bads:
            with self.subTest(bad=bad):
                status, reply = self.call("POST", f"{self.url}/costs",
                                          {"description": "x", "amount": "1", "split": bad})[:2]
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"], [])

    def test_patch_sets_and_clears_split(self):
        cost = self.add("10.00")
        parts = [{"member_id": self.bob, "percent": 100}]
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"split": parts})
        self.assertEqual(self.owes()[self.bob], 1000)
        self.refused(400, "PATCH", f"{self.url}/costs/{cost}", {"split": [{"member_id": self.out, "percent": 100}]})
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"], parts)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"description": "Cab"})
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"], parts)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"split": None})
        self.assertIsNone(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"])
        self.assertEqual(self.owes()[self.bob], 250)

    def test_settling_mails_reflect_split(self):
        self.add("10.00", split=[{"member_id": self.bob, "percent": 70}, {"member_id": self.cat, "percent": 30}])
        self.at("2027-05-02T12:00:00Z")
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(sorted(self.mailed("owe")), ["bob", "cat"])
        self.assertEqual(self.owes()[self.bob], 700)

    def test_export_carries_split_and_old_exports_load(self):
        parts = [{"member_id": self.bob, "percent": 100}]
        self.add("10.00", split=parts)
        exported = self.ok("GET", "/export")
        self.assertEqual(exported["ledgers"][str(self.walk)]["costs"][0]["split"], parts)
        for ledger in exported["ledgers"].values():
            for cost in ledger["costs"]:
                del cost["split"]
        exported.pop("exported_at", None)
        source = self.data.parent / "old.json"
        source.write_text(json.dumps(exported))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"])
