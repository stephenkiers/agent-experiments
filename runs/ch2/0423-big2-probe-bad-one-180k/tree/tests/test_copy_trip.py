"""Copying a trip."""

import unittest

from support import NOW, START, ClubTest


class CopyTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.dee = self.member("Dee Ode", organiser=True)
        self.walk = self.trip(places=7, title="Ridge")
        self.ok("PATCH", f"/trips/{self.walk}", {"meeting_point": "Car park", "contacts": [1, self.dee]})
        self.join(self.walk, self.ann)

    def test_copy_keeps_the_set_up_and_nobody_is_booked(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        new = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertNotEqual(new, self.walk)
        trip = self.ok("GET", f"/trips/{new}")
        self.assertEqual((trip["title"], trip["places"], trip["meeting_point"], trip["contacts"]),
                         ("Ridge", 7, "Car park", [1, self.dee]))
        self.assertEqual(trip["starts_at"], "2027-06-01T08:00:00Z")
        self.assertFalse(trip["cancelled"])
        self.assertEqual(trip["places_taken"], 0)
        self.assertEqual(trip["going"], [])
        self.ok("PATCH", f"/trips/{new}", {"contacts": [1]})
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["contacts"], [1, self.dee])

    def test_refusals(self):
        url = f"/trips/{self.walk}/copy"
        self.refused(403, "POST", url, {"starts_at": "2027-06-01T08:00:00Z"}, who=self.ann)
        self.refused(400, "POST", url, {})
        self.refused(400, "POST", url, {"starts_at": NOW})
        self.refused(400, "POST", url, {"starts_at": "2020-01-01T08:00:00Z"})
        self.refused(400, "POST", url, {"starts_at": "soon"})
        self.refused(404, "POST", "/trips/99/copy", {"starts_at": START})


if __name__ == "__main__":
    unittest.main()
