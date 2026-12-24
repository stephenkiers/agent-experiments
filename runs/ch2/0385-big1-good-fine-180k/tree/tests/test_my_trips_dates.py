from support import ClubTest


class MyTripsDateTest(ClubTest):
    def mine(self, who, query=""):
        return self.ok("GET", "/me/trips" + query, who=who)["trips"]

    def test_date_and_room(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(starts_at="2027-05-01T08:00:00Z")
        other = self.trip(starts_at="2027-05-02T08:00:00Z", title="Other")
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.join(walk, ann)
        self.join(other, ann)
        first, second = self.mine(ann)
        self.assertEqual((first["date"], first["room"]), ("2027-05-01", "Oak"))
        self.assertEqual((second["date"], second["room"]), ("2027-05-02", None))
        self.ok("POST", f"/trips/{walk}/cabins/hold")
        self.assertIsNone(self.mine(ann)[0]["room"])
        self.assertEqual(self.mine(bob), [])

    def test_date_is_in_the_members_zone(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        walk = self.trip(starts_at="2027-05-01T20:00:00Z")
        self.join(walk, ann)
        self.assertEqual(self.mine(ann)[0]["date"], "2027-05-02")
        self.assertEqual([t["id"] for t in self.mine(ann, "?date=2027-05-02")], [walk])
        self.assertEqual(self.mine(ann, "?date=2027-05-01"), [])

    def test_filter_by_date_keeps_order_and_fields(self):
        ann = self.member("Ann Lee")
        b = self.trip(starts_at="2027-05-01T10:00:00Z", title="B")
        a = self.trip(starts_at="2027-05-01T08:00:00Z", title="A")
        c = self.trip(starts_at="2027-05-03T08:00:00Z", title="C")
        for t in (a, b, c):
            self.join(t, ann)
        got = self.mine(ann, "?date=2027-05-01")
        self.assertEqual([t["title"] for t in got], ["A", "B"])
        self.assertEqual(got[0]["status"], "going")
        self.assertEqual(self.mine(ann, "?date=2027-05-09"), [])

    def test_bad_date_is_refused(self):
        ann = self.member("Ann Lee")
        for bad in ("tomorrow", "2027-13-01", "2027-02-30", "20270501", "2027-5-1", ""):
            message = self.refused(400, "GET", f"/me/trips?date={bad}", who=ann)
            self.assertTrue(message)
