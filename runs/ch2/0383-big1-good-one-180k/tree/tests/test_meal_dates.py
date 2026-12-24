"""Which day each meal is on."""

import json

from support import ClubTest, MEALS_LOCK


class MealDateTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.url = f"/trips/{self.trip()}/meals"

    def add(self, name, **extra):
        return self.ok("POST", self.url, {"name": name, "kind": "dinner", **extra})["id"]

    def names(self, query=""):
        return [m["name"] for m in self.ok("GET", self.url + query)["meals"]]

    def test_dated_meals_come_first_in_date_order(self):
        self.add("none1")
        self.add("late", date="2027-05-12")
        self.add("none2")
        self.add("early", date="2027-05-11")
        self.add("late2", date="2027-05-12")
        self.assertEqual(self.names(), ["early", "late", "late2", "none1", "none2"])
        self.assertEqual(self.ok("GET", self.url)["meals"][0]["date"], "2027-05-11")
        self.assertIsNone(self.ok("GET", self.url)["meals"][-1]["date"])

    def test_no_dates_lists_as_before(self):
        for name in "cab":
            self.add(name)
        self.assertEqual(self.names(), ["c", "a", "b"])

    def test_filter_by_day(self):
        self.add("a", date="2027-05-11")
        self.add("b", date="2027-05-12")
        self.add("c")
        self.assertEqual(self.names("?date=2027-05-12"), ["b"])
        self.assertEqual(self.names("?date=2027-06-12"), [])
        for bad in ["?date=soon", "?date=2027-02-30", "?date=", "?date=20270512"]:
            with self.subTest(bad=bad):
                self.refused(400, "GET", self.url + bad)

    def test_patch_sets_and_clears_and_bad_values_are_refused(self):
        meal = self.add("a")
        self.ok("PATCH", f"{self.url}/{meal}", {"date": "2027-05-11"})
        self.assertEqual(self.names("?date=2027-05-11"), ["a"])
        self.ok("PATCH", f"{self.url}/{meal}", {"date": None})
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])
        for bad in ["2027-13-01", "tomorrow", 20270501, "2027-5-1", ""]:
            with self.subTest(bad=bad):
                self.refused(400, "PATCH", f"{self.url}/{meal}", {"date": bad})
                self.refused(400, "POST", self.url, {"name": "x", "kind": "dinner", "date": bad})

    def test_locked_plan_refuses_a_date_change(self):
        meal = self.add("a")
        self.at(MEALS_LOCK)
        self.refused(409, "PATCH", f"{self.url}/{meal}", {"date": "2027-05-11"})

    def test_export_has_the_date_and_old_exports_load(self):
        self.add("a", date="2027-05-11")
        data = self.ok("GET", "/export")
        self.assertIn('"date": "2027-05-11"', json.dumps(data))
        for plan in data["meal_plans"].values():
            for meal in plan["meals"]:
                meal.pop("date")
        data.pop("exported_at")
        self.data = self.data / "fresh"
        self.data.mkdir()
        source = self.data.parent / "old.json"
        source.write_text(json.dumps(data))
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.names(), ["a"])
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])
