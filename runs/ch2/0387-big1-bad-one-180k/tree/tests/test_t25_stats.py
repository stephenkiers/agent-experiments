"""Ticket 25: a few numbers for the committee."""

import unittest

from support import AFTER, START, ClubTest


class StatsTest(ClubTest):
    def test_empty_club(self):
        self.assertEqual(self.ok("GET", "/stats"),
                         {"members": 1, "upcoming_trips": 0, "places": 0, "places_taken": 0, "waiting": 0})

    def test_members_only_organisers(self):
        ann = self.member("Ann Lee")
        self.assertEqual(self.call("GET", "/stats", who=ann)[0], 403)
        self.assertEqual(self.call("GET", "/stats", who=None)[0], 401)

    def test_counts_only_upcoming_open_trips_with_guests_and_waiting(self):
        ann, bob, cat, dan, eve = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe", "Eve Ash")
        small = self.trip(places=3)
        self.join(small, ann, guest="Gus")      # two places
        self.join(small, bob)                   # one place
        self.join(small, cat)                   # waiting
        self.join(small, dan)                   # waiting
        big = self.trip(places=10)
        self.join(big, eve)
        cancelled = self.trip(places=8)
        self.join(cancelled, ann)
        self.ok("POST", f"/trips/{cancelled}/cancel")
        self.assertEqual(self.ok("GET", "/stats"),
                         {"members": 6, "upcoming_trips": 2, "places": 13, "places_taken": 4, "waiting": 2})

    def test_removed_members_not_counted_and_started_trips_drop_out(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=4)
        self.join(walk, ann)
        self.join(walk, bob)
        self.ok("DELETE", f"/members/{bob}")
        stats = self.ok("GET", "/stats")
        self.assertEqual((stats["members"], stats["places_taken"]), (2, 1))
        self.set_time(AFTER)
        self.assertEqual(self.ok("GET", "/stats"),
                         {"members": 2, "upcoming_trips": 0, "places": 0, "places_taken": 0, "waiting": 0})


if __name__ == "__main__":
    unittest.main()
