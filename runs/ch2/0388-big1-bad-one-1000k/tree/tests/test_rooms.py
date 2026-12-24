"""Rooms on a trip and who sleeps where."""

import unittest

from support import ClubTest


class RoomTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip()

    def rooms(self, *specs):
        self.ok("PUT", f"/trips/{self.walk}/rooms",
                {"rooms": [{"name": n, "beds": b, "accessible": a} for n, b, a in specs]})

    def going(self, *who):
        for member in who:
            self.join(self.walk, member)

    def plan(self):
        view = self.ok("GET", f"/trips/{self.walk}/cabins")
        return {r["name"]: [o["member_id"] for o in r["occupants"]] for r in view["rooms"]}

    def bunk(self, who, **body):
        self.ok("POST", f"/trips/{self.walk}/bunkmates", body, who=who)

    def place(self, member, room, status=200):
        got, reply = self.call("POST", f"/trips/{self.walk}/cabins/place", {"member_id": member, "room": room})
        self.assertEqual(got, status, reply)

    def test_rooms_fill_in_order_and_people_are_told(self):
        self.rooms(("Oak", 2, False), ("Elm", 2, False))
        self.going(self.ann, self.bob, self.cat)
        self.assertEqual(self.mailed("room"), ["ann", "bob", "cat"])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.ann),
                         {"room": "Oak", "mates": [{"name": "Bob R."}], "held": False,
                          "bed_price_pence": None})

    def test_no_bed_leaves_someone_unplaced_but_going(self):
        self.rooms(("Oak", 1, False))
        self.going(self.ann, self.bob)
        view = self.ok("GET", f"/trips/{self.walk}/cabins")
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "going"})

    def test_only_mutual_requests_count(self):
        self.bunk(self.ann, **{"with": ["CAT@example.org"]})
        self.bunk(self.cat, **{"with": ["ann@example.org"]})
        self.bunk(self.bob, **{"with": ["dan@example.org"]})
        self.going(self.ann, self.bob, self.cat)
        self.rooms(("Oak", 2, False), ("Elm", 2, False))
        self.assertEqual(self.plan(), {"Oak": [self.ann, self.cat], "Elm": [self.bob]})

    def test_bunkmate_requests_are_checked(self):
        url = f"/trips/{self.walk}/bunkmates"
        self.refused(400, "POST", url, {"with": "ann@example.org"}, who=self.bob)
        self.refused(400, "POST", url, {"with": [f"{n}@x.org" for n in range(4)]}, who=self.bob)
        self.refused(400, "POST", url, {"accessible": "yes"}, who=self.bob)

    def test_accessible_need_moves_someone_who_does_not_need_it(self):
        self.rooms(("Ground", 1, True), ("Loft", 2, False))
        self.going(self.ann)
        self.bunk(self.bob, accessible=True)
        self.going(self.bob)
        self.assertEqual(self.mailed("roomchanged"), ["ann"])

    def test_organiser_pins_and_full_or_unknown_rooms(self):
        self.rooms(("Oak", 1, False), ("Elm", 2, False))
        self.going(self.ann, self.bob)
        self.place(self.bob, "Oak", 409)
        self.place(self.bob, "Nowhere", 400)
        self.place(self.cat, "Elm", 409)
        self.place(self.ann, "Elm")
        self.place(self.ann, None)

    def test_dropping_out_frees_a_bed(self):
        self.rooms(("Oak", 1, False))
        self.going(self.ann, self.bob)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.plan(), {"Oak": [self.bob]})

    def test_shrinking_a_room_moves_the_latest_arrival(self):
        self.rooms(("Oak", 2, False), ("Elm", 2, False))
        self.going(self.ann, self.bob)
        self.rooms(("Oak", 1, False), ("Elm", 2, False))
        self.assertEqual(self.plan(), {"Oak": [self.ann], "Elm": [self.bob]})


class SpreadTest(ClubTest):
    config = {"cabin_fill": "spread"}

    def test_people_go_to_the_emptiest_room(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "A", "beds": 2}, {"name": "B", "beds": 2}]})
        self.join(walk, ann)
        self.join(walk, bob)
        rooms = self.ok("GET", f"/trips/{walk}/cabins")["rooms"]
        self.assertEqual([len(r["occupants"]) for r in rooms], [1, 1])


if __name__ == "__main__":
    unittest.main()
