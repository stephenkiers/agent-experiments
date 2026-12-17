"""End-to-end tests: start the real server and talk to it over HTTP.

Run with:  python3 -m unittest discover tests
"""

import glob
import secrets
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@club.test"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class HttpServer:
    """The real thing: `python3 server.py` in a subprocess, spoken to over HTTP."""

    def __init__(self, data_dir, extra_env=None):
        self.data_dir = data_dir
        self.port = free_port()
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=data_dir, ORGANISER_EMAIL=BOSS)
        env.update(extra_env or {})
        self.proc = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                pass
            if self.proc.poll() is not None:
                raise RuntimeError(self.proc.stderr.read().decode())
            time.sleep(0.05)
        raise RuntimeError("server did not start")

    def stop(self):
        self.proc.kill()
        self.proc.wait()
        self.proc.stderr.close()

    def call(self, method, path, body=None, session=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if session:
            req.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())


class InProcessServer:
    """Same app and worker, called directly (for machines that can't open ports)."""

    def __init__(self, data_dir, extra_env=None):
        sys.path.insert(0, ROOT)
        import server
        from club.api import start_worker
        env = dict(os.environ, DATA_DIR=data_dir, ORGANISER_EMAIL=BOSS)
        env.pop("IMPORT_FILE", None)
        env.update(extra_env or {})
        self.app = server.build(env)
        self.stop_worker = start_worker(self.app)

    def stop(self):
        self.stop_worker()
        self.app.club.db.close()

    def call(self, method, path, body=None, session=None):
        from club.service import ApiError
        headers = {"Authorization": f"Bearer {session}"} if session else {}
        raw = json.dumps(body).encode() if body is not None else b""
        try:
            status, reply = self.app.handle(method, path, headers, raw)
        except ApiError as e:
            status, reply = e.status, {"error": e.code, "message": e.message}
        return status, json.loads(json.dumps(reply))


def can_listen():
    try:
        free_port()
        return True
    except OSError:
        return False


Server = HttpServer if can_listen() and not os.environ.get("IN_PROCESS") else InProcessServer


class ClubTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.data = os.path.join(self.dir, "data")
        os.makedirs(self.data)
        self.set_now("2027-04-01T10:00:00Z")
        self.server = Server(self.data)
        self.boss = self.login(BOSS)

    def tearDown(self):
        self.server.stop()
        shutil.rmtree(self.dir)

    # helpers

    def set_now(self, when):
        with open(os.path.join(self.data, "now.txt"), "w") as f:
            f.write(when)

    def outbox(self, kind=None, to=None):
        mails = []
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            with open(path) as f:
                mails.append(json.load(f))
        return [m for m in mails if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def call(self, method, path, body=None, session=None):
        return self.server.call(method, path, body, session)

    def ok(self, method, path, body=None, session=None, status=200):
        code, reply = self.call(method, path, body, session)
        self.assertEqual(code, status, reply)
        return reply

    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        body = self.outbox("login", to=email.lower())[-1]["body"]
        token = re.search(r"https://club\.example/login\?token=(\S+)", body).group(1)
        return self.ok("POST", "/login", {"token": token})["session"]

    def add_member(self, name, email, organiser=False):
        mid = self.ok("POST", "/members", {"email": email, "name": name, "phone": "0123",
                                           "organiser": organiser}, self.boss, 201)["id"]
        return mid, self.login(email)

    def trip(self, places=2, starts_at="2027-05-01T08:00:00Z"):
        return self.ok("POST", "/trips", {"title": "Hill walk", "starts_at": starts_at, "places": places},
                       self.boss, 201)["id"]

    def wait_for(self, check, timeout=3):
        end = time.time() + timeout
        while time.time() < end:
            if check():
                return True
            time.sleep(0.1)
        return False

    # tests

    def test_login_flow_and_throttle(self):
        me = self.ok("GET", "/members/me", session=self.boss)
        self.assertTrue(me["organiser"])
        code, err = self.call("GET", "/trips")
        self.assertEqual(code, 401)
        self.assertIn("error", err)
        # unknown address: same reply, no mail
        self.ok("POST", "/login/request", {"email": "nobody@x.test"})
        self.assertEqual(self.outbox("login", to="nobody@x.test"), [])
        # at most 3 links per hour (1 already sent in setUp)
        for _ in range(4):
            self.ok("POST", "/login/request", {"email": BOSS})
        self.assertEqual(len(self.outbox("login", to=BOSS)), 3)
        self.set_now("2027-04-01T11:30:00Z")
        self.ok("POST", "/login/request", {"email": BOSS})
        self.assertEqual(len(self.outbox("login", to=BOSS)), 4)

    def test_duplicate_email_ignores_case_and_spaces(self):
        self.add_member("Mary Owen", "mary@club.test")
        code, err = self.call("POST", "/members", {"email": " MARY@club.test ", "name": "M"}, self.boss)
        self.assertEqual((code, err["error"]), (409, "email_taken"))

    def test_signup_waiting_promotion_and_views(self):
        mary_id, mary = self.add_member("Mary Owen", "mary@club.test")
        _, john = self.add_member("John Smith", "john@club.test")
        _, ann = self.add_member("Ann Lee", "ann@club.test")
        tid = self.trip(places=2)
        self.assertEqual(self.ok("POST", f"/trips/{tid}/signup", {}, mary), {"status": "going"})
        self.assertEqual(self.ok("POST", f"/trips/{tid}/signup", {}, john), {"status": "going"})
        self.assertEqual(self.ok("POST", f"/trips/{tid}/signup", {}, ann), {"status": "waiting", "position": 1})
        # repeat sign-up just shows status
        self.assertEqual(self.ok("POST", f"/trips/{tid}/signup", {}, ann), {"status": "waiting", "position": 1})

        member_view = self.ok("GET", f"/trips/{tid}", session=mary)
        self.assertEqual(member_view["going"], [{"name": "Mary O."}, {"name": "John S."}])
        self.assertNotIn("waiting_count", member_view)
        self.assertNotIn("going", self.ok("GET", f"/trips/{tid}", session=ann))
        org_view = self.ok("GET", f"/trips/{tid}", session=self.boss)
        self.assertEqual(org_view["going"][0]["phone"], "0123")
        self.assertEqual(org_view["places_taken"], 2)

        self.assertEqual(self.ok("POST", f"/trips/{tid}/dropout", {}, mary), {"status": "none"})
        self.assertEqual(self.ok("POST", f"/trips/{tid}/dropout", {}, mary), {"status": "none"})
        self.assertEqual(self.ok("GET", f"/trips/{tid}", session=ann)["me"], {"status": "going"})
        promoted = self.outbox("promoted", to="ann@club.test")
        self.assertEqual(len(promoted), 1)
        self.assertEqual(promoted[0]["reply_to"], [BOSS])

        log = self.ok("GET", "/log", session=self.boss)["log"]
        self.assertIn({"by": "mary@club.test", "action": "dropout", "member": "mary@club.test"},
                      [{k: e[k] for k in ("by", "action", "member")} for e in log])

    def test_guest_skipped_for_single_place(self):
        _, a = self.add_member("A One", "a@club.test")
        _, b = self.add_member("B Two", "b@club.test")
        _, c = self.add_member("C Three", "c@club.test")
        tid = self.trip(places=1)
        self.ok("POST", f"/trips/{tid}/signup", {}, a)
        self.assertEqual(self.ok("POST", f"/trips/{tid}/signup", {"guest_name": "Pat"}, b)["position"], 1)
        self.ok("POST", f"/trips/{tid}/signup", {}, c)
        self.ok("POST", f"/trips/{tid}/dropout", {}, a)
        self.assertEqual(self.ok("GET", f"/trips/{tid}", session=c)["me"], {"status": "going"})
        self.assertEqual(self.ok("GET", f"/trips/{tid}", session=b)["me"], {"status": "waiting", "position": 1})
        # adding a guest on a full trip is refused, booking unchanged
        code, err = self.call("POST", f"/trips/{tid}/signup", {"guest_name": "Sam"}, c)
        self.assertEqual((code, err["error"]), (409, "trip_full"))

    def test_late_window_offer_and_accept(self):
        _, a = self.add_member("A One", "a@club.test")
        _, b = self.add_member("B Two", "b@club.test")
        _, c = self.add_member("C Three", "c@club.test")
        _, d = self.add_member("D Four", "d@club.test")
        tid = self.trip(places=1)
        self.ok("POST", f"/trips/{tid}/signup", {}, a)
        self.ok("POST", f"/trips/{tid}/signup", {}, b)
        self.ok("POST", f"/trips/{tid}/signup", {}, c)
        self.set_now("2027-04-30T12:00:00Z")  # 20 hours before
        self.ok("POST", f"/trips/{tid}/dropout", {}, a)
        self.assertEqual(len(self.outbox("offer")), 2)
        self.assertEqual(len(self.outbox("contact_notice", to=BOSS)), 1)
        self.assertEqual(self.ok("GET", f"/trips/{tid}", session=c)["me"]["status"], "offered")
        # a newcomer can't jump the queue
        self.assertEqual(self.ok("POST", f"/trips/{tid}/signup", {}, d)["status"], "waiting")
        self.assertEqual(self.ok("POST", f"/trips/{tid}/accept", {}, c), {"status": "going"})
        code, err = self.call("POST", f"/trips/{tid}/accept", {}, b)
        self.assertEqual((code, err["error"]), (409, "place_gone"))
        # accepted after reminder time: reminder at once
        self.assertEqual(len(self.outbox("reminder", to="c@club.test")), 1)

    def test_reminder_sent_once_at_nine_club_time(self):
        _, a = self.add_member("A One", "a@club.test")
        tid = self.trip(places=5, starts_at="2027-05-01T08:00:00Z")
        self.ok("POST", f"/trips/{tid}/signup", {}, a)
        self.set_now("2027-04-29T07:59:00Z")  # 08:59 BST
        time.sleep(0.6)
        self.assertEqual(self.outbox("reminder"), [])
        self.set_now("2027-04-29T08:00:00Z")  # 09:00 BST
        self.assertTrue(self.wait_for(lambda: len(self.outbox("reminder")) == 1, timeout=2))
        time.sleep(0.6)
        self.assertEqual(len(self.outbox("reminder")), 1)
        self.assertIn("09:00", self.outbox("reminder")[0]["body"])
        # restart does not resend
        self.server.stop()
        self.server = Server(self.data)
        time.sleep(0.6)
        self.assertEqual(len(self.outbox("reminder")), 1)

    def test_signup_survives_restart_and_started_trip_refused(self):
        _, a = self.add_member("A One", "a@club.test")
        tid = self.trip(places=5)
        self.ok("POST", f"/trips/{tid}/signup", {}, a)
        self.server.stop()
        self.server = Server(self.data)
        self.assertEqual(self.ok("GET", f"/trips/{tid}", session=a)["me"], {"status": "going"})
        self.set_now("2027-05-01T08:00:00Z")
        code, err = self.call("POST", f"/trips/{tid}/dropout", {}, a)
        self.assertEqual((code, err["error"]), (409, "trip_started"))
        self.assertEqual(self.ok("GET", "/trips", session=a)["trips"], [])
        self.assertEqual(len(self.ok("GET", "/trips?past=true", session=a)["trips"]), 1)

    def test_reduce_places_keeps_everyone_and_cancel(self):
        _, a = self.add_member("A One", "a@club.test")
        _, b = self.add_member("B Two", "b@club.test")
        tid = self.trip(places=2)
        self.ok("POST", f"/trips/{tid}/signup", {}, a)
        self.ok("POST", f"/trips/{tid}/signup", {}, b)
        self.ok("PATCH", f"/trips/{tid}", {"places": 1}, self.boss)
        trip = self.ok("GET", f"/trips/{tid}", session=self.boss)
        self.assertEqual((trip["places"], trip["places_taken"]), (1, 2))
        self.ok("POST", f"/trips/{tid}/cancel", {}, self.boss)
        self.assertEqual(len(self.outbox("cancelled")), 2)
        self.assertTrue(self.ok("GET", "/trips", session=a)["trips"][0]["cancelled"])

    def test_switch_off_frees_place_and_last_organiser(self):
        a_id, a = self.add_member("A One", "a@club.test")
        _, b = self.add_member("B Two", "b@club.test")
        tid = self.trip(places=1)
        self.ok("POST", f"/trips/{tid}/signup", {}, a)
        self.ok("POST", f"/trips/{tid}/signup", {}, b)
        self.ok("DELETE", f"/members/{a_id}", session=self.boss)
        self.assertEqual(self.call("GET", "/trips", session=a)[0], 401)
        self.assertEqual(self.ok("GET", f"/trips/{tid}", session=b)["me"], {"status": "going"})
        boss_id = self.ok("GET", "/members/me", session=self.boss)["id"]
        code, err = self.call("DELETE", f"/members/{boss_id}", session=self.boss)
        self.assertEqual((code, err["error"]), (409, "last_organiser"))

    def test_export_and_import(self):
        _, a = self.add_member("A One", "a@club.test")
        _, b = self.add_member("B Two", "b@club.test")
        tid = self.trip(places=1)
        self.ok("POST", f"/trips/{tid}/signup", {}, a)
        self.ok("POST", f"/trips/{tid}/signup", {}, b)
        export = self.ok("GET", "/export", session=self.boss)
        path = os.path.join(self.dir, "export.json")
        with open(path, "w") as f:
            json.dump(export, f)
        data2 = os.path.join(self.dir, "data2")
        os.makedirs(data2)
        shutil.copy(os.path.join(self.data, "now.txt"), data2)
        other = Server(data2, {"IMPORT_FILE": path})
        try:
            self.assertEqual(glob.glob(os.path.join(data2, "outbox", "*.json")), [])
            again = other.call("GET", "/export", session=None)
            self.assertEqual(again[0], 401)
        finally:
            other.stop()
        trip = [t for t in export["trips"] if t["id"] == tid][0]
        self.assertEqual(len(trip["going"]), 1)
        self.assertEqual(len(trip["waiting"]), 1)

    def test_time_change_keeps_places_and_sends_fresh_reminder(self):
        _, a = self.add_member("A One", "a@club.test")
        tid = self.trip(places=5, starts_at="2027-05-01T08:00:00Z")
        self.ok("POST", f"/trips/{tid}/signup", {}, a)
        self.set_now("2027-04-29T09:00:00Z")
        self.assertTrue(self.wait_for(lambda: len(self.outbox("reminder")) == 1))
        self.ok("PATCH", f"/trips/{tid}", {"starts_at": "2027-04-30T10:00:00Z"}, self.boss)
        self.assertEqual(len(self.outbox("time_changed")), 1)
        self.assertTrue(self.wait_for(lambda: len(self.outbox("reminder")) == 2))
        self.assertEqual(self.ok("GET", f"/trips/{tid}", session=a)["me"], {"status": "going"})
        # title change: no mail
        before = len(self.outbox())
        self.ok("PATCH", f"/trips/{tid}", {"title": "New name"}, self.boss)
        self.assertEqual(len(self.outbox()), before)
        code, err = self.call("PATCH", f"/trips/{tid}", {"starts_at": "2020-01-01T00:00:00Z"}, self.boss)
        self.assertEqual((code, err["error"]), (400, "invalid_input"))

    def test_guest_views_and_removal(self):
        _, a = self.add_member("Mary Owen", "a@club.test")
        _, b = self.add_member("Bob", "b@club.test")
        _, c = self.add_member("C Three", "c@club.test")
        tid = self.trip(places=3)
        self.ok("POST", f"/trips/{tid}/signup", {"guest_name": "Pat Owen"}, a)
        self.ok("POST", f"/trips/{tid}/signup", {}, b)
        self.assertEqual(self.ok("POST", f"/trips/{tid}/signup", {}, c)["status"], "waiting")
        self.assertEqual(self.ok("GET", f"/trips/{tid}", session=b)["going"],
                         [{"name": "Mary O. + guest"}, {"name": "Bob"}])
        self.assertEqual(self.ok("GET", f"/trips/{tid}", session=self.boss)["going"][0]["guest_name"], "Pat Owen")
        self.assertEqual(self.ok("DELETE", f"/trips/{tid}/guest", {}, a), {"status": "going"})
        self.assertEqual(self.ok("GET", f"/trips/{tid}", session=c)["me"], {"status": "going"})
        self.assertNotIn("Pat", json.dumps(self.outbox(to="b@club.test")))

    def test_organiser_acts_for_member_and_member_cannot(self):
        a_id, a = self.add_member("A One", "a@club.test")
        b_id, b = self.add_member("B Two", "b@club.test")
        tid = self.trip(places=5)
        self.assertEqual(self.ok("POST", f"/trips/{tid}/signup", {"member_id": a_id}, self.boss),
                         {"status": "going"})
        self.assertEqual(len(self.outbox("signup", to="a@club.test")), 1)
        code, err = self.call("POST", f"/trips/{tid}/dropout", {"member_id": a_id}, b)
        self.assertEqual((code, err["error"]), (403, "not_allowed"))
        code, _ = self.call("POST", "/trips", {"title": "x", "starts_at": "2027-06-01T08:00:00Z", "places": 1}, a)
        self.assertEqual(code, 403)
        entry = self.ok("GET", "/log", session=self.boss)["log"][-1]
        self.assertEqual((entry["by"], entry["action"], entry["member"], entry["trip_id"]),
                         (BOSS, "signup", "a@club.test", tid))

    def test_erase_and_readd(self):
        a_id, a = self.add_member("A One", "a@club.test")
        self.ok("POST", f"/members/{a_id}/erase", {}, self.boss)
        members = self.ok("GET", "/members", session=self.boss)["members"]
        erased = [m for m in members if m["id"] == a_id][0]
        self.assertEqual((erased["name"], erased["email"], erased["active"]), ("Former member", None, False))
        b_id, _ = self.add_member("B Two", "b@club.test")
        self.ok("DELETE", f"/members/{b_id}", session=self.boss)
        again = self.ok("POST", "/members", {"email": "b@club.test", "name": "B Two"}, self.boss, 201)
        self.assertEqual(again["id"], b_id)

    def test_member_edits_self(self):
        _, a = self.add_member("A One", "a@club.test")
        self.ok("PATCH", "/members/me", {"name": "Alice One", "phone": ""}, a)
        self.assertEqual(self.ok("GET", "/members/me", session=a)["name"], "Alice One")
        self.assertEqual(self.call("PATCH", "/members/me", {"email": "z@club.test"}, a)[0], 403)
        self.ok("POST", "/logout/all", {}, a)
        self.assertEqual(self.call("GET", "/members/me", session=a)[0], 401)

    def test_templates_match_standard_wording(self):
        sys.path.insert(0, ROOT)
        from club.mailer import DEFAULT_TEMPLATES
        for kind, text in DEFAULT_TEMPLATES.items():
            with open(os.path.join(ROOT, "templates", kind + ".txt")) as f:
                self.assertEqual(f.read(), text, kind)



class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.data = os.path.join(self.dir, "data")
        os.makedirs(self.data)
        with open(os.path.join(self.data, "now.txt"), "w") as f:
            f.write("2027-04-01T10:00:00Z")

    def tearDown(self):
        shutil.rmtree(self.dir)

    def test_invalid_setting_refuses_to_start(self):
        with open(os.path.join(self.data, "config.json"), "w") as f:
            json.dump({"reminder_hour": 25}, f)
        sys.path.insert(0, ROOT)
        import server
        from club.config import ConfigError
        with self.assertRaisesRegex(ConfigError, "reminder_hour"):
            server.build({"DATA_DIR": self.data, "ORGANISER_EMAIL": BOSS})

    def test_header_auth(self):
        srv = InProcessServer(self.data, {"AUTH": "header"})
        try:
            app = srv.app
            status, me = app.handle("GET", "/members/me", {"X-Member-Email": "Boss@Club.test"}, b"")
            self.assertEqual((status, me["organiser"]), (200, True))
            from club.service import ApiError
            with self.assertRaises(ApiError) as e:
                app.handle("GET", "/members/me", {"X-Member-Email": "stranger@x.test"}, b"")
            self.assertEqual(e.exception.status, 401)
            app.handle("POST", "/login/request", {}, json.dumps({"email": BOSS}).encode())
            self.assertEqual(glob.glob(os.path.join(self.data, "outbox", "*.json")), [])
        finally:
            srv.stop()

    def test_mail_sender_module_and_failures(self):
        mod_dir = os.path.join(self.dir, "mods")
        os.makedirs(mod_dir)
        with open(os.path.join(mod_dir, "flaky_mail.py"), "w") as f:
            f.write("sent = []\ndef send(message):\n    raise RuntimeError('mail is down')\n")
        sys.path.insert(0, mod_dir)
        srv = InProcessServer(self.data, {"MAIL_SENDER": "flaky_mail"})
        try:
            self.assertEqual(srv.call("POST", "/login/request", {"email": BOSS})[0], 200)
            # The link never arrived, so make a session directly in the database.
            conn = srv.app.club.db
            conn.execute("BEGIN IMMEDIATE")
            boss = srv.app.club.member_for_email(BOSS)
            from club.service import hash_secret
            token = secrets.token_urlsafe(8)
            conn.execute("INSERT INTO sessions VALUES (?,?,?,?)",
                         (hash_secret(token), boss["id"], "2027-01-01T00:00:00Z", "2028-01-01T00:00:00Z"))
            conn.execute("COMMIT")
            status, reply = srv.call("GET", "/mail/failures", session=token)
            self.assertEqual(status, 200)
            self.assertEqual(reply["failures"][0]["kind"], "login")
            self.assertFalse(reply["failures"][0]["gave_up"])
            self.assertNotIn("body", reply["failures"][0])
        finally:
            srv.stop()


if __name__ == "__main__":
    unittest.main()
