import unittest

from helpers import EARLY, START, ClubTest
from club.api import dispatch

NEXT = "2027-05-17T08:00:00Z"


class CopyTrip(ClubTest):
    def copy(self, trip, starts_at=NEXT):
        return self.call("POST", f"/trips/{trip}/copy", self.boss, {"starts_at": starts_at})["id"]

    def show(self, trip):
        return self.call("GET", f"/trips/{trip}", self.boss)

    def test_copies_details_but_not_bookings_or_cancellation(self):
        other = self.member("Olive Oak", organiser=True)
        ann = self.member("Ann Ash")
        bob = self.member("Bob Birch")
        trip = self.trip(places=1)
        self.call("PATCH", f"/trips/{trip}", self.boss,
                  {"meeting_point": "Station", "contacts": [other["id"]]})
        self.signup(ann, trip)
        self.signup(bob, trip)
        self.call("POST", f"/trips/{trip}/cancel", self.boss)
        before = self.show(trip)
        sent = len(self.mail())

        status, reply = dispatch(self.app, "POST", f"/trips/{trip}/copy", self.boss,
                                 {"starts_at": NEXT})
        self.app.mailer.deliver_due()

        self.assertEqual(status, 201)
        new = self.show(reply["id"])
        self.assertNotEqual(new["id"], trip)
        for field in ("title", "places", "meeting_point", "contacts"):
            self.assertEqual(new[field], before[field], field)
        self.assertEqual(new["starts_at"], NEXT)
        self.assertEqual((new["going"], new["waiting"], new["places_taken"]), ([], [], 0))
        self.assertFalse(new["cancelled"])
        self.assertEqual(self.show(trip), before)
        self.assertEqual(len(self.mail()), sent)
        entry = self.call("GET", "/log", self.boss)["log"][-1]
        self.assertEqual((entry["action"], entry["trip_id"]), ("trip_created", new["id"]))

    def test_past_trip_drops_contacts_who_are_no_longer_organisers(self):
        other = self.member("Olive Oak", organiser=True)
        gone = self.member("Gus Gale", organiser=True)
        boss_id = self.show(self.trip())["contacts"][0]
        trip = self.trip()
        self.call("PATCH", f"/trips/{trip}", self.boss,
                  {"contacts": [boss_id, other["id"], gone["id"]]})
        self.at("2027-05-11T08:00:00Z")
        self.call("PATCH", f"/members/{other['id']}", self.boss, {"organiser": False})
        self.call("DELETE", f"/members/{gone['id']}", self.boss)
        self.assertEqual(self.show(self.copy(trip))["contacts"], [boss_id])

    def test_refusals_create_nothing(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        path = f"/trips/{trip}/copy"
        for body in ({}, {"starts_at": None}, {"starts_at": "soon"},
                     {"starts_at": EARLY}, {"starts_at": "2020-01-01T08:00:00Z"}):
            with self.subTest(body=body):
                self.refused("invalid_request", "POST", path, self.boss, body)
        self.refused("not_found", "POST", "/trips/999/copy", self.boss, {"starts_at": NEXT})
        self.refused("not_allowed", "POST", path, ann["session"], {"starts_at": NEXT})
        listed = self.call("GET", "/trips?past=true", self.boss)["trips"]
        self.assertEqual([(t["id"], t["starts_at"]) for t in listed], [(trip, START)])


if __name__ == "__main__":
    unittest.main()
