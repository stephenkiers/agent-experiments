import unittest

from helpers import ClubTest

LATER = "2027-06-01T08:00:00Z"


class CopyTrip(ClubTest):
    def copy(self, trip, session=None, expect=201, starts_at=LATER):
        return self.call("POST", f"/trips/{trip}/copy", session or self.boss,
                         {"starts_at": starts_at}, expect=expect)

    def shown(self, trip):
        return self.call("GET", f"/trips/{trip}", self.boss)

    def test_copies_details_but_no_bookings_and_sends_nothing(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        other = self.call("POST", "/members", self.boss,
                          {"email": "o@example.org", "name": "Ola O", "phone": "",
                           "organiser": True})["id"]
        trip = self.trip(places=1)
        self.call("PATCH", f"/trips/{trip}", self.boss,
                  {"meeting_point": "Church", "description": "Boots", "contacts": [other]})
        self.signup(trip, a)
        self.signup(trip, b)
        original, mails = self.shown(trip), len(self.outbox())

        new = self.copy(trip)["id"]

        copied = self.shown(new)
        self.assertNotEqual(new, trip)
        for field in ("title", "places", "description", "meeting_point", "contacts"):
            self.assertEqual(copied[field], original[field], field)
        self.assertEqual(copied["starts_at"], LATER)
        self.assertEqual((copied["places_taken"], copied["going"], copied["waiting"]),
                         (0, [], []))
        self.assertEqual(self.shown(trip), original)
        self.assertEqual(len(self.outbox()), mails)
        entry = self.call("GET", "/log", self.boss)["log"][-1]
        self.assertEqual((entry["action"], entry["trip_id"]), ("trip_create", new))

    def test_cancelled_and_past_trips_can_be_copied(self):
        trip = self.trip()
        self.call("POST", f"/trips/{trip}/cancel", self.boss, {"reason": "Snow"})
        self.clock("2027-05-02T00:00:00Z")
        copied = self.shown(self.copy(trip)["id"])
        self.assertEqual((copied["cancelled"], copied["cancel_reason"]), (False, ""))

    def test_refusals_create_nothing(self):
        a = self.member("Ann A")
        trip = self.trip()
        for body in ({}, {"starts_at": None}, {"starts_at": 5}, {"starts_at": "soon"},
                     {"starts_at": "2027-04-01T12:00:00Z"}):
            reply = self.call("POST", f"/trips/{trip}/copy", self.boss, body, expect=400)
            self.assertTrue(reply["message"])
        self.copy(999, expect=404)
        self.copy(trip, a[2], expect=403)
        self.call("POST", f"/trips/{trip}/copy", body={"starts_at": LATER}, expect=401)
        self.assertEqual(len(self.call("GET", "/trips", self.boss)["trips"]), 1)


if __name__ == "__main__":
    unittest.main()
