"""The committee's numbers."""

import unittest

from support import ClubTest


class StatsTest(ClubTest):
    def test_numbers(self):
        self.assertEqual(self.ok("GET", "/stats"),
                         {"members": 1, "upcoming_trips": 0, "places": 0, "places_taken": 0, "waiting": 0, "no_shows": 0})
        ann, bob, cat, dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        a = self.trip(places=3)
        b = self.trip(places=5)
        gone = self.trip(places=7)
        self.join(a, ann, guest="Guest")
        self.join(a, bob)
        self.join(a, cat)            # waiting
        self.join(a, dan)            # waiting
        self.join(b, bob)
        self.join(gone, ann)
        self.ok("POST", f"/trips/{gone}/cancel")
        self.ok("DELETE", f"/members/{dan}")
        got = self.ok("GET", "/stats")
        self.assertEqual(got, {"members": 4, "upcoming_trips": 2, "places": 8, "places_taken": 4, "waiting": 1, "no_shows": 0})

    def test_started_trips_not_counted(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        self.set_time("2027-05-01T09:00:00Z")
        got = self.ok("GET", "/stats")
        self.assertEqual((got["upcoming_trips"], got["places"], got["places_taken"]), (0, 0, 0))

    def test_members_refused(self):
        ann = self.member("Ann Lee")
        self.refused(403, "GET", "/stats", who=ann)


if __name__ == "__main__":
    unittest.main()
