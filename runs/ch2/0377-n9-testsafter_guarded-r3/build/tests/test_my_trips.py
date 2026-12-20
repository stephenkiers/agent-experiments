import unittest

from helpers import LATE, START, ClubTest

SOONER = "2027-05-09T18:00:00Z"
LATER = "2027-05-20T08:00:00Z"


class MyTrips(ClubTest):
    def mine(self, who):
        return self.call("GET", "/me/trips", who["session"])["trips"]

    def test_only_own_bookings_soonest_first_with_every_field(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        later = self.trip(starts_at=LATER)
        sooner = self.trip(starts_at=START)
        other = self.trip()
        self.signup(bob, later)
        self.signup(ann, later)
        self.signup(ann, sooner)
        self.signup(bob, other)
        self.call("PATCH", f"/trips/{sooner}", self.boss, {"meeting_point": "Station"})
        self.assertEqual(self.mine(ann), [
            {"id": sooner, "title": "Ridge walk", "starts_at": START,
             "meeting_point": "Station", "status": "going"},
            {"id": later, "title": "Ridge walk", "starts_at": LATER,
             "meeting_point": "", "status": "waiting", "position": 1}])

    def test_nothing_booked_or_dropped_out(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.assertEqual(self.mine(ann), [])
        self.signup(ann, trip)
        self.dropout(ann, trip)
        self.assertEqual(self.mine(ann), [])

    def test_started_and_cancelled_trips_are_left_out(self):
        ann = self.member("Ann Ash")
        started = self.trip(starts_at=SOONER)
        cancelled = self.trip(starts_at=LATER)
        kept = self.trip(starts_at=LATER)
        for trip in (started, cancelled, kept):
            self.signup(ann, trip)
        self.call("POST", f"/trips/{cancelled}/cancel", self.boss)
        self.at(SOONER)  # a trip starting this very moment has started
        self.assertEqual([t["id"] for t in self.mine(ann)], [kept])

    def test_offered_keeps_the_place_in_the_queue(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole"))
        trip = self.trip()
        for who in (ann, bob, cat):
            self.signup(who, trip)
        self.at(LATE)
        self.dropout(ann, trip)
        for who, position in ((bob, 1), (cat, 2)):
            entry, = self.mine(who)
            self.assertEqual((entry["status"], entry["position"]), ("offered", position))

    def test_login_is_needed(self):
        self.refused("not_logged_in", "GET", "/me/trips")


if __name__ == "__main__":
    unittest.main()
