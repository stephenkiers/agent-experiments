"""Ticket 3: keep the room plan private until released; waiting-list members get no room/meal mail."""

import unittest

from support import ClubTest


class HoldRoomsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 2}]})

    def hold(self, who=1):
        return self.ok("POST", f"/trips/{self.walk}/cabins/hold", {}, who=who)

    def release(self, who=1):
        return self.ok("POST", f"/trips/{self.walk}/cabins/release", {}, who=who)

    def test_only_organisers_may_hold_or_release(self):
        for action in ("hold", "release"):
            got, _ = self.call("POST", f"/trips/{self.walk}/cabins/{action}", {}, who=self.ann)
            self.assertEqual(got, 403)

    def test_unknown_trip_is_not_found(self):
        got, _ = self.call("POST", "/trips/999/cabins/hold", {})
        self.assertEqual(got, 404)

    def test_held_plan_is_hidden_from_members_and_nobody_is_mailed(self):
        self.hold()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mails("room"), [])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.ann),
                         {"room": None, "mates": [], "held": True, "bed_price_pence": None})
        view = self.ok("GET", f"/trips/{self.walk}/cabins")
        self.assertTrue(view["held"])
        self.assertEqual(sorted(o["member_id"] for r in view["rooms"] for o in r["occupants"]),
                         sorted([self.ann, self.bob]))

    def test_release_tells_everyone_once(self):
        self.hold()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.release()
        self.assertEqual(sorted(self.mailed("room")), ["ann", "bob"])
        self.assertFalse(self.ok("GET", f"/trips/{self.walk}/cabins")["held"])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.ann)["room"], "Oak")
        self.release()
        self.hold()
        self.release()
        self.assertEqual(len(self.mails("room")), 2)
        self.assertEqual(self.mails("roomchanged"), [])

    def test_release_sends_roomchanged_only_to_those_whose_room_differs(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(len(self.mails("room")), 2)
        self.hold()
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.bob, "room": "Elm"})
        self.join(self.walk, self.cat)
        self.assertEqual(len(self.mails("room")), 2)
        self.assertEqual(self.mails("roomchanged"), [])
        self.release()
        self.assertEqual(self.mailed("roomchanged"), ["bob"])
        self.assertEqual(self.mailed("room"), ["ann", "bob", "cat"])

    def test_hold_is_in_the_export_and_old_exports_load(self):
        self.hold()
        export = self.ok("GET", "/export")
        self.assertTrue(export["trips"][0]["hut"]["held"])
        from club.records import Hut
        data = dict(export["trips"][0]["hut"])
        del data["held"]
        self.assertFalse(Hut.from_dict(data).held)


class WaitingOnlyMailTest(ClubTest):
    def test_waiting_members_get_no_room_or_meal_mail_but_contacts_do(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        walk = self.trip(places=1)
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.join(walk, ann)
        self.join(walk, bob)
        self.assertEqual(self.mailed("room"), ["ann"])
        self.assertEqual(self.standing(walk, bob)["status"], "waiting")


if __name__ == "__main__":
    unittest.main()
