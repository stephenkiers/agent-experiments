"""Change 3: keep the room plan to ourselves until it is ready; waiting-list members get no room/meal mail."""

import json

from club.notices import Notice
from club import notices as tell
from support import ClubTest


class RoomHoldTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 2}]})

    def pin(self, member, room):
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": member, "room": room})

    def test_only_organisers_hold_and_release(self):
        self.refused(403, "POST", f"{self.url}/cabins/hold", {}, who=self.ann)
        self.refused(403, "POST", f"{self.url}/cabins/release", {}, who=self.ann)
        self.refused(404, "POST", "/trips/99/cabins/hold")
        self.refused(404, "POST", "/trips/99/cabins/release")

    def test_hold_and_release_are_idempotent_and_shown_in_the_plan(self):
        self.assertFalse(self.ok("GET", f"{self.url}/cabins", who=self.ann)["held"])
        self.assertFalse(self.ok("GET", f"{self.url}/cabins")["held"])
        self.ok("POST", f"{self.url}/cabins/hold")
        self.ok("POST", f"{self.url}/cabins/hold")
        self.assertTrue(self.ok("GET", f"{self.url}/cabins")["held"])
        self.ok("POST", f"{self.url}/cabins/release")
        self.ok("POST", f"{self.url}/cabins/release")
        self.assertFalse(self.ok("GET", f"{self.url}/cabins")["held"])

    def test_releasing_a_trip_that_was_never_held_changes_nothing(self):
        other = self.trip()
        before = self.ok("GET", "/export")["trips"]
        self.ok("POST", f"/trips/{other}/cabins/release")
        self.assertEqual(self.ok("GET", "/export")["trips"], before)

    def test_members_see_nothing_while_held_but_organisers_see_the_plan(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("POST", f"{self.url}/cabins/hold")
        self.assertEqual(self.ok("GET", f"{self.url}/cabins", who=self.ann),
                         {"room": None, "mates": [], "held": True})
        plan = self.ok("GET", f"{self.url}/cabins")
        self.assertEqual([o["member_id"] for o in plan["rooms"][0]["occupants"]], [self.ann, self.bob])

    def test_one_catch_up_mail_on_release(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mailed("room"), ["ann", "bob"])
        self.ok("POST", f"{self.url}/cabins/hold")
        self.join(self.walk, self.cat)                 # Elm, never told
        self.pin(self.bob, "Elm")                       # moved ...
        self.pin(self.bob, "Oak")                       # ... and back: nothing to say
        self.pin(self.ann, "Elm")                       # really moved
        self.join(self.walk, self.dan)
        self.assertEqual(self.mailed("room"), ["ann", "bob"])
        self.assertEqual(self.mails("roomchanged"), [])
        self.ok("POST", f"{self.url}/cabins/release")
        self.assertEqual(self.mailed("roomchanged"), ["ann"])
        self.assertEqual(sorted(self.mailed("room")), ["ann", "bob", "cat", "dan"])
        self.assertIn("Elm", self.mails("roomchanged")[0]["body"])
        self.ok("POST", f"{self.url}/cabins/release")
        self.assertEqual(len(self.mails("roomchanged")), 1)
        self.assertEqual(len(self.mails("room")), 4)

    def test_hold_survives_export_and_old_exports_are_not_held(self):
        self.ok("POST", f"{self.url}/cabins/hold")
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
        self.assertFalse(self.ok("GET", f"{self.url}/cabins")["held"])


class WaitingListMailTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def send(self, kind, member):
        trip = self.office.record.trips[self.walk]
        return self.office.post.send_letters(self.office.record, [Notice(kind, member, trip.id, {})],
                                             self.office.clock.now())

    def test_someone_only_waiting_hears_nothing_about_rooms_or_meals(self):
        for kind in (tell.ROOM_TOLD, tell.ROOM_MOVED, "meal_allergy", "meal_cook_gone", "meal_topup"):
            with self.subTest(kind=kind):
                self.assertEqual(self.send(kind, self.bob), [])
                self.assertEqual(len(self.send(kind, self.ann)), 1)

    def test_other_mail_still_reaches_them(self):
        self.assertEqual(len(self.send(tell.REMINDER, self.bob)), 1)

    def test_a_waiting_contact_still_hears(self):
        boss = self.member("Zed Poe", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1, boss]})
        self.join(self.walk, boss)       # waiting behind Ann and Bob
        trip = self.office.record.trips[self.walk]
        self.assertFalse(trip.is_going(boss))
        self.assertEqual(len(self.send("meal_cook_gone", boss)), 1)
