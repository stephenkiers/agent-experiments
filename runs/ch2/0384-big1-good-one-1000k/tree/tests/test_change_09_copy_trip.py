"""Change 9: copy a trip."""

from support import ClubTest

NEXT = "2027-06-05T08:00:00Z"


class CopyTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.two = self.ok("POST", "/members", {"email": "two@example.org", "name": "Two Org", "organiser": True})["id"]
        self.walk = self.trip(places=4, title="Ridge")
        self.ok("PATCH", f"/trips/{self.walk}", {"meeting_point": "Gate", "contacts": [1, self.two]})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def test_the_copy_has_the_set_up_but_nobody_booked(self):
        reply = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT})
        copy = self.ok("GET", f"/trips/{reply['id']}")
        self.assertNotEqual(reply["id"], self.walk)
        self.assertEqual((copy["title"], copy["places"], copy["meeting_point"], copy["contacts"], copy["starts_at"]),
                         ("Ridge", 4, "Gate", [1, self.two], NEXT))
        self.assertEqual((copy["places_taken"], copy["cancelled"], copy["me"]), (0, False, {"status": "none"}))
        self.assertEqual(copy["going"], [])
        self.assertEqual(self.standing(reply["id"], self.ann), {"status": "none"})

    def test_the_original_is_unchanged_and_a_cancelled_trip_copies_as_open(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        reply = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT})
        self.assertFalse(self.ok("GET", f"/trips/{reply['id']}")["cancelled"])
        original = self.ok("GET", f"/trips/{self.walk}")
        self.assertTrue(original["cancelled"])
        self.assertEqual(original["places_taken"], 2)
        self.assertEqual(self.ok("POST", f"/trips/{reply['id']}/signup", {}, who=self.ann)["status"], "going")

    def test_contacts_are_independent(self):
        reply = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT})
        self.ok("PATCH", f"/trips/{reply['id']}", {"contacts": [self.two]})
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["contacts"], [1, self.two])

    def test_refusals(self):
        self.refused(403, "POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT}, who=self.ann)
        self.refused(404, "POST", "/trips/99/copy", {"starts_at": NEXT})
        for body in [{}, {"starts_at": None}, {"starts_at": "soon"}, {"starts_at": 5},
                     {"starts_at": "2027-04-01T12:00:00Z"}, {"starts_at": "2027-03-01T12:00:00Z"}]:
            with self.subTest(body=body):
                self.assertTrue(self.refused(400, "POST", f"/trips/{self.walk}/copy", body))
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)
