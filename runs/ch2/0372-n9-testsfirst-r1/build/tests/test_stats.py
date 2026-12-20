import unittest

from tests.support import ClubTest, TRIP

LATER = "2027-06-05T08:00:00Z"


class Stats(ClubTest):
    def stats(self):
        return self.ok("GET", "/stats", session=self.org)

    def expect(self, members, upcoming_trips, places, places_taken, waiting):
        self.assertEqual(self.stats(), {
            "members": members, "upcoming_trips": upcoming_trips, "places": places,
            "places_taken": places_taken, "waiting": waiting})

    def test_a_new_club_has_only_its_organiser(self):
        self.expect(1, 0, 0, 0, 0)

    def test_organisers_only(self):
        ann = self.member("Ann")
        self.refused(403, "GET", "/stats", session=ann.session)
        self.refused(401, "GET", "/stats")

    def test_adds_up_upcoming_trips_with_guests_and_waiting_bookings(self):
        a, b, c, d = [self.member(n) for n in ("Ann", "Bob", "Cat", "Dan")]
        first = self.trip(places=2)
        second = self.trip(places=5, starts_at=LATER)
        self.signup(first, a, guest="Gil")          # takes both places
        self.signup(first, b, guest="Hal")          # one waiting booking, two people
        self.signup(first, c)                       # another
        self.signup(second, d, guest="Ivy")
        self.expect(5, 2, 7, 4, 2)

    def test_removed_and_erased_members_are_not_counted(self):
        a, b = self.member("Ann"), self.member("Bob")
        self.ok("DELETE", f"/members/{a.id}", session=self.org)
        self.ok("POST", f"/members/{b.id}/erase", {}, self.org)
        self.expect(1, 0, 0, 0, 0)

    def test_cancelled_trips_are_left_out_until_reopened(self):
        a, b = self.member("Ann"), self.member("Bob")
        trip = self.trip(places=1)
        self.signup(trip, a)
        self.signup(trip, b)
        self.ok("POST", f"/trips/{trip}/cancel", {}, self.org)
        self.expect(3, 0, 0, 0, 0)
        self.ok("POST", f"/trips/{trip}/reopen", {}, self.org)
        self.expect(3, 1, 1, 1, 1)

    def test_a_trip_is_left_out_from_the_moment_it_starts(self):
        a, b = self.member("Ann"), self.member("Bob")
        trip = self.trip(places=1)
        self.signup(trip, a)
        self.signup(trip, b)
        self.trip(places=3, starts_at=LATER)
        self.at(TRIP)
        self.org = self.login("olive@club.example")
        self.expect(3, 1, 3, 0, 0)

    def test_an_over_full_trip_is_counted_as_it_is(self):
        a, b = self.member("Ann"), self.member("Bob")
        trip = self.trip(places=2)
        self.signup(trip, a)
        self.signup(trip, b)
        self.ok("PATCH", f"/trips/{trip}", {"places": 1}, self.org)
        self.expect(3, 1, 1, 2, 0)


if __name__ == "__main__":
    unittest.main()
