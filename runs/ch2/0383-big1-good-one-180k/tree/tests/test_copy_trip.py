"""Copying a trip."""

from support import ClubTest

NEXT = "2027-06-05T08:00:00Z"


class CopyTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, = self.members("Ann Lee")
        self.boss2 = self.member("Dee Roe", organiser=True)
        self.walk = self.ok("POST", "/trips", {"title": "Ridge", "starts_at": "2027-05-01T08:00:00Z",
                                               "places": 4, "meeting_point": "Car park"})["id"]
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1, self.boss2]})

    def test_copy_has_the_same_details_and_nobody_booked(self):
        self.join(self.walk, self.ann)
        got, reply = self.call("POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT})
        self.assertEqual(got, 201)
        new = self.ok("GET", f"/trips/{reply['id']}")
        self.assertNotEqual(reply["id"], self.walk)
        self.assertEqual((new["title"], new["places"], new["meeting_point"], new["contacts"]),
                         ("Ridge", 4, "Car park", [1, self.boss2]))
        self.assertEqual(new["starts_at"][:10], "2027-06-05")
        self.assertEqual(new["places_taken"], 0)
        self.assertEqual(new["cancelled"], False)
        self.assertEqual(len(self.ok("GET", f"/trips/{self.walk}")["going"]), 1)

    def test_copy_of_a_cancelled_trip_is_not_cancelled(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        new = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT})["id"]
        self.assertFalse(self.ok("GET", f"/trips/{new}")["cancelled"])

    def test_refusals(self):
        self.refused(403, "POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT}, who=self.ann)
        self.refused(400, "POST", f"/trips/{self.walk}/copy", {})
        self.refused(400, "POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-03-01T08:00:00Z"})
        self.refused(400, "POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-04-01T12:00:00Z"})
        self.refused(400, "POST", f"/trips/{self.walk}/copy", {"starts_at": "soon"})
        self.refused(404, "POST", "/trips/99/copy", {"starts_at": NEXT})
