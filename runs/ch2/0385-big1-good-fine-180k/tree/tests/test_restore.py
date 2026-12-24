"""Putting a cancelled trip back on."""

from support import AFTER, ClubTest


class RestoreTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)

    def test_restores_with_same_bookings_and_mails_each_once(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(self.walk, self.cat), {"status": "waiting", "position": 2})
        self.assertEqual(self.mailed("reopened"), ["ann", "bob", "cat"])
        self.assertIn("back on", self.mails("reopened")[0]["subject"])

    def test_trip_that_is_not_cancelled_changes_nothing(self):
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(self.mails("reopened"), [])
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})

    def test_restoring_twice_mails_once(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(self.mailed("reopened"), ["ann", "bob", "cat"])

    def test_members_refused_and_unknown_trip(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.refused(403, "POST", f"/trips/{self.walk}/restore", None, who=self.ann)
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
        self.refused(404, "POST", "/trips/999/restore", None)

    def test_started_trip_cannot_be_restored(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.set_time(AFTER)
        status, body = self.call("POST", f"/trips/{self.walk}/restore", None, 1)
        self.assertEqual(status, 409)
        self.assertTrue(body["message"])
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
        self.assertEqual(self.mails("reopened"), [])

    def test_reopen_still_only_reopens_costs(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.ok("POST", f"/trips/{self.walk}/reopen")
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
        self.assertEqual(self.mails("reopened"), [])

    def test_member_who_left_while_cancelled_is_not_kept(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.ok("DELETE", f"/members/{self.ann}")
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "going"})
        self.assertEqual(self.mailed("reopened"), ["bob", "cat"])
