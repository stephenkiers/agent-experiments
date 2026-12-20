import unittest

from support import CHIEF, ServerTest

NEXT = "2027-06-14T08:00:00Z"


class CopyTrip(ServerTest):
    def copy(self, trip, body=None, session=None):
        return self.call("POST", f"/trips/{trip}/copy", session or self.chief,
                         {"starts_at": NEXT} if body is None else body)

    def count(self):
        return len(self.ok("GET", "/trips?past=true", self.chief)["trips"])

    def test_details_are_copied_but_bookings_are_not(self):
        leader = self.member("Lee Smith", organiser=True)
        walker, waiter = self.member("Mary Jones"), self.member("Sam Taylor")
        trip = self.trip(places=1)
        self.ok("PATCH", f"/trips/{trip}", self.chief, {
            "meeting_point": "Station", "description": "Bring lunch.",
            "contacts": [leader[0]]})
        self.signup(trip, walker)
        self.signup(trip, waiter)
        before = self.view(trip, ("", self.chief))
        mails = len(self.mail())

        status, reply = self.copy(trip)
        self.assertEqual(status, 201, reply)
        self.assertNotEqual(reply["id"], trip)
        new = self.view(reply["id"], ("", self.chief))
        for name in ("title", "description", "places", "meeting_point", "contacts"):
            self.assertEqual(new[name], before[name], name)
        self.assertEqual([c["member_id"] for c in new["contacts"]], [leader[0]])
        self.assertEqual(new["starts_at"], NEXT)
        self.assertEqual((new["places_taken"], new["going"], new["waiting"]), (0, [], []))
        self.assertEqual(self.view(trip, ("", self.chief)), before)
        self.assertEqual(len(self.mail()), mails)
        entry = self.ok("GET", "/log", self.chief)["log"][-1]
        self.assertEqual((entry["action"], entry["by"], entry["trip_id"]),
                         ("trip_create", CHIEF, reply["id"]))
        # The new trip takes sign-ups like any other.
        self.assertEqual(self.signup(reply["id"], waiter)["status"], "going")

    def test_cancelled_and_past_trips_can_be_copied(self):
        cancelled = self.trip()
        self.ok("POST", f"/trips/{cancelled}/cancel", self.chief, {"reason": "Snow"})
        past = self.trip(starts_at="2027-05-02T08:00:00Z")
        self.clock("2027-05-03T08:00:00Z")
        for trip in (cancelled, past):
            status, reply = self.copy(trip)
            self.assertEqual(status, 201, reply)
            new = self.view(reply["id"], ("", self.chief))
            self.assertEqual((new["cancelled"], new["cancel_reason"]), (False, ""))

    def test_bad_start_times_are_refused_and_create_nothing(self):
        trip = self.trip()
        for body in ({}, {"starts_at": None}, {"starts_at": ""}, {"starts_at": "soon"},
                     {"starts_at": 5}, {"starts_at": "2027-05-01T12:00:00Z"},  # now
                     {"starts_at": "2027-04-01T08:00:00Z"}):
            status, reply = self.copy(trip, body)
            self.assertEqual(status, 400, body)
            self.assertIn("start time", reply["message"])
        self.assertEqual(self.count(), 1)

    def test_missing_trip_and_members_are_refused(self):
        trip = self.trip()
        status, reply = self.copy(999)
        self.assertEqual(status, 404)
        self.assertTrue(reply["message"])
        self.assertEqual(self.copy(trip, session=self.member("Mary Jones")[1])[0], 403)
        self.assertEqual(self.count(), 1)


if __name__ == "__main__":
    unittest.main()
