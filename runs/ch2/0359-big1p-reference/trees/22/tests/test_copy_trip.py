"""Copying a trip to set up the next one."""

import unittest

from support import NOW, START, ClubTest

NEXT = "2027-06-05T08:00:00Z"


class CopyTripTest(ClubTest):
    def copy(self, trip, starts_at=NEXT):
        status, reply = self.call("POST", f"/trips/{trip}/copy", {"starts_at": starts_at})
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def test_copy_takes_the_details_but_no_bookings(self):
        ann = self.member("Ann Lee")
        cat = self.member("Cat Day", organiser=True)
        trip = self.trip(places=1)
        self.ok("PATCH", f"/trips/{trip}", {"meeting_point": "Station", "contacts": [cat, 1]})
        self.join(trip, ann)
        self.join(trip, cat)
        new = self.copy(trip)
        self.assertNotEqual(new, trip)
        view = self.ok("GET", f"/trips/{new}")
        self.assertEqual(
            {key: view[key] for key in ("title", "places", "meeting_point", "contacts", "starts_at",
                                        "places_taken", "cancelled", "going", "waiting")},
            {"title": "Peak walk", "places": 1, "meeting_point": "Station", "contacts": [cat, 1],
             "starts_at": NEXT, "places_taken": 0, "cancelled": False, "going": [], "waiting": []})
        self.assertEqual(self.standing(trip, ann), {"status": "going"})

    def test_copy_of_a_cancelled_past_trip_is_open(self):
        trip = self.trip()
        self.ok("POST", f"/trips/{trip}/cancel")
        self.at("2027-05-02T08:00:00Z")
        new = self.copy(trip)
        self.assertFalse(self.ok("GET", f"/trips/{new}")["cancelled"])
        self.assertEqual(self.join(new, self.member("Ann Lee")), {"status": "going"})

    def test_refusals_make_no_trip(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        path = f"/trips/{trip}/copy"
        for body in [{}, {"starts_at": None}, {"starts_at": ""}, {"starts_at": "soon"},
                     {"starts_at": 5}, {"starts_at": NOW}, {"starts_at": "2027-03-01T08:00:00Z"}]:
            with self.subTest(body=body):
                self.assertTrue(self.refused(400, "POST", path, body))
        self.refused(403, "POST", path, {"starts_at": START}, who=ann)
        self.refused(404, "POST", "/trips/99/copy", {"starts_at": START})
        self.assertEqual(len(self.ok("GET", "/trips?past=1")["trips"]), 1)


if __name__ == "__main__":
    unittest.main()
