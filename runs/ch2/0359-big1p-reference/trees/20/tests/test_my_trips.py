"""`GET /me/trips`: the trips a member is booked on."""

import unittest

from support import LATE, START, ClubTest


class MyTripsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def mine(self, member):
        return self.ok("GET", "/me/trips", who=member)["trips"]

    def test_an_entry_for_going_and_for_waiting(self):
        walk = self.trip(places=1)
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Station"})
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.join(walk, self.cat)
        entry = {"id": walk, "title": "Peak walk", "starts_at": START, "meeting_point": "Station"}
        self.assertEqual(self.mine(self.ann), [{**entry, "status": "going"}])
        self.assertEqual(self.mine(self.bob), [{**entry, "status": "waiting", "position": 1}])
        self.assertEqual(self.mine(self.cat), [{**entry, "status": "waiting", "position": 2}])

    def test_an_offered_place_has_its_position_until_accepted(self):
        walk = self.trip(places=1)
        for member in (self.ann, self.bob, self.cat):
            self.join(walk, member)
        self.at(LATE)
        self.leave(walk, self.ann)
        entry = self.mine(self.cat)[0]
        self.assertEqual((entry["status"], entry["position"]), ("offered", 2))
        self.ok("POST", f"/trips/{walk}/accept", {}, who=self.cat)
        self.assertEqual(self.mine(self.cat)[0]["status"], "going")
        self.assertNotIn("position", self.mine(self.cat)[0])
        self.assertEqual(self.mine(self.bob)[0]["status"], "waiting")

    def test_only_booked_trips_still_to_come_soonest_first(self):
        later = self.trip(starts_at="2027-06-01T08:00:00Z")
        soon = self.trip(starts_at=START)
        cancelled = self.trip()
        dropped = self.trip()
        self.trip()  # never booked
        for trip in (later, soon, cancelled, dropped):
            self.join(trip, self.ann)
        self.ok("POST", f"/trips/{cancelled}/cancel", {})
        self.leave(dropped, self.ann)
        self.assertEqual([t["id"] for t in self.mine(self.ann)], [soon, later])
        self.assertEqual(self.mine(self.bob), [])
        self.set_time(START)
        self.assertEqual([t["id"] for t in self.mine(self.ann)], [later])

    def test_nobody_is_refused(self):
        self.refused(401, "GET", "/me/trips", who=None)


if __name__ == "__main__":
    unittest.main()
