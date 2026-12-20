import json
import os
import tempfile
import unittest

from support import ServerTest

from club import config

# Trips start at 2027-05-10T08:00:00Z, so with 12 hours sign-ups close at 20:00 the night before.
AT_CLOSE = "2027-05-09T20:00:00Z"
CLOSED = "2027-05-09T20:00:01Z"


class SignupCloses(ServerTest):
    config = {"signup_closes_hours": 12}

    def closed(self, trip, session, **body):
        status, reply = self.call("POST", f"/trips/{trip}/signup", body, session)
        self.assertEqual((status, reply.get("error")), (409, "signup_closed"), reply)
        self.assertTrue(reply["message"])

    def test_open_up_to_the_limit_and_closed_after_it(self):
        trip = self.trip(places=5)
        _, mary = self.member("Mary Obi")
        sam_id, sam = self.member("Sam Lee")
        self.clock(AT_CLOSE)
        self.assertEqual(self.signup(trip, mary), {"status": "going"})
        self.clock(CLOSED)
        sent = len(self.mail())
        self.closed(trip, sam)
        self.closed(trip, self.boss, member_id=sam_id)
        self.closed(trip, mary, guest_name="Jo")
        self.assertEqual(self.show(trip, self.boss)["places_taken"], 1)
        self.assertEqual(len(self.mail()), sent)

    def test_signing_up_again_and_dropping_out_still_work(self):
        trip = self.trip(places=5)
        _, mary = self.member("Mary Obi")
        self.signup(trip, mary, guest_name="Jo")
        self.clock(CLOSED)
        self.assertEqual(self.signup(trip, mary), {"status": "going"})
        self.assertEqual(self.signup(trip, mary, guest_name="Jo"), {"status": "going"})
        self.assertEqual(self.dropout(trip, mary, guest_only=True), {"status": "going"})
        self.assertEqual(self.dropout(trip, mary), {"status": "not_going"})
        self.closed(trip, mary)

    def test_an_offered_place_can_still_be_accepted(self):
        trip = self.trip(places=1)
        _, mary = self.member("Mary Obi")
        _, sam = self.member("Sam Lee")
        self.signup(trip, mary)
        self.signup(trip, sam)
        self.clock(CLOSED)
        self.dropout(trip, mary)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", {}, sam), {"status": "going"})

    def test_a_started_trip_says_it_has_started(self):
        trip = self.trip()
        _, mary = self.member("Mary Obi")
        self.clock("2027-05-10T08:00:00Z")
        self.refused("trip_started", "POST", f"/trips/{trip}/signup", {}, mary)


class OpenByDefault(ServerTest):
    def test_sign_up_just_before_the_start(self):
        trip = self.trip()
        _, mary = self.member("Mary Obi")
        self.clock("2027-05-10T07:59:59Z")
        self.assertEqual(self.signup(trip, mary), {"status": "going"})


class SettingValues(unittest.TestCase):
    def load(self, value):
        with tempfile.TemporaryDirectory() as data:
            with open(os.path.join(data, "config.json"), "w") as f:
                f.write('{"signup_closes_hours": %s}' % value)
            return config.load(data)["signup_closes_hours"]

    def test_numbers_of_zero_or_more_are_accepted(self):
        for value in (0, 12, 1.5):
            with self.subTest(value=value):
                self.assertEqual(self.load(json.dumps(value)), value)

    def test_anything_else_stops_the_start(self):
        for value in ("-1", "-0.5", '"12"', "true", "null", "[]", "NaN", "Infinity"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(config.ConfigError, "signup_closes_hours"):
                    self.load(value)


if __name__ == "__main__":
    unittest.main()
