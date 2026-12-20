from .helpers import ClubTest

ME = "me@example.org"


class MyTripsTest(ClubTest):
    def mine(self, who=ME):
        status, reply = self.call("GET", "/me/trips", who=who)
        self.assertEqual(status, 200)
        return reply["trips"]

    def join(self, trip, who=ME, **body):
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", body, who=who)[0], 200)

    def test_only_my_upcoming_trips_soonest_first(self):
        self.member(ME)
        self.member("other@example.org")
        late = self.trip(starts_at="2027-07-01T08:00:00Z", meeting_point="The church")
        soon = self.trip(starts_at="2027-03-01T08:00:00Z")
        gone = self.trip(starts_at="2027-02-01T08:00:00Z")
        cancelled = self.trip()
        not_mine = self.trip()
        for trip in (late, soon, gone, cancelled):
            self.join(trip)
        self.join(not_mine, who="other@example.org")
        self.call("POST", f"/trips/{cancelled}/cancel")
        (self.folder / "data" / "now.txt").write_text("2027-02-01T08:00:00Z")

        self.assertEqual(self.mine(), [
            {"id": soon, "title": "Ridge walk", "starts_at": "2027-03-01T08:00:00Z",
             "meeting_point": "", "status": "going"},
            {"id": late, "title": "Ridge walk", "starts_at": "2027-07-01T08:00:00Z",
             "meeting_point": "The church", "status": "going"},
        ])

    def test_waiting_and_offered_have_a_position(self):
        for email in (ME, "first@example.org", "second@example.org"):
            self.member(email)
        trip = self.trip(places=2)
        self.join(trip, who="first@example.org")
        self.join(trip, who="second@example.org")
        self.join(trip, guest_name="Sam")
        entry = self.mine()[0]
        self.assertEqual((entry["status"], entry["position"]), ("waiting", 1))

        self.call("POST", f"/trips/{trip}/dropout", who="first@example.org")  # one place, held for the pair

        entry = self.mine()[0]
        self.assertEqual((entry["status"], entry["position"]), ("offered", 1))
        self.assertEqual(self.show(trip, who=ME)["me"]["status"], "offered")

    def test_nothing_booked_and_not_logged_in(self):
        self.member(ME)
        self.assertEqual(self.mine(), [])
        self.assertEqual(self.call("GET", "/me/trips", who="stranger@example.org")[0], 401)
