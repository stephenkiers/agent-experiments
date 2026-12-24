"""Ticket 21: a cost shared unevenly."""

import json
import unittest
from tempfile import TemporaryDirectory

from club.startup import open_club
from support import AFTER, HOME, ClubTest


def part(member, percent):
    return {"member_id": member, "percent": percent}


class UnevenSplitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=4)
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.join(self.walk, self.dan)       # waiting
        self.url = f"/trips/{self.walk}/costs"

    def add(self, amount="10.00", **extra):
        return self.call("POST", self.url, {"description": "Taxi", "amount": amount, **extra})

    def owes(self):
        return {s["member_id"]: s["owes_pence"]
                for s in self.ok("GET", f"/trips/{self.walk}/settlement")["shares"]}

    def test_the_ticket_example(self):
        self.ok("POST", self.url, {"description": "Taxi", "amount": "10.00", "paid_by": self.ann,
                                   "split": [part(self.bob, 70), part(self.cat, 30)]})
        self.assertEqual(self.owes(), {self.ann: 0, self.bob: 700, self.cat: 300})
        payments = self.ok("GET", f"/trips/{self.walk}/settlement")["payments"]
        self.assertEqual(sorted((p["from"], p["amount_pence"]) for p in payments),
                         [(self.bob, 700), (self.cat, 300)])

    def test_odd_penny_goes_to_the_first_listed(self):
        self.add("0.03", paid_by=self.ann, split=[part(self.cat, 50), part(self.bob, 50)])
        self.assertEqual(self.owes()[self.cat], 2)
        self.assertEqual(self.owes()[self.bob], 1)
        self.add("3.33", paid_by=self.ann, split=[part(self.bob, 70), part(self.cat, 30)])
        self.assertEqual(self.owes()[self.bob], 1 + 234)
        self.assertEqual(self.owes()[self.cat], 2 + 99)

    def test_a_guest_takes_no_part_and_shares_still_add_up(self):
        self.add("10.00", split=[part(self.ann, 100)])
        self.assertEqual(self.owes()[self.ann], 1000)

    def test_usual_cost_alongside_an_uneven_one(self):
        self.add("30.00", paid_by=self.ann)                       # ann+guest+bob+cat... 4 heads
        self.add("10.00", paid_by=self.ann, split=[part(self.bob, 100)])
        owes = self.owes()
        self.assertEqual(owes[self.bob], 750 + 1000)

    def test_shown_in_the_list_and_cleared_with_null(self):
        cost = self.add(split=[part(self.bob, 60), part(self.cat, 40)])[1]["id"]
        self.add()
        costs = self.ok("GET", self.url)["costs"]
        self.assertEqual(costs[0]["split"], [part(self.bob, 60), part(self.cat, 40)])
        self.assertIsNone(costs[1]["split"])
        self.ok("PATCH", f"{self.url}/{cost}", {"split": None})
        self.assertIsNone(self.ok("GET", self.url)["costs"][0]["split"])
        self.assertEqual(self.owes()[self.bob], 500)    # two 10.00 costs, each shared by four heads

    def test_patch_sets_and_keeps_the_split(self):
        cost = self.add()[1]["id"]
        self.ok("PATCH", f"{self.url}/{cost}", {"split": [part(self.cat, 100)]})
        self.ok("PATCH", f"{self.url}/{cost}", {"amount": "20.00"})
        self.assertEqual(self.ok("GET", self.url)["costs"][0]["split"], [part(self.cat, 100)])
        self.assertEqual(self.owes()[self.cat], 2000)

    def test_bad_splits_are_refused_and_change_nothing(self):
        cost = self.add(split=[part(self.bob, 100)])[1]["id"]
        bad_ones = [
            [], "bob", {"member_id": self.bob, "percent": 100},
            [part(self.bob, 50), part(self.cat, 40)],            # not 100
            [part(self.bob, 60), part(self.cat, 60)],            # over 100
            [part(self.bob, 50), part(self.bob, 50)],            # twice
            [part(self.bob, 0), part(self.cat, 100)],            # zero
            [part(self.bob, 101)],
            [part(self.bob, -5), part(self.cat, 105)],
            [part(self.bob, 50.5), part(self.cat, 49.5)],
            [part(self.bob, "50"), part(self.cat, 50)],
            [part(self.bob, True)],
            [part(self.dan, 100)],                               # only waiting
            [part(999, 100)],
            [part("2", 100)],
            ["x"],
            [{"member_id": self.bob}],
        ]
        for bad in bad_ones:
            with self.subTest(bad=bad):
                status, reply = self.add(split=bad)
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
                self.refused(400, "PATCH", f"{self.url}/{cost}", {"description": "Changed", "split": bad})
        costs = self.ok("GET", self.url)["costs"]
        self.assertEqual([(c["description"], c["split"]) for c in costs], [("Taxi", [part(self.bob, 100)])])

    def test_settling_and_mails_reflect_it(self):
        self.add("10.00", paid_by=self.ann, split=[part(self.bob, 70), part(self.cat, 30)])
        self.set_time(AFTER)
        self.ok("POST", f"/trips/{self.walk}/settle")
        subjects = {m["to"]: m["subject"] for m in self.mails("owe")}
        self.assertEqual(subjects["bob@example.org"], "You owe £7.00 for Peak walk")
        self.assertEqual(subjects["cat@example.org"], "You owe £3.00 for Peak walk")
        self.assertEqual(len(subjects), 2)

    def test_export_carries_it_and_an_old_export_loads(self):
        self.add(split=[part(self.bob, 70), part(self.cat, 30)])
        export = self.ok("GET", "/export")
        ledgers = export["ledgers"]
        ledgers = list(ledgers.values()) if isinstance(ledgers, dict) else ledgers
        self.assertEqual(ledgers[0]["costs"][0]["split"], [part(self.bob, 70), part(self.cat, 30)])
        for ledger in ledgers:
            for item in ledger["costs"]:
                del item["split"]
            for entry in ledger["log"]:
                for side in ("before", "after"):
                    if entry.get(side):
                        entry[side].pop("split", None)
        path = self.data / "old.json"
        path.write_text(json.dumps(export))
        with TemporaryDirectory() as folder:
            office, _ = open_club({"DATA_DIR": folder, "ORGANISER_EMAIL": "boss@example.org",
                                   "IMPORT_FILE": str(path), "AUTH": "header"}, HOME)
            self.assertIsNone(next(iter(office.record.ledgers.values())).costs[0].split)


class SplitByNightsTest(ClubTest):
    config = {"split_by_nights": True}

    def test_uneven_cost_in_the_nights_settlement(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        self.join(walk, ann)
        self.join(walk, bob)
        self.ok("POST", f"/trips/{walk}/costs", {"description": "Taxi", "amount": "10.00", "paid_by": ann,
                                                 "split": [part(bob, 70), part(ann, 30)]})
        shares = {s["member_id"]: s["owes_pence"] for s in self.ok("GET", f"/trips/{walk}/settlement")["shares"]}
        self.assertEqual(shares, {ann: 300, bob: 700})


if __name__ == "__main__":
    unittest.main()
