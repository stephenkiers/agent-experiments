"""Reminders, trip changes, the history log, mail failures and templates."""
import os
import sys
import time
import types
from unittest import mock

from club import mail
from tests.support import BOSS, ClubTest


class TimedTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary Oakes")
        self.ann = self.member("Ann Bell")
        self.walk = self.trip(places=1)

    def reminders(self):
        return self.mail("reminder")


class Reminders(TimedTest):
    def test_sent_two_days_before_at_nine_club_time_to_those_going(self):
        self.signup(self.walk, self.mary)
        self.signup(self.walk, self.ann)
        self.at("2027-04-29T07:59:00Z")
        self.assertEqual(self.reminders(), [])
        self.at("2027-04-29T08:00:00Z")  # 09:00 in London summer time
        self.at("2027-04-29T09:00:00Z")
        [message] = self.reminders()
        self.assertEqual(message["to"], self.mary["email"])
        self.assertIn("09:00", message["body"])
        self.assertIn("drop out", message["body"].lower())
        self.assertEqual(message["reply_to"], [BOSS])

    def test_late_signup_is_reminded_at_once_and_only_once(self):
        self.at("2027-04-29T12:00:00Z")
        self.signup(self.walk, self.mary)
        self.assertEqual(len(self.reminders()), 1)
        self.dropout(self.walk, self.mary)
        self.signup(self.walk, self.mary)
        self.restart()
        self.app.tick()
        self.assertEqual(len(self.reminders()), 1)

    def test_due_while_server_was_down_goes_out_on_restart(self):
        self.signup(self.walk, self.mary)
        self.app.close()
        self.clock("2027-04-30T08:00:00Z")
        self.start()
        self.app.tick()
        self.assertEqual(len(self.reminders()), 1)

    def test_new_time_is_told_to_all_and_reminded_afresh(self):
        self.signup(self.walk, self.mary)
        self.signup(self.walk, self.ann)
        self.at("2027-04-29T09:00:00Z")
        self.call("PATCH", f"/trips/{self.walk}", {"starts_at": "2027-05-08T08:00:00Z"}, self.boss)
        self.assertEqual(len(self.mail("time_changed")), 2)
        self.at("2027-05-06T08:00:00Z")
        self.assertEqual(len(self.reminders()), 2)


class Trips(TimedTest):
    def test_cancelled_trip_stays_listed_and_everyone_is_told(self):
        self.signup(self.walk, self.mary)
        self.signup(self.walk, self.ann)
        self.call("POST", f"/trips/{self.walk}/cancel", {}, self.boss)
        self.assertEqual(len(self.mail("cancelled")), 2)
        [trip] = self.call("GET", "/trips", who=self.mary)["trips"]
        self.assertTrue(trip["cancelled"])
        self.assertEqual(self.signup(self.walk, self.mary, 409)["error"], "trip_cancelled")
        self.at("2027-04-30T08:00:00Z")
        self.assertEqual(self.reminders(), [])

    def test_title_change_sends_nothing(self):
        self.signup(self.walk, self.mary)
        before = len(self.mail())
        self.call("PATCH", f"/trips/{self.walk}", {"title": "New"}, self.boss)
        self.assertEqual(len(self.mail()), before)

    def test_upcoming_soonest_first_and_past_only_when_asked(self):
        sooner = self.trip(starts_at="2027-04-10T08:00:00Z")
        ids = lambda q="": [t["id"] for t in self.call("GET", "/trips" + q, who=self.mary)["trips"]]
        self.assertEqual(ids(), [sooner, self.walk])
        self.at("2027-04-11T08:00:00Z")
        self.assertEqual(ids(), [self.walk])
        self.assertEqual(ids("?past=true"), [sooner, self.walk])

    def test_bad_trips_are_refused(self):
        for change in ({"title": " "}, {"places": 0}, {"places": True},
                       {"starts_at": "2027-03-01T08:00:00Z"}, {"starts_at": "soon"}):
            body = {"title": "a", "starts_at": "2027-05-01T08:00:00Z", "places": 1, **change}
            self.call("POST", "/trips", body, self.boss, 400)

    def test_replies_go_to_contacts_else_the_club(self):
        self.app.config["club_contact"] = "club@club.example"
        self.call("PATCH", f"/trips/{self.walk}", {"contacts": []}, self.boss)
        self.signup(self.walk, self.mary)
        self.assertEqual(self.mail("signed_up")[0]["reply_to"], ["club@club.example"])
        self.call("PATCH", f"/trips/{self.walk}", {"contacts": [self.mary["member_id"]]},
                  self.boss, 400)

    def test_log_shows_who_did_what(self):
        self.signup(self.walk, self.mary)
        self.dropout(self.walk, self.boss, member_id=self.mary["member_id"])
        entry = self.call("GET", "/log", who=self.boss)["log"][-1]
        self.assertEqual(entry, {"at": "2027-04-01T08:00:00Z", "by": BOSS,
                                 "action": "dropped_out", "member": self.mary["email"],
                                 "trip_id": self.walk})
        self.call("GET", "/log", who=self.mary, expect=403)


class Mail(TimedTest):
    def failures(self):
        return self.call("GET", "/mail/failures", who=self.boss)["failures"]

    def test_failed_mail_does_not_lose_the_signup_and_is_retried_for_a_day(self):
        def broken(message):
            raise OSError("mail is down")
        working, self.app.mailer.send = self.app.mailer.send, broken
        self.assertEqual(self.signup(self.walk, self.mary), {"status": "going"})
        [failed] = self.failures()
        self.assertEqual((failed["to"], failed["attempts"], failed["retrying"]),
                         (self.mary["email"], 1, True))
        self.at("2027-04-01T08:05:00Z")
        self.assertEqual(self.failures()[0]["attempts"], 2)
        self.at("2027-04-02T08:05:00Z")
        self.assertFalse(self.failures()[0]["retrying"])
        self.app.mailer.send = working
        self.at("2027-04-03T08:00:00Z")
        self.assertEqual(self.mail("signed_up"), [])

    def test_retry_that_succeeds_leaves_the_list(self):
        working = self.app.mailer.send
        self.app.mailer.send = mock.Mock(side_effect=OSError("down"))
        self.signup(self.walk, self.mary)
        self.app.mailer.send = working
        self.at("2027-04-01T08:05:00Z")
        self.assertEqual(len(self.mail("signed_up")), 1)
        self.assertEqual(self.failures(), [])

    def test_mail_sender_setting_names_a_module(self):
        sent = []
        module = types.SimpleNamespace(send=sent.append)
        with mock.patch.dict(sys.modules, {"fake_sender": module}), \
                mock.patch.dict(os.environ, {"MAIL_SENDER": "fake_sender"}):
            self.restart()
            self.call("POST", "/login/request", {"email": self.mary["email"]})
        self.assertEqual(sent[0]["kind"], "login")

    def test_every_shipped_template_is_usable(self):
        for kind in mail.DEFAULTS:
            with open(os.path.join(mail.TEMPLATE_DIR, kind + ".txt"), encoding="utf-8") as f:
                mail.parse_template(kind, f.read())

    def test_reworded_template_applies_and_a_broken_one_falls_back(self):
        folder = os.path.join(self.dir, "words")
        os.mkdir(folder)
        with mock.patch.object(mail, "TEMPLATE_DIR", folder):
            with open(os.path.join(folder, "signed_up.txt"), "w") as f:
                f.write("Subject: Hooray\n\nSee you, {name}.\n")
            self.signup(self.walk, self.mary)
            self.assertEqual(self.mail("signed_up")[-1]["subject"], "Hooray")
            with open(os.path.join(folder, "signed_up.txt"), "w") as f:
                f.write("Subject: Hooray\n\nSee you, {nmae}.\n")
            self.call("PATCH", f"/trips/{self.walk}", {"places": 2}, self.boss)
            self.signup(self.walk, self.ann)
        self.assertIn("Ann Bell", self.mail("signed_up")[-1]["body"])
        with open(os.path.join(self.dir, "server.log")) as f:
            self.assertIn("signed_up", f.read())


class Background(TimedTest):
    def test_reminder_goes_out_within_two_seconds_with_no_request(self):
        self.signup(self.walk, self.mary)
        self.app.start()
        self.clock("2027-04-29T08:00:00Z")
        deadline = time.monotonic() + 2
        while not self.reminders() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.reminders()), 1)
