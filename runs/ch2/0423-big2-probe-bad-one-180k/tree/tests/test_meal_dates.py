"""Which day each meal is on."""

import json
import unittest

from support import MEALS_LOCK, ClubTest


class MealDateTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}/meals"

    def meal(self, name, **extra):
        return self.ok("POST", self.url, {"name": name, "kind": "dinner", **extra})["id"]

    def names(self, query=""):
        return [(m["name"], m["date"]) for m in self.ok("GET", self.url + query)["meals"]]

    def test_default_is_null_and_order_is_unchanged_without_dates(self):
        self.meal("A")
        self.meal("B")
        self.assertEqual(self.names(), [("A", None), ("B", None)])

    def test_dated_meals_come_first_earliest_first(self):
        self.meal("A")
        self.meal("B", date="2027-05-02")
        self.meal("C", date="2027-05-01")
        self.meal("D", date="2027-05-02")
        self.meal("E")
        self.assertEqual([n for n, _ in self.names()], ["C", "B", "D", "A", "E"])
        self.assertEqual(self.names("?date=2027-05-02"), [("B", "2027-05-02"), ("D", "2027-05-02")])
        self.assertEqual(self.names("?date=2027-05-09"), [])

    def test_patch_sets_and_clears(self):
        meal = self.meal("A")
        self.ok("PATCH", f"{self.url}/{meal}", {"date": "2027-05-01"})
        self.assertEqual(self.names(), [("A", "2027-05-01")])
        self.ok("PATCH", f"{self.url}/{meal}", {"date": None})
        self.assertEqual(self.names(), [("A", None)])

    def test_bad_dates(self):
        meal = self.meal("A")
        for bad in ("2027-02-30", "1 May", "2027-5-1", 20270501, True, "", "2027-05-01T00:00:00Z"):
            self.refused(400, "POST", self.url, {"name": "X", "kind": "dinner", "date": bad})
            self.refused(400, "PATCH", f"{self.url}/{meal}", {"date": bad})
        for bad in ("nope", "2027-13-01"):
            self.refused(400, "GET", self.url + f"?date={bad}")
        self.assertEqual(self.names(), [("A", None)])

    def test_locked_plan_refuses_a_date_change(self):
        meal = self.meal("A")
        self.at(MEALS_LOCK)
        self.refused(409, "PATCH", f"{self.url}/{meal}", {"date": "2027-05-01"})

    def test_export_carries_dates_and_old_exports_load(self):
        self.meal("A", date="2027-05-01")
        data = self.ok("GET", "/export")
        self.assertEqual(data["meal_plans"][str(self.walk)]["meals"][0]["date"], "2027-05-01") \
            if isinstance(data["meal_plans"], dict) else None
        text = json.dumps(data)
        self.assertIn('"date": "2027-05-01"', text)
        for plan in (data["meal_plans"].values() if isinstance(data["meal_plans"], dict) else data["meal_plans"]):
            for meal in plan["meals"]:
                del meal["date"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.names(), [("A", None)])


if __name__ == "__main__":
    unittest.main()
