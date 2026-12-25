from support import ClubTest


class ReserveLimit(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dee = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dee Eve")

    def test_default_null(self):
        t = self.trip()
        self.assertIsNone(self.ok("GET", f"/trips/{t}")["reserve_limit"])
        self.assertIsNone(self.ok("GET", "/trips")["trips"][0]["reserve_limit"])

    def test_limit_refuses_and_keeps_those_waiting(self):
        t = self.trip(places=1)
        self.ok("PATCH", f"/trips/{t}", {"reserve_limit": 1})
        self.join(t, self.ann)
        self.join(t, self.bob)
        self.refused(409, "POST", f"/trips/{t}/signup", {}, who=self.cy)
        self.assertEqual(self.standing(t, self.cy)["status"], "none")
        self.ok("PATCH", f"/trips/{t}", {"reserve_limit": 0})
        self.assertEqual(self.standing(t, self.bob)["status"], "waiting")
        self.refused(409, "POST", f"/trips/{t}/signup", {}, who=self.cy)
        self.ok("PATCH", f"/trips/{t}", {"reserve_limit": None})
        self.join(t, self.cy)
        self.assertEqual(self.standing(t, self.cy)["position"], 2)

    def test_zero_means_no_waiting_list(self):
        t = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-05-01T08:00:00Z", "places": 1, "reserve_limit": 0})["id"]
        self.join(t, self.ann)
        self.refused(409, "POST", f"/trips/{t}/signup", {}, who=self.bob)
        self.leave(t, self.ann)
        self.join(t, self.bob)
        self.assertEqual(self.standing(t, self.bob)["status"], "going")

    def test_bad_values(self):
        for bad in (-1, "3", 1.5, True):
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-05-01T08:00:00Z", "places": 1, "reserve_limit": bad})
        t = self.trip()
        for bad in (-1, "3", 1.5, False):
            self.refused(400, "PATCH", f"/trips/{t}", {"reserve_limit": bad})

    def test_copy_and_export(self):
        t = self.trip()
        self.ok("PATCH", f"/trips/{t}", {"reserve_limit": 4})
        c = self.ok("POST", f"/trips/{t}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{c}")["reserve_limit"], 4)
        self.assertEqual([x["reserve_limit"] for x in self.ok("GET", "/export")["trips"]], [4, 4])
