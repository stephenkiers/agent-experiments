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
        self.assertEqual(self.plan(), {"Oak": [self.ann, self.bob], "Elm": [self.cat]})

    def test_no_bed_leaves_someone_unplaced_but_going(self):
        self.rooms(("Oak", 1, False))
        self.going(self.ann, self.bob)
        view = self.ok("GET", f"/trips/{self.walk}/cabins")
        self.assertEqual(view["unplaced"], [{"member_id": self.bob, "name": "Bob Ray"}])

    def test_bunkmate_requests_are_checked(self):
        url = f"/trips/{self.walk}/bunkmates"
        self.refused(400, "POST", url, {"with": "ann@example.org"}, who=self.bob)
        self.refused(400, "POST", url, {"with": [f"{n}@x.org" for n in range(4)]}, who=self.bob)
        self.refused(400, "POST", url, {"accessible": "yes"}, who=self.bob)

    @unittest.expectedFailure
    def test_a_refused_bunkmate_request_changes_nothing(self):
        """Known fault: the names are saved before the accessible value is checked."""
        self.refused(400, "POST", f"/trips/{self.walk}/bunkmates",
                     {"with": ["bob@example.org"], "accessible": "yes"}, who=self.ann)
        self.assertEqual(self.office.record.trips[self.walk].hut.requests, {})

    def test_organiser_pins_and_full_or_unknown_rooms(self):
        self.rooms(("Oak", 1, False), ("Elm", 2, False))
        self.going(self.ann, self.bob)
        self.place(self.bob, "Oak", 409)
        self.place(self.bob, "Nowhere", 400)
        self.place(self.cat, "Elm", 409)
        self.place(self.ann, "Elm")
        self.assertEqual(self.plan(), {"Oak": [], "Elm": [self.ann, self.bob]})
        self.place(self.ann, None)

    def test_dropping_out_frees_a_bed(self):
        self.rooms(("Oak", 1, False))
        self.going(self.ann, self.bob)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.plan(), {"Oak": [self.bob]})

    def test_room_setup_is_checked_and_for_organisers(self):
        url = f"/trips/{self.walk}/rooms"
        for rooms in ["Oak", [{"beds": 1}], [{"name": "Oak", "beds": 0}],
                      [{"name": "Oak", "beds": 1}, {"name": "Oak", "beds": 2}]]:
            with self.subTest(rooms=rooms):
                self.refused(400, "PUT", url, {"rooms": rooms})
        self.refused(403, "PUT", url, {"rooms": []}, who=self.ann)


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
