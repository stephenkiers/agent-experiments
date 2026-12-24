"""Change 13: which day each meal is on."""

import json

from support import ClubTest


class MealDateTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/meals"

    def add(self, name, **extra):
        return self.ok("POST", self.url, {"name": name, "kind": "dinner", **extra})["id"]

    def names(self, query=""):
        return [m["name"] for m in self.ok("GET", self.url + query)["meals"]]

    def test_no_date_by_default_and_listing_as_before(self):
        a, b = self.add("A"), self.add("B")
        self.assertEqual(self.names(), ["A", "B"])
        self.assertEqual([m["date"] for m in self.ok("GET", self.url)["meals"]], [None, None])

    def test_dated_meals_come_first_earliest_first_each_in_the_order_added(self):
        self.add("none 1")
        self.add("late", date="2027-05-02")
        self.add("early a", date="2027-04-30")
        self.add("none 2")
        self.add("early b", date="2027-04-30")
        self.assertEqual(self.names(), ["early a", "early b", "late", "none 1", "none 2"])

    def test_set_change_and_clear_with_patch(self):
        meal = self.add("Stew")
        self.ok("PATCH", f"{self.url}/{meal}", {"date": "2027-05-01"})
        self.assertEqual(self.ok("GET", self.url)["meals"][0]["date"], "2027-05-01")
        self.ok("PATCH", f"{self.url}/{meal}", {"name": "Pie"})
        self.assertEqual(self.ok("GET", self.url)["meals"][0]["date"], "2027-05-01")
        self.ok("PATCH", f"{self.url}/{meal}", {"date": None})
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])

    def test_only_real_dates(self):
        meal = self.add("Stew")
        for bad in ["2027-02-30", "2027-13-01", "01/05/2027", "2027-5-1", "20270501", "tomorrow", "", 20270501,
                    "2027-W18-6", ["2027-05-01"], True]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", self.url, {"name": "X", "kind": "dinner", "date": bad})
                self.refused(400, "PATCH", f"{self.url}/{meal}", {"date": bad, "name": "Changed"})
        self.assertEqual(self.names(), ["Stew"])

    def test_locked_plan_refuses_a_change_of_date(self):
        meal = self.add("Stew")
        self.set_time("2027-04-30T08:00:00Z")
        self.refused(409, "PATCH", f"{self.url}/{meal}", {"date": "2027-05-01"})
        self.refused(409, "PATCH", f"{self.url}/{meal}", {"name": "Pie"})
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])

    def test_filter_by_day(self):
        self.add("Fri", date="2027-04-30")
        self.add("Sat", date="2027-05-01")
        self.add("Sat 2", date="2027-05-01")
        self.add("Any")
        self.assertEqual(self.names("?date=2027-05-01"), ["Sat", "Sat 2"])
        self.assertEqual(self.names("?date=2027-06-01"), [])
        for bad in ["?date=soon", "?date=", "?date=2027-02-30"]:
            self.refused(400, "GET", self.url + bad)

    def test_export_carries_the_date_and_older_exports_load(self):
        self.add("Stew", date="2027-05-01")
        data = self.ok("GET", "/export")
        self.assertEqual(data["meal_plans"][str(self.walk)]["meals"][0]["date"], "2027-05-01")
        for meal in data["meal_plans"][str(self.walk)]["meals"]:
            del meal["date"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])
