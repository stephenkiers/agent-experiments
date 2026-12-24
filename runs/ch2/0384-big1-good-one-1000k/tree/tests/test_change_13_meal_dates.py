"""Change 13: which day each meal is on."""

import json

from support import MEALS_LOCK, ClubTest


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

    def test_no_dates_lists_as_before(self):
        self.add("A")
        self.add("B")
        meal = self.ok("GET", self.url)["meals"][0]
        self.assertIsNone(meal["date"])
        self.assertEqual(self.names(), ["A", "B"])

    def test_dated_meals_come_first_earliest_first(self):
        self.add("none1")
        self.add("late", date="2027-05-02")
        self.add("none2")
        self.add("early", date="2027-05-01")
        self.add("late2", date="2027-05-02")
        self.assertEqual(self.names(), ["early", "late", "late2", "none1", "none2"])
        self.assertEqual(self.ok("GET", self.url)["meals"][0]["date"], "2027-05-01")

    def test_filter_by_date(self):
        self.add("a", date="2027-05-01")
        self.add("b", date="2027-05-02")
        self.add("c")
        self.assertEqual(self.names("?date=2027-05-01"), ["a"])
        self.assertEqual(self.names("?date=2027-05-03"), [])
        for bad in ["?date=", "?date=tomorrow", "?date=2027-02-30", "?date=2027-5-1"]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "GET", self.url + bad))

    def test_bad_dates_are_refused(self):
        for bad in ["2027-02-30", "tomorrow", 20270501, "2027-5-1", "", True, ["2027-05-01"], "2027-05-01T00:00"]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "POST", self.url, {"name": "x", "kind": "dinner", "date": bad}))
        meal = self.add("a", date="2027-05-01")
        self.refused(400, "PATCH", f"{self.url}/{meal}", {"date": "2027-13-01"})
        self.assertEqual(self.names(), ["a"])

    def test_change_and_clear(self):
        meal = self.add("a", date="2027-05-01")
        self.ok("PATCH", f"{self.url}/{meal}", {"date": "2027-05-02"})
        self.assertEqual(self.ok("GET", self.url)["meals"][0]["date"], "2027-05-02")
        self.ok("PATCH", f"{self.url}/{meal}", {"name": "b"})
        self.assertEqual(self.ok("GET", self.url)["meals"][0]["date"], "2027-05-02")
        self.ok("PATCH", f"{self.url}/{meal}", {"date": None})
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])

    def test_locked_plan_refuses_a_date_change(self):
        meal = self.add("a", date="2027-05-01")
        self.set_time(MEALS_LOCK)
        self.refused(409, "PATCH", f"{self.url}/{meal}", {"date": "2027-05-02"})
        self.refused(409, "PATCH", f"{self.url}/{meal}", {"date": None})
        self.refused(409, "PATCH", f"{self.url}/{meal}", {"name": "z"})
        self.ok("PATCH", f"{self.url}/{meal}", {"cook": self.ann})

    def test_export_carries_dates_and_old_exports_load(self):
        self.add("a", date="2027-05-01")
        data = self.ok("GET", "/export")
        self.assertEqual(data["meal_plans"][str(self.walk)]["meals"][0]["date"], "2027-05-01")
        del data["meal_plans"][str(self.walk)]["meals"][0]["date"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])
