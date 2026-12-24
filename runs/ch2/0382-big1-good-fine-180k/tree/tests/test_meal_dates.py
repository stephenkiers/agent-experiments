"""Which day each meal is on."""

import json
import unittest

from support import MEALS_LOCK, ClubTest


class MealDateTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}/meals"

    def add(self, name, **extra):
        return self.ok("POST", self.url, {"name": name, "kind": "dinner", **extra})["id"]

    def names(self, query=""):
        return [m["name"] for m in self.ok("GET", self.url + query)["meals"]]

    def test_default_is_null(self):
        self.add("Stew")
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])

    def test_set_change_and_clear(self):
        meal = self.add("Stew", date="2027-05-01")
        self.assertEqual(self.ok("GET", self.url)["meals"][0]["date"], "2027-05-01")
        self.ok("PATCH", f"{self.url}/{meal}", {"date": "2027-05-02"})
        self.assertEqual(self.ok("GET", self.url)["meals"][0]["date"], "2027-05-02")
        self.ok("PATCH", f"{self.url}/{meal}", {"date": None})
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])

    def test_bad_dates_refused(self):
        meal = self.add("Stew")
        for bad in ("2027-02-30", "2027-5-1", "20270501", "tomorrow", "", "2027-05-01T10:00:00Z", 20270501, True):
            self.assertTrue(self.refused(400, "POST", self.url, {"name": "x", "kind": "dinner", "date": bad}))
            self.assertTrue(self.refused(400, "PATCH", f"{self.url}/{meal}", {"date": bad}))
        self.assertEqual(len(self.names()), 1)

    def test_order_dated_first_then_added_order(self):
        self.add("none1")
        self.add("late", date="2027-05-03")
        self.add("none2")
        self.add("early", date="2027-05-01")
        self.add("late2", date="2027-05-03")
        self.assertEqual(self.names(), ["early", "late", "late2", "none1", "none2"])

    def test_filter_by_day(self):
        self.add("a", date="2027-05-01")
        self.add("b", date="2027-05-02")
        self.add("c")
        self.add("d", date="2027-05-01")
        self.assertEqual(self.names("?date=2027-05-01"), ["a", "d"])
        self.assertEqual(self.names("?date=2027-06-01"), [])
        self.refused(400, "GET", self.url + "?date=soon")
        self.refused(400, "GET", self.url + "?date=")

    def test_locked_plan_refuses_date_change(self):
        meal = self.add("Stew", date="2027-05-01")
        self.set_time(MEALS_LOCK)
        self.refused(409, "PATCH", f"{self.url}/{meal}", {"date": "2027-05-02"})

    def test_export_carries_date_and_old_export_loads(self):
        self.add("Stew", date="2027-05-01")
        data = self.ok("GET", "/export")
        plan = next(iter(data["meal_plans"].values()))
        self.assertEqual(plan["meals"][0]["date"], "2027-05-01")
        for plan in data["meal_plans"].values():
            for meal in plan["meals"]:
                del meal["date"]
        data.pop("exported_at")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])


if __name__ == "__main__":
    unittest.main()
