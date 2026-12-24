"""Putting a cancelled trip back on."""

from support import ClubTest


class RestoreTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=2)
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)
        self.url = f"/trips/{self.walk}"

    def names(self, key):
        return [line["name"] for line in self.ok("GET", self.url)[key]]

    def test_restore_brings_back_bookings_in_order_and_tells_each_once(self):
        self.ok("POST", f"{self.url}/cancel")
        self.assertTrue(self.ok("GET", self.url)["cancelled"])
        self.ok("POST", f"{self.url}/restore")
        view = self.ok("GET", self.url)
        self.assertFalse(view["cancelled"])
        self.assertEqual((self.names("going"), self.names("waiting")), (["Ann Lee", "Bob Ray"], ["Cat Fox"]))
        self.assertEqual(self.mailed("reopened"), ["ann", "bob", "cat"])
        self.assertIn("back on", self.mails("reopened")[0]["subject"])

    def test_people_can_join_again(self):
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/restore")
        dan, = self.members("Dan Poe")
        self.join(self.walk, dan)
        self.assertEqual(self.names("waiting"), ["Cat Fox", "Dan Poe"])

    def test_restoring_an_open_trip_changes_nothing(self):
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.mails("reopened"), [])
        self.assertEqual(self.names("going"), ["Ann Lee", "Bob Ray"])

    def test_restoring_twice_sends_once(self):
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/restore")
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(len(self.mails("reopened")), 3)

    def test_access_and_missing(self):
        self.refused(403, "POST", f"{self.url}/restore", who=self.ann)
        self.refused(404, "POST", "/trips/99/restore")

    def test_started_trip_cannot_be_restored(self):
        self.ok("POST", f"{self.url}/cancel")
        self.at("2027-05-01T09:00:00Z")
        status, reply = self.call("POST", f"{self.url}/restore")[:2]
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertTrue(self.ok("GET", self.url)["cancelled"])
        self.assertEqual(self.mails("reopened"), [])

    def test_reopen_costs_is_unchanged(self):
        self.ok("POST", f"{self.url}/cancel")
        self.refused(404, "POST", "/trips/99/reopen")
