"""Rooms on a trip and who sleeps where."""

import unittest

from club.records import Trip
from support import AFTER, ClubTest


class RoomFixture(ClubTest):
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


class RoomTest(RoomFixture):
    def test_rooms_fill_in_order_and_people_are_told(self):
        self.rooms(("Oak", 2, False), ("Elm", 2, False))
        self.going(self.ann, self.bob, self.cat)
        self.assertEqual(self.plan(), {"Oak": [self.ann, self.bob], "Elm": [self.cat]})
        self.assertEqual(self.mailed("room"), ["ann", "bob", "cat"])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/cabins", who=self.ann),
                         {"room": "Oak", "mates": [{"name": "Bob R."}], "held": False, "bed_price_pence": None})

    def test_no_bed_leaves_someone_unplaced_but_going(self):
        self.rooms(("Oak", 1, False))
        self.going(self.ann, self.bob)
        view = self.ok("GET", f"/trips/{self.walk}/cabins")
        self.assertEqual(view["unplaced"], [{"member_id": self.bob, "name": "Bob Ray"}])
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "going"})

    def test_member_and_guest_share_a_room(self):
        self.rooms(("Oak", 2, False), ("Elm", 3, False))
        self.going(self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.assertEqual(self.plan(), {"Oak": [self.ann], "Elm": [self.bob]})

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

    @unittest.expectedFailure
    def test_a_refused_bunkmate_request_changes_nothing(self):
        """Known fault: the names are saved before the accessible value is checked."""
        self.refused(400, "POST", f"/trips/{self.walk}/bunkmates",
                     {"with": ["bob@example.org"], "accessible": "yes"}, who=self.ann)
        self.assertEqual(self.office.record.trips[self.walk].hut.requests, {})

    def test_accessible_need_moves_someone_who_does_not_need_it(self):
        self.rooms(("Ground", 1, True), ("Loft", 2, False))
        self.going(self.ann)
        self.bunk(self.bob, accessible=True)
        self.going(self.bob)
        self.assertEqual(self.plan(), {"Ground": [self.bob], "Loft": [self.ann]})
        self.assertEqual(self.mailed("roomchanged"), ["ann"])

    def test_organiser_pins_and_full_or_unknown_rooms(self):
        self.rooms(("Oak", 1, False), ("Elm", 2, False))
        self.going(self.ann, self.bob)
        self.place(self.bob, "Oak", 409)
        self.place(self.bob, "Nowhere", 400)
        self.place(self.cat, "Elm", 409)
        self.place(self.ann, "Elm")
        self.assertEqual(self.plan(), {"Oak": [], "Elm": [self.ann, self.bob]})
        self.place(self.ann, None)

    def test_group_is_seated_together_and_never_split(self):
        self.rooms(("Oak", 1, False), ("Elm", 2, False), ("Ash", 2, False))
        self.ok("POST", f"/trips/{self.walk}/cabins/together", {"member_ids": [self.ann, self.bob]})
        self.going(self.ann)
        self.assertEqual(self.plan(), {"Oak": [], "Elm": [], "Ash": []})  # waits for the whole group
        self.going(self.bob)
        self.assertEqual(self.plan()["Elm"], [self.ann, self.bob])
        self.place(self.ann, "Ash")
        self.assertEqual(self.plan()["Ash"], [self.ann, self.bob])
        self.refused(400, "POST", f"/trips/{self.walk}/cabins/together", {"member_ids": [self.ann]})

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

    def test_room_setup_is_checked_and_for_organisers(self):
        url = f"/trips/{self.walk}/rooms"
        for rooms in ["Oak", [{"beds": 1}], [{"name": "Oak", "beds": 0}],
                      [{"name": "Oak", "beds": 1}, {"name": "Oak", "beds": 2}]]:
            with self.subTest(rooms=rooms):
                self.refused(400, "PUT", url, {"rooms": rooms})
        self.refused(403, "PUT", url, {"rooms": []}, who=self.ann)


class HoldTest(RoomFixture):
    def hold(self, action="hold", **kwargs):
        return self.ok("POST", f"/trips/{self.walk}/cabins/{action}", **kwargs)

    def view(self, who=1):
        return self.ok("GET", f"/trips/{self.walk}/cabins", who=who)

    def room_mail(self):
        return [(m["to"].split("@")[0], m["kind"]) for m in self.mails() if m["kind"] in ("room", "roomchanged")]

    def test_members_hear_nothing_while_held(self):
        self.rooms(("Oak", 2, False))
        self.hold()
        self.going(self.ann)
        self.assertEqual(self.room_mail(), [])
        self.assertEqual(self.view(self.ann), {"room": None, "mates": [], "held": True, "bed_price_pence": None})
        self.assertTrue(self.view()["held"])
        self.assertEqual(self.view()["rooms"][0]["occupants"][0]["member_id"], self.ann)

    def test_release_sends_one_mail_to_those_whose_room_differs(self):
        self.rooms(("Oak", 2, False), ("Elm", 3, False))
        self.going(self.ann, self.bob)
        self.hold()
        self.going(self.cat)
        self.place(self.ann, "Elm")
        self.place(self.bob, "Elm")
        self.place(self.bob, None)
        self.place(self.ann, "Oak")
        self.place(self.bob, "Oak")
        self.place(self.ann, "Elm")
        before = len(self.room_mail())
        self.hold("release")
        self.hold("release")
        self.assertEqual(self.room_mail()[before:], [("ann", "roomchanged"), ("cat", "room")])

    def test_dropping_out_and_back_while_held_is_no_news(self):
        self.rooms(("Oak", 2, False))
        self.going(self.ann)
        self.hold()
        self.leave(self.walk, self.ann)
        self.going(self.ann)
        self.hold("release")
        self.assertEqual(self.room_mail(), [("ann", "room")])

    def test_release_after_the_start_still_tells_people(self):
        self.rooms(("Oak", 2, False))
        self.hold()
        self.going(self.ann)
        self.at(AFTER)
        self.hold("release")
        self.assertEqual(self.room_mail(), [("ann", "room")])

    def test_only_organisers_and_known_trips(self):
        for action in ("hold", "release"):
            self.refused(403, "POST", f"/trips/{self.walk}/cabins/{action}", who=self.ann)
            self.refused(404, "POST", f"/trips/99/cabins/{action}")

    def test_hold_is_exported_and_older_records_are_not_held(self):
        self.hold()
        self.hold()
        trip = self.ok("GET", "/export")["trips"][0]
        self.assertTrue(trip["rooms_held"])
        del trip["rooms_held"]
        self.assertFalse(Trip.from_dict(trip).rooms_held)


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
