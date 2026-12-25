import json
from fractions import Fraction
import unittest
from club.money import pence_of
from support import ClubTest


class Rounding(unittest.TestCase):
    def test_half_down(self):
        self.assertEqual([pence_of(Fraction(n, 2)) for n in (1, 2, 3, 5)], [0, 1, 1, 2])
        self.assertEqual(pence_of(Fraction(151, 100)), 2)
        self.assertEqual(pence_of(Fraction(149, 100)), 1)


class ForeignCosts(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def add(self, **body):
        return self.ok("POST", self.url, {"description": "Taxi", **body})["id"]

    def costs(self):
        return {c["id"]: c for c in self.ok("GET", self.url)["costs"]}

    def test_conversion(self):
        a = self.add(foreign_amount="1500", currency="kgs", rate=0.0091)
        b = self.add(foreign_amount="25.50", currency="HNL", rate="0.0091")
        c = self.add(amount="5")
        costs = self.costs()
        self.assertEqual(costs[a]["amount_pence"], 1365)
        self.assertEqual((costs[a]["foreign_amount"], costs[a]["currency"], costs[a]["rate"]),
                         ("1500.00", "KGS", "0.0091"))
        self.assertEqual(costs[b]["amount_pence"], 23)    # 23.205p
        self.assertEqual((costs[c]["foreign_amount"], costs[c]["currency"], costs[c]["rate"]), (None, None, None))

    def test_half_penny_rounds_down(self):
        a = self.add(foreign_amount="1", currency="ABC", rate="0.025")   # 2.5p
        self.assertEqual(self.costs()[a]["amount_pence"], 2)

    def test_refusals(self):
        for body in ({"amount": "5", "foreign_amount": "5", "currency": "KGS", "rate": "1"},
                     {"foreign_amount": "5"}, {"foreign_amount": "5", "currency": "KGS"},
                     {"foreign_amount": "5", "currency": "KG", "rate": "1"},
                     {"foreign_amount": "5", "currency": "KGS", "rate": "0"},
                     {"foreign_amount": "5", "currency": "KGS", "rate": -1},
                     {"foreign_amount": "5", "currency": "KGS", "rate": "x"},
                     {"foreign_amount": "5", "currency": "KGS", "rate": True},
                     {"foreign_amount": "5.555", "currency": "KGS", "rate": "1"}):
            self.refused(400, "POST", self.url, {"description": "T", **body})

    def test_patch(self):
        a = self.add(foreign_amount="1500", currency="KGS", rate="0.0091")
        self.refused(400, "PATCH", f"{self.url}/{a}", {"currency": "HNL"})
        self.refused(400, "PATCH", f"{self.url}/{a}", {"amount": "3", "rate": "1"})
        self.ok("PATCH", f"{self.url}/{a}", {"description": "Bus"})
        self.assertEqual(self.costs()[a]["amount_pence"], 1365)
        self.ok("PATCH", f"{self.url}/{a}", {"foreign_amount": "100", "currency": "hnl", "rate": "0.03"})
        self.assertEqual(self.costs()[a]["amount_pence"], 300)
        self.ok("PATCH", f"{self.url}/{a}", {"amount": "7"})
        c = self.costs()[a]
        self.assertEqual((c["amount_pence"], c["foreign_amount"], c["currency"], c["rate"]), (700, None, None, None))

    def test_export(self):
        a = self.add(foreign_amount="1500", currency="KGS", rate="0.0091")
        export = self.ok("GET", "/export")
        cost = export["ledgers"][str(self.walk)]["costs"][0]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (1365, "1500.00", "KGS", "0.0091"))
        self.assertEqual(cost["foreign_amount_pence"], 150000)
        for k in ("foreign_amount", "foreign_amount_pence", "currency", "rate"):
            del cost[k]
        (self.data / "old.json").write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        self.assertIsNone(self.costs()[a]["currency"])
        self.assertEqual(self.costs()[a]["amount_pence"], 1365)
