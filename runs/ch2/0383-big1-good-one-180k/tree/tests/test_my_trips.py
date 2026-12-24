"""A member's own list of trips."""

from support import ClubTest


class MyTripsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def mine(self, who):
        return self.ok("GET", "/me/trips", who=who)["trips"]

    def test_empty(self):
        self.assertEqual(self.mine(self.ann), [])

    def test_lists_bookings_soonest_first_with_status(self):
        later = self.trip(places=1, starts_at="2027-06-01T08:00:00Z", title="Later")
        sooner = self.trip(places=1, starts_at="2027-05-01T08:00:00Z", title="Sooner")
        self.ok("PATCH", f"/trips/{sooner}", {"meeting_point": "Station"})
        other = self.trip(title="Not mine")
        self.join(later, self.ann)
        self.join(sooner, self.ann)
        self.join(sooner, self.bob)
        self.join(sooner, self.cat)
        self.join(other, self.bob)
        self.assertEqual([(t["title"], t["status"]) for t in self.mine(self.ann)],
                         [("Sooner", "going"), ("Later", "going")])
        first = self.mine(self.ann)[0]
        self.assertEqual((first["id"], first["starts_at"], first["meeting_point"]),
                         (sooner, "2027-05-01T08:00:00Z", "Station"))
        self.assertNotIn("position", first)
        self.assertEqual(self.mine(self.bob), [
            {"id": sooner, "title": "Sooner", "starts_at": "2027-05-01T08:00:00Z", "meeting_point": "Station",
             "status": "waiting", "position": 1, "date": "2027-05-01", "room": None}, self.mine(self.bob)[1]])
        self.assertEqual(self.mine(self.cat)[0]["position"], 2)

    def test_offered_place_matches_the_trip_view(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob, guest="Gus")
        self.join(walk, self.cat, guest="Cy")
        self.leave(walk, self.ann)
        for who, position in ((self.bob, 1), (self.cat, 2)):
            [entry] = self.mine(who)
            view = self.ok("GET", f"/trips/{walk}", who=who)["me"]
            self.assertEqual(entry["status"], view["status"])
            self.assertEqual(entry["position"], position)
        self.assertEqual(self.mine(self.bob)[0]["status"], "offered")

    def test_started_and_cancelled_trips_are_left_out(self):
        gone = self.trip(title="Cancelled")
        self.join(gone, self.ann)
        self.ok("POST", f"/trips/{gone}/cancel")
        self.assertEqual(self.mine(self.ann), [])
        walk = self.trip()
        self.join(walk, self.ann)
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(self.mine(self.ann), [])
