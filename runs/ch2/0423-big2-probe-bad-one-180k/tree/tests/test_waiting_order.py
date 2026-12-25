"""The waiting list in another order."""

import json
import unittest

from support import NOW, ClubTest


class WaitingOrderTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=1)
        self.url = f"/trips/{self.walk}/waiting"
        self.join(self.walk, self.ann)
        for who in (self.bob, self.cat, self.dan):
            self.join(self.walk, who, guest="Pal")

    def order(self):
        return [row["member_id"] for row in self.ok("GET", self.url)["waiting"]]

    def test_reorder_changes_positions_and_who_is_next(self):
        self.assertEqual(self.order(), [self.bob, self.cat, self.dan])
        self.ok("PUT", self.url, {"member_ids": [self.dan, self.bob, self.cat]})
        self.assertEqual(self.order(), [self.dan, self.bob, self.cat])
        self.assertEqual(self.standing(self.walk, self.dan), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(self.walk, self.cat), {"status": "waiting", "position": 3})
        self.leave(self.walk, self.ann)
        self.assertEqual(self.mailed("claim"), ["dan"])
        self.assertEqual(self.mailed("waiting") + self.mailed("moved"), [])

    def test_no_mail_for_the_order_alone(self):
        self.ok("PUT", self.url, {"member_ids": [self.cat, self.dan, self.bob]})
        self.assertEqual(self.mails(), [])

    def test_validation(self):
        for bad in [{}, {"member_ids": "1"}, {"member_ids": [1.5]}, {"member_ids": [True]}, {"member_ids": ["2"]},
                    {"member_ids": None}]:
            self.refused(400, "PUT", self.url, bad)
        for wrong in ([self.bob, self.cat], [self.bob, self.cat, self.dan, self.ann], [self.bob, self.bob, self.cat],
                      [self.bob, self.cat, 999], []):
            self.refused(409, "PUT", self.url, {"member_ids": wrong})
        self.assertEqual(self.order(), [self.bob, self.cat, self.dan])
        self.refused(403, "PUT", self.url, {"member_ids": [self.bob, self.cat, self.dan]}, who=self.bob)
        self.refused(403, "GET", self.url, who=self.bob)
        self.refused(404, "PUT", "/trips/999/waiting", {"member_ids": []})
        self.refused(404, "GET", "/trips/999/waiting")

    def test_cancelled_and_started(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.refused(409, "PUT", self.url, {"member_ids": [self.cat, self.bob, self.dan]})
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(self.order(), [self.bob, self.cat, self.dan])
        self.set_time("2027-05-01T09:00:00Z")
        self.refused(409, "PUT", self.url, {"member_ids": [self.cat, self.bob, self.dan]})

    def test_later_signup_goes_to_the_end(self):
        eve = self.member("Eve Moss")
        self.ok("PUT", self.url, {"member_ids": [self.dan, self.cat, self.bob]})
        self.join(self.walk, eve)
        self.assertEqual(self.order(), [self.dan, self.cat, self.bob, eve])

    def test_held_place_stays_held_and_nobody_is_asked_twice(self):
        self.leave(self.walk, self.ann)
        self.assertEqual(self.mailed("claim"), ["bob"])
        self.ok("PUT", self.url, {"member_ids": [self.dan, self.cat, self.bob]})
        self.assertTrue([r for r in self.ok("GET", self.url)["waiting"] if r["member_id"] == self.bob][0]["offered"])
        self.assertFalse([r for r in self.ok("GET", self.url)["waiting"] if r["member_id"] == self.dan][0]["offered"])
        self.set_time("2027-04-02T13:00:00Z")  # the hold has run out
        self.ok("GET", f"/trips/{self.walk}")
        self.assertEqual(self.mailed("claim"), ["bob", "dan"])
        self.set_time("2027-04-03T14:00:00Z")
        self.ok("GET", f"/trips/{self.walk}")
        self.assertEqual(self.mailed("claim"), ["bob", "dan", "cat"])

    def test_held_holder_can_accept_after_reorder(self):
        self.leave(self.walk, self.ann)
        self.ok("PUT", self.url, {"member_ids": [self.dan, self.cat, self.bob]})
        self.ok("POST", f"/trips/{self.walk}/accept", who=self.bob)
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "going")
        self.assertEqual(self.order(), [self.dan, self.cat])

    def test_since(self):
        rows = self.ok("GET", self.url)["waiting"]
        self.assertEqual([r["since"] for r in rows], [NOW] * 3)
        self.assertEqual(set(rows[0]), {"member_id", "name", "guest_name", "guests", "since", "offered", "away"})
        self.assertEqual(rows[0]["name"], "Bob Ray")
        self.set_time("2027-04-02T10:00:00Z")
        self.ok("PUT", self.url, {"member_ids": [self.dan, self.cat, self.bob]})
        self.assertEqual([r["since"] for r in self.ok("GET", self.url)["waiting"]], [NOW] * 3)
        self.leave(self.walk, self.bob)
        self.join(self.walk, self.bob)
        rows = {r["member_id"]: r["since"] for r in self.ok("GET", self.url)["waiting"]}
        self.assertEqual(rows[self.bob], "2027-04-02T10:00:00Z")
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual({r["member_id"]: r["since"] for r in self.ok("GET", self.url)["waiting"]}, rows)

    def test_guest_shown_and_export(self):
        eve = self.member("Eve Moss")
        self.join(self.walk, eve, guest="Evan")
        row = self.ok("GET", self.url)["waiting"][-1]
        self.assertEqual(row["guest_name"], "Evan")
        data = self.ok("GET", "/export")
        for trip in data["trips"]:
            for item in trip["waiting"] + trip["going"]:
                self.assertIn("since", item)
                item.pop("since")
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual([r["since"] for r in self.ok("GET", self.url)["waiting"]], [None] * 4)


if __name__ == "__main__":
    unittest.main()
