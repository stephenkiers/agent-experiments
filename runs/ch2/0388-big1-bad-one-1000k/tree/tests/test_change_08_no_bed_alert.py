"""Change 8: tell the organisers when someone has no bed; mail to a trip's contacts."""

import json

from club.settings import StartupProblem
from support import BOSS, ClubTest


class NoBedTest(ClubTest):
    config = {"no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"

    def rooms(self, beds):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": beds}]})

    def test_the_contacts_hear_once_about_each_person_without_a_bed(self):
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.assertEqual(self.mails("no_bed"), [])
        self.join(self.walk, self.bob)
        [mail] = self.mails("no_bed")
        self.assertEqual(mail["to"], BOSS)
        self.assertIn("Bob Ray", mail["body"])
        self.assertIn("Peak walk", mail["subject"] + mail["body"])
        self.join(self.walk, self.cat)
        self.ok("PATCH", f"{self.url}", {"title": "Peak walk"})
        self.assertEqual(len(self.mails("no_bed")), 2)
        self.assertIn("Cat Fox", self.mails("no_bed")[1]["body"])

    def test_again_only_after_a_bed_is_given_and_lost(self):
        self.rooms(2)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.rooms(1)                                   # Bob loses his bed
        self.assertEqual(len(self.mails("no_bed")), 1)
        self.rooms(1)
        self.assertEqual(len(self.mails("no_bed")), 1)
        self.rooms(2)                                   # a bed again
        self.rooms(1)                                   # and lost again
        self.assertEqual(len(self.mails("no_bed")), 2)

    def test_nothing_without_rooms_when_cancelled_or_started(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.mails("no_bed"), [])
        other = self.trip()
        self.ok("PUT", f"/trips/{other}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.join(other, self.ann)
        self.ok("POST", f"/trips/{other}/cancel")
        self.assertEqual(self.mails("no_bed"), [])
        third = self.trip(starts_at="2027-04-02T12:00:00Z")
        self.ok("PUT", f"/trips/{third}/rooms", {"rooms": [{"name": "Oak", "beds": 5}]})
        self.join(third, self.ann)
        self.join(third, self.bob)
        self.set_time("2027-04-03T12:00:00Z")
        self.ok("PUT", f"/trips/{third}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.assertEqual(self.mails("no_bed"), [])

    def test_one_mail_each_to_contacts_who_are_still_organisers(self):
        zed = self.member("Zed Poe", organiser=True)
        yan = self.member("Yan Fox", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [1, zed, yan]})
        self.ok("DELETE", f"/members/{yan}")
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(sorted(m["to"] for m in self.mails("no_bed")), [BOSS, "zed@example.org"])

    def test_with_no_contact_left_the_club_contact_then_the_first_organiser(self):
        zed = self.member("Zed Poe", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [zed]})
        self.ok("DELETE", f"/members/{zed}")
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual([m["to"] for m in self.mails("no_bed")], [BOSS])
        self.config = {"no_bed_alert": True, "club_contact": "club@example.org"}
        (self.data / "config.json").write_text(json.dumps(self.config))
        self.open()
        self.join(self.walk, self.cat)
        self.assertEqual([m["to"] for m in self.mails("no_bed")], [BOSS, "club@example.org"])


class NoBedSettingTest(ClubTest):
    def test_default_changes_nothing(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.join(walk, ann)
        self.join(walk, bob)
        self.assertEqual(self.mails("no_bed"), [])

    def test_other_values_stop_the_start(self):
        for bad in ["yes", 1, 0, None, []]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"no_bed_alert": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertEqual(len(str(caught.exception).splitlines()), 1)
