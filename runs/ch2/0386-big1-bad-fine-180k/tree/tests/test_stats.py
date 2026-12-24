from support import ClubTest, AFTER


class StatsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def stats(self, who=1):
        return self.ok("GET", "/stats", who=who)

    def test_members_get_403_and_strangers_are_not_let_in(self):
        self.refused(403, "GET", "/stats", who=self.ann)
        self.refused(401, "GET", "/stats", who=None)

    def test_empty_club(self):
        self.assertEqual(self.stats(), {"members": 4, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})

    def test_counts_places_guests_and_waiting(self):
        walk = self.trip(places=3)
        self.trip(places=5, title="Other")
        self.join(walk, self.ann, guest="Gus")
        self.join(walk, self.bob)
        self.join(walk, self.cat)
        self.assertEqual(self.stats(), {"members": 4, "upcoming_trips": 2, "places": 8,
                                        "places_taken": 3, "waiting": 1})

    def test_removed_members_not_counted(self):
        self.ok("DELETE", f"/members/{self.cat}")
        self.assertEqual(self.stats()["members"], 3)

    def test_cancelled_and_started_trips_left_out(self):
        gone = self.trip(places=4, title="Gone")
        self.join(gone, self.ann)
        self.ok("POST", f"/trips/{gone}/cancel")
        self.trip(places=6, title="Past", starts_at="2027-04-02T08:00:00Z")
        self.trip(places=2, title="Future")
        self.assertEqual(self.stats()["upcoming_trips"], 2)
        self.at("2027-04-03T08:00:00Z")
        got = self.stats()
        self.assertEqual((got["upcoming_trips"], got["places"], got["places_taken"]), (1, 2, 0))
        self.at(AFTER)
        self.assertEqual(self.stats()["upcoming_trips"], 0)
