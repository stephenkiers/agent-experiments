"""Bookings that need no bed: `bed` on sign-up, and how rooms, sheet, views and export treat it."""

import json
import unittest

from club.records import Booking
from support import AFTER, START, ClubTest


class BedNeededTest(ClubTest):
    config = {"no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()

    def rooms(self, *beds):
        self.ok("PUT", f"/trips/{self.walk}/rooms",
                {"rooms": [{"name": n, "beds": b} for n, b in zip(("Oak", "Elm"), beds)]})

    def signup(self, member, **body):
        return self.ok("POST", f"/trips/{self.walk}/signup", body, who=member)

    def plan(self):
        view = self.ok("GET", f"/trips/{self.walk}/cabins")
        return {r["name"]: [o["member_id"] for o in r["occupants"]] for r in view["rooms"]}, \
            [u["member_id"] for u in view["unplaced"]]

    def test_bed_must_be_true_or_false(self):
        for bad in ("no", 0, 1, []):
            self.assertTrue(self.refused(400, "POST", f"/trips/{self.walk}/signup", {"bed": bad}, who=self.ann))
        self.signup(self.ann)
        self.assertTrue(self.refused(400, "POST", f"/trips/{self.walk}/signup", {"bed": "x"}, who=self.ann))

    def test_no_bed_takes_a_place_but_not_a_bed_and_is_shown(self):
        self.rooms(1)
        self.signup(self.ann, bed=False, guest_name="Gus")
        self.signup(self.bob)
        self.assertEqual(self.plan(), ({"Oak": [self.bob]}, []))
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["places_taken"], 3)
        going = {g["member_id"]: g["bed"] for g in self.ok("GET", f"/trips/{self.walk}")["going"]}
        self.assertEqual(going, {self.ann: False, self.bob: True})
        self.assertFalse(self.ok("GET", "/me/trips", who=self.ann)["trips"][0]["bed"])
        self.assertTrue(self.ok("GET", "/me/trips", who=self.bob)["trips"][0]["bed"])
        self.assertEqual(self.mailed("room"), ["bob"])
        self.assertEqual(self.mails("no_bed"), [])

    def test_sheet_line_says_no_bed_needed(self):
        self.rooms(1)
        self.signup(self.ann, bed=False, guest_name="Gus")
        self.signup(self.bob)
        text = self.ok("GET", f"/trips/{self.walk}/sheet")["text"]
        self.assertIn("Ann Lee + Gus, no bed needed\n", text)
        self.assertIn("Bob Ray, Oak\n", text)

    def test_changing_the_bed_and_leaving_it_alone(self):
        self.rooms(1)
        self.signup(self.ann)
        self.signup(self.bob)
        self.assertEqual(self.plan(), ({"Oak": [self.ann]}, [self.bob]))
        self.signup(self.ann, bed=False)  # gives up the bed at once
        self.assertEqual(self.plan(), ({"Oak": [self.bob]}, []))
        self.signup(self.ann)  # left out: as it was
        self.assertFalse(self.ok("GET", "/me/trips", who=self.ann)["trips"][0]["bed"])
        self.signup(self.ann, bed=True)  # no bed free: unplaced
        self.assertEqual(self.plan(), ({"Oak": [self.bob]}, [self.ann]))
        self.signup(self.bob, bed=False)
        self.assertEqual(self.plan(), ({"Oak": [self.ann]}, []))

    def test_coming_back_to_needing_a_bed_is_told_like_a_newcomer(self):
        self.rooms(2)
        self.signup(self.ann, bed=False)
        self.signup(self.bob)
        self.signup(self.cat)
        self.signup(self.ann, bed=True)  # arrives after Cat: no bed left
        self.assertEqual(self.plan(), ({"Oak": [self.bob, self.cat]}, [self.ann]))
        self.assertEqual(self.mailed("no_bed"), ["boss"])
        self.signup(self.bob, bed=False)
        self.assertEqual(self.plan()[0], {"Oak": [self.cat, self.ann]})
        self.assertEqual(self.mailed("room").count("ann"), 1)
        self.assertEqual(self.mailed("roomchanged"), [])

    def test_waiting_booking_can_choose_and_keeps_it_when_moving_up(self):
        trip = self.trip(places=1)
        self.ok("POST", f"/trips/{trip}/signup", {}, who=self.ann)
        self.ok("POST", f"/trips/{trip}/signup", {"bed": False}, who=self.bob)
        self.ok("POST", f"/trips/{trip}/signup", {"bed": True}, who=self.bob)
        self.ok("POST", f"/trips/{trip}/signup", {"bed": False}, who=self.bob)
        self.ok("POST", f"/trips/{trip}/dropout", {}, who=self.ann)
        self.assertEqual(self.standing(trip, self.bob), {"status": "going"})
        self.assertFalse(self.ok("GET", "/me/trips", who=self.bob)["trips"][0]["bed"])

    def test_a_group_does_not_wait_for_someone_who_needs_no_bed(self):
        self.rooms(2)
        self.ok("POST", f"/trips/{self.walk}/cabins/together", {"member_ids": [self.ann, self.bob, self.cat]})
        self.signup(self.cat, bed=False)
        self.signup(self.ann)
        self.assertEqual(self.plan()[0], {"Oak": []})  # Bob is not yet going
        self.signup(self.bob)
        self.assertEqual(self.plan()[0], {"Oak": [self.ann, self.bob]})

    def test_organiser_cannot_put_a_bedless_booking_in_a_room(self):
        self.rooms(1)
        self.signup(self.ann, bed=False)
        self.refused(409, "POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Oak"})

    def test_after_signups_close_but_not_after_the_start(self):
        self.config = {}
        self.signup(self.ann)
        self.set_time("2027-05-01T07:00:00Z")
        self.signup(self.ann, bed=False)
        self.set_time(AFTER)
        self.assertTrue(self.refused(409, "POST", f"/trips/{self.walk}/signup", {"bed": True}, who=self.ann))
        self.assertTrue(self.refused(409, "POST", f"/trips/{self.walk}/signup", {"bed": False}, who=self.ann))
        self.signup(self.ann)
        self.assertIs(self.ok("GET", "/export")["trips"][0]["going"][0]["bed"], False)

    def test_choice_survives_cancel_restore_and_export(self):
        self.signup(self.ann, bed=False)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertFalse(self.ok("GET", "/me/trips", who=self.ann)["trips"][0]["bed"])
        data = self.ok("GET", "/export")
        self.assertIs(data["trips"][0]["going"][0]["bed"], False)

    def test_an_older_export_means_everyone_needs_a_bed(self):
        self.signup(self.ann)
        data = self.ok("GET", "/export")
        for booking in data["trips"][0]["going"]:
            del booking["bed"]
        self.assertTrue(Booking.from_dict(data["trips"][0]["going"][0]).bed)
        data.pop("exported_at")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        (self.data / "club.json").unlink(missing_ok=True)
        self.open(IMPORT_FILE=str(source))
        self.assertTrue(self.ok("GET", "/me/trips", who=self.ann)["trips"][0]["bed"])


if __name__ == "__main__":
    unittest.main()
