"""The mail to a trip's contacts when someone has no bed, and who counts as a contact."""

import json
import unittest

from club.settings import StartupProblem
from support import AFTER, ClubTest


class NoBedFixture(ClubTest):
    config = {"no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()

    def rooms(self, beds):
        rooms = [{"name": "Oak", "beds": beds}] if beds else []
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": rooms})


class NoBedTest(NoBedFixture):
    def test_contacts_are_told_once_and_again_after_a_bed_is_lost(self):
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.office.tick()
        self.open()
        self.office.tick()
        self.assertEqual(self.mailed("no_bed"), ["boss"])
        mail = self.mails("no_bed")[0]
        self.assertIn("Bob Ray", mail["body"])
        self.assertIn("Peak walk", mail["body"])
        self.rooms(2)
        self.assertEqual(len(self.mails("no_bed")), 1)
        self.rooms(1)
        self.assertEqual(len(self.mails("no_bed")), 2)

    def test_dropping_out_and_back_without_a_bed_does_not_tell_again(self):
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.leave(self.walk, self.bob)
        self.join(self.walk, self.bob)
        self.assertEqual(len(self.mails("no_bed")), 1)

    def test_held_rooms_still_tell(self):
        self.ok("POST", f"/trips/{self.walk}/cabins/hold", {})
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mailed("no_bed"), ["boss"])

    def test_no_rooms_cancelled_or_started_send_nothing(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("POST", f"/trips/{self.walk}/bunkmates", {"accessible": True}, who=self.ann)
        self.rooms(0)
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.rooms(1)
        late = self.trip()
        self.join(late, self.ann)
        self.join(late, self.bob)
        self.at(AFTER)
        self.ok("PUT", f"/trips/{late}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.assertEqual(self.mails("no_bed"), [])

    def test_contacts_who_are_no_longer_organisers_are_passed_over(self):
        dee = self.member("Dee Orr", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1, dee]})
        self.office.record.members[dee].organiser = False
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mailed("no_bed"), ["boss"])


class ClubContactTest(NoBedFixture):
    config = {"no_bed_alert": True, "club_contact": "desk@example.org"}

    def test_club_contact_is_told_when_no_contact_is_left(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": []})
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mailed("no_bed"), ["desk"])


class OffTest(NoBedFixture):
    config: dict = {}

    def test_off_by_default(self):
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mails("no_bed"), [])

    def test_a_bad_value_stops_the_start(self):
        for value in ("yes", 1, None):
            (self.data / "config.json").write_text(json.dumps({"no_bed_alert": value}))
            with self.assertRaises(StartupProblem):
                self.open()



class MealContactMailTest(ClubTest):
    config = {"club_contact": "desk@example.org"}

    def test_meal_mail_goes_to_the_club_contact_when_no_contact_is_left(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        self.ok("PATCH", f"/trips/{walk}", {"contacts": []})
        url = f"/trips/{walk}/meals"
        self.ok("POST", url, {"name": "Stew", "kind": "dinner", "cook": ann})
        self.leave(walk, ann)
        self.assertEqual(self.mailed("meal_cook_gone"), ["desk"])


if __name__ == "__main__":
    unittest.main()
