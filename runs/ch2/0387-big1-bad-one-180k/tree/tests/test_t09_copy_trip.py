"""Ticket 9: copy a trip."""

import unittest

from support import START, ClubTest

LATER = "2027-09-01T08:00:00Z"


class CopyTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.deb = self.member("Deb Boss", organiser=True)
        self.walk = self.trip(places=4, title="Ridge walk")
        self.ok("PATCH", f"/trips/{self.walk}", {"meeting_point": "Car park", "contacts": [1, self.deb]})
        self.join(self.walk, self.ann)

    def copy(self, body=None, who=1, trip=None):
        return self.call("POST", f"/trips/{trip or self.walk}/copy", {"starts_at": LATER} if body is None else body, who=who)

    def test_copy_has_the_same_details_and_nobody_booked(self):
        got, reply = self.copy()
        self.assertEqual(got, 201)
        new = self.ok("GET", f"/trips/{reply['id']}")
        self.assertNotEqual(reply["id"], self.walk)
        self.assertEqual((new["title"], new["places"], new["meeting_point"], new["contacts"]),
                         ("Ridge walk", 4, "Car park", [1, self.deb]))
        self.assertEqual(new["starts_at"], LATER)
        self.assertEqual(new["going"], [])
        self.assertFalse(new["cancelled"])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["starts_at"], START)

    def test_a_cancelled_trip_copies_as_not_cancelled(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        got, reply = self.copy()
        self.assertEqual(got, 201)
        self.assertFalse(self.ok("GET", f"/trips/{reply['id']}")["cancelled"])

    def test_members_are_refused(self):
        self.assertEqual(self.copy(who=self.ann)[0], 403)

    def test_bad_start_times(self):
        for body in ({}, {"starts_at": None}, {"starts_at": "soon"}, {"starts_at": "2027-03-01T08:00:00Z"},
                     {"starts_at": "2027-04-01T12:00:00Z"}, {"starts_at": 5}):
            with self.subTest(body=body):
                got, reply = self.copy(body)
                self.assertEqual(got, 400, reply)
                self.assertTrue(reply["message"])

    def test_unknown_trip(self):
        self.assertEqual(self.copy(trip=99)[0], 404)


if __name__ == "__main__":
    unittest.main()
