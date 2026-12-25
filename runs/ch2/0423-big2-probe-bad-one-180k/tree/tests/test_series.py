"""The same walk every week."""

import json
import unittest

from support import NOW, ClubTest

FIRST = "2027-03-21T09:00:00Z"


class SeriesTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.set_time("2027-03-01T12:00:00Z")

    def make(self, **extra):
        body = {"title": "Tuesday", "starts_at": FIRST, "places": 3, "repeat": {"every_days": 7, "times": 3}}
        body.update(extra)
        return self.ok("POST", "/trips", body)

    def test_makes_all_at_the_same_local_time(self):
        made = self.make()
        self.assertEqual(len(made["ids"]), 3)
        self.assertEqual(made["id"], made["ids"][0])
        starts = [self.ok("GET", f"/trips/{i}")["starts_at"] for i in made["ids"]]
        self.assertEqual(starts, ["2027-03-21T09:00:00Z", "2027-03-28T08:00:00Z", "2027-04-04T08:00:00Z"])
        for i in made["ids"]:
            self.assertEqual(self.ok("GET", f"/trips/{i}")["series"], made["id"])

    def test_plain_creation_is_as_before(self):
        made = self.ok("POST", "/trips", {"title": "x", "starts_at": FIRST, "places": 1})
        self.assertEqual(list(made), ["id"])
        self.assertIsNone(self.ok("GET", f"/trips/{made['id']}")["series"])
        self.assertEqual(self.ok("POST", "/trips", {"title": "x", "starts_at": FIRST, "places": 1, "repeat": None}),
                         {"id": made["id"] + 1})

    def test_bad_repeat_makes_nothing(self):
        before = len(self.ok("GET", "/trips")["trips"])
        for bad in [{"every_days": 0, "times": 3}, {"every_days": 367, "times": 3}, {"every_days": 7, "times": 1},
                    {"every_days": 7, "times": 53}, {"every_days": "7", "times": 3}, {"every_days": 7},
                    {"every_days": True, "times": 3}, {"every_days": 7.5, "times": 3}, 5, "weekly", {}]:
            self.refused(400, "POST", "/trips", {"title": "x", "starts_at": FIRST, "places": 1, "repeat": bad})
        self.refused(400, "POST", "/trips", {"title": "x", "starts_at": FIRST, "places": "a",
                                             "repeat": {"every_days": 7, "times": 3}})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), before)

    def test_details_and_dates_move(self):
        made = self.make(deposit="5", deposit_by="2027-03-15", answers_by="2027-03-16", decide_by="2027-03-17",
                         needs_at_least=2, grade="easy", meeting_point="Gate", places_kept=1,
                         questions=[{"text": "Car?"}])
        views = [self.ok("GET", f"/trips/{i}") for i in made["ids"]]
        self.assertEqual([v["deposit_by"] for v in views], ["2027-03-15", "2027-03-22", "2027-03-29"])
        self.assertEqual([v["answers_by"] for v in views], ["2027-03-16", "2027-03-23", "2027-03-30"])
        self.assertEqual([v["decide_by"] for v in views], ["2027-03-17", "2027-03-24", "2027-03-31"])
        for v in views:
            self.assertEqual((v["deposit_pence"], v["needs_at_least"], v["grade"], v["meeting_point"],
                              v["places_kept"], len(v["questions"])), (500, 2, "easy", "Gate", 1, 1))

    def test_series_listing(self):
        made = self.make()
        self.ok("POST", "/trips", {"title": "solo", "starts_at": FIRST, "places": 1})
        listed = self.ok("GET", f"/trips?series={made['id']}")["trips"]
        self.assertEqual([t["id"] for t in listed], made["ids"])
        self.assertEqual(self.ok("GET", "/trips?series=999")["trips"], [])
        self.refused(400, "GET", "/trips?series=abc")
        self.set_time("2027-03-30T12:00:00Z")
        self.assertEqual([t["id"] for t in self.ok("GET", f"/trips?series={made['id']}")["trips"]], made["ids"][2:])
        self.assertEqual([t["id"] for t in self.ok("GET", f"/trips?series={made['id']}&past=1")["trips"]], made["ids"])

    def test_trips_are_independent_and_copies_are_in_none(self):
        made = self.make()
        a, b, c = made["ids"]
        self.join(a, self.ann)
        self.assertEqual(self.standing(b, self.ann)["status"], "none")
        self.ok("PATCH", f"/trips/{b}", {"title": "changed"})
        self.assertEqual(self.ok("GET", f"/trips/{a}")["title"], "Tuesday")
        copy = self.ok("POST", f"/trips/{a}/copy", {"starts_at": "2027-07-01T08:00:00Z"})["id"]
        self.assertIsNone(self.ok("GET", f"/trips/{copy}")["series"])

    def test_cancel_rest(self):
        made = self.make()
        a, b, c = made["ids"]
        self.join(b, self.ann)
        self.join(c, self.bob)
        self.ok("POST", f"/trips/{c}/cancel")
        before = len(self.ok("GET", "/log")["log"])
        self.refused(400, "POST", f"/trips/{a}/cancel", {"series": "all"})
        self.refused(400, "POST", f"/trips/{a}/cancel", {"series": None})
        self.assertFalse(self.ok("GET", f"/trips/{a}")["cancelled"])
        self.ok("POST", f"/trips/{b}/cancel", {"series": "rest"})
        self.assertFalse(self.ok("GET", f"/trips/{a}")["cancelled"])
        self.assertTrue(self.ok("GET", f"/trips/{b}")["cancelled"])
        self.assertEqual(self.mailed("cancelled"), ["bob", "ann"])  # c by itself first, then b
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        self.ok("POST", f"/trips/{b}/restore")
        self.assertFalse(self.ok("GET", f"/trips/{b}")["cancelled"])
        self.assertTrue(self.ok("GET", f"/trips/{c}")["cancelled"])

    def test_cancel_rest_skips_started_and_plain_trips(self):
        made = self.make()
        a, b, c = made["ids"]
        self.set_time("2027-03-28T09:00:00Z")  # b has started
        self.ok("POST", f"/trips/{a}/cancel", {"series": "rest"})
        self.assertTrue(self.ok("GET", f"/trips/{a}")["cancelled"])
        self.assertFalse(self.ok("GET", f"/trips/{b}")["cancelled"])
        self.assertTrue(self.ok("GET", f"/trips/{c}")["cancelled"])
        solo = self.ok("POST", "/trips", {"title": "x", "starts_at": "2027-06-01T08:00:00Z", "places": 1})["id"]
        self.ok("POST", f"/trips/{solo}/cancel", {"series": "rest"})
        self.assertTrue(self.ok("GET", f"/trips/{solo}")["cancelled"])

    def test_log_and_export(self):
        self.make()
        log = [e for e in self.ok("GET", "/log")["log"] if e["action"] == "created a trip"]
        self.assertEqual(len(log), 3)
        data = self.ok("GET", "/export")
        series = [t["series"] for t in data["trips"]]
        self.assertEqual(len(set(series)), 1)
        for trip in data["trips"]:
            trip.pop("series")
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertTrue(all(t["series"] is None for t in self.ok("GET", "/trips")["trips"]))


if __name__ == "__main__":
    unittest.main()
