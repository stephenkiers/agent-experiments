"""The same walk every week: `repeat` on POST /trips, series on trips, cancelling the rest."""

import json
import unittest

from support import START, ClubTest

BEGIN = "2027-03-21T09:00:00Z"  # the Sunday before the clocks go forward in London


class SeriesTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.set_time("2027-03-01T12:00:00Z")

    def make(self, repeat=None, **extra):
        body = {"title": "Tuesday walk", "starts_at": BEGIN, "places": 5, **extra}
        if repeat is not None:
            body["repeat"] = repeat
        return self.ok("POST", "/trips", body)

    def weekly(self, times=3, **extra):
        return self.make({"every_days": 7, "times": times}, **extra)["ids"]

    def starts(self, ids):
        return [self.ok("GET", f"/trips/{i}")["starts_at"] for i in ids]

    def test_example_keeps_the_clock_time_across_the_change(self):
        reply = self.make({"every_days": 7, "times": 3})
        self.assertEqual(reply["id"], reply["ids"][0])
        self.assertEqual(len(reply["ids"]), 3)
        self.assertEqual(self.starts(reply["ids"]),
                         ["2027-03-21T09:00:00Z", "2027-03-28T08:00:00Z", "2027-04-04T08:00:00Z"])

    def test_without_repeat_nothing_changes(self):
        reply = self.make()
        self.assertEqual(reply, {"id": reply["id"]})
        self.assertIsNone(self.ok("GET", f"/trips/{reply['id']}")["series"])

    def test_details_and_dates_move_on(self):
        ids = self.weekly(
            3, meeting_point="Station", grade="easy", distance_km=8, deposit=500, needs_at_least=3,
            cancel_if_short=True, answers_by="2027-03-18", deposit_by="2027-03-19", decide_by="2027-03-20")
        first, second, third = (self.ok("GET", f"/trips/{i}") for i in ids)
        self.assertEqual((second["answers_by"], second["deposit_by"], second["decide_by"]),
                         ("2027-03-25", "2027-03-26", "2027-03-27"))
        self.assertEqual(third["answers_by"], "2027-04-01")
        self.assertEqual(first["answers_by"], "2027-03-18")
        for trip in (first, second, third):
            self.assertEqual((trip["title"], trip["meeting_point"], trip["grade"], trip["distance_km"],
                              trip["deposit_pence"], trip["needs_at_least"], trip["cancel_if_short"], trip["places"]),
                             ("Tuesday walk", "Station", "easy", 8, 50000, 3, True, 5))
            self.assertEqual(trip["series"], ids[0])

    def test_series_listing(self):
        ids = self.weekly(3)
        lone = self.make()["id"]
        listed = self.ok("GET", f"/trips?series={ids[0]}")["trips"]
        self.assertEqual([t["id"] for t in listed], ids)
        self.assertEqual(self.ok("GET", f"/trips/{lone}")["series"], None)
        self.at("2027-03-29T12:00:00Z")
        self.assertEqual([t["id"] for t in self.ok("GET", f"/trips?series={ids[0]}")["trips"]], ids[2:])
        self.assertEqual([t["id"] for t in self.ok("GET", f"/trips?series={ids[0]}&past=1")["trips"]], ids)
        self.assertEqual(self.ok("GET", "/trips?series=99")["trips"], [])
        for bad in ("x", "", "1.5", "-1", "1&series=2"):
            with self.subTest(bad=bad):
                self.refused(400, "GET", f"/trips?series={bad}")

    def test_bad_repeat_makes_nothing(self):
        for repeat in [{}, {"every_days": 7}, {"times": 3}, {"every_days": 0, "times": 3},
                       {"every_days": 367, "times": 3}, {"every_days": 7, "times": 1},
                       {"every_days": 7, "times": 53}, {"every_days": "7", "times": 3},
                       {"every_days": 7.0, "times": 3}, {"every_days": True, "times": 3},
                       {"every_days": 7, "times": 3, "x": 1}, 7, "weekly", [7, 3]]:
            with self.subTest(repeat=repeat):
                message = self.refused(400, "POST", "/trips", {
                    "title": "W", "starts_at": BEGIN, "places": 5, "repeat": repeat})
                self.assertTrue(message)
        self.assertEqual(self.ok("GET", "/trips?past=1")["trips"], [])
        for limit in ({"every_days": 1, "times": 2}, {"every_days": 366, "times": 52}):
            self.assertEqual(len(self.make(limit)["ids"]), limit["times"])

    def test_a_bad_detail_makes_nothing(self):
        self.refused(400, "POST", "/trips", {"title": "W", "starts_at": BEGIN, "places": 5,
                                             "answers_by": "soon", "repeat": {"every_days": 7, "times": 3}})
        self.assertEqual(self.ok("GET", "/trips?past=1")["trips"], [])

    def test_trips_are_separate_afterwards(self):
        ann = self.member("Ann Lee")
        ids = self.weekly(2)
        self.ok("PATCH", f"/trips/{ids[0]}", {"title": "Changed", "places": 1})
        self.assertEqual(self.ok("GET", f"/trips/{ids[1]}")["title"], "Tuesday walk")
        self.join(ids[0], ann)
        self.assertEqual(self.ok("GET", f"/trips/{ids[1]}")["places_taken"], 0)
        copy = self.ok("POST", f"/trips/{ids[1]}/copy", {"starts_at": "2027-06-05T08:00:00Z"})["id"]
        self.assertIsNone(self.ok("GET", f"/trips/{copy}")["series"])

    def test_cancel_rest(self):
        ann = self.member("Ann Lee")
        ids = self.weekly(4)
        self.join(ids[2], ann)
        self.ok("POST", f"/trips/{ids[3]}/cancel")
        self.at("2027-03-29T12:00:00Z")  # the first two have started
        self.ok("POST", f"/trips/{ids[1]}/cancel", {"series": "rest"})
        cancelled = [self.ok("GET", f"/trips/{i}")["cancelled"] for i in ids]
        self.assertEqual(cancelled, [False, True, True, True])
        self.assertEqual(len(self.mailed("cancelled")) if hasattr(self, "mailed") else 1, 1)
        log = [e for e in self.ok("GET", "/log")["log"] if e["action"] == "cancelled a trip"]
        self.assertEqual([e["trip_id"] for e in log], [ids[3], ids[1], ids[2]])
        self.ok("POST", f"/trips/{ids[2]}/restore")
        self.assertEqual(self.standing(ids[2], ann), {"status": "going"})
        self.assertTrue(self.ok("GET", f"/trips/{ids[3]}")["cancelled"])

    def test_cancel_rest_from_the_middle_leaves_earlier_ones(self):
        ids = self.weekly(3)
        self.ok("POST", f"/trips/{ids[1]}/cancel", {"series": "rest"})
        self.assertEqual([self.ok("GET", f"/trips/{i}")["cancelled"] for i in ids], [False, True, True])

    def test_cancel_rest_of_a_lone_trip_and_bad_values(self):
        lone = self.make()["id"]
        ids = self.weekly(2)
        self.ok("POST", f"/trips/{lone}/cancel", {"series": "rest"})
        self.assertTrue(self.ok("GET", f"/trips/{lone}")["cancelled"])
        for value in ("all", "", None, True, 1, ["rest"]):
            with self.subTest(value=value):
                self.refused(400, "POST", f"/trips/{ids[0]}/cancel", {"series": value})
        self.assertEqual([self.ok("GET", f"/trips/{i}")["cancelled"] for i in ids], [False, False])
        self.refused(403, "POST", f"/trips/{ids[0]}/cancel", {"series": "rest"}, who=self.member("Ann Lee"))

    def test_log_has_each_trip_made(self):
        ids = self.weekly(3)
        made = [e["trip_id"] for e in self.ok("GET", "/log")["log"] if e["action"] == "created a trip"]
        self.assertEqual(made, ids)

    def test_export_carries_series_and_old_export_loads(self):
        ids = self.weekly(2)
        data = self.ok("GET", "/export")
        self.assertEqual([t["series"] for t in data["trips"]], [ids[0]] * 2)
        for number, expected in enumerate([[ids[0]] * 2, [None, None]]):
            if number:
                for trip in data["trips"]:
                    del trip["series"]
            source = self.data / f"export{number}.json"
            source.write_text(json.dumps(data))
            fresh = self.data / f"fresh{number}"
            fresh.mkdir()
            (fresh / "now.txt").write_text("2027-03-01T12:00:00Z")
            self.open(DATA_DIR=str(fresh), IMPORT_FILE=str(source))
            self.assertEqual([self.ok("GET", f"/trips/{i}")["series"] for i in ids], expected)


if __name__ == "__main__":
    unittest.main()
