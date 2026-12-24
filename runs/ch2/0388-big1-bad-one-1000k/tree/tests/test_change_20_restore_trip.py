"""Change 20: put a cancelled trip back on."""

from support import ClubTest


class RestoreTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=2)
        for member in (self.ann, self.bob, self.cat, self.dan):
            self.join(self.walk, member)
        self.url = f"/trips/{self.walk}"

    def booked(self):
        trip = self.ok("GET", self.url)
        return [l["member_id"] for l in trip["going"]], [l["member_id"] for l in trip["waiting"]]

    def test_everyone_is_booked_as_before_and_told(self):
        before = self.booked()
        self.ok("POST", f"{self.url}/cancel")
        self.assertTrue(self.ok("GET", self.url)["cancelled"])
        self.ok("POST", f"{self.url}/restore")
        trip = self.ok("GET", self.url)
        self.assertFalse(trip["cancelled"])
        self.assertEqual(self.booked(), before)
        self.assertEqual(sorted(self.mailed("reopened")), ["ann", "bob", "cat", "dan"])
        self.assertIn("back on", self.mails("reopened")[0]["body"])
        self.assertEqual(self.join(self.walk, self.member("Eve Fox"))["status"], "waiting")   # open for sign-ups

    def test_the_trip_works_again(self):
        self.ok("POST", f"{self.url}/cancel")
        self.refused(409, "POST", f"{self.url}/signup", {}, who=self.member("Eve Fox"))
        self.ok("POST", f"{self.url}/restore")
        self.leave(self.walk, self.ann)
        self.assertEqual(self.booked()[0], [self.bob, self.cat])         # the waiting list moves up again

    def test_restoring_a_trip_that_is_not_cancelled_does_nothing(self):
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.mails("reopened"), [])
        self.assertFalse(self.ok("GET", self.url)["cancelled"])
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/restore")                               # started, but not cancelled

    def test_a_cancelled_trip_that_has_started_cannot_come_back(self):
        self.ok("POST", f"{self.url}/cancel")
        self.set_time("2027-05-01T08:00:00Z")
        self.assertTrue(self.refused(409, "POST", f"{self.url}/restore"))
        self.assertTrue(self.ok("GET", self.url)["cancelled"])
        self.assertEqual(self.mails("reopened"), [])

    def test_refusals(self):
        self.ok("POST", f"{self.url}/cancel")
        self.refused(403, "POST", f"{self.url}/restore", who=self.ann)
        self.refused(404, "POST", "/trips/99/restore")
        self.assertTrue(self.ok("GET", self.url)["cancelled"])

    def test_costs_reopen_is_a_different_thing(self):
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle")
        self.ok("POST", f"{self.url}/reopen")
        self.assertEqual(self.mails("reopened"), [])

    def test_a_member_who_left_the_club_does_not_come_back(self):
        self.ok("POST", f"{self.url}/cancel")
        self.ok("DELETE", f"/members/{self.bob}")
        self.ok("POST", f"{self.url}/restore")
        going, waiting = self.booked()
        self.assertNotIn(self.bob, going + waiting)
        self.assertNotIn("bob", self.mailed("reopened"))
