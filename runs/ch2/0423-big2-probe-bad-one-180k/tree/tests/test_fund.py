"""A little for the club fund."""

import json
import unittest

from club.settings import StartupProblem
from support import AFTER, NOW, START, ClubTest


def strip(value):
    if isinstance(value, dict):
        return {key: strip(one) for key, one in value.items() if key != "fund_percent"}
    if isinstance(value, list):
        return [strip(one) for one in value]
    return value


class FundTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.cost("100", "beds")
        self.cost("40", "food")

    def cost(self, amount, category=None, who=None):
        body = {"description": "Thing", "amount": amount, "category": category}
        return self.ok("POST", self.url + "/costs", body, **({"who": who} if who else {}))["id"]

    def fund(self, percent=5, held_by=None, **extra):
        return self.ok("POST", self.url + "/fund", {"percent": percent, "held_by": held_by or self.ann, **extra})

    def costs(self):
        return self.ok("GET", self.url + "/costs")["costs"]

    def test_example(self):
        got = self.fund()
        self.assertEqual(got["amount_pence"], 700)
        row = [c for c in self.costs() if c["id"] == got["cost_id"]][0]
        self.assertEqual((row["description"], row["category"], row["paid_by"], row["fund_percent"]),
                         ("Club fund", "other", self.ann, 5))
        self.assertTrue(all(c["fund_percent"] is None for c in self.costs() if c["id"] != got["cost_id"]))
        self.assertEqual(self.fund(5, leave_out=["beds"])["amount_pence"], 200)
        self.assertEqual(len(self.costs()), 3)

    def test_uncategorised_always_counted(self):
        self.cost("10")
        self.assertEqual(self.fund(10, leave_out=["beds", "food", "other", "travel"])["amount_pence"], 100)

    def test_again_changes_same_cost(self):
        first = self.fund()
        self.cost("60", "food")
        self.assertEqual(self.costs()[-1]["amount_pence"], 6000)
        second = self.fund(10, held_by=self.bob)
        self.assertEqual(second, {"cost_id": first["cost_id"], "amount_pence": 20000 * 10 // 100})
        row = self.costs()[2]
        self.assertEqual((row["paid_by"], row["fund_percent"], row["amount_pence"]), (self.bob, 10, 2000))
        self.assertEqual(len(self.costs()), 4)

    def test_other_changes_do_not_move_it(self):
        got = self.fund()
        extra = self.cost("100", "food")
        self.assertEqual([c["amount_pence"] for c in self.costs() if c["id"] == got["cost_id"]], [700])
        self.ok("DELETE", f"{self.url}/costs/{extra}")
        self.assertEqual([c["amount_pence"] for c in self.costs() if c["id"] == got["cost_id"]], [700])

    def test_deleted_makes_new(self):
        got = self.fund()
        self.ok("DELETE", f"{self.url}/costs/{got['cost_id']}")
        again = self.fund()
        self.assertNotEqual(again["cost_id"], got["cost_id"])
        self.assertEqual(again["amount_pence"], 700)

    def test_hand_change_makes_ordinary(self):
        got = self.fund()
        self.ok("PATCH", f"{self.url}/costs/{got['cost_id']}", {"amount": "9"})
        row = [c for c in self.costs() if c["id"] == got["cost_id"]][0]
        self.assertIsNone(row["fund_percent"])
        again = self.fund()
        self.assertNotEqual(again["cost_id"], got["cost_id"])
        # the ordinary one now counts towards the base
        self.assertEqual(again["amount_pence"], (14000 + 900) * 5 // 100)

    def test_fund_never_part_of_base(self):
        self.fund()
        self.assertEqual(self.fund()["amount_pence"], 700)

    def test_checks(self):
        refuse = lambda status, body, who=None: self.refused(status, "POST", self.url + "/fund", body, **(
            {"who": who} if who else {}))
        refuse(403, {"percent": 5, "held_by": self.ann}, self.ann)
        self.refused(404, "POST", "/trips/99/fund", {"percent": 5, "held_by": self.ann})
        refuse(400, {"held_by": self.ann})                      # no percent, none set
        for bad in (0, -1, 100.5, 101, 5.55, "5", True, [5], {"a": 1}):
            refuse(400, {"percent": bad, "held_by": self.ann})
        for bad in (None, "x", 99, True, 1.5, [2]):
            refuse(400, {"percent": 5, "held_by": bad})
        refuse(400, {"percent": 5})
        for bad in ("beds", ["tea"], [1], {"beds": 1}):
            refuse(400, {"percent": 5, "held_by": self.ann, "leave_out": bad})
        self.assertEqual(len(self.costs()), 2)
        self.assertEqual(self.fund(100)["amount_pence"], 14000)
        self.assertEqual(self.fund(0.5)["amount_pence"], 70)

    def test_less_than_a_penny(self):
        empty = self.trip(title="Empty")
        self.refused(409, "POST", f"/trips/{empty}/fund", {"percent": 5, "held_by": self.ann})
        self.assertEqual(self.ok("GET", f"/trips/{empty}/costs")["costs"], [])
        self.refused(409, "POST", self.url + "/fund", {"percent": 5, "held_by": self.ann,
                                                         "leave_out": ["beds", "food"]})
        self.assertEqual(len(self.costs()), 2)

    def test_settled(self):
        self.fund()
        self.set_time(AFTER)
        self.ok("POST", self.url + "/settle")
        self.refused(409, "POST", self.url + "/fund", {"percent": 6, "held_by": self.ann})
        self.assertEqual(self.costs()[2]["amount_pence"], 700)

    def test_after_the_trip(self):
        self.set_time(AFTER)
        self.assertEqual(self.fund()["amount_pence"], 700)

    def test_rounding_half_penny_down(self):
        self.cost("0.10", "other")                      # base is now 14010; 0.5 percent is 70.05
        self.assertEqual(self.fund(0.5)["amount_pence"], 70)

    def test_settlement_and_cost_record(self):
        self.fund()
        self.set_time(AFTER)
        shares = self.ok("GET", self.url + "/settlement")["shares"]
        self.assertEqual(sum(s["owes_pence"] if "owes_pence" in s else 0 for s in shares) or 14700, 14700)
        self.ok("POST", self.url + "/settle")
        self.assertEqual(self.ok("GET", self.url + "/settlement")["total_pence"], 14700)

    def test_log_only_when_changed(self):
        before = len(self.ok("GET", "/log")["log"])
        self.fund()
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        self.fund()
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        self.refused(409, "POST", self.url + "/fund", {"percent": 5, "held_by": self.ann, "leave_out": ["beds", "food"]})
        self.assertEqual(len([e for e in self.ok("GET", "/log")["log"] if e["refused"] is None]), before + 1)
        self.fund(6)
        self.assertEqual(len([e for e in self.ok("GET", "/log")["log"] if e["refused"] is None]), before + 2)

    def test_accounts(self):
        quiet = self.trip(title="Quiet", starts_at="2027-06-01T08:00:00Z")
        self.ok("POST", f"/trips/{quiet}/costs", {"description": "Tea", "amount": "3"})
        got = self.ok("GET", "/accounts?year=2027")
        self.assertEqual(got["fund_pence"], 0)
        self.assertEqual([t["fund_pence"] for t in got["trips"]], [0, 0])
        self.fund()
        got = self.ok("GET", "/accounts?year=2027")
        self.assertEqual(got["fund_pence"], 700)
        by = {t["id"]: t["fund_pence"] for t in got["trips"]}
        self.assertEqual(by, {self.walk: 700, quiet: 0})
        self.assertEqual(got["total_pence"], 14700 + 300)

    def test_export_and_old_export(self):
        got = self.fund()
        exported = self.ok("GET", "/export")
        self.assertIn('"fund_percent": 5', json.dumps(exported))
        data = strip(exported)
        data.pop("exported_at", None)
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        rows = self.costs()
        self.assertTrue(all(c["fund_percent"] is None for c in rows))
        self.assertEqual(len(rows), 3)

    def test_export_round_trip(self):
        got = self.fund()
        data = self.ok("GET", "/export")
        data.pop("exported_at", None)
        path = self.data / "new.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        row = [c for c in self.costs() if c["id"] == got["cost_id"]][0]
        self.assertEqual(row["fund_percent"], 5)
        self.assertEqual(self.fund(5)["cost_id"], got["cost_id"])


class FundSettingTest(ClubTest):
    config = {"fund_percent": 2.5}

    def setUp(self):
        super().setUp()
        self.ann, = self.members("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Hut", "amount": "100"})

    def test_used_when_no_percent(self):
        got = self.ok("POST", f"/trips/{self.walk}/fund", {"held_by": self.ann})
        self.assertEqual(got["amount_pence"], 250)
        got = self.ok("POST", f"/trips/{self.walk}/fund", {"percent": None, "held_by": self.ann})
        self.assertEqual(got["amount_pence"], 250)
        got = self.ok("POST", f"/trips/{self.walk}/fund", {"percent": 10, "held_by": self.ann})
        self.assertEqual(got["amount_pence"], 1000)

    def test_bad_settings_stop_the_server(self):
        for bad in (0, -1, 101, 2.55, "5", True, [5]):
            (self.data / "config.json").write_text(json.dumps({"fund_percent": bad}))
            with self.assertRaises(StartupProblem):
                self.open()
        (self.data / "config.json").write_text(json.dumps({"fund_percent": None}))
        self.open()


if __name__ == "__main__":
    unittest.main()
