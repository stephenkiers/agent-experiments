"""A cost shared equally by some of the members, by head."""

import json
import unittest

from support import AFTER, ClubTest


class SharedByTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip()
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.url = f"/trips/{self.walk}"

    def cost(self, pence, shared_by, **extra):
        body = {"description": "Cable car", "amount": pence / 100, "shared_by": shared_by, **extra}
        return self.ok("POST", f"{self.url}/costs", body, who=self.ann)["id"]

    def owes(self, who=1):
        shares = self.ok("GET", f"{self.url}/settlement", who=who)["shares"]
        return {s["member_id"]: s["owes_pence"] for s in shares if s["owes_pence"]}

    def listed(self):
        return self.ok("GET", f"{self.url}/costs")["costs"][0]["shared_by"]

    def test_example_guest_counts_and_pennies_follow_sign_up_order(self):
        self.cost(1000, [self.bob, self.ann])
        self.assertEqual(self.owes(), {self.ann: 667, self.bob: 333})
        self.assertEqual(self.listed(), [self.bob, self.ann])

    def test_null_shares_the_usual_way(self):
        self.cost(1000, None)
        self.assertIsNone(self.listed())
        self.assertEqual(self.owes(), {self.ann: 500, self.bob: 250, self.cat: 250})

    def test_bad_lists_are_refused(self):
        a, b = self.ann, self.bob
        for bad in [[], {}, "x", 0, [str(a)], [True], [a, a], [a, 1.5], [self.dan], [999], [a, self.dan]]:
            with self.subTest(bad=bad):
                body = {"description": "x", "amount": 1, "shared_by": bad}
                self.assertTrue(self.refused(400, "POST", f"{self.url}/costs", body))
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["costs"], [])

    def test_both_given_is_refused_but_one_null_is_fine(self):
        both = {"description": "x", "amount": 1, "shared_by": [self.ann],
                "split": [{"member_id": self.ann, "percent": 100}]}
        self.refused(400, "POST", f"{self.url}/costs", both)
        cost = self.cost(1000, [self.ann])
        url = f"{self.url}/costs/{cost}"
        self.refused(400, "PATCH", url, {"shared_by": [self.ann], "split": both["split"]}, who=self.ann)
        self.ok("PATCH", url, {"shared_by": [self.ann], "split": None}, who=self.ann)

    def test_patch_replaces_the_other_kind_and_leaves_alone_when_not_mentioned(self):
        cost = self.cost(1000, [self.bob])
        url = f"{self.url}/costs/{cost}"
        self.ok("PATCH", url, {"description": "Lift"}, who=self.ann)
        self.assertEqual(self.listed(), [self.bob])
        split = [{"member_id": self.cat, "percent": 100}]
        self.ok("PATCH", url, {"split": split}, who=self.ann)
        first = self.ok("GET", f"{self.url}/costs")["costs"][0]
        self.assertIsNone(first["shared_by"])
        self.assertEqual(first["split"], split)
        self.ok("PATCH", url, {"shared_by": [self.bob, self.cat]}, who=self.ann)
        first = self.ok("GET", f"{self.url}/costs")["costs"][0]
        self.assertIsNone(first["split"])
        self.assertEqual(self.owes(), {self.bob: 500, self.cat: 500})
        self.ok("PATCH", url, {"shared_by": None}, who=self.ann)
        self.assertEqual(self.owes(), {self.ann: 500, self.bob: 250, self.cat: 250})

    def test_someone_no_longer_going_counts_once_after_those_going(self):
        self.cost(1000, [self.cat, self.bob, self.ann])
        self.leave(self.walk, self.cat)
        # heads: Ann, Gus, Bob, then Cat: 250 each, Cat last
        self.assertEqual(self.owes(), {self.ann: 500, self.bob: 250, self.cat: 250})
        mine = self.ok("GET", f"{self.url}/settlement", who=self.cat)
        self.assertEqual([s["owes_pence"] for s in mine["shares"]], [250])
        self.assertEqual(len(self.ok("GET", f"{self.url}/costs", who=self.cat)["costs"]), 1)

    def test_odd_penny_goes_to_going_before_gone(self):
        self.cost(101, [self.cat, self.bob])
        self.leave(self.walk, self.cat)
        self.assertEqual(self.owes(), {self.bob: 51, self.cat: 50})

    def test_guest_joining_later_counts(self):
        self.cost(900, [self.bob, self.cat])
        self.assertEqual(self.owes(), {self.bob: 450, self.cat: 450})
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Gil"}, who=self.bob)
        self.assertEqual(self.owes(), {self.bob: 600, self.cat: 300})

    def test_mails_on_settling(self):
        self.cost(1000, [self.bob, self.ann])
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(sorted(m["subject"] for m in self.mails("owe")),
                         ["You owe £3.33 for Peak walk"])

    def test_export_carries_it_and_old_exports_still_load(self):
        self.cost(1000, [self.bob, self.ann])
        export = self.ok("GET", "/export")
        cost = export["ledgers"][str(self.walk)]["costs"][0]
        self.assertEqual(cost["shared_by"], [self.bob, self.ann])
        for name, expected in [("new", [self.bob, self.ann]), ("old", None)]:
            if name == "old":
                del cost["shared_by"]
            path = self.data / f"{name}.json"
            path.write_text(json.dumps(export))
            (self.data / "state.json").unlink()
            self.open(IMPORT_FILE=str(path))
            self.assertEqual(self.listed(), expected)


if __name__ == "__main__":
    unittest.main()
