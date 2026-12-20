"""Putting a cancelled trip back on."""

import unittest

from support import AFTER, LATE, REMINDER, START, ClubTest


class RestoreTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=1)
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)

    def cancel(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")

    def restore(self, **kwargs):
        return self.ok("POST", f"/trips/{self.walk}/restore", **kwargs)

    def assert_bookings_as_before(self):
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(self.walk, self.cat), {"status": "waiting", "position": 2})

    def test_bookings_return_and_each_is_told_once(self):
        self.cancel()
        self.restore()
        self.restore()
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
        self.assert_bookings_as_before()
        self.assertEqual(self.mailed("reopened"), ["ann", "bob", "cat"])
        mail = self.mails("reopened")[0]
        self.assertEqual(mail["subject"], "Peak walk is back on")
        self.assertIn("Hello Ann Lee,", mail["body"])

    def test_trip_that_is_not_cancelled_is_left_alone(self):
        before = len(self.mails())
        self.restore()
        self.assertEqual(len(self.mails()), before)
        self.set_time(AFTER)
        self.restore()

    def test_refusals(self):
        self.cancel()
        self.refused(403, "POST", f"/trips/{self.walk}/restore", who=self.ann)
        self.refused(404, "POST", "/trips/99/restore")
        self.set_time(START)
        self.refused(409, "POST", f"/trips/{self.walk}/restore")
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
        self.assertEqual(self.mails("reopened"), [])

    def test_member_removed_while_cancelled_does_not_come_back(self):
        self.cancel()
        self.ok("DELETE", f"/members/{self.ann}")
        self.restore()
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "going"})
        self.assertEqual(self.mailed("reopened"), ["bob", "cat"])
        self.assertEqual(self.mailed("moved"), ["bob"])

    def test_reminder_that_fell_due_while_cancelled_is_sent(self):
        self.cancel()
        self.at(REMINDER)
        self.restore()
        self.assertEqual(self.mailed("reminder"), ["ann"])

    def test_late_restore_keeps_the_waiting_list(self):
        self.cancel()
        self.set_time(LATE)
        self.restore()
        self.assert_bookings_as_before()


if __name__ == "__main__":
    unittest.main()
