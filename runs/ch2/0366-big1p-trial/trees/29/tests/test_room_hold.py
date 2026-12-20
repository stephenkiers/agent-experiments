"""Holding back the room plan until it is ready, and no room or meal mail for the waiting list."""

import json
import unittest

from club.notices import Notice
from support import AFTER, ClubTest


class HoldTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.rooms("Oak", "Elm")

    def rooms(self, *names):
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": n, "beds": 3} for n in names]})

    def hold(self, verb="hold"):
        self.ok("POST", f"/trips/{self.walk}/cabins/{verb}")

    def place(self, member, room):
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": member, "room": room})

    def view(self, who=1):
        return self.ok("GET", f"/trips/{self.walk}/cabins", who=who)

    def room_mail(self):
        return self.mailed("room"), self.mailed("roomchanged")

    def test_only_organisers_and_only_real_trips(self):
        for verb in ("hold", "release"):
            self.refused(403, "POST", f"/trips/{self.walk}/cabins/{verb}", who=self.ann)
            self.refused(404, "POST", f"/trips/99/cabins/{verb}")

    def test_members_see_nothing_while_held(self):
        self.join(self.walk, self.ann)
        self.hold()
        self.hold()
        self.assertEqual(self.view(self.ann), {"room": None, "mates": [], "held": True, "bed_price_pence": None})
        self.assertTrue(self.view()["held"])
        self.assertEqual(self.view()["rooms"][0]["occupants"][0]["member_id"], self.ann)
        self.hold("release")
        self.assertEqual(self.view(self.ann), {"room": "Oak", "mates": [], "held": False, "bed_price_pence": None})

    def test_release_sends_one_mail_each_for_what_changed(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.hold()
        self.join(self.walk, self.cat)          # never told
        self.place(self.ann, "Elm")             # moved
        self.place(self.bob, "Elm")             # moved and moved back
        self.place(self.bob, "Oak")
        self.assertEqual(self.room_mail(), (["ann", "bob"], []))
        self.hold("release")
        self.hold("release")
        self.assertEqual(self.room_mail(), (["ann", "bob", "cat"], ["ann"]))

    def test_release_after_the_start_still_tells_people(self):
        self.hold()
        self.join(self.walk, self.ann)
        self.at(AFTER)
        self.hold("release")
        self.assertEqual(self.room_mail(), (["ann"], []))

    def test_release_of_a_cancelled_trip_sends_nothing(self):
        self.hold()
        self.join(self.walk, self.ann)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.hold("release")
        self.assertEqual(self.room_mail(), ([], []))

    def test_export_carries_the_hold_and_old_exports_load(self):
        self.hold()
        data = self.ok("GET", "/export")
        self.assertIs(data["trips"][0]["hut"]["held"], True)
        for held in (True, False):
            if not held:
                del data["trips"][0]["hut"]["held"]  # as made before this change
            source = self.data / f"export-{held}.json"
            source.write_text(json.dumps(data))
            fresh = self.data / f"fresh-{held}"
            fresh.mkdir()
            old, self.data = self.data, fresh
            self.set_time("2027-04-01T12:00:00Z")
            self.open(IMPORT_FILE=str(source))
            self.assertEqual(self.view()["held"], held)
            self.data = old

    def test_waiting_list_hears_nothing_of_rooms_or_meals_unless_a_contact(self):
        small = self.trip(places=1)
        other = self.member("Zed Poe", organiser=True)
        self.ok("PATCH", f"/trips/{small}", {"contacts": [1, other]})
        for who in (self.ann, self.bob, other):
            self.join(small, who)
        notices = [Notice(kind, who, small) for kind in ("room", "roomchanged", "meal_topup", "meal_allergy")
                   for who in (self.bob, other)]
        letters = self.office.post.write_letters(self.office.record, notices, self.office.clock.now())
        self.assertEqual({letter["to"] for letter in letters}, {"zed@example.org"})
        self.assertEqual(len(letters), 4)


if __name__ == "__main__":
    unittest.main()
