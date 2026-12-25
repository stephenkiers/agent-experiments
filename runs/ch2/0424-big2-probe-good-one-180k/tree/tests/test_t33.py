from support import ClubTest


class GradeAndDistance(ClubTest):
    def make(self, **extra):
        return self.ok("POST", "/trips", {"title": "Ridge", "starts_at": "2027-05-10T08:00:00Z", "places": 5, **extra})["id"]

    def test_default_set_clear(self):
        t = self.make()
        v = self.ok("GET", f"/trips/{t}")
        self.assertEqual((v["grade"], v["distance_km"]), (None, None))
        self.ok("PATCH", f"/trips/{t}", {"grade": "hard", "distance_km": 14.5})
        v = self.ok("GET", f"/trips/{t}")
        self.assertEqual((v["grade"], v["distance_km"]), ("hard", 14.5))
        listed = self.ok("GET", "/trips")["trips"][0]
        self.assertEqual((listed["grade"], listed["distance_km"]), ("hard", 14.5))
        self.ok("PATCH", f"/trips/{t}", {"title": "Ridge 2"})      # untouched
        self.assertEqual(self.ok("GET", f"/trips/{t}")["grade"], "hard")
        self.ok("PATCH", f"/trips/{t}", {"grade": None, "distance_km": None})
        v = self.ok("GET", f"/trips/{t}")
        self.assertEqual((v["grade"], v["distance_km"]), (None, None))
        self.assertEqual(self.mails("changed"), [])

    def test_bad_values_change_nothing(self):
        t = self.make(grade="easy", distance_km=3)
        for body in ({"grade": "steep"}, {"grade": "Hard"}, {"grade": 1}, {"distance_km": "5"}, {"distance_km": 0},
                     {"distance_km": 100.1}, {"distance_km": 1.25}, {"distance_km": -2}, {"distance_km": True},
                     {"distance_km": [1]}, {"title": "New", "grade": "steep"}):
            with self.subTest(body=body):
                self.refused(400, "PATCH", f"/trips/{t}", body)
                self.refused(400, "POST", "/trips", {"title": "x", "starts_at": "2027-05-10T08:00:00Z", "places": 1, **body}
                             if "title" not in body else {**body, "starts_at": "2027-05-10T08:00:00Z", "places": 1})
        v = self.ok("GET", f"/trips/{t}")
        self.assertEqual((v["title"], v["grade"], v["distance_km"]), ("Ridge", "easy", 3))
        self.ok("PATCH", f"/trips/{t}", {"distance_km": 100})
        self.ok("PATCH", f"/trips/{t}", {"distance_km": 0.1})

    def test_filter(self):
        a = self.make(grade="hard")
        self.make(grade="easy")
        self.make()
        old = self.make(grade="hard")
        self.ok("PATCH", f"/trips/{old}", {"starts_at": "2027-04-02T08:00:00Z"})
        self.at("2027-04-03T00:00:00Z")
        self.assertEqual([t["id"] for t in self.ok("GET", "/trips?grade=hard")["trips"]], [a])
        self.assertEqual([t["id"] for t in self.ok("GET", "/trips?grade=hard&past=1")["trips"]], [old, a])
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 3)
        self.refused(400, "GET", "/trips?grade=steep")

    def test_my_trips(self):
        ann = self.member("Ann Lee")
        t = self.make(grade="moderate", distance_km=8)
        self.join(t, ann)
        e = self.ok("GET", "/me/trips", who=ann)["trips"][0]
        self.assertEqual((e["grade"], e["distance_km"]), ("moderate", 8))

    def test_reminder_line(self):
        ann = self.member("Ann Lee")
        lines = {}
        for tag, extra in (("both", {"grade": "hard", "distance_km": 14.5}), ("grade", {"grade": "easy"}),
                           ("km", {"distance_km": 12}), ("none", {})):
            t = self.make(**extra)
            self.join(t, ann)
        self.at("2027-05-09T00:00:00Z")
        bodies = [m["body"] for m in self.mails("reminder")]
        self.assertEqual(len(bodies), 4)
        self.assertIn("\nWalk: hard, 14.5 km\n", bodies[0])
        self.assertIn("\nWalk: easy\n", bodies[1])
        self.assertIn("\nWalk: 12 km\n", bodies[2])
        self.assertNotIn("Walk:", bodies[3])
        self.assertIn("This is a reminder that you have a place on Ridge, ", bodies[3])
        self.assertIn(".\n\nIf you can no longer come", bodies[3])

    def test_copy_brings_them_and_export(self):
        t = self.make(grade="hard", distance_km=14.5)
        c = self.ok("POST", f"/trips/{t}/copy", {"starts_at": "2027-06-10T08:00:00Z", "with": ["arrangements"]})["id"]
        v = self.ok("GET", f"/trips/{c}")
        self.assertEqual((v["grade"], v["distance_km"]), ("hard", 14.5))
        ex = [x for x in self.ok("GET", "/export")["trips"] if x["id"] == t][0]
        self.assertEqual((ex["grade"], ex["distance_km"]), ("hard", 14.5))
        from club.records import Trip
        del ex["grade"], ex["distance_km"]
        old = Trip.from_dict(ex)
        self.assertEqual((old.grade, old.distance_km), (None, None))

    def test_copy_leaves_member_and_activity_things_behind(self):
        ann = self.member("Ann Lee")
        t = self.make(grade="easy")
        self.join(t, ann)
        self.ok("PUT", f"/trips/{t}/leader", {"member_id": ann})
        c = self.ok("POST", f"/trips/{t}/copy", {"starts_at": "2027-06-10T08:00:00Z", "with": ["arrangements"]})["id"]
        v = self.ok("GET", f"/trips/{c}")
        self.assertIsNone(v["leader_id"])
        self.assertEqual(v["places_taken"], 0)
