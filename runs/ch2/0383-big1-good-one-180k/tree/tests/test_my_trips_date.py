"""The date and room on a member's own trips, and the date filter."""

from support import ClubTest


class MyTripsDateTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.may = self.trip(starts_at="2027-05-01T08:00:00Z", title="May")
        self.june = self.trip(starts_at="2027-06-12T08:00:00Z", title="June")
        self.also_may = self.trip(starts_at="2027-05-01T15:00:00Z", title="Also May")
        for trip in (self.may, self.june, self.also_may):
            self.join(trip, self.ann)

    def mine(self, who, query=""):
        return self.ok("GET", "/me/trips" + query, who=who)["trips"]

    def test_date_and_null_room(self):
        self.assertEqual([(t["title"], t["date"], t["room"]) for t in self.mine(self.ann)],
                         [("May", "2027-05-01", None), ("Also May", "2027-05-01", None), ("June", "2027-06-12", None)])

    def test_room_matches_cabins_view(self):
        self.ok("PUT", f"/trips/{self.may}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.assertEqual(self.mine(self.ann)[0]["room"], "Oak")
        self.assertEqual(self.ok("GET", f"/trips/{self.may}/cabins", who=self.ann)["room"], "Oak")
        self.ok("POST", f"/trips/{self.may}/cabins/hold")
        self.assertIsNone(self.mine(self.ann)[0]["room"])
        self.ok("POST", f"/trips/{self.may}/cabins/release")
        self.assertEqual(self.mine(self.ann)[0]["room"], "Oak")

    def test_waiting_member_has_no_room(self):
        full = self.trip(places=1, starts_at="2027-07-01T08:00:00Z")
        self.join(full, self.ann)
        self.join(full, self.bob)
        self.assertEqual([(t["status"], t["room"]) for t in self.mine(self.bob)], [("waiting", None)])

    def test_filter(self):
        self.assertEqual([t["title"] for t in self.mine(self.ann, "?date=2027-05-01")], ["May", "Also May"])
        self.assertEqual([t["title"] for t in self.mine(self.ann, "?date=2027-06-12")], ["June"])
        self.assertEqual(self.mine(self.ann, "?date=2027-06-13"), [])
        self.assertEqual(len(self.mine(self.ann, "")), 3)

    def test_bad_date_is_refused(self):
        for bad in ["?date=", "?date=tomorrow", "?date=2027-02-30", "?date=1/5/2027", "?date=2027-5-1"]:
            with self.subTest(bad=bad):
                status, reply = self.call("GET", "/me/trips" + bad, who=self.ann)[:2]
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])

    def test_date_is_the_members_own_day(self):
        late = self.trip(starts_at="2027-08-01T20:00:00Z", title="Late")
        self.join(late, self.ann)
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        entry = [t for t in self.mine(self.ann) if t["title"] == "Late"][0]
        self.assertEqual(entry["date"], "2027-08-02")
        self.assertEqual([t["title"] for t in self.mine(self.ann, "?date=2027-08-02")], ["Late"])
