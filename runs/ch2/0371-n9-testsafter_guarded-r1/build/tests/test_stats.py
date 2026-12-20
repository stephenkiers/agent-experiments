import unittest

from helpers import ClubTest


class Stats(ClubTest):
    def stats(self):
        return self.call("GET", "/stats", self.boss)

    def test_a_club_with_no_trips(self):
        self.assertEqual(self.stats(), {"members": 1, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})

    def test_totals_count_guests_as_places_but_one_waiting_booking(self):
        a, b, c, d = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D"))
        first = self.trip(places=2)
        second = self.trip(places=3)
        self.signup(first, a, guest_name="Gus")
        self.signup(first, b, guest_name="Hal")     # waits
        self.signup(first, c)                       # waits
        self.signup(second, d)
        self.assertEqual(self.stats(), {"members": 5, "upcoming_trips": 2, "places": 5,
                                        "places_taken": 3, "waiting": 2})

    def test_an_offered_booking_is_still_waiting(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.signup(trip, a)
        self.signup(trip, b, guest_name="Gus")
        self.drop(trip, a)
        self.assertEqual(self.me(trip, b)["status"], "offered")
        stats = self.stats()
        self.assertEqual((stats["places_taken"], stats["waiting"]), (0, 1))

    def test_cancelled_and_started_trips_are_left_out(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        cancelled = self.trip()
        started = self.trip(starts_at="2027-04-02T08:00:00Z")
        for trip in (cancelled, started):
            self.signup(trip, a)
            self.signup(trip, b)
        self.call("POST", f"/trips/{cancelled}/cancel", self.boss)
        self.clock("2027-04-02T08:00:00Z")      # the moment it starts
        self.assertEqual(self.stats(), {"members": 3, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})

    def test_removed_and_erased_members_are_not_counted(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        self.call("DELETE", f"/members/{a[0]}", self.boss)
        self.call("POST", f"/members/{b[0]}/erase", self.boss)
        self.assertEqual(self.stats()["members"], 1)

    def test_organisers_only(self):
        a = self.member("Ann A")
        self.call("GET", "/stats", a[2], expect=403)
        self.call("GET", "/stats", expect=401)


if __name__ == "__main__":
    unittest.main()
