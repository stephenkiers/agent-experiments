import json
import logging
import sys
import tempfile
import types
import unittest
from pathlib import Path

from helpers import LATE, ClubTest

from club import wording
from club.originals import ORIGINALS


class Reminders(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Ash")

    def test_sent_once_at_nine_club_time_even_after_restart(self):
        trip = self.trip()
        self.signup(self.ann, trip)
        self.at("2027-05-08T07:59:00Z")  # 08:59 in London (summer time)
        self.tick()
        self.assertEqual(self.mail("reminder"), [])
        self.app.close()
        self.at("2027-05-08T08:00:00Z")
        self.open_app()
        self.tick()
        self.tick()
        [reminder] = self.mail("reminder")
        self.assertIn("10 May 2027 at 09:00", reminder["body"])
        self.assertIn("drop out", reminder["body"])
        self.assertEqual(reminder["reply_to"], ["boss@example.org"])

    def test_late_signup_is_reminded_at_once_and_only_once(self):
        trip = self.trip()
        self.at(LATE)
        self.signup(self.ann, trip)
        self.assertEqual(len(self.mail("reminder")), 1)
        self.dropout(self.ann, trip)
        self.signup(self.ann, trip)
        self.assertEqual(len(self.mail("reminder")), 1)

    def test_new_time_means_new_reminder(self):
        trip = self.trip()
        self.at("2027-05-08T09:00:00Z")
        self.signup(self.ann, trip)
        self.call("PATCH", f"/trips/{trip}", self.boss, {"starts_at": "2027-05-09T08:00:00Z"})
        self.assertEqual(len(self.mail("time_changed")), 1)
        self.assertEqual(len(self.mail("reminder")), 2)


class Login(ClubTest):
    def test_three_links_an_hour_and_the_same_reply_for_strangers(self):
        ann = self.member("Ann Ash")  # uses one link
        for _ in range(5):
            self.assertEqual(self.call("POST", "/login/request", body={"email": " ANN@example.org"}), {})
        self.assertEqual(len(self.mail("login", ann["email"])), 3)
        self.assertEqual(self.call("POST", "/login/request", body={"email": "x@example.org"}), {})
        self.assertEqual(self.mail(to="x@example.org"), [])

    def test_same_address_is_refused(self):
        self.member("Ann Ash")
        self.refused("email_taken", "POST", "/members", self.boss,
                     {"email": "Ann @Example.org", "name": "Other"})

    def test_last_organiser_stays(self):
        self.refused("last_organiser", "DELETE", "/members/1", self.boss)


failing = types.ModuleType("failing_sender")
failing.broken = False


def _send(message):
    if failing.broken:
        raise OSError("mail is down")
    from club import outbox_sender
    outbox_sender.send(message)


failing.send = _send
sys.modules["failing_sender"] = failing


class MailDown(ClubTest):
    sender = "failing_sender"

    def test_signup_survives_and_mail_is_retried(self):
        self.addCleanup(setattr, failing, "broken", False)
        ann = self.member("Ann Ash")
        trip = self.trip()
        failing.broken = True
        with self.assertLogs("club", logging.WARNING):
            self.assertEqual(self.signup(ann, trip), {"status": "going"})
        [failure] = self.call("GET", "/mail/failures", self.boss)["failures"]
        self.assertEqual((failure["kind"], failure["retrying"]), ("signed_up", True))
        failing.broken = False
        self.at("2027-05-01T12:05:00Z")
        self.tick()
        self.assertEqual(len(self.mail("signed_up")), 1)
        self.assertEqual(self.call("GET", "/mail/failures", self.boss)["failures"], [])


class Templates(unittest.TestCase):
    def test_shipped_files_match_the_originals(self):
        for kind in wording.ALLOWED:
            text = (wording.TEMPLATE_DIR / f"{kind}.txt").read_text()
            self.assertEqual(text, ORIGINALS[kind], kind)
            wording.parse_template(kind, text)

    def test_broken_edit_falls_back(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "welcome.txt").write_text("Subject: Hi\n\nDear {nmae}\n")
            with self.assertLogs("club", logging.WARNING):
                subject, body = wording.render("welcome", {"name": "Ann"}, directory)
            self.assertIn("Ann", body)
            self.assertEqual(subject, "Welcome to the walking club")


if __name__ == "__main__":
    unittest.main()
