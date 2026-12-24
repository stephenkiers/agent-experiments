"""Change 8: tell the organisers when someone has no bed."""

import json

from club.settings import StartupProblem
from support import AFTER, BOSS, ClubTest


class NoBedTest(ClubTest):
    config = {"no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"

    def rooms(self, *beds):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": f"R{n}", "beds": b} for n, b in enumerate(beds)]})

    def test_contacts_are_told_once_per_person(self):
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.assertEqual(self.mails("no_bed"), [])
        self.join(self.walk, self.bob)
        mails = self.mails("no_bed")
        self.assertEqual([m["to"] for m in mails], [BOSS])
        self.assertIn("Bob Ray", mails[0]["body"])
        self.assertIn("Peak walk", mails[0]["subject"] + mails[0]["body"])
        self.join(self.walk, self.cat)
        self.join(self.walk, self.bob)
        self.assertEqual(len(self.mails("no_bed")), 2)
        self.office.tick()
        self.assertEqual(len(self.mails("no_bed")), 2)

    def test_told_again_only_after_getting_a_bed_and_losing_it(self):
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.leave(self.walk, self.ann)  # bob gets the bed
        self.join(self.walk, self.cat)
        self.assertEqual(len(self.mails("no_bed")), 2)  # bob, then cat
        self.join(self.walk, self.ann)
        self.assertEqual(len(self.mails("no_bed")), 3)
        self.rooms(1, 1)  # everyone... two beds for three people: one has a bed again
        self.assertEqual(len(self.mails("no_bed")), 3)
        self.rooms(1)  # beds lost again: the one who lost it is told
        self.assertEqual(len(self.mails("no_bed")), 4)

    def test_nothing_without_rooms_or_for_waiting_people(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.mails("no_bed"), [])
        walk = self.trip(places=1)
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "A", "beds": 1}]})
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.assertEqual(self.mails("no_bed"), [])

    def test_cancelled_trip_sends_nothing(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("POST", f"{self.url}/cancel")
        self.rooms(1)
        self.assertEqual(self.mails("no_bed"), [])

    def test_started_trip_sends_nothing(self):
        self.rooms(5)
        self.join(self.walk, self.ann)
        self.set_time(AFTER)
        self.office.tick()
        self.assertEqual(self.mails("no_bed"), [])

    def test_contacts_who_are_no_longer_organisers_are_skipped(self):
        two = self.ok("POST", "/members", {"email": "two@example.org", "name": "Two Org", "organiser": True})["id"]
        three = self.ok("POST", "/members", {"email": "three@example.org", "name": "Three Org", "organiser": True})["id"]
        self.ok("PATCH", self.url, {"contacts": [two, three]})
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(sorted(m["to"] for m in self.mails("no_bed")), ["three@example.org", "two@example.org"])
        self.ok("DELETE", f"/members/{two}")
        self.join(self.walk, self.cat)
        self.assertEqual(sorted(m["to"] for m in self.mails("no_bed"))[-1], "two@example.org")
        self.assertEqual(self.mailed("no_bed")[-1], "three")

    def test_fallback_is_the_club_contact_then_the_first_organiser(self):
        two = self.ok("POST", "/members", {"email": "two@example.org", "name": "Two Org", "organiser": True})["id"]
        self.ok("PATCH", self.url, {"contacts": [two]})
        self.ok("DELETE", f"/members/{two}")
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mailed("no_bed"), ["boss"])
        self.data.joinpath("config.json").write_text(json.dumps({"no_bed_alert": True,
                                                                 "club_contact": "club@example.org"}))
        self.open()
        self.join(self.walk, self.cat)
        self.assertEqual(self.mailed("no_bed"), ["boss", "club"])

    def test_default_changes_nothing_and_bad_values_stop_the_server(self):
        self.data.joinpath("config.json").write_text("{}")
        self.open()
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mails("no_bed"), [])
        for bad in ["yes", 1, None, []]:
            with self.subTest(bad=bad):
                self.data.joinpath("config.json").write_text(json.dumps({"no_bed_alert": bad}))
                with self.assertRaises(StartupProblem):
                    self.open()
