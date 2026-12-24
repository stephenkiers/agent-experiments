"""A member's own list of trips."""

import unittest

from support import AFTER, LATE, START, ClubTest


class MyTripsTest(ClubTest):
    def mine(self, member):
        return self.ok("GET", "/me/trips", who=member)["trips"]

    def test_nothing_booked(self):
        self.trip()
        (ann,) = self.members("Ann Lee")
        self.assertEqual(self.mine(ann), [])

    def test_entries_soonest_first(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        later = self.trip(starts_at="2027-06-01T08:00:00Z", title="Later")
        sooner = self.ok("POST", "/trips", {"title": "Sooner", "starts_at": START, "places": 1,
                                            "meeting_point": "Church"})["id"]
        self.join(later, ann)
        self.join(sooner, bob)
        self.join(sooner, ann)
        self.assertEqual(self.mine(ann), [
            {"id": sooner, "title": "Sooner", "starts_at": START, "meeting_point": "Church",
             "date": "2027-05-01", "room": None, "status": "waiting", "position": 1},
            {"id": later, "title": "Later", "starts_at": "2027-06-01T08:00:00Z", "meeting_point": "",
             "date": "2027-06-01", "room": None, "status": "going"},
        ])

    def test_offered_keeps_position(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.trip(places=1)
        for member in (ann, bob, cat):
            self.join(trip, member)
        self.at(LATE)
        self.leave(trip, ann)
        for member, position in ((bob, 1), (cat, 2)):
            (entry,) = self.mine(member)
            self.assertEqual((entry["status"], entry["position"]), ("offered", position))
        self.ok("POST", f"/trips/{trip}/accept", who=cat)
        self.assertEqual(self.mine(cat)[0]["status"], "going")
        self.assertEqual(self.mine(bob)[0]["status"], "waiting")

    def test_leaves_out_dropped_cancelled_and_started(self):
        (ann,) = self.members("Ann Lee")
        dropped, cancelled, started = self.trip(), self.trip(), self.trip()
        for trip in (dropped, cancelled, started):
            self.join(trip, ann)
        self.leave(dropped, ann)
        self.ok("POST", f"/trips/{cancelled}/cancel")
        self.assertEqual([t["id"] for t in self.mine(ann)], [started])
        self.at(START)
        self.assertEqual(self.mine(ann), [])
        self.at(AFTER)
        self.assertEqual(self.mine(ann), [])

    def test_date_is_on_the_members_calendar(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=bob)
        trip = self.trip(starts_at="2027-05-31T23:30:00Z")  # already 1 June in London
        self.join(trip, ann)
        self.join(trip, bob)
        self.assertEqual(self.mine(ann)[0]["date"], "2027-06-01")
        self.assertEqual(self.mine(bob)[0]["date"], "2027-06-01")
        self.ok("PATCH", "/me", {"timezone": "America/New_York"}, who=bob)
        self.assertEqual(self.mine(bob)[0]["date"], "2027-05-31")
        self.assertEqual(self.on(bob, "2027-05-31"), [trip])
        self.assertEqual(self.on(bob, "2027-06-01"), [])

    def on(self, member, date):
        return [t["id"] for t in self.ok("GET", f"/me/trips?date={date}", who=member)["trips"]]

    def test_filtered_by_date(self):
        (ann,) = self.members("Ann Lee")
        first, other = self.trip(), self.trip(starts_at="2027-06-01T08:00:00Z")
        second = self.trip(starts_at="2027-05-01T07:00:00Z")
        for trip in (first, other, second):
            self.join(trip, ann)
        self.assertEqual(self.on(ann, "2027-05-01"), [second, first])
        self.assertEqual(self.on(ann, "2027-07-01"), [])

    def test_bad_date_refused(self):
        (ann,) = self.members("Ann Lee")
        for value in ("", "tomorrow", "2027-02-30", "20270501", "2027-5-1", "2027-05-01T08:00:00Z"):
            self.assertIn("2027-05-01", self.refused(400, "GET", f"/me/trips?date={value}", who=ann))
        self.refused(401, "GET", "/me/trips?date=tomorrow", who=None)

    def test_room_as_the_cabins_view_shows_it(self):
        (ann,) = self.members("Ann Lee")
        trip = self.trip()
        self.ok("PUT", f"/trips/{trip}/rooms", {"rooms": [{"name": "Loft", "beds": 4}]})
        self.join(trip, ann)
        self.join(trip, 1)
        self.assertEqual(self.mine(ann)[0]["room"], "Loft")
        self.ok("POST", f"/trips/{trip}/cabins/hold")
        self.assertIsNone(self.mine(ann)[0]["room"])
        self.assertEqual(self.mine(1)[0]["room"], "Loft")  # organisers see a held plan
        self.ok("POST", f"/trips/{trip}/cabins/release")
        self.assertEqual(self.mine(ann)[0]["room"], "Loft")

    def test_needs_login(self):
        self.refused(401, "GET", "/me/trips", who=None)


if __name__ == "__main__":
    unittest.main()
