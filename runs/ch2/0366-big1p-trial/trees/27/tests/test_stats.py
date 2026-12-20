"""The numbers for the committee."""

import unittest

from support import START, ClubTest


class StatsTest(ClubTest):
    def stats(self):
        return self.ok("GET", "/stats")

    def test_an_empty_club(self):
        self.assertEqual(self.stats(), {"members": 1, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})

    def test_adds_up_upcoming_trips_with_guests(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        first = self.trip(places=2)
        second = self.trip(places=5, starts_at="2027-06-01T08:00:00Z")
        self.join(first, ann, guest="Gus")
        self.join(first, bob, guest="Hal")  # one waiting booking, though two people
        self.join(first, cat)
        self.join(second, ann)
        self.assertEqual(self.stats(), {"members": 4, "upcoming_trips": 2, "places": 7,
                                        "places_taken": 3, "waiting": 2})

    def test_cancelled_and_started_trips_and_removed_members_are_left_out(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        cancelled = self.trip(places=1)
        started = self.trip(places=1)
        ahead = self.trip(places=3, starts_at="2027-06-01T08:00:00Z")
        for trip in (cancelled, started):
            self.join(trip, ann)
            self.join(trip, bob)
        self.join(ahead, bob)
        self.ok("POST", f"/trips/{cancelled}/cancel")
        self.set_time(START)  # a trip has started from its start time on
        self.ok("DELETE", f"/members/{bob}")
        self.assertEqual(self.stats(), {"members": 2, "upcoming_trips": 1, "places": 3,
                                        "places_taken": 0, "waiting": 0})

    def test_organisers_only(self):
        ann = self.member("Ann Lee")
        self.refused(403, "GET", "/stats", who=ann)
        self.refused(401, "GET", "/stats", who=None)


if __name__ == "__main__":
    unittest.main()
