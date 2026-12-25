"""Enough people to go ahead."""

import json
import unittest

from support import NOW, START, ClubTest


class EnoughPeopleTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def make(self, **extra):
        return self.ok("POST", "/trips", {"title": "Coach", "starts_at": START, "places": 5, **extra})["id"]

    def test_details_and_short_by(self):
        plain = self.make()
        v = self.ok("GET", f"/trips/{plain}")
        self.assertEqual((v["needs_at_least"], v["decide_by"], v["cancel_if_short"], v["short_by"]),
                         (None, None, False, None))
        walk = self.make(needs_at_least=4, decide_by="2027-04-20", cancel_if_short=True)
        self.join(walk, self.ann, guest="Gus")
        self.join(walk, self.bob)
        v = self.ok("GET", f"/trips/{walk}")
        self.assertEqual((v["needs_at_least"], v["decide_by"], v["cancel_if_short"], v["short_by"]),
                         (4, "2027-04-20", True, 1))
        self.join(walk, self.cat)
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["short_by"], 0)
        self.leave(walk, self.bob)
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["short_by"], 1)
        row = [r for r in self.ok("GET", "/me/trips", who=self.ann)["trips"] if r["id"] == walk][0]
        self.assertEqual(row["short_by"], 1)

    def test_validation(self):
        walk = self.make()
        for bad in [{"needs_at_least": 0}, {"needs_at_least": "3"}, {"needs_at_least": True},
                    {"needs_at_least": 2.5}, {"decide_by": "2027-02-30"}, {"decide_by": 5},
                    {"cancel_if_short": "yes"}, {"cancel_if_short": None}]:
            self.refused(400, "POST", "/trips", {"title": "x", "starts_at": START, "places": 1, **bad})
            self.refused(400, "PATCH", f"/trips/{walk}", bad)
        self.ok("PATCH", f"/trips/{walk}", {"needs_at_least": None, "decide_by": None})

    def test_mail_once_and_no_cancel(self):
        walk = self.make(needs_at_least=3, decide_by="2027-04-10")
        self.join(walk, self.ann)
        self.set_time("2027-04-10T22:00:00Z")  # still the 10th in London? 23:00 BST -> 10th
        self.ok("GET", f"/trips/{walk}")
        self.assertEqual(self.mails("too_few"), [])
        self.set_time("2027-04-10T23:30:00Z")  # 00:30 on the 11th in London
        self.ok("GET", f"/trips/{walk}")
        mails = self.mails("too_few")
        self.assertEqual(len(mails), 1)
        text = json.dumps(mails[0])
        self.assertIn("Going: 1", text)
        self.assertIn("Needed: 3", text)
        self.assertNotIn("has been cancelled", text)
        self.assertFalse(self.ok("GET", f"/trips/{walk}")["cancelled"])
        self.set_time("2027-04-12T09:00:00Z")
        self.ok("GET", f"/trips/{walk}")
        self.assertEqual(len(self.mails("too_few")), 1)

    def test_cancels_and_stays_restored(self):
        walk = self.make(needs_at_least=3, decide_by="2027-04-10", cancel_if_short=True)
        self.join(walk, self.ann)
        self.set_time("2027-04-11T09:00:00Z")
        v = self.ok("GET", f"/trips/{walk}")
        self.assertTrue(v["cancelled"])
        self.assertIn("The trip has been cancelled.", json.dumps(self.mails("too_few")[0]))
        self.assertIn("ann", self.mailed("cancelled"))
        self.assertEqual([e for e in self.ok("GET", "/log")["log"] if "cancel" in e["action"]], [])
        self.ok("POST", f"/trips/{walk}/restore")
        self.ok("GET", f"/trips/{walk}")
        self.assertFalse(self.ok("GET", f"/trips/{walk}")["cancelled"])
        self.ok("PATCH", f"/trips/{walk}", {"decide_by": "2027-04-20"})
        self.assertFalse(self.ok("GET", f"/trips/{walk}")["cancelled"])
        self.set_time("2027-04-21T09:00:00Z")
        self.assertTrue(self.ok("GET", f"/trips/{walk}")["cancelled"])

    def test_enough_means_nothing_ever(self):
        walk = self.make(needs_at_least=2, decide_by="2027-04-10")
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.set_time("2027-04-11T09:00:00Z")
        self.ok("GET", f"/trips/{walk}")
        self.leave(walk, self.bob)
        self.set_time("2027-04-12T09:00:00Z")
        self.ok("GET", f"/trips/{walk}")
        self.assertEqual(self.mails("too_few"), [])

    def test_overdue_when_set_and_halves_do_nothing(self):
        walk = self.make(needs_at_least=2)
        self.ok("PATCH", f"/trips/{walk}", {"decide_by": "2027-03-30"})
        self.assertFalse(self.ok("GET", f"/trips/{walk}")["cancelled"])
        self.ok("PATCH", f"/trips/{walk}", {"decide_by": "2027-03-31", "cancel_if_short": True})
        self.assertTrue(self.ok("GET", f"/trips/{walk}")["cancelled"])
        self.ok("POST", f"/trips/{walk}/restore")
        self.assertFalse(self.ok("GET", f"/trips/{walk}")["cancelled"])
        other = self.make(decide_by="2027-03-30", cancel_if_short=True)
        self.set_time("2027-04-05T09:00:00Z")
        self.assertFalse(self.ok("GET", f"/trips/{other}")["cancelled"])
        self.assertEqual(self.mails("too_few"), [])

    def test_started_trip_is_left_alone(self):
        walk = self.make(needs_at_least=3, decide_by="2027-05-10", cancel_if_short=True)
        self.set_time("2027-05-11T09:00:00Z")
        self.assertFalse(self.ok("GET", f"/trips/{walk}")["cancelled"])
        self.assertEqual(self.mails("too_few"), [])

    def test_copy_and_export(self):
        walk = self.make(needs_at_least=3, decide_by="2027-04-10", cancel_if_short=True)
        copy = self.ok("POST", f"/trips/{walk}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        v = self.ok("GET", f"/trips/{copy}")
        self.assertEqual((v["needs_at_least"], v["cancel_if_short"], v["decide_by"]), (3, True, "2027-05-11"))
        trips = {t["id"]: t for t in self.ok("GET", "/export")["trips"]}
        self.assertEqual((trips[walk]["decide_by"], trips[walk]["decided"]), ("2027-04-10", False))

    def test_old_export_loads(self):
        walk = self.make()
        data = self.ok("GET", "/export")
        for trip in data["trips"]:
            for key in ("needs_at_least", "decide_by", "cancel_if_short", "decided"):
                trip.pop(key)
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        v = self.ok("GET", f"/trips/{walk}")
        self.assertEqual((v["needs_at_least"], v["decide_by"], v["cancel_if_short"], v["short_by"]),
                         (None, None, False, None))


if __name__ == "__main__":
    unittest.main()
