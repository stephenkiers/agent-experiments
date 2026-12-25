import json

from support import ClubTest

OVER = "2027-04-10T23:00:00Z"        # midnight at the end of the 10th in London (BST)


class EnoughPeople(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Zed")
        self.join(self.walk, self.cy)       # waiting

    def view(self):
        return self.ok("GET", self.url)

    def set(self, **body):
        return self.ok("PATCH", self.url, body)

    def log(self):
        return len(self.ok("GET", "/log")["log"])

    def test_fields_and_short_by(self):
        v = self.view()
        self.assertEqual((v["needs_at_least"], v["decide_by"], v["cancel_if_short"], v["short_by"]),
                         (None, None, False, None))
        self.set(needs_at_least=5, decide_by="2027-04-10", cancel_if_short=True)
        v = self.ok("GET", "/trips")["trips"][0]
        self.assertEqual((v["needs_at_least"], v["decide_by"], v["cancel_if_short"], v["short_by"]),
                         (5, "2027-04-10", True, 2))      # ann, bob and Zed: three going
        self.assertEqual(self.ok("GET", "/me/trips", who=self.ann)["trips"][0]["short_by"], 2)
        self.assertEqual(self.ok("GET", "/me/trips", who=self.cy)["trips"][0]["short_by"], 2)
        self.set(needs_at_least=2)
        self.assertEqual(self.view()["short_by"], 0)
        self.set(needs_at_least=None)
        self.assertIsNone(self.view()["short_by"])
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-06-01T08:00:00Z", "places": 3,
                                          "needs_at_least": 2, "decide_by": "2027-05-01", "cancel_if_short": True})["id"]
        v = self.ok("GET", f"/trips/{made}")
        self.assertEqual((v["needs_at_least"], v["decide_by"], v["cancel_if_short"], v["short_by"]),
                         (2, "2027-05-01", True, 2))

    def test_bad_values(self):
        cases = [{"needs_at_least": bad} for bad in (0, -1, 1.5, "2", True, [])]
        cases += [{"decide_by": bad} for bad in ("2027-02-30", "soon", 5, True, "2027-4-1", [])]
        cases += [{"cancel_if_short": bad} for bad in (None, "yes", 1, 0, [])]
        for body in cases:
            self.refused(400, "PATCH", self.url, {"title": "Changed", **body})
            self.assertEqual(self.view()["title"], "Peak walk")
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-06-01T08:00:00Z", "places": 3, **body})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)

    def test_decided_when_the_day_is_over(self):
        self.set(needs_at_least=5, decide_by="2027-04-10")
        self.at("2027-04-10T22:59:00Z")
        self.assertEqual(self.mails("too_few"), [])
        before = self.log()
        self.at(OVER)
        mails = self.mails("too_few")
        self.assertEqual([m["to"] for m in mails], ["boss@example.org"])
        self.assertIn("Peak walk", mails[0]["subject"])
        lines = mails[0]["body"].split("\n")
        self.assertIn("Going: 3", lines)
        self.assertIn("Needed: 5", lines)
        self.assertNotIn("The trip has been cancelled.", mails[0]["body"])
        self.assertFalse(self.view()["cancelled"])
        self.assertEqual(self.log(), before)
        self.at("2027-04-12T12:00:00Z")
        self.assertEqual(len(self.mails("too_few")), 1)

    def test_cancel_if_short(self):
        self.set(needs_at_least=5, decide_by="2027-04-10", cancel_if_short=True)
        before = self.log()
        self.at(OVER)
        self.assertTrue(self.view()["cancelled"])
        mail = self.mails("too_few")[0]
        self.assertIn("\nThe trip has been cancelled.", mail["body"])
        self.assertEqual(sorted(self.mailed("cancelled")), ["ann", "bob", "cy"])
        self.assertEqual(self.log(), before)
        self.ok("POST", f"{self.url}/restore", {})
        self.at("2027-04-12T12:00:00Z")
        self.assertFalse(self.view()["cancelled"])           # stays on
        self.assertEqual(len(self.mails("too_few")), 1)
        self.set(decide_by="2027-04-13")
        self.at("2027-04-13T23:00:00Z")
        self.assertTrue(self.view()["cancelled"])
        self.assertEqual(len(self.mails("too_few")), 2)

    def test_enough_people_sends_nothing_now_or_later(self):
        self.set(needs_at_least=3, decide_by="2027-04-10", cancel_if_short=True)
        self.at(OVER)
        self.assertEqual(self.mails("too_few"), [])
        self.assertFalse(self.view()["cancelled"])
        self.leave(self.walk, self.ann)
        self.at("2027-04-12T12:00:00Z")
        self.assertEqual(self.mails("too_few"), [])
        self.assertFalse(self.view()["cancelled"])

    def test_new_date_starts_afresh(self):
        self.set(needs_at_least=5, decide_by="2027-04-10")
        self.at(OVER)
        self.assertEqual(len(self.mails("too_few")), 1)
        self.set(decide_by="2027-04-10")                    # the same date: nothing again
        self.at("2027-04-11T12:00:00Z")
        self.assertEqual(len(self.mails("too_few")), 1)
        self.set(decide_by="2027-04-11")
        self.assertEqual(len(self.mails("too_few")), 1)     # the day is not yet over at 12:00
        self.at("2027-04-11T23:00:00Z")
        self.assertEqual(len(self.mails("too_few")), 2)

    def test_a_date_already_over_acts_at_once(self):
        self.at("2027-04-20T12:00:00Z")
        bea = self.member("Bea Org", organiser=True)     # the boss, the trip's contact, did not make the call (Change 68)
        self.ok("PATCH", self.url, {"needs_at_least": 5, "decide_by": "2027-04-19"}, who=bea)
        self.assertEqual(len(self.mails("too_few")), 1)

    def test_one_without_the_other_or_started_or_cancelled(self):
        self.set(needs_at_least=5)
        self.at("2027-04-20T12:00:00Z")
        self.set(needs_at_least=None, decide_by="2027-04-19")
        self.at("2027-04-21T12:00:00Z")
        self.assertEqual(self.mails("too_few"), [])
        self.set(needs_at_least=5, decide_by="2027-05-01")      # the day ends after the start
        self.at("2027-05-03T12:00:00Z")
        self.assertEqual(self.mails("too_few"), [])

    def test_cancelled_trip_is_decided_when_restored(self):
        self.set(needs_at_least=5, decide_by="2027-04-10", cancel_if_short=True)
        self.ok("POST", f"{self.url}/cancel", {})
        self.at("2027-04-12T12:00:00Z")
        self.assertEqual(self.mails("too_few"), [])
        bea = self.member("Bea Org", organiser=True)
        self.ok("POST", f"{self.url}/restore", {}, who=bea)
        self.assertEqual(len(self.mails("too_few")), 1)
        self.assertTrue(self.view()["cancelled"])

    def test_copy_and_export(self):
        self.set(needs_at_least=5, decide_by="2027-04-10", cancel_if_short=True)
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-09-01T08:00:00Z", "with": ["arrangements"], "dates": False})["id"]
        v = self.ok("GET", f"/trips/{copy}")
        self.assertEqual((v["needs_at_least"], v["decide_by"], v["cancel_if_short"]), (5, None, True))
        self.at(OVER)
        export = self.ok("GET", "/export")
        first = export["trips"][0]
        self.assertEqual((first["needs_at_least"], first["decide_by"], first["cancel_if_short"],
                          first["short_decided"]), (5, "2027-04-10", True, True))
        (self.data / "state.json").unlink()
        (self.data / "again.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "again.json"))
        self.at("2027-04-12T12:00:00Z")
        self.assertEqual(len(self.mails("too_few")), 1)
        for key in ("needs_at_least", "decide_by", "cancel_if_short", "short_decided"):
            del first[key]
        (self.data / "state.json").unlink()
        (self.data / "old.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        v = self.view()
        self.assertEqual((v["needs_at_least"], v["decide_by"], v["cancel_if_short"], v["short_by"]),
                         (None, None, False, None))
