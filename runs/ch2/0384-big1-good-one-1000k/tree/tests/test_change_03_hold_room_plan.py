"""Change 3: keep the room plan to ourselves until it is ready."""

import json

from support import ClubTest


class HoldRoomsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}/cabins"
        self.ok("PUT", f"/trips/{self.walk}/rooms",
                {"rooms": [{"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 2}]})

    def view(self, who=1):
        return self.ok("GET", self.url, who=who)

    def test_only_organisers_hold_and_release(self):
        self.refused(403, "POST", f"{self.url}/hold", who=self.ann)
        self.refused(403, "POST", f"{self.url}/release", who=self.ann)
        self.refused(404, "POST", "/trips/99/cabins/hold")
        self.refused(404, "POST", "/trips/99/cabins/release")
        self.assertFalse(self.view()["held"])
        self.assertFalse(self.view(self.ann)["held"])

    def test_members_see_nothing_and_no_mail_while_held(self):
        self.ok("POST", f"{self.url}/hold")
        self.ok("POST", f"{self.url}/hold")
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.view(self.ann), {"room": None, "mates": [], "held": True})
        self.assertTrue(self.view()["held"])
        self.assertEqual(self.view()["rooms"][0]["occupants"][0]["member_id"], self.ann)
        self.assertEqual(self.mails("room"), [])

    def test_release_tells_each_person_once(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.mailed("room"), ["ann"])
        self.ok("POST", f"{self.url}/hold")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Elm"})
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.bob, "room": "Oak"})
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Oak"})
        self.assertEqual(len(self.mails("room")), 1)
        self.ok("POST", f"{self.url}/release")
        self.ok("POST", f"{self.url}/release")
        self.assertEqual(self.mailed("room"), ["ann", "bob", "cat"])
        self.assertEqual(self.mails("roomchanged"), [])
        self.assertEqual(self.view(self.bob)["room"], "Oak")
        self.assertFalse(self.view(self.bob)["held"])

    def test_release_says_moved_only_to_those_whose_room_differs_from_the_last_told(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)  # both told Oak
        self.ok("POST", f"{self.url}/hold")
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Elm"})
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.bob, "room": "Elm"})
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.bob, "room": "Oak"})
        self.assertEqual(self.mails("roomchanged"), [])
        self.ok("POST", f"{self.url}/release")
        self.assertEqual(self.mailed("roomchanged"), ["ann"])
        self.assertEqual(self.mailed("room"), ["ann", "bob"])

    def test_waiting_people_hear_nothing_about_rooms_or_meals(self):
        walk = self.trip(places=1)
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.assertEqual(self.mailed("room"), ["ann"])
        # a waiting contact still hears
        self.ok("PATCH", f"/trips/{walk}", {"contacts": [1]})
        post = self.office.post
        from club.notices import Notice
        letters = post.write_letters(self.office.record, [Notice("room", self.bob, walk, {"room": "Oak", "mates": "x"}),
                                                          Notice("meal_topup", self.bob, walk, {"items": "x"}),
                                                          Notice("room", self.ann, walk, {"room": "Oak", "mates": "x"})],
                                     self.office.clock.now())
        self.assertEqual([l["to"] for l in letters], ["ann@example.org"])

    def test_export_carries_held_and_old_exports_load_unheld(self):
        self.ok("POST", f"{self.url}/hold")
        data = self.ok("GET", "/export")
        self.assertTrue(data["trips"][0]["hut"]["held"])
        del data["trips"][0]["hut"]["held"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertFalse(self.view()["held"])
