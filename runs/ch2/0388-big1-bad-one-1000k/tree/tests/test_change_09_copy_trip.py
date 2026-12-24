"""Change 9: copy a trip."""

from support import ClubTest

NEXT = "2027-08-01T08:00:00Z"


class CopyTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.zed = self.member("Zed Poe", organiser=True)
        self.walk = self.trip(places=7, title="Ridge")
        self.ok("PATCH", f"/trips/{self.walk}", {"meeting_point": "Church car park", "contacts": [1, self.zed]})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def test_the_copy_has_the_same_details_and_nobody_booked(self):
        reply = self.call("POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT})
        self.assertEqual(reply[0], 201)
        copy = self.ok("GET", f"/trips/{reply[1]['id']}")
        self.assertEqual((copy["title"], copy["places"], copy["meeting_point"], copy["contacts"],
                          copy["starts_at"], copy["places_taken"], copy["cancelled"]),
                         ("Ridge", 7, "Church car park", [1, self.zed], NEXT, 0, False))
        self.assertEqual(copy["going"] + copy["waiting"], [])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["places_taken"], 2)
        self.assertEqual(self.mails("booked"), [])

    def test_copying_a_cancelled_trip_gives_an_open_one(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        new = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT})["id"]
        self.assertFalse(self.ok("GET", f"/trips/{new}")["cancelled"])
        self.assertEqual(self.join(new, self.ann)["status"], "going")

    def test_the_copy_is_independent(self):
        new = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT})["id"]
        self.ok("PATCH", f"/trips/{new}", {"contacts": [1], "title": "Other"})
        original = self.ok("GET", f"/trips/{self.walk}")
        self.assertEqual((original["title"], original["contacts"]), ("Ridge", [1, self.zed]))

    def test_refusals(self):
        self.refused(403, "POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT}, who=self.ann)
        self.refused(404, "POST", "/trips/99/copy", {"starts_at": NEXT})
        self.refused(400, "POST", f"/trips/{self.walk}/copy", {})
        self.refused(400, "POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-04-01T12:00:00Z"})  # now
        self.refused(400, "POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-01-01T12:00:00Z"})
        self.refused(400, "POST", f"/trips/{self.walk}/copy", {"starts_at": "soon"})
        self.refused(400, "POST", f"/trips/{self.walk}/copy", {"starts_at": 5})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)
