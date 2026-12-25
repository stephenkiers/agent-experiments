"""Late drop-outs pay a part."""

import json
import unittest

from club.settings import StartupProblem
from support import AFTER, LATE, START, ClubTest


class LatePercentTest(ClubTest):
    config = {"late_dropout_percent": 50}

    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy = self.members("Ann Lee", "Bo Ray", "Cy Fox")
        self.walk = self.trip(places=6)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bo)

    def cost(self, amount, who=1, **extra):
        return self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": amount, **extra}, who=who)["id"]

    def shares(self, who=1):
        return {s["member_id"]: s for s in self.ok("GET", f"{self.url}/settlement", who=who)["shares"]}

    def test_the_example(self):
        self.join(self.walk, self.cy)
        self.set_time(LATE)
        self.leave(self.walk, self.cy)
        self.cost(9)
        shares = self.shares()
        self.assertEqual([shares[m]["owes_pence"] for m in (self.cy, self.ann, self.bo)], [150, 375, 375])
        self.assertEqual([shares[m]["late_dropout"] for m in (self.cy, self.ann, self.bo)], [True, False, False])
        mine = self.shares(self.cy)
        self.assertEqual(list(mine), [self.cy])
        self.assertEqual(mine[self.cy]["owes_pence"], 150)
        self.ok("GET", f"{self.url}/costs", who=self.cy)

    def test_guest_counts_in_what_would_be_owed(self):
        self.join(self.walk, self.cy, guest="Cyd")
        self.set_time(LATE)
        self.leave(self.walk, self.cy)
        self.cost(9)  # four heads: 225 each, Cy and guest 450, half is 225; 675 left for two
        shares = self.shares()
        self.assertEqual((shares[self.cy]["owes_pence"], shares[self.ann]["owes_pence"],
                          shares[self.bo]["owes_pence"]), (225, 338, 337))

    def test_zero_percent(self):
        (self.data / "config.json").write_text(json.dumps({"late_dropout_percent": 0}))
        self.open()
        self.join(self.walk, self.cy)
        self.set_time(LATE)
        self.leave(self.walk, self.cy)
        self.cost(9)
        shares = self.shares()
        self.assertEqual(set(shares), {1, self.ann, self.bo})
        self.assertEqual(self.shares(self.cy), {})
        self.ok("GET", f"{self.url}/costs", who=self.cy)
        self.cost(3, paid_by=self.cy)
        shares = self.shares()
        self.assertTrue(shares[self.cy]["late_dropout"])
        self.assertEqual(shares[self.cy]["owes_pence"], 0)
        self.assertEqual(shares[self.ann]["owes_pence"], 600)

    def test_hundred_changes_nothing(self):
        (self.data / "config.json").write_text(json.dumps({"late_dropout_percent": 100}))
        self.open()
        self.join(self.walk, self.cy)
        self.set_time(LATE)
        self.leave(self.walk, self.cy)
        self.cost(10)
        shares = self.shares()
        self.assertEqual([shares[m]["owes_pence"] for m in (self.cy, self.ann, self.bo)], [333, 334, 333])
        self.assertTrue(shares[self.cy]["late_dropout"])

    def test_pays_false_means_nothing_owed(self):
        (self.data / "config.json").write_text(json.dumps({"late_dropout_percent": 50, "late_dropout_pays": False}))
        self.open()
        self.join(self.walk, self.cy)
        self.set_time(LATE)
        self.leave(self.walk, self.cy)
        self.cost(9)
        shares = self.shares()
        self.assertEqual(set(shares), {1, self.ann, self.bo})
        self.assertFalse(shares[self.ann]["late_dropout"])

    def test_nobody_going_owes_the_whole(self):
        self.set_time(LATE)
        self.leave(self.walk, self.ann)
        self.leave(self.walk, self.bo)
        self.cost(6)
        shares = self.shares()
        self.assertEqual((shares[self.ann]["owes_pence"], shares[self.bo]["owes_pence"]), (300, 300))

    def test_shared_by_and_split_are_not_affected(self):
        self.join(self.walk, self.cy)
        self.set_time(LATE)
        self.leave(self.walk, self.cy)
        self.cost(8, shared_by=[self.ann, self.bo])
        shares = self.shares()
        self.assertEqual((shares[self.ann]["owes_pence"], shares[self.bo]["owes_pence"]), (400, 400))
        self.assertNotIn(self.cy, shares)

    def test_signing_up_again_is_not_late(self):
        self.join(self.walk, self.cy)
        self.set_time(LATE)
        self.leave(self.walk, self.cy)
        self.join(self.walk, self.cy)
        self.cost(9)
        shares = self.shares()
        self.assertEqual({m: (s["owes_pence"], s["late_dropout"]) for m, s in shares.items() if m}.get(self.cy),
                         (300, False))

    def test_settled_figures_stay(self):
        self.join(self.walk, self.cy)
        self.set_time(LATE)
        self.leave(self.walk, self.cy)
        self.cost(9)
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        (self.data / "config.json").write_text(json.dumps({"late_dropout_percent": 100}))
        self.open()
        self.assertEqual(self.shares()[self.cy]["owes_pence"], 150)
        self.assertTrue(self.shares()[self.cy]["late_dropout"])
        self.ok("POST", f"{self.url}/reopen")
        self.assertEqual(self.shares()[self.cy]["owes_pence"], 300)

    def test_bad_values_stop_the_server(self):
        for bad in [101, -1, 50.5, "50", True, None]:
            (self.data / "config.json").write_text(json.dumps({"late_dropout_percent": bad}))
            with self.assertRaises(StartupProblem):
                self.open()


if __name__ == "__main__":
    unittest.main()
