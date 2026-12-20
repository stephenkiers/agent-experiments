import unittest

from helpers import ClubTest


class MyTrips(ClubTest):
    def mine(self, who):
        return self.call("GET", "/me/trips", who[2])["trips"]

    def test_going_entry_has_exactly_these_fields(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.call("PATCH", f"/trips/{trip}", self.boss, {"meeting_point": "Church"})
        self.signup(trip, a)
        self.assertEqual(self.mine(a), [{
            "id": trip, "title": "Ridge", "starts_at": "2027-05-01T08:00:00Z",
            "meeting_point": "Church", "status": "going"}])

    def test_waiting_and_offered_have_a_position(self):
        a, b, c = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        trip = self.trip()
        self.signup(trip, a)
        self.signup(trip, b, guest_name="Gus")
        self.signup(trip, c, guest_name="Hal")
        entry = self.mine(c)[0]
        self.assertEqual((entry["status"], entry["position"]), ("waiting", 2))
        self.drop(trip, a)
        entry = self.mine(b)[0]
        self.assertEqual((entry["status"], entry["position"]), ("offered", 1))
        self.forward(hours=25)      # the offer lapses and passes on
        self.assertEqual(self.mine(b)[0]["status"], "waiting")
        self.assertEqual(self.mine(c)[0]["status"], "offered")

    def test_only_own_bookings_on_trips_to_come_soonest_first(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        later = self.trip(starts_at="2027-06-01T08:00:00Z")
        soon = self.trip(starts_at="2027-05-01T08:00:00Z")
        cancelled = self.trip(starts_at="2027-05-02T08:00:00Z")
        dropped = self.trip(starts_at="2027-05-03T08:00:00Z")
        others = self.trip(starts_at="2027-05-04T08:00:00Z")
        for trip in (later, soon, cancelled, dropped):
            self.signup(trip, a)
        self.signup(others, b)
        self.drop(dropped, a)
        self.call("POST", f"/trips/{cancelled}/cancel", self.boss)
        self.assertEqual([t["id"] for t in self.mine(a)], [soon, later])
        self.clock("2027-05-01T08:00:00Z")      # the moment it starts
        self.assertEqual([t["id"] for t in self.mine(a)], [later])

    def test_empty_for_organiser_with_no_booking_and_login_needed(self):
        a = self.member("Ann A")
        self.signup(self.trip(), a)
        self.assertEqual(self.call("GET", "/me/trips", self.boss), {"trips": []})
        self.call("GET", "/me/trips", expect=401)


if __name__ == "__main__":
    unittest.main()
