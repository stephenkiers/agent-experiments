"""Copying a trip to set up the next one."""

import unittest

from support import NOW, START, ClubTest

NEXT = "2027-06-05T08:00:00Z"


class CopyTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.cat = self.member("Cat Roe", organiser=True)
        self.old = self.ok("POST", "/trips", {"title": "Peak walk", "starts_at": START, "places": 1,
                                              "meeting_point": "Station"})["id"]
        self.ok("PATCH", f"/trips/{self.old}", {"contacts": [self.cat]})

    def copy(self, trip, starts_at=NEXT):
        status, reply = self.call("POST", f"/trips/{trip}/copy", {"starts_at": starts_at})
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def exported(self, trip):
        return next(t for t in self.ok("GET", "/export")["trips"] if t["id"] == trip)

    def test_copies_details_but_no_bookings(self):
        bob = self.member("Bob Day")
        self.join(self.old, self.ann)
        self.join(self.old, bob)
        before = self.exported(self.old)
        new = self.copy(self.old)
        self.assertNotEqual(new, self.old)
        copied = self.exported(new)
        for key in ("title", "places", "meeting_point", "contacts"):
            self.assertEqual(copied[key], before[key], key)
        self.assertEqual((copied["starts_at"], copied["going"], copied["waiting"], copied["cancelled"]),
                         (NEXT, [], [], False))
        self.assertEqual(self.exported(self.old), before)

    def test_copy_of_a_cancelled_or_past_trip_is_open(self):
        self.ok("POST", f"/trips/{self.old}/cancel")
        self.at("2027-05-02T08:00:00Z")
        new = self.copy(self.old)
        self.assertFalse(self.exported(new)["cancelled"])
        self.assertEqual(self.join(new, self.ann), {"status": "going"})

    def test_bad_start_times_are_refused_and_create_nothing(self):
        for body in [{}, {"starts_at": None}, {"starts_at": 5}, {"starts_at": "soon"},
                     {"starts_at": NOW}, {"starts_at": "2027-01-01T08:00:00Z"}]:
            with self.subTest(body=body):
                self.assertTrue(self.refused(400, "POST", f"/trips/{self.old}/copy", body))
        self.assertEqual(len(self.ok("GET", "/export")["trips"]), 1)

    def test_members_and_missing_trips(self):
        body = {"starts_at": NEXT}
        self.refused(403, "POST", f"/trips/{self.old}/copy", body, who=self.ann)
        self.refused(404, "POST", "/trips/99/copy", body)
        self.assertEqual(len(self.ok("GET", "/export")["trips"]), 1)


if __name__ == "__main__":
    unittest.main()
