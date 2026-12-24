"""Holding the room plan: no room mail until it is released; waiting members get no room or meal mail."""

import json
import unittest

from club.notices import Notice
from support import ClubTest


class RoomHoldTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}/cabins"
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [
            {"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 2}]})

    def hold(self):
        self.ok("POST", f"{self.url}/hold")

    def release(self):
        self.ok("POST", f"{self.url}/release")

    def place(self, member, room):
        self.ok("POST", f"{self.url}/place", {"member_id": member, "room": room})

    def test_only_organisers_hold_and_release_and_the_trip_must_exist(self):
        self.refused(403, "POST", f"{self.url}/hold", who=self.ann)
        self.refused(403, "POST", f"{self.url}/release", who=self.ann)
        self.refused(404, "POST", "/trips/99/cabins/hold")
        self.refused(404, "POST", "/trips/99/cabins/release")

    def test_held_flag_is_shown_to_everyone_and_members_see_nothing(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.ok("GET", self.url, who=self.ann)["held"], False)
        self.assertEqual(self.ok("GET", self.url)["held"], False)
        self.hold()
        self.hold()  # again changes nothing
        self.assertEqual(self.ok("GET", self.url, who=self.ann), {"room": None, "mates": [], "held": True, "bed_price_pence": None})
        organiser_view = self.ok("GET", self.url)
        self.assertTrue(organiser_view["held"])
        self.assertEqual(organiser_view["rooms"][0]["occupants"][0]["member_id"], self.ann)
        self.release()
        self.release()
        self.assertEqual(self.ok("GET", self.url, who=self.ann)["room"], "Oak")

    def test_no_mail_while_held_then_one_catch_up_mail(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mailed("room"), ["ann", "bob"])
        self.hold()
        self.join(self.walk, self.cat)       # never told: gets "room" on release
        self.place(self.ann, "Elm")          # moved, told nothing yet
        self.place(self.ann, "Oak")          # moved twice, back where she was last told
        self.place(self.ann, "Elm")
        self.place(self.ann, "Oak")
        self.place(self.bob, "Oak")
        self.place(self.ann, "Elm")          # finally moved
        self.assertEqual(self.mailed("room"), ["ann", "bob"])
        self.assertEqual(self.mailed("roomchanged"), [])
        self.release()
        self.assertEqual(self.mailed("room"), ["ann", "bob", "cat"])
        self.assertEqual(self.mailed("roomchanged"), ["ann"])
        self.release()
        self.assertEqual(len(self.mails("room")) + len(self.mails("roomchanged")), 4)

    def test_hold_survives_export_and_old_exports_load_unheld(self):
        self.join(self.walk, self.ann)
        self.hold()
        exported = self.ok("GET", "/export")
        self.assertTrue(exported["trips"][0]["hut"]["held"] if isinstance(exported["trips"], list)
                        else list(exported["trips"].values())[0]["hut"]["held"])
        self.open()
        self.assertTrue(self.ok("GET", self.url, who=self.ann)["held"])
        trips = exported["trips"]
        for trip in (trips if isinstance(trips, list) else trips.values()):
            trip["hut"].pop("held")
        source = self.data / "old.json"
        source.write_text(json.dumps(exported))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.ok("GET", self.url, who=self.ann)["held"], False)

    def test_waiting_members_get_no_room_or_meal_mail_unless_contacts(self):
        boss_trip = self.trip(places=1, title="Small")
        self.join(boss_trip, self.ann)
        self.join(boss_trip, self.bob)       # waiting
        trip = self.office.record.trips[boss_trip]
        post = self.office.post
        record = self.office.record
        for kind in ("room", "roomchanged", "meal_allergy", "meal_cook_gone", "meal_topup"):
            self.assertEqual(post._letters_for(record, Notice(kind, self.bob, boss_trip, {}), self.office.clock.now()), [], kind)
            self.assertEqual(len(post._letters_for(record, Notice(kind, self.ann, boss_trip, {}), self.office.clock.now())), 1)
        trip.contacts.append(self.bob)
        self.assertEqual(len(post._letters_for(record, Notice("meal_topup", self.bob, boss_trip, {}), self.office.clock.now())), 1)
        # other mail to a waiting member is untouched
        trip.contacts.remove(self.bob)
        self.assertEqual(len(post._letters_for(record, Notice("cancelled", self.bob, boss_trip), self.office.clock.now())), 1)


if __name__ == "__main__":
    unittest.main()
