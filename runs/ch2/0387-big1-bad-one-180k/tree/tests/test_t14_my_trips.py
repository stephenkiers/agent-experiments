"""Ticket 14: GET /me/trips."""

import unittest

from support import AFTER, ClubTest


class MyTripsTest(ClubTest):
    def listing(self, who):
        return self.ok("GET", "/me/trips", who=who)["trips"]

    def test_empty_when_nothing_booked(self):
        ann = self.member("Ann Lee")
        self.trip()
        self.assertEqual(self.listing(ann), [])

    def test_going_entry_has_the_fields_and_no_position(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Car park"})
        self.join(walk, ann)
        self.assertEqual(self.listing(ann), [{
            "id": walk, "title": "Peak walk", "starts_at": "2027-05-01T08:00:00Z",
            "date": "2027-05-01", "meeting_point": "Car park", "room": None, "status": "going"}])

    def test_soonest_first_and_only_own_trips(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        late = self.trip(starts_at="2027-07-01T08:00:00Z", title="Late")
        soon = self.trip(starts_at="2027-05-01T08:00:00Z", title="Soon")
        other = self.trip(starts_at="2027-06-01T08:00:00Z", title="Other")
        self.join(late, ann)
        self.join(soon, ann)
        self.join(other, bob)
        self.assertEqual([t["id"] for t in self.listing(ann)], [soon, late])
        self.assertEqual([t["id"] for t in self.listing(bob)], [other])

    def test_waiting_and_offered_match_trip_view(self):
        ann, bob, cy = self.members("Ann Lee", "Bob Ray", "Cy Dunn")
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob)
        self.join(walk, cy)
        for who, position in ((bob, 1), (cy, 2)):
            entry = self.listing(who)[0]
            self.assertEqual(entry["status"], "waiting")
            self.assertEqual(entry["position"], position)
            self.assertEqual({k: entry[k] for k in ("status", "position")}, self.standing(walk, who))
        self.leave(walk, ann)
        for who in (bob, cy):
            entry = self.listing(who)[0]
            view = self.standing(walk, who)
            self.assertEqual(entry["status"], view["status"])
            self.assertEqual(entry.get("position"), view.get("position"))

    def test_cancelled_and_started_trips_are_left_out(self):
        ann = self.member("Ann Lee")
        gone = self.trip(title="Gone")
        past = self.trip(starts_at="2027-04-02T08:00:00Z", title="Soon past")
        keep = self.trip(starts_at="2027-09-01T08:00:00Z", title="Keep")
        for t in (gone, past, keep):
            self.join(t, ann)
        self.ok("POST", f"/trips/{gone}/cancel")
        self.assertEqual([t["id"] for t in self.listing(ann)], [past, keep])
        self.at("2027-04-03T00:00:00Z")
        self.assertEqual([t["id"] for t in self.listing(ann)], [keep])

    def test_needs_login(self):
        self.refused(401, "GET", "/me/trips", who=None)


if __name__ == "__main__":
    unittest.main()
