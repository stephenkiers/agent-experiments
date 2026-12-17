"""Tests for the foundation: settings, clock, storage, runner, mail, HTTP plumbing.

Run from the repository root:  python3 -m unittest discover -s tests -t .
"""

import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from club import auth, runner as runner_module
from club.clock import Clock, format_utc, parse_utc
from club.settings import SettingsError, load_settings
from club.store import Store
from club.templates import BUILT_IN, PLACEHOLDERS, Templates, parse

from tests.helpers import AppTestCase

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class SettingsTests(AppTestCase):
    def test_defaults(self):
        config = load_settings(self.env()).config
        self.assertEqual(config.timezone, "Europe/London")
        self.assertEqual((config.late_window_hours, config.reminder_days, config.reminder_hour), (24, 2, 9))
        self.assertEqual((config.guest_limit, config.login_link_days, config.session_days), (1, 7, 90))
        self.assertEqual((config.login_links_per_hour, config.mail_retry_hours), (3, 24))
        self.assertIsNone(config.club_contact)

    def test_values_from_config_file(self):
        self.write_json("config.json", {"reminder_hour": 7, "club_contact": " Sec@Club.org ",
                                        "timezone": "Europe/Paris", "guest_limit": 0})
        config = load_settings(self.env()).config
        self.assertEqual(config.reminder_hour, 7)
        self.assertEqual(config.club_contact, "sec@club.org")
        self.assertEqual(config.guest_limit, 0)

    def test_every_bad_setting_is_named(self):
        self.write_json("config.json", {"reminder_hour": 24, "session_days": 0, "guest_limit": True,
                                        "timezone": "Nowhere/Land", "colour": "red",
                                        "club_contact": "not-an-address"})
        with self.assertRaises(SettingsError) as caught:
            load_settings(self.env())
        text = " ".join(caught.exception.problems)
        for name in ("reminder_hour", "session_days", "guest_limit", "timezone", "colour", "club_contact"):
            self.assertIn(f"'{name}'", text)

    def test_unreadable_config_file(self):
        with open(os.path.join(self.data_dir, "config.json"), "w") as handle:
            handle.write("{not json")
        with self.assertRaises(SettingsError) as caught:
            load_settings(self.env())
        self.assertIn("config.json", caught.exception.problems[0])

    def test_bad_environment(self):
        with self.assertRaises(SettingsError) as caught:
            load_settings(self.env(PORT="http", AUTH="magic", ORGANISER_EMAIL="nobody"))
        text = " ".join(caught.exception.problems)
        for name in ("PORT", "AUTH", "ORGANISER_EMAIL"):
            self.assertIn(name, text)

    def test_bad_mail_sender_refuses_to_start(self):
        with self.assertRaises(SettingsError) as caught:
            self.make_app(MAIL_SENDER="no_such_module_here")
        self.assertIn("MAIL_SENDER", caught.exception.problems[0])

    def test_first_start_needs_organiser_email(self):
        with self.assertRaises(SettingsError) as caught:
            self.make_app(ORGANISER_EMAIL="")
        self.assertIn("ORGANISER_EMAIL", caught.exception.problems[0])

    def test_server_refuses_bad_config_naming_it(self):
        self.write_json("config.json", {"mail_retry_hours": -1})
        result = subprocess.run([sys.executable, "server.py"], cwd=REPO, env={**os.environ, **self.env()},
                                capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mail_retry_hours", result.stderr)

    def test_data_dir_is_created(self):
        nested = os.path.join(self.data_dir, "a", "b")
        app = self.make_app(DATA_DIR=nested)
        self.assertTrue(os.path.isdir(nested))
        with app.store.read() as state:
            self.assertEqual(list(state["members"].values())[0]["email"], "boss@example.com")


class ClockTests(AppTestCase):
    def test_now_file_is_read_every_time(self):
        clock = Clock(self.data_dir, ZoneInfo("Europe/London"))
        self.set_now("2027-05-01T08:00:00Z")
        self.assertEqual(clock.now_text(), "2027-05-01T08:00:00Z")
        self.set_now("2027-05-02T10:30:00Z")
        self.assertEqual(clock.now_text(), "2027-05-02T10:30:00Z")
        os.remove(os.path.join(self.data_dir, "now.txt"))
        self.assertLess(abs((clock.now() - datetime.now(timezone.utc)).total_seconds()), 5)

    def test_bad_now_file_falls_back_to_real_time(self):
        clock = Clock(self.data_dir, ZoneInfo("Europe/London"))
        self.set_now("next tuesday")
        with self.assertLogs("club.clock", "WARNING"):
            self.assertLess(abs((clock.now() - datetime.now(timezone.utc)).total_seconds()), 5)

    def test_club_time_is_24_hour_and_follows_summer_time(self):
        clock = Clock(self.data_dir, ZoneInfo("Europe/London"))
        self.assertEqual(clock.show(parse_utc("2027-05-01T08:00:00Z")), "Saturday 1 May 2027, 09:00")
        self.assertEqual(clock.show(parse_utc("2027-01-09T15:05:00Z")), "Saturday 9 January 2027, 15:05")
        self.assertEqual(clock.show_time(parse_utc("2027-07-01T21:30:00Z")), "22:30")

    def test_parse_and_format(self):
        self.assertEqual(format_utc(parse_utc("2027-05-01T10:00:00+02:00")), "2027-05-01T08:00:00Z")
        with self.assertRaises(ValueError):
            parse_utc("2027-05-01T08:00:00")


class StoreTests(AppTestCase):
    def test_commit_survives_reopen_and_failure_rolls_back(self):
        store = Store(self.data_dir)
        with store.transaction() as state:
            state["members"]["1"] = {"id": 1}
        with self.assertRaises(RuntimeError):
            with store.transaction() as state:
                state["members"]["2"] = {"id": 2}
                raise RuntimeError("refused")
        with store.read() as state:
            self.assertEqual(list(state["members"]), ["1"])
        self.assertEqual(list(Store(self.data_dir)._state["members"]), ["1"])

    def test_nested_transaction_joins_outer(self):
        store = Store(self.data_dir)
        with self.assertRaises(RuntimeError):
            with store.transaction() as outer:
                with store.transaction() as inner:
                    inner["members"]["1"] = {"id": 1}
                raise RuntimeError
        with store.read() as state:
            self.assertEqual(state["members"], {})

    def test_concurrent_writes_are_serialised(self):
        store = Store(self.data_dir)
        with store.transaction() as state:
            state["counter"] = 0

        def bump():
            for _ in range(25):
                with store.transaction() as state:
                    value = state["counter"]
                    time.sleep(0)  # invite a thread switch mid read-modify-write
                    state["counter"] = value + 1

        threads = [threading.Thread(target=bump) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(Store(self.data_dir)._state["counter"], 200)

    def test_confirmed_writes_survive_kill_9(self):
        script = (
            "import sys; from club.store import Store\n"
            "store = Store(sys.argv[1])\n"
            "i = 0\n"
            "while True:\n"
            "    i += 1\n"
            "    with store.transaction() as s:\n"
            "        s['counter'] = i; s['log'].append(i)\n"
            "    print(i, flush=True)\n"
        )
        process = subprocess.Popen([sys.executable, "-c", script, self.data_dir], cwd=REPO,
                                   stdout=subprocess.PIPE, text=True)
        confirmed = 0
        while confirmed < 50:
            confirmed = int(process.stdout.readline())
        process.send_signal(signal.SIGKILL)
        process.wait()
        process.stdout.close()
        state = Store(self.data_dir)._state
        self.assertGreaterEqual(state["counter"], confirmed)
        self.assertEqual(state["log"], list(range(1, state["counter"] + 1)))

    def test_corrupt_data_file_is_left_alone(self):
        from club.store import StoreError
        with open(os.path.join(self.data_dir, "state.json"), "w") as handle:
            handle.write("{half")
        with self.assertRaises(StoreError):
            Store(self.data_dir)
        with open(os.path.join(self.data_dir, "state.json")) as handle:
            self.assertEqual(handle.read(), "{half")


class RunnerTests(AppTestCase):
    def test_job_fires_within_two_seconds_without_a_request(self):
        self.set_now("2027-05-01T08:00:00Z")
        app = self.make_app()
        fired = []
        app.runner.on("ping", lambda state, payload, now: fired.append(payload["n"]))
        with app.store.transaction() as state:
            app.runner.schedule(state, "ping", parse_utc("2027-05-01T09:00:00Z"), {"n": 1})
        app.runner.start()
        self.addCleanup(app.runner.stop)
        time.sleep(1)
        self.assertEqual(fired, [])
        self.set_now("2027-05-01T09:00:00Z")
        deadline = time.monotonic() + 2
        while not fired and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(fired, [1])
        time.sleep(1)
        self.assertEqual(fired, [1], "a job runs exactly once")

    def test_due_jobs_catch_up_after_restart_and_keys_replace(self):
        self.set_now("2027-05-01T08:00:00Z")
        app = self.make_app()
        with app.store.transaction() as state:
            runner_module.schedule(state, "ping", parse_utc("2027-05-01T09:00:00Z"), {"n": 1}, key="k")
            runner_module.schedule(state, "ping", parse_utc("2027-05-01T10:00:00Z"), {"n": 2}, key="k")
            runner_module.schedule(state, "ping", parse_utc("2027-05-03T10:00:00Z"), {"n": 3})
        self.set_now("2027-05-02T00:00:00Z")  # "the server was down" past the due time
        restarted = self.make_app()
        fired = []
        restarted.runner.on("ping", lambda state, payload, now: fired.append(payload["n"]))
        restarted.runner.tick()
        restarted.runner.tick()
        self.assertEqual(fired, [2])
        with restarted.store.read() as state:
            self.assertEqual(len(state["jobs"]), 1)

    def test_failing_job_is_kept(self):
        app = self.make_app()

        def broken(state, payload, now):
            state["members"].clear()
            raise RuntimeError("bug")

        app.runner.on("broken", broken)
        with app.store.transaction() as state:
            runner_module.schedule(state, "broken", parse_utc("2000-01-01T00:00:00Z"), key="b")
        with self.assertLogs("club.runner", "ERROR"):
            app.runner.tick()
        with app.store.read() as state:
            self.assertIn("b", state["jobs"])
            self.assertTrue(state["members"], "the failed job's changes were rolled back")


class MailTests(AppTestCase):
    def test_mail_lands_in_outbox_with_kind_and_reply_to(self):
        app = self.make_app()
        with app.store.transaction() as state:
            app.mailer.queue(state, "signup", "mary@example.com",
                             {"name": "Mary", "title": "Kinder Scout", "starts_at": "Saturday 1 May 2027, 09:00"})
            app.mailer.queue(state, "cancelled", "john@example.com", {"name": "John", "title": "Mam Tor"},
                             reply_to=["lead@example.com", "other@example.com"])
        app.mailer.flush()
        first, second = self.outbox()
        self.assertEqual(first["to"], "mary@example.com")
        self.assertEqual(first["kind"], "signup")
        self.assertEqual(first["subject"], "You have a place on Kinder Scout")
        self.assertIn("Saturday 1 May 2027, 09:00", first["body"])
        self.assertEqual(first["reply_to"], ["boss@example.com"])
        self.assertEqual(second["reply_to"], ["lead@example.com", "other@example.com"])
        with app.store.read() as state:
            self.assertEqual(state["mail"], {})

    def test_club_contact_setting_is_the_default_reply_to(self):
        app = self.make_app(config={"club_contact": "secretary@club.org"})
        with app.store.transaction() as state:
            app.mailer.queue(state, "login", "a@example.com", {"name": "A", "link": "x"})
        app.mailer.flush()
        self.assertEqual(self.outbox()[0]["reply_to"], ["secretary@club.org"])

    def test_failing_sender_lands_in_failures_then_gives_up(self):
        self.set_now("2027-05-01T08:00:00Z")
        app = self.make_app(config={"mail_retry_hours": 2}, MAIL_SENDER="tests.failing_sender")
        with app.store.transaction() as state:
            app.mailer.queue(state, "login", "a@example.com", {"name": "A", "link": "secret-link"})
        with self.assertLogs("club.mail", "WARNING"):
            app.mailer.flush()
        with app.store.read() as state:
            [failure] = app.mailer.failures(state)
        self.assertEqual(failure["attempts"], 1)
        self.assertFalse(failure["gave_up"])
        self.assertIn("unreachable", failure["last_error"])
        self.assertNotIn("body", failure)

        app.mailer.flush()  # not due again yet
        with app.store.read() as state:
            self.assertEqual(app.mailer.failures(state)[0]["attempts"], 1)

        self.set_now("2027-05-01T10:00:00Z")
        for _ in range(10):
            with self.assertLogs("club.mail", "WARNING"):
                app.mailer.flush()
            with app.store.read() as state:
                if app.mailer.failures(state)[0]["gave_up"]:
                    break
        with app.store.read() as state:
            [failure] = app.mailer.failures(state)
        self.assertTrue(failure["gave_up"])
        attempts = failure["attempts"]
        self.set_now("2027-05-09T10:00:00Z")
        app.mailer.flush()
        with app.store.read() as state:
            self.assertEqual(app.mailer.failures(state)[0]["attempts"], attempts)

    def test_failed_mail_is_delivered_when_service_recovers(self):
        self.set_now("2027-05-01T08:00:00Z")
        app = self.make_app(MAIL_SENDER="tests.failing_sender")
        with app.store.transaction() as state:
            app.mailer.queue(state, "login", "a@example.com", {"name": "A", "link": "x"})
        with self.assertLogs("club.mail", "WARNING"):
            app.mailer.flush()
        from club.mail import OutboxSender
        app.mailer.sender = OutboxSender(self.data_dir)
        self.set_now("2027-05-01T09:00:00Z")
        app.mailer.flush()
        self.assertEqual(len(self.outbox()), 1)
        with app.store.read() as state:
            self.assertEqual(app.mailer.failures(state), [])

    def test_expired_mail_is_not_sent(self):
        self.set_now("2027-05-01T08:00:00Z")
        app = self.make_app()
        with app.store.transaction() as state:
            app.mailer.queue(state, "reminder", "a@example.com", {"title": "T"},
                             expires_at=parse_utc("2027-05-01T07:00:00Z"))
        app.mailer.flush()
        self.assertEqual(self.outbox(), [])

    def test_template_files_are_complete_and_valid(self):
        folder = os.path.join(REPO, "templates")
        for kind in BUILT_IN:
            with open(os.path.join(folder, f"{kind}.txt")) as handle:
                parse(handle.read())

    def test_broken_template_falls_back_and_is_logged(self):
        folder = tempfile.mkdtemp()
        with open(os.path.join(folder, "signup.txt"), "w") as handle:
            handle.write("Subject: Hi {nickname}\n\nBody {title}\n")
        with open(os.path.join(folder, "waiting.txt"), "w") as handle:
            handle.write("Subject: Waiting for {title}\n\nPosition {position}, {name}.\n")
        with self.assertLogs("club.templates", "ERROR") as logged:
            templates = Templates(folder)
        self.assertTrue(any("signup.txt" in line for line in logged.output))
        subject, _ = templates.render("signup", {"title": "Walk"})
        self.assertEqual(subject, "You have a place on Walk")
        subject, body = templates.render("waiting", {"title": "Walk", "position": 2, "name": "Ann"})
        self.assertEqual((subject, body), ("Waiting for Walk", "Position 2, Ann.\n"))

    def test_builtin_wording_uses_only_known_placeholders(self):
        for subject, body in BUILT_IN.values():
            parse(f"Subject: {subject}\n\n{body}")
        self.assertIn("member_name", PLACEHOLDERS)


class HttpTests(AppTestCase):
    def organiser_session(self, app, organiser=True):
        with app.store.transaction() as state:
            member = list(state["members"].values())[0]
            member["organiser"] = organiser
            return auth.start_session(state, member["id"], app.clock.now(), 90)

    def test_health(self):
        app = self.make_app()
        self.assertEqual(self.call(app, "GET", "/health"), (200, {"ok": True}))

    def test_refusals_share_one_format(self):
        app = self.make_app()
        status, body = self.call(app, "GET", "/nowhere")
        self.assertEqual((status, body["error"]), (404, "not_found"))
        self.assertIsInstance(body["message"], str)
        status, body = self.call(app, "GET", "/mail/failures")
        self.assertEqual((status, body["error"]), (401, "not_logged_in"))
        status, body = self.call(app, "GET", "/mail/failures", headers={"Authorization": "Bearer nope"})
        self.assertEqual((status, body["error"]), (401, "invalid_token"))

    def test_mail_failures_is_for_organisers(self):
        app = self.make_app()
        token = self.organiser_session(app)
        status, body = self.call(app, "GET", "/mail/failures", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual((status, body), (200, {"failures": []}))
        token = self.organiser_session(app, organiser=False)
        status, body = self.call(app, "GET", "/mail/failures", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual((status, body["error"]), (403, "not_allowed"))

    def test_sessions_expire_and_switched_off_members_are_refused(self):
        self.set_now("2027-05-01T08:00:00Z")
        app = self.make_app()
        token = self.organiser_session(app)
        headers = {"Authorization": f"Bearer {token}"}
        self.set_now("2027-07-30T08:00:00Z")  # 90 days later
        self.assertEqual(self.call(app, "GET", "/mail/failures", headers=headers)[0], 401)
        self.set_now("2027-05-02T08:00:00Z")
        self.assertEqual(self.call(app, "GET", "/mail/failures", headers=headers)[0], 200)
        with app.store.transaction() as state:
            state["members"]["1"]["active"] = False
        self.assertEqual(self.call(app, "GET", "/mail/failures", headers=headers)[0], 401)

    def test_header_auth_mode(self):
        app = self.make_app(AUTH="header")
        status, _ = self.call(app, "GET", "/mail/failures", headers={"X-Member-Email": " BOSS@example.com"})
        self.assertEqual(status, 200)
        status, body = self.call(app, "GET", "/mail/failures", headers={"X-Member-Email": "who@example.com"})
        self.assertEqual((status, body["error"]), (401, "invalid_token"))

    def test_bad_json_body_is_refused(self):
        app = self.make_app()
        app.router.route("POST", "/echo")(lambda app, req: req.body)
        self.assertEqual(self.call(app, "POST", "/echo", "{")[1]["error"], "invalid_input")
        self.assertEqual(self.call(app, "POST", "/echo", "[1]")[1]["error"], "invalid_input")
        self.assertEqual(self.call(app, "POST", "/echo", ""), (200, {}))

    def test_unexpected_error_is_a_json_500(self):
        app = self.make_app()

        def boom(app, req):
            raise RuntimeError("bug")

        app.router.route("GET", "/boom")(boom)
        with self.assertLogs("club.web", "ERROR"):
            status, body = self.call(app, "GET", "/boom")
        self.assertEqual((status, body["error"]), (500, "internal_error"))


def _can_bind():
    try:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
        return True
    except OSError:
        return False


class RealServerTests(AppTestCase):
    def test_server_starts_and_answers_health(self):
        if not _can_bind():
            self.skipTest("binding a local port is not permitted here")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        data_dir = os.path.join(self.data_dir, "new")
        process = subprocess.Popen([sys.executable, "server.py"], cwd=REPO,
                                   env={**os.environ, **self.env(PORT=str(port), DATA_DIR=data_dir)},
                                   stderr=subprocess.DEVNULL)
        self.addCleanup(process.kill)
        deadline = time.monotonic() + 10
        while True:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health") as reply:
                    self.assertEqual(json.load(reply), {"ok": True})
                    break
            except (urllib.error.URLError, ConnectionError):
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.1)
        self.assertTrue(os.path.isdir(data_dir))
