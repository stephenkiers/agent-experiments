from support import ClubTest


class StatsTest(ClubTest):
    def stats(self, who=1):
        return self.ok("GET", "/stats", who=who)

    def test_members_get_403_and_anonymous_401(self):
        ann = self.member("Ann Lee")
        self.refused(403, "GET", "/stats", who=ann)
        self.refused(401, "GET", "/stats", who=None)

    def test_empty_club(self):
        self.assertEqual(self.stats(), {"members": 1, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})

    def test_counts(self):
        ann, bob, cat, dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        small = self.trip(places=2)
        big = self.trip(places=10, starts_at="2027-06-01T08:00:00Z")
        self.join(small, ann, guest="Gus")      # takes two
        self.join(small, bob)                   # waits
        self.join(big, cat)
        self.join(big, dan)
        self.ok("DELETE", f"/members/{dan}")    # removed member leaves, freeing a place
        self.assertEqual(self.stats(), {"members": 4, "upcoming_trips": 2, "places": 12,
                                        "places_taken": 3, "waiting": 1})

    def test_cancelled_and_started_trips_are_left_out(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        gone = self.trip(places=4)
        past = self.trip(places=5, starts_at="2027-04-10T08:00:00Z")
        kept = self.trip(places=6, starts_at="2027-06-01T08:00:00Z")
        for t in (gone, past, kept):
            self.join(t, ann)
        self.join(kept, bob)
        self.ok("POST", f"/trips/{gone}/cancel")
        self.at("2027-04-11T08:00:00Z")
        self.assertEqual(self.stats(), {"members": 3, "upcoming_trips": 1, "places": 6,
                                        "places_taken": 2, "waiting": 0})
