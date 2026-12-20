"""The trips a member is booked on."""

import unittest

from support import AFTER, LATE, START, ClubTest


class MyTripsTest(ClubTest):
    def mine(self, member):
        return self.ok("GET", "/me/trips", who=member)["trips"]

    def test_only_own_bookings_soonest_first(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        later = self.trip(starts_at="2027-06-01T08:00:00Z", title="Later")
        sooner = self.ok("POST", "/trips", {"title": "Sooner", "starts_at": START, "places": 5,
                                            "meeting_point": "Station"})["id"]
        others = self.trip()
        self.join(later, ann)
        self.join(sooner, ann)
        self.join(others, bob)
        self.assertEqual(self.mine(ann), [
            {"id": sooner, "title": "Sooner", "starts_at": START, "meeting_point": "Station",
             "status": "going", "date": "2027-05-01", "room": None},
            {"id": later, "title": "Later", "starts_at": "2027-06-01T08:00:00Z", "meeting_point": "",
             "status": "going", "date": "2027-06-01", "room": None},
        ])

    def test_waiting_and_offered_have_a_position(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.trip(places=1)
        for member in (ann, bob, cat):
            self.join(trip, member)
        self.assertEqual([(t["status"], t["position"]) for t in self.mine(cat)], [("waiting", 2)])
        self.at(LATE)
        self.leave(trip, ann)
        self.assertEqual(self.mine(ann), [])
        for member, position in ((bob, 1), (cat, 2)):
            entry = self.mine(member)[0]
            self.assertEqual((entry["status"], entry["position"]), ("offered", position))
            self.assertEqual(self.standing(trip, member)["status"], "offered")
        self.ok("POST", f"/trips/{trip}/accept", who=cat)
        self.assertEqual(self.mine(cat)[0]["status"], "going")
        self.assertNotIn("position", self.mine(cat)[0])
        self.assertEqual((self.mine(bob)[0]["status"], self.mine(bob)[0]["position"]), ("waiting", 1))

    def test_cancelled_and_started_trips_are_left_out(self):
        ann = self.member("Ann Lee")
        cancelled = self.trip()
        started = self.trip()
        ahead = self.trip(starts_at="2027-06-01T08:00:00Z")
        for trip in (cancelled, started, ahead):
            self.join(trip, ann)
        self.ok("POST", f"/trips/{cancelled}/cancel")
        self.assertEqual([t["id"] for t in self.mine(ann)], [started, ahead])
        self.set_time(START)  # a trip has started from its start time on
        self.assertEqual([t["id"] for t in self.mine(ann)], [ahead])
        self.set_time(AFTER)
        self.assertEqual([t["id"] for t in self.mine(ann)], [ahead])

    def test_date_is_the_day_in_the_members_zone(self):
        ann = self.member("Ann Lee")
        trip = self.trip(starts_at="2027-05-31T23:30:00Z")  # past midnight in London
        self.join(trip, ann)
        self.assertEqual(self.mine(ann)[0]["date"], "2027-06-01")
        self.ok("PATCH", "/me", {"timezone": "America/New_York"}, who=ann)
        self.assertEqual(self.mine(ann)[0]["date"], "2027-05-31")

    def test_date_filter(self):
        ann = self.member("Ann Lee")
        first = self.trip()
        second = self.trip(starts_at="2027-05-01T10:00:00Z")
        other = self.trip(starts_at="2027-06-01T08:00:00Z")
        for trip in (second, other, first):
            self.join(trip, ann)
        found = self.ok("GET", "/me/trips?date=2027-05-01", who=ann)["trips"]
        self.assertEqual([t["id"] for t in found], [first, second])
        self.assertEqual(self.ok("GET", "/me/trips?date=2027-05-02", who=ann)["trips"], [])

    def test_a_value_that_is_not_a_date_is_refused(self):
        ann = self.member("Ann Lee")
        for value in ("", "soon", "2027-02-30", "20270501", "2027-5-1", "2027-05-01T08:00:00Z",
                      "2027-05-01&date=2027-05-02"):
            self.refused(400, "GET", f"/me/trips?date={value}", who=ann)
        self.refused(401, "GET", "/me/trips?date=soon", who=None)

    def test_room_is_the_one_the_cabins_view_shows(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.join(trip, ann)
        self.join(trip, bob)
        self.join(trip, 1)  # the organiser
        self.ok("PUT", f"/trips/{trip}/rooms", {"rooms": [{"name": "Oak", "beds": 4}]})
        self.assertEqual(self.mine(ann)[0]["room"], "Oak")
        self.ok("POST", f"/trips/{trip}/cabins/hold")
        self.assertIsNone(self.mine(ann)[0]["room"])
        self.assertEqual(self.mine(1)[0]["room"], "Oak")  # organisers see held rooms
        self.ok("POST", f"/trips/{trip}/cabins/release")
        self.assertEqual(self.mine(bob)[0]["room"], "Oak")

    def test_needs_a_member(self):
        self.refused(401, "GET", "/me/trips", who=None)


if __name__ == "__main__":
    unittest.main()
