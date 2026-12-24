"""Shared costs, who owes whom, and settling up."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

from club.money import BadAmount, parse_amount, show_amount
from club.settings import StartupProblem
from club.settling import fewest_payments, split_equally
from support import AFTER, LATE, ClubTest


class MoneyTest(unittest.TestCase):
    def test_amounts_as_typed(self):
        for typed, pence in [("12.50", 1250), ("£12.50", 1250), ("12,5", 1250), (" 12 ", 1200), (12.5, 1250)]:
            with self.subTest(typed=typed):
                self.assertEqual(parse_amount(typed), pence)
        for typed in ["12.505", "-1", "abc", "", True, None]:
            with self.subTest(typed=typed), self.assertRaises(BadAmount):
                parse_amount(typed)
        self.assertEqual((show_amount(5, "£"), show_amount(-1234, "€")), ("£0.05", "-€12.34"))

    def test_split_gives_odd_pennies_to_the_first(self):
        self.assertEqual(split_equally(100, [1, 2, 3]), [34, 33, 33])

    def test_fewest_payments_finds_groups_that_cancel(self):
        balances = {1: 500, 2: -500, 3: 300, 4: -200, 5: -100}
        payments = fewest_payments([{"member_id": m, "balance_pence": b} for m, b in balances.items()])
        self.assertEqual(len(payments), 3)
        for p in payments:
            balances[p["from"]] += p["amount_pence"]
            balances[p["to"]] -= p["amount_pence"]
        self.assertFalse(any(balances.values()))


class CostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.url = f"/trips/{self.walk}"

    def cost(self, amount, who, **extra):
        return self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": amount, **extra},
                       who=who)["id"]

    def settlement(self, who=1):
        return self.ok("GET", f"{self.url}/settlement", who=who)

    def balances(self):
        return {s["member_id"]: s["balance_pence"] for s in self.settlement()["shares"]}

    def test_guest_share_is_paid_by_the_member(self):
        self.cost("30", self.ann)
        self.assertEqual(self.balances(), {self.ann: 2000, self.bob: -2000})
        self.assertEqual([(p["from"], p["to"], p["amount"]) for p in self.settlement()["payments"]],
                         [(self.bob, self.ann, "£20.00")])

    def test_a_member_sees_only_their_own_side(self):
        self.cost("30", 1, paid_by=self.ann)
        mine = self.settlement(self.bob)
        self.assertEqual([s["member_id"] for s in mine["shares"]], [self.bob])
        self.assertEqual(mine["payments"][0]["to_name"], "Ann L.")
        costs = self.ok("GET", f"{self.url}/costs", who=self.bob)
        self.assertEqual((costs["total_pence"], costs["costs"][0]["paid_by_name"]), (3000, "Ann L."))
        self.refused(403, "GET", f"{self.url}/costs", who=self.cat)
        self.refused(403, "GET", f"{self.url}/settlement", who=self.cat)

    def test_who_may_record_and_change(self):
        cost = self.cost("10", self.ann)
        url = f"{self.url}/costs/{cost}"
        good = {"description": "x", "amount": 1}
        self.refused(403, "POST", f"{self.url}/costs", good, who=self.cat)
        self.refused(403, "POST", f"{self.url}/costs", {**good, "paid_by": self.bob}, who=self.ann)
        self.refused(403, "PATCH", url, {"amount": 2}, who=self.bob)
        self.refused(403, "DELETE", url, who=self.bob)
        self.refused(404, "DELETE", f"{self.url}/costs/99")
        self.refused(404, "POST", f"{self.url}/costs", {**good, "paid_by": 99})
        for body in [{"amount": 1}, {"description": "x"}, {**good, "amount": 0}, {**good, "amount": "1.234"},
                     {**good, "paid_by": "2"}]:
            with self.subTest(body=body):
                self.refused(400, "POST", f"{self.url}/costs", body)

    def test_changes_are_recorded(self):
        cost = self.cost("10", self.ann)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"amount": "12.34"}, who=self.ann)
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"description": "Diesel"}, who=self.ann)
        self.assertEqual(self.ok("GET", f"{self.url}/costs")["total_pence"], 1234)
        self.ok("DELETE", f"{self.url}/costs/{cost}", who=self.ann)
        log = self.ok("GET", f"{self.url}/costs/log")["log"]
        self.assertEqual([entry["action"] for entry in log], ["added", "changed", "changed", "deleted"])
        self.assertEqual(log[-1]["before"]["description"], "Diesel")
        self.refused(403, "GET", f"{self.url}/costs/log", who=self.ann)

    def test_categories_totals_and_filter(self):
        fuel = self.cost("10", self.ann, category="travel")
        self.cost("5", self.ann, category="food")
        self.cost("2", self.ann, category="travel")
        plain = self.cost("1", self.ann)
        costs = self.ok("GET", f"{self.url}/costs", who=self.ann)
        self.assertEqual(costs["category_totals_pence"], {"travel": 1200, "food": 500, "uncategorised": 100})
        self.assertEqual(costs["costs"][0]["category"], "travel")
        self.assertIsNone(costs["costs"][3]["category"])
        food = self.ok("GET", f"{self.url}/costs?category=travel", who=self.ann)
        self.assertEqual((food["total_pence"], len(food["costs"])), (1200, 2))
        self.assertEqual(food["category_totals_pence"], costs["category_totals_pence"])
        self.refused(400, "GET", f"{self.url}/costs?category=fun", who=self.ann)
        self.ok("PATCH", f"{self.url}/costs/{plain}", {"category": "beds"}, who=self.ann)
        self.ok("PATCH", f"{self.url}/costs/{fuel}", {"category": None}, who=self.ann)
        self.ok("PATCH", f"{self.url}/costs/{fuel}", {"amount": "11"}, who=self.ann)
        totals = self.ok("GET", f"{self.url}/costs", who=self.ann)["category_totals_pence"]
        self.assertEqual(totals, {"travel": 200, "food": 500, "beds": 100, "uncategorised": 1100})

    def test_bad_category_is_refused(self):
        body = {"description": "Fuel", "amount": 1, "category": "fun"}
        self.refused(400, "POST", f"{self.url}/costs", body, who=self.ann)
        cost = self.cost("10", self.ann, category="food")
        self.refused(400, "PATCH", f"{self.url}/costs/{cost}", {"category": "fun", "amount": "99"}, who=self.ann)
        shown = self.ok("GET", f"{self.url}/costs", who=self.ann)
        self.assertEqual((shown["total_pence"], shown["costs"][0]["category"]), (1000, "food"))

    def test_settling_freezes_the_figures_and_mails_debtors(self):
        cost = self.cost("30", self.ann)
        self.refused(409, "POST", f"{self.url}/settle")
        self.set_time(AFTER)
        self.refused(403, "POST", f"{self.url}/settle", who=self.ann)
        self.ok("POST", f"{self.url}/settle")
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(self.mailed("owe"), ["bob"])
        self.assertEqual(self.mails("owe")[0]["subject"], "You owe £20.00 for Peak walk")
        self.assertTrue(self.settlement()["settled"])
        self.refused(409, "POST", f"{self.url}/costs", {"description": "x", "amount": 1})
        self.refused(409, "DELETE", f"{self.url}/costs/{cost}")
        self.ok("POST", f"{self.url}/reopen")
        self.assertFalse(self.settlement()["settled"])
        self.ok("DELETE", f"{self.url}/costs/{cost}")

    def test_late_drop_out_still_shares(self):
        self.cost("30", self.ann)
        self.set_time(LATE)
        self.leave(self.walk, self.bob)
        self.assertEqual(self.balances(), {self.ann: 2000, self.bob: -2000})
        self.assertEqual(self.settlement(self.bob)["shares"][0]["owes_pence"], 2000)

    def test_early_drop_out_does_not_share(self):
        self.cost("30", self.ann)
        self.leave(self.walk, self.bob)
        self.assertEqual(self.balances(), {self.ann: 0})
        self.assertEqual(self.settlement()["payments"], [])


class LateDropOutFreeTest(ClubTest):
    config = {"late_dropout_pays": False}

    def test_late_drop_out_pays_nothing(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        self.join(walk, ann)
        self.join(walk, bob)
        self.ok("POST", f"/trips/{walk}/costs", {"description": "x", "amount": 10}, who=ann)
        self.set_time(LATE)
        self.leave(walk, bob)
        self.refused(403, "GET", f"/trips/{walk}/costs", who=bob)


class SwappedRulesTest(ClubTest):
    def test_splitter_can_be_swapped_and_must_be_exact(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        (Path(folder.name) / "club_test_splitter.py").write_text(
            "def split(amount, people):\n    return [amount] + [0] * (len(people) - 1)\n")
        sys.path.insert(0, folder.name)
        self.addCleanup(sys.path.remove, folder.name)
        self.addCleanup(sys.modules.pop, "club_test_splitter", None)
        self.open(COST_SPLITTER="club_test_splitter")
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        self.join(walk, ann)
        self.join(walk, bob)
        self.ok("POST", f"/trips/{walk}/costs", {"description": "x", "amount": 10}, who=bob)
        shares = self.ok("GET", f"/trips/{walk}/settlement")["shares"]
        self.assertEqual([s["owes_pence"] for s in shares], [1000, 0])

    def test_module_that_cannot_be_loaded_stops_the_start(self):
        for name in ("COST_SPLITTER", "SETTLEMENT_PLANNER", "MAIL_SENDER"):
            with self.subTest(name=name), self.assertRaises(StartupProblem):
                self.open(**{name: "no_such_module_here"})


if __name__ == "__main__":
    unittest.main()


class ForeignCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def add(self, **body):
        return self.ok("POST", self.url, {"description": "Yurt", **body}, who=self.ann)["id"]

    def listed(self):
        return {c["id"]: c for c in self.ok("GET", self.url, who=self.ann)["costs"]}

    def test_conversion(self):
        cid = self.add(foreign_amount="1500", currency="kgs", rate="0.0091")
        cost = self.listed()[cid]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (1365, "1500.00", "KGS", "0.0091"))
        cid = self.add(foreign_amount=25.5, currency="HNL", rate=0.0091)
        self.assertEqual(self.listed()[cid]["rate"], "0.0091")

    def test_ordinary_cost_has_nulls(self):
        cid = self.add(amount="5")
        cost = self.listed()[cid]
        self.assertEqual((cost["foreign_amount"], cost["currency"], cost["rate"]), (None, None, None))

    def test_rounding_half_down(self):
        a = self.add(foreign_amount="3", currency="AAA", rate="0.005")      # 1.5p -> 1
        b = self.add(foreign_amount="5", currency="AAA", rate="0.005")      # 2.5p -> 2
        c = self.add(foreign_amount="1", currency="AAA", rate="0.0151")   # 1.51 -> 2
        listed = self.listed()
        self.assertEqual([listed[i]["amount_pence"] for i in (a, b, c)], [1, 2, 2])

    def test_half_penny_down(self):
        from fractions import Fraction
        from club.money import convert, round_pence
        self.assertEqual([round_pence(Fraction(n, 2)) for n in (3, 5, 7, 2)], [1, 2, 3, 1])
        self.assertEqual(convert(1, Fraction(1, 2)), 0)
        self.assertEqual(convert(1500 * 100, Fraction("0.0091")), 1365)

    def test_refused(self):
        bad = [
            {"amount": "5", "foreign_amount": "5", "currency": "KGS", "rate": "1"},
            {"foreign_amount": "5"}, {"currency": "KGS", "rate": "1"}, {"foreign_amount": "5", "rate": "1"},
            {"foreign_amount": "5", "currency": "KG", "rate": "1"},
            {"foreign_amount": "5", "currency": "KGS", "rate": "0"},
            {"foreign_amount": "5", "currency": "KGS", "rate": "-1"},
            {"foreign_amount": "5", "currency": "KGS", "rate": "abc"},
            {"foreign_amount": "5", "currency": "KGS", "rate": True},
            {"foreign_amount": "abc", "currency": "KGS", "rate": "1"},
        ]
        for body in bad:
            with self.subTest(body=body):
                result = self.refused(400, "POST", self.url, {"description": "Yurt", **body}, who=self.ann)
                self.assertTrue(result)

    def test_patch(self):
        cid = self.add(foreign_amount="1500", currency="KGS", rate="0.0091")
        path = f"{self.url}/{cid}"
        self.refused(400, "PATCH", path, {"currency": "HNL"}, who=self.ann)
        self.refused(400, "PATCH", path, {"amount": "5", "currency": "HNL", "rate": "1",
                                          "foreign_amount": "1"}, who=self.ann)
        self.ok("PATCH", path, {"description": "Tent"}, who=self.ann)
        self.assertEqual(self.listed()[cid]["amount_pence"], 1365)
        self.ok("PATCH", path, {"foreign_amount": "10", "currency": "hnl", "rate": 2}, who=self.ann)
        self.assertEqual((self.listed()[cid]["amount_pence"], self.listed()[cid]["currency"]), (2000, "HNL"))
        self.ok("PATCH", path, {"amount": "7"}, who=self.ann)
        cost = self.listed()[cid]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["rate"]), (700, None, None))

    def test_export_roundtrip_and_old_export(self):
        cid = self.add(foreign_amount="1500", currency="KGS", rate="0.0091")
        self.add(amount="3")
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        costs = data["ledgers"][str(self.walk)]["costs"]
        self.assertEqual(costs[0]["amount_pence"], 1365)
        self.assertEqual((costs[0]["currency"], costs[0]["rate"]), ("KGS", "0.0091"))
        old = json.loads(json.dumps(data))
        for c in old["ledgers"][str(self.walk)]["costs"]:
            for k in ("foreign_amount", "currency", "rate"):
                del c[k]
        source = self.data / "export.json"
        source.write_text(json.dumps(old))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        cost = self.listed()[cid]
        self.assertEqual((cost["amount_pence"], cost["currency"]), (1365, None))

    def test_settled_export_keeps_only_pence(self):
        self.join(self.walk, self.bob)
        self.add(amount="10")
        self.at(AFTER)
        self.ok("POST", f"/trips/{self.walk}/settle")
        data = self.ok("GET", "/export")
        payment = data["ledgers"][str(self.walk)]["settled"]["payments"][0]
        self.assertNotIn("amount", payment)
        self.assertEqual(payment["amount_pence"], 500)
        shown = self.ok("GET", f"/trips/{self.walk}/settlement", who=self.ann)["payments"][0]
        self.assertEqual(shown["amount"], "£5.00")


class SplitCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cat)
        self.url = f"/trips/{self.walk}"

    def part(self, member, percent):
        return {"member_id": member, "percent": percent}

    def add(self, amount, split, **extra):
        return self.ok("POST", f"{self.url}/costs", {"description": "Taxi", "amount": amount, "split": split,
                                                     **extra}, who=self.ann)["id"]

    def owes(self):
        shares = self.ok("GET", f"{self.url}/settlement")["shares"]
        return {s["member_id"]: s["owes_pence"] for s in shares}

    def listed(self):
        return {c["id"]: c for c in self.ok("GET", f"{self.url}/costs")["costs"]}

    def test_shared_by_percent_and_guests_take_no_part(self):
        cid = self.add("10", [self.part(self.bob, 70), self.part(self.cat, 30)])
        self.assertEqual(self.owes(), {self.bob: 700, self.cat: 300, self.ann: 0})
        self.assertEqual(self.listed()[cid]["split"], [self.part(self.bob, 70), self.part(self.cat, 30)])

    def test_leftover_penny_goes_to_the_first_listed(self):
        self.add("0.99", [self.part(self.cat, 33), self.part(self.bob, 33), self.part(self.ann, 34)])
        self.assertEqual(self.owes(), {self.cat: 34, self.bob: 32, self.ann: 33})
        self.assertEqual(sum(self.owes().values()), 99)

    def test_usual_cost_has_null_split_and_mixes_with_split_ones(self):
        plain = self.cost_plain()
        self.assertIsNone(self.listed()[plain]["split"])
        self.add("10", [self.part(self.cat, 100)])
        self.assertEqual(self.owes(), {self.ann: 100, self.bob: 200, self.cat: 1100})

    def cost_plain(self):
        return self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "4"}, who=self.ann)["id"]

    def test_bad_splits_are_refused(self):
        good = self.part(self.bob, 50)
        for split in [[], "x", [good], [good, good], [good, self.part(self.dan, 50)],
                      [good, self.part(self.cat, 0), self.part(self.ann, 50)],
                      [self.part(self.bob, 101)], [good, self.part(self.cat, 50.0)],
                      [good, self.part(self.cat, True)], [good, {"member_id": self.cat}],
                      [good, "x"], [good, self.part(str(self.cat), 50)], [self.part(self.bob, 60), self.part(self.cat, 60)]]:
            with self.subTest(split=split):
                body = self.refused(400, "POST", f"{self.url}/costs",
                                    {"description": "Taxi", "amount": "10", "split": split})
        self.assertEqual(self.listed(), {})

    def test_patch_sets_changes_and_clears_the_split(self):
        cid = self.cost_plain()
        path = f"{self.url}/costs/{cid}"
        self.refused(400, "PATCH", path, {"split": [self.part(self.dan, 100)]})
        self.assertIsNone(self.listed()[cid]["split"])
        self.ok("PATCH", path, {"split": [self.part(self.bob, 50), self.part(self.cat, 50)]})
        self.assertEqual(self.owes()[self.bob], 200)
        self.ok("PATCH", path, {"description": "Fuel again"})
        self.assertEqual(len(self.listed()[cid]["split"]), 2)
        self.ok("PATCH", path, {"split": None})
        self.assertIsNone(self.listed()[cid]["split"])
        self.assertEqual(self.owes(), {self.ann: 100, self.bob: 200, self.cat: 100})
        self.assertEqual(self.ok("GET", f"{self.url}/costs/log")["log"][-2]["after"]["split"][0]["percent"], 50)

    def test_settling_mails_and_export_carry_the_split(self):
        self.add("10", [self.part(self.cat, 100)])
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(self.mailed("owe"), ["cat"])
        self.assertEqual(self.mails("owe")[0]["subject"], "You owe £10.00 for Peak walk")
        data = self.ok("GET", "/export")
        self.assertEqual(data["ledgers"][str(self.walk)]["costs"][0]["split"], [self.part(self.cat, 100)])

    def test_export_roundtrip_and_old_export(self):
        self.add("10", [self.part(self.bob, 70), self.part(self.cat, 30)])
        self.cost_plain()
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        old = json.loads(json.dumps(data))
        for c in old["ledgers"][str(self.walk)]["costs"]:
            del c["split"]
        for name, content, expected in [("new", data, [self.part(self.bob, 70), self.part(self.cat, 30)]),
                                        ("old", old, None)]:
            source = self.data / f"{name}.json"
            source.write_text(json.dumps(content))
            fresh = self.data / name
            fresh.mkdir()
            self.data = fresh
            self.set_time("2027-04-01T12:00:00Z")
            self.open(IMPORT_FILE=str(source))
            self.assertEqual(self.listed()[1]["split"], expected)
