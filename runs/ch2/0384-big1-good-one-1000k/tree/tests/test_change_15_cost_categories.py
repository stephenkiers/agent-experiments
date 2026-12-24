"""Change 15: what the money went on."""

import json

from support import ClubTest


class CategoryTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def add(self, amount, **extra):
        return self.ok("POST", self.url, {"description": "x", "amount": amount, **extra})["id"]

    def listing(self, query=""):
        return self.ok("GET", self.url + query)

    def test_default_is_none_and_totals_use_uncategorised(self):
        self.add("10")
        listing = self.listing()
        self.assertIsNone(listing["costs"][0]["category"])
        self.assertEqual(listing["category_totals_pence"], {"uncategorised": 1000})
        self.assertEqual(self.listing()["total_pence"], 1000)

    def test_totals_by_category(self):
        self.add("10", category="travel")
        self.add("5.50", category="food")
        self.add("2", category="food")
        self.add("1")
        self.add("7", category="beds")
        self.assertEqual(self.listing()["category_totals_pence"],
                         {"travel": 1000, "food": 750, "uncategorised": 100, "beds": 700})
        self.assertEqual(self.listing()["total_pence"], 2550)

    def test_filter_by_category(self):
        self.add("10", category="travel")
        self.add("5", category="food")
        self.add("2", category="food")
        listing = self.listing("?category=food")
        self.assertEqual([c["amount_pence"] for c in listing["costs"]], [500, 200])
        self.assertEqual(listing["total_pence"], 700)
        self.assertEqual(listing["category_totals_pence"], {"travel": 1000, "food": 700})
        self.assertEqual(self.listing("?category=other")["costs"], [])
        for bad in ["?category=", "?category=fun", "?category=Food", "?category=uncategorised"]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "GET", self.url + bad))

    def test_patch_sets_clears_and_refuses(self):
        cost = self.add("10", category="travel")
        self.ok("PATCH", f"{self.url}/{cost}", {"category": "other"})
        self.assertEqual(self.listing()["costs"][0]["category"], "other")
        self.ok("PATCH", f"{self.url}/{cost}", {"description": "y"})
        self.assertEqual(self.listing()["costs"][0]["category"], "other")
        self.refused(400, "PATCH", f"{self.url}/{cost}", {"category": "fun", "description": "z"})
        self.assertEqual(self.listing()["costs"][0]["description"], "y")
        self.ok("PATCH", f"{self.url}/{cost}", {"category": None})
        self.assertIsNone(self.listing()["costs"][0]["category"])

    def test_bad_values_on_add(self):
        for bad in ["fun", "", 5, True, ["food"], "FOOD"]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", self.url, {"description": "x", "amount": "1", "category": bad})
        self.assertEqual(self.listing()["costs"], [])
        self.add("1", category=None)

    def test_export_carries_it_and_old_exports_load(self):
        self.add("10", category="food")
        data = self.ok("GET", "/export")
        costs = data["ledgers"][str(self.walk)]["costs"]
        self.assertEqual(costs[0]["category"], "food")
        del costs[0]["category"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.listing()["costs"][0]["category"])
