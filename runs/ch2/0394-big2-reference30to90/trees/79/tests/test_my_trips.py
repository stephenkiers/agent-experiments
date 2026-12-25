"""`GET /me/trips`: the trips a member is booked on."""

import unittest

from support import LATE, START, ClubTest


class MyTripsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def mine(self, member):
        return self.ok("GET", "/me/trips", who=member)["trips"]

    def test_an_entry_for_going_and_for_waiting(self):
        walk = self.trip(places=1)
        self.ok("PATCH", f"/trips/{walk}", {"meeting_point": "Station"})
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.join(walk, self.cat)
        entry = {"id": walk, "title": "Peak walk", "starts_at": START, "meeting_point": "Station",
                 "grade": None, "distance_km": None, "date": "2027-05-01", "days": 1, "last_day": "2027-05-01",
                 "room": None, "bed": True,
                 "deposit_missing_pence": 0, "short_by": None, "away": False}
        self.assertEqual(self.mine(self.ann), [{**entry, "status": "going"}])
        self.assertEqual(self.mine(self.bob), [{**entry, "status": "waiting", "position": 1}])
        self.assertEqual(self.mine(self.cat), [{**entry, "status": "waiting", "position": 2}])

    def test_an_offered_place_has_its_position_until_accepted(self):
        walk = self.trip(places=1)
        for member in (self.ann, self.bob, self.cat):
            self.join(walk, member)
        self.at(LATE)
        self.leave(walk, self.ann)
        entry = self.mine(self.cat)[0]
        self.assertEqual((entry["status"], entry["position"]), ("offered", 2))
        self.ok("POST", f"/trips/{walk}/accept", {}, who=self.cat)
        self.assertEqual(self.mine(self.cat)[0]["status"], "going")
        self.assertNotIn("position", self.mine(self.cat)[0])
        self.assertEqual(self.mine(self.bob)[0]["status"], "waiting")

    def test_only_booked_trips_still_to_come_soonest_first(self):
        later = self.trip(starts_at="2027-06-01T08:00:00Z")
        soon = self.trip(starts_at=START)
        cancelled = self.trip()
        dropped = self.trip()
        self.trip()  # never booked
        for trip in (later, soon, cancelled, dropped):
            self.join(trip, self.ann)
        self.ok("POST", f"/trips/{cancelled}/cancel", {})
        self.leave(dropped, self.ann)
        self.assertEqual([t["id"] for t in self.mine(self.ann)], [soon, later])
        self.assertEqual(self.mine(self.bob), [])
        self.set_time(START)
        self.assertEqual([t["id"] for t in self.mine(self.ann)], [later])

    def test_date_is_on_the_members_calendar_and_can_be_asked_for(self):
        late = self.trip(starts_at="2027-05-01T23:30:00Z")  # already 2 May in London
        other = self.trip(starts_at="2027-06-01T08:00:00Z")
        for trip in (late, other):
            self.join(trip, self.ann)
            self.join(trip, self.bob)
        self.ok("PATCH", "/me", {"timezone": "America/New_York"}, who=self.bob)

        def on(day, member):
            return [t["id"] for t in self.ok("GET", f"/me/trips?date={day}", who=member)["trips"]]

        self.assertEqual(self.mine(self.ann)[0]["date"], "2027-05-02")
        self.assertEqual(self.mine(self.bob)[0]["date"], "2027-05-01")
        self.assertEqual(on("2027-05-02", self.ann), [late])
        self.assertEqual(on("2027-05-01", self.ann), [])
        self.assertEqual(on("2027-05-01", self.bob), [late])

    def test_a_value_that_is_not_a_date_is_refused(self):
        for value in ("", "tomorrow", "2027-02-30", "20270501", "2027-W17-6", "2027-5-1",
                      "2027-05-01T08:00:00Z", "2027-05-01&date=2027-05-02"):
            with self.subTest(value=value):
                self.assertIn("YYYY-MM-DD", self.refused(400, "GET", f"/me/trips?date={value}", who=self.ann))
        self.refused(401, "GET", "/me/trips?date=tomorrow", who=None)

    def test_room_is_what_the_cabins_view_shows(self):
        walk = self.trip()
        boss_room = lambda: self.mine(1)[0]["room"]
        self.join(walk, 1)
        self.join(walk, self.ann)
        self.assertIsNone(self.mine(self.ann)[0]["room"])
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Loft", "beds": 4}]})
        self.assertEqual(self.mine(self.ann)[0]["room"], "Loft")
        self.ok("POST", f"/trips/{walk}/cabins/hold", {})
        self.assertIsNone(self.mine(self.ann)[0]["room"])
        self.assertEqual(boss_room(), "Loft")  # organisers see a held plan
        self.ok("POST", f"/trips/{walk}/cabins/release", {})
        self.assertEqual(self.mine(self.ann)[0]["room"], "Loft")

    def test_nobody_is_refused(self):
        self.refused(401, "GET", "/me/trips", who=None)


if __name__ == "__main__":
    unittest.main()
