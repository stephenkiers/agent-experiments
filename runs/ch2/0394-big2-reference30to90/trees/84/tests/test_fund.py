"""The club fund: a percent of a trip's costs, recorded as one cost."""

import json
import tempfile
import unittest
from pathlib import Path

from club.settings import StartupProblem
from club.startup import open_club
from support import HOME, ClubTest


class FundTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}"
        self.hut = self.cost("100", "beds")
        self.food = self.cost("40", "food")

    def cost(self, amount, category=None):
        body = {"description": "Thing", "amount": amount}
        if category:
            body["category"] = category
        return self.ok("POST", f"{self.url}/costs", body, who=self.ann)["id"]

    def fund(self, **body):
        return self.ok("POST", f"{self.url}/fund", {"held_by": self.ann, **body})

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def test_amount_and_cost(self):
        reply = self.fund(percent=5)
        self.assertEqual(reply["amount_pence"], 700)
        made = next(c for c in self.costs() if c["id"] == reply["cost_id"])
        self.assertEqual((made["description"], made["category"], made["paid_by"], made["fund_percent"]),
                         ("Club fund", "other", self.ann, 5))
        self.assertEqual([c["fund_percent"] for c in self.costs() if c["id"] != reply["cost_id"]], [None, None])

    def test_leave_out(self):
        self.assertEqual(self.fund(percent=5, leave_out=["beds"])["amount_pence"], 200)

    def test_uncategorised_always_counted(self):
        self.cost("10")
        self.assertEqual(self.fund(percent=10, leave_out=["beds", "food", "other", "travel"])["amount_pence"], 100)

    def test_again_changes_same_cost_and_ignores_itself(self):
        first = self.fund(percent=5)
        second = self.fund(percent=10, held_by=self.bob)
        self.assertEqual(second, {"cost_id": first["cost_id"], "amount_pence": 1400})
        fund = [c for c in self.costs() if c["fund_percent"] is not None]
        self.assertEqual([(c["paid_by"], c["fund_percent"]) for c in fund], [(self.bob, 10)])
        self.assertEqual(self.ok("GET", f"/accounts?year=2027")["trips"][0]["fund_pence"], 1400)

    def test_other_changes_leave_it_alone(self):
        made = self.fund(percent=5)
        self.ok("PATCH", f"{self.url}/costs/{self.food}", {"amount": "400"}, who=self.ann)
        self.ok("DELETE", f"{self.url}/costs/{self.hut}", who=self.ann)
        fund = next(c for c in self.costs() if c["id"] == made["cost_id"])
        self.assertEqual(fund["amount_pence"], 700)

    def test_deleted_makes_new(self):
        made = self.fund(percent=5)
        self.ok("DELETE", f"{self.url}/costs/{made['cost_id']}")
        self.assertNotEqual(self.fund(percent=5)["cost_id"], made["cost_id"])

    def test_changing_amount_by_hand_makes_it_ordinary(self):
        made = self.fund(percent=5)
        self.ok("PATCH", f"{self.url}/costs/{made['cost_id']}", {"amount": "9"})
        self.assertEqual([c["fund_percent"] for c in self.costs()], [None] * 3)
        new = self.fund(percent=5)
        self.assertNotEqual(new["cost_id"], made["cost_id"])
        self.assertEqual(new["amount_pence"], 745)  # the hand-changed one is an ordinary cost now: 5% of 14900

    def test_changing_description_keeps_it(self):
        made = self.fund(percent=5)
        self.ok("PATCH", f"{self.url}/costs/{made['cost_id']}", {"description": "Ropes"})
        self.assertEqual(self.fund(percent=5)["cost_id"], made["cost_id"])

    def test_refusals(self):
        self.refused(403, "POST", f"{self.url}/fund", {"percent": 5, "held_by": self.ann}, who=self.ann)
        self.refused(404, "POST", "/trips/99/fund", {"percent": 5, "held_by": self.ann})
        self.refused(400, "POST", f"{self.url}/fund", {"held_by": self.ann})  # no percent, none set
        for percent in (0, -1, 101, 2.55, "5", True, [5]):
            with self.subTest(percent=percent):
                self.refused(400, "POST", f"{self.url}/fund", {"percent": percent, "held_by": self.ann})
        for leave in ("beds", ["fuel"], [1], {"a": 1}):
            with self.subTest(leave=leave):
                self.refused(400, "POST", f"{self.url}/fund",
                             {"percent": 5, "held_by": self.ann, "leave_out": leave})
        for held in (None, 99, "1", True):
            with self.subTest(held=held):
                self.refused(400, "POST", f"{self.url}/fund", {"percent": 5, "held_by": held})
        self.refused(400, "POST", f"{self.url}/fund", {"percent": 5})
        self.assertEqual(len(self.costs()), 2)
        self.assertEqual(self.fund(percent=0.1)["amount_pence"], 14)
        self.assertEqual(self.fund(percent=100)["amount_pence"], 14000)

    def test_less_than_a_penny_and_no_costs(self):
        empty = self.trip(title="Empty")
        self.refused(409, "POST", f"/trips/{empty}/fund", {"percent": 5, "held_by": self.ann})
        self.refused(409, "POST", f"{self.url}/fund", {"percent": 5, "held_by": self.ann,
                                                       "leave_out": ["beds", "food"]})
        self.assertEqual(self.ok("GET", f"/trips/{empty}/costs")["costs"], [])
        self.assertEqual(len(self.costs()), 2)

    def test_settled_refused_and_works_after_trip(self):
        self.fund(percent=5)
        self.at("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle", {})
        self.refused(409, "POST", f"{self.url}/fund", {"percent": 6, "held_by": self.ann})

    def test_settlement_log_and_accounts(self):
        self.fund(percent=5)
        balances = {s["member_id"]: s["balance_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}
        self.assertEqual(balances, {self.ann: 14000 + 700 - 7350, self.bob: -7350})
        self.assertEqual(self.ok("GET", f"{self.url}/costs/log")["log"][-1]["after"]["fund_percent"], 5)
        accounts = self.ok("GET", "/accounts?year=2027")
        self.assertEqual((accounts["fund_pence"], accounts["trips"][0]["fund_pence"]), (700, 700))
        other = self.trip(title="Other")
        self.join(other, self.ann)
        self.ok("POST", f"/trips/{other}/costs", {"description": "x", "amount": "1"}, who=self.ann)
        trips = self.ok("GET", "/accounts?year=2027")["trips"]
        self.assertEqual(sorted(t["fund_pence"] for t in trips), [0, 700])

    def test_export_keeps_fund_and_old_export_loads(self):
        made = self.fund(percent=5)
        export = self.ok("GET", "/export")
        saved = export["ledgers"][str(self.walk)]["costs"]
        self.assertEqual([c.get("fund_percent") for c in saved], [None, None, 5])
        for ledger in export["ledgers"].values():
            for c in ledger["costs"]:
                c.pop("fund_percent", None)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "export.json"
            path.write_text(json.dumps(export))
            office, _ = open_club({"DATA_DIR": str(Path(folder) / "d"), "IMPORT_FILE": str(path),
                                   "ORGANISER_EMAIL": "boss@example.org"}, HOME)
            self.assertEqual(len(office.record.ledgers[self.walk].costs), 3)
            self.assertIsNone(office.record.ledgers[self.walk].cost(made["cost_id"]).fund_percent)


class FundSettingTest(ClubTest):
    config = {"fund_percent": 2.5}

    def test_setting_is_the_default(self):
        ann, = self.members("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        self.ok("POST", f"/trips/{walk}/costs", {"description": "x", "amount": "100"}, who=ann)
        self.assertEqual(self.ok("POST", f"/trips/{walk}/fund", {"held_by": ann})["amount_pence"], 250)
        self.assertEqual(self.ok("POST", f"/trips/{walk}/fund", {"held_by": ann, "percent": 10})["amount_pence"], 1000)


class FundBadSettingTest(unittest.TestCase):
    def test_bad_values_stop_the_server(self):
        for value in (0, 101, "5", True, 1.25, [5]):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as folder:
                (Path(folder) / "config.json").write_text(json.dumps({"fund_percent": value}))
                with self.assertRaises(StartupProblem) as raised:
                    open_club({"DATA_DIR": folder}, HOME)
                self.assertNotIn("\n", str(raised.exception))

    def test_null_is_fine(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "config.json").write_text('{"fund_percent": null}')
            open_club({"DATA_DIR": folder}, HOME)


if __name__ == "__main__":
    unittest.main()
