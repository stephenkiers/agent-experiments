import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from datetime import timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from club import app as club_app, auth, jobs, templates  # noqa: E402
from club.clock import format_local, parse_iso  # noqa: E402
from club.errors import StartupError  # noqa: E402

BOSS = "boss@example.org"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(check, seconds=3):
    end = time.monotonic() + seconds
    while not check():
        if time.monotonic() > end:
            raise AssertionError("timed out")
        time.sleep(0.05)


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = os.path.join(folder.name, "data")
        self.env = {"DATA_DIR": self.data, "ORGANISER_EMAIL": BOSS}

    def write(self, name, text):
        os.makedirs(self.data, exist_ok=True)
        with open(os.path.join(self.data, name), "w") as f:
            f.write(text)

    def outbox(self):
        folder = os.path.join(self.data, "outbox")
        names = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
        result = []
        for name in names:
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as f:
                    result.append(json.load(f))
        return result


class SettingsTest(Base):
    def test_defaults(self):
        config = club_app.build(self.env).config
        self.assertEqual((config.late_window_hours, config.guest_limit, config.club_contact), (24, 1, None))

    def test_bad_settings_are_named(self):
        for name, value in [("reminder_hour", 24), ("guest_limit", True), ("session_days", 0),
                            ("timezone", "Mars/Base"), ("timezone", 5), ("club_contact", "nobody"),
                            ("late_window_hour", 1)]:
            self.write("config.json", json.dumps({name: value}))
            with self.assertRaisesRegex(StartupError, name):
                club_app.build(self.env)

    def test_bad_environment_is_named(self):
        for name, value in [("AUTH", "magic"), ("MAIL_SENDER", "no_such_module"), ("ORGANISER_EMAIL", "x")]:
            with self.assertRaisesRegex(StartupError, name):
                club_app.build(dict(self.env, **{name: value}))

    def test_club_time_across_summer_time(self):
        zone = club_app.build(self.env).config.timezone
        self.assertEqual(format_local(parse_iso("2027-05-01T08:00:00Z"), zone), "Saturday 1 May 2027 at 09:00")
        self.assertEqual(format_local(parse_iso("2027-01-02T08:00:00Z"), zone), "Saturday 2 January 2027 at 08:00")

    def test_shipped_templates_match_the_built_in_wording(self):
        with self.assertNoLogs("club.templates"):
            self.assertEqual(templates.load(), templates.DEFAULTS)

    def test_broken_template_falls_back_and_is_logged(self):
        os.makedirs(self.data)
        self.write("login.txt", "Subject: Hi\n\nNo link here {name}\n")
        with self.assertLogs("club.templates", "ERROR"):
            self.assertEqual(templates.load(self.data)["login"], templates.DEFAULTS["login"])


class MailAndJobsTest(Base):
    def build(self, **extra):
        self.write("now.txt", "2027-05-01T08:00:00Z")
        return club_app.build(dict(self.env, **extra))

    def queue(self, app, **kwargs):
        with app.store.transaction() as db:
            app.mailer.queue(db, "login", BOSS, {"link": "L"}, **kwargs)

    def failures(self, app):
        with app.store.transaction() as db:
            return club_app.mail.failures(db)

    def test_mail_lands_in_outbox(self):
        app = self.build()
        self.queue(app)
        app.mailer.deliver_due()
        [message] = self.outbox()
        self.assertEqual((message["to"], message["kind"]), (BOSS, "login"))
        self.assertIn("L", message["body"])

    def test_failing_sender_is_recorded_retried_and_given_up(self):
        sys.modules["broken_sender"] = type(sys)("broken_sender")

        def send(message):
            raise OSError("mail is down")

        sys.modules["broken_sender"].send = send
        app = self.build(MAIL_SENDER="broken_sender")
        self.queue(app)
        app.mailer.deliver_due()
        [failure] = self.failures(app)
        self.assertEqual((failure["attempts"], failure["gave_up"]), (1, False))
        self.write("now.txt", "2027-05-02T08:00:00Z")
        app.mailer.deliver_due()
        [failure] = self.failures(app)
        self.assertEqual((failure["attempts"], failure["gave_up"]), (2, True))

    def test_expired_mail_is_not_sent(self):
        app = self.build()
        self.queue(app, expires_at=app.clock.now() - timedelta(hours=1))
        app.mailer.deliver_due()
        self.assertEqual(self.outbox(), [])

    def test_job_runs_once_when_due_and_a_failed_one_is_kept(self):
        app = self.build()
        ran = []
        app.jobs.register("good", lambda db, payload, now: ran.append(payload))
        app.jobs.register("bad", lambda db, payload, now: 1 / 0)
        with app.store.transaction() as db:
            jobs.schedule(db, "good", 1, app.clock.now() + timedelta(minutes=1), {"n": 1})
            jobs.schedule(db, "bad", 1, app.clock.now())
        with self.assertLogs("club.jobs", "ERROR"):
            app.jobs.run_due()
        self.assertEqual(ran, [])
        self.write("now.txt", "2027-05-01T08:01:00Z")
        app.jobs.run_due()
        app.jobs.run_due()
        self.assertEqual(ran, [{"n": 1}])
        with app.store.transaction() as db:
            self.assertEqual([r["kind"] for r in db.execute("SELECT kind FROM jobs")], ["bad"])


class ServerTest(Base):
    def start(self):
        self.port = free_port()
        process = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, stderr=subprocess.DEVNULL,
            env=dict(os.environ, PORT=str(self.port), **self.env))
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)

        def ready():
            self.assertIsNone(process.poll(), "server exited")
            try:
                return self.call("GET", "/health") == (200, {"ok": True})
            except urllib.error.URLError:
                return False

        wait_for(ready)
        return process

    def call(self, method, path, token=None, data=None):
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method)
        if token:
            request.add_header("Authorization", "Bearer " + token)
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_access_refusals_and_survival_of_kill(self):
        app = club_app.build(self.env)
        with app.store.transaction() as db:
            boss = auth.create_session(db, 1, app.clock.now(), 90)
            db.execute("INSERT INTO members (name) VALUES ('Plain')")
            plain = auth.create_session(db, 2, app.clock.now(), 90)
        process = self.start()
        self.assertEqual(self.call("GET", "/mail/failures")[1]["error"], "not_logged_in")
        self.assertEqual(self.call("GET", "/mail/failures", plain)[0], 403)
        self.assertEqual(self.call("GET", "/nope")[0], 404)
        self.assertEqual(self.call("PUT", "/health", data=b"{}")[0], 404)
        self.assertEqual(self.call("OPTIONS", "/health")[0], 501)
        process.kill()
        process.wait()
        self.start()
        self.assertEqual(self.call("GET", "/mail/failures", boss), (200, {"failures": []}))

    def test_queued_mail_and_due_jobs_survive_restart(self):
        app = club_app.build(self.env)
        with app.store.transaction() as db:
            app.mailer.queue(db, "signup", BOSS, {"title": "Fell walk"})
        self.start()
        wait_for(lambda: len(self.outbox()) == 1)


if __name__ == "__main__":
    unittest.main()
