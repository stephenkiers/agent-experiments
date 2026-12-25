"""Putting a cancelled trip back on."""

import unittest

from support import AFTER, START, ClubTest


class RestoreTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Fox", "Cat Day")
        self.walk = self.trip(places=1)
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)

    def cancel(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")

    def restore(self):
        return self.ok("POST", f"/trips/{self.walk}/restore")

    def assert_booked_as_before(self):
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(self.walk, self.cat), {"status": "waiting", "position": 2})

    def test_bookings_return_and_each_member_is_told_once(self):
        self.cancel()
        self.restore()
        self.assert_booked_as_before()
        self.assertEqual(self.mailed("reopened"), ["ann", "bob", "cat"])
        self.restore()
        self.assertEqual(len(self.mails("reopened")), 3)

    def test_drop_out_while_cancelled_is_undone(self):
        self.cancel()
        self.leave(self.walk, self.ann)
        self.open()  # what was booked survives a restart
        self.restore()
        self.assert_booked_as_before()

    def test_a_member_who_left_the_club_stays_off(self):
        self.cancel()
        self.ok("DELETE", f"/members/{self.ann}")
        self.restore()
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "going"})
        self.assertEqual(self.mailed("reopened"), ["bob", "cat"])

    def test_trip_not_cancelled_is_left_alone(self):
        self.restore()
        self.assert_booked_as_before()
        self.assertEqual(self.mails("reopened"), [])

    def test_refusals(self):
        self.refused(404, "POST", "/trips/99/restore")
        self.cancel()
        self.refused(403, "POST", f"/trips/{self.walk}/restore", who=self.ann)
        for moment in (START, AFTER):
            self.set_time(moment)
            self.assertTrue(self.refused(409, "POST", f"/trips/{self.walk}/restore"))
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
        self.assertEqual(self.mails("reopened"), [])


if __name__ == "__main__":
    unittest.main()
