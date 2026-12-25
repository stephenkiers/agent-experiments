from support import ClubTest


class MyTrips(ClubTest):
    def test_my_trips(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        late = self.trip(starts_at="2027-06-01T08:00:00Z", title="Late", places=1)
        soon = self.trip(starts_at="2027-05-01T08:00:00Z", title="Soon", places=1)
        gone = self.trip(starts_at="2027-04-02T08:00:00Z", title="Gone")
        called = self.trip(starts_at="2027-05-10T08:00:00Z", title="Off")
        other = self.trip(title="Other")
        self.ok("PATCH", f"/trips/{soon}", {"meeting_point": "Pier"})
        for t in (late, soon, gone, called):
            self.join(t, ann)
        self.join(soon, bob)
        self.join(late, bob)
        self.ok("POST", f"/trips/{called}/cancel", {})
        mine = self.ok("GET", "/me/trips", who=ann)["trips"]
        self.assertEqual(mine[0]["id"], gone)
        self.assertEqual(mine[1:], [
            {"id": soon, "title": "Soon", "starts_at": "2027-05-01T08:00:00Z", "meeting_point": "Pier", "status": "going", "grade": None, "distance_km": None, "short_by": None, "bed": True, "deposit_missing_pence": 0, "date": "2027-05-01", "days": 1, "last_day": "2027-05-01", "away": False, "room": None},
            {"id": late, "title": "Late", "starts_at": "2027-06-01T08:00:00Z", "meeting_point": "", "status": "going", "grade": None, "distance_km": None, "short_by": None, "bed": True, "deposit_missing_pence": 0, "date": "2027-06-01", "days": 1, "last_day": "2027-06-01", "away": False, "room": None}])
        self.assertEqual([(t["id"], t["status"], t["position"]) for t in self.ok("GET", "/me/trips", who=bob)["trips"]],
                         [(soon, "waiting", 1), (late, "waiting", 1)])
        self.leave(soon, ann)
        mine = self.ok("GET", "/me/trips", who=bob)["trips"]
        self.assertEqual([(t["id"], t["status"]) for t in mine], [(soon, "going"), (late, "waiting")])
        self.at("2027-04-01T13:00:00Z")
        self.assertEqual(self.ok("GET", "/me/trips", who=self.member("Cy Dee"))["trips"], [])
        self.at("2027-05-02T00:00:00Z")
        self.assertEqual([t["id"] for t in self.ok("GET", "/me/trips", who=bob)["trips"]], [late])

    def test_offered(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        t = self.trip(places=1)
        self.join(t, ann)
        self.join(t, bob, guest="Gus")
        self.at("2027-04-30T10:00:00Z")
        self.leave(t, ann)
        e = self.ok("GET", "/me/trips", who=bob)["trips"][0]
        self.assertEqual((e["status"], e["position"]), ("offered", 1))
