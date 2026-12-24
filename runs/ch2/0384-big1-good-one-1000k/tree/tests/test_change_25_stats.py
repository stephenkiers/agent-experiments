"""Change 25: a few numbers for the committee."""

from support import AFTER, ClubTest


class StatsTest(ClubTest):
    def test_members_only_see_nothing(self):
        ann = self.member("Ann Lee")
        self.refused(403, "GET", "/stats", who=ann)
        self.refused(401, "GET", "/stats", who=None)

    def test_a_fresh_club(self):
        self.assertEqual(self.ok("GET", "/stats"),
                         {"members": 1, "upcoming_trips": 0, "places": 0, "places_taken": 0, "waiting": 0})

    def test_the_numbers(self):
        ann, bob, cat, dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.ok("DELETE", f"/members/{dan}")
        first = self.trip(places=3)
        second = self.trip(places=2, starts_at="2027-06-01T08:00:00Z")
        gone = self.trip(places=9)
        past = self.trip(places=7, starts_at="2027-04-02T08:00:00Z")
        self.join(first, ann, guest="Gus")
        self.join(first, bob)
        self.join(first, cat)  # waiting
        self.join(second, cat)
        self.join(gone, ann)
        self.join(past, ann)
        self.ok("POST", f"/trips/{gone}/cancel")
        self.assertEqual(self.ok("GET", "/stats"),
                         {"members": 4, "upcoming_trips": 3, "places": 12, "places_taken": 5, "waiting": 1})
        self.set_time("2027-04-03T00:00:00Z")  # the past trip has started and drops out
        self.assertEqual(self.ok("GET", "/stats"),
                         {"members": 4, "upcoming_trips": 2, "places": 5, "places_taken": 4, "waiting": 1})
        self.set_time(AFTER)
        self.assertEqual(self.ok("GET", "/stats"),
                         {"members": 4, "upcoming_trips": 1, "places": 2, "places_taken": 1, "waiting": 0})
