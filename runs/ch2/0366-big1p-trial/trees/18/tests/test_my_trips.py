"""The trips a member is booked on."""

import unittest

from support import AFTER, LATE, START, ClubTest


class MyTripsTest(ClubTest):
    def mine(self, member):
        return self.ok("GET", "/me/trips", who=member)["trips"]

    def test_only_own_bookings_soonest_first(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        later = self.trip(starts_at="2027-06-01T08:00:00Z", title="Later")
        sooner = self.ok("POST", "/trips", {"title": "Sooner", "starts_at": START, "places": 5,
                                            "meeting_point": "Station"})["id"]
        others = self.trip()
        self.join(later, ann)
        self.join(sooner, ann)
        self.join(others, bob)
        self.assertEqual(self.mine(ann), [
            {"id": sooner, "title": "Sooner", "starts_at": START, "meeting_point": "Station",
             "status": "going"},
            {"id": later, "title": "Later", "starts_at": "2027-06-01T08:00:00Z", "meeting_point": "",
             "status": "going"},
        ])

    def test_waiting_and_offered_have_a_position(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.trip(places=1)
        for member in (ann, bob, cat):
            self.join(trip, member)
        self.assertEqual([(t["status"], t["position"]) for t in self.mine(cat)], [("waiting", 2)])
        self.at(LATE)
        self.leave(trip, ann)
        self.assertEqual(self.mine(ann), [])
        for member, position in ((bob, 1), (cat, 2)):
            entry = self.mine(member)[0]
            self.assertEqual((entry["status"], entry["position"]), ("offered", position))
            self.assertEqual(self.standing(trip, member)["status"], "offered")
        self.ok("POST", f"/trips/{trip}/accept", who=cat)
        self.assertEqual(self.mine(cat)[0]["status"], "going")
        self.assertNotIn("position", self.mine(cat)[0])
        self.assertEqual((self.mine(bob)[0]["status"], self.mine(bob)[0]["position"]), ("waiting", 1))

    def test_cancelled_and_started_trips_are_left_out(self):
        ann = self.member("Ann Lee")
        cancelled = self.trip()
        started = self.trip()
        ahead = self.trip(starts_at="2027-06-01T08:00:00Z")
        for trip in (cancelled, started, ahead):
            self.join(trip, ann)
        self.ok("POST", f"/trips/{cancelled}/cancel")
        self.assertEqual([t["id"] for t in self.mine(ann)], [started, ahead])
        self.set_time(START)  # a trip has started from its start time on
        self.assertEqual([t["id"] for t in self.mine(ann)], [ahead])
        self.set_time(AFTER)
        self.assertEqual([t["id"] for t in self.mine(ann)], [ahead])

    def test_needs_a_member(self):
        self.refused(401, "GET", "/me/trips", who=None)


if __name__ == "__main__":
    unittest.main()
