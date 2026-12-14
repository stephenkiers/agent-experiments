"""Tests that need no server: the rules, the settings, input checks and mail faults."""

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zoneinfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from club import mail, rules, validate  # noqa: E402
from club.app import App  # noqa: E402
from club.config import parse_settings  # noqa: E402
from club.errors import (  # noqa: E402
    ClockError,
    ConfigError,
    MailErrorCategory,
    MailSendError,
    Refused,
)
from club.models import Booking, BookingStatus, MailKind, Member  # noqa: E402

GOING, WAITING = BookingStatus.GOING, BookingStatus.WAITING


def booking(member_id, *guests, status=WAITING):
    member = Member(member_id, f"{member_id}@x.org", "A B", "", False, True)
    return Booking(1, member, status, guests, member_id)


class Rules(unittest.TestCase):
    def test_a_pair_is_passed_over_for_one_place(self):
        queue = [booking(1, "guest"), booking(2), booking(3)]
        self.assertEqual([b.member.id for b in rules.promotions(1, queue)], [2])
        self.assertEqual([b.member.id for b in rules.promotions(3, queue)], [1, 2])

    def test_over_full_has_negative_places(self):
        self.assertEqual(rules.free_places(1, [booking(1, "g", status=GOING)]), -1)

    def test_new_booking(self):
        self.assertIs(rules.new_booking_status(1, 1, False, False), GOING)
        self.assertIs(rules.new_booking_status(2, 1, False, False), WAITING)
        self.assertIs(rules.new_booking_status(1, 1, True, False), WAITING)
        self.assertIs(rules.new_booking_status(1, 0, False, True), GOING)

    def test_guest_needs_room(self):
        with self.assertRaises(Refused):
            rules.check_guest_addition(booking(1, status=GOING), 1, 0, False, False)
        with self.assertRaises(Refused):
            rules.check_guest_addition(booking(1, "g"), 1, 5, False, False)
        rules.check_guest_addition(booking(1, status=GOING), 1, 0, False, True)

    def test_reminder_is_nine_club_time_across_a_clock_change(self):
        start = dt.datetime(2027, 3, 29, 8, tzinfo=dt.timezone.utc)
        due = rules.reminder_due_at(start, zoneinfo.ZoneInfo("Europe/London"), 2, 9)
        self.assertEqual(due.astimezone(dt.timezone.utc).hour, 9)   # still winter time


class Settings(unittest.TestCase):
    def test_bad_settings_are_refused(self):
        for bad in ([], {"late_window_hour": 1}, {"reminder_hour": 24}, {"max_guests": True},
                    {"timezone": "Mars/Base"}, {"club_contact": "nobody"},
                    {"login_url": "ftp://x"}):
            with self.subTest(bad), self.assertRaises(ConfigError):
                parse_settings(bad)
        self.assertEqual(parse_settings({"late_window_hours": 48}).late_window_hours, 48)

    def test_ids_are_never_cut_short(self):
        with self.assertRaises(Refused):
            validate.id_text("9" * 30, "id")


class WithData(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data)

    def write(self, name, content):
        with open(os.path.join(self.data, name), "w") as f:
            f.write(content)

    def app(self):
        app = App(self.data, "boss@example.org")
        self.addCleanup(app.close)
        return app

    def test_broken_config_stops_startup_with_one_line(self):
        for content in ('{"late_window_hours": 48,}', '{"reminder_hour": "nine"}'):
            self.write("config.json", content)
            done = subprocess.run(
                [sys.executable, "server.py"], cwd=ROOT, capture_output=True, text=True,
                timeout=20, env=dict(os.environ, PORT="8000", DATA_DIR=self.data,
                                     ORGANISER_EMAIL="boss@example.org"))
            self.assertNotEqual(done.returncode, 0)
            self.assertEqual(len(done.stderr.strip().splitlines()), 1, done.stderr)
            self.assertIn("config.json", done.stderr)

    def test_config_broken_while_running_refuses_work(self):
        app = self.app()
        self.write("config.json", "{")
        with self.assertRaises(ConfigError), app.unit():
            pass

    def test_bad_clock_fails(self):
        app = self.app()
        self.write("now.txt", "tomorrow")
        with self.assertRaises(ClockError), app.unit():
            pass

    def queue_one(self, app):
        with app.unit("req1") as unit:
            mail.queue(unit, "a@example.org", MailKind.LOGIN,
                       {"name": "A", "days": "7", "link": "L"}, reply_to=[])

    def failures(self, app):
        with app.unit() as unit:
            return mail.failures(unit, 10, 0)

    def test_send_error_is_kept_by_category(self):
        class Down:
            def send(self, message):
                raise MailSendError(MailErrorCategory.UNREACHABLE)

        app = self.app()
        self.queue_one(app)
        with self.assertLogs(level="ERROR") as logs:
            mail.deliver_due(app, Down())
        self.assertIn("request=req1", logs.output[0])
        failure, = self.failures(app)
        self.assertEqual((failure["error"], failure["retrying"]), ("unreachable", True))

    def test_unexpected_sender_fault_surfaces_without_losing_mail_or_leaking(self):
        class Broken:
            def send(self, message):
                raise RuntimeError("password=hunter2")

        app = self.app()
        self.queue_one(app)
        with self.assertLogs(level="ERROR") as logs, self.assertRaises(RuntimeError):
            mail.deliver_due(app, Broken())
        self.assertNotIn("hunter2", json.dumps([logs.output, self.failures(app)]))
        self.assertEqual(self.failures(app)[0]["error"], "unexpected")


if __name__ == "__main__":
    unittest.main()
