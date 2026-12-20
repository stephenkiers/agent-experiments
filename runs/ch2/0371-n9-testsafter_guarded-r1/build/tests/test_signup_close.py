import unittest

from helpers import ClubTest

from club.config import ConfigError, parse

CLOSED = "Sign-ups for this trip have closed."


class SignupClose(ClubTest):
    # Trips start at 2027-05-01T08:00:00Z; with 12 hours, sign-ups close at 20:00 the day before.
    def closes(self, hours):
        (self.data / "config.json").write_text('{"signup_closes_hours": %s}' % hours)

    def refused(self, trip, session, **body):
        reply = self.call("POST", f"/trips/{trip}/signup", session, body, expect=409)
        self.assertEqual(reply, {"message": CLOSED})

    def test_open_until_exactly_the_limit_then_refused(self):
        self.closes(12)
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=5)
        self.clock("2027-04-30T20:00:00Z")
        self.assertEqual(self.signup(trip, a), {"status": "going"})
        self.clock("2027-04-30T20:00:01Z")
        self.refused(trip, b[2])
        self.refused(trip, self.boss, member_id=b[0])
        self.assertEqual(self.me(trip, b)["status"], "none")

    def test_existing_booking_can_be_repeated_but_not_grown(self):
        self.closes(1.5)
        a = self.member("Ann A")
        trip = self.trip(places=5)
        self.signup(trip, a)
        self.clock("2027-05-01T07:00:00Z")
        self.assertEqual(self.signup(trip, a), {"status": "going"})
        self.refused(trip, a[2], guest_name="Gus")
        self.assertIsNone(self.me(trip, a)["guest_name"])

    def test_dropping_out_and_accepting_still_work(self):
        self.closes(48)
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.signup(trip, a)
        self.signup(trip, b)
        self.clock("2027-04-30T12:00:00Z")
        self.drop(trip, a)
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", b[2]), {"status": "going"})
        self.drop(trip, b)
        self.refused(trip, b[2])

    def test_default_is_open_until_the_start(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.clock("2027-05-01T07:59:59Z")
        self.assertEqual(self.signup(trip, a), {"status": "going"})

    def test_very_large_value_closes_without_error(self):
        self.closes("1e300")
        a = self.member("Ann A")
        self.refused(self.trip(), a[2])

    def test_bad_values_are_mistakes(self):
        for bad in ('-1', '-0.5', '"12"', 'true', 'null', '[]', 'NaN', 'Infinity'):
            with self.subTest(bad), self.assertRaises(ConfigError):
                parse('{"signup_closes_hours": %s}' % bad)


if __name__ == "__main__":
    unittest.main()
