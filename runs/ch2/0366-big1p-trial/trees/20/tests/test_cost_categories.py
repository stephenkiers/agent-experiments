"""What the money went on: the category of a cost."""

import json
import unittest

from support import ClubTest


class CostCategoryTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def add(self, amount, **fields):
        return self.ok("POST", self.url, {"description": "x", "amount": amount, **fields})["id"]

    def categories(self):
        return [cost["category"] for cost in self.ok("GET", self.url)["costs"]]

    def test_set_change_and_clear(self):
        self.add(1)
        url = f"{self.url}/{self.add(2, category='food')}"
        self.add(3, category=None)
        self.assertEqual(self.categories(), [None, "food", None])
        self.ok("PATCH", url, {"description": "Bread"})
        self.assertEqual(self.categories()[1], "food")
        self.ok("PATCH", url, {"category": "beds"})
        self.assertEqual(self.categories()[1], "beds")
        self.ok("PATCH", url, {"category": None})
        self.assertEqual(self.categories()[1], None)
        last = self.ok("GET", f"{self.url}/log")["log"][-1]
        self.assertEqual(last["before"]["category"], "beds")
        self.assertNotIn("category", last["after"])

    def test_bad_values_change_nothing(self):
        url = f"{self.url}/{self.add(1, category='travel')}"
        for bad in ["", "Food", "uncategorised", 3, True, [], {}]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", self.url, {"description": "x", "amount": 1, "category": bad})
                self.refused(400, "PATCH", url, {"amount": 9, "category": bad})
        cost, = self.ok("GET", self.url)["costs"]
        self.assertEqual((cost["amount_pence"], cost["category"]), (100, "travel"))

    def test_totals_and_filter(self):
        self.assertEqual(self.ok("GET", self.url)["category_totals_pence"], {})
        self.add(1, category="food")
        self.add(2, category="food")
        self.add(4, category="travel")
        self.add(8)
        totals = {"food": 300, "travel": 400, "uncategorised": 800}
        every = self.ok("GET", self.url)
        self.assertEqual((every["total_pence"], every["category_totals_pence"]), (1500, totals))
        for name, pence, count in [("food", 300, 2), ("beds", 0, 0)]:
            some = self.ok("GET", f"{self.url}?category={name}", who=self.ann)
            self.assertEqual((some["total_pence"], len(some["costs"])), (pence, count))
            self.assertEqual(some["category_totals_pence"], totals)
        for query in ["category=fun", "category=", "category=uncategorised", "category=food&category=beds"]:
            with self.subTest(query=query):
                self.refused(400, "GET", f"{self.url}?{query}")

    def test_export_carries_it_and_an_older_export_loads(self):
        self.add(1, category="beds")
        export = self.ok("GET", "/export")
        cost = export["ledgers"][str(self.walk)]["costs"][0]
        self.assertEqual(cost["category"], "beds")
        source = self.data / "export.json"
        for folder, expected in [("new", "beds"), ("old", None)]:
            if expected is None:
                del cost["category"]
            source.write_text(json.dumps(export))
            self.open(DATA_DIR=str(self.data / folder), IMPORT_FILE=str(source))
            self.assertEqual(self.categories(), [expected])


if __name__ == "__main__":
    unittest.main()
