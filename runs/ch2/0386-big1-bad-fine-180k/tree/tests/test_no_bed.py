"""Change 8: organisers are told when someone going has no bed."""

import unittest

from support import AFTER, BOSS, ClubTest


class NoBedTest(ClubTest):
    config = {"no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()

    def rooms(self, *beds, trip=None):
        self.ok("PUT", f"/trips/{trip or self.walk}/rooms",
                {"rooms": [{"name": f"R{i}", "beds": b} for i, b in enumerate(beds)]})

    def test_contact_told_once_naming_person_and_trip(self):
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.assertEqual(self.mails("no_bed"), [])
        self.join(self.walk, self.bob)
        mails = self.mails("no_bed")
        self.assertEqual([m["to"] for m in mails], [BOSS])
        self.assertIn("Bob Ray", mails[0]["body"])
        self.assertIn("Peak walk", mails[0]["body"])
        self.join(self.walk, self.cat)
        self.assertEqual(len(self.mails("no_bed")), 2)
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "R0", "beds": 1}]})
        self.assertEqual(len(self.mails("no_bed")), 2)

    def test_told_again_only_after_getting_a_bed_and_losing_it(self):
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(len(self.mails("no_bed")), 1)
        self.rooms(2)  # Bob gets a bed
        self.assertEqual(len(self.mails("no_bed")), 1)
        self.rooms(1)  # and loses it
        self.assertEqual(len(self.mails("no_bed")), 2)

    def test_off_by_default(self):
        self.data.joinpath("config.json").write_text("{}")
        self.open()
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mails("no_bed"), [])

    def test_bad_value_stops_start(self):
        from club.settings import StartupProblem
        self.data.joinpath("config.json").write_text('{"no_bed_alert": "yes"}')
        with self.assertRaises(StartupProblem):
            self.open()

    def test_waiting_list_no_rooms_cancelled_and_started(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"places": 1})
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)  # waiting, not going
        self.assertEqual(self.mails("no_bed"), [])
        norooms = self.trip(title="Dry")
        self.join(norooms, self.ann)
        self.assertEqual(self.mails("no_bed"), [])
        cancelled = self.trip(title="Gone")
        self.rooms(1, trip=cancelled)
        self.join(cancelled, self.ann)
        self.ok("POST", f"/trips/{cancelled}/cancel")
        self.at(AFTER)
        self.assertEqual(self.mails("no_bed"), [])

    def test_goes_to_contacts_who_are_still_organisers_one_each(self):
        boss2 = self.member("Dee Organ", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1, boss2]})
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(sorted(m["to"] for m in self.mails("no_bed")), sorted([BOSS, "dee@example.org"]))

    def test_falls_back_to_club_contact_then_first_organiser(self):
        boss2 = self.member("Dee Organ", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [boss2]})
        self.ok("DELETE", f"/members/{boss2}")
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual([m["to"] for m in self.mails("no_bed")], [BOSS])
        self.data.joinpath("config.json").write_text('{"no_bed_alert": true, "club_contact": "club@example.org"}')
        self.open()
        self.join(self.walk, self.cat)
        self.assertEqual([m["to"] for m in self.mails("no_bed")], [BOSS, "club@example.org"])


if __name__ == "__main__":
    unittest.main()
