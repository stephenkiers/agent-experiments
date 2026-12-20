import unittest

from support import ClubTest


class MyTripsTest(ClubTest):
    def mine(self, member):
        return self.ok("GET", "/me/trips", member[1])["trips"]

    def ids(self, member):
        return [t["id"] for t in self.mine(member)]

    def test_entries_for_going_and_waiting(self):
        trip = self.trip()
        self.ok("PATCH", f"/trips/{trip}", self.boss, {"meeting_point": "The station"})
        ann, bob, cat = self.member("Ann"), self.member("Bob"), self.member("Cat")
        for member in (ann, bob, cat):
            self.signup(trip, member)
        entry = {"id": trip, "title": "Pen y Fan", "starts_at": "2027-05-01T08:00:00Z",
                 "meeting_point": "The station"}
        self.assertEqual(self.mine(ann), [{**entry, "status": "going"}])
        self.assertEqual(self.mine(bob), [{**entry, "status": "waiting", "position": 1}])
        self.assertEqual(self.mine(cat), [{**entry, "status": "waiting", "position": 2}])

    def test_offered_keeps_the_position_in_the_queue(self):
        trip = self.trip()
        ann, bob, cat = self.member("Ann"), self.member("Bob"), self.member("Cat")
        for member in (ann, bob, cat):
            self.signup(trip, member)
        self.tick("2027-04-30T12:00:00Z")
        self.dropout(trip, ann)
        for member, position in ((bob, 1), (cat, 2)):
            entry = self.mine(member)[0]
            self.assertEqual((entry["status"], entry["position"]), ("offered", position))
        self.ok("POST", f"/trips/{trip}/accept", cat[1])
        self.assertEqual(self.mine(cat)[0]["status"], "going")
        self.assertNotIn("position", self.mine(cat)[0])
        self.assertEqual(self.mine(bob)[0]["status"], "waiting")

    def test_only_own_upcoming_uncancelled_trips_soonest_first(self):
        later = self.trip(starts_at="2027-06-01T08:00:00Z")
        sooner = self.trip(starts_at="2027-05-01T08:00:00Z")
        cancelled = self.trip()
        dropped = self.trip()
        others = self.trip()
        ann, bob = self.member("Ann"), self.member("Bob")
        for trip in (later, sooner, cancelled, dropped):
            self.signup(trip, ann)
        self.signup(others, bob)
        self.ok("POST", f"/trips/{cancelled}/cancel", self.boss)
        self.dropout(dropped, ann)
        self.assertEqual(self.ids(ann), [sooner, later])
        self.assertEqual(self.ids(bob), [others])
        self.assertEqual(self.ids(("", self.boss)), [])
        self.clock("2027-05-01T07:59:59Z")
        self.assertEqual(self.ids(ann), [sooner, later])
        self.clock("2027-05-01T08:00:00Z")
        self.assertEqual(self.ids(ann), [later])

    def test_login_is_needed(self):
        self.assertEqual(self.call("GET", "/me/trips")[0], 401)


if __name__ == "__main__":
    unittest.main()
