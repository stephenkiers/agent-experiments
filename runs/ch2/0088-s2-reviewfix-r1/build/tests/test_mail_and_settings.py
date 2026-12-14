"""Logging in, mail failures, and settings that are wrong."""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from contextlib import closing

from support import BOSS, ROOT, ServiceTestCase


class LoginLinks(ServiceTestCase):
    def test_are_limited_and_reveal_nothing(self) -> None:
        for _ in range(5):
            self.assertEqual(self.call("POST", "/login/request", {"email": " BOSS@example.org"}),
                             (200, {}))
        self.wait_for(lambda: len(self.mails("login", BOSS)) == 3)
        self.assertEqual(self.call("POST", "/login/request", {"email": "who@example.org"}),
                         (200, {}))
        self.assertEqual(self.mails(to="who@example.org"), [])

    def test_are_erased_from_the_queue_once_sent(self) -> None:
        def stored() -> list[str]:
            with closing(sqlite3.connect(self.data / "club.db")) as db:
                return [row[0] for row in db.execute("SELECT field_values FROM outgoing")]

        self.wait_for(lambda: stored() == ["{}"])


class MailFailures(ServiceTestCase):
    def failures(self) -> list[dict[str, object]]:
        found: list[dict[str, object]] = self.ok("GET", "/mail/failures")["failures"]
        return found

    def test_action_goes_through_and_the_mail_is_kept(self) -> None:
        trip, ann = self.trip(), self.member("Ann Archer")
        self.mail_down()
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann.id})
        self.assertEqual([f["to"] for f in self.failures()], [ann.email])
        self.assertNotIn("body", self.failures()[0])

    def test_cancellation_is_still_sent_after_a_week_down(self) -> None:
        trip, ann = self.trip(), self.member("Ann Archer")
        self.act(trip, "signup", ann)
        self.mail_down()
        self.ok("POST", f"/trips/{trip}/cancel")
        self.clock("2027-05-09T08:00:00Z")
        self.mail_down(False)
        self.boss = self.login(BOSS)
        self.wait_for(lambda: len(self.mails("cancelled", ann.email)) == 1)

    def test_can_be_resent(self) -> None:
        trip, ann = self.trip(), self.member("Ann Archer")
        self.mail_down()
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann.id})
        failed = self.failures()[0]["id"]
        self.mail_down(False)
        self.ok("POST", f"/mail/failures/{failed}/resend")
        self.wait_for(lambda: len(self.mails("added_going", ann.email)) == 1)

    def test_overtaken_news_is_never_sent(self) -> None:
        trip, ann = self.trip(), self.member("Ann Archer")
        self.mail_down()
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann.id})
        self.ok("POST", f"/trips/{trip}/cancel")
        self.assertEqual([f["kind"] for f in self.failures()], ["cancelled"])

    def test_follows_a_corrected_address(self) -> None:
        trip, ann = self.trip(), self.member("Ann Archer")
        self.mail_down()
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann.id})
        self.mail_down(False)
        self.ok("PATCH", f"/members/{ann.id}", {"email": "anne@example.org"})
        self.wait_for(lambda: len(self.mails("added_going", "anne@example.org")) == 1)


class Settings(ServiceTestCase):
    def test_bad_edit_keeps_the_old_settings_and_warns(self) -> None:
        (self.data / "config.json").write_text('{"guests_per_member": 0,}')
        trip, ann = self.trip(places=2), self.member("Ann Archer")
        self.assertEqual(self.act(trip, "signup", ann, guest_name="Gus")[0], 200)
        self.wait_for(lambda: len(self.mails("config_problem", BOSS)) == 1)
        self.assertEqual(len(self.ok("GET", "/warnings")["warnings"]), 1)

    def test_server_refuses_to_start_when_something_is_wrong(self) -> None:
        self.stop()
        good = dict(os.environ, PYTHONPATH=str(ROOT / "tests"), **self.environment())
        config = self.data / "config.json"
        cases: list[tuple[dict[str, str], str | None]] = [
            ({"PORT": "70000"}, None), ({"ORGANISER_EMAIL": "nonsense"}, None),
            ({"MAIL_SENDER": "no_such:send"}, None), ({}, '{"reminder_hour": 25}'),
            ({}, '{"remider_hour": 9}'), ({}, "{,}"),
        ]
        for extra, settings in cases:
            with self.subTest(extra=extra, settings=settings):
                config.write_text(settings or "{}")
                result = subprocess.run(
                    [sys.executable, "server.py"], cwd=ROOT, env=dict(good, **extra),
                    capture_output=True, text=True, timeout=10, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Cannot start", result.stderr)

    def test_error_replies_carry_a_request_id(self) -> None:
        status, reply = self.call("GET", "/trips")
        self.assertEqual(status, 401)
        self.assertTrue(reply["request_id"])
