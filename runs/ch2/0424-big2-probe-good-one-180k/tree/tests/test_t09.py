from support import ClubTest


class CopyTrip(ClubTest):
    def test_copy(self):
        ann = self.member("Ann Lee")
        boss2 = self.member("Bea Org", organiser=True)
        t = self.trip(places=7, title="Ridge")
        self.ok("PATCH", f"/trips/{t}", {"meeting_point": "Pier", "contacts": [1, boss2]})
        self.join(t, ann)
        self.ok("POST", f"/trips/{t}/cancel", {})
        status, reply = self.call("POST", f"/trips/{t}/copy", {"starts_at": "2027-06-01T08:00:00Z"})
        self.assertEqual(status, 201)
        new = self.ok("GET", f"/trips/{reply['id']}")
        self.assertEqual((new["title"], new["places"], new["meeting_point"], new["contacts"], new["cancelled"]),
                         ("Ridge", 7, "Pier", [1, boss2], False))
        self.assertEqual(new["starts_at"], "2027-06-01T08:00:00Z")
        self.assertEqual(new["places_taken"], 0)
        self.assertEqual(new["me"]["status"], "none")
        self.assertTrue(self.ok("GET", f"/trips/{t}")["cancelled"])

    def test_refusals(self):
        ann = self.member("Ann Lee")
        t = self.trip()
        self.refused(403, "POST", f"/trips/{t}/copy", {"starts_at": "2027-06-01T08:00:00Z"}, who=ann)
        self.refused(400, "POST", f"/trips/{t}/copy", {})
        self.refused(400, "POST", f"/trips/{t}/copy", {"starts_at": "2027-03-01T08:00:00Z"})
        self.refused(400, "POST", f"/trips/{t}/copy", {"starts_at": "2027-04-01T12:00:00Z"})
        self.refused(400, "POST", f"/trips/{t}/copy", {"starts_at": "soon"})
        self.refused(404, "POST", "/trips/99/copy", {"starts_at": "2027-06-01T08:00:00Z"})
