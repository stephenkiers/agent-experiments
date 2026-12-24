"""Change 14: my trips."""

from support import ClubTest


class MyTripsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def mine(self, who):
        return self.ok("GET", "/me/trips", who=who)["trips"]

    def test_nothing_to_start(self):
        self.trip()
        self.assertEqual(self.mine(self.ann), [])

    def test_soonest_first_with_status_and_position(self):
        late = self.trip(title="Late", starts_at="2027-06-01T08:00:00Z")
        soon = self.trip(title="Soon", places=1, starts_at="2027-05-01T08:00:00Z")
        self.ok("PATCH", f"/trips/{soon}", {"meeting_point": "Station"})
        self.trip(title="Not mine")
        self.join(late, self.ann)
        self.join(soon, self.bob)
        self.join(soon, self.ann)
        self.join(soon, self.cat)
        self.assertEqual(self.mine(self.ann), [
            {"id": soon, "title": "Soon", "starts_at": "2027-05-01T08:00:00Z", "date": "2027-05-01",
             "meeting_point": "Station", "status": "waiting", "position": 1, "room": None},
            {"id": late, "title": "Late", "starts_at": "2027-06-01T08:00:00Z", "date": "2027-06-01",
             "meeting_point": "", "status": "going", "room": None}])
        self.assertEqual(self.mine(self.cat)[0]["position"], 2)
        self.assertEqual(self.mine(self.bob)[0]["status"], "going")
        self.assertNotIn("position", self.mine(self.bob)[0])

    def test_the_status_matches_the_trip(self):
        soon = self.trip(places=1)
        self.join(soon, self.bob)
        self.join(soon, self.ann)
        self.at("2027-04-30T12:00:00Z")             # inside the last 24 hours
        self.leave(soon, self.bob)
        entry = self.mine(self.ann)[0]
        self.assertEqual(entry["status"], self.standing(soon, self.ann)["status"])
        self.assertEqual((entry["status"], entry["position"]), ("offered", 1))

    def test_started_cancelled_and_dropped_trips_are_left_out(self):
        gone = self.trip(starts_at="2027-04-02T08:00:00Z")
        cancelled = self.trip()
        dropped = self.trip()
        kept = self.trip(starts_at="2027-09-01T08:00:00Z")
        for walk in (gone, cancelled, dropped, kept):
            self.join(walk, self.ann)
        self.ok("POST", f"/trips/{cancelled}/cancel")
        self.leave(dropped, self.ann)
        self.set_time("2027-04-02T08:00:00Z")
        self.assertEqual([t["id"] for t in self.mine(self.ann)], [kept])

    def test_organisers_and_members_alike_and_a_login_is_needed(self):
        walk = self.trip()
        self.join(walk, 1)
        self.assertEqual([t["id"] for t in self.mine(1)], [walk])
        self.refused(401, "GET", "/me/trips", who=None)
