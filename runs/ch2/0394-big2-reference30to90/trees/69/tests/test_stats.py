"""`GET /stats`: a few numbers for the committee."""

import unittest

from support import START, ClubTest


class StatsTest(ClubTest):
    def stats(self):
        return self.ok("GET", "/stats")

    def test_a_new_club(self):
        self.assertEqual(self.stats(), {"members": 1, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0, "no_shows": 0})

    def test_counts_places_guests_and_waiting_bookings(self):
        ann, bob, cat, dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        walk = self.trip(places=3)
        climb = self.trip(places=5)
        self.join(walk, ann, guest="Gus")
        self.join(walk, bob)
        self.join(walk, cat, guest="Hal")  # waiting: one booking, two seats
        self.join(walk, dan)
        self.join(climb, ann)
        self.assertEqual(self.stats(), {"members": 5, "upcoming_trips": 2, "places": 8,
                                        "places_taken": 4, "waiting": 2, "no_shows": 0})

    def test_leaves_out_cancelled_and_started_trips(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        started = self.trip(places=1, starts_at=START)
        cancelled = self.trip(places=1, starts_at="2027-06-01T08:00:00Z")
        self.trip(places=7, starts_at="2027-06-01T08:00:00Z")
        for trip in (started, cancelled):
            self.join(trip, ann)
            self.join(trip, bob)
        self.ok("POST", f"/trips/{cancelled}/cancel", {})
        self.set_time(START)
        self.assertEqual(self.stats(), {"members": 3, "upcoming_trips": 1, "places": 7,
                                        "places_taken": 0, "waiting": 0, "no_shows": 0})

    def test_removed_members_are_not_counted(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob)
        self.ok("DELETE", f"/members/{ann}")
        self.assertEqual(self.stats(), {"members": 2, "upcoming_trips": 1, "places": 1,
                                        "places_taken": 1, "waiting": 0, "no_shows": 0})

    def test_organisers_only(self):
        ann = self.member("Ann Lee")
        self.refused(403, "GET", "/stats", who=ann)
        self.refused(401, "GET", "/stats", who=None)


if __name__ == "__main__":
    unittest.main()
