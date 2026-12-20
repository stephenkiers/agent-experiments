import unittest

from support import ClubTest


class StatsTest(ClubTest):
    def stats(self):
        return self.ok("GET", "/stats", self.boss)

    def test_a_new_club(self):
        self.assertEqual(self.stats(), {"members": 1, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})

    def test_totals_count_guests_as_places_and_pairs_as_one_booking(self):
        first = self.trip(places=2)
        second = self.trip(places=5, starts_at="2027-06-01T08:00:00Z")
        ann, bob, cat = self.member("Ann"), self.member("Bob"), self.member("Cat")
        self.signup(first, ann, guest="Gus")
        self.signup(first, bob, guest="Hal")
        self.signup(first, cat)
        self.signup(second, ann)
        self.assertEqual(self.stats(), {"members": 4, "upcoming_trips": 2, "places": 7,
                                        "places_taken": 3, "waiting": 2})

    def test_started_and_cancelled_trips_are_left_out(self):
        started = self.trip(starts_at="2027-05-01T08:00:00Z")
        cancelled = self.trip(places=3, starts_at="2027-06-01T08:00:00Z")
        self.trip(places=4, starts_at="2027-06-01T08:00:00Z")
        ann, bob = self.member("Ann"), self.member("Bob")
        for trip in (started, cancelled):
            self.signup(trip, ann)
            self.signup(trip, bob)
        self.ok("POST", f"/trips/{cancelled}/cancel", self.boss)
        self.clock("2027-05-01T08:00:00Z")
        self.assertEqual(self.stats(), {"members": 3, "upcoming_trips": 1, "places": 4,
                                        "places_taken": 0, "waiting": 0})

    def test_removed_members_are_not_counted(self):
        trip = self.trip()
        ann, bob = self.member("Ann"), self.member("Bob")
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.ok("DELETE", f"/members/{ann[0]}", self.boss)
        self.assertEqual(self.stats(), {"members": 2, "upcoming_trips": 1, "places": 1,
                                        "places_taken": 1, "waiting": 0})

    def test_organisers_only(self):
        ann = self.member("Ann")
        self.assertEqual(self.call("GET", "/stats", ann[1]),
                         (403, {"error": "organisers_only"}))
        self.assertEqual(self.call("GET", "/stats")[0], 401)


if __name__ == "__main__":
    unittest.main()
