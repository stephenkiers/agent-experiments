"""The committee's numbers."""

import unittest

from support import START, ClubTest


class StatsTest(ClubTest):
    def stats(self):
        return self.ok("GET", "/stats")

    def test_empty_club(self):
        self.assertEqual(self.stats(), {"members": 1, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})

    def test_counts_places_guests_and_waiting_bookings(self):
        ann, bob, cat, dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Orr")
        small = self.trip(places=2)
        big = self.trip(places=5, starts_at="2027-06-01T08:00:00Z")
        self.join(small, ann, guest="Gus")
        self.join(small, bob, guest="Hal")  # waits: one booking, two places
        self.join(small, cat)
        self.join(big, dan)
        self.assertEqual(self.stats(), {"members": 5, "upcoming_trips": 2, "places": 7,
                                        "places_taken": 3, "waiting": 2})

    def test_leaves_out_cancelled_and_started_trips_and_removed_members(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        started = self.trip(places=1)
        cancelled = self.trip(places=1, starts_at="2027-06-01T08:00:00Z")
        self.trip(places=4, starts_at="2027-06-01T08:00:00Z")
        for trip in (started, cancelled):
            self.join(trip, ann)
            self.join(trip, bob)
        self.ok("POST", f"/trips/{cancelled}/cancel")
        self.ok("DELETE", f"/members/{bob}")
        self.at(START)  # a trip has started at its start time
        self.assertEqual(self.stats(), {"members": 2, "upcoming_trips": 1, "places": 4,
                                        "places_taken": 0, "waiting": 0})

    def test_organisers_only(self):
        (ann,) = self.members("Ann Lee")
        self.refused(403, "GET", "/stats", who=ann)
        self.refused(401, "GET", "/stats", who=None)


if __name__ == "__main__":
    unittest.main()
