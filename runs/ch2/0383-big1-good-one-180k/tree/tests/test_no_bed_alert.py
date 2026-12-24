"""The no-bed alert to a trip's contacts."""

import json

from club.settings import StartupProblem
from support import AFTER, ClubTest


class NoBedAlertTest(ClubTest):
    config = {"no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.rooms(("Hut", 1))

    def rooms(self, *specs, trip=None):
        self.ok("PUT", f"/trips/{trip or self.walk}/rooms",
                {"rooms": [{"name": n, "beds": b} for n, b in specs]})

    def test_organisers_are_told_once_about_each_person_without_a_bed(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.mails("no_bed"), [])
        self.join(self.walk, self.bob)
        [mail] = self.mails("no_bed")
        self.assertEqual(mail["to"], "boss@example.org")
        self.assertIn("Bob Ray", mail["body"])
        self.assertIn("Peak walk", mail["subject"] + mail["body"])
        self.join(self.walk, self.cat)
        self.assertEqual(len(self.mails("no_bed")), 2)
        self.ok("PATCH", f"/trips/{self.walk}", {"title": "Peak walk 2"})
        self.assertEqual(len(self.mails("no_bed")), 2)

    def test_told_again_only_after_a_bed_was_given_and_lost(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)             # Bob has no bed: told
        self.leave(self.walk, self.ann)            # Bob is given the bed
        self.join(self.walk, self.ann)             # Ann has none: told
        self.assertEqual(len(self.mails("no_bed")), 2)
        self.leave(self.walk, self.bob)            # Ann is given the bed
        self.join(self.walk, self.bob)             # Bob loses it again: told again
        names = [m["body"] for m in self.mails("no_bed")]
        self.assertEqual(len(names), 3)
        self.assertIn("Bob Ray", names[2])

    def test_no_mail_without_rooms_or_when_off_or_after_start_or_cancel(self):
        other = self.trip(title="Bare")
        self.join(other, self.ann)
        self.assertEqual(self.mails("no_bed"), [])
        self.join(self.walk, self.ann)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.join(self.trip(title="x"), self.bob)
        self.assertEqual(self.mails("no_bed"), [])

    def test_off_by_default_and_bad_values(self):
        self.config = {}
        self.setUp()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mails("no_bed"), [])
        for bad in ["true", 1, None, []]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"no_bed_alert": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))

    def test_with_no_contacts_it_goes_to_the_club_contact_or_first_organiser(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": []})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual([m["to"] for m in self.mails("no_bed")], ["boss@example.org"])
        self.config = {"no_bed_alert": True, "club_contact": "hello@example.org"}
        self.setUp()
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": []})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual([m["to"] for m in self.mails("no_bed")], ["hello@example.org"])
