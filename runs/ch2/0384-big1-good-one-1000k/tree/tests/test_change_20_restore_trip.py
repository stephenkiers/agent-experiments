"""Change 20: put a cancelled trip back on."""

from support import AFTER, ClubTest


class RestoreTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=2)
        for member in (self.ann, self.bob, self.cat, self.dan):
            self.join(self.walk, member)
        self.url = f"/trips/{self.walk}"

    def state(self):
        trip = self.ok("GET", self.url)
        return trip["cancelled"], [(l["member_id"]) for l in trip["going"]], [l["member_id"] for l in trip["waiting"]]

    def test_everyone_is_booked_as_before_and_told_once(self):
        self.ok("POST", f"{self.url}/cancel")
        self.assertEqual(self.state()[0], True)
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.state(), (False, [self.ann, self.bob], [self.cat, self.dan]))
        self.assertEqual(self.mailed("reopened"), ["ann", "bob", "cat", "dan"])
        mail = self.mails("reopened")[0]
        self.assertIn("Peak walk", mail["subject"])
        self.assertEqual(self.standing(self.walk, self.cat), {"status": "waiting", "position": 1})

    def test_restoring_a_trip_that_is_not_cancelled_does_nothing(self):
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.state(), (False, [self.ann, self.bob], [self.cat, self.dan]))
        self.assertEqual(self.mails("reopened"), [])
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/restore")  # started but not cancelled: still nothing to do

    def test_restoring_twice_tells_once(self):
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/restore")
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(len(self.mails("reopened")), 4)

    def test_started_cancelled_trip_cannot_be_restored(self):
        self.ok("POST", f"{self.url}/cancel")
        self.set_time(AFTER)
        self.assertTrue(self.refused(409, "POST", f"{self.url}/restore"))
        self.assertTrue(self.ok("GET", self.url)["cancelled"])
        self.assertEqual(self.mails("reopened"), [])

    def test_only_organisers_and_known_trips(self):
        self.ok("POST", f"{self.url}/cancel")
        self.refused(403, "POST", f"{self.url}/restore", who=self.ann)
        self.refused(404, "POST", "/trips/99/restore")

    def test_people_who_dropped_out_during_the_cancellation_are_still_as_booked_at_cancel(self):
        self.ok("POST", f"{self.url}/cancel")
        self.leave(self.walk, self.ann)
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.state(), (False, [self.ann, self.bob], [self.cat, self.dan]))

    def test_a_member_removed_from_the_club_is_not_brought_back(self):
        self.ok("POST", f"{self.url}/cancel")
        self.ok("DELETE", f"/members/{self.bob}")
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.state(), (False, [self.ann, self.cat], [self.dan]))

    def test_reopen_still_only_reopens_settled_costs(self):
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/reopen")
        self.assertTrue(self.ok("GET", self.url)["cancelled"])

    def test_the_trip_is_open_for_signups_again_and_cancelling_again_works(self):
        self.ok("POST", f"{self.url}/cancel")
        self.refused(409, "POST", f"{self.url}/signup", {}, who=1)
        self.ok("POST", f"{self.url}/restore")
        self.ok("POST", f"{self.url}/cancel")
        self.assertEqual(len(self.mails("cancelled")), 8)
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.state(), (False, [self.ann, self.bob], [self.cat, self.dan]))

    def test_survives_a_restart_while_cancelled(self):
        self.ok("POST", f"{self.url}/cancel")
        self.open()
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.state()[1], [self.ann, self.bob])
