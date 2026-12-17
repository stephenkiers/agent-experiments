"""Tests for the ticket-1 foundation. Run with: python3 -m unittest discover tests"""

import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from datetime import timedelta

from club import auth, clock, jobs
from club.clock import ClubTime
from club.config import ConfigError, load_settings
from club.jobs import Runner
from club.mail.templates import Templates
from club.store import Store
from tests.helpers import ORGANISER, TempDataDir, call

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ConfigTests(TempDataDir):
    def test_defaults(self):
        s = load_settings(self.env())
        self.assertEqual(
            (s.timezone_name, s.late_window_hours, s.reminder_days, s.reminder_hour, s.guest_limit,
             s.login_link_days, s.session_days, s.login_links_per_hour, s.mail_retry_hours, s.club_contact),
            ("Europe/London", 24, 2, 9, 1, 7, 90, 3, 24, None),
        )
        self.assertEqual(s.auth, "link")
        self.assertIsNone(s.mail_sender)

    def test_values_are_read(self):
        self.write_config({"timezone": "America/New_York", "reminder_hour": 18, "guest_limit": 0,
                           "club_contact": " Sec@Club.org "})
        s = load_settings(self.env())
        self.assertEqual((s.timezone_name, s.reminder_hour, s.guest_limit, s.club_contact),
                         ("America/New_York", 18, 0, "sec@club.org"))

    def assert_refused(self, values, name):
        self.write_config(values)
        with self.assertRaises(ConfigError) as caught:
            load_settings(self.env())
        self.assertIn(name, str(caught.exception))

    def test_bad_settings_are_named(self):
        self.assert_refused({"reminder_hour": 24}, "reminder_hour")
        self.assert_refused({"guest_limit": 2}, "guest_limit")
        self.assert_refused({"session_days": 0}, "session_days")
        self.assert_refused({"login_link_days": "7"}, "login_link_days")
        self.assert_refused({"mail_retry_hours": -1}, "mail_retry_hours")
        self.assert_refused({"late_window_hours": True}, "late_window_hours")
        self.assert_refused({"timezone": "Mars/Base"}, "timezone")
        self.assert_refused({"club_contact": "not an address"}, "club_contact")
        self.assert_refused({"guests_per_member": 1}, "guests_per_member")

    def test_bad_file_and_env(self):
        os.makedirs(self.data_dir)
        with open(os.path.join(self.data_dir, "config.json"), "w") as f:
            f.write("{not json")
        with self.assertRaises(ConfigError):
            load_settings(self.env())
        os.remove(os.path.join(self.data_dir, "config.json"))
        for env, name in [({"PORT": "abc"}, "PORT"), ({"AUTH": "magic"}, "AUTH"),
                          ({"ORGANISER_EMAIL": "nobody"}, "ORGANISER_EMAIL")]:
            with self.assertRaises(ConfigError) as caught:
                load_settings(self.env(**env))
            self.assertIn(name, str(caught.exception))

    def test_bad_mail_sender_refused(self):
        with self.assertRaises(ConfigError) as caught:
            self.make_app(MAIL_SENDER="no_such_module_here")
        self.assertIn("MAIL_SENDER", str(caught.exception))


class ClockTests(TempDataDir):
    def test_now_txt_read_afresh(self):
        os.makedirs(self.data_dir)
        c = clock.Clock(self.data_dir)
        self.set_now("2027-05-01T08:00:00Z")
        self.assertEqual(clock.to_iso(c.now()), "2027-05-01T08:00:00Z")
        self.set_now("2027-06-01T10:30:00Z\n")
        self.assertEqual(clock.to_iso(c.now()), "2027-06-01T10:30:00Z")
        self.set_now("")  # caught mid-rewrite: keep the last good time
        self.assertEqual(clock.to_iso(c.now()), "2027-06-01T10:30:00Z")
        os.remove(os.path.join(self.data_dir, "now.txt"))
        self.assertLess(abs((c.now() - clock.datetime.now(clock.timezone.utc)).total_seconds()), 5)

    def test_club_time_24_hour(self):
        london = ClubTime(load_settings(self.env()).timezone)
        summer = clock.parse_utc("2027-07-03T16:05:00Z")
        winter = clock.parse_utc("2027-01-09T16:05:00Z")
        self.assertEqual(london.hhmm(summer), "17:05")
        self.assertEqual(london.hhmm(winter), "16:05")
        self.assertEqual(london.date_and_time(summer), "Saturday 3 July 2027 at 17:05")

    def test_parse_requires_zone(self):
        with self.assertRaises(ValueError):
            clock.parse_utc("2027-05-01T08:00:00")
        self.assertEqual(clock.to_iso(clock.parse_utc("2027-05-01T10:00:00+02:00")), "2027-05-01T08:00:00Z")


class StoreTests(TempDataDir):
    def test_creates_data_dir_and_persists(self):
        store = Store(self.data_dir)
        self.assertTrue(os.path.isdir(self.data_dir))
        with store.transaction() as state:
            state["counters"]["x"] = 5
        self.assertEqual(Store(self.data_dir)._state["counters"]["x"], 5)

    def test_failed_transaction_changes_nothing(self):
        store = Store(self.data_dir)
        with self.assertRaises(RuntimeError):
            with store.transaction() as state:
                state["counters"]["x"] = 1
                raise RuntimeError("boom")
        with store.read() as state:
            self.assertNotIn("x", state["counters"])
        self.assertNotIn("x", Store(self.data_dir)._state["counters"])

    def test_concurrent_writes_are_serialised(self):
        store = Store(self.data_dir)

        def bump():
            for _ in range(20):
                with store.transaction() as state:
                    state["counters"]["n"] = state["counters"].get("n", 0) + 1

        threads = [threading.Thread(target=bump) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(Store(self.data_dir)._state["counters"]["n"], 200)

    def test_damaged_file_refuses_to_load(self):
        os.makedirs(self.data_dir)
        with open(os.path.join(self.data_dir, "state.json"), "w") as f:
            f.write('{"members": ')
        from club.store import StorageError
        with self.assertRaises(StorageError):
            Store(self.data_dir)

    def test_survives_kill_9(self):
        script = (
            "import sys\n"
            "from club.store import Store\n"
            "s = Store(sys.argv[1])\n"
            "i = 0\n"
            "while True:\n"
            "    i += 1\n"
            "    with s.transaction() as st:\n"
            "        st['counters']['n'] = i\n"
            "        st['members'][str(i)] = {'id': i, 'email': 'x', 'pad': 'y' * 2000}\n"
            "    print(i, flush=True)\n"
        )
        proc = subprocess.Popen([sys.executable, "-c", script, self.data_dir], cwd=ROOT,
                                stdout=subprocess.PIPE, text=True)
        confirmed = 0
        for line in proc.stdout:
            confirmed = int(line)
            if confirmed >= 150:
                break
        os.kill(proc.pid, signal.SIGKILL)
        proc.wait()
        proc.stdout.close()
        state = Store(self.data_dir)._state
        self.assertGreaterEqual(state["counters"]["n"], confirmed)
        self.assertEqual(len(state["members"]), state["counters"]["n"])


class JobTests(TempDataDir):
    def setUp(self):
        super().setUp()
        self.set_now("2027-05-01T08:00:00Z")
        self.store = Store(self.data_dir)
        self.clock = clock.Clock(self.data_dir)
        self.fired = []

    def runner(self):
        r = Runner(self.store, self.clock)
        r.handle("note", lambda state, job, now: (self.fired.append(job["data"]["n"]),
                                                    state["counters"].__setitem__("fired", len(self.fired))))
        return r

    def schedule(self, key, at, n):
        with self.store.transaction() as state:
            jobs.schedule(state, key, clock.parse_utc(at), "note", {"n": n})

    def test_fires_within_two_seconds_without_requests(self):
        self.schedule("a", "2027-05-01T09:00:00Z", 1)
        r = self.runner()
        r.start()
        self.addCleanup(r.stop)
        time.sleep(0.7)
        self.assertEqual(self.fired, [])
        self.set_now("2027-05-01T09:00:00Z")
        deadline = time.monotonic() + 2
        while not self.fired and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(self.fired, [1])
        time.sleep(0.7)
        self.assertEqual(self.fired, [1])  # exactly once
        with self.store.read() as state:
            self.assertEqual(state["jobs"], {})

    def test_catches_up_after_restart_in_time_order(self):
        self.schedule("late", "2027-04-30T10:00:00Z", 2)
        self.schedule("early", "2027-04-29T10:00:00Z", 1)
        self.schedule("future", "2027-06-01T10:00:00Z", 3)
        self.store = Store(self.data_dir)  # "restart"
        self.runner().run_once()
        self.assertEqual(self.fired, [1, 2])
        self.assertEqual(list(Store(self.data_dir)._state["jobs"]), ["future"])

    def test_failing_handler_keeps_job(self):
        self.schedule("bad", "2027-04-30T10:00:00Z", 1)
        r = Runner(self.store, self.clock)

        def explode(state, job, now):
            state["counters"]["half_done"] = 1
            raise ValueError("broken")

        r.handle("note", explode)
        r.run_once()
        with self.store.read() as state:
            self.assertIn("bad", state["jobs"])
            self.assertNotIn("half_done", state["counters"])


class FailingSenderMixin:
    def failing_sender_env(self):
        module_dir = os.path.join(self.tmp, "senders")
        os.makedirs(module_dir)
        with open(os.path.join(module_dir, "always_down.py"), "w") as f:
            f.write("def send(message):\n    raise ConnectionError('mail service down')\n")
        sys.path.insert(0, module_dir)
        self.addCleanup(sys.path.remove, module_dir)
        return {"MAIL_SENDER": "always_down"}


class MailTests(TempDataDir, FailingSenderMixin):
    def test_mail_lands_in_outbox(self):
        self.set_now("2027-05-01T08:00:00Z")
        app = self.make_app()
        with app.store.transaction() as state:
            app.mailer.queue(state, "reminder", "mary@example.org", app.clock.now(),
                             values={"name": "Mary", "title": "Hill walk",
                                     "starts_at": clock.parse_utc("2027-07-03T08:00:00Z"),
                                     "dropout_instructions": "Log in to drop out."},
                             reply_to=["boss@example.org"])
        app.mailer.flush()
        [message] = self.outbox()
        self.assertEqual(message["to"], "mary@example.org")
        self.assertEqual(message["kind"], "reminder")
        self.assertEqual(message["reply_to"], ["boss@example.org"])
        self.assertIn("Saturday 3 July 2027 at 09:00", message["body"])
        self.assertIn("Hill walk", message["subject"])
        with app.store.read() as state:
            self.assertEqual(state["mail"], [])
        self.assertEqual(os.listdir(os.path.join(self.data_dir, ".outbox-staging")), [])

    def test_failing_sender_lands_in_failure_store_and_retries(self):
        self.set_now("2027-05-01T08:00:00Z")
        self.write_config({"mail_retry_hours": 2})
        app = self.make_app(**self.failing_sender_env())
        with app.store.transaction() as state:
            app.mailer.queue(state, "login", "mary@example.org", app.clock.now(),
                             values={"name": "Mary", "link": "https://club.example/login?token=secret"})
        app.mailer.flush()
        with app.store.read() as state:
            [entry] = app.mailer.failure_entries(state)
            view = app.mailer.describe_failure(entry)
        self.assertEqual(view["attempts"], 1)
        self.assertFalse(view["gave_up"])
        self.assertIn("mail service down", view["last_error"])
        self.assertNotIn("body", view)

        app.mailer.flush()  # not due again yet
        with app.store.read() as state:
            self.assertEqual(state["mail"][0]["attempts"], 1)

        self.set_now("2027-05-01T08:01:00Z")
        app.mailer.flush()
        self.set_now("2027-05-01T10:00:00Z")
        app.mailer.flush()
        with app.store.read() as state:
            entry = state["mail"][0]
        self.assertEqual(entry["attempts"], 3)
        self.assertTrue(entry["gave_up"])
        self.set_now("2027-05-02T10:00:00Z")
        app.mailer.flush()
        with app.store.read() as state:
            self.assertEqual(state["mail"][0]["attempts"], 3)

    def test_broken_template_falls_back_and_is_logged(self):
        tdir = os.path.join(self.tmp, "templates")
        os.makedirs(tdir)
        with open(os.path.join(tdir, "login.txt"), "w") as f:
            f.write("No subject line here {link}\n")
        with open(os.path.join(tdir, "cancelled.txt"), "w") as f:
            f.write("Subject: Off: {title}\n\nDear {name}, {phone} is not allowed.\n")
        with open(os.path.join(tdir, "signup.txt"), "w") as f:
            f.write("Subject: Booked {title}\n\nSee you {name}! {{braces}} fine.\n")
        with self.assertLogs("club.mail.templates", "ERROR") as logs:
            t = Templates(tdir)
        self.assertEqual(set(t.problems), {"login", "cancelled"})
        self.assertEqual(len(logs.records), 2)
        subject, body = t.render("login", {"name": "Al", "link": "L"})
        self.assertEqual(subject, "Your login link for the walking club")
        self.assertIn("L", body)
        self.assertEqual(t.render("signup", {"title": "T", "name": "Al"}),
                         ("Booked T", "See you Al! {braces} fine.\n"))

    def test_shipped_templates_are_valid(self):
        t = Templates(os.path.join(ROOT, "templates"))
        self.assertEqual(t.problems, {})


class HttpTests(TempDataDir, FailingSenderMixin):
    def login_as(self, app, member_id):
        with app.store.transaction() as state:
            return auth.create_session(state, member_id, app.clock.now(), app.settings.session_days)

    def test_health_and_refusals(self):
        app = self.make_app()
        self.assertEqual(call(app, "GET", "/health"), (200, {"ok": True}))
        status, body = call(app, "GET", "/nowhere")
        self.assertEqual((status, body["error"]), (404, "not_found"))
        self.assertIn("message", body)
        status, body = call(app, "POST", "/health")
        self.assertEqual((status, body["error"]), (405, "not_allowed"))

        @app.router.route("POST", "/echo/{n}")
        def echo(ctx, n):
            return 201, {"n": n, "body": ctx.body}

        self.assertEqual(call(app, "POST", "/echo/7", {"a": 1}), (201, {"n": 7, "body": {"a": 1}}))
        self.assertEqual(call(app, "POST", "/echo/7"), (201, {"n": 7, "body": {}}))
        for raw in (b"{bad", b"[1, 2]"):
            status, body = call(app, "POST", "/echo/7", raw=raw)
            self.assertEqual((status, body["error"]), (400, "invalid_input"))

    def test_mail_failures_needs_organiser(self):
        app = self.make_app(**self.failing_sender_env())
        status, body = call(app, "GET", "/mail/failures")
        self.assertEqual((status, body["error"]), (401, "not_logged_in"))
        status, body = call(app, "GET", "/mail/failures", headers={"Authorization": "Bearer nope"})
        self.assertEqual((status, body["error"]), (401, "invalid_token"))

        from club import members
        with app.store.transaction() as state:
            walker = members.add_member(state, "walker@example.org", "Wal Ker")
            app.mailer.queue(state, "signup", "walker@example.org", app.clock.now(), values={"title": "T"})
        status, body = call(app, "GET", "/mail/failures",
                            headers={"Authorization": f"Bearer {self.login_as(app, walker['id'])}"})
        self.assertEqual((status, body["error"]), (403, "not_allowed"))  # refused calls send no mail

        app.mailer.flush()
        token = self.login_as(app, 1)
        status, body = call(app, "GET", "/mail/failures", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(status, 200)
        [failure] = body["failures"]
        self.assertEqual((failure["to"], failure["kind"], failure["attempts"]), ("walker@example.org", "signup", 1))

        self.set_now("2030-01-01T00:00:00Z")  # past the 90-day session
        status, body = call(app, "GET", "/mail/failures", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(status, 401)

    def test_header_auth(self):
        app = self.make_app(AUTH="header")
        status, _ = call(app, "GET", "/mail/failures", headers={"X-Member-Email": " BOSS@example.org"})
        self.assertEqual(status, 200)
        status, _ = call(app, "GET", "/mail/failures", headers={"X-Member-Email": "stranger@example.org"})
        self.assertEqual(status, 401)


def can_listen():
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
        return True
    except OSError:
        return False


@unittest.skipUnless(can_listen(), "this environment does not allow listening on a local port")
class ServerProcessTests(TempDataDir):
    def start(self, **env):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        full_env = dict(os.environ, **self.env(PORT=str(port), **env))
        proc = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=full_env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(lambda: (proc.poll() is None and proc.kill(), proc.wait()))
        return proc, port

    def test_starts_and_answers_health(self):
        proc, port = self.start()
        deadline = time.monotonic() + 10
        while True:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health") as r:
                    self.assertEqual(json.load(r), {"ok": True})
                    break
            except OSError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.1)
        self.assertTrue(os.path.isfile(os.path.join(self.data_dir, "state.json")))

    def test_bad_config_stops_start(self):
        self.write_config({"reminder_hour": "nine"})
        proc, _ = self.start()
        self.assertEqual(proc.wait(timeout=10), 2)
        self.assertIn(b"reminder_hour", proc.stderr.read())


if __name__ == "__main__":
    unittest.main()
