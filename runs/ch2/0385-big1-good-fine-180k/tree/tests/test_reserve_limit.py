"""A limit on the waiting list."""

import json

from support import START, ClubTest

LATER = "2027-06-05T08:00:00Z"


class ReserveLimitTest(ClubTest):
    def limited(self, limit, places=1):
        return self.ok("POST", "/trips", {"title": "W", "starts_at": START, "places": places,
                                          "reserve_limit": limit})["id"]

    def test_default_is_no_limit(self):
        walk = self.trip(places=1)
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["reserve_limit"])
        self.assertIsNone(self.ok("GET", "/trips")["trips"][0]["reserve_limit"])

    def test_full_waiting_list_refuses_with_409(self):
        ann, bob, cat, dan = self.members("Ann", "Bob", "Cat", "Dan")
        walk = self.limited(2)
        self.join(walk, ann)
        self.join(walk, bob)
        self.join(walk, cat)
        body = self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=dan)
        self.assertTrue(body)
        self.assertEqual(self.standing(walk, dan)["status"], "none")
        self.assertEqual(self.join(walk, bob), {"status": "waiting", "position": 1})  # repeat is fine

    def test_free_place_is_not_refused_and_places_free_up(self):
        ann, bob, cat = self.members("Ann", "Bob", "Cat")
        walk = self.limited(0, places=1)
        self.assertEqual(self.join(walk, ann)["status"], "going")
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=bob)
        self.leave(walk, ann)
        self.assertEqual(self.join(walk, bob)["status"], "going")
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=cat)

    def test_lowering_keeps_those_waiting_and_null_clears(self):
        ann, bob, cat, dan = self.members("Ann", "Bob", "Cat", "Dan")
        walk = self.limited(None)
        for m in (ann, bob, cat):
            self.join(walk, m)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": 1})
        self.assertEqual(self.standing(walk, cat)["status"], "waiting")
        self.refused(409, "POST", f"/trips/{walk}/signup", {}, who=dan)
        self.ok("PATCH", f"/trips/{walk}", {"title": "X"})  # untouched
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["reserve_limit"], 1)
        self.ok("PATCH", f"/trips/{walk}", {"reserve_limit": None})
        self.assertEqual(self.join(walk, dan)["status"], "waiting")

    def test_bad_values_refused(self):
        walk = self.trip()
        for value in (-1, 1.5, "2", True, [], {}):
            with self.subTest(value=value):
                body = self.refused(400, "POST", "/trips", {"title": "W", "starts_at": START, "places": 2,
                                                            "reserve_limit": value})
                self.assertTrue(body)
                self.refused(400, "PATCH", f"/trips/{walk}", {"reserve_limit": value})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)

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
        source = self.data / "export.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", f"/trips/{walk}")["reserve_limit"])
