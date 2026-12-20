"""Which day each meal is on."""

import json
import unittest

from support import MEALS_LOCK, ClubTest


class MealDateTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.url = f"/trips/{self.walk}/meals"

    def meal(self, name="Stew", **extra):
        return self.ok("POST", self.url, {"name": name, "kind": "dinner", **extra})["id"]

    def listed(self, query=""):
        return [(m["name"], m["date"]) for m in self.ok("GET", self.url + query, who=self.ann)["meals"]]

    def test_dated_meals_come_first_and_one_day_can_be_asked_for(self):
        self.meal("a")
        self.meal("b", date="2027-05-02")
        self.meal("c", date="2027-05-01")
        self.meal("d", date=None)
        self.meal("e", date="2027-05-02")
        self.assertEqual(self.listed(), [("c", "2027-05-01"), ("b", "2027-05-02"), ("e", "2027-05-02"),
                                         ("a", None), ("d", None)])
        self.assertEqual(self.listed("?date=2027-05-02"), [("b", "2027-05-02"), ("e", "2027-05-02")])
        self.assertEqual(self.listed("?date=2027-05-03"), [])

    def test_date_can_be_changed_and_cleared(self):
        url = f"{self.url}/{self.meal()}"
        self.ok("PATCH", url, {"date": "2028-02-29"})
        self.assertEqual(self.listed(), [("Stew", "2028-02-29")])
        self.ok("PATCH", url, {"name": "Soup"})
        self.assertEqual(self.listed(), [("Soup", "2028-02-29")])
        self.ok("PATCH", url, {"date": None})
        self.assertEqual(self.listed(), [("Soup", None)])

    def test_what_is_not_a_date_is_refused_and_changes_nothing(self):
        url = f"{self.url}/{self.meal(date='2027-05-01')}"
        for bad in ("2027-02-29", "2027-5-1", "20270501", "2027-W17-6", "2027-05-01T08:00:00Z",
                    "2027-05-01\n", "", "tomorrow", 20270501, True, []):
            self.refused(400, "PATCH", url, {"date": bad, "name": "Soup"})
            self.refused(400, "POST", self.url, {"name": "x", "kind": "dinner", "date": bad})
        for query in ("?date=", "?date", "?date=null", "?date=2027-13-01", "?date=2027-05-01&date=x"):
            self.refused(400, "GET", self.url + query)
        self.refused(409, "PATCH", url, {"date": "2027-05-02", "cook": 1})  # not going
        self.assertEqual(self.listed(), [("Stew", "2027-05-01")])

    def test_date_is_locked_with_the_plan(self):
        url = f"{self.url}/{self.meal(date='2027-05-01')}"
        self.at(MEALS_LOCK)
        self.refused(409, "PATCH", url, {"date": "2027-05-02"})
        self.refused(409, "PATCH", url, {"date": None, "cook": self.ann})
        self.assertEqual(self.listed(), [("Stew", "2027-05-01")])

    def test_export_carries_dates_and_an_older_export_still_loads(self):
        self.meal(date="2027-05-01")
        export = self.ok("GET", "/export")
        meal = export["meal_plans"][str(self.walk)]["meals"][0]
        self.assertEqual(meal["date"], "2027-05-01")
        for date in ("2027-05-01", None):
            if date is None:
                del meal["date"]  # as exported before meals had dates
            (self.data / "old.json").write_text(json.dumps(export))
            (self.data / "state.json").unlink()
            self.open(IMPORT_FILE=str(self.data / "old.json"))
            self.assertEqual(self.listed(), [("Stew", date)])


if __name__ == "__main__":
    unittest.main()
