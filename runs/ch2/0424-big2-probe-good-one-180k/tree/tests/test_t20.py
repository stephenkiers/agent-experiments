from support import ClubTest


class Restore(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip(places=2)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)
        self.ok("POST", f"/trips/{self.walk}/cancel", {})

    def test_restore_keeps_bookings_and_tells_everyone(self):
        self.ok("POST", f"/trips/{self.walk}/restore", {})
        trip = self.ok("GET", f"/trips/{self.walk}")
        self.assertFalse(trip["cancelled"])
        self.assertEqual([g["member_id"] for g in trip["going"]], [self.ann, self.bob])
        self.assertEqual([g["member_id"] for g in trip["waiting"]], [self.cy])
        self.assertEqual(sorted(self.mailed("reopened")), ["ann", "bob", "cy"])
        self.assertEqual(len(self.mails("reopened")), 3)
        self.assertIn("back on", self.mails("reopened")[0]["subject"])
        self.ok("POST", f"/trips/{self.walk}/signup", {}, who=self.member("Dee Eve"))

    def test_not_cancelled_changes_nothing(self):
        self.ok("POST", f"/trips/{self.walk}/restore", {})
        self.ok("POST", f"/trips/{self.walk}/restore", {})
        self.assertEqual(len(self.mails("reopened")), 3)

    def test_refusals(self):
        self.refused(403, "POST", f"/trips/{self.walk}/restore", {}, who=self.ann)
        self.refused(404, "POST", "/trips/99/restore", {})
        self.set_time("2027-05-01T08:00:00Z")
        self.refused(409, "POST", f"/trips/{self.walk}/restore", {})
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
        self.assertEqual(self.mails("reopened"), [])

    def test_reopen_costs_unchanged(self):
        self.ok("POST", f"/trips/{self.walk}/reopen", {})
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}")["cancelled"])
