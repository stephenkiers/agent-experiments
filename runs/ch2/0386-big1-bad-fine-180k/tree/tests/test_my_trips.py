from support import ClubTest, LATE


class MyTripsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")

    def mine(self, who):
        return self.ok("GET", "/me/trips", who=who)["trips"]

    def test_empty_when_nothing_booked(self):
        self.trip()
        self.assertEqual(self.mine(self.ann), [])

    def test_needs_a_login(self):
        self.refused(401, "GET", "/me/trips", who=None)

    def test_going_entry_has_fields_and_no_position(self):
        walk = self.trip()
        self.join(walk, self.ann)
        entry = self.mine(self.ann)[0]
        self.assertEqual(entry["id"], walk)
        self.assertEqual(entry["title"], "Peak walk")
        self.assertEqual(entry["status"], "going")
        self.assertEqual(set(entry), {"id", "title", "starts_at", "meeting_point", "status", "date", "room"})
        self.assertEqual(self.mine(self.bob), [])

    def test_waiting_has_position(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.join(walk, self.cat)
        self.assertEqual(self.mine(self.cat)[0]["status"], "waiting")
        self.assertEqual(self.mine(self.cat)[0]["position"], 2)
        self.assertEqual(self.mine(self.bob)[0]["position"], 1)

    def test_offered_matches_trip_view(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.at(LATE)
        self.leave(walk, self.ann)
        entry = self.mine(self.bob)[0]
        self.assertEqual(entry["status"], "offered")
        self.assertEqual(entry["position"], 1)
        self.assertEqual(entry["status"], self.standing(walk, self.bob)["status"])

    def test_soonest_first_and_excludes_cancelled_and_started(self):
        late = self.trip(starts_at="2027-06-01T08:00:00Z", title="Late")
        soon = self.trip(title="Soon")
        gone = self.trip(starts_at="2027-05-10T08:00:00Z", title="Cancelled")
        past = self.trip(starts_at="2027-04-01T13:00:00Z", title="Past")
        for t in (late, soon, gone, past):
            self.join(t, self.ann)
        self.ok("POST", f"/trips/{gone}/cancel")
        self.assertEqual([e["title"] for e in self.mine(self.ann)], ["Past", "Soon", "Late"])
        self.set_time("2027-04-01T14:00:00Z")
        self.assertEqual([e["title"] for e in self.mine(self.ann)], ["Soon", "Late"])

    def test_dropped_trip_disappears(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.leave(walk, self.ann)
        self.assertEqual(self.mine(self.ann), [])

    # ----- change 27: date and room --------------------------------------------------------------

    def test_date_is_the_start_day_in_the_club_zone_and_room_is_null_without_one(self):
        walk = self.trip(starts_at="2027-05-01T23:30:00Z")  # 00:30 on the 2nd in London
        self.join(walk, self.ann)
        entry = self.mine(self.ann)[0]
        self.assertEqual(entry["date"], "2027-05-02")
        self.assertIsNone(entry["room"])

    def test_date_follows_the_members_own_zone(self):
        walk = self.trip(starts_at="2027-05-01T23:30:00Z")
        self.join(walk, self.ann)
        self.ok("PATCH", "/me", {"timezone": "America/New_York"}, who=self.ann)
        self.assertEqual(self.mine(self.ann)[0]["date"], "2027-05-01")

    def test_room_matches_the_cabins_view(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.ok("POST", f"/trips/{walk}/cabins/place", {"member_id": self.ann, "room": "Oak"})
        self.assertEqual(self.mine(self.ann)[0]["room"], "Oak")
        self.assertEqual(self.ok("GET", f"/trips/{walk}/cabins", who=self.ann)["room"], "Oak")
        self.ok("POST", f"/trips/{walk}/cabins/hold")
        self.assertIsNone(self.mine(self.ann)[0]["room"])

    def test_date_filter(self):
        a = self.trip(starts_at="2027-06-01T08:00:00Z", title="A")
        b = self.trip(starts_at="2027-06-01T10:00:00Z", title="B")
        c = self.trip(starts_at="2027-06-02T08:00:00Z", title="C")
        for t in (a, b, c):
            self.join(t, self.ann)
        got = self.ok("GET", "/me/trips?date=2027-06-01", who=self.ann)["trips"]
        self.assertEqual([e["id"] for e in got], [a, b])
        self.assertEqual(self.ok("GET", "/me/trips?date=2027-07-01", who=self.ann)["trips"], [])
        self.assertEqual(len(self.mine(self.ann)), 3)

    def test_bad_date_is_refused(self):
        for bad in ("tomorrow", "2027-13-01", "2027-6-1", "20270601"):
            message = self.refused(400, "GET", f"/me/trips?date={bad}", who=self.ann)
            self.assertTrue(message)
