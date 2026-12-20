import json
import os
import sys
import tempfile
import types
import unittest

from support import ClubTest

from club import templates
from club.config import ConfigError


class ReminderTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann")

    def reminders(self):
        return self.mail("reminder", "ann@example.org")

    def test_sent_once_at_nine_club_time_even_across_a_restart(self):
        self.signup(self.trip(), self.ann)
        self.tick("2027-04-29T07:59:59Z")  # 08:59 in London
        self.assertEqual(self.reminders(), [])
        self.tick("2027-04-29T08:00:00Z")
        self.tick("2027-04-29T08:00:01Z")
        self.start()
        self.tick("2027-04-30T00:00:00Z")
        self.assertEqual(len(self.reminders()), 1)
        self.assertIn("Saturday 1 May 2027 at 09:00", self.reminders()[0]["body"])

    def test_late_sign_up_is_reminded_at_once_and_only_once(self):
        trip = self.trip()
        self.clock("2027-04-30T10:00:00Z")
        self.signup(trip, self.ann)
        self.dropout(trip, self.ann)
        self.signup(trip, self.ann)
        self.assertEqual(len(self.reminders()), 1)

    def test_a_new_time_gets_a_new_reminder(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.tick("2027-04-29T09:00:00Z")
        self.ok("PATCH", f"/trips/{trip}", self.boss, {"starts_at": "2027-05-08T08:00:00Z"})
        self.assertEqual(len(self.mail("time_changed")), 1)
        self.tick("2027-05-06T09:00:00Z")
        self.assertEqual(len(self.reminders()), 2)

    def test_cancelled_trip_is_listed_and_not_reminded(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.ok("POST", f"/trips/{trip}/cancel", self.boss)
        self.tick("2027-04-30T00:00:00Z")
        self.assertEqual(self.reminders(), [])
        self.assertEqual(len(self.mail("cancelled")), 1)
        self.assertTrue(self.ok("GET", "/trips", self.ann[1])["trips"][0]["cancelled"])


class MembersAndLoginTest(ClubTest):
    def test_links_are_limited_and_reveal_nothing(self):
        self.member("Ann")  # uses one of the three
        replies = [self.call("POST", "/login/request", data={"email": " ANN@example.org"})
                   for _ in range(4)]
        replies.append(self.call("POST", "/login/request", data={"email": "x@example.org"}))
        self.assertEqual(replies, [(200, {})] * 5)
        self.assertEqual(len(self.mail("login", "ann@example.org")), 3)
        self.assertEqual(self.mail(to="x@example.org"), [])

    def test_switched_off_member_is_logged_out_and_their_place_passed_on(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        before = len(self.mail(to="ann@example.org"))
        self.ok("DELETE", f"/members/{ann[0]}", self.boss)
        self.assertEqual(self.call("GET", "/trips", ann[1])[0], 401)
        self.assertEqual(self.show(trip, bob[1])["me"], {"status": "going"})
        self.assertEqual(len(self.mail(to="ann@example.org")), before)

    def test_duplicate_address_and_last_organiser_are_refused(self):
        self.member("Ann")
        data = {"email": "Ann @Example.org", "name": "Other"}
        self.assertEqual(self.call("POST", "/members", self.boss, data),
                         (409, {"error": "email_taken"}))
        self.assertEqual(self.call("DELETE", "/members/1", self.boss),
                         (409, {"error": "last_organiser"}))


class MailTest(ClubTest):
    def test_failed_mail_keeps_the_sign_up_and_is_retried_then_given_up(self):
        ann = self.member("Ann")
        trip = self.trip()

        def broken(message):
            raise OSError("mail is down")

        self.club.mail.sender = types.SimpleNamespace(send=broken)
        self.assertEqual(self.signup(trip, ann), {"status": "going"})
        self.club.mail.deliver_due()
        failures = self.ok("GET", "/mail/failures", self.boss)["failures"]
        self.assertEqual((failures[0]["kind"], failures[0]["retrying"]), ("signed_up", True))
        self.clock("2027-04-02T13:00:00Z")
        self.club.mail.deliver_due()
        self.assertFalse(self.ok("GET", "/mail/failures", self.boss)["failures"][0]["retrying"])

    def test_mail_sender_module_is_used(self):
        sent = []
        sys.modules["fake_sender"] = types.SimpleNamespace(send=sent.append)
        self.addCleanup(sys.modules.pop, "fake_sender")
        from club.mail import load_sender
        self.club.mail.sender = load_sender("fake_sender")
        self.ok("POST", "/login/request", data={"email": "boss@example.org"})
        self.club.mail.deliver_due()
        self.assertEqual(sent[0]["kind"], "login")

    def test_template_files_match_the_original_wording(self):
        for kind, (_, _, original) in templates.KINDS.items():
            with open(os.path.join(templates.FOLDER, f"{kind}.txt"), encoding="utf-8") as handle:
                self.assertEqual(handle.read(), original, f"{kind}.txt")

    def test_broken_template_falls_back(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "login.txt"), "w") as handle:
                handle.write("Subject: Hi\n\nThe link has been deleted\n")
            with self.assertLogs("club", "WARNING"):
                _, body = templates.render("login", {"name": "A", "link": "L"}, folder)
        self.assertIn("L", body)

    def test_mistake_in_settings_stops_startup(self):
        with open(os.path.join(self.dir, "config.json"), "w") as handle:
            json.dump({"reminder_hour": 24}, handle)
        with self.assertRaises(ConfigError):
            self.start()


if __name__ == "__main__":
    unittest.main()
