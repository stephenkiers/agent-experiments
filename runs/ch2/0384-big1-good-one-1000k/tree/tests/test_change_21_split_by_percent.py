"""Change 21: a cost shared unevenly."""

import json

from support import AFTER, ClubTest


class SplitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip()
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.url = f"/trips/{self.walk}"

    def cost(self, amount, split, who=1, **extra):
        return self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": amount, "split": split,
                                                      "paid_by": self.ann, **extra}, who=who)["id"]

    def balances(self):
        shares = self.ok("GET", f"{self.url}/settlement")["shares"]
        return {s["member_id"]: (s["owes_pence"], s["paid_pence"]) for s in shares}

    def parts(self, *pairs):
        return [{"member_id": m, "percent": p} for m, p in pairs]

    def test_the_example(self):
        self.cost("10", self.parts((self.bob, 70), (self.cat, 30)))
        self.assertEqual(self.balances(), {self.ann: (0, 1000), self.bob: (700, 0), self.cat: (300, 0)})

    def test_a_guest_takes_no_part_and_the_usual_way_is_unchanged(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "40", "paid_by": self.bob})
        self.cost("10", self.parts((self.ann, 100)))
        self.assertEqual(self.balances(), {self.ann: (3000, 1000), self.bob: (1000, 4000), self.cat: (1000, 0)})

    def test_leftover_penny_goes_to_the_first_member(self):
        self.cost("0.10", self.parts((self.cat, 33), (self.bob, 33), (self.ann, 34)))
        # 3.3 -> 3, 3.3 -> 3, 3.4 -> 3: one penny left over for the first
        self.assertEqual(self.balances(), {self.ann: (3, 10), self.bob: (3, 0), self.cat: (4, 0)})
        self.cost("0.05", self.parts((self.bob, 50), (self.cat, 50)))
        self.assertEqual(self.balances()[self.bob][0], 3 + 3)   # 2.5 -> 2 each, the odd penny to bob
        self.assertEqual(self.balances()[self.cat][0], 4 + 2)

    def test_rounding_up_never_makes_a_negative_share(self):
        self.ok("PATCH", self.url, {"places": 20})
        members = self.members("E E", "F F", "G G", "H H", "I I", "J J", "K K")
        for member in members:
            self.join(self.walk, member)
        everyone = [self.ann, self.bob, self.cat] + members
        self.cost("0.08", self.parts(*[(m, 10) for m in everyone]))
        owes = [self.balances()[m][0] for m in everyone]
        self.assertEqual(sum(owes), 8)
        self.assertTrue(all(o >= 0 for o in owes))

    def test_list_shows_the_split_and_patch_changes_or_clears_it(self):
        parts = self.parts((self.bob, 60), (self.cat, 40))
        cost = self.cost("10", parts)
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"], parts)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"amount": "20"})
        self.assertEqual(self.balances()[self.bob][0], 1200)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"split": self.parts((self.cat, 100))})
        self.assertEqual(self.balances()[self.cat][0], 2000)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"split": None})
        self.assertIsNone(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"])
        self.assertEqual(self.balances(), {self.ann: (1000, 2000), self.bob: (500, 0), self.cat: (500, 0)})

    def test_ordinary_costs_show_null(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "4"})
        self.assertIsNone(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"])

    def test_bad_splits_are_refused(self):
        bad = [[], "all", {}, [{"member_id": self.bob, "percent": 50}],
               self.parts((self.bob, 50), (self.cat, 60)), self.parts((self.bob, 50), (self.bob, 50)),
               self.parts((self.bob, 0), (self.cat, 100)), self.parts((self.bob, 101)),
               self.parts((self.bob, 50), (self.dan, 50)), self.parts((self.bob, 50), (99, 50)),
               [{"member_id": self.bob, "percent": 50.0}, {"member_id": self.cat, "percent": 50}],
               [{"member_id": self.bob, "percent": "50"}, {"member_id": self.cat, "percent": 50}],
               [{"member_id": True, "percent": 100}], [5], [{"percent": 100}]]
        for split in bad:
            with self.subTest(split=split):
                self.refused(400, "POST", f"{self.url}/costs", {"description": "T", "amount": "1", "split": split})
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"], [])
        cost = self.cost("10", self.parts((self.bob, 100)))
        self.refused(400, "PATCH", f"{self.url}/costs/{cost}", {"split": self.parts((self.dan, 100))})
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"], self.parts((self.bob, 100)))

    def test_settling_mails_reflect_the_split(self):
        self.cost("10", self.parts((self.bob, 70), (self.cat, 30)))
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        amounts = {m["to"]: m["subject"] for m in self.mails("owe")}
        self.assertEqual(amounts, {"bob@example.org": "You owe £7.00 for Peak walk",
                                   "cat@example.org": "You owe £3.00 for Peak walk"})

    def test_export_carries_it_and_old_exports_load(self):
        self.cost("10", self.parts((self.bob, 70), (self.cat, 30)))
        data = self.ok("GET", "/export")
        costs = data["ledgers"][str(self.walk)]["costs"]
        self.assertEqual(costs[0]["split"], self.parts((self.bob, 70), (self.cat, 30)))
        del costs[0]["split"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"])
