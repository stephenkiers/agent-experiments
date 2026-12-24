"""A cost shared unevenly, by percent."""

import json

from support import AFTER, NOW, ClubTest


class SplitCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.url = f"/trips/{self.walk}"

    def split(self, *parts):
        return [{"member_id": member, "percent": percent} for member, percent in parts]

    def add(self, amount, split, who=None):
        body = {"description": "Taxi", "amount": amount, "split": split}
        return self.ok("POST", f"{self.url}/costs", body, who=who or self.ann)["id"]

    def owes(self):
        shares = self.ok("GET", f"{self.url}/settlement")["shares"]
        return {s["member_id"]: s["owes_pence"] for s in shares}

    def listed(self):
        return [c["split"] for c in self.ok("GET", f"{self.url}/costs")["costs"]]

    def test_shared_by_percent_and_the_guest_takes_no_part(self):
        given = self.split((self.ann, 70), (self.bob, 30))
        self.add("10", given)
        self.assertEqual(self.owes(), {self.ann: 700, self.bob: 300})
        self.assertEqual(self.listed(), [given])

    def test_left_over_pennies_go_to_the_first_listed(self):
        self.join(self.walk, self.cat)
        self.add("1.01", self.split((self.cat, 33), (self.ann, 33), (self.bob, 34)))
        self.assertEqual(self.owes(), {self.cat: 34, self.ann: 33, self.bob: 34})

    def test_patch_sets_keeps_and_clears(self):
        cost = self.add("9", None)
        url = f"{self.url}/costs/{cost}"
        given = self.split((self.bob, 100))
        self.ok("PATCH", url, {"split": given}, who=self.ann)
        self.ok("PATCH", url, {"description": "Cab"}, who=self.ann)
        self.assertEqual(self.listed(), [given])
        self.assertEqual(self.owes(), {self.ann: 0, self.bob: 900})
        self.ok("PATCH", url, {"split": None}, who=self.ann)
        self.assertEqual(self.listed(), [None])
        self.assertEqual(self.owes(), {self.ann: 300, self.bob: 600})

    def test_bad_splits_are_refused_and_change_nothing(self):
        cost = self.add("10", None)
        before = self.ok("GET", f"{self.url}/costs")
        a, b = self.ann, self.bob
        bad = [[], {}, "half", [1], [{"member_id": a}], self.split((a, 99)), self.split((a, 101)),
               self.split((a, 100), (b, 0)), self.split((a, 50.0), (b, 50)), self.split((a, "100")),
               self.split((a, True), (b, 99)), self.split((a, 50), (a, 50)),
               self.split((self.cat, 100)), self.split((99, 100))]
        for split in bad:
            with self.subTest(split=split):
                body = {"description": "y", "amount": 1, "split": split}
                self.refused(400, "POST", f"{self.url}/costs", body)
                self.refused(400, "PATCH", f"{self.url}/costs/{cost}", body)
        self.assertEqual(self.ok("GET", f"{self.url}/costs"), before)

    def test_leaving_afterwards_does_not_lift_the_share(self):
        self.add("10", self.split((self.bob, 100)))
        self.leave(self.walk, self.bob)
        self.assertEqual(self.owes(), {self.ann: 0, self.bob: 1000})
        self.ok("GET", f"{self.url}/settlement", who=self.bob)

    def test_settling_mails_the_uneven_shares(self):
        self.add("10", self.split((self.ann, 70), (self.bob, 30)))
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(self.mails("owe")[0]["subject"], "You owe £3.00 for Peak walk")

    def test_export_carries_split_and_older_exports_load(self):
        given = self.split((self.ann, 70), (self.bob, 30))
        self.add("10", given)
        data = self.ok("GET", "/export")
        cost = data["ledgers"][str(self.walk)]["costs"][0]
        self.assertEqual(cost["split"], given)
        for name, expected in [("new", given), ("old", None)]:
            if expected is None:
                del cost["split"]
                for entry in data["ledgers"][str(self.walk)]["log"]:
                    del entry["after"]["split"]
            source = self.data / f"{name}.json"
            source.write_text(json.dumps(data))
            fresh = self.data / name
            fresh.mkdir()
            old, self.data = self.data, fresh
            self.set_time(NOW)
            self.open(IMPORT_FILE=str(source))
            self.assertEqual(self.listed(), [expected])
            self.data = old
