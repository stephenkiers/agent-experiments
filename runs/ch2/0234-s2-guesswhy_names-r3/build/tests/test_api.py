"""End-to-end tests: start the real server, drive it over HTTP, move the clock.

Run from the repository root:  python3 -m unittest discover tests
"""
import glob
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@example.org"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


# TEST_INPROCESS=1 runs the app inside the test process instead of over HTTP, for
# machines (such as locked-down sandboxes) where listening on a port is not allowed.
INPROCESS = bool(os.environ.get("TEST_INPROCESS"))


class Server:
    def __init__(self, config=None, start="2027-04-01T08:00:00Z", env=None):
        self.dir = tempfile.mkdtemp()
        self.port = None if INPROCESS else free_port()
        self.env = env or {}
        if config is not None:
            with open(os.path.join(self.dir, "config.json"), "w") as f:
                json.dump(config, f)
        self.clock(start)
        self.start()

    def start(self):
        if INPROCESS:
            return self._start_inprocess()
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.dir,
                   ORGANISER_EMAIL=BOSS, **self.env)
        self.proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "server.py")],
                                     env=env, stderr=subprocess.PIPE)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("server did not start")

    def _start_inprocess(self):
        import threading
        sys.path.insert(0, ROOT)
        import server as server_module
        os.environ.update(self.env, ORGANISER_EMAIL=BOSS, DATA_DIR=self.dir)
        for key in ("MAIL_SENDER",):
            if key not in self.env:
                os.environ.pop(key, None)
        if "PYTHONPATH" in self.env:
            sys.path.insert(0, self.env["PYTHONPATH"])
        self.app = server_module.build_app(self.dir)
        self._stopping = threading.Event()

        def tick():
            while not self._stopping.wait(0.5):
                self.app.tick()
        threading.Thread(target=tick, daemon=True).start()

    def stop(self):
        if INPROCESS:
            self._stopping.set()
            return
        self.proc.terminate()
        self.proc.wait()
        self.proc.stderr.close()

    def clock(self, text):
        with open(os.path.join(self.dir, "now.txt"), "w") as f:
            f.write(text)

    def call(self, method, path, body=None, session=None):
        if INPROCESS:
            from urllib.parse import parse_qs, urlsplit
            url = urlsplit(path)
            return self.app.handle(method, url.path, parse_qs(url.query),
                                   f"Bearer {session}" if session else None,
                                   body if body is not None else {})
        data = json.dumps(body if body is not None else {}).encode()
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data,
                                     method=method)
        if session:
            req.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read())
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read())

    def mails(self, to=None, kind=None):
        found = []
        for path in sorted(glob.glob(os.path.join(self.dir, "outbox", "*.json"))):
            with open(path) as f:
                mail = json.load(f)
            if (to is None or mail["to"] == to) and (kind is None or mail["kind"] == kind):
                found.append(mail)
        return found

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        link = self.mails(email)[-1]["body"]
        token = re.search(r"token=([\w-]+)", link).group(1)
        status, reply = self.call("POST", "/login", {"token": token})
        assert status == 200, reply
        return reply["session"]


class Base(unittest.TestCase):
    config = None

    def setUp(self):
        self.s = Server(self.config)
        self.addCleanup(self.s.stop)
        self.boss = self.s.login(BOSS)

    def add_member(self, name, email=None, **extra):
        email = email or name.split()[0].lower() + "@example.org"
        status, reply = self.s.call("POST", "/members", dict(
            email=email, name=name, phone="0700 " + name, organiser=False, **extra), self.boss)
        self.assertEqual(status, 201, reply)
        return reply["id"], self.s.login(email)

    def add_trip(self, places=2, starts="2027-05-01T08:00:00Z", title="Ben Nevis"):
        status, reply = self.s.call("POST", "/trips", dict(
            title=title, starts_at=starts, places=places), self.boss)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def signup(self, session, trip, **body):
        return self.s.call("POST", f"/trips/{trip}/signup", body, session)

    def trip(self, trip, session=None):
        return self.s.call("GET", f"/trips/{trip}", session=session or self.boss)[1]


class TestBasics(Base):
    def test_waiting_list_and_promotion(self):
        a, sa = self.add_member("Ann Able")
        b, sb = self.add_member("Bob Baker")
        c, sc = self.add_member("Cy Cook")
        trip = self.add_trip(places=2)
        self.assertEqual(self.signup(sa, trip)[1], {"status": "going", "waiting": False})
        self.assertEqual(self.signup(sb, trip)[1]["status"], "going")
        self.assertEqual(self.signup(sc, trip)[1],
                         {"status": "waiting", "waiting": True, "position": 1})
        self.assertEqual(self.signup(sc, trip)[1]["position"], 1)   # repeat is harmless
        self.s.call("POST", f"/trips/{trip}/dropout", {}, sa)
        self.assertEqual(self.trip(trip, sc)["me"]["status"], "going")
        self.assertEqual(len(self.s.mails("cy@example.org", "promoted")), 1)
        detail = self.trip(trip)
        self.assertEqual([p["member_id"] for p in detail["going"]], [b, c])
        self.assertEqual(detail["places_taken"], 2)
        # a going member sees short names only; a non-going member sees no list
        self.assertEqual(self.trip(trip, sb)["going"], [{"name": "Bob B."}, {"name": "Cy C."}])
        self.assertNotIn("going", self.trip(trip, sa))

    def test_errors_are_plain_sentences(self):
        status, reply = self.s.call("POST", "/trips", {"title": "", "starts_at": "x"}, self.boss)
        self.assertEqual(status, 400)
        self.assertTrue(reply["message"].endswith("."))
        self.assertEqual(self.s.call("GET", "/trips")[0], 401)
        _, sa = self.add_member("Ann Able")
        self.assertEqual(self.s.call("GET", "/members", session=sa)[0], 403)

    def test_login_privacy_and_rate_limit(self):
        for _ in range(5):
            status, reply = self.s.call("POST", "/login/request", {"email": "nobody@x.org"})
            self.assertEqual(status, 200)
        self.assertEqual(self.s.mails("nobody@x.org"), [])
        before = len(self.s.mails(BOSS))
        for _ in range(5):
            self.s.call("POST", "/login/request", {"email": " " + BOSS.upper()})
        self.assertEqual(len(self.s.mails(BOSS)) - before, 3 - before)

    def test_duplicate_email_and_removal(self):
        a, sa = self.add_member("Ann Able")
        status, _ = self.s.call("POST", "/members", dict(
            email=" ANN@example.org", name="x", phone="1"), self.boss)
        self.assertEqual(status, 409)
        trip = self.add_trip(places=1)
        self.signup(sa, trip)
        b, sb = self.add_member("Bob Baker")
        self.signup(sb, trip)
        self.assertEqual(self.s.call("DELETE", f"/members/{a}", session=self.boss)[0], 200)
        self.assertEqual(self.s.call("GET", "/trips", session=sa)[0], 401)
        self.assertEqual(self.trip(trip, sb)["me"]["status"], "going")
        self.assertEqual(self.s.mails("ann@example.org", "dropout"), [])
        self.assertEqual(self.s.call("DELETE", "/members/1", session=self.boss)[0], 409)

    def test_reminder_once_and_after_restart(self):
        a, sa = self.add_member("Ann Able")
        trip = self.add_trip(starts="2027-05-04T10:00:00Z")
        self.signup(sa, trip)
        self.assertEqual(self.s.mails("ann@example.org", "reminder"), [])
        self.s.clock("2027-05-02T08:30:00Z")   # 09:00 BST is 08:00 UTC
        time.sleep(2)
        self.assertEqual(len(self.s.mails("ann@example.org", "reminder")), 1)
        self.s.stop()
        self.s.start()
        time.sleep(1.5)
        self.assertEqual(len(self.s.mails("ann@example.org", "reminder")), 1)
        # moving the trip gives a fresh reminder
        self.s.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-04T11:00:00Z"}, self.boss)
        time.sleep(1.5)
        self.assertEqual(len(self.s.mails("ann@example.org", "reminder")), 2)

    def test_late_signup_gets_reminder_at_once(self):
        a, sa = self.add_member("Ann Able")
        trip = self.add_trip(starts="2027-04-02T10:00:00Z")
        self.signup(sa, trip)
        time.sleep(1)
        self.assertEqual(len(self.s.mails("ann@example.org", "reminder")), 1)

    def test_cancel_and_started(self):
        a, sa = self.add_member("Ann Able")
        trip = self.add_trip()
        self.signup(sa, trip)
        self.assertTrue(self.s.call("POST", f"/trips/{trip}/cancel", {}, self.boss)[1]["cancelled"])
        self.s.call("POST", f"/trips/{trip}/cancel", {}, self.boss)
        self.assertEqual(len(self.s.mails("ann@example.org", "cancelled")), 1)
        self.assertEqual(self.signup(sa, trip)[0], 409)
        trip2 = self.add_trip(starts="2027-04-02T08:00:00Z")
        self.s.clock("2027-04-02T09:00:00Z")
        self.assertEqual(self.signup(sa, trip2)[0], 409)
        listing = self.s.call("GET", "/trips", session=sa)[1]["trips"]
        self.assertEqual([t["id"] for t in listing], [trip])
        past = self.s.call("GET", "/trips?include_past=true", session=sa)[1]["trips"]
        self.assertEqual({t["id"] for t in past}, {trip, trip2})

    def test_log_and_organiser_acting_for_member(self):
        a, sa = self.add_member("Ann Able")
        trip = self.add_trip(places=1)
        b, sb = self.add_member("Bob Baker")
        self.signup(sa, trip)
        status, reply = self.signup(self.boss, trip, member_id=b)
        self.assertEqual(reply, {"status": "waiting", "waiting": True, "position": 1})
        self.assertEqual(len(self.s.mails("bob@example.org", "by_organiser")), 1)
        self.assertEqual(self.signup(sa, trip, member_id=b)[0], 403)
        log = self.s.call("GET", "/log", session=self.boss)[1]["log"]
        self.assertEqual(log[0]["by"], BOSS)
        self.assertEqual(log[0]["member"], "bob@example.org")


class TestGuestsAndLateWindow(Base):
    def test_guest_waits_with_member_and_passed_over(self):
        a, sa = self.add_member("Ann Able")
        b, sb = self.add_member("Bob Baker")
        c, sc = self.add_member("Cy Cook")
        trip = self.add_trip(places=2)
        self.signup(sa, trip)
        self.signup(sb, trip)
        self.assertEqual(self.signup(sc, trip, guest_name="Zed")[1]["status"], "waiting")
        self.s.call("POST", f"/trips/{trip}/dropout", {}, sa)
        # one place free, Cy needs two: the place is held for Cy, not given away
        me = self.trip(trip, sc)["me"]
        self.assertEqual(me["status"], "offered")
        self.assertTrue(me["offer_expires_at"])
        status, reply = self.s.call("POST", f"/trips/{trip}/accept", {}, sc)
        self.assertEqual((status, reply["status"]), (200, "going"))
        self.assertEqual(self.trip(trip, sc)["me"]["guest_name"], None)

    def test_single_passes_pair(self):
        a, sa = self.add_member("Ann Able")
        b, sb = self.add_member("Bob Baker")
        c, sc = self.add_member("Cy Cook")
        d, sd = self.add_member("Di Dale")
        trip = self.add_trip(places=2)
        self.signup(sa, trip)
        self.signup(sb, trip)
        self.signup(sc, trip, guest_name="Zed")
        self.signup(sd, trip)
        self.s.call("POST", f"/trips/{trip}/dropout", {}, sa)
        # one place free: Cy needs two, so Di (who needs one) is given it, and Cy stays first
        self.assertEqual(self.trip(trip, sd)["me"]["status"], "going")
        me = self.trip(trip, sc)["me"]
        self.assertEqual((me["status"], me["position"]), ("waiting", 1))
        self.s.call("POST", f"/trips/{trip}/dropout", {}, sb)   # a place again: held for Cy
        self.assertEqual(self.trip(trip, sc)["me"]["status"], "offered")
        self.s.clock("2027-04-02T09:00:01Z")   # Cy let the offer lapse
        time.sleep(1.2)
        me = self.trip(trip, sc)["me"]
        self.assertEqual((me["status"], me["position"]), ("waiting", 1))

    def test_add_guest_rules(self):
        a, sa = self.add_member("Ann Able")
        b, sb = self.add_member("Bob Baker")
        trip = self.add_trip(places=2)
        self.signup(sa, trip)
        self.signup(sb, trip)
        status, reply = self.signup(sa, trip, guest_name="Zed")
        self.assertEqual(status, 409)
        self.assertEqual(self.trip(trip, sa)["places_taken"], 2)
        self.s.call("PATCH", f"/trips/{trip}", {"places": 3}, self.boss)
        self.assertEqual(self.signup(sa, trip, guest_name="Zed")[1]["guest_name"], "Zed")
        self.assertEqual(self.signup(sa, trip, guest_name="Yan")[0], 409)
        self.assertEqual(self.signup(sa, trip, guest_name="Zed")[0], 200)

    def test_late_window(self):
        a, sa = self.add_member("Ann Able")
        b, sb = self.add_member("Bob Baker")
        c, sc = self.add_member("Cy Cook")
        d, sd = self.add_member("Di Dale")
        trip = self.add_trip(places=1, starts="2027-04-03T08:00:00Z")
        self.signup(sa, trip)
        self.signup(sb, trip)
        self.signup(sc, trip)
        self.s.clock("2027-04-02T10:00:00Z")   # inside the last 24 hours
        self.s.call("POST", f"/trips/{trip}/dropout", {}, sa)
        time.sleep(1)
        self.assertEqual(self.trip(trip, sb)["me"]["status"], "waiting")
        self.assertEqual(len(self.s.mails("bob@example.org", "late_free")), 1)
        self.assertEqual(len(self.s.mails("cy@example.org", "late_free")), 1)
        self.assertEqual(self.signup(sd, trip)[0], 409)   # outsiders cannot jump in
        self.assertEqual(self.s.call("POST", f"/trips/{trip}/accept", {}, sc)[0], 200)
        self.assertEqual(self.s.call("POST", f"/trips/{trip}/accept", {}, sc)[0], 200)
        self.assertEqual(self.s.call("POST", f"/trips/{trip}/accept", {}, sb)[0], 409)
        self.assertEqual(len(self.s.mails("bob@example.org", "late_taken")), 1)

    def test_places_reduced_keeps_everyone(self):
        a, sa = self.add_member("Ann Able")
        b, sb = self.add_member("Bob Baker")
        c, sc = self.add_member("Cy Cook")
        trip = self.add_trip(places=2)
        self.signup(sa, trip)
        self.signup(sb, trip)
        self.s.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.signup(sc, trip)
        self.s.call("POST", f"/trips/{trip}/dropout", {}, sa)
        self.assertEqual(self.trip(trip, sc)["me"]["status"], "waiting")
        self.s.call("POST", f"/trips/{trip}/dropout", {}, sb)
        self.assertEqual(self.trip(trip, sc)["me"]["status"], "going")


class TestMail(unittest.TestCase):
    def test_bad_config_stops_server(self):
        for config in ({"guest_limit": "two"}, {"timezone": "Mars/Base"}):
            directory = tempfile.mkdtemp()
            with open(os.path.join(directory, "config.json"), "w") as f:
                json.dump(config, f)
            result = subprocess.run([sys.executable, os.path.join(ROOT, "server.py")],
                                    env=dict(os.environ, PORT="1", DATA_DIR=directory),
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(list(config)[0], result.stderr)

    def test_custom_sender_and_failures(self):
        module_dir = tempfile.mkdtemp()
        with open(os.path.join(module_dir, "fake_mail.py"), "w") as f:
            f.write("import json, os\n"
                    "def send(message):\n"
                    "    if message['to'] == 'bad@example.org': raise OSError('rejected')\n"
                    "    with open(os.environ['DATA_DIR'] + '/sent.jsonl', 'a') as out:\n"
                    "        out.write(json.dumps(message) + '\\n')\n")
        server = Server(env={"MAIL_SENDER": "fake_mail", "PYTHONPATH": module_dir})
        self.addCleanup(server.stop)
        server.call("POST", "/login/request", {"email": BOSS})
        with open(os.path.join(server.dir, "sent.jsonl")) as f:
            sent = [json.loads(line) for line in f]
        self.assertEqual([m["to"] for m in sent], [BOSS])
        self.assertEqual(server.mails(), [])      # nothing in the outbox
        token = re.search(r"token=([\w-]+)", sent[0]["body"]).group(1)
        boss = server.call("POST", "/login", {"token": token})[1]["session"]
        status, _ = server.call("POST", "/members", dict(
            email="bad@example.org", name="Bad", phone="1"), boss)
        self.assertEqual(status, 201)             # the action goes through anyway
        failures = server.call("GET", "/mail/failures", session=boss)[1]["failures"]
        self.assertEqual([f["to"] for f in failures], ["bad@example.org"])
        self.assertFalse(failures[0]["gave_up"])
        server.clock("2027-04-05T08:00:00Z")      # past mail_retry_days
        time.sleep(1.2)
        failures = server.call("GET", "/mail/failures", session=boss)[1]["failures"]
        self.assertTrue(failures[0]["gave_up"])


if __name__ == "__main__":
    unittest.main()
