import json
import os
import unittest

from club.config import ConfigError
from support import ClubTest

# The trip starts at 2027-05-01T08:00:00Z, so with 12 hours sign-ups close at 20:00 the night before.
CLOSING = "2027-04-30T20:00:00Z"
CLOSED = "2027-04-30T20:00:01Z"


class SettingsTest(ClubTest):
    def configure(self, text):
        with open(os.path.join(self.dir, "config.json"), "w") as handle:
            handle.write('{"signup_closes_hours": %s}' % text)
        self.start()


class SignupCloseTest(SettingsTest):
    def setUp(self):
        super().setUp()
        self.configure("12")
        self.ann, self.bob, self.cat = map(self.member, ("Ann", "Bob", "Cat"))

    def refused(self, trip, member, data=None, session=None):
        status, body = self.call("POST", f"/trips/{trip}/signup", session or member[1], data)
        self.assertEqual((status, body), (409, {"error": "signups_closed"}))

    def test_open_until_the_closing_time_and_refused_after(self):
        trip = self.trip(places=5)
        self.clock(CLOSING)
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.clock(CLOSED)
        self.refused(trip, self.bob)
        self.refused(trip, self.bob, {"member_id": self.bob[0]}, self.boss)
        self.assertEqual(self.show(trip, self.boss)["places_taken"], 1)

    def test_no_joining_the_waiting_list(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.clock(CLOSED)
        self.refused(trip, self.bob)

    def test_guest_cannot_be_added_but_can_be_renamed_or_removed(self):
        trip = self.trip(places=5)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob, guest="Gil")
        self.clock(CLOSED)
        self.refused(trip, self.ann, {"guest_name": "Hal"})
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.assertEqual(self.signup(trip, self.bob, guest="Jo"), {"status": "going"})
        self.assertEqual(self.show(trip, self.bob[1])["my_guest_name"], "Jo")
        self.ok("DELETE", f"/trips/{trip}/guest", self.bob[1])
        self.assertEqual(self.show(trip, self.boss)["places_taken"], 2)

    def test_drop_out_and_accept_still_work(self):
        trip = self.trip()
        for who in (self.ann, self.bob, self.cat):
            self.signup(trip, who)
        self.clock(CLOSED)
        self.dropout(trip, self.ann)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", self.bob[1]),
                         {"status": "going"})
        self.dropout(trip, self.cat)


class SettingValueTest(SettingsTest):
    def test_default_stays_open_until_the_start(self):
        trip = self.trip()
        self.clock("2027-05-01T07:59:59Z")
        self.assertEqual(self.signup(trip, self.member("Ann")), {"status": "going"})

    def test_part_hours_and_very_large_numbers(self):
        trip = self.trip(places=5)
        ann = self.member("Ann")
        self.clock("2027-05-01T07:31:00Z")
        for value in ("0.5", "1e300", "1" + "0" * 400):
            self.configure(value)
            self.assertEqual(self.call("POST", f"/trips/{trip}/signup", ann[1]),
                             (409, {"error": "signups_closed"}))

    def test_bad_value_stops_startup(self):
        for value in ("-1", "-0.5", '"12"', "true", "null", "NaN", "Infinity"):
            with self.subTest(value), self.assertRaises(ConfigError):
                self.configure(value)


if __name__ == "__main__":
    unittest.main()
