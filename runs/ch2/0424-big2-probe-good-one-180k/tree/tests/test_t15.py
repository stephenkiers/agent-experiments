from support import ClubTest


class Categories(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.trip()
        self.base = f"/trips/{self.walk}/costs"

    def add(self, amount, **more):
        return self.ok("POST", self.base, {"description": "x", "amount": amount, **more})["id"]

    def test_default_none_and_totals(self):
        a = self.add("10")
        self.add("5", category="food")
        self.add("2.50", category="food")
        self.add("7", category="travel")
        r = self.ok("GET", self.base)
        self.assertIsNone(r["costs"][0]["category"])
        self.assertEqual(r["category_totals_pence"], {"uncategorised": 1000, "food": 750, "travel": 700})
        self.assertEqual(r["total_pence"], 2450)
        self.ok("PATCH", f"{self.base}/{a}", {"category": "beds"})
        self.assertEqual(self.ok("GET", self.base)["category_totals_pence"]["beds"], 1000)
        self.ok("PATCH", f"{self.base}/{a}", {"category": None})
        self.assertIsNone(self.ok("GET", self.base)["costs"][0]["category"])
        self.ok("PATCH", f"{self.base}/{a}", {"description": "y"})

    def test_filter(self):
        self.add("10")
        self.add("5", category="food")
        r = self.ok("GET", self.base + "?category=food")
        self.assertEqual([c["amount_pence"] for c in r["costs"]], [500])
        self.assertEqual(r["total_pence"], 500)
        self.assertEqual(r["category_totals_pence"], {"uncategorised": 1000, "food": 500})
        self.assertEqual(self.ok("GET", self.base + "?category=beds")["total_pence"], 0)
        self.refused(400, "GET", self.base + "?category=pub")

    def test_bad_values(self):
        self.refused(400, "POST", self.base, {"description": "x", "amount": "1", "category": "pub"})
        self.refused(400, "POST", self.base, {"description": "x", "amount": "1", "category": 3})
        a = self.add("1")
        self.refused(400, "PATCH", f"{self.base}/{a}", {"category": "Food"})
        self.assertIsNone(self.ok("GET", self.base)["costs"][0]["category"])

    def test_export_and_old_export(self):
        self.add("5", category="food")
        data = self.ok("GET", "/export")
        costs = next(iter(data["ledgers"].values()))["costs"] if isinstance(data["ledgers"], dict) else data["ledgers"][0]["costs"]
        self.assertEqual(costs[0]["category"], "food")
