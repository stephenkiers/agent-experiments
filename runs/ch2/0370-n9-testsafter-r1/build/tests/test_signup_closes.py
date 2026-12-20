import json
import os
import unittest

from support import TRIP_STARTS, ServerTest

from club import settings

CLOSING = "2027-05-09T20:00:00Z"  # 12 hours before TRIP_STARTS
AFTER = "2027-05-09T20:00:01Z"


class SignupCloses(ServerTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Ash")
        self.bob = self.member("Bob Birch")
        self.cat = self.member("Cat Cole")

    def configure(self, **values):
        with open(os.path.join(self.data, "config.json"), "w") as handle:
            json.dump(values, handle)

    def refused(self, trip, session, body):
        status, reply = self.call("POST", f"/trips/{trip}/signup", session, body)
        self.assertEqual(status, 409, reply)
        self.assertIn("closed", reply["message"])

    def test_open_until_the_start_by_default(self):
        trip = self.trip()
        self.clock("2027-05-10T07:59:59Z")
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})

    def test_open_at_the_limit_and_closed_after_it(self):
        self.configure(signup_closes_hours=12)
        trip = self.trip(places=5)
        self.clock(CLOSING)
        self.signup(trip, self.ann)
        self.clock(AFTER)
        self.refused(trip, self.bob[1], {})
        self.refused(trip, self.chief, {"member_id": self.bob[0]})
        self.assertEqual(self.view(trip, self.bob)["me"]["status"], "none")
        self.assertEqual(self.view(trip, self.bob)["places_taken"], 1)

    def test_fractions_of_an_hour(self):
        self.configure(signup_closes_hours=0.5)
        trip = self.trip(places=5)
        self.clock("2027-05-10T07:30:00Z")
        self.signup(trip, self.ann)
        self.clock("2027-05-10T07:30:01Z")
        self.refused(trip, self.bob[1], {})

    def test_a_very_large_number_closes_sign_ups(self):
        self.configure(signup_closes_hours=1e300)
        self.refused(self.trip(), self.ann[1], {})

    def test_existing_bookings_but_no_new_guest(self):
        self.configure(signup_closes_hours=12)
        trip = self.trip(places=5)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob, guest="Gus")
        self.clock(AFTER)
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.refused(trip, self.ann[1], {"guest_name": "Hal"})
        self.signup(trip, self.bob, guest="Gail")  # only the name changes
        self.assertEqual(self.view(trip, self.bob)["me"]["guest_name"], "Gail")
        self.assertEqual(self.view(trip, self.ann)["places_taken"], 3)

    def test_dropping_out_and_accepting_still_work(self):
        self.configure(signup_closes_hours=12)
        trip = self.trip(places=1, starts_at=TRIP_STARTS)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.clock(AFTER)
        self.drop(trip, self.ann)
        self.ok("POST", f"/trips/{trip}/accept", self.bob[1], {})
        self.assertEqual(self.status(trip, self.bob), "going")


class Setting(unittest.TestCase):
    def test_numbers_of_zero_or_more(self):
        for value in (0, 12, 1.5):
            self.assertEqual(settings.parse(json.dumps({"signup_closes_hours": value}))
                             ["signup_closes_hours"], value)
        self.assertEqual(settings.parse("{}")["signup_closes_hours"], 0)

    def test_anything_else_is_a_mistake(self):
        for text in ("-1", "-0.5", '"12"', "true", "null", "[]", "NaN", "Infinity"):
            with self.subTest(text):
                with self.assertRaisesRegex(settings.SettingsError, "signup_closes_hours"):
                    settings.parse('{"signup_closes_hours": %s}' % text)


if __name__ == "__main__":
    unittest.main()
