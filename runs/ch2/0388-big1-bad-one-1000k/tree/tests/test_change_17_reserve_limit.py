"""Change 17: a limit on the waiting list."""

import json

from support import START, ClubTest


class ReserveLimitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")

    def limited(self, limit, places=1):
        walk = self.trip(places=places)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": limit})
        return walk

    def test_no_limit_by_default(self):
        walk = self.trip(places=1)
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["reserve_limit"])
        self.assertIsNone(self.ok("GET", "/trips")["trips"][0]["reserve_limit"])
        for member in (self.ann, self.bob, self.cat, self.dan):
            self.join(walk, member)
        self.assertEqual(self.standing(walk, self.dan), {"status": "waiting", "position": 3})

    def test_a_full_waiting_list_refuses_the_next_sign_up(self):
        walk = self.limited(2)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.join(walk, self.cat)
        self.assertTrue(self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.dan))
        self.assertEqual(self.standing(walk, self.dan), {"status": "none"})
        self.refused(409, "POST", f"/trips/{walk}/signup", {"member_id": self.dan})   # an organiser too
        self.leave(walk, self.ann)                  # Bob moves up: a place on the list is free again
        self.assertEqual(self.join(walk, self.dan)["status"], "waiting")

    def test_a_sign_up_that_gets_a_place_is_not_limited(self):
        walk = self.limited(0, places=2)
        self.assertEqual(self.join(walk, self.ann)["status"], "going")
        self.assertEqual(self.join(walk, self.bob)["status"], "going")

    def test_zero_means_no_waiting_list_at_all(self):
        walk = self.limited(0)
        self.join(walk, self.ann)
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.bob)
        self.refused(409, "POST", f"/trips/{walk}/signup", {"guest_name": "Gus"}, who=self.bob)

    def test_a_pair_that_would_have_to_wait_is_refused_too(self):
        walk = self.limited(0, places=2)
        self.join(walk, self.ann)
        self.refused(409, "POST", f"/trips/{walk}/signup", {"guest_name": "Gus"}, who=self.bob)

    def test_lowering_the_limit_keeps_those_already_waiting(self):
        walk = self.limited(None)
        for member in (self.ann, self.bob, self.cat, self.dan):
            self.join(walk, member)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": 1})
        self.assertEqual(self.standing(walk, self.dan), {"status": "waiting", "position": 3})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["reserve_limit"], 1)
        self.leave(walk, self.dan)
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.dan)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": None})
        self.assertEqual(self.join(walk, self.dan)["status"], "waiting")

    def test_only_whole_numbers_or_null(self):
        walk = self.limited(3)
        for bad in [-1, 1.5, "2", True, [1], {}]:
            with self.subTest(bad=bad):
                self.refused(400, "PATCH", f"/trips/{walk}", {"reserve_limit": bad, "title": "Changed"})
                self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 1,
                                                     "reserve_limit": bad})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["reserve_limit"], 3)
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["title"], "Peak walk")

    def test_set_when_the_trip_is_made(self):
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 1, "reserve_limit": 0})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{made}")["reserve_limit"], 0)

    def test_copies_keep_it(self):
        walk = self.limited(4)
        copy = self.ok("POST", f"/trips/{walk}/copy", {"starts_at": "2027-08-01T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}")["reserve_limit"], 4)

    def test_export_and_old_exports(self):
        walk = self.limited(2)
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["reserve_limit"], 2)
        del data["trips"][0]["reserve_limit"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["reserve_limit"])
