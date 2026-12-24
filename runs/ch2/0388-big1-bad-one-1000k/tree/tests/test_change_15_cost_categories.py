"""Change 15: what the money went on."""

import json

from support import ClubTest


class CostCategoryTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/costs"

    def cost(self, amount, **extra):
        return self.ok("POST", self.url, {"description": "x", "amount": amount, **extra})["id"]

    def listing(self, query=""):
        return self.ok("GET", self.url + query)

    def test_a_cost_has_a_category_or_none(self):
        plain = self.cost("1")
        food = self.cost("2", category="food")
        costs = {c["id"]: c["category"] for c in self.listing()["costs"]}
        self.assertEqual(costs, {plain: None, food: "food"})

    def test_patch_sets_changes_and_clears_it(self):
        cost = self.cost("1")
        self.ok("PATCH", f"{self.url}/{cost}", {"category": "travel"})
        self.ok("PATCH", f"{self.url}/{cost}", {"description": "y"})
        self.assertEqual(self.listing()["costs"][0]["category"], "travel")
        self.ok("PATCH", f"{self.url}/{cost}", {"category": None})
        self.assertIsNone(self.listing()["costs"][0]["category"])

    def test_other_values_are_refused_and_change_nothing(self):
        cost = self.cost("1", category="beds")
        for bad in ["fuel", "Food", "", 3, True, ["food"], "uncategorised"]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", self.url, {"description": "x", "amount": "1", "category": bad})
                self.refused(400, "PATCH", f"{self.url}/{cost}", {"category": bad, "description": "z"})
        self.assertEqual([c["description"] for c in self.listing()["costs"]], ["x"])
        self.assertEqual(self.listing()["costs"][0]["category"], "beds")

    def test_totals_per_category(self):
        self.cost("1", category="food")
        self.cost("2.50", category="food")
        self.cost("10", category="travel")
        self.cost("0.07")
        self.assertEqual(self.listing()["category_totals_pence"],
                         {"travel": 1000, "food": 350, "uncategorised": 7})
        self.assertEqual(self.ok("GET", f"/trips/{self.trip()}/costs")["category_totals_pence"], {})

    def test_filter_by_category(self):
        self.cost("1", category="food")
        self.cost("2.50", category="food")
        self.cost("10", category="travel")
        self.cost("0.07")
        food = self.listing("?category=food")
        self.assertEqual((len(food["costs"]), food["total_pence"]), (2, 350))
        self.assertEqual(food["category_totals_pence"], {"travel": 1000, "food": 350, "uncategorised": 7})
        self.assertEqual(self.listing()["total_pence"], 1357)
        self.assertEqual(self.listing("?category=beds")["total_pence"], 0)
        for bad in ["?category=fuel", "?category=", "?category=uncategorised"]:
            self.refused(400, "GET", self.url + bad)

    def test_the_log_remembers_it_and_export_carries_it(self):
        cost = self.cost("1", category="food")
        self.ok("PATCH", f"{self.url}/{cost}", {"category": "beds"})
        log = self.ok("GET", f"{self.url}/log")["log"]
        self.assertEqual((log[1]["before"]["category"], log[1]["after"]["category"]), ("food", "beds"))
        data = self.ok("GET", "/export")
        costs = data["ledgers"][str(self.walk)]["costs"]
        self.assertEqual(costs[0]["category"], "beds")
        del costs[0]["category"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.listing()["costs"][0]["category"])

    def test_members_going_see_it_too(self):
        self.cost("1", category="food")
        reply = self.ok("GET", self.url + "?category=food", who=self.ann)
        self.assertEqual(reply["total_pence"], 100)
