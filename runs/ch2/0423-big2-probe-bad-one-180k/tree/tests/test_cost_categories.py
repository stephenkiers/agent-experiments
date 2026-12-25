"""What the money went on: cost categories."""

import json
import unittest

from support import ClubTest


class CategoryTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}/costs"

    def add(self, amount, **extra):
        return self.ok("POST", self.url, {"description": "x", "amount": amount, **extra})["id"]

    def listing(self, query=""):
        return self.ok("GET", self.url + query)

    def test_default_set_clear_and_totals(self):
        a = self.add("10")
        b = self.add("5.50", category="food")
        self.add("2", category="food")
        self.add("1", category="beds")
        got = self.listing()
        self.assertEqual([c["category"] for c in got["costs"]], [None, "food", "food", "beds"])
        self.assertEqual(got["category_totals_pence"], {"uncategorised": 1000, "food": 750, "beds": 100})
        self.ok("PATCH", f"{self.url}/{a}", {"category": "travel"})
        self.ok("PATCH", f"{self.url}/{b}", {"category": None})
        self.assertEqual(self.listing()["category_totals_pence"],
                         {"travel": 1000, "uncategorised": 550, "food": 200, "beds": 100})
        self.ok("PATCH", f"{self.url}/{b}", {"amount": "6"})
        self.assertEqual(self.listing()["costs"][1]["category"], None)

    def test_filter_keeps_totals_over_everything(self):
        self.add("10")
        self.add("5", category="food")
        self.add("2", category="food")
        got = self.listing("?category=food")
        self.assertEqual((len(got["costs"]), got["total_pence"]), (2, 700))
        self.assertEqual(got["category_totals_pence"], {"uncategorised": 1000, "food": 700})
        self.assertEqual(self.listing("?category=beds")["costs"], [])
        self.refused(400, "GET", self.url + "?category=fun")

    def test_bad_values(self):
        cost = self.add("1")
        for bad in ("fun", "", 5, ["food"], "Food"):
            self.refused(400, "POST", self.url, {"description": "x", "amount": "1", "category": bad})
            self.refused(400, "PATCH", f"{self.url}/{cost}", {"category": bad})
        self.assertEqual(len(self.listing()["costs"]), 1)

    def test_export_and_old_exports(self):
        self.add("1", category="food")
        data = self.ok("GET", "/export")
        self.assertIn('"category": "food"', json.dumps(data))
        for ledger in data["ledgers"].values() if isinstance(data.get("ledgers"), dict) else []:
            for cost in ledger["costs"]:
                del cost["category"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual([c["category"] for c in self.listing()["costs"]], [None])


if __name__ == "__main__":
    unittest.main()
