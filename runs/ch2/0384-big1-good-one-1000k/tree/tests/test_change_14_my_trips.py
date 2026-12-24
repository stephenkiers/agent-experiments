"""Change 14: my trips."""

from support import AFTER, ClubTest


class MyTripsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def mine(self, who):
        return self.ok("GET", "/me/trips", who=who)["trips"]

    def test_nothing_when_not_booked(self):
        self.trip()
        self.assertEqual(self.mine(self.ann), [])

    def test_lists_soonest_first_with_status_and_position(self):
        late = self.trip(places=1, starts_at="2027-06-01T08:00:00Z", title="Late")
        soon = self.trip(places=1, starts_at="2027-05-01T08:00:00Z", title="Soon")
        self.ok("PATCH", f"/trips/{soon}", {"meeting_point": "Gate"})
        self.join(soon, self.bob)
        self.join(soon, self.ann)
        self.join(late, self.ann)
        self.join(late, self.bob)
        self.join(late, self.cat)
        self.assertEqual(self.mine(self.ann), [
            {"id": soon, "title": "Soon", "starts_at": "2027-05-01T08:00:00Z", "date": "2027-05-01",
             "meeting_point": "Gate", "status": "waiting", "position": 1, "room": None},
            {"id": late, "title": "Late", "starts_at": "2027-06-01T08:00:00Z", "date": "2027-06-01",
             "meeting_point": "", "status": "going", "room": None}])
        self.assertEqual([t["position"] for t in self.mine(self.cat)], [2])
        self.assertEqual(self.mine(self.bob)[0]["status"], "going")

    def test_status_matches_the_trip_view_including_offered(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.set_time("2027-04-30T10:00:00Z")  # the last day: free places are offered
        self.leave(walk, self.ann)
        entry = self.mine(self.bob)[0]
        self.assertEqual(entry["status"], "offered")
        self.assertEqual(entry["position"], 1)
        self.assertEqual(entry["status"], self.standing(walk, self.bob)["status"])
        self.assertEqual(self.mine(self.ann), [])

    def test_cancelled_and_started_trips_are_left_out(self):
        gone = self.trip(title="Gone")
        past = self.trip(title="Past", starts_at="2027-04-02T08:00:00Z")
        keep = self.trip(title="Keep")
        for walk in (gone, past, keep):
            self.join(walk, self.ann)
        self.ok("POST", f"/trips/{gone}/cancel")
        self.assertEqual([t["id"] for t in self.mine(self.ann)], [past, keep])
        self.set_time("2027-04-03T00:00:00Z")
        self.assertEqual([t["id"] for t in self.mine(self.ann)], [keep])
        self.set_time(AFTER)
        self.assertEqual(self.mine(self.ann), [])

    def test_needs_a_login(self):
        self.refused(401, "GET", "/me/trips", who=None)
