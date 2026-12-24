"""Change 17: a limit on the waiting list."""

import json

from support import START, ClubTest


class WaitingLimitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")

    def limited(self, limit, places=1):
        return self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": places,
                                          "reserve_limit": limit})["id"]

    def test_default_is_no_limit(self):
        walk = self.trip(places=1)
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["reserve_limit"])
        self.assertIsNone(self.ok("GET", "/trips")["trips"][0]["reserve_limit"])
        for member in (self.ann, self.bob, self.cat, self.dan):
            self.join(walk, member)
        self.assertEqual(self.standing(walk, self.dan), {"status": "waiting", "position": 3})

    def test_a_full_waiting_list_refuses_the_next_waiter(self):
        walk = self.limited(2)
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["reserve_limit"], 2)
        for member in (self.ann, self.bob, self.cat):
            self.join(walk, member)
        self.assertTrue(self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.dan))
        self.assertEqual(self.standing(walk, self.dan), {"status": "none"})
        self.leave(walk, self.cat)
        self.assertEqual(self.join(walk, self.dan)["status"], "waiting")

    def test_limit_zero_means_no_waiting_list(self):
        walk = self.limited(0)
        self.join(walk, self.ann)
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.bob)
        self.refused(409, "POST", f"/trips/{walk}/signup", {"member_id": self.bob})
        walk2 = self.limited(0, places=2)
        self.assertEqual(self.join(walk2, self.ann, guest="Gus")["status"], "going")
        self.refused(409, "POST", f"/trips/{walk2}/signup", {}, who=self.bob)

    def test_going_is_never_refused_by_the_limit(self):
        walk = self.limited(0, places=2)
        self.assertEqual(self.join(walk, self.ann)["status"], "going")
        self.assertEqual(self.join(walk, self.bob)["status"], "going")

    def test_lowering_the_limit_keeps_people_waiting(self):
        walk = self.trip(places=1)
        for member in (self.ann, self.bob, self.cat):
            self.join(walk, member)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": 0})
        self.assertEqual(self.standing(walk, self.cat), {"status": "waiting", "position": 2})
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.dan)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": None})
        self.assertEqual(self.join(walk, self.dan)["status"], "waiting")

    def test_bad_values_are_refused(self):
        walk = self.trip()
        for bad in [-1, 1.5, "2", True, [1], {}]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "PATCH", f"/trips/{walk}", {"reserve_limit": bad}))
                self.assertTrue(self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START,
                                                                     "places": 1, "reserve_limit": bad}))

    def test_a_copy_has_the_limit(self):
        walk = self.limited(3)
        copy = self.ok("POST", f"/trips/{walk}/copy", {"starts_at": "2027-06-05T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}")["reserve_limit"], 3)

    def test_export_carries_it_and_old_exports_load(self):
        walk = self.limited(3)
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["reserve_limit"], 3)
        del data["trips"][0]["reserve_limit"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["reserve_limit"])
