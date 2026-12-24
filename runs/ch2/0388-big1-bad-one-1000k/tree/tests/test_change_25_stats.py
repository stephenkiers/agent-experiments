"""Change 25: a few numbers for the committee."""

from support import ClubTest


class StatsTest(ClubTest):
    def test_members_only_get_a_refusal(self):
        ann = self.member("Ann Lee")
        self.refused(403, "GET", "/stats", who=ann)
        self.refused(401, "GET", "/stats", who=None)

    def test_an_empty_club(self):
        self.assertEqual(self.ok("GET", "/stats"), {"members": 1, "upcoming_trips": 0, "places": 0,
                                                    "places_taken": 0, "waiting": 0})

    def test_the_numbers(self):
        ann, bob, cat, dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        one = self.trip(places=3)
        two = self.trip(places=2, starts_at="2027-06-01T08:00:00Z")
        self.join(one, ann, guest="Gus")        # two places
        self.join(one, bob)
        self.join(one, cat)                      # waiting
        self.join(two, ann)
        self.join(two, bob, guest="Bea")         # waits: a pair needs two places and only one is free
        self.join(two, dan)
        stats = self.ok("GET", "/stats")
        self.assertEqual(stats, {"members": 5, "upcoming_trips": 2, "places": 5, "places_taken": 4, "waiting": 3})

    def test_removed_members_cancelled_and_started_trips_are_not_counted(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        gone = self.trip(places=4, starts_at="2027-04-02T08:00:00Z")
        cancelled = self.trip(places=5)
        kept = self.trip(places=6)
        for walk in (gone, cancelled, kept):
            self.join(walk, ann)
            self.join(walk, bob)
        self.ok("POST", f"/trips/{cancelled}/cancel")
        self.ok("DELETE", f"/members/{bob}")
        self.set_time("2027-04-02T08:00:00Z")
        self.assertEqual(self.ok("GET", "/stats"), {"members": 2, "upcoming_trips": 1, "places": 6,
                                                    "places_taken": 1, "waiting": 0})
