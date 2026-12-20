import unittest

from support import LATE, TRIP_STARTS, ServerTest


class MyTrips(ServerTest):
    def mine(self, who):
        return self.ok("GET", "/me/trips", who[1])["trips"]

    def summary(self, who):
        return [(t["id"], t["status"], t.get("position")) for t in self.mine(who)]

    def test_own_bookings_soonest_first(self):
        mary, sam = self.member("Mary Jones"), self.member("Sam Taylor")
        later = self.trip(starts_at="2027-06-01T08:00:00Z")
        soon = self.trip()
        self.trip()  # nobody books this one
        self.assertEqual(self.mine(mary), [])
        self.signup(later, mary)
        self.signup(soon, sam)
        self.signup(soon, mary)
        self.ok("PATCH", f"/trips/{soon}", self.chief, {"meeting_point": "Station"})
        self.assertEqual(self.mine(mary), [
            {"id": soon, "title": "Ridge walk", "starts_at": TRIP_STARTS,
             "meeting_point": "Station", "status": "waiting", "position": 1},
            {"id": later, "title": "Ridge walk", "starts_at": "2027-06-01T08:00:00Z",
             "meeting_point": "", "status": "going"}])
        self.assertEqual(self.summary(sam), [(soon, "going", None)])

    def test_cancelled_started_and_dropped_trips_are_left_out(self):
        mary = self.member("Mary Jones")
        started, cancelled, dropped = self.trip(), self.trip(), self.trip()
        kept = self.trip(starts_at="2027-06-01T08:00:00Z")
        for trip in (started, cancelled, dropped, kept):
            self.signup(trip, mary)
        self.ok("POST", f"/trips/{cancelled}/cancel", self.chief)
        self.drop(dropped, mary)
        self.assertEqual([t["id"] for t in self.mine(mary)], [started, kept])
        self.clock(TRIP_STARTS)
        self.assertEqual([t["id"] for t in self.mine(mary)], [kept])

    def test_offer_keeps_its_place_in_the_queue(self):
        people = [self.member(name) for name in ("Ann A", "Bob B", "Cat C", "Dan D")]
        ann, bob, cat, dan = people
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.signup(trip, cat, guest="Gus")
        self.signup(trip, dan, guest="Gil")
        self.drop(trip, ann)
        self.assertEqual(self.summary(cat), [(trip, "offered", 1)])
        self.assertEqual(self.summary(dan), [(trip, "waiting", 2)])
        self.clock("2027-05-02T13:00:00Z")  # Cat's offer has run out
        self.assertEqual(self.summary(cat), [(trip, "waiting", 1)])
        self.assertEqual(self.summary(dan), [(trip, "offered", 2)])

    def test_late_free_place_is_offered_to_everyone_waiting(self):
        ann, bob, cat = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        trip = self.trip()
        for who in (ann, bob, cat):
            self.signup(trip, who)
        self.clock(LATE)
        self.drop(trip, ann)
        self.assertEqual(self.summary(bob), [(trip, "offered", 1)])
        self.assertEqual(self.summary(cat), [(trip, "offered", 2)])

    def test_login_is_needed(self):
        status, reply = self.call("GET", "/me/trips")
        self.assertEqual(status, 401)
        self.assertIn("message", reply)


if __name__ == "__main__":
    unittest.main()
