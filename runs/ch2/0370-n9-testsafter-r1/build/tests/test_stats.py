import unittest

from support import TRIP_STARTS, ServerTest

LATER = "2027-06-01T08:00:00Z"


class Stats(ServerTest):
    def stats(self):
        return self.ok("GET", "/stats", self.chief)

    def numbers(self, members, upcoming_trips, places, places_taken, waiting):
        return {"members": members, "upcoming_trips": upcoming_trips, "places": places,
                "places_taken": places_taken, "waiting": waiting}

    def test_a_new_club_has_only_its_organiser(self):
        self.assertEqual(self.stats(), self.numbers(1, 0, 0, 0, 0))

    def test_places_count_guests_and_waiting_counts_bookings(self):
        ann, bob, cat = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        first = self.trip(places=2)
        second = self.trip(places=5, starts_at=LATER)
        self.signup(first, ann, guest="Gus")
        self.signup(first, bob, guest="Gil")  # waits, with the guest
        self.signup(first, cat)
        self.signup(second, ann)
        self.assertEqual(self.stats(), self.numbers(4, 2, 7, 3, 2))

    def test_an_over_full_trip_is_counted_as_it_is(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.ok("PATCH", f"/trips/{trip}", self.chief, {"places": 1})
        self.assertEqual(self.stats(), self.numbers(3, 1, 1, 2, 0))

    def test_cancelled_and_started_trips_are_left_out(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        started, cancelled = self.trip(), self.trip()
        kept = self.trip(places=3, starts_at=LATER)
        for trip in (started, cancelled):
            self.signup(trip, ann)
            self.signup(trip, bob)
        self.signup(kept, ann)
        self.ok("POST", f"/trips/{cancelled}/cancel", self.chief)
        self.assertEqual(self.stats(), self.numbers(3, 2, 4, 2, 1))
        self.clock(TRIP_STARTS)  # a trip has started from its start time on
        self.assertEqual(self.stats(), self.numbers(3, 1, 3, 1, 0))

    def test_removed_and_erased_members_are_not_counted(self):
        ann, bob, cat = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.ok("DELETE", f"/members/{ann[0]}", self.chief)  # Bob moves up
        self.ok("POST", f"/members/{cat[0]}/erase", self.chief)
        self.assertEqual(self.stats(), self.numbers(2, 1, 1, 1, 0))

    def test_organisers_only(self):
        mary = self.member("Mary Jones")
        for session, expected in ((mary[1], 403), (None, 401)):
            status, reply = self.call("GET", "/stats", session)
            self.assertEqual(status, expected)
            self.assertIn("message", reply)


if __name__ == "__main__":
    unittest.main()
