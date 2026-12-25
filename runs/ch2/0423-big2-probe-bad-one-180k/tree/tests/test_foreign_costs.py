"""Costs paid in another currency."""

import json
import unittest

from support import ClubTest


class ForeignCostTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def add(self, **body):
        return self.ok("POST", self.url, {"description": "Hut", **body}, who=self.ann)["id"]

    def one(self, **body):
        cost = self.add(**body)
        return self.costs()[cost]

    def costs(self):
        return {c["id"]: c for c in self.ok("GET", self.url, who=self.ann)["costs"]}

    def test_conversion(self):
        cost = self.add(foreign_amount="1500", currency="kgs", rate="0.0091")
        line = self.costs()[cost]
        self.assertEqual((line["amount_pence"], line["foreign_amount"], line["currency"], line["rate"]),
                         (1365, "1500.00", "KGS", "0.0091"))
        other = self.add(foreign_amount=25.5, currency="HNL", rate=0.0302)
        self.assertEqual(self.costs()[other]["amount_pence"], 77)
        self.assertEqual(self.costs()[other]["rate"], "0.0302")

    def test_half_a_penny_goes_down_and_more_than_half_up(self):
        self.assertEqual(self.one(foreign_amount="3", currency="KGS", rate="0.005")["amount_pence"], 1)
        self.assertEqual(self.one(foreign_amount="5", currency="KGS", rate="0.005")["amount_pence"], 2)
        self.assertEqual(self.one(foreign_amount="1", currency="KGS", rate="0.0151")["amount_pence"], 2)

    def test_ordinary_costs_have_null_foreign_fields(self):
        line = self.one(amount="12.50")
        self.assertEqual((line["foreign_amount"], line["currency"], line["rate"]), (None, None, None))

    def test_bad_combinations_are_refused(self):
        full = {"foreign_amount": "10", "currency": "KGS", "rate": "0.01"}
        bad = [{"amount": "5", **full}, {"foreign_amount": "10"}, {"currency": "KGS", "rate": "1"},
               {"foreign_amount": "10", "rate": "1"}, {**full, "rate": "0"}, {**full, "rate": -1},
               {**full, "rate": "abc"}, {**full, "rate": True}, {**full, "currency": "KG"},
               {**full, "currency": "K1S"}, {**full, "foreign_amount": "1.234"}, {**full, "rate": "nan"},
               {**full, "foreign_amount": "0"}]
        for body in bad:
            with self.subTest(body=body):
                self.refused(400, "POST", self.url, {"description": "x", **body}, who=self.ann)
        self.assertEqual(self.costs(), {})

    def test_patch_switches_between_kinds_and_checks(self):
        cost = self.add(amount="10")
        self.ok("PATCH", f"{self.url}/{cost}", {"foreign_amount": "100", "currency": "HNL", "rate": "0.03"}, who=self.ann)
        self.assertEqual(self.costs()[cost]["amount_pence"], 300)
        self.ok("PATCH", f"{self.url}/{cost}", {"description": "Beds"}, who=self.ann)
        self.assertEqual(self.costs()[cost]["currency"], "HNL")
        for body in [{"rate": "0.1"}, {"amount": "5", "currency": "KGS"}, {"currency": "KGS", "foreign_amount": "1"}]:
            self.refused(400, "PATCH", f"{self.url}/{cost}", body, who=self.ann)
        self.ok("PATCH", f"{self.url}/{cost}", {"amount": "7"}, who=self.ann)
        line = self.costs()[cost]
        self.assertEqual((line["amount_pence"], line["currency"], line["rate"]), (700, None, None))

    def test_settlement_uses_the_converted_amount(self):
        self.add(foreign_amount="1500", currency="KGS", rate="0.0091")
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/settlement", who=self.ann)["total_pence"], 1365)

    def test_export_has_pence_fields_and_old_exports_load(self):
        self.add(foreign_amount="1500", currency="KGS", rate="0.0091")
        data = self.ok("GET", "/export")
        cost = data["ledgers"][str(self.walk)]["costs"][0]
        self.assertEqual((cost["amount_pence"], cost["foreign_amount"], cost["currency"], cost["rate"]),
                         (1365, "1500.00", "KGS", "0.0091"))
        for key in ("foreign_amount", "currency", "rate"):
            del cost[key]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", "/export")["ledgers"][str(self.walk)]["costs"][0]["currency"])


if __name__ == "__main__":
    unittest.main()
