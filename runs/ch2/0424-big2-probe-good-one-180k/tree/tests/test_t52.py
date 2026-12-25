import json

from club.settings import StartupProblem
from support import AFTER, LATE, ClubTest


class Base(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy = self.members("Ann Lee", "Bo Ray", "Cy Dee")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}"
        for m in (self.ann, self.bo, self.cy):
            self.join(self.walk, m)

    def cost(self, amount="9", who=None, **more):
        return self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": amount, **more},
                       who=who or self.ann)["id"]

    def shares(self, who=1):
        return {s["member_id"]: s for s in self.ok("GET", f"{self.url}/settlement", who=who)["shares"]}

    def owes(self, who=1):
        return {m: s["owes_pence"] for m, s in self.shares(who).items()}

    def cy_leaves_late(self):
        self.set_time(LATE)
        self.leave(self.walk, self.cy)


class Half(Base):
    config = {"late_dropout_percent": 50}

    def test_the_example(self):
        self.cost("9")
        self.cy_leaves_late()
        self.assertEqual(self.owes(), {self.ann: 375, self.bo: 375, self.cy: 150})
        s = self.shares()
        self.assertEqual([s[m]["late_dropout"] for m in (self.ann, self.bo, self.cy)], [False, False, True])
        self.assertEqual(sum(self.owes().values()), 900)

    def test_guest_counts_in_their_part(self):
        self.leave(self.walk, self.cy)
        self.join(self.walk, self.cy, guest="Gus")
        self.cost("12")
        self.cy_leaves_late()                    # four heads: 300 each today; Cy and Gus 600
        self.assertEqual(self.owes(), {self.ann: 450, self.bo: 450, self.cy: 300})

    def test_split_and_shared_by_are_not_affected(self):
        self.cost("10", split=[{"member_id": self.ann, "percent": 50}, {"member_id": self.cy, "percent": 50}])
        self.cost("6", shared_by=[self.bo, self.cy])
        self.cy_leaves_late()
        self.assertEqual(self.owes(), {self.ann: 500, self.cy: 500 + 300, self.bo: 300})

    def test_each_cost_by_itself_and_odd_pennies(self):
        self.cost("0.10")
        self.cost("0.05")
        self.cy_leaves_late()
        # 10p: 4,3,3 today; Cy 3 -> 1.5 rounds down to 1; rest 9 over two: 5,4.
        # 5p: 2,2,1 today; Cy 1 -> 0.5 rounds down to 0; rest 5 over two: 3,2.
        self.assertEqual(self.owes(), {self.ann: 8, self.bo: 6, self.cy: 1})

    def test_nobody_going_late_drop_outs_owe_it_all(self):
        self.cost("9")
        self.set_time(LATE)
        for m in (self.ann, self.bo, self.cy):
            self.leave(self.walk, m)
        self.assertEqual(self.owes(), {self.ann: 300, self.bo: 300, self.cy: 300})

    def test_back_again_is_not_a_late_drop_out(self):
        self.cost("9")
        self.cy_leaves_late()
        self.join(self.walk, self.cy)
        self.assertEqual(self.owes(), {self.ann: 300, self.bo: 300, self.cy: 300})
        self.assertFalse(self.shares()[self.cy]["late_dropout"])

    def test_they_see_costs_and_their_own_part(self):
        self.cost("9")
        self.cy_leaves_late()
        self.ok("GET", f"{self.url}/costs", who=self.cy)
        mine = self.shares(self.cy)
        self.assertEqual(list(mine), [self.cy])
        self.assertEqual((mine[self.cy]["owes_pence"], mine[self.cy]["late_dropout"]), (150, True))

    def test_settled_figures_are_kept_until_reopened(self):
        self.cost("9")
        self.cy_leaves_late()
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        (self.data / "config.json").write_text(json.dumps({"late_dropout_percent": 100}))
        self.open()
        self.assertEqual(self.owes()[self.cy], 150)
        self.ok("POST", f"{self.url}/reopen")
        self.assertEqual(self.owes()[self.cy], 300)


class Nothing(Base):
    config = {"late_dropout_percent": 0}

    def test_owe_nothing_and_not_listed(self):
        self.cost("9")
        self.cy_leaves_late()
        self.assertEqual(self.owes(), {self.ann: 450, self.bo: 450})
        self.assertEqual(self.ok("GET", f"{self.url}/settlement", who=self.cy)["shares"], [])
        self.ok("GET", f"{self.url}/costs", who=self.cy)

    def test_listed_when_they_paid_something(self):
        self.cost("3", who=self.cy)
        self.cost("9")
        self.cy_leaves_late()
        s = self.shares()
        self.assertEqual((s[self.cy]["owes_pence"], s[self.cy]["paid_pence"], s[self.cy]["late_dropout"]),
                         (0, 300, True))
        self.assertEqual(s[self.ann]["owes_pence"] + s[self.bo]["owes_pence"], 1200)


class Free(Base):
    config = {"late_dropout_pays": False, "late_dropout_percent": 50}

    def test_pays_nothing_whatever_the_percent(self):
        self.cost("9")
        self.cy_leaves_late()
        self.assertEqual(self.owes(), {self.ann: 450, self.bo: 450})
        self.refused(403, "GET", f"{self.url}/costs", who=self.cy)


class Default(Base):
    def test_default_changes_nothing(self):
        self.cost("9")
        self.cy_leaves_late()
        self.assertEqual(self.owes(), {self.ann: 300, self.bo: 300, self.cy: 300})
        self.assertTrue(self.shares()[self.cy]["late_dropout"])


class Setting(ClubTest):
    def test_bad_values_stop_the_start(self):
        for bad in (-1, 101, 50.5, "50", True, None, []):
            (self.data / "config.json").write_text(json.dumps({"late_dropout_percent": bad}))
            with self.assertRaises(StartupProblem) as caught:
                self.open()
            self.assertNotIn("\n", str(caught.exception))
        for good in (0, 1, 100):
            (self.data / "config.json").write_text(json.dumps({"late_dropout_percent": good}))
            self.open()
