from support import LATE, NOW, TRIP_AT, ServerCase

LATER = "2027-05-22T09:00:00Z"


class MyTrips(ServerCase):
    def mine(self, p):
        return self.ok("GET", "/me/trips", session=p.session)["trips"]

    def test_nothing_booked(self):
        ann = self.member("Ann")
        self.trip()
        self.assertEqual(self.mine(ann), [])

    def test_going_and_waiting_soonest_first(self):
        ann, bob, cat = self.member("Ann"), self.member("Bob"), self.member("Cat")
        later = self.trip(places=5, starts_at=LATER, title="Moor walk")
        sooner = self.trip(places=1)
        self.trip(title="Not mine")
        self.ok("PATCH", f"/trips/{sooner}", {"meeting_point": "Station"}, self.boss)
        self.signup(later, cat)
        self.signup(sooner, ann)
        self.signup(sooner, bob)
        self.signup(sooner, cat)
        self.assertEqual(self.mine(cat), [
            {"id": sooner, "title": "Ridge walk", "starts_at": TRIP_AT,
             "meeting_point": "Station", "status": "waiting", "position": 2},
            {"id": later, "title": "Moor walk", "starts_at": LATER,
             "meeting_point": "", "status": "going"}])

    def test_offered_has_a_position(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        t = self.trip(places=1)
        self.signup(t, ann)
        self.signup(t, bob)
        self.clock(LATE)
        self.dropout(t, ann)
        [entry] = self.mine(bob)
        self.assertEqual((entry["status"], entry["position"]), ("offered", 1))
        self.assertEqual(self.mine(ann), [])

    def test_started_and_cancelled_trips_are_left_out(self):
        ann = self.member("Ann")
        first, second = self.trip(), self.trip(starts_at=LATER)
        gone = self.trip(starts_at=LATER)
        for t in (first, second, gone):
            self.signup(t, ann)
        self.ok("POST", f"/trips/{gone}/cancel", {}, self.boss)
        self.assertEqual([x["id"] for x in self.mine(ann)], [first, second])
        self.clock(TRIP_AT)
        self.assertEqual([x["id"] for x in self.mine(ann)], [second])

    def test_organisers_see_only_their_own(self):
        ann = self.member("Ann")
        self.signup(self.trip(), ann)
        self.assertEqual(self.ok("GET", "/me/trips", session=self.boss), {"trips": []})

    def test_login_needed(self):
        self.refused("not_logged_in", "GET", "/me/trips")
