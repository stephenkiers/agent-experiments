from support import ClubTest


class MyTripsByDate(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.a = self.trip(starts_at="2027-05-01T08:00:00Z", title="A")
        self.b = self.trip(starts_at="2027-05-01T20:00:00Z", title="B")
        self.c = self.trip(starts_at="2027-05-03T08:00:00Z", title="C")
        for t in (self.a, self.b, self.c):
            self.join(t, self.ann)

    def mine(self, query="", who=None):
        return self.ok("GET", "/me/trips" + query, who=who or self.ann)["trips"]

    def test_date_and_filter(self):
        got = self.mine()
        self.assertEqual([(e["id"], e["date"], e["room"]) for e in got],
                         [(self.a, "2027-05-01", None), (self.b, "2027-05-01", None), (self.c, "2027-05-03", None)])
        self.assertEqual([e["id"] for e in self.mine("?date=2027-05-01")], [self.a, self.b])
        self.assertEqual([e["id"] for e in self.mine("?date=2027-05-03")], [self.c])
        self.assertEqual(self.mine("?date=2027-05-02"), [])
        for bad in ("tomorrow", "2027-5-1", "2027-02-30", ""):
            if bad:
                self.refused(400, "GET", f"/me/trips?date={bad}", who=self.ann)

    def test_date_in_own_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.ann)
        # 20:00Z on 1 May is 08:00 on 2 May in Auckland
        self.assertEqual([(e["id"], e["date"]) for e in self.mine()],
                         [(self.a, "2027-05-01"), (self.b, "2027-05-02"), (self.c, "2027-05-03")])
        self.assertEqual([e["id"] for e in self.mine("?date=2027-05-02")], [self.b])

    def test_room(self):
        self.ok("PUT", f"/trips/{self.a}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.assertEqual(self.mine()[0]["room"], "Oak")
        self.assertEqual(self.mine()[0]["room"], self.ok("GET", f"/trips/{self.a}/cabins", who=self.ann)["room"])
        self.ok("POST", f"/trips/{self.a}/cabins/hold", {})
        self.assertIsNone(self.mine()[0]["room"])
        self.ok("POST", f"/trips/{self.a}/cabins/release", {})
        self.leave(self.a, self.ann)
        self.assertEqual([e["id"] for e in self.mine()], [self.b, self.c])
