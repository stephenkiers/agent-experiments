"""Telling a trip's contacts when someone going has no bed."""

import json
import unittest

from support import ClubTest, AFTER
from test_rooms import RoomBase


class NoBedTest(RoomBase):
    config = {"no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.olive = self.member("Olive Green", organiser=True)

    def contacts(self, *ids):
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": list(ids)})

    def test_contacts_are_told_once_per_person(self):
        self.rooms(("Oak", 1, False))
        self.going(self.ann, self.bob)
        mails = self.mails("no_bed")
        self.assertEqual([m["to"] for m in mails], ["boss@example.org"])
        self.assertIn("Bob Ray", mails[0]["subject"])
        self.assertIn("Peak walk", mails[0]["subject"])
        self.going(self.cat)
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.assertEqual(len(self.mails("no_bed")), 2)  # Cat only; Bob is not told again

    def test_one_mail_each_to_contacts_who_are_organisers(self):
        self.contacts(1, self.olive)
        self.rooms(("Oak", 1, False))
        self.going(self.ann, self.bob)
        self.assertEqual(sorted(self.mailed("no_bed")), ["boss", "olive"])

    def test_contact_who_is_no_longer_an_organiser_is_skipped_then_club_contact_then_first_organiser(self):
        self.contacts(self.olive)
        self.ok("DELETE", f"/members/{self.olive}")
        self.rooms(("Oak", 1, False))
        self.going(self.ann, self.bob)
        self.assertEqual(self.mailed("no_bed"), ["boss"])

    def test_club_contact_is_the_fallback(self):
        self.contacts(self.olive)
        self.ok("DELETE", f"/members/{self.olive}")
        self.office.settings = type(self.office.settings)(**{**self.office.settings.__dict__,
                                                            "club_contact": "desk@example.org"})
        self.office.post.settings = self.office.settings
        self.rooms(("Oak", 1, False))
        self.going(self.ann, self.bob)
        self.assertEqual([m["to"] for m in self.mails("no_bed")], ["desk@example.org"])

    def test_told_again_only_after_a_bed_was_given_and_lost(self):
        self.rooms(("Oak", 1, False))
        self.going(self.ann, self.bob)
        self.assertEqual(len(self.mails("no_bed")), 1)
        self.leave(self.walk, self.ann)  # Bob gets Oak
        self.assertEqual(self.plan(), {"Oak": [self.bob]})
        self.going(self.ann)             # Ann has no bed now
        self.assertEqual(len(self.mails("no_bed")), 2)
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.assertEqual(len(self.mails("no_bed")), 3)  # Ann was seated, then lost the bed

    def test_no_mail_without_rooms_or_when_cancelled_or_started(self):
        self.going(self.ann, self.bob)
        self.assertEqual(self.mails("no_bed"), [])
        self.rooms()
        self.going(self.cat)
        self.assertEqual(self.mails("no_bed"), [])
        started = self.trip(title="Other")
        self.ok("PUT", f"/trips/{started}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.join(started, self.ann)
        self.assertEqual(self.mails("no_bed"), [])
        self.ok("POST", f"/trips/{started}/cancel", {})
        self.at(AFTER)
        self.assertEqual(self.mails("no_bed"), [])

    def test_held_plan_still_alerts(self):
        self.rooms(("Oak", 1, False))
        self.ok("POST", f"/trips/{self.walk}/cabins/hold")
        self.going(self.ann, self.bob)
        self.assertEqual(len(self.mails("no_bed")), 1)

    def test_remembered_across_a_restart(self):
        self.rooms(("Oak", 1, False))
        self.going(self.ann, self.bob)
        self.office.save_now()
        self.open()
        self.going(self.cat)
        self.assertEqual(len(self.mails("no_bed")), 2)


class NoBedOffTest(RoomBase):
    def test_default_sends_nothing_and_saves_nothing_new(self):
        self.rooms(("Oak", 1, False))
        self.going(self.ann, self.bob)
        self.assertEqual(self.mails("no_bed"), [])
        self.assertNotIn("alerted", json.dumps(self.office.record.to_dict()))


class NoBedSettingTest(ClubTest):
    def test_bad_values_stop_the_server(self):
        from club.settings import StartupProblem
        for bad in ("yes", 1, None, "true"):
            (self.data / "config.json").write_text(json.dumps({"no_bed_alert": bad}))
            with self.assertRaises(StartupProblem) as caught:
                self.open()
            self.assertNotIn("\n", str(caught.exception))


class ContactMailTest(RoomBase):
    def test_meal_mail_to_contacts_skips_non_organisers_and_falls_back(self):
        from datetime import datetime, timezone
        from club.notices import Notice
        olive = self.member("Olive Green", organiser=True)
        trip = self.office.record.trips[self.walk]
        trip.contacts[:] = [self.ann, olive]  # Ann is not an organiser
        post, record = self.office.post, self.office.record
        now = datetime(2027, 4, 1, tzinfo=timezone.utc)
        letters = post.write_letters(record, [Notice("meal_topup", None, self.walk)], now)
        self.assertEqual([l["to"] for l in letters], ["olive@example.org"])
        trip.contacts[:] = [self.ann]
        letters = post.write_letters(record, [Notice("meal_topup", None, self.walk)], now)
        self.assertEqual([l["to"] for l in letters], ["boss@example.org"])


if __name__ == "__main__":
    unittest.main()
