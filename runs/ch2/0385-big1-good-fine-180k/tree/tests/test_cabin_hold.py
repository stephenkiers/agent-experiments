"""Holding the room plan back until it is ready."""

import json
import unittest

from club import notices as tell
from club.notices import Notice
from support import ClubTest


class CabinHoldTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}/cabins"

    def rooms(self, *specs):
        self.ok("PUT", f"/trips/{self.walk}/rooms",
                {"rooms": [{"name": n, "beds": b} for n, b in specs]})

    def test_only_organisers_hold_and_release_and_unknown_trip_is_404(self):
        for action in ("hold", "release"):
            self.refused(403, "POST", f"{self.url}/{action}", who=self.ann)
            self.refused(404, "POST", f"/trips/99/cabins/{action}")
            self.ok("POST", f"{self.url}/{action}")

    def test_held_is_shown_and_members_see_nothing(self):
        self.rooms(("Oak", 2), ("Elm", 2))
        self.join(self.walk, self.ann)
        self.assertFalse(self.ok("GET", self.url)["held"])
        self.assertEqual(self.ok("GET", self.url, who=self.ann),
                         {"room": "Oak", "mates": [], "held": False})
        self.ok("POST", f"{self.url}/hold")
        self.ok("POST", f"{self.url}/hold")
        self.assertTrue(self.ok("GET", self.url)["held"])
        self.assertEqual(self.ok("GET", self.url, who=self.ann), {"room": None, "mates": [], "held": True})
        self.ok("POST", f"{self.url}/release")
        self.assertEqual(self.ok("GET", self.url, who=self.ann)["room"], "Oak")

    def test_no_mail_while_held_and_one_catch_up_mail_on_release(self):
        self.rooms(("Oak", 1), ("Elm", 1))
        self.join(self.walk, self.ann)            # told Oak
        self.assertEqual(self.mailed("room"), ["ann"])
        self.ok("POST", f"{self.url}/hold")
        self.join(self.walk, self.bob)            # Elm, unannounced
        self.assertEqual(self.mailed("room"), ["ann"])
        self.assertEqual(self.mailed("roomchanged"), [])
        self.ok("POST", f"{self.url}/release")
        self.assertEqual(self.mailed("room"), ["ann", "bob"])
        self.assertEqual(self.mailed("roomchanged"), [])
        self.ok("POST", f"{self.url}/release")
        self.assertEqual(len(self.mails()), len(self.mails("room")) + len(self.mails("login")))

    def test_moved_during_hold_gets_roomchanged_on_release(self):
        self.rooms(("Oak", 2), ("Elm", 1))
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mailed("room"), ["ann", "bob"])
        self.ok("POST", f"{self.url}/hold")
        self.ok("POST", f"{self.url}/place", {"member_id": self.bob, "room": "Elm"})
        self.assertEqual(self.mailed("roomchanged"), [])
        self.ok("POST", f"{self.url}/release")
        self.assertEqual(self.mailed("roomchanged"), ["bob"])
        self.assertEqual(self.mailed("room"), ["ann", "bob"])

    def test_nothing_on_release_when_room_is_the_one_last_told(self):
        self.rooms(("Oak", 2), ("Elm", 1))
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("POST", f"{self.url}/hold")
        self.ok("POST", f"{self.url}/place", {"member_id": self.bob, "room": "Elm"})
        self.ok("POST", f"{self.url}/place", {"member_id": self.bob, "room": "Oak"})
        self.ok("POST", f"{self.url}/release")
        self.assertEqual(self.mailed("roomchanged"), [])
        self.assertEqual(self.mailed("room"), ["ann", "bob"])

    def test_hold_survives_export_and_old_export_loads_not_held(self):
        self.rooms(("Oak", 1))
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
        self.assertFalse(self.ok("GET", self.url)["held"])

    def test_waiting_only_member_gets_no_room_or_meal_mail_unless_contact(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)            # cat is waiting
        trip = self.office.record.trips[self.walk]
        trip.contacts.append(self.cat)
        post = self.office.post
        now = self.office.clock.now()
        for kind in (tell.ROOM_TOLD, tell.ROOM_MOVED, "meal_allergy", "meal_topup"):
            self.assertEqual(len(post.write_letters(self.office.record, [Notice(kind, self.cat, self.walk)], now)), 1)
        trip.contacts.remove(self.cat)
        for kind in (tell.ROOM_TOLD, tell.ROOM_MOVED, "meal_allergy", "meal_topup"):
            self.assertEqual(post.write_letters(self.office.record, [Notice(kind, self.cat, self.walk)], now), [])
        self.assertEqual(len(post.write_letters(self.office.record, [Notice(tell.ROOM_TOLD, self.ann, self.walk)], now)), 1)


if __name__ == "__main__":
    unittest.main()
