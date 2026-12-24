"""Ticket 15: what the money went on."""

import json
import unittest
from tempfile import TemporaryDirectory

from club.startup import open_club
from support import HOME, ClubTest


class CostCategoryTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}/costs"

    def add(self, amount, **extra):
        return self.ok("POST", self.url, {"description": "x", "amount": amount, **extra})["id"]

    def test_default_is_null(self):
        self.add("5.00")
        reply = self.ok("GET", self.url)
        self.assertIsNone(reply["costs"][0]["category"])
        self.assertEqual(reply["category_totals_pence"], {"uncategorised": 500})

    def test_all_categories_and_totals(self):
        self.add("10.00", category="travel")
        self.add("2.50", category="travel")
        self.add("7.00", category="food")
        self.add("3.00")
        self.add("1.00", category="other")
        self.add("4.00", category="beds")
        reply = self.ok("GET", self.url)
        self.assertEqual(reply["category_totals_pence"],
                         {"travel": 1250, "food": 700, "uncategorised": 300, "other": 100, "beds": 400})
        self.assertEqual(reply["total_pence"], 2750)

    def test_only_categories_with_costs_appear(self):
        self.add("1.00", category="food")
        self.assertEqual(self.ok("GET", self.url)["category_totals_pence"], {"food": 100})
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/costs")["category_totals_pence"], {"food": 100})

    def test_filter(self):
        self.add("10.00", category="travel")
        self.add("7.00", category="food")
        self.add("3.00")
        reply = self.ok("GET", self.url + "?category=food")
        self.assertEqual([c["category"] for c in reply["costs"]], ["food"])
        self.assertEqual(reply["total_pence"], 700)
        self.assertEqual(reply["category_totals_pence"], {"travel": 1000, "food": 700, "uncategorised": 300})
        self.assertEqual(self.ok("GET", self.url + "?category=beds")["costs"], [])
        self.assertEqual(self.ok("GET", self.url + "?category=beds")["total_pence"], 0)
        for bad in ("fun", "Food", "null"):
            with self.subTest(bad=bad):
                self.refused(400, "GET", self.url + f"?category={bad}")

    def test_bad_values_are_refused_on_post_and_patch(self):
        cost = self.add("5.00", category="food")
        for bad in ("fun", "FOOD", 3, True, "", ["food"]):
            with self.subTest(bad=bad):
                status, reply = self.call("POST", self.url, {"description": "y", "amount": "1.00", "category": bad})
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
                self.refused(400, "PATCH", f"{self.url}/{cost}", {"description": "changed", "category": bad})
        reply = self.ok("GET", self.url)
        self.assertEqual([(c["description"], c["category"]) for c in reply["costs"]], [("x", "food")])

    def test_patch_sets_changes_clears_and_keeps(self):
        cost = self.add("5.00")
        self.ok("PATCH", f"{self.url}/{cost}", {"category": "beds"})
        self.assertEqual(self.ok("GET", self.url)["costs"][0]["category"], "beds")
        self.ok("PATCH", f"{self.url}/{cost}", {"amount": "6.00"})
        item = self.ok("GET", self.url)["costs"][0]
        self.assertEqual((item["category"], item["amount_pence"]), ("beds", 600))
        self.ok("PATCH", f"{self.url}/{cost}", {"category": None})
        self.assertIsNone(self.ok("GET", self.url)["costs"][0]["category"])

    def test_change_record_keeps_the_category(self):
        cost = self.add("5.00", category="food")
        self.ok("PATCH", f"{self.url}/{cost}", {"category": "travel"})
        log = self.ok("GET", self.url + "/log")["log"]
        self.assertEqual([(e["before"] or {}).get("category") for e in log], [None, "food"])
        self.assertEqual([e["after"]["category"] for e in log], ["food", "travel"])

    def test_export_carries_it_and_an_old_export_loads(self):
        self.add("5.00", category="food")
        export = self.ok("GET", "/export")
        ledgers = export["ledgers"]
        ledgers = list(ledgers.values()) if isinstance(ledgers, dict) else ledgers
        self.assertEqual(ledgers[0]["costs"][0]["category"], "food")
        for ledger in ledgers:
            for item in ledger["costs"]:
                del item["category"]
            for entry in ledger["log"]:
                for side in ("before", "after"):
                    if entry.get(side):
                        entry[side].pop("category", None)
        path = self.data / "old.json"
        path.write_text(json.dumps(export))
        with TemporaryDirectory() as folder:
            office, _ = open_club({"DATA_DIR": folder, "ORGANISER_EMAIL": "boss@example.org",
                                   "IMPORT_FILE": str(path), "AUTH": "header"}, HOME)
            loaded = next(iter(office.record.ledgers.values())).costs[0]
            self.assertIsNone(loaded.category)


if __name__ == "__main__":
    unittest.main()
