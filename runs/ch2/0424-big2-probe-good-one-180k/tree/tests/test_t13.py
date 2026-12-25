import json
from support import ClubTest


class MealDates(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}/meals"

    def add(self, name, **extra):
        return self.ok("POST", self.url, {"name": name, "kind": "dinner", **extra})["id"]

    def names(self, query=""):
        return [m["name"] for m in self.ok("GET", self.url + query)["meals"]]

    def test_order_and_filter(self):
        self.add("none1")
        self.add("late", date="2027-05-02")
        self.add("early", date="2027-05-01")
        self.add("none2", date=None)
        self.add("early2", date="2027-05-01")
        self.assertEqual(self.names(), ["early", "early2", "late", "none1", "none2"])
        self.assertEqual(self.names("?date=2027-05-01"), ["early", "early2"])
        self.assertEqual(self.names("?date=2027-05-09"), [])
        self.refused(400, "GET", self.url + "?date=tomorrow")

    def test_no_dates_lists_as_before(self):
        for n in "cab":
            self.add(n)
        self.assertEqual(self.names(), ["c", "a", "b"])
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])

    def test_patch_and_refusals(self):
        m = self.add("x")
        self.ok("PATCH", f"{self.url}/{m}", {"date": "2027-05-01"})
        self.assertEqual(self.names("?date=2027-05-01"), ["x"])
        for bad in ("2027-02-30", "20270501", "1 May", 5, "2027-5-1", ""):
            self.refused(400, "PATCH", f"{self.url}/{m}", {"date": bad})
            self.refused(400, "POST", self.url, {"name": "y", "kind": "dinner", "date": bad})
        self.ok("PATCH", f"{self.url}/{m}", {"date": None})
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])
        self.at("2027-04-29T08:00:00Z")
        self.refused(409, "PATCH", f"{self.url}/{m}", {"date": "2027-05-01"})

    def test_export(self):
        self.add("x", date="2027-05-01")
        export = self.ok("GET", "/export")
        self.assertEqual(export["meal_plans"][str(self.walk)]["meals"][0]["date"], "2027-05-01")
        del export["meal_plans"][str(self.walk)]["meals"][0]["date"]
        (self.data / "old.json").write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        self.assertIsNone(self.ok("GET", self.url)["meals"][0]["date"])
