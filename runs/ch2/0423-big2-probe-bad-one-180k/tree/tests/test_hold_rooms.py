"""Holding the room plan back until it is ready; waiting members get no room or meal mail."""

import unittest

from support import ClubTest


class HoldRoomsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}/cabins"
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1}, {"name": "Elm", "beds": 1}]})

    def test_only_organisers_hold_and_release(self):
        self.refused(403, "POST", self.url + "/hold", who=self.ann)
        self.refused(403, "POST", self.url + "/release", who=self.ann)
        self.refused(404, "POST", "/trips/99/cabins/hold")
        self.refused(404, "POST", "/trips/99/cabins/release")

    def test_held_plan_is_hidden_and_silent_then_one_mail_each(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.mailed("room"), ["ann"])
        self.assertFalse(self.ok("GET", self.url, who=self.ann)["held"])
        self.ok("POST", self.url + "/hold")
        self.ok("POST", self.url + "/hold")
        self.join(self.walk, self.bob)
        self.assertEqual(self.ok("GET", self.url, who=self.bob), {"room": None, "mates": [], "held": True})
        view = self.ok("GET", self.url)
        self.assertTrue(view["held"])
        self.assertEqual([r["name"] for r in view["rooms"] if r["occupants"]], ["Oak", "Elm"])
        self.assertEqual(self.mailed("room"), ["ann"])
        self.ok("POST", self.url + "/release")
        self.ok("POST", self.url + "/release")
        self.assertEqual(self.mailed("room"), ["ann", "bob"])
        self.assertEqual(self.mailed("roomchanged"), [])
        self.assertEqual(self.ok("GET", self.url, who=self.bob)["room"], "Elm")

    def test_a_changed_room_gets_roomchanged_on_release(self):
        self.join(self.walk, self.ann)
        self.ok("POST", self.url + "/hold")
        self.ok("POST", self.url + "/place", {"member_id": self.ann, "room": "Elm"})
        self.ok("POST", self.url + "/release")
        self.assertEqual(self.mailed("roomchanged"), ["ann"])

    def test_a_waiting_member_is_not_sent_room_or_meal_mail_unless_a_contact(self):
        from club import audit
        from club.audit import Entry
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        record = self.office.record
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}", who=self.cat)["me"]["status"], "waiting")
        for kind in (audit.ROOM_TOLD, audit.ROOM_MOVED, "meal_topup", "meal_allergy", "meal_cook_gone"):
            row = Entry(kind, self.cat, self.walk, {"room": "Oak", "mates": "x", "meal_name": "m", "items": "i",
                                                    "allergen": "a", "role": "cook"})
            self.assertEqual(self.office.post.count(record, [row], None), [], kind)
            record.trips[self.walk].contacts.append(self.cat)
            self.assertEqual(len(self.office.post.count(record, [row], None)), 1, kind)
            record.trips[self.walk].contacts.pop()

    def test_held_state_is_exported_and_old_exports_load(self):
        self.ok("POST", self.url + "/hold")
        data = self.ok("GET", "/export")
        self.assertTrue(data["trips"][0]["hut"]["held"])
        del data["trips"][0]["hut"]["held"]
        import json
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertFalse(self.ok("GET", self.url)["held"])


if __name__ == "__main__":
    unittest.main()
