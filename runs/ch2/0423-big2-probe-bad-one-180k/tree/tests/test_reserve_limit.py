"""A limit on the waiting list."""

import json
import unittest

from support import START, ClubTest


class ReserveLimitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")

    def view(self, trip):
        return self.ok("GET", f"/trips/{trip}")

    def test_default_is_null_and_unlimited(self):
        walk = self.trip(places=1)
        self.assertIsNone(self.view(walk)["reserve_limit"])
        self.assertIsNone(self.ok("GET", "/trips")["trips"][0]["reserve_limit"])
        for who in (self.ann, self.bob, self.cat, self.dan):
            self.join(walk, who)

    def test_limit_refuses_a_sign_up_that_would_wait(self):
        walk = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 1, "reserve_limit": 1})["id"]
        self.assertEqual(self.view(walk)["reserve_limit"], 1)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.cat)
        self.assertEqual(self.standing(walk, self.cat)["status"], "none")
        self.join(walk, self.bob)  # already waiting: nothing changes
        self.leave(walk, self.bob)
        self.join(walk, self.cat)
        self.assertEqual(self.standing(walk, self.cat)["status"], "waiting")

    def test_zero_means_no_waiting_list_and_a_free_place_is_still_taken(self):
        walk = self.trip(places=2)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": 0})
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.cat)
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.dan)

    def test_lowering_keeps_those_waiting_and_null_removes_the_limit(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.join(walk, self.cat)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": 1})
        self.assertEqual(len(self.view(walk)["waiting"]), 2)
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=self.dan)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": None})
        self.join(walk, self.dan)
        self.ok("PATCH", f"/trips/{walk}", {"title": "Same"})  # not mentioned: unchanged
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": 2})
        self.ok("PATCH", f"/trips/{walk}", {"title": "Again"})
        self.assertEqual(self.view(walk)["reserve_limit"], 2)

    def test_bad_values(self):
        walk = self.trip()
        for bad in (-1, 1.5, "2", True, [1]):
            self.refused(400, "PATCH", f"/trips/{walk}", {"reserve_limit": bad})
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 1, "reserve_limit": bad})

    def test_copy_and_export(self):
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": 3})
        new = self.ok("POST", f"/trips/{walk}/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertEqual(self.view(new)["reserve_limit"], 3)
        data = self.ok("GET", "/export")
        self.assertIn('"reserve_limit": 3', json.dumps(data))
        trips = data["trips"].values() if isinstance(data["trips"], dict) else data["trips"]
        for trip in trips:
            del trip["reserve_limit"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.view(walk)["reserve_limit"])


if __name__ == "__main__":
    unittest.main()
