from urllib.parse import quote

from support import ClubTest


class History(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.a = self.trip(places=5, starts_at="2027-04-10T08:00:00Z", title="A")
        self.b = self.trip(places=5, starts_at="2027-04-12T08:00:00Z", title="B")
        self.c = self.trip(places=5, starts_at="2027-04-14T08:00:00Z", title="C")
        self.ok("PATCH", f"/trips/{self.a}", {"distance_km": 12.5, "grade": "hard"})
        self.ok("PATCH", f"/trips/{self.b}", {"distance_km": 8})
        self.ok("PATCH", f"/trips/{self.c}", {"distance_km": 20})
        for trip in (self.a, self.b, self.c):
            self.join(trip, self.ann)
        self.join(self.a, self.bob)
        self.ok("PUT", f"/trips/{self.a}/leader", {"member_id": self.bob})
        self.at("2027-04-10T07:00:00Z")
        self.ok("PUT", f"/trips/{self.a}/register", {"present": [self.ann]})
        self.at("2027-04-14T07:00:00Z")
        self.ok("PUT", f"/trips/{self.c}/register", {"absent": [self.ann]})

    def hist(self, who=None, query=""):
        who = self.ann if who is None else who
        return self.ok("GET", f"/me/history{query}", who=who)

    def test_example(self):
        self.at("2027-04-20T12:00:00Z")
        reply = self.hist()
        self.assertEqual([t["title"] for t in reply["trips"]], ["C", "B", "A"])
        self.assertEqual((reply["count"], reply["distance_km"]), (2, 20.5))
        self.assertEqual([t["present"] for t in reply["trips"]], [False, None, True])
        self.assertEqual(reply["trips"][2], {
            "id": self.a, "title": "A", "starts_at": "2027-04-10T08:00:00Z", "date": "2027-04-10", "grade": "hard",
            "distance_km": 12.5, "leader_name": "Bob R.", "guest_name": None, "guests": [], "present": True, "stars": None})
        self.assertIsNone(reply["trips"][1]["leader_name"])

    def test_only_what_has_started(self):
        self.at("2027-04-11T12:00:00Z")
        self.assertEqual([t["title"] for t in self.hist()["trips"]], ["A"])
        empty = self.hist(self.cy)
        self.assertEqual(empty, {"trips": [], "count": 0, "distance_km": 0})

    def test_cancelled_and_waiting_do_not_count(self):
        full = self.trip(places=1, starts_at="2027-04-15T08:00:00Z", title="Full")
        self.join(full, self.bob)
        self.join(full, self.ann)       # waiting
        gone = self.trip(places=3, starts_at="2027-04-16T08:00:00Z", title="Gone")
        self.join(gone, self.ann)
        self.ok("POST", f"/trips/{gone}/cancel", {})
        self.at("2027-04-20T12:00:00Z")
        self.assertEqual([t["title"] for t in self.hist()["trips"]], ["C", "B", "A"])
        self.assertEqual([t["title"] for t in self.hist(self.bob)["trips"]], ["Full", "A"])

    def test_guest_and_no_distance(self):
        t = self.trip(places=5, starts_at="2027-04-16T08:00:00Z", title="D")
        self.join(t, self.cy, guest="Gus")
        self.at("2027-04-20T12:00:00Z")
        reply = self.hist(self.cy)
        self.assertEqual(reply["trips"][0]["guest_name"], "Gus")
        self.assertEqual((reply["count"], reply["distance_km"]), (1, 0))
        self.assertEqual(self.hist(self.ann)["count"], 2)       # nobody's history shows the guest

    def test_one_figure_after_the_point(self):
        for i, km in enumerate((0.1, 0.2, 0.4)):
            t = self.trip(places=5, starts_at=f"2027-04-{17 + i}T08:00:00Z", title=f"X{i}")
            self.ok("PATCH", f"/trips/{t}", {"distance_km": km})
            self.join(t, self.cy)
        self.at("2027-04-25T12:00:00Z")
        self.assertEqual(self.hist(self.cy)["distance_km"], 0.7)

    def test_year(self):
        late = self.trip(places=5, starts_at="2027-12-31T23:30:00Z", title="Late")
        self.ok("PATCH", f"/trips/{late}", {"distance_km": 5})
        self.join(late, self.ann)
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.at("2028-02-01T12:00:00Z")
        self.assertEqual(self.hist(self.ann)["trips"][0]["date"], "2028-01-01")
        both = self.hist(self.ann, "?year=2027")
        self.assertEqual((both["count"], both["distance_km"]), (2, 20.5))
        new = self.hist(self.ann, "?year=2028")
        self.assertEqual([t["title"] for t in new["trips"]], ["Late"])
        self.assertEqual((new["count"], new["distance_km"]), (1, 5))
        self.assertEqual(self.hist(self.cy, "?year=2027")["trips"], [])
        for bad in ("", "27", "20277", "abcd", "2027-01", "٢٠٢٧", " 2027"):
            self.assertTrue(self.refused(400, "GET", f"/me/history?year={quote(bad)}", who=self.ann), bad)
        self.assertEqual(self.hist(self.ann, "?year=2026")["trips"], [])

    def test_organiser_view_of_a_member(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)
        self.at("2027-04-20T12:00:00Z")
        mine = self.ok("GET", f"/members/{self.bob}/history")
        self.assertEqual(mine["trips"][0]["leader_name"], "Bob Ray")
        self.assertEqual(mine["trips"][0]["date"], "2027-04-10")
        self.assertEqual(self.ok("GET", f"/members/{self.ann}/history?year=2027")["count"], 2)
        self.assertEqual(self.ok("GET", f"/members/{self.ann}/history")["trips"][2]["leader_name"], "Bob Ray")
        self.assertEqual(self.hist(self.ann)["trips"][2]["leader_name"], "Bob R.")
        self.refused(400, "GET", f"/members/{self.ann}/history?year=x")
        self.refused(403, "GET", f"/members/{self.ann}/history", who=self.bob)
        self.refused(403, "GET", f"/members/{self.ann}/history", who=self.ann)
        self.refused(404, "GET", "/members/99/history")
        self.ok("DELETE", f"/members/{self.cy}")
        self.refused(404, "GET", f"/members/{self.cy}/history")

    def test_my_trips_unchanged(self):
        self.at("2027-04-11T12:00:00Z")
        self.assertEqual([t["title"] for t in self.ok("GET", "/me/trips", who=self.ann)["trips"]], ["B", "C"])
