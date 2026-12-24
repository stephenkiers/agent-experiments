"""Ticket 20: put a cancelled trip back on."""

import unittest

from club.wording import Wording
from pathlib import Path
from support import ClubTest


class RestoreTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=2)
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.url = f"/trips/{self.walk}"

    def places(self):
        view = self.ok("GET", self.url)
        return [e["member_id"] for e in view["going"]], [e["member_id"] for e in view["waiting"]]

    def test_restore_puts_it_back_with_the_same_bookings(self):
        before = self.places()
        self.ok("POST", f"{self.url}/cancel")
        self.assertTrue(self.ok("GET", self.url)["cancelled"])
        self.ok("POST", f"{self.url}/restore")
        self.assertFalse(self.ok("GET", self.url)["cancelled"])
        self.assertEqual(self.places(), before)
        self.assertEqual(self.standing(self.walk, self.cat), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})

    def test_everyone_booked_gets_one_reopened_mail(self):
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/restore")
        mails = self.mails("reopened")
        self.assertEqual(sorted(self.mailed("reopened")), ["ann", "bob", "cat"])
        self.assertIn("Peak walk", mails[0]["subject"])
        self.assertIn("back on", mails[0]["body"])
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(len(self.mails("reopened")), 3)

    def test_it_is_open_for_booking_again(self):
        dan = self.member("Dan Poe")
        self.ok("POST", f"{self.url}/cancel")
        self.refused(409, "POST", f"{self.url}/signup", {}, who=dan)
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.join(self.walk, dan)["status"], "waiting")

    def test_not_cancelled_changes_nothing(self):
        before = self.places()
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.places(), before)
        self.assertEqual(self.mails("reopened"), [])

    def test_started_trip_cannot_be_restored(self):
        self.ok("POST", f"{self.url}/cancel")
        self.at("2027-05-01T09:00:00Z")
        self.assertTrue(self.refused(409, "POST", f"{self.url}/restore"))
        self.assertTrue(self.ok("GET", self.url)["cancelled"])
        self.assertEqual(self.mails("reopened"), [])

    def test_members_get_403_and_unknown_trips_404(self):
        self.ok("POST", f"{self.url}/cancel")
        self.refused(403, "POST", f"{self.url}/restore", who=self.ann)
        self.assertTrue(self.ok("GET", self.url)["cancelled"])
        self.refused(404, "POST", "/trips/999/restore")

    def test_reopen_still_only_reopens_costs(self):
        self.ok("POST", f"{self.url}/cancel")
        self.call("POST", f"{self.url}/reopen")
        self.assertTrue(self.ok("GET", self.url)["cancelled"])

    def test_the_wording_is_built_in(self):
        subject, body = Wording.read(Path("/nonexistent")).write("reopened", {"trip_title": "T"})
        self.assertIn("T", subject)


if __name__ == "__main__":
    unittest.main()
