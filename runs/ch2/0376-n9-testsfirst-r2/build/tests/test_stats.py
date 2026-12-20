import unittest

from support import LATE, TRIP_AT, ServerCase

LATER = "2027-06-12T09:00:00Z"
ZEROS = {"members": 1, "upcoming_trips": 0, "places": 0, "places_taken": 0, "waiting": 0}


class Stats(ServerCase):
    def stats(self):
        return self.ok("GET", "/stats", session=self.boss)

    def test_new_club_has_only_its_first_organiser(self):
        self.assertEqual(self.stats(), ZEROS)

    def test_organisers_only(self):
        ann = self.member("Ann")
        status, reply = self.call("GET", "/stats", session=ann.session)
        self.assertEqual((status, reply["error"]), (403, "not_allowed"))
        status, reply = self.call("GET", "/stats")
        self.assertEqual((status, reply["error"]), (401, "not_logged_in"))

    def test_removed_and_erased_members_are_not_counted(self):
        ann, bob, _ = self.member("Ann"), self.member("Bob"), self.member("Cat", organiser=True)
        self.assertEqual(self.stats()["members"], 4)
        self.ok("DELETE", f"/members/{ann.id}", session=self.boss)
        self.ok("POST", f"/members/{bob.id}/erase", session=self.boss)
        self.assertEqual(self.stats()["members"], 2)

    def test_adds_up_trips_counting_guests_in_places_and_bookings_in_waiting(self):
        ann, bob, cat = self.member("Ann"), self.member("Bob"), self.member("Cat")
        first = self.trip(places=2)
        second = self.trip(places=5, starts_at=LATER)
        self.signup(first, ann, guest_name="Gil")
        self.signup(first, bob, guest_name="Hal")     # a pair waiting is one booking
        self.signup(first, cat)
        self.signup(second, ann)
        self.assertEqual(self.stats(), {"members": 4, "upcoming_trips": 2, "places": 7,
                                        "places_taken": 3, "waiting": 2})

    def test_cancelled_trips_are_left_out_until_reopened(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        t = self.trip()
        self.signup(t, ann)
        self.signup(t, bob)
        self.ok("POST", f"/trips/{t}/cancel", session=self.boss)
        self.assertEqual(self.stats(), {**ZEROS, "members": 3})
        self.ok("POST", f"/trips/{t}/reopen", session=self.boss)
        self.assertEqual(self.stats(), {"members": 3, "upcoming_trips": 1, "places": 1,
                                        "places_taken": 1, "waiting": 1})

    def test_a_trip_stops_counting_the_moment_it_starts(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        t = self.trip()
        self.signup(t, ann)
        self.signup(t, bob)
        self.clock(TRIP_AT)
        self.boss = self.login("boss@example.com")
        self.assertEqual(self.stats(), {**ZEROS, "members": 3})

    def test_over_full_trip_and_offered_place(self):
        ann, bob, cat = self.member("Ann"), self.member("Bob"), self.member("Cat")
        t = self.trip(places=2)
        self.signup(t, ann)
        self.signup(t, bob)
        self.ok("PATCH", f"/trips/{t}", {"places": 1}, self.boss)
        self.assertEqual((self.stats()["places"], self.stats()["places_taken"]), (1, 2))
        self.ok("PATCH", f"/trips/{t}", {"places": 2}, self.boss)
        self.signup(t, cat)
        self.clock(LATE)
        self.dropout(t, ann)      # offered to Cat, who is still waiting until accepting
        self.assertEqual((self.stats()["places_taken"], self.stats()["waiting"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
