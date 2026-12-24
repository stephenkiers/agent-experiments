"""Ticket 13: which day each meal is on."""

import json
import unittest
from tempfile import TemporaryDirectory

from club.startup import open_club
from support import HOME, ClubTest


class MealDateTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.trip(starts_at="2027-06-01T08:00:00Z")
        self.url = f"/trips/{self.walk}"

    def add(self, name, **extra):
        return self.ok("POST", f"{self.url}/meals", {"name": name, "kind": "dinner", **extra})["id"]

    def names(self, query=""):
        return [m["name"] for m in self.ok("GET", f"{self.url}/meals{query}")["meals"]]

    def test_default_is_null_and_listing_order_is_unchanged_without_dates(self):
        self.add("A")
        self.add("B")
        meals = self.ok("GET", f"{self.url}/meals")["meals"]
        self.assertEqual([(m["name"], m["date"]) for m in meals], [("A", None), ("B", None)])

    def test_dated_meals_come_first_earliest_first_then_undated_in_added_order(self):
        self.add("none1")
        self.add("late", date="2027-06-03")
        self.add("none2")
        self.add("early1", date="2027-06-01")
        self.add("early2", date="2027-06-01")
        self.assertEqual(self.names(), ["early1", "early2", "late", "none1", "none2"])

    def test_filter_by_day(self):
        self.add("x", date="2027-06-01")
        self.add("y", date="2027-06-02")
        self.add("z")
        self.assertEqual(self.names("?date=2027-06-02"), ["y"])
        self.assertEqual(self.names("?date=2027-06-09"), [])
        for bad in ("2027-02-30", "tomorrow", "20270601", "2027-6-1"):
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "GET", f"{self.url}/meals?date={bad}"))

    def test_patch_sets_and_clears(self):
        meal = self.add("x")
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"date": "2027-06-02"})
        self.assertEqual(self.names("?date=2027-06-02"), ["x"])
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"date": None})
        self.assertEqual(self.ok("GET", f"{self.url}/meals")["meals"][0]["date"], None)

    def test_bad_dates_are_refused_and_change_nothing(self):
        meal = self.add("x", date="2027-06-01")
        for bad in ("2027-13-01", "2027-02-30", "soon", 20270601, True, "", "2027-06-01T00:00", " 2027-06-01"):
            with self.subTest(bad=bad):
                self.refused(400, "POST", f"{self.url}/meals", {"name": "q", "kind": "dinner", "date": bad})
                self.refused(400, "PATCH", f"{self.url}/meals/{meal}", {"name": "Renamed", "date": bad})
        self.assertEqual(self.names(), ["x"])

    def test_changing_the_date_is_refused_once_locked(self):
        meal = self.add("x", date="2027-06-01")
        self.at("2027-05-31T20:00:00Z")
        self.refused(409, "PATCH", f"{self.url}/meals/{meal}", {"date": "2027-06-02"})
        self.assertEqual(self.ok("GET", f"{self.url}/meals")["meals"][0]["date"], "2027-06-01")

    def test_export_carries_date_and_old_export_loads(self):
        self.add("x", date="2027-06-01")
        export = self.ok("GET", "/export")
        plans = export["meal_plans"]
        plan = plans[str(self.walk)] if isinstance(plans, dict) else plans[0]
        self.assertEqual(plan["meals"][0]["date"], "2027-06-01")
        for item in plan["meals"]:
            del item["date"]
        path = self.data / "old.json"
        path.write_text(json.dumps(export))
        with TemporaryDirectory() as folder:
            office, _ = open_club({"DATA_DIR": folder, "ORGANISER_EMAIL": "boss@example.org",
                                   "IMPORT_FILE": str(path), "AUTH": "header"}, HOME)
            loaded = next(iter(office.record.meal_plans.values())).meals[0]
            self.assertIsNone(loaded.date)


if __name__ == "__main__":
    unittest.main()
