"""When the only contact made the call, the club hears of it instead."""

import json
import unittest

from support import ClubTest

INSIDE = "2027-04-27T23:00:00Z"
SENT_ON = "Sent to you because the trip's only contact did this."


class OnlyContactTest(ClubTest):
    config = {"dropout_alert_days": 3, "club_contact": "club@example.org"}

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=5)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.set_time(INSIDE)

    def take_off(self, member):
        self.ok("POST", f"/trips/{self.walk}/dropout", {"member_id": member})

    def test_goes_to_the_club_contact_with_the_line(self):
        self.take_off(self.ann)
        alerts = self.mails("dropout_alert")
        self.assertEqual([m["to"] for m in alerts], ["club@example.org"])
        self.assertTrue(alerts[0]["body"].rstrip().endswith(SENT_ON))

    def test_first_organiser_when_no_club_contact(self):
        (self.data / "config.json").write_text(json.dumps({"dropout_alert_days": 3}))
        self.open()
        olly = self.member("Olly Oak", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [olly]})
        self.take_off(self.ann)
        self.assertEqual(self.mailed("dropout_alert"), ["olly"])  # a contact, as before
        self.assertNotIn(SENT_ON, self.mails("dropout_alert")[0]["body"])
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1]})
        self.take_off(self.bob)   # the boss is the first organiser and the caller: nobody
        self.assertEqual(len(self.mails("dropout_alert")), 1)

    def test_own_address_gets_nothing(self):
        (self.data / "config.json").write_text(json.dumps({"dropout_alert_days": 3,
                                                           "club_contact": " BOSS@example.org"}))
        self.open()
        self.take_off(self.ann)
        self.assertEqual(self.mails("dropout_alert"), [])

    def test_two_contacts_as_before(self):
        olly = self.member("Olly Oak", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1, olly]})
        self.take_off(self.ann)
        alerts = self.mails("dropout_alert")
        self.assertEqual([m["to"] for m in alerts], ["olly@example.org"])
        self.assertNotIn(SENT_ON, alerts[0]["body"])

    def test_a_contact_who_left_does_not_stop_it(self):
        olly = self.member("Olly Oak", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1, olly]})
        self.ok("DELETE", f"/members/{olly}")
        self.take_off(self.ann)
        self.assertEqual([m["to"] for m in self.mails("dropout_alert")], ["club@example.org"])

    def test_no_contact_at_all_has_no_line(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": []})
        self.take_off(self.ann)
        alerts = self.mails("dropout_alert")
        self.assertEqual([m["to"] for m in alerts], ["club@example.org"])
        self.assertNotIn(SENT_ON, alerts[0]["body"])

    def test_one_mail_and_not_again(self):
        self.take_off(self.ann)
        self.take_off(self.ann)
        self.assertEqual(len(self.mails("dropout_alert")), 1)
        olly = self.member("Olly Oak", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1, olly]})
        self.assertEqual(len(self.mails("dropout_alert")), 1)

    def test_own_dropout_by_a_member_is_unchanged(self):
        self.leave(self.walk, self.bob)
        self.assertEqual([m["to"] for m in self.mails("dropout_alert")], ["boss@example.org"])


if __name__ == "__main__":
    unittest.main()
