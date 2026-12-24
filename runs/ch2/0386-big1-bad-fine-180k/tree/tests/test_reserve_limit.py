import json

from support import START, ClubTest

LATER = "2027-06-01T08:00:00Z"


class ReserveLimitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.a, self.b, self.c, self.d = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Di Fay")

    def limited(self, limit, places=1):
        return self.ok("POST", "/trips", {"title": "W", "starts_at": START, "places": places,
                                          "reserve_limit": limit})["id"]

    def test_default_is_no_limit(self):
        walk = self.trip(places=1)
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["reserve_limit"])
        self.assertIsNone(self.ok("GET", "/trips")["trips"][0]["reserve_limit"])
        for m in (self.a, self.b, self.c, self.d):
            self.join(walk, m)
        self.assertEqual(self.standing(walk, self.d)["position"], 3)

    def test_full_waiting_list_refuses_with_409(self):
        walk = self.limited(1)
        self.join(walk, self.a)
        self.join(walk, self.b)
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.c)
        self.assertEqual(self.standing(walk, self.c)["status"], "none")
        self.assertEqual(self.standing(walk, self.b)["status"], "waiting")

    def test_zero_means_no_waiting_list(self):
        walk = self.limited(0)
        self.join(walk, self.a)
        message = self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.b)
        self.assertTrue(message)
        self.assertEqual(self.standing(walk, self.b)["status"], "none")

    def test_sign_up_that_fits_is_not_refused(self):
        walk = self.limited(0, places=2)
        self.join(walk, self.a)
        self.join(walk, self.b)
        self.assertEqual(self.standing(walk, self.b)["status"], "going")

    def test_pair_that_would_wait_is_refused(self):
        walk = self.limited(0, places=2)
        self.join(walk, self.a)
        self.refused(409, "POST", f"/trips/{walk}/signup", {"guest_name": "Pal"}, who=self.b)

    def test_space_returns_when_someone_leaves_the_list(self):
        walk = self.limited(1)
        self.join(walk, self.a)
        self.join(walk, self.b)
        self.leave(walk, self.b)
        self.join(walk, self.c)
        self.assertEqual(self.standing(walk, self.c)["status"], "waiting")

    def test_lowering_keeps_those_waiting(self):
        walk = self.trip(places=1)
        for m in (self.a, self.b, self.c):
            self.join(walk, m)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": 0})
        self.assertEqual(self.standing(walk, self.c)["status"], "waiting")
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.d)

    def test_patch_sets_and_clears(self):
        walk = self.trip(places=1)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": 2})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["reserve_limit"], 2)
        self.ok("PATCH", f"/trips/{walk}", {"title": "Other"})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["reserve_limit"], 2)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": None})
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["reserve_limit"])

    def test_bad_values_refused(self):
        walk = self.trip()
        for bad in (-1, 1.5, "2", True, [], {}):
            self.assertTrue(self.refused(400, "PATCH", f"/trips/{walk}", {"reserve_limit": bad}))
            self.assertTrue(self.refused(400, "POST", "/trips", {
                "title": "W", "starts_at": START, "places": 1, "reserve_limit": bad}))
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["reserve_limit"])

    def test_copy_keeps_limit(self):
        walk = self.limited(3)
        new = self.ok("POST", f"/trips/{walk}/copy", {"starts_at": LATER})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{new}")["reserve_limit"], 3)

    def test_export_carries_limit_and_old_export_loads(self):
        walk = self.limited(2)
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        self.assertEqual(data["trips"][0]["reserve_limit"], 2)
        for trip in data["trips"]:
            del trip["reserve_limit"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["reserve_limit"])
