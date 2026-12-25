"""Late drop-outs paying a percent of their part (`late_dropout_percent`)."""

import json
import unittest

from club.settings import StartupProblem
from support import AFTER, LATE, ClubTest


class LatePercentBase(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy = self.members("Ann Lee", "Bo Ray", "Cy Fox")
        self.walk = self.trip()
        for who in (self.ann, self.bo, self.cy):
            self.join(self.walk, who)
        self.url = f"/trips/{self.walk}"

    def cost(self, pence, **extra):
        body = {"description": "x", "amount": pence / 100, **extra}
        return self.ok("POST", f"{self.url}/costs", body, who=self.ann)["id"]

    def settlement(self, who=1):
        return self.ok("GET", f"{self.url}/settlement", who=who)

    def owes(self, who=1):
        return {s["member_id"]: s["owes_pence"] for s in self.settlement(who)["shares"]}

    def drop_cy(self):
        self.set_time(LATE)
        self.leave(self.walk, self.cy)


class FiftyPercentTest(LatePercentBase):
    config = {"late_dropout_percent": 50}

    def test_example(self):
        self.cost(900)
        self.drop_cy()
        self.assertEqual(self.owes(), {self.ann: 375, self.bo: 375, self.cy: 150})
        flags = {s["member_id"]: s["late_dropout"] for s in self.settlement()["shares"]}
        self.assertEqual(flags, {self.ann: False, self.bo: False, self.cy: True})

    def test_shared_by_and_split_are_not_affected(self):
        self.cost(900, shared_by=[self.ann, self.cy])
        self.drop_cy()
        self.assertEqual(self.owes(), {self.ann: 450, self.cy: 450})

    def test_late_dropout_sees_costs_and_own_part(self):
        self.cost(900)
        self.drop_cy()
        self.ok("GET", f"{self.url}/costs", who=self.cy)
        self.assertEqual(self.owes(self.cy), {self.cy: 150})

    def test_settled_figures_are_kept_until_reopened(self):
        self.cost(900)
        self.drop_cy()
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(self.owes()[self.cy], 150)

    def test_signing_up_again_is_not_late(self):
        self.cost(900)
        self.drop_cy()
        self.join(self.walk, self.cy)
        self.assertEqual(self.owes(), {self.ann: 300, self.bo: 300, self.cy: 300})
        self.assertFalse(any(s["late_dropout"] for s in self.settlement()["shares"]))

    def test_nobody_going_late_drop_outs_owe_everything(self):
        self.cost(900)
        self.set_time(LATE)
        for who in (self.ann, self.bo, self.cy):
            self.leave(self.walk, who)
        self.assertEqual(self.owes(), {self.ann: 300, self.bo: 300, self.cy: 300})


class ZeroPercentTest(LatePercentBase):
    config = {"late_dropout_percent": 0}

    def test_late_dropout_owes_nothing_and_is_left_out(self):
        self.cost(900)
        self.drop_cy()
        shares = {s["member_id"]: s for s in self.settlement()["shares"]}
        self.assertEqual(set(shares), {self.ann, self.bo})
        self.assertEqual(shares[self.ann]["owes_pence"], 450)

    def test_listed_when_something_else_is_owed(self):
        self.cost(900)
        self.cost(500, shared_by=[self.cy])
        self.drop_cy()
        shares = {s["member_id"]: s for s in self.settlement()["shares"]}
        self.assertEqual(shares[self.cy]["owes_pence"], 500)
        self.assertTrue(shares[self.cy]["late_dropout"])


class NotPayingTest(LatePercentBase):
    config = {"late_dropout_pays": False, "late_dropout_percent": 50}

    def test_percent_makes_no_difference(self):
        self.cost(900)
        self.drop_cy()
        self.assertEqual(self.owes(), {self.ann: 450, self.bo: 450})
        self.assertFalse(any(s["late_dropout"] for s in self.settlement()["shares"]))


class DefaultTest(LatePercentBase):
    def test_default_changes_nothing(self):
        self.cost(900)
        self.drop_cy()
        self.assertEqual(self.owes(), {self.ann: 300, self.bo: 300, self.cy: 300})
        self.assertTrue(self.settlement()["shares"][2]["late_dropout"])


class BadPercentTest(ClubTest):
    def test_bad_values_stop_the_server(self):
        for bad in [-1, 101, 50.5, "50", None, True, [], 1e3]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"late_dropout_percent": bad}))
                with self.assertRaises(StartupProblem) as stopped:
                    self.open()
                self.assertNotIn("\n", str(stopped.exception))


if __name__ == "__main__":
    unittest.main()
