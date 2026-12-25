"""The wording of the mails and who they go to."""

import unittest
from datetime import datetime, timezone

from club import audit
from club.records import Booking, ClubRecord, Member, Trip
from club.settings import CLUB_DEFAULTS, ClubSettings
from club.wording import addresses, write_mail


class WordingTest(unittest.TestCase):
    def setUp(self):
        self.settings = ClubSettings(**CLUB_DEFAULTS)
        self.boss = Member(1, "boss@example.org", "Boss", "", True)
        self.ann = Member(2, "ann@example.org", "Ann Lee", "", False)
        self.trip = Trip(1, "Peak walk", datetime(2027, 5, 1, 8, tzinfo=timezone.utc), 3, 1, [1],
                         going=[Booking(2)])
        self.record = ClubRecord({1: self.boss, 2: self.ann}, {1: self.trip})

    def test_reminder(self):
        subject, body = write_mail(self.record, audit.REMINDER, self.trip, self.ann, self.settings)
        self.assertEqual(subject, "Reminder: Peak walk on Saturday 1 May 2027 at 09:00")
        self.assertIn("Hello Ann Lee,", body)
        self.assertTrue(body.endswith("\n\nBoss\n"))

    def test_owe(self):
        subject, body = write_mail(self.record, audit.OWE, self.trip, self.ann, self.settings,
                                   amount="£20.00", payee="Bob Ray")
        self.assertEqual(subject, "You owe £20.00 for Peak walk")
        self.assertIn("Please pay Bob Ray £20.00.", body)

    def test_the_empty_place_alert_goes_to_the_contacts(self):
        self.assertEqual(addresses(self.record, audit.EMPTY_PLACE, self.trip, None, self.settings),
                         ["boss@example.org"])


if __name__ == "__main__":
    unittest.main()
