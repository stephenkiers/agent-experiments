import unittest

from tests.support import ClubTest, TRIP, LATE

SOONER = "2027-04-20T08:00:00Z"
LATER = "2027-06-05T08:00:00Z"


class MyTrips(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = (self.member(n) for n in ("Ann", "Bob", "Cat"))

    def mine(self, person):
        return self.ok("GET", "/me/trips", session=person.session)["trips"]

    def test_nothing_booked(self):
        self.trip()
        self.assertEqual(self.mine(self.ann), [])

    def test_entry_has_exactly_these_fields(self):
        trip = self.ok("POST", "/trips", {
            "title": "Peak walk", "starts_at": TRIP, "places": 1,
            "meeting_point": "Car park"}, self.org, status=201)["id"]
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.signup(trip, self.cat)
        base = {"id": trip, "title": "Peak walk", "starts_at": TRIP, "meeting_point": "Car park"}
        self.assertEqual(self.mine(self.ann), [dict(base, status="going")])
        self.assertEqual(self.mine(self.bob), [dict(base, status="waiting", position=1)])
        self.assertEqual(self.mine(self.cat), [dict(base, status="waiting", position=2)])

    def test_soonest_first_and_only_the_callers(self):
        later = self.trip(starts_at=LATER)
        sooner = self.trip(starts_at=SOONER)
        middle = self.trip()
        unbooked = self.trip()
        for trip in (later, sooner, middle):
            self.signup(trip, self.ann)
        self.signup(unbooked, self.bob)
        self.assertEqual([t["id"] for t in self.mine(self.ann)], [sooner, middle, later])

    def test_cancelled_dropped_and_started_are_left_out(self):
        cancelled, dropped, started, kept = (
            self.trip(), self.trip(), self.trip(starts_at=SOONER), self.trip(starts_at=LATER))
        for trip in (cancelled, dropped, started, kept):
            self.signup(trip, self.ann)
        self.ok("POST", f"/trips/{cancelled}/cancel", {}, self.org)
        self.dropout(dropped, self.ann)
        self.at(SOONER)   # exactly the start counts as started
        self.assertEqual([t["id"] for t in self.mine(self.ann)], [kept])

    def test_offered_place_has_position(self):
        trip = self.trip(places=2)
        dan = self.member("Dan")
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.signup(trip, self.cat, guest="Gus")
        self.signup(trip, dan, guest="Di")
        self.dropout(trip, self.bob)
        [entry] = self.mine(self.cat)
        self.assertEqual((entry["status"], entry["position"]), ("offered", 1))
        [entry] = self.mine(dan)
        self.assertEqual((entry["status"], entry["position"]), ("waiting", 2))

    def test_free_place_in_the_late_window_is_offered(self):
        trip = self.trip()
        for p in (self.ann, self.bob, self.cat):
            self.signup(trip, p)
        self.at(LATE)
        self.dropout(trip, self.ann)
        for person, position in ((self.bob, 1), (self.cat, 2)):
            [entry] = self.mine(person)
            self.assertEqual((entry["status"], entry["position"]), ("offered", position))
            self.assertEqual(self.me(trip, person)["status"], "offered")

    def test_organiser_sees_their_own_bookings(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.assertEqual(self.ok("GET", "/me/trips", session=self.org)["trips"], [])

    def test_must_be_logged_in(self):
        self.refused(401, "GET", "/me/trips")


if __name__ == "__main__":
    unittest.main()
