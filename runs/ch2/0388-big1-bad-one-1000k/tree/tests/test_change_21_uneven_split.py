"""Change 21: a cost shared unevenly."""

import json
import unittest

from club.office import split_by_percent
from support import ClubTest


class SplitCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cat)
        self.url = f"/trips/{self.walk}"

    def split(self, *pairs):
        return [{"member_id": m, "percent": p} for m, p in pairs]

    def shares(self):
        return {s["member_id"]: s["owes_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}

    def test_the_example_700_and_300(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": "10", "paid_by": self.ann,
                                              "split": self.split((self.bob, 70), (self.cat, 30))})
        self.assertEqual(self.shares(), {self.ann: 0, self.bob: 700, self.cat: 300})
        payments = self.ok("GET", f"{self.url}/settlement")["payments"]
        self.assertEqual(sorted((p["from"], p["to"], p["amount_pence"]) for p in payments),
                         [(self.bob, self.ann, 700), (self.cat, self.ann, 300)])

    def test_a_guest_takes_no_part(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": "9", "paid_by": self.ann,
                                              "split": self.split((self.bob, 50), (self.cat, 50))})
        self.assertEqual(self.shares()[self.bob], 450)

    def test_it_mixes_with_ordinary_costs(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "40", "paid_by": self.ann})
        self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": "10", "paid_by": self.ann,
                                              "split": self.split((self.cat, 100))})
        self.assertEqual(self.shares(), {self.ann: 1000, self.bob: 2000, self.cat: 1000 + 1000})

    def test_leftover_pennies_go_to_the_first_listed(self):
        self.ok("POST", f"{self.url}/costs", {"description": "x", "amount": "0.10", "paid_by": self.ann,
                                              "split": self.split((self.cat, 33), (self.bob, 33), (self.ann, 34))})
        self.assertEqual(self.shares(), {self.ann: 3, self.bob: 3, self.cat: 4})

    def test_listing_shows_the_split_as_given_or_null(self):
        plain = self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "40"})["id"]
        cost = self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": "10",
                                                     "split": self.split((self.cat, 40), (self.bob, 60))})["id"]
        costs = {c["id"]: c["split"] for c in self.ok("GET", f"{self.url}/costs")["costs"]}
        self.assertEqual(costs, {plain: None, cost: self.split((self.cat, 40), (self.bob, 60))})

    def test_bad_splits_are_refused(self):
        bad = [
            [], "x", {"member_id": self.bob, "percent": 100},
            self.split((self.bob, 60), (self.cat, 30)),                     # not 100
            self.split((self.bob, 60), (self.cat, 50)),                     # over
            self.split((self.bob, 50), (self.bob, 50)),                     # twice
            self.split((self.bob, 0), (self.cat, 100)),                     # zero percent
            self.split((self.bob, 101)),
            self.split((self.bob, -10), (self.cat, 110)),
            self.split((self.bob, 33.5), (self.cat, 66.5)),
            self.split((self.bob, "50"), (self.cat, "50")),
            self.split((self.bob, True), (self.cat, 99)),
            self.split((self.dan, 100)),                                    # not going
            self.split((99, 100)),
            [{"member_id": self.bob}], [{"percent": 100}], [5],
        ]
        for split in bad:
            with self.subTest(split=split):
                self.refused(400, "POST", f"{self.url}/costs", {"description": "T", "amount": "10", "split": split})
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"], [])

    def test_patch_sets_changes_and_clears_it(self):
        cost = self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": "10", "paid_by": self.ann})["id"]
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"split": self.split((self.bob, 70), (self.cat, 30))})
        self.assertEqual(self.shares()[self.bob], 700)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"description": "Cab"})            # split kept
        self.assertEqual(self.shares()[self.bob], 700)
        self.refused(400, "PATCH", f"{self.url}/costs/{cost}", {"split": self.split((self.bob, 99)),
                                                                "description": "Changed"})
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"][0]["description"], "Cab")
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"split": None})
        self.assertEqual(self.shares(), {self.ann: 250 * 1, self.bob: 500, self.cat: 250})   # four heads share it

    def test_settling_and_the_owe_mails_reflect_it(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": "10", "paid_by": self.ann,
                                              "split": self.split((self.bob, 70), (self.cat, 30))})
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle")
        owed = {m["to"].split("@")[0]: m["body"] for m in self.mails("owe")}
        self.assertEqual(sorted(owed), ["bob", "cat"])
        self.assertIn("£7.00", owed["bob"])
        self.assertIn("£3.00", owed["cat"])
        self.assertEqual(self.shares(), {self.ann: 0, self.bob: 700, self.cat: 300})

    def test_the_log_and_export_carry_it_and_old_exports_load(self):
        cost = self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": "10",
                                                     "split": self.split((self.bob, 70), (self.cat, 30))})["id"]
        self.assertEqual(self.ok("GET", f"{self.url}/costs/log")["log"][0]["after"]["split"],
                         self.split((self.bob, 70), (self.cat, 30)))
        data = self.ok("GET", "/export")
        costs = data["ledgers"][str(self.walk)]["costs"]
        self.assertEqual(costs[0]["split"], self.split((self.bob, 70), (self.cat, 30)))
        del costs[0]["split"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", f"{self.url}/costs")["costs"][0]["split"])


class PercentRoundingTest(unittest.TestCase):
    def test_nearest_penny_half_down_with_the_rest_to_the_first(self):
        part = lambda amount, *pairs: split_by_percent(amount, [{"member_id": m, "percent": p} for m, p in pairs])
        self.assertEqual(part(1000, (1, 70), (2, 30)), {1: 700, 2: 300})
        self.assertEqual(part(1, (1, 50), (2, 50)), {1: 1, 2: 0})
        self.assertEqual(part(7, (1, 60), (2, 40)), {1: 4, 2: 3})
        self.assertEqual(part(5, *[(i, 14) for i in range(1, 7)], (7, 16)), {1: 0, 2: 0, 3: 1, 4: 1, 5: 1, 6: 1, 7: 1})   # rounding gave 2 too many
        self.assertEqual(sum(part(5, *[(i, 14) for i in range(1, 7)], (7, 16)).values()), 5)
