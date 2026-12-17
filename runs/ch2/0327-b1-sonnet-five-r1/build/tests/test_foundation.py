import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from club import auth, mail, web  # noqa: E402
from club.app import App  # noqa: E402
from club.clock import format_local, iso, parse_time  # noqa: E402
from club.config import ConfigError, load_config, load_environment  # noqa: E402
from club.templates import BUILT_IN, Templates  # noqa: E402

ORGANISER = "boss@example.org"


def can_listen():
    try:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
        return True
    except OSError:
        return False


class Case(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data)

    def write(self, name, text):
        with open(os.path.join(self.data, name), "w", encoding="utf-8") as handle:
            handle.write(text)

    def app(self, sender=None, **environ):
        env = load_environment({"PORT": "1", "DATA_DIR": self.data,
                                "ORGANISER_EMAIL": ORGANISER, **environ})
        if sender:
            object.__setattr__(env, "mail_sender", sender)
        return App(env)

    def outbox(self):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                found.append(json.load(handle))
        return found

    def session(self, app, member_id=1):
        with app.db.transaction() as conn:
            return auth.create_session(conn, member_id, app.clock.now(), 90)

    def http(self, app, request_line, headers=(), body=b""):
        """Run one request through the real handler, without opening a port."""
        ours, theirs = socket.socketpair()
        head = [request_line + " HTTP/1.1", *headers]
        if body:
            head.append(f"Content-Length: {len(body)}")
        ours.sendall("\r\n".join(head).encode() + b"\r\n\r\n" + body)
        server = type("FakeServer", (), {"app": app})()
        web.Handler(theirs, ("127.0.0.1", 0), server)
        theirs.close()
        with ours, ours.makefile("rb") as stream:
            response = stream.read()
        head, _, payload = response.partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(payload)


class ConfigTests(Case):
    def test_defaults(self):
        config = load_config(self.data)
        self.assertEqual((config.timezone, config.late_window_hours, config.guest_limit,
                          config.mail_retry_hours), ("Europe/London", 24, 1, 24))

    def test_bad_settings_are_named(self):
        for name, value in [("timezone", "Mars/Base"), ("timezone", ""),
                            ("reminder_hour", 24), ("guest_limit", True),
                            ("session_days", 0), ("mail_retry_hours", "1"),
                            ("club_contact", "nobody"), ("guests_per_member", 1)]:
            self.write("config.json", json.dumps({name: value}))
            with self.assertRaisesRegex(ConfigError, name):
                load_config(self.data)
        self.write("config.json", "{oops")
        with self.assertRaisesRegex(ConfigError, "config.json"):
            load_config(self.data)

    def test_bad_environment(self):
        good = {"PORT": "80", "DATA_DIR": self.data}
        for name, value in [("PORT", "x"), ("AUTH", "magic"),
                            ("MAIL_SENDER", "no_such_module"), ("MAIL_SENDER", "json")]:
            with self.assertRaisesRegex(ConfigError, name):
                load_environment({**good, name: value})

    def test_server_process_refuses_bad_config(self):
        self.write("config.json", '{"reminder_days": -1}')
        run = subprocess.run(
            [sys.executable, "server.py"], cwd=ROOT, capture_output=True, text=True,
            timeout=30, env={**os.environ, "PORT": "8999", "DATA_DIR": self.data,
                             "ORGANISER_EMAIL": ORGANISER})
        self.assertEqual(run.returncode, 1)
        self.assertIn("reminder_days", run.stderr)


class ClockTests(Case):
    def test_now_file_is_read_every_time(self):
        clock = self.app().clock
        self.write("now.txt", "2027-05-01T08:00:00Z\n")
        self.assertEqual(iso(clock.now()), "2027-05-01T08:00:00Z")
        self.write("now.txt", "2027-05-02T08:00:00Z")
        self.assertEqual(iso(clock.now()), "2027-05-02T08:00:00Z")
        self.write("now.txt", "")  # caught mid-rewrite
        self.assertEqual(iso(clock.now()), "2027-05-02T08:00:00Z")

    def test_club_time(self):
        zone = load_config(self.data).zone
        self.assertEqual(format_local(parse_time("2027-05-01T08:00:00Z"), zone),
                         "Sat 1 May 2027, 09:00")
        self.assertEqual(format_local(parse_time("2027-01-01T13:05:00Z"), zone),
                         "Fri 1 Jan 2027, 13:05")


class HttpTests(Case):
    def test_health_and_refusals(self):
        app = self.app()
        self.assertEqual(self.http(app, "GET /health"), (200, {"ok": True}))
        for line, status, code in [("GET /nope", 404, "not_found"),
                                   ("PUT /health", 404, "not_found"),
                                   ("GET /mail/failures", 401, "not_logged_in"),
                                   ("BREW /health", 501, "invalid_input")]:
            got, reply = self.http(app, line)
            self.assertEqual((got, reply["error"]), (status, code), line)

    def test_sessions_and_organiser_only(self):
        app = self.app()
        with app.db.transaction() as conn:
            conn.execute("INSERT INTO members (name, email, email_key, created_at)"
                         " VALUES ('M', 'm@x.org', 'm@x.org', 'now')")
        ask = lambda token: self.http(app, "GET /mail/failures",
                                      [f"Authorization: Bearer {token}"])
        boss = self.session(app)
        self.assertEqual(ask(boss), (200, {"failures": []}))
        self.assertEqual(ask(self.session(app, 2))[0], 403)
        self.write("now.txt", iso(app.clock.now() + timedelta(days=91)))
        self.assertEqual(ask(boss)[0], 401)

    def test_header_auth(self):
        app = self.app(AUTH="header")
        self.assertEqual(self.http(app, "GET /mail/failures",
                                   ["X-Member-Email: BOSS@example.org"])[0], 200)
        self.assertEqual(self.http(app, "GET /mail/failures",
                                   ["X-Member-Email: who@example.org"])[0], 401)

    def test_body_must_be_a_json_object(self):
        app = self.app()
        app.router.add("POST", "/echo", lambda r: (201, r.body), access=web.PUBLIC)
        self.assertEqual(self.http(app, "POST /echo", body=b'{"a": 1}'), (201, {"a": 1}))
        for body in (b"[1]", b"{", b'{"a": "\\ud800"}'):
            self.assertEqual(self.http(app, "POST /echo", body=body)[0], 400, body)


class StorageTests(Case):
    def test_concurrent_writes_do_not_double_apply(self):
        app = self.app()
        with app.db.transaction() as conn:
            conn.execute("CREATE TABLE seats (n INTEGER)")

        def take():
            with app.db.transaction() as conn:
                if conn.execute("SELECT COUNT(*) FROM seats").fetchone()[0] < 5:
                    time.sleep(0.001)
                    conn.execute("INSERT INTO seats VALUES (1)")

        threads = [threading.Thread(target=take) for _ in range(40)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        with app.db.read() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM seats").fetchone()[0], 5)

    def test_committed_writes_survive_kill_9(self):
        app = self.app()
        script = (
            "import sys; from club.db import Database\n"
            "db = Database(sys.argv[1])\n"
            "for i in range(100000):\n"
            "    with db.transaction() as c:\n"
            "        c.execute(\"INSERT INTO sessions VALUES (?, 1, 'z')\", (str(i),))\n"
            "    print(i, flush=True)\n")
        child = subprocess.Popen(
            [sys.executable, "-c", script, os.path.join(self.data, "club.sqlite3")],
            cwd=ROOT, stdout=subprocess.PIPE, text=True)
        confirmed = [int(child.stdout.readline()) for _ in range(50)]
        child.kill()
        child.wait()
        child.stdout.close()
        with self.app().db.read() as conn:
            saved = {int(r[0]) for r in conn.execute("SELECT token_hash FROM sessions")}
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertLessEqual(set(confirmed), saved)


class MailTests(Case):
    def queue(self, app, **extra):
        with app.db.transaction() as conn:
            app.mailer.queue(conn, "a@x.org", "signup",
                             {"name": "Ann", "title": "Hill\nwalk"}, **extra)

    def failures(self, app):
        with app.db.read() as conn:
            return mail.failures(conn)

    def test_outbox(self):
        app = self.app()
        self.queue(app, reply_to=[ORGANISER])
        app.mailer.deliver_due()
        app.mailer.deliver_due()
        [message] = self.outbox()
        self.assertEqual((message["to"], message["kind"], message["reply_to"]),
                         ("a@x.org", "signup", [ORGANISER]))
        self.assertEqual(message["subject"], "You have a place: Hill walk")

    def test_rolled_back_change_sends_nothing(self):
        app = self.app()
        with self.assertRaises(KeyError):
            with app.db.transaction() as conn:
                app.mailer.queue(conn, "a@x.org", "signup", {})
                raise KeyError
        app.mailer.deliver_due()
        self.assertEqual(self.outbox(), [])

    def test_failure_is_kept_retried_and_given_up(self):
        def refuse(message):
            raise OSError("mail is down")

        self.write("now.txt", "2027-05-01T08:00:00Z")
        app = self.app(sender=refuse)
        self.queue(app)
        app.mailer.deliver_due()
        app.mailer.deliver_due()  # not due again yet
        [failure] = self.failures(app)
        self.assertEqual((failure["attempts"], failure["gave_up"]), (1, False))
        self.write("now.txt", "2027-05-02T08:00:00Z")
        app = self.app(sender=refuse)  # after a restart
        app.mailer.deliver_due()
        [failure] = self.failures(app)
        self.assertEqual((failure["attempts"], failure["gave_up"]), (2, True))
        self.assertNotIn("body", failure)

    def test_retry_succeeds_and_expired_mail_is_not_sent(self):
        sent, up = [], []

        def flaky(message):
            if not up:
                raise OSError("down")
            sent.append(message)

        self.write("now.txt", "2027-05-01T08:00:00Z")
        app = self.app(sender=flaky)
        self.queue(app)
        self.queue(app, expires_at=parse_time("2027-05-01T08:00:30Z"))
        app.mailer.deliver_due()
        up.append(True)
        self.write("now.txt", "2027-05-01T08:01:00Z")
        app.mailer.deliver_due()
        self.assertEqual(len(sent), 1)
        self.assertEqual([f["gave_up"] for f in self.failures(app)], [True])


class TemplateTests(Case):
    def test_shipped_templates_are_all_usable(self):
        with self.assertNoLogs("club.templates"):
            Templates(os.path.join(ROOT, "templates"))

    def test_broken_templates_fall_back_and_are_logged(self):
        for text in ["no subject line", "Subject: x\n\n{nmae}", "Subject: x\n\n{link",
                     "Subject: x\n\nno link here", "Subject: x\n\n{link.real}"]:
            self.write("login.txt", text)
            with self.assertLogs("club.templates") as logs:
                templates = Templates(self.data)
            self.assertIn("login.txt", "".join(logs.output))
            self.assertEqual(templates.render("login", {"link": "L"})[0],
                             BUILT_IN["login"][0])


class BackgroundTests(Case):
    def test_job_fires_when_the_clock_reaches_it(self):
        self.write("now.txt", "2027-05-01T08:00:00Z")
        app = self.app()
        fired = threading.Event()

        def job(conn, now):
            if not fired.is_set() and iso(now) >= "2027-05-01T09:00:00Z":
                app.mailer.queue(conn, "a@x.org", "reminder", {})
                fired.set()

        app.scheduler.add(job)
        app.start_background()
        self.addCleanup(app.stop_background)
        self.assertFalse(fired.wait(0.6))
        self.write("now.txt", "2027-05-01T09:00:00Z")
        self.assertTrue(fired.wait(2))
        deadline = time.time() + 2
        while not self.outbox() and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(self.outbox()[0]["kind"], "reminder")


@unittest.skipUnless(can_listen(), "local ports cannot be opened here")
class ServerProcessTests(Case):
    def test_start_kill_and_restart(self):
        from urllib.request import urlopen
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        env = {**os.environ, "PORT": str(port), "ORGANISER_EMAIL": ORGANISER,
               "DATA_DIR": os.path.join(self.data, "new")}
        for _ in range(2):
            server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                      stderr=subprocess.DEVNULL)
            try:
                deadline = time.time() + 10
                while True:
                    try:
                        with urlopen(f"http://127.0.0.1:{port}/health") as reply:
                            self.assertEqual(json.load(reply), {"ok": True})
                        break
                    except OSError:
                        if time.time() > deadline:
                            raise
                        time.sleep(0.05)
            finally:
                server.kill()
                server.wait()


if __name__ == "__main__":
    unittest.main()
