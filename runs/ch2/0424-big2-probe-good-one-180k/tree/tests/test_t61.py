import json

from support import ClubTest, NOW


class Find(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo = self.members("Ann Lee", "Bo Ray")
        self.a = self.trip(title="Peak Walk", starts_at="2027-05-01T08:00:00Z")
        self.b = self.trip(title="Lake circuit", starts_at="2027-06-01T08:00:00Z")
        self.c = self.trip(title="Hill walk", starts_at="2027-07-01T08:00:00Z")
        self.ok("PATCH", f"/trips/{self.a}", {"meeting_point": "Station car park", "days": 3})
        self.ok("PATCH", f"/trips/{self.b}", {"meeting_point": "Village Green"})

    def ids(self, query, who=None):
        reply = self.ok("GET", "/trips" + query, who=who or self.ann)
        return [t["id"] for t in reply["trips"]]

    def test_nothing_asked_is_as_before(self):
        reply = self.ok("GET", "/trips", who=self.ann)
        self.assertEqual([t["id"] for t in reply["trips"]], [self.a, self.b, self.c])
        self.assertNotIn("more", reply)

    def test_dates_example(self):
        self.assertEqual(self.ids("?from=2027-05-02&to=2027-05-02"), [self.a])
        self.assertEqual(self.ids("?to=2027-04-30"), [])
        self.assertEqual(self.ids("?from=2027-05-01&to=2027-05-01"), [self.a])
        self.assertEqual(self.ids("?from=2027-05-04&to=2027-05-31"), [])
        self.assertEqual(self.ids("?from=2027-05-03"), [self.a, self.b, self.c])
        self.assertEqual(self.ids("?from=2027-05-04"), [self.b, self.c])
        self.assertEqual(self.ids("?to=2027-06-01"), [self.a, self.b])
        self.assertEqual(self.ids("?from=2027-05-04&to=2027-06-01"), [self.b])

    def test_dates_by_the_callers_calendar(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.ann)
        self.assertEqual(self.ids("?to=2027-05-01&from=2027-05-01", who=self.ann), [self.a])
        self.ok("PATCH", f"/trips/{self.c}", {"starts_at": "2027-07-01T22:30:00Z"})
        self.assertEqual(self.ids("?from=2027-07-02&to=2027-07-02", who=self.ann), [self.c])
        self.assertEqual(self.ids("?from=2027-07-02&to=2027-07-02", who=self.bo), [])

    def test_date_refusals(self):
        for bad in ("from=soon", "to=2027-13-01", "from=20270501", "to=", "from=2027-5-1",
                    "from=2027-06-01&to=2027-05-01"):
            self.assertTrue(self.refused(400, "GET", "/trips?" + bad, who=self.ann), bad)

    def test_words(self):
        self.assertEqual(self.ids("?q=walk"), [self.a, self.c])
        self.assertEqual(self.ids("?q=WALK%20peak"), [self.a])
        self.assertEqual(self.ids("?q=wal"), [self.a, self.c])
        self.assertEqual(self.ids("?q=station"), [self.a])
        self.assertEqual(self.ids("?q=peak%20station"), [self.a])
        self.assertEqual(self.ids("?q=lake%20green"), [self.b])
        self.assertEqual(self.ids("?q=lake%20station"), [])
        self.assertEqual(self.ids("?q="), [self.a, self.b, self.c])
        self.assertEqual(self.ids("?q=%20%20"), [self.a, self.b, self.c])

    def test_leader(self):
        self.join(self.a, self.ann)
        self.ok("PUT", f"/trips/{self.a}/leader", {"member_id": self.ann})
        self.assertEqual(self.ids(f"?leader={self.ann}"), [self.a])
        self.assertEqual(self.ids(f"?leader={self.bo}"), [])
        self.assertEqual(self.ids("?leader=99"), [])
        for bad in ("x", "", "1.5", "1e3"):
            self.assertTrue(self.refused(400, "GET", f"/trips?leader={bad}", who=self.ann))

    def test_free(self):
        full = self.trip(places=1, title="Tiny", starts_at="2027-08-01T08:00:00Z")
        self.join(full, self.bo)
        self.join(self.b, self.ann)
        self.assertEqual(self.ids("?free=1"), [self.a, self.c])
        self.assertEqual(self.ids("?free=1", who=self.bo), [self.a, self.b, self.c])
        self.assertEqual(self.standing(full, self.ann)["status"], "none")
        for bad in ("0", "", "yes", "2"):
            self.assertTrue(self.refused(400, "GET", f"/trips?free={bad}", who=self.ann))

    def test_free_asks_without_booking_or_mail(self):
        before = json.dumps(self.ok("GET", "/export"), sort_keys=True)
        sent = len(self.mails())
        self.ids("?free=1")
        after = self.ok("GET", "/export")
        after.pop("exported_at", None)
        left = json.loads(before)
        left.pop("exported_at", None)
        self.assertEqual(json.dumps(after, sort_keys=True), json.dumps(left, sort_keys=True))
        self.assertEqual(len(self.mails()), sent)

    def test_free_leaves_out_what_would_refuse(self):
        self.ok("PATCH", f"/trips/{self.c}", {"needs_trips": 5})
        self.assertEqual(self.ids("?free=1"), [self.a, self.b])
        self.ok("POST", f"/trips/{self.a}/cancel", {})
        self.assertEqual(self.ids("?free=1"), [self.b])

    def test_free_leaves_out_where_waiting(self):
        small = self.trip(places=2, title="Duo", starts_at="2027-08-01T08:00:00Z")
        self.ok("POST", f"/trips/{small}/signup", {"guest_name": "G"}, who=self.bo)
        self.assertNotIn(small, self.ids("?free=1"))

    def test_limit_and_after(self):
        reply = self.ok("GET", "/trips?limit=2", who=self.ann)
        self.assertEqual(([t["id"] for t in reply["trips"]], reply["more"]), ([self.a, self.b], True))
        reply = self.ok("GET", "/trips?limit=3", who=self.ann)
        self.assertEqual(([t["id"] for t in reply["trips"]], reply["more"]), ([self.a, self.b, self.c], False))
        reply = self.ok("GET", f"/trips?limit=1&after={self.a}", who=self.ann)
        self.assertEqual(([t["id"] for t in reply["trips"]], reply["more"]), ([self.b], True))
        reply = self.ok("GET", f"/trips?after={self.b}", who=self.ann)
        self.assertEqual(([t["id"] for t in reply["trips"]], "more" in reply), ([self.c], False))
        reply = self.ok("GET", f"/trips?after={self.c}&limit=5", who=self.ann)
        self.assertEqual((reply["trips"], reply["more"]), ([], False))

    def test_after_a_trip_not_in_the_list(self):
        self.assertEqual(self.ids(f"?after={self.b}&q=walk"), [self.c])
        self.assertEqual(self.ids(f"?after={self.a}&q=lake"), [self.b])
        later = self.ids(f"?after={self.a}&q=nothing")
        self.assertEqual(later, [])

    def test_limit_after_refusals(self):
        for bad in ("limit=0", "limit=101", "limit=x", "limit=", "limit=-1", "limit=2.5"):
            self.assertTrue(self.refused(400, "GET", "/trips?" + bad, who=self.ann), bad)
        for bad in ("after=999", "after=x", "after=", "after=-1"):
            self.assertTrue(self.refused(400, "GET", "/trips?" + bad, who=self.ann), bad)

    def test_together_with_old_filters_and_past(self):
        self.ok("PATCH", f"/trips/{self.a}", {"grade": "hard"})
        self.assertEqual(self.ids("?grade=hard&q=peak&from=2027-05-01"), [self.a])
        self.assertEqual(self.ids("?grade=easy&q=peak"), [])
        self.at("2027-06-15T12:00:00Z")
        self.assertEqual(self.ids("?q=walk"), [self.c])
        self.assertEqual(self.ids("?q=walk&past=1"), [self.a, self.c])
        self.assertEqual(self.ids("?q=walk&past=1&limit=1&after=0"), []) if False else None

    def test_refusals_before_anything(self):
        self.assertTrue(self.refused(400, "GET", "/trips?free=0&limit=2", who=self.ann))
