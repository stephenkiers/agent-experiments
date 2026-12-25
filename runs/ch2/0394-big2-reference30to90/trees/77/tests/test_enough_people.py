"""A trip that needs enough people: `needs_at_least`, `decide_by`, `cancel_if_short`."""

import json
import unittest

from support import START, ClubTest

DAY = "2027-04-10"
ON_THE_DAY = "2027-04-10T22:30:00Z"   # 23:30 in London
OVER = "2027-04-10T23:30:00Z"         # 00:30 the next day in London


class EnoughPeopleTest(ClubTest):
    def setUp(self):
        super().setUp()
        # Dee, another organiser, makes the calls: the trip's only contact (the boss) is not the one who caused them.
        self.stand_in = self.member("Dee Ash", organiser=True)
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Poe")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"

    def need(self, number=3, day=DAY, cancel=False, trip=None):
        self.ok("PATCH", f"/trips/{trip or self.walk}",
                {"needs_at_least": number, "decide_by": day, "cancel_if_short": cancel})

    def test_fields_default_and_are_listed(self):
        for view in (self.ok("GET", self.url), self.ok("GET", "/trips")["trips"][0]):
            self.assertIsNone(view["needs_at_least"])
            self.assertIsNone(view["decide_by"])
            self.assertIs(view["cancel_if_short"], False)
            self.assertIsNone(view["short_by"])
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 4, "needs_at_least": 2,
                                          "decide_by": DAY, "cancel_if_short": True})["id"]
        view = self.ok("GET", f"/trips/{made}")
        self.assertEqual((view["needs_at_least"], view["decide_by"], view["cancel_if_short"], view["short_by"]),
                         (2, DAY, True, 2))
        self.ok("PATCH", f"/trips/{made}", {"title": "U"})
        self.assertEqual(self.ok("GET", f"/trips/{made}")["needs_at_least"], 2)
        self.ok("PATCH", f"/trips/{made}", {"needs_at_least": None, "decide_by": None, "cancel_if_short": False})
        self.assertIsNone(self.ok("GET", f"/trips/{made}")["short_by"])

    def test_bad_values_are_refused(self):
        bads = [("needs_at_least", v) for v in (0, -1, 1.5, "3", True, [])]
        bads += [("decide_by", v) for v in ("", "10/04/2027", "2027-02-30", " 2027-04-10", 5, True)]
        bads += [("cancel_if_short", v) for v in (None, "yes", 1, 0)]
        for key, bad in bads:
            with self.subTest(key=key, bad=bad):
                reply = self.refused(400, "PATCH", self.url, {key: bad})
                self.assertTrue(reply)
                self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 4, key: bad})
        self.assertIsNone(self.ok("GET", self.url)["needs_at_least"])

    def test_short_by_counts_guests_and_not_those_waiting(self):
        self.ok("PATCH", self.url, {"places": 4})
        self.need(4)
        self.join(self.walk, self.ann, guest="Sam Poe")
        self.assertEqual(self.ok("GET", self.url)["short_by"], 2)
        self.join(self.walk, self.bob)
        self.assertEqual(self.ok("GET", self.url)["short_by"], 1)
        self.join(self.walk, self.cy)
        self.assertEqual(self.ok("GET", self.url)["short_by"], 0)  # 4 going, enough
        self.join(self.walk, self.member("Di Dee"))  # waiting
        self.assertEqual(self.ok("GET", self.url)["short_by"], 0)
        self.need(6)
        self.assertEqual(self.ok("GET", self.url)["short_by"], 2)
        mine = self.ok("GET", "/me/trips", who=self.ann)["trips"][0]
        self.assertEqual(mine["short_by"], 2)
        self.ok("PATCH", self.url, {"needs_at_least": None})
        self.assertIsNone(self.ok("GET", "/me/trips", who=self.ann)["trips"][0]["short_by"])

    def test_short_trip_tells_contacts_once_after_the_day(self):
        self.need(4)
        self.join(self.walk, self.ann, guest="Sam Poe")
        self.at(ON_THE_DAY)
        self.assertEqual(self.mails("too_few"), [])
        self.at(OVER)
        self.assertEqual(self.mailed("too_few"), ["boss"])
        body = self.mails("too_few")[0]["body"]
        self.assertIn("Peak walk", self.mails("too_few")[0]["subject"])
        self.assertIn("Going: 2\n", body)
        self.assertIn("Needed: 4\n", body)
        self.assertNotIn("cancelled", body)
        self.assertFalse(self.ok("GET", self.url)["cancelled"])
        self.at("2027-04-12T10:00:00Z")
        self.open()
        self.office.tick()
        self.assertEqual(len(self.mails("too_few")), 1)

    def test_enough_people_sends_nothing_now_or_later(self):
        self.need(2)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.at(OVER)
        self.assertEqual(self.mails("too_few"), [])
        self.leave(self.walk, self.bob)
        self.at("2027-04-12T10:00:00Z")
        self.assertEqual(self.mails("too_few"), [])

    def test_cancel_if_short(self):
        self.need(3, cancel=True)
        self.join(self.walk, self.ann)
        log = len(self.ok("GET", "/log")["log"]) if "log" in self.ok("GET", "/log") else None
        self.at(OVER)
        self.assertTrue(self.ok("GET", self.url)["cancelled"])
        self.assertIn("The trip has been cancelled.", self.mails("too_few")[0]["body"])
        self.assertEqual(self.mailed("cancelled"), ["ann"])
        entries = self.ok("GET", "/log")
        self.assertFalse([e for e in json.dumps(entries).split("cancelled a trip") if False])
        self.assertNotIn("cancelled a trip", json.dumps(entries))
        # restored, it stays on, and does not decide again
        self.ok("POST", f"{self.url}/restore")
        self.assertFalse(self.ok("GET", self.url)["cancelled"])
        self.at("2027-04-12T10:00:00Z")
        self.assertFalse(self.ok("GET", self.url)["cancelled"])
        self.assertEqual(len(self.mails("too_few")), 1)
        # a new date starts afresh
        self.ok("PATCH", self.url, {"decide_by": "2027-04-20"})
        self.at("2027-04-21T10:00:00Z")
        self.assertTrue(self.ok("GET", self.url)["cancelled"])
        self.assertEqual(len(self.mails("too_few")), 2)

    def test_a_day_already_over_takes_effect_at_once(self):
        self.need(3, day="2027-03-31")
        self.assertEqual(self.mailed("too_few"), ["boss"])
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 4, "needs_at_least": 2,
                                          "decide_by": "2027-03-01", "cancel_if_short": True})["id"]
        self.assertTrue(self.ok("GET", f"/trips/{made}")["cancelled"])
        self.assertEqual(len(self.mails("too_few")), 2)

    def test_one_without_the_other_or_closed_trips_do_nothing(self):
        self.ok("PATCH", self.url, {"needs_at_least": 3, "cancel_if_short": True})
        other = self.trip()
        self.ok("PATCH", f"/trips/{other}", {"decide_by": DAY, "cancel_if_short": True})
        cancelled = self.trip()
        self.need(3, trip=cancelled)
        self.ok("POST", f"/trips/{cancelled}/cancel")
        started = self.trip(starts_at="2027-04-10T10:00:00Z")
        self.need(3, trip=started)
        self.at("2027-04-12T10:00:00Z")
        self.assertEqual(self.mails("too_few"), [])
        self.assertFalse(self.ok("GET", self.url)["cancelled"])
        self.assertFalse(self.ok("GET", f"/trips/{other}")["cancelled"])

    def test_cancelled_when_the_day_ends_is_decided_when_restored(self):
        self.need(3, cancel=True)
        self.join(self.walk, self.ann)
        self.ok("POST", f"{self.url}/cancel")
        self.at(OVER)
        self.assertEqual(self.mails("too_few"), [])
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.mailed("too_few"), ["boss"])
        self.assertTrue(self.ok("GET", self.url)["cancelled"])

    def test_export_carries_it_and_old_exports_still_load(self):
        self.need(3)
        self.join(self.walk, self.ann)
        self.at(OVER)
        exported = self.ok("GET", "/export")
        trip = exported["trips"][0]
        self.assertEqual((trip["needs_at_least"], trip["decide_by"], trip["cancel_if_short"],
                          trip["headcount_decided"]), (3, DAY, False, True))
        from club.records import ClubRecord
        again = ClubRecord.from_dict(json.loads(json.dumps(exported))).trips[trip["id"]]
        self.assertTrue(again.headcount_decided)
        self.assertEqual(again.needs_at_least, 3)
        for key in ("needs_at_least", "decide_by", "cancel_if_short", "headcount_decided"):
            del trip[key]
        old = ClubRecord.from_dict(exported).trips[trip["id"]]
        self.assertIsNone(old.needs_at_least)
        self.assertFalse(old.cancel_if_short)


if __name__ == "__main__":
    unittest.main()
