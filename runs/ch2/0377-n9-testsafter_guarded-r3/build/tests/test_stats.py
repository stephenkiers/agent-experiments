import unittest

from helpers import LATE, START, ClubTest, Refused

LATER = "2027-05-20T08:00:00Z"


class Stats(ClubTest):
    def stats(self):
        return self.call("GET", "/stats", self.boss)

    def numbers(self, members, upcoming_trips, places, places_taken, waiting):
        return {"members": members, "upcoming_trips": upcoming_trips, "places": places,
                "places_taken": places_taken, "waiting": waiting}

    def test_empty_club_has_only_the_organiser(self):
        self.assertEqual(self.stats(), self.numbers(1, 0, 0, 0, 0))

    def test_adds_up_trips_counting_guests_as_places_and_pairs_as_one_booking(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole"))
        first = self.trip(places=2)
        second = self.trip(places=5, starts_at=LATER)
        self.signup(ann, first, guest_name="Gus")
        self.signup(bob, first, guest_name="Gil")  # a waiting pair
        self.signup(cat, first)
        self.signup(ann, second)
        self.assertEqual(self.stats(), self.numbers(4, 2, 7, 3, 2))

    def test_started_and_cancelled_trips_are_left_out(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        started = self.trip(starts_at=START)
        cancelled = self.trip(starts_at=LATER)
        self.trip(places=3, starts_at=LATER)
        for trip in (started, cancelled):
            self.signup(ann, trip)
            self.signup(bob, trip)
        self.call("POST", f"/trips/{cancelled}/cancel", self.boss)
        self.at(LATE)
        self.assertEqual(self.stats(), self.numbers(3, 2, 4, 1, 1))
        self.at(START)  # a trip starting this very moment has started
        self.assertEqual(self.stats(), self.numbers(3, 1, 3, 0, 0))

    def test_removed_members_are_not_counted(self):
        ann = self.member("Ann Ash")
        self.signup(ann, self.trip())
        self.call("DELETE", f"/members/{ann['id']}", self.boss)
        self.assertEqual(self.stats(), self.numbers(1, 1, 1, 0, 0))

    def test_organisers_only(self):
        ann = self.member("Ann Ash")
        with self.assertRaises(Refused) as caught:
            self.call("GET", "/stats", ann["session"])
        self.assertEqual(caught.exception.status, 403)
        self.refused("not_logged_in", "GET", "/stats")


if __name__ == "__main__":
    unittest.main()
