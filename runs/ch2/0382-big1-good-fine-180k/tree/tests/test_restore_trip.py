import unittest

from support import AFTER, LATE, ClubTest


class RestoreTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann A", "Bob B", "Cat C")
        self.walk = self.trip(places=2)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)

    def cancel(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")

    def restore(self):
        return self.call("POST", f"/trips/{self.walk}/restore")

    def assert_booked_as_before(self):
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "going"})
        self.assertEqual(self.standing(self.walk, self.cat), {"status": "waiting", "position": 1})

    def test_restore_books_everyone_again_and_tells_them_once(self):
        self.cancel()
        self.assertEqual(self.restore()[0], 200)
        self.assert_booked_as_before()
        self.assertEqual(self.mailed("reopened"), ["ann", "bob", "cat"])
        self.assertEqual(self.restore()[0], 200)
        self.assertEqual(len(self.mails("reopened")), 3)

    def test_drop_out_while_cancelled_is_undone_even_after_a_restart(self):
        self.cancel()
        self.leave(self.walk, self.ann)
        self.open()
        self.restore()
        self.assert_booked_as_before()

    def test_removed_member_is_not_booked_again(self):
        self.cancel()
        self.ok("DELETE", f"/members/{self.ann}")
        self.restore()
        self.assertEqual(self.mailed("reopened"), ["bob", "cat"])
        self.assertEqual(self.standing(self.walk, self.cat), {"status": "going"})

    def test_drop_out_of_a_cancelled_trip_is_not_late(self):
        self.cancel()
        self.set_time(LATE)
        self.leave(self.walk, self.ann)
        self.assertNotIn(self.walk, self.office.record.ledgers)

    def test_trip_that_is_not_cancelled_is_left_alone(self):
        self.assertEqual(self.restore()[0], 200)
        self.set_time(AFTER)
        self.assertEqual(self.restore()[0], 200)
        self.assertEqual(self.mails("reopened"), [])

    def test_refusals(self):
        self.refused(404, "POST", "/trips/99/restore")
        self.cancel()
        self.refused(403, "POST", f"/trips/{self.walk}/restore", who=self.ann)
        self.set_time(AFTER)
        self.refused(409, "POST", f"/trips/{self.walk}/restore")
        self.assertEqual(self.mails("reopened"), [])


if __name__ == "__main__":
    unittest.main()
