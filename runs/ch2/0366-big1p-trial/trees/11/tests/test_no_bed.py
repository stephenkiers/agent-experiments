"""The contacts hear when someone going has no bed."""

import unittest

from club.settings import StartupProblem
from support import AFTER, BOSS, ClubTest


class NoBedTest(ClubTest):
    config = {"no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()

    def rooms(self, beds):
        rooms = [{"name": "Oak", "beds": beds}] if beds else []
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": rooms})

    def fill(self):
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def test_told_once_even_after_a_restart(self):
        self.fill()
        self.office.tick()
        self.open()
        self.office.tick()
        mail, = self.mails("no_bed")
        self.assertEqual(mail["to"], BOSS)
        self.assertEqual(mail["subject"], "Bob Ray has no bed on Peak walk")

    def test_told_again_only_after_having_had_a_bed(self):
        self.fill()
        self.rooms(2)
        self.assertEqual(len(self.mails("no_bed")), 1)
        self.rooms(1)
        self.assertEqual(len(self.mails("no_bed")), 2)

    def test_no_rooms_no_mail(self):
        self.join(self.walk, self.ann)
        self.rooms(0)
        self.assertEqual(self.mails("no_bed"), [])

    def test_cancelled_and_started_trips_send_nothing(self):
        other = self.trip(title="Fell walk")
        self.ok("POST", f"/trips/{other}/cancel")
        for trip in (other, self.walk):
            if trip == self.walk:
                self.join(trip, self.ann)
                self.join(trip, self.bob)
                self.set_time(AFTER)
            self.call("PUT", f"/trips/{trip}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.office.tick()
        self.assertEqual(self.mails("no_bed"), [])

    def test_each_contact_still_an_organiser_gets_one(self):
        kim = self.member("Kim Day", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1, kim]})
        self.fill()
        self.assertEqual(self.mailed("no_bed"), ["boss", "kim"])

    def test_club_contact_or_first_organiser_stands_in(self):
        kim = self.member("Kim Day", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [kim]})
        self.ok("DELETE", f"/members/{kim}")
        self.fill()
        self.assertEqual(self.mailed("no_bed"), ["boss"])
        (self.data / "config.json").write_text('{"no_bed_alert": true, "club_contact": "hut@example.org"}')
        self.open()
        self.rooms(2)
        self.rooms(1)
        self.assertEqual(self.mailed("no_bed"), ["boss", "hut"])

    def test_meal_mail_to_contacts_has_the_same_stand_in(self):
        kim = self.member("Kim Day", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [kim]})
        self.ok("DELETE", f"/members/{kim}")
        self.join(self.walk, self.ann)
        meal = self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Supper", "kind": "dinner"})["id"]
        self.ok("POST", f"/trips/{self.walk}/meals/{meal}/volunteer", {"role": "cook"}, who=self.ann)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.mailed("meal_cook_gone"), ["boss"])

    def test_setting_must_be_true_or_false(self):
        for value in ('"yes"', "1", "null"):
            (self.data / "config.json").write_text('{"no_bed_alert": %s}' % value)
            with self.assertRaisesRegex(StartupProblem, "no bed alert"):
                self.open()


class NoBedOffTest(ClubTest):
    def test_off_by_default(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.join(walk, self.member("Bob Ray"))
        self.assertEqual(self.mails("no_bed"), [])


if __name__ == "__main__":
    unittest.main()
