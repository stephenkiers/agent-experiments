"""What the money went on."""

import json

from support import ClubTest


class CostCategoryTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, = self.members("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def add(self, amount, **extra):
        return self.ok("POST", self.url, {"description": "x", "amount": amount, **extra})["id"]

    def test_default_none_and_totals(self):
        self.add("10")
        self.add("5", category="food")
        self.add("7", category="food")
        self.add("3", category="travel")
        view = self.ok("GET", self.url)
        self.assertEqual([c["category"] for c in view["costs"]], [None, "food", "food", "travel"])
        self.assertEqual(view["category_totals_pence"], {"uncategorised": 1000, "food": 1200, "travel": 300})
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/costs", who=self.ann)["total_pence"], 2500)

    def test_filter(self):
        self.add("10")
        self.add("5", category="food")
        self.add("7", category="food")
        view = self.ok("GET", self.url + "?category=food")
        self.assertEqual((len(view["costs"]), view["total_pence"]), (2, 1200))
        self.assertEqual(view["category_totals_pence"], {"uncategorised": 1000, "food": 1200})
        self.assertEqual(self.ok("GET", self.url + "?category=beds")["costs"], [])
        for bad in ["?category=fun", "?category=", "?category=uncategorised", "?category=Food"]:
            with self.subTest(bad=bad):
                self.refused(400, "GET", self.url + bad)

    def test_post_and_patch(self):
        for bad in ["fun", 3, True, "Food", ""]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", self.url, {"description": "x", "amount": 1, "category": bad})
        cost = self.add("10", category="beds")
        url = f"{self.url}/{cost}"
        self.ok("PATCH", url, {"description": "y"})
        self.assertEqual(self.ok("GET", self.url)["costs"][0]["category"], "beds")
        self.refused(400, "PATCH", url, {"category": "fun", "description": "z"})
        self.assertEqual(self.ok("GET", self.url)["costs"][0]["description"], "y")
        self.ok("PATCH", url, {"category": "other"})
        self.assertEqual(self.ok("GET", self.url)["costs"][0]["category"], "other")
        self.ok("PATCH", url, {"category": None})
        self.assertIsNone(self.ok("GET", self.url)["costs"][0]["category"])
        self.assertEqual(self.ok("GET", self.url)["category_totals_pence"], {"uncategorised": 1000})

    def test_export_and_old_export(self):
        self.add("10", category="food")
        data = self.ok("GET", "/export")
        self.assertIn('"category": "food"', json.dumps(data))
        for ledger in data["ledgers"].values():
            for cost in ledger["costs"]:
                cost.pop("category")
        data.pop("exported_at")
        self.data = self.data / "fresh"
        self.data.mkdir()
        source = self.data.parent / "old.json"
        source.write_text(json.dumps(data))
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", self.url)["costs"][0]["category"])
