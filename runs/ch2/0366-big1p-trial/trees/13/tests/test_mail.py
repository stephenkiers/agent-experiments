"""Reminders, wording, reply addresses and mail that cannot be sent."""

import unittest
from datetime import datetime, timezone

from club.clock import Clock, club_time_text, read_time, write_time
from club.wording import Wording
from support import AFTER, BOSS, LATE, REMINDER, ClubTest


class ReminderTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def test_sent_once_to_those_going_at_nine_two_days_before(self):
        self.at("2027-04-29T07:59:59Z")
        self.assertEqual(self.mails("reminder"), [])
        self.at(REMINDER)
        self.office.tick()
        self.assertEqual(self.mailed("reminder"), ["ann"])
        mail = self.mails("reminder")[0]
        self.assertEqual(mail["subject"], "Reminder: Peak walk on Saturday 1 May 2027 at 09:00")
        self.assertIn("Hello Ann Lee,", mail["body"])
        self.assertEqual(mail["reply_to"], [BOSS])

    def test_someone_moving_up_later_is_reminded_at_once(self):
        self.at(REMINDER)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.mailed("reminder"), ["ann", "bob"])

    def test_restart_does_not_remind_again(self):
        self.at(REMINDER)
        self.open()
        self.office.tick()
        self.assertEqual(len(self.mails("reminder")), 1)

    def test_clock_jumping_past_the_start_sends_nothing(self):
        self.at(AFTER)
        self.assertEqual(self.mails("reminder"), [])

    def test_cancelled_trip_is_not_reminded(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.at(LATE)
        self.assertEqual(self.mails("reminder"), [])


class FailedMailTest(ClubTest):
    def test_failure_is_kept_and_the_action_still_happens(self):
        def broken(message):
            raise OSError("post is down")

        ann = self.member("Ann Lee")
        walk = self.trip()
        self.office.post.deliver = broken
        self.ok("POST", f"/trips/{walk}/signup", {"member_id": ann})
        failures = self.ok("GET", "/mail/failures")["failures"]
        self.assertEqual([(f["error"], f["message"]["kind"]) for f in failures], [("post is down", "booked")])
        self.assertEqual(self.standing(walk, ann), {"status": "going"})
        self.refused(403, "GET", "/mail/failures", who=ann)


class ReplyToTest(ClubTest):
    config = {"club_contact": "hello@example.org", "club_name": "Boots"}
    environ = {}

    def test_login_mail_replies_go_to_the_club_contact(self):
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        mail = self.mails("login")[0]
        self.assertEqual(mail["reply_to"], ["hello@example.org"])
        self.assertEqual(mail["subject"], "Your link to log in to Boots")


class WordingAndTimeTest(unittest.TestCase):
    def test_missing_template_uses_built_in_wording(self):
        from pathlib import Path
        subject, body = Wording.read(Path("/nonexistent")).write("cancelled", {"trip_title": "T"})
        self.assertEqual(subject, "T is cancelled")
        self.assertIn("$name", body)  # an unknown placeholder is left alone

    def test_times(self):
        self.assertEqual(write_time(read_time("2027-05-01T09:00:00+01:00")), "2027-05-01T08:00:00Z")
        self.assertEqual(write_time(read_time("2027-05-01T08:00:00")), "2027-05-01T08:00:00Z")
        winter = datetime(2027, 1, 2, 9, tzinfo=timezone.utc)
        self.assertEqual(club_time_text(winter, timezone.utc), "Saturday 2 January 2027 at 09:00")
        with self.assertRaises(ValueError):
            read_time("tomorrow")

    def test_clock_keeps_the_last_good_time_while_the_file_is_rewritten(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "now.txt"
            clock = Clock(Path(folder))
            path.write_text("2027-05-01T08:00:00Z")
            first = clock.now()
            path.write_text("")
            self.assertEqual(clock.now(), first)


if __name__ == "__main__":
    unittest.main()
