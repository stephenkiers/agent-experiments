from support import ClubTest


class MyTripsTest(ClubTest):
    def mine(self, who):
        return self.ok("GET", "/me/trips", who=who)["trips"]

    def test_empty_and_needs_login(self):
        ann = self.member("Ann Lee")
        self.assertEqual(self.mine(ann), [])
        self.refused(401, "GET", "/me/trips", who=None)

    def test_lists_going_waiting_and_offered_soonest_first(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        late = self.trip(places=5, starts_at="2027-06-01T08:00:00Z", title="Late")
        full = self.trip(places=1, starts_at="2027-05-10T08:00:00Z", title="Full")
        early = self.trip(places=1, starts_at="2027-05-01T08:00:00Z", title="Early")
        self.join(late, bob)
        self.join(full, ann)
        self.join(full, bob)
        self.join(full, cat)
        self.join(early, ann)
        self.join(early, bob)
        self.join(early, cat)
        self.join(late, cat)
        trips = self.mine(cat)
        self.assertEqual([t["title"] for t in trips], ["Early", "Full", "Late"])
        self.assertEqual([t["status"] for t in trips], ["waiting", "waiting", "going"])
        self.assertEqual(trips[0]["position"], 2)
        self.assertEqual(trips[1]["position"], 2)
        self.assertNotIn("position", trips[2])
        self.assertEqual(set(trips[0]), {"id", "title", "starts_at", "meeting_point", "status", "position", "date", "room"})

    def test_offered_place_shows_position(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob, guest="Gus")
        self.join(walk, cat, guest="Cy")
        self.leave(walk, ann)
        self.assertEqual(self.standing(walk, bob)["status"], "offered")
        entry = self.mine(bob)[0]
        self.assertEqual((entry["status"], entry["position"]), ("offered", 1))
        self.assertEqual(self.mine(cat)[0]["status"], "waiting")

    def test_leaves_out_cancelled_started_and_dropped(self):
        ann = self.member("Ann Lee")
        cancelled, dropped, kept = self.trip(), self.trip(), self.trip(starts_at="2027-06-01T08:00:00Z")
        for t in (cancelled, dropped, kept):
            self.join(t, ann)
        self.ok("POST", f"/trips/{cancelled}/cancel")
        self.leave(dropped, ann)
        self.assertEqual([t["id"] for t in self.mine(ann)], sorted([kept, ] ))
        self.at("2027-05-02T08:00:00Z")
        self.assertEqual([t["id"] for t in self.mine(ann)], [kept])
        self.at("2027-06-02T08:00:00Z")
        self.assertEqual(self.mine(ann), [])
