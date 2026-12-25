from support import ClubTest


class Stats(ClubTest):
    def test_stats(self):
        self.assertEqual(self.ok("GET", "/stats"), {"members": 1, "upcoming_trips": 0, "places": 0,
                                                    "places_taken": 0, "waiting": 0, "no_shows": 0})
        ann, bob, cy, dee = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dee Eve")
        a = self.trip(places=3)
        b = self.trip(places=5, starts_at="2027-06-01T08:00:00Z")
        gone = self.trip(places=9, starts_at="2027-04-02T08:00:00Z")
        cancelled = self.trip(places=7)
        self.ok("POST", f"/trips/{cancelled}/cancel", {})
        self.join(a, ann, guest="Gus")
        self.join(a, bob)
        self.join(a, cy)
        self.join(b, dee)
        self.join(gone, ann)
        self.assertEqual(self.ok("GET", "/stats"), {"members": 5, "upcoming_trips": 3, "places": 3 + 5 + 9,
                                                    "places_taken": 3 + 1 + 1, "waiting": 1, "no_shows": 0})
        self.at("2027-04-03T00:00:00Z")
        self.assertEqual(self.ok("GET", "/stats")["upcoming_trips"], 2)
        self.assertEqual(self.ok("GET", "/stats")["places_taken"], 4)
        self.assertEqual(self.ok("GET", "/stats")["places"], 8)

    def test_members_only_403(self):
        ann = self.member("Ann Lee")
        self.refused(403, "GET", "/stats", who=ann)
