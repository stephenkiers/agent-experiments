from support import ClubTest, AFTER


class RestoreTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dunn")
        self.walk = self.trip(places=1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)
        self.ok("POST", f"/trips/{self.walk}/cancel")

    def test_restore_reopens_with_same_bookings_and_mails_each_once(self):
        self.ok("POST", f"/trips/{self.walk}/restore")
        shown = self.ok("GET", f"/trips/{self.walk}")
        self.assertFalse(shown["cancelled"])
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "going")
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "waiting")
        self.assertEqual(self.standing(self.walk, self.bob)["position"], 1)
        self.assertEqual(self.standing(self.walk, self.cy)["position"], 2)
        self.assertEqual(sorted(self.mailed("reopened")), ["ann", "bob", "cy"])
        self.assertIn("back on", self.mails("reopened")[0]["subject"])
        self.join(self.walk, self.member("Di Fox"))

    def test_members_get_403_and_missing_trip_404(self):
        self.refused(403, "POST", f"/trips/{self.walk}/restore", who=self.ann)
        self.refused(404, "POST", "/trips/999/restore")
        self.assertEqual(self.mails("reopened"), [])

    def test_restoring_an_open_trip_changes_nothing(self):
        self.ok("POST", f"/trips/{self.walk}/restore")
        before = len(self.mails())
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(len(self.mails()), before)
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}")["cancelled"])

    def test_started_trip_cannot_be_restored(self):
        self.set_time(AFTER)
        message = self.refused(409, "POST", f"/trips/{self.walk}/restore")
        self.assertTrue(message)
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
        self.assertEqual(self.mails("reopened"), [])

    def test_reopen_still_only_reopens_costs(self):
        self.ok("POST", f"/trips/{self.walk}/reopen")
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
