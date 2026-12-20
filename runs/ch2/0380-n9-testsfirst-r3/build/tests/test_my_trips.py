"""Change 3: my trips."""
from tests.support import ClubTest

SOON = "2027-05-01T08:00:00Z"
LATER = "2027-06-01T08:00:00Z"


class MyTrips(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary Oakes")
        self.ann = self.member("Ann Price")
        self.bob = self.member("Bob Reed")

    def mine(self, who):
        return self.call("GET", "/me/trips", who=who)["trips"]

    def test_nothing_booked(self):
        self.trip()
        self.assertEqual(self.mine(self.mary), [])

    def test_going_entry_has_exactly_these_fields(self):
        trip = self.call("POST", "/trips", {
            "title": "Hill walk", "starts_at": SOON, "places": 2,
            "meeting_point": "Church car park"}, self.boss, 201)["id"]
        self.signup(trip, self.mary)
        self.assertEqual(self.mine(self.mary), [{
            "id": trip, "title": "Hill walk", "starts_at": SOON,
            "meeting_point": "Church car park", "status": "going"}])

    def test_soonest_first_and_only_the_callers(self):
        later = self.trip(starts_at=LATER)
        soon = self.trip(starts_at=SOON)
        other = self.trip()
        self.signup(later, self.mary)
        self.signup(soon, self.mary)
        self.signup(other, self.ann)
        self.assertEqual([t["id"] for t in self.mine(self.mary)], [soon, later])

    def test_waiting_has_a_position(self):
        trip = self.trip(places=1)
        for who in (self.mary, self.ann, self.bob):
            self.signup(trip, who)
        entry = self.mine(self.bob)[0]
        self.assertEqual((entry["status"], entry["position"]), ("waiting", 2))

    def test_offered_has_a_position_until_the_place_is_taken(self):
        trip = self.trip(places=1)
        for who in (self.mary, self.ann, self.bob):
            self.signup(trip, who)
        self.at("2027-04-30T20:00:00Z")
        self.dropout(trip, self.mary)
        entry = self.mine(self.bob)[0]
        self.assertEqual((entry["status"], entry["position"]), ("offered", 2))
        self.assertEqual(self.view(trip, self.bob)["me"], {"status": "offered"})
        self.call("POST", f"/trips/{trip}/accept", {}, self.ann)
        self.assertEqual(self.mine(self.ann)[0]["status"], "going")
        entry = self.mine(self.bob)[0]
        self.assertEqual((entry["status"], entry["position"]), ("waiting", 1))

    def test_started_cancelled_and_dropped_trips_are_left_out(self):
        started = self.trip(starts_at=SOON)
        cancelled = self.trip(starts_at=LATER)
        dropped = self.trip(starts_at=LATER)
        kept = self.trip(starts_at=LATER)
        for trip in (started, cancelled, dropped, kept):
            self.signup(trip, self.mary)
        self.call("POST", f"/trips/{cancelled}/cancel", {}, self.boss)
        self.dropout(dropped, self.mary)
        self.clock(SOON)  # the very moment it starts
        self.assertEqual([t["id"] for t in self.mine(self.mary)], [kept])

    def test_organisers_see_their_own_bookings_only(self):
        trip = self.trip()
        self.signup(trip, self.mary)
        self.assertEqual(self.mine(self.boss), [])
        self.signup(trip, self.boss)
        self.assertEqual([t["id"] for t in self.mine(self.boss)], [trip])

    def test_login_needed(self):
        self.call("GET", "/me/trips", expect=401)
