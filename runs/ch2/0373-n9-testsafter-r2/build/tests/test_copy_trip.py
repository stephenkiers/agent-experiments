import unittest

from support import ServerTest

LATER = "2027-06-10T08:00:00Z"


class CopyTrip(ServerTest):
    def copy(self, trip, starts_at=LATER):
        status, reply = self.call("POST", f"/trips/{trip}/copy", {"starts_at": starts_at}, self.boss)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def count(self):
        return len(self.ok("GET", "/trips?past=true", session=self.boss)["trips"])

    def test_copies_details_and_contacts_but_no_bookings(self):
        other, _ = self.member("Olu Ade", login=False)
        self.ok("PATCH", f"/members/{other}", {"organiser": True}, self.boss)
        trip = self.trip(places=1)
        self.ok("PATCH", f"/trips/{trip}",
                {"meeting_point": "Station", "contacts": [other]}, self.boss)
        _, mary = self.member("Mary Obi")
        _, sam = self.member("Sam Lee")
        self.signup(trip, mary)
        self.signup(trip, sam)
        sent = len(self.mail())

        new = self.copy(trip)

        self.assertNotEqual(new, trip)
        shown = self.show(new, self.boss)
        for key, value in {"title": "Hill walk", "places": 1, "meeting_point": "Station",
                           "contacts": [other], "starts_at": LATER, "places_taken": 0,
                           "cancelled": False, "going": [], "waiting": []}.items():
            self.assertEqual(shown[key], value, key)
        self.assertEqual(len(self.mail()), sent)
        self.assertEqual(self.show(trip, self.boss)["places_taken"], 1)
        self.assertEqual(self.signup(new, sam), {"status": "going"})

    def test_cancelled_and_past_trips_can_be_copied(self):
        trip = self.trip()
        self.ok("POST", f"/trips/{trip}/cancel", {"reason": "Snow"}, self.boss)
        self.clock("2027-05-20T08:00:00Z")
        shown = self.show(self.copy(trip), self.boss)
        self.assertFalse(shown["cancelled"])
        self.assertIsNone(shown["cancel_reason"])

    def test_bad_start_times_are_refused(self):
        trip = self.trip()
        for body in ({}, {"starts_at": None}, {"starts_at": 5}, {"starts_at": "soon"},
                     {"starts_at": "2027-05-01T08:00:00Z"}, {"starts_at": "2027-04-01T08:00:00Z"}):
            with self.subTest(body=body):
                status, reply = self.call("POST", f"/trips/{trip}/copy", body, self.boss)
                self.assertEqual(status, 400, reply)
                self.assertTrue(reply["message"])
        self.assertEqual(self.count(), 1)

    def test_missing_trip(self):
        status, reply = self.call("POST", "/trips/999/copy", {"starts_at": LATER}, self.boss)
        self.assertEqual(status, 404, reply)

    def test_organisers_only(self):
        trip = self.trip()
        _, mary = self.member("Mary Obi")
        self.refused("not_allowed", "POST", f"/trips/{trip}/copy", {"starts_at": LATER}, mary)
        self.refused("not_logged_in", "POST", f"/trips/{trip}/copy", {"starts_at": LATER})
        self.assertEqual(self.count(), 1)


if __name__ == "__main__":
    unittest.main()
