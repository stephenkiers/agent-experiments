"""Change 3: keep the room plan to ourselves until it is ready."""

from support import ClubTest


class RoomHoldTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1},
                                                             {"name": "Elm", "beds": 2}]})

    def hold(self):
        return self.ok("POST", f"/trips/{self.walk}/cabins/hold")

    def release(self):
        return self.ok("POST", f"/trips/{self.walk}/cabins/release")

    def view(self, who=1):
        return self.ok("GET", f"/trips/{self.walk}/cabins", who=who)

    def room_mails(self, since=0):
        return [(m["kind"], m["to"].split("@")[0]) for m in self.mails()[since:]
                if m["kind"] in ("room", "roomchanged")]

    def test_only_organisers_hold_and_release(self):
        self.refused(403, "POST", f"/trips/{self.walk}/cabins/hold", who=self.ann)
        self.refused(403, "POST", f"/trips/{self.walk}/cabins/release", who=self.ann)
        self.refused(404, "POST", "/trips/99/cabins/hold")
        self.refused(404, "POST", "/trips/99/cabins/release")

    def test_held_flag_shows_to_everyone(self):
        self.assertFalse(self.view()["held"])
        self.assertFalse(self.view(self.ann)["held"])
        self.hold()
        self.assertTrue(self.view()["held"])
        self.assertTrue(self.view(self.ann)["held"])
        self.release()
        self.assertFalse(self.view()["held"])

    def test_holding_twice_and_releasing_when_not_held_change_nothing(self):
        self.release()
        self.assertFalse(self.view()["held"])
        self.hold()
        self.hold()
        self.assertTrue(self.view()["held"])

    def test_members_see_nothing_while_held_but_organisers_do(self):
        self.join(self.walk, self.ann)
        self.hold()
        self.assertEqual(self.view(self.ann), {"room": None, "mates": [], "held": True, "bed_price_pence": None})
        self.assertEqual(self.view()["rooms"][0]["occupants"][0]["member_id"], self.ann)

    def test_no_mail_while_held_and_one_mail_each_on_release(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.room_mails(), [("room", "ann")])
        self.hold()
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.assertEqual(self.room_mails(), [("room", "ann")])
        self.release()
        self.assertEqual(self.room_mails(), [("room", "ann"), ("room", "bob"), ("room", "cat")])
        self.release()
        self.assertEqual(len(self.room_mails()), 3)

    def test_release_says_roomchanged_only_to_those_who_moved(self):
        self.join(self.walk, self.ann)      # Oak
        self.join(self.walk, self.bob)      # Elm
        self.join(self.walk, self.cat)      # Elm
        before = len(self.mails())
        self.hold()
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1},
                                                              {"name": "Elm", "beds": 1},
                                                              {"name": "Ash", "beds": 1}]})
        self.assertEqual(len(self.mails()), before)
        self.release()
        self.assertEqual(self.room_mails(before), [("roomchanged", "cat")])

    def test_two_moves_while_held_make_one_mail_on_release(self):
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2},
                                                              {"name": "Elm", "beds": 2},
                                                              {"name": "Ash", "beds": 2}]})
        self.join(self.walk, self.ann)      # Oak
        before = len(self.mails())
        self.hold()
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Elm"})
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Ash"})
        self.release()
        self.assertEqual(self.room_mails(before), [("roomchanged", "ann")])
        self.assertIn("Ash", self.mails("roomchanged")[-1]["body"])

    def test_a_move_away_and_back_while_held_sends_nothing(self):
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2},
                                                              {"name": "Elm", "beds": 2}]})
        self.join(self.walk, self.ann)      # Oak
        before = len(self.mails())
        self.hold()
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Elm"})
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Oak"})
        self.release()
        self.assertEqual(len(self.mails()), before)

    def test_waiting_people_get_no_room_mail(self):
        walk = self.trip(places=1)
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.join(walk, self.ann)
        self.join(walk, self.bob)    # waiting
        self.assertEqual(self.standing(walk, self.bob)["status"], "waiting")
        self.assertEqual([m["to"] for m in self.mails("room")], ["ann@example.org"])

    def test_export_carries_the_hold_and_old_exports_load_unheld(self):
        self.hold()
        data = self.ok("GET", "/export")
        self.assertTrue(data["trips"][0]["hut"]["held"])
        from club.cabin_records import Hut
        old = data["trips"][0]["hut"]
        del old["held"]
        self.assertFalse(Hut.from_dict(old).held)
