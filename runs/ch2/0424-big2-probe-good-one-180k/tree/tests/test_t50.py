import json

from support import ClubTest

BODY = {"title": "Tuesday walk", "starts_at": "2027-03-21T09:00:00Z", "places": 4}


class Series(ClubTest):
    def make(self, repeat=None, **more):
        body = {**BODY, **more}
        if repeat is not None:
            body["repeat"] = repeat
        return self.ok("POST", "/trips", body)

    def test_the_example(self):
        status, reply = self.call("POST", "/trips", {**BODY, "repeat": {"every_days": 7, "times": 3}})
        self.assertEqual(status, 201)
        self.assertEqual(reply, {"id": 1, "ids": [1, 2, 3]})
        starts = [self.ok("GET", f"/trips/{i}")["starts_at"] for i in (1, 2, 3)]
        self.assertEqual(starts, ["2027-03-21T09:00:00Z", "2027-03-28T08:00:00Z", "2027-04-04T08:00:00Z"])
        self.assertEqual([self.ok("GET", f"/trips/{i}")["series"] for i in (1, 2, 3)], [1, 1, 1])

    def test_clocks_going_back(self):
        self.make({"every_days": 7, "times": 3}, starts_at="2027-10-20T08:00:00Z")
        starts = [t["starts_at"] for t in self.ok("GET", "/trips")["trips"]]
        self.assertEqual(starts, ["2027-10-20T08:00:00Z", "2027-10-27T08:00:00Z", "2027-11-03T09:00:00Z"])

    def test_without_repeat_as_today(self):
        status, reply = self.call("POST", "/trips", BODY)
        self.assertEqual((status, reply), (201, {"id": 1}))
        self.assertIsNone(self.ok("GET", "/trips/1")["series"])

    def test_every_trip_has_the_details(self):
        self.make({"every_days": 2, "times": 3}, meeting_point="Pier", grade="hard", distance_km=9, deposit="5",
                  deposit_by="2027-03-10", answers_by="2027-03-12", needs_at_least=3, decide_by="2027-03-15",
                  cancel_if_short=True, places_kept=1, reserve_limit=2, kit=[{"name": "Map", "count": 1}],
                  questions=[{"text": "Train?"}])
        shown = [self.ok("GET", f"/trips/{i}") for i in (1, 2, 3)]
        for number, trip in enumerate(shown):
            self.assertEqual((trip["title"], trip["meeting_point"], trip["grade"], trip["distance_km"],
                              trip["deposit_pence"], trip["needs_at_least"], trip["cancel_if_short"],
                              trip["places"], trip["places_kept"], trip["reserve_limit"]),
                             ("Tuesday walk", "Pier", "hard", 9, 500, 3, True, 4, 1, 2))
            self.assertEqual([k["name"] for k in trip["kit"]], ["Map"])
            self.assertEqual([q["text"] for q in trip["questions"]], ["Train?"])
        self.assertEqual([t["deposit_by"] for t in shown], ["2027-03-10", "2027-03-12", "2027-03-14"])
        self.assertEqual([t["answers_by"] for t in shown], ["2027-03-12", "2027-03-14", "2027-03-16"])
        self.assertEqual([t["decide_by"] for t in shown], ["2027-03-15", "2027-03-17", "2027-03-19"])

    def test_bad_repeats_make_nothing(self):
        for bad in (None, "weekly", 7, [], {}, {"every_days": 7}, {"times": 3}, {"every_days": 0, "times": 3},
                    {"every_days": 367, "times": 3}, {"every_days": 7, "times": 1}, {"every_days": 7, "times": 53},
                    {"every_days": "7", "times": 3}, {"every_days": 7.0, "times": 3}, {"every_days": True, "times": 3},
                    {"every_days": 7, "times": 3, "x": 1}, {"every_days": 7, "times": None}):
            self.assertTrue(self.refused(400, "POST", "/trips", {**BODY, "repeat": bad}), bad)
        self.refused(400, "POST", "/trips", {**BODY, "title": "", "repeat": {"every_days": 7, "times": 3}})
        self.refused(400, "POST", "/trips", {**BODY, "deposit": "x", "repeat": {"every_days": 7, "times": 3}})
        self.assertEqual(self.ok("GET", "/trips?past=1")["trips"], [])
        self.make({"every_days": 366, "times": 52})
        self.make({"every_days": 1, "times": 2})
        self.refused(400, "POST", "/trips", {**BODY, "starts_at": "9999-12-01T09:00:00Z",
                                             "repeat": {"every_days": 366, "times": 52}})
        self.assertEqual(len(self.ok("GET", "/trips?past=1")["trips"]), 54)

    def test_series_listing(self):
        first = self.make({"every_days": 7, "times": 3}, starts_at="2027-04-05T09:00:00Z")["id"]
        other = self.make({"every_days": 7, "times": 2}, starts_at="2027-04-06T09:00:00Z")["id"]
        alone = self.ok("POST", "/trips", {**BODY, "starts_at": "2027-04-07T09:00:00Z"})["id"]
        ids = lambda q: [t["id"] for t in self.ok("GET", f"/trips{q}")["trips"]]
        self.assertEqual(ids(f"?series={first}"), [1, 2, 3])
        self.assertEqual(ids(f"?series={other}"), [4, 5])
        self.assertEqual(ids("?series=99"), [])
        self.assertEqual(ids(f"?series={alone}"), [])
        self.at("2027-04-14T12:00:00Z")
        self.assertEqual(ids(f"?series={first}"), [3])
        self.assertEqual(ids(f"?series={first}&past=1"), [1, 2, 3])
        for bad in ("x", "", "1.5", "-1", "1,2", " 1"):
            self.assertTrue(self.refused(400, "GET", f"/trips?series={bad.replace(' ', '%20')}"), bad)

    def test_each_is_its_own_trip(self):
        self.make({"every_days": 7, "times": 3}, starts_at="2027-04-05T09:00:00Z")
        self.ok("PATCH", "/trips/2", {"title": "Changed", "places": 1})
        self.assertEqual([t["title"] for t in self.ok("GET", "/trips")["trips"]],
                         ["Tuesday walk", "Changed", "Tuesday walk"])
        ann = self.member("Ann Lee")
        self.join(2, ann)
        self.assertEqual(self.standing(1, ann), {"status": "none"})
        copy = self.ok("POST", "/trips/2/copy", {"starts_at": "2027-09-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertIsNone(self.ok("GET", f"/trips/{copy}")["series"])

    def test_cancel_the_rest(self):
        self.make({"every_days": 7, "times": 4}, starts_at="2027-04-05T09:00:00Z")
        ann = self.member("Ann Lee")
        for i in (1, 2, 3, 4):
            self.join(i, ann)
        self.ok("POST", "/trips/3/cancel", {})
        self.at("2027-04-13T12:00:00Z")           # trips 1 and 2 have started
        self.refused(400, "POST", "/trips/2/cancel", {"series": "all"})
        self.refused(400, "POST", "/trips/2/cancel", {"series": None})
        self.assertEqual([t["cancelled"] for t in self.ok("GET", "/trips?past=1")["trips"]], [False, False, True, False])
        before = len(self.ok("GET", "/log")["log"])
        self.ok("POST", "/trips/2/cancel", {"series": "rest"})
        self.assertEqual([t["cancelled"] for t in self.ok("GET", "/trips?past=1")["trips"]], [False, True, True, True])
        log = self.ok("GET", "/log")["log"]
        self.assertEqual([e["trip_id"] for e in log[before:]], [2, 4])      # 3 was cancelled already
        self.assertEqual(self.mailed("cancelled"), ["ann", "ann", "ann"])
        self.ok("POST", "/trips/4/restore", {})
        self.assertEqual([t["cancelled"] for t in self.ok("GET", "/trips?past=1")["trips"]], [False, True, True, False])

    def test_cancel_on_a_trip_in_no_series_and_without_it(self):
        one = self.ok("POST", "/trips", BODY)["id"]
        self.make({"every_days": 7, "times": 2}, starts_at="2027-04-05T09:00:00Z")
        self.ok("POST", f"/trips/{one}/cancel", {"series": "rest"})
        self.assertEqual([t["cancelled"] for t in self.ok("GET", "/trips?past=1")["trips"]], [True, False, False])
        self.ok("POST", "/trips/2/cancel", {})
        self.assertEqual([t["cancelled"] for t in self.ok("GET", "/trips?past=1")["trips"]], [True, True, False])

    def test_log_and_export(self):
        self.make({"every_days": 7, "times": 3})
        created = [e for e in self.ok("GET", "/log")["log"] if e["action"] == "created a trip"]
        self.assertEqual([e["trip_id"] for e in created], [1, 2, 3])
        export = self.ok("GET", "/export")
        self.assertEqual([t["series"] for t in export["trips"]], [1, 1, 1])
        for t in export["trips"]:
            del t["series"]
        (self.data / "state.json").unlink()
        (self.data / "old.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        self.assertEqual([t["series"] for t in self.ok("GET", "/trips?past=1")["trips"]], [None, None, None])
