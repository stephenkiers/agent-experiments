"""Change 8: numbers for the committee."""
from tests.support import ClubTest

SOON = "2027-05-01T08:00:00Z"
LATER = "2027-06-01T08:00:00Z"


class Stats(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary Oakes")
        self.ann = self.member("Ann Price")
        self.bob = self.member("Bob Reed")

    def stats(self):
        return self.call("GET", "/stats", who=self.boss)

    def numbers(self, upcoming_trips=0, places=0, places_taken=0, waiting=0, members=4):
        return {"members": members, "upcoming_trips": upcoming_trips, "places": places,
                "places_taken": places_taken, "waiting": waiting}

    def test_no_trips(self):
        self.assertEqual(self.stats(), self.numbers())  # the organiser is a member too

    def test_removed_members_are_not_counted(self):
        self.call("DELETE", f"/members/{self.bob['member_id']}", who=self.boss)
        self.assertEqual(self.stats(), self.numbers(members=3))

    def test_adds_up_over_trips_with_guests_and_waiting(self):
        first = self.trip(places=2)
        second = self.trip(places=5, starts_at=LATER)
        self.signup(first, self.mary, guest_name="Gus")
        self.signup(first, self.ann, guest_name="Gail")  # one booking waiting, two people
        self.signup(first, self.bob)
        self.signup(second, self.mary)
        self.assertEqual(self.stats(), self.numbers(2, 7, 3, 2))

    def test_started_and_cancelled_trips_are_left_out(self):
        started = self.trip(places=1, starts_at=SOON)
        cancelled = self.trip(places=1, starts_at=LATER)
        kept = self.trip(places=3, starts_at=LATER)
        for trip in (started, cancelled):
            self.signup(trip, self.mary)
            self.signup(trip, self.ann)
        self.signup(kept, self.bob)
        self.call("POST", f"/trips/{cancelled}/cancel", {}, self.boss)
        self.clock(SOON)  # the very moment it starts
        self.assertEqual(self.stats(), self.numbers(1, 3, 1, 0))
        self.call("POST", f"/trips/{cancelled}/reopen", {}, self.boss)
        self.assertEqual(self.stats(), self.numbers(2, 4, 2, 1))

    def test_someone_offered_a_place_is_still_waiting(self):
        trip = self.trip(places=1)
        self.signup(trip, self.mary)
        self.signup(trip, self.ann)
        self.at("2027-04-30T20:00:00Z")
        self.dropout(trip, self.mary)
        self.assertEqual(self.stats(), self.numbers(1, 1, 0, 1))

    def test_organisers_only(self):
        self.call("GET", "/stats", who=self.mary, expect=403)
        self.call("GET", "/stats", expect=401)
