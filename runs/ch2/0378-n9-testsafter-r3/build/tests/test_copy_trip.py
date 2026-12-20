import unittest

from support import ClubTest

LATER = "2027-06-01T08:00:00Z"


class CopyTripTest(ClubTest):
    def copy(self, trip, session=None, **data):
        return self.call("POST", f"/trips/{trip}/copy", session or self.boss, data)

    def trips(self):
        return self.ok("GET", "/trips", self.boss, query={"past": "true"})["trips"]

    def test_copies_the_details_but_not_the_bookings(self):
        other = self.member("Olly", organiser=True)
        trip = self.trip(places=1)
        self.ok("PATCH", f"/trips/{trip}", self.boss,
                {"meeting_point": "The station", "contacts": [other[0]]})
        ann, bob = self.member("Ann"), self.member("Bob")
        self.signup(trip, ann)
        self.signup(trip, bob)
        original = self.show(trip, self.boss)
        sent = len(self.mail())

        status, body = self.copy(trip, starts_at=LATER)

        self.assertEqual(status, 201)
        self.assertNotEqual(body["id"], trip)
        copied = self.show(body["id"], self.boss)
        for field in ("title", "places", "meeting_point", "contacts"):
            self.assertEqual(copied[field], original[field], field)
        self.assertEqual(copied["contacts"], [other[0]])  # not whoever did the copying
        self.assertEqual(copied["starts_at"], LATER)
        self.assertEqual((copied["places_taken"], copied["going"], copied["waiting"]),
                         (0, [], []))
        self.assertEqual(self.show(trip, self.boss), original)
        self.assertEqual(len(self.mail()), sent)
        entry = self.ok("GET", "/log", self.boss)["log"][-1]
        self.assertEqual((entry["action"], entry["trip_id"]), ("trip_created", body["id"]))

    def test_cancelled_and_past_trips_can_be_copied(self):
        cancelled, past = self.trip(), self.trip()
        self.ok("POST", f"/trips/{cancelled}/cancel", self.boss)
        self.clock("2027-05-02T00:00:00Z")
        for trip in (cancelled, past):
            status, body = self.copy(trip, starts_at=LATER)
            self.assertEqual(status, 201)
            self.assertFalse(self.show(body["id"], self.boss)["cancelled"])

    def test_refusals_create_nothing(self):
        trip = self.trip()
        ann = self.member("Ann")
        for data in ({}, {"starts_at": None}, {"starts_at": "soon"},
                     {"starts_at": "2027-04-01T12:00:00Z"},  # now
                     {"starts_at": "2027-03-01T08:00:00Z"}):
            with self.subTest(data=data):
                self.assertEqual(self.copy(trip, **data)[0], 400)
        self.assertEqual(self.copy(trip, ann[1], starts_at=LATER)[0], 403)
        self.assertEqual(self.copy(999, starts_at=LATER)[0], 404)
        self.assertEqual(len(self.trips()), 1)


if __name__ == "__main__":
    unittest.main()
