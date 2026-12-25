"""Putting the waiting list in another order, and reading it."""

import unittest

from support import LATE, START, ClubTest


class WaitingOrderTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Fox", "Cat Day", "Dan Poe")
        self.walk = self.trip(places=1)
        for member in (self.ann, self.bob, self.cat, self.dan):
            self.join(self.walk, member)
        self.path = f"/trips/{self.walk}/waiting"

    def order(self, *members):
        return self.ok("PUT", self.path, {"member_ids": list(members)})

    def listed(self):
        return [row["member_id"] for row in self.ok("GET", self.path)["waiting"]]

    def test_new_order_is_what_people_see_and_what_gets_the_place(self):
        before = self.mails()
        self.order(self.dan, self.cat, self.bob)
        self.assertEqual(self.listed(), [self.dan, self.cat, self.bob])
        self.assertEqual(self.standing(self.walk, self.dan), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "waiting", "position": 3})
        self.assertEqual(self.mails(), before)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.dan), {"status": "going"})
        self.open()
        self.assertEqual(self.listed(), [self.cat, self.bob])

    def test_a_later_signup_goes_to_the_end(self):
        self.order(self.dan, self.cat, self.bob)
        eve = self.member("Eve Ray")
        self.join(self.walk, eve)
        self.assertEqual(self.listed(), [self.dan, self.cat, self.bob, eve])

    def test_refusals(self):
        self.refused(403, "PUT", self.path, {"member_ids": []}, who=self.bob)
        self.refused(403, "GET", self.path, who=self.bob)
        self.refused(404, "PUT", "/trips/99/waiting", {"member_ids": []})
        self.refused(404, "GET", "/trips/99/waiting")
        for bad in ({}, {"member_ids": "1"}, {"member_ids": [True]}, {"member_ids": [1.5]},
                    {"member_ids": ["2"]}, {"member_ids": None}):
            self.refused(400, "PUT", self.path, bad)
        for wrong in ([self.bob, self.cat], [self.bob, self.cat, self.dan, self.ann],
                      [self.bob, self.bob, self.cat, self.dan], [self.bob, self.cat, self.dan, 99], []):
            self.assertTrue(self.refused(409, "PUT", self.path, {"member_ids": wrong}))
        self.assertEqual(self.listed(), [self.bob, self.cat, self.dan])

    def test_cancelled_or_started_trip_is_refused(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.refused(409, "PUT", self.path, {"member_ids": [self.dan, self.cat, self.bob]})
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.set_time(START)
        self.refused(409, "PUT", self.path, {"member_ids": [self.dan, self.cat, self.bob]})

    def test_since_is_kept_by_reordering_and_renewed_by_rejoining(self):
        self.set_time("2027-04-02T10:00:00Z")
        eve = self.member("Eve Ray")
        self.join(self.walk, eve)
        self.set_time("2027-04-03T10:00:00Z")
        self.order(eve, self.dan, self.cat, self.bob)
        rows = {row["member_id"]: row for row in self.ok("GET", self.path)["waiting"]}
        self.assertEqual(rows[eve]["since"], "2027-04-02T10:00:00Z")
        self.assertEqual(rows[self.bob]["since"], "2027-04-01T12:00:00Z")
        self.assertEqual(rows[self.bob]["name"], "Bob Fox")
        self.assertIsNone(rows[self.bob]["guest_name"])
        self.leave(self.walk, self.bob)
        self.join(self.walk, self.bob)
        last = self.ok("GET", self.path)["waiting"][-1]
        self.assertEqual((last["member_id"], last["since"]), (self.bob, "2027-04-03T10:00:00Z"))

    def test_since_and_order_survive_cancel_and_restore(self):
        self.order(self.dan, self.cat, self.bob)
        self.set_time("2027-04-05T10:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.ok("POST", f"/trips/{self.walk}/restore")
        rows = self.ok("GET", self.path)["waiting"]
        self.assertEqual([r["member_id"] for r in rows], [self.dan, self.cat, self.bob])
        self.assertEqual({r["since"] for r in rows}, {"2027-04-01T12:00:00Z"})

    def test_export_carries_since_and_old_export_loads_with_null(self):
        exported = self.ok("GET", "/export")
        waiting = [b for t in exported["trips"] for b in t["waiting"]]
        self.assertEqual({b["since"] for b in waiting}, {"2027-04-01T12:00:00Z"})
        for trip in exported["trips"]:
            for booking in trip["waiting"] + trip["going"]:
                booking.pop("since", None)
        import json
        path = self.data / "old.json"
        path.write_text(json.dumps(exported))
        folder = self.data / "fresh"
        folder.mkdir()
        self.data = folder
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(path))
        rows = self.ok("GET", self.path)["waiting"]
        self.assertEqual([r["member_id"] for r in rows], [self.bob, self.cat, self.dan])
        self.assertEqual({r["since"] for r in rows}, {None})

    def test_offered_in_the_late_window(self):
        self.at(LATE)
        rows = self.ok("GET", self.path)["waiting"]
        self.assertEqual([r["offered"] for r in rows], [False, False, False])
        self.leave(self.walk, self.ann)
        rows = self.ok("GET", self.path)["waiting"]
        self.assertEqual([r["offered"] for r in rows], [True, True, True])


class HeldPlaceTest(ClubTest):
    def test_held_place_stays_and_nobody_is_asked_twice(self):
        ann, bob, cat, dan, eve = self.members("Ann Lee", "Bob Fox", "Cat Day", "Dan Poe", "Eve Ray")
        walk = self.trip(places=3)
        self.join(walk, ann, guest="Gus")
        self.join(walk, eve)  # full
        self.join(walk, bob, guest="Bea")
        self.join(walk, cat, guest="Cy")
        self.join(walk, dan, guest="Di")
        self.leave(walk, eve)  # one place free, only pairs waiting
        self.assertEqual(self.mailed("claim"), ["bob"])
        self.ok("PUT", f"/trips/{walk}/waiting", {"member_ids": [dan, cat, bob]})
        self.assertEqual(self.mailed("claim"), ["bob"])
        rows = self.ok("GET", f"/trips/{walk}/waiting")["waiting"]
        self.assertEqual([(r["member_id"], r["offered"]) for r in rows],
                         [(dan, False), (cat, False), (bob, True)])
        self.at("2027-04-10T12:00:00Z")  # the claim time has run out
        self.assertEqual(self.mailed("claim"), ["bob", "dan"])
        self.at("2027-04-20T12:00:00Z")
        self.assertEqual(self.mailed("claim"), ["bob", "dan", "cat"])


if __name__ == "__main__":
    unittest.main()
