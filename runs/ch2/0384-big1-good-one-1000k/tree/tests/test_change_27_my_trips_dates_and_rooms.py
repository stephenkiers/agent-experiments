"""Change 27: my trips by date, with my room."""

from support import ClubTest


class MyTripsDatesTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.first = self.trip(starts_at="2027-05-01T08:00:00Z", title="First")
        self.second = self.trip(starts_at="2027-05-02T08:00:00Z", title="Second")
        self.third = self.trip(starts_at="2027-05-02T09:00:00Z", title="Third", places=1)
        for walk in (self.first, self.second, self.third):
            self.join(walk, self.ann)
        self.join(self.third, self.bob)

    def mine(self, who, query=""):
        return self.ok("GET", "/me/trips" + query, who=who)["trips"]

    def test_entries_have_date_and_room(self):
        self.ok("PUT", f"/trips/{self.first}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        entries = self.mine(self.ann)
        self.assertEqual([(e["id"], e["date"], e["room"]) for e in entries],
                         [(self.first, "2027-05-01", "Oak"), (self.second, "2027-05-02", None),
                          (self.third, "2027-05-02", None)])
        bob = self.mine(self.bob)[0]
        self.assertEqual((bob["status"], bob["position"], bob["room"]), ("waiting", 1, None))

    def test_the_date_is_where_the_member_is(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.ann)  # twelve hours ahead
        self.assertEqual([e["date"] for e in self.mine(self.ann)], ["2027-05-01", "2027-05-02", "2027-05-02"])
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.ann)
        self.ok("PATCH", f"/trips/{self.second}", {"starts_at": "2027-05-02T03:00:00Z"})
        self.assertEqual([e["date"] for e in self.mine(self.ann)], ["2027-05-01", "2027-05-01", "2027-05-02"])
        self.assertEqual([e["id"] for e in self.mine(self.ann, "?date=2027-05-01")], [self.first, self.second])

    def test_filter_by_date(self):
        self.assertEqual([e["id"] for e in self.mine(self.ann, "?date=2027-05-02")], [self.second, self.third])
        self.assertEqual(self.mine(self.ann, "?date=2027-05-03"), [])
        self.assertEqual([e["id"] for e in self.mine(self.bob, "?date=2027-05-02")], [self.third])
        for bad in ["?date=", "?date=soon", "?date=2027-02-30", "?date=2027-5-2"]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "GET", "/me/trips" + bad, who=self.ann))

    def test_a_held_plan_hides_the_room(self):
        self.ok("PUT", f"/trips/{self.first}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.ok("POST", f"/trips/{self.first}/cabins/hold")
        self.assertIsNone(self.mine(self.ann)[0]["room"])
        self.ok("POST", f"/trips/{self.first}/cabins/release")
        self.assertEqual(self.mine(self.ann)[0]["room"], "Oak")
