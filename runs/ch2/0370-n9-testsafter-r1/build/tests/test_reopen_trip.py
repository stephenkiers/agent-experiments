import unittest

from support import LATE, ServerTest


class ReopenTrip(ServerTest):
    def cancel(self, trip):
        self.ok("POST", f"/trips/{trip}/cancel", self.chief, {"reason": "Storm"})

    def reopen(self, trip, session=None):
        return self.call("POST", f"/trips/{trip}/reopen", session or self.chief)

    def booked(self, trip):
        view = self.view(trip, ("", self.chief))
        return ([p["member_id"] for p in view["going"]],
                [p["member_id"] for p in view["waiting"]])

    def test_bookings_come_back_and_each_member_is_told_once(self):
        ann, bob, cat = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        trip = self.trip(places=1)
        for who in (ann, bob, cat):
            self.signup(trip, who)
        before = self.booked(trip)
        self.cancel(trip)

        status, reply = self.reopen(trip)
        self.assertEqual(status, 200, reply)
        self.assertEqual((reply["cancelled"], reply["cancel_reason"]), (False, ""))
        self.assertEqual(self.booked(trip), before)
        for who in (ann, bob, cat):
            self.wait_for_mail("reopened", who[2])
        self.assertIn("number 2 on", self.mail("reopened", cat[2])[0]["body"])
        self.assertNotIn("waiting list", self.mail("reopened", ann[2])[0]["body"])
        self.assertEqual(self.ok("GET", "/log", self.chief)["log"][-1]["action"], "trip_reopen")
        # The waiting list moves again.
        self.drop(trip, ann)
        self.assertEqual(self.status(trip, bob), "going")

        # Reopening again changes and sends nothing.
        before, mails = self.booked(trip), len(self.mail())
        self.assertEqual(self.reopen(trip)[0], 200)
        self.assertEqual((self.booked(trip), len(self.mail())), (before, mails))

    def test_refused_once_started_and_for_members(self):
        ann = self.member("Ann A")
        trip = self.trip()
        self.signup(trip, ann)
        self.cancel(trip)
        self.assertEqual(self.reopen(trip, ann[1])[0], 403)
        self.assertEqual(self.reopen(999)[0], 404)
        self.clock("2027-05-10T08:00:00Z")
        status, reply = self.reopen(trip)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertTrue(self.view(trip, ann)["cancelled"])
        self.assertEqual(self.mail("reopened"), [])

    def test_a_removed_member_does_not_come_back(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=1)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.cancel(trip)
        self.ok("DELETE", f"/members/{ann[0]}", self.chief)
        self.reopen(trip)
        self.assertEqual(self.booked(trip), ([bob[0]], []))
        self.assertEqual(self.mail("reopened", ann[2]), [])

    def test_a_held_offer_is_made_again(self):
        ann, bob, cat = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.signup(trip, cat, guest="Guest")
        self.drop(trip, ann)
        self.cancel(trip)
        self.clock("2027-05-05T12:00:00Z")  # well past the first deadline
        self.reopen(trip)
        self.assertEqual(self.status(trip, cat), "offered")
        self.wait_for_mail("offer", cat[2], 2)

    def test_reopened_late_the_free_place_is_announced(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=1)
        self.signup(trip, ann)
        self.signup(trip, bob, guest="Guest")
        self.drop(trip, ann)
        self.cancel(trip)
        self.clock(LATE)
        self.reopen(trip)
        self.assertEqual(self.status(trip, bob), "offered")
        self.wait_for_mail("place_free", bob[2])


if __name__ == "__main__":
    unittest.main()
