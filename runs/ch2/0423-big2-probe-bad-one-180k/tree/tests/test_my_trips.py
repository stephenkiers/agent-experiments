"""GET /me/trips."""

import unittest

from support import ClubTest


class MyTripsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def mine(self, who):
        return self.ok("GET", "/me/trips", who=who)["trips"]

    def test_empty(self):
        self.trip()
        self.assertEqual(self.mine(self.ann), [])

    def test_going_soonest_first_with_details(self):
        later = self.trip(starts_at="2027-06-01T08:00:00Z", title="Later")
        sooner = self.trip(starts_at="2027-05-01T08:00:00Z", title="Sooner")
        self.trip(title="Not joined")
        self.ok("PATCH", f"/trips/{sooner}", {"meeting_point": "Gate"})
        self.join(later, self.ann)
        self.join(sooner, self.ann)
        self.assertEqual(self.mine(self.ann), [
            {"id": sooner, "title": "Sooner", "starts_at": "2027-05-01T08:00:00Z", "meeting_point": "Gate",
             "status": "going", "date": "2027-05-01", "days": 1, "last_day": "2027-05-01", "away": False, "room": None, "grade": None, "distance_km": None, "bed": True, "deposit_missing_pence": 0, "short_by": None},
            {"id": later, "title": "Later", "starts_at": "2027-06-01T08:00:00Z", "meeting_point": "",
             "status": "going", "date": "2027-06-01", "days": 1, "last_day": "2027-06-01", "away": False, "room": None, "grade": None, "distance_km": None, "bed": True, "deposit_missing_pence": 0, "short_by": None}])

    def test_waiting_offered_and_position(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob, guest="Gus")
        self.join(walk, self.cat, guest="Cy")
        self.leave(walk, self.ann)
        bob, cat = self.mine(self.bob)[0], self.mine(self.cat)[0]
        self.assertEqual((bob["status"], bob["position"]), ("offered", 1))
        self.assertEqual((cat["status"], cat["position"]), (self.standing(walk, self.cat)["status"], 2))
        self.assertEqual(self.mine(self.ann), [])

    def test_cancelled_and_started_are_left_out(self):
        gone = self.trip(title="Gone")
        done = self.trip(starts_at="2027-04-10T08:00:00Z", title="Done")
        self.join(gone, self.ann)
        self.join(done, self.ann)
        self.ok("POST", f"/trips/{gone}/cancel")
        self.assertEqual(self.mine(self.ann), [self.mine(self.ann)[0]])
        self.assertEqual([t["title"] for t in self.mine(self.ann)], ["Done"])
        self.at("2027-04-11T00:00:00Z")
        self.assertEqual(self.mine(self.ann), [])


if __name__ == "__main__":
    unittest.main()
