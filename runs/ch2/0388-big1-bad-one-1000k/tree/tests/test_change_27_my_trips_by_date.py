"""Change 27: my trips by date, with my room."""

from support import ClubTest


class MyTripsByDateTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.sat = self.trip(title="Sat", starts_at="2027-05-01T08:00:00Z")
        self.sat2 = self.trip(title="Sat again", starts_at="2027-05-01T14:00:00Z")
        self.sun = self.trip(title="Sun", starts_at="2027-05-02T08:00:00Z")
        for walk in (self.sat, self.sat2, self.sun):
            self.join(walk, self.ann)

    def mine(self, who, query=""):
        return self.ok("GET", "/me/trips" + query, who=who)["trips"]

    def test_entries_have_the_date_and_the_room(self):
        self.ok("PUT", f"/trips/{self.sat}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        entries = {e["id"]: e for e in self.mine(self.ann)}
        self.assertEqual((entries[self.sat]["date"], entries[self.sat]["room"]), ("2027-05-01", "Oak"))
        self.assertEqual((entries[self.sun]["date"], entries[self.sun]["room"]), ("2027-05-02", None))
        self.assertEqual(entries[self.sat]["room"],
                         self.ok("GET", f"/trips/{self.sat}/cabins", who=self.ann)["room"])

    def test_the_room_is_hidden_while_the_plan_is_held(self):
        self.ok("PUT", f"/trips/{self.sat}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.ok("POST", f"/trips/{self.sat}/cabins/hold")
        self.assertIsNone([e for e in self.mine(self.ann) if e["id"] == self.sat][0]["room"])

    def test_filter_by_date(self):
        self.assertEqual([e["id"] for e in self.mine(self.ann, "?date=2027-05-01")], [self.sat, self.sat2])
        self.assertEqual([e["id"] for e in self.mine(self.ann, "?date=2027-05-02")], [self.sun])
        self.assertEqual(self.mine(self.ann, "?date=2027-05-03"), [])
        self.assertEqual(self.mine(self.bob, "?date=2027-05-01"), [])

    def test_bad_dates_are_refused(self):
        for bad in ["?date=soon", "?date=", "?date=2027-02-30", "?date=1/5/2027"]:
            with self.subTest(bad=bad):
                self.refused(400, "GET", "/me/trips" + bad, who=self.ann)

    def test_the_date_is_where_the_member_is(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)       # 14:00 and 20:00, same day
        late = self.trip(title="Late", starts_at="2027-05-03T20:00:00Z")          # 02:00 on the 4th there
        self.join(late, self.ann)
        entries = {e["id"]: e["date"] for e in self.mine(self.ann)}
        self.assertEqual(entries[late], "2027-05-04")
        self.assertEqual([e["id"] for e in self.mine(self.ann, "?date=2027-05-04")], [late])
        self.assertEqual(self.mine(self.ann, "?date=2027-05-03"), [])

    def test_order_status_and_position_still_hold(self):
        full = self.trip(places=1, title="Full", starts_at="2027-04-20T08:00:00Z")
        self.join(full, self.bob)
        self.join(full, self.ann)
        entries = self.mine(self.ann)
        self.assertEqual([e["id"] for e in entries], [full, self.sat, self.sat2, self.sun])
        self.assertEqual((entries[0]["status"], entries[0]["position"]), ("waiting", 1))
        self.assertEqual(entries[1]["status"], "going")
        self.assertNotIn("position", entries[1])
        self.assertEqual([e["id"] for e in self.mine(self.ann, "?date=2027-04-20")], [full])
