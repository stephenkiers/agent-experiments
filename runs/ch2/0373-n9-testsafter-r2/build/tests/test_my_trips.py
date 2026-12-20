import unittest

from support import ServerTest


class MyTrips(ServerTest):
    def mine(self, session):
        return self.ok("GET", "/me/trips", session=session)["trips"]

    def test_lists_own_bookings_soonest_first(self):
        later = self.trip(starts_at="2027-05-20T08:00:00Z")
        sooner = self.trip(starts_at="2027-05-10T08:00:00Z")
        self.trip()  # not booked
        self.ok("PATCH", f"/trips/{sooner}", {"meeting_point": "Station"}, self.boss)
        _, mary = self.member("Mary Obi")
        self.signup(later, mary)
        self.signup(sooner, mary)

        trips = self.mine(mary)

        self.assertEqual([t["id"] for t in trips], [sooner, later])
        self.assertEqual(trips[0], {"id": sooner, "title": "Hill walk",
                                    "starts_at": "2027-05-10T08:00:00Z",
                                    "meeting_point": "Station", "status": "going"})
        self.assertEqual(self.mine(self.boss), [])

    def test_waiting_and_offered_have_a_position(self):
        trip = self.trip()
        _, mary = self.member("Mary Obi")
        _, sam = self.member("Sam Lee")
        _, olu = self.member("Olu Ade")
        for session in (mary, sam, olu):
            self.signup(trip, session)
        status = lambda s: [(t["status"], t["position"]) for t in self.mine(s)]
        self.assertEqual(status(olu), [("waiting", 2)])

        self.clock("2027-05-09T20:00:00Z")  # late window: offered round
        self.dropout(trip, mary)

        self.assertEqual(status(sam), [("offered", 1)])
        self.assertEqual(status(olu), [("offered", 2)])
        self.assertEqual(self.mine(mary), [])

    def test_leaves_out_cancelled_and_started_trips(self):
        cancelled = self.trip()
        started = self.trip(starts_at="2027-05-03T08:00:00Z")
        _, mary = self.member("Mary Obi")
        self.signup(cancelled, mary)
        self.signup(started, mary)
        self.ok("POST", f"/trips/{cancelled}/cancel", {}, self.boss)
        self.assertEqual([t["id"] for t in self.mine(mary)], [started])
        self.clock("2027-05-03T08:00:00Z")
        self.assertEqual(self.mine(mary), [])

    def test_needs_a_login(self):
        self.refused("not_logged_in", "GET", "/me/trips")


if __name__ == "__main__":
    unittest.main()
