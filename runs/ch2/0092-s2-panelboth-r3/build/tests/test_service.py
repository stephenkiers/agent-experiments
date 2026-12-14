"""End-to-end tests: each starts a real server and talks to it over HTTP.

    python3 -m unittest discover -s tests
"""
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
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from club import wording  # noqa: E402

BOSS = "boss@example.org"
TRIP_DAY = "2027-05-15T08:00:00Z"   # 09:00 in London


class Server:
    def __init__(self, data=None, now="2027-05-01T08:00:00Z", config=None, **env):
        self.data = Path(data or tempfile.mkdtemp())
        self.data.mkdir(parents=True, exist_ok=True)
        self.clock(now)
        if config:
            (self.data / "config.json").write_text(json.dumps(config))
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data),
                        ORGANISER_EMAIL=BOSS, **env)
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=self.env,
                                        stderr=subprocess.DEVNULL)
        for _ in range(200):
            try:
                self.call("GET", "/health")
                return
            except OSError:
                if self.process.poll() is not None:
                    break
                time.sleep(0.05)
        raise RuntimeError("server did not start")

    def stop(self):
        self.process.terminate()
        self.process.wait(10)

    def clock(self, now):
        partial = self.data / "now.tmp"
        partial.write_text(now)
        partial.replace(self.data / "now.txt")

    def call(self, method, path, body=None, session=None, headers=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(), headers=headers or {})
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def mail(self, to=None, kind=None):
        found = [json.loads(p.read_text()) for p in sorted(self.data.glob("outbox/*.json"))]
        return [m for m in found if to in (None, m["to"]) and kind in (None, m["kind"])]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = re.search(r"token=([\w-]+)", self.mail(email, "login")[-1]["body"]).group(1)
        return self.call("POST", "/login", {"token": token})[1]["session"]


class Case(unittest.TestCase):
    options = {}

    def setUp(self):
        self.server = Server(**self.options)
        self.addCleanup(shutil.rmtree, self.server.data, True)
        self.addCleanup(lambda: self.server.stop())
        self.boss = self.server.log_in(BOSS)
        self.ids, self.sessions = {}, {}

    def api(self, method, path, body=None, who=None, expect=200):
        status, reply = self.server.call(method, path, body,
                                         self.sessions[who] if who else self.boss)
        self.assertEqual(status, expect, reply)
        return reply

    def members(self, *names):
        for name in names:
            email = f"{name.lower()}@example.org"
            self.ids[name] = self.api("POST", "/members", {
                "email": email, "name": f"{name} Jones", "phone": "07700 900000"}, expect=201)["id"]
            self.sessions[name] = self.server.log_in(email)

    def trip(self, places=1, starts_at=TRIP_DAY):
        return self.api("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                           "places": places}, expect=201)["id"]

    def act(self, trip, action, who, body=None, expect=200):
        return self.api("POST", f"/trips/{trip}/{action}", body or {}, who, expect)

    def kinds(self, name):
        return [m["kind"] for m in self.server.mail(f"{name.lower()}@example.org")
                if m["kind"] != "login"]

    def wait_for(self, condition):
        deadline = time.monotonic() + 3
        while not condition():
            self.assertLess(time.monotonic(), deadline, "did not happen in time")
            time.sleep(0.05)


class Booking(Case):
    def test_waiting_list_and_automatic_move_up(self):
        self.members("Ann", "Bob", "Cat")
        trip = self.trip()
        self.assertEqual(self.act(trip, "signup", "Ann"), {"status": "going"})
        self.assertEqual(self.act(trip, "signup", "Bob"),
                         {"status": "waiting", "waiting": True, "position": 1})
        self.assertEqual(self.act(trip, "signup", "Cat")["position"], 2)
        self.assertEqual(self.act(trip, "dropout", "Ann"), {"status": "not_signed_up"})
        self.assertEqual(self.act(trip, "dropout", "Ann"), {"status": "not_signed_up"})
        self.assertEqual(self.act(trip, "signup", "Bob"), {"status": "going"})
        self.assertIn("promoted", self.kinds("Bob"))
        self.assertEqual(self.server.mail(BOSS, "organiser_alert"), [])

    def test_guest_is_passed_over_but_keeps_first_place(self):
        self.members("Ann", "Bob", "Cat", "Dan")
        trip = self.trip(places=2)
        self.act(trip, "signup", "Ann")
        self.act(trip, "signup", "Bob")
        self.act(trip, "signup", "Cat", {"guest_name": "Gus"})
        self.act(trip, "signup", "Dan")
        self.act(trip, "dropout", "Ann")
        self.assertEqual(self.act(trip, "signup", "Dan"), {"status": "going"})
        self.assertEqual(self.act(trip, "signup", "Cat")["position"], 1)
        self.act(trip, "dropout", "Dan")
        self.act(trip, "dropout", "Bob")
        self.assertEqual(self.act(trip, "signup", "Cat"), {"status": "going"})

    def test_late_window_first_to_accept(self):
        self.members("Ann", "Bob", "Cat")
        trip = self.trip()
        self.act(trip, "signup", "Ann")
        self.act(trip, "signup", "Bob", {"guest_name": "Gus"}, expect=200)
        self.act(trip, "signup", "Cat")
        self.server.clock("2027-05-14T10:00:00Z")
        self.act(trip, "dropout", "Ann")
        for name in ("Bob", "Cat"):
            self.assertIn("place_free", self.kinds(name))
            self.assertEqual(self.api("GET", f"/trips/{trip}", who=name)["me"],
                             {"status": "offered"})
        self.assertTrue(self.server.mail(BOSS, "organiser_alert"))
        self.act(trip, "accept", "Bob", expect=409)
        self.assertEqual(self.act(trip, "accept", "Cat"), {"status": "going"})
        self.assertEqual(self.act(trip, "accept", "Cat"), {"status": "going"})
        self.act(trip, "accept", "Bob", expect=409)

    def test_window_opening_tells_those_passed_over_and_empty_place_alert(self):
        self.members("Ann", "Bob", "Cat")
        trip = self.trip(places=2)
        self.act(trip, "signup", "Ann")
        self.act(trip, "signup", "Bob")
        self.act(trip, "signup", "Cat", {"guest_name": "Gus"})
        self.act(trip, "dropout", "Ann")
        self.assertNotIn("place_free", self.kinds("Cat"))
        self.server.clock("2027-05-14T09:00:00Z")
        self.wait_for(lambda: "place_free" in self.kinds("Cat"))
        self.server.clock("2027-05-15T02:00:00Z")
        self.wait_for(lambda: self.server.mail(BOSS, "empty_place"))

    def test_privacy_overfull_and_started(self):
        self.members("Ann", "Bob", "Cat")
        trip = self.trip(places=3)
        self.act(trip, "signup", "Ann")
        self.act(trip, "signup", "Bob", {"guest_name": "Gus"})
        seen = self.api("GET", f"/trips/{trip}", who="Ann")
        self.assertEqual(seen["going"], [{"name": "Bob J. + guest"}])
        self.assertNotIn("contacts", seen)
        self.assertNotIn("going", self.api("GET", f"/trips/{trip}", who="Cat"))
        self.api("PATCH", f"/trips/{trip}", {"places": 1})
        full = self.api("GET", f"/trips/{trip}")
        self.assertEqual((full["places_taken"], len(full["going"]), full["contacts"]), (3, 2, [1]))
        self.assertEqual(self.act(trip, "signup", "Cat")["status"], "waiting")
        self.server.clock("2027-05-15T08:00:00Z")
        self.assertEqual(self.act(trip, "dropout", "Ann", expect=409)["error"], "trip_started")


class Reminders(Case):
    def test_once_at_nine_club_time_and_straight_away_for_latecomers(self):
        self.members("Ann", "Bob")
        trip = self.trip(places=5)
        self.act(trip, "signup", "Ann")
        self.server.clock("2027-05-13T07:59:00Z")
        time.sleep(1)
        self.assertNotIn("reminder", self.kinds("Ann"))
        self.server.clock("2027-05-13T08:00:00Z")     # 09:00 in London
        self.wait_for(lambda: "reminder" in self.kinds("Ann"))
        self.act(trip, "signup", "Bob")
        self.assertEqual(self.kinds("Bob"), ["signup", "reminder"])
        self.server.stop()
        self.server = Server(self.server.data, "2027-05-13T10:00:00Z")
        time.sleep(1)
        self.assertEqual(self.kinds("Ann").count("reminder"), 1)
        self.api("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-22T08:00:00Z"})
        self.server.clock("2027-05-20T08:00:00Z")
        self.wait_for(lambda: self.kinds("Ann").count("reminder") == 2)


class Admin(Case):
    def test_members_log_login_limit_and_removal(self):
        self.members("Ann", "Bob")
        self.api("POST", "/members", {"email": " ANN@example.org ", "name": "A"}, expect=409)
        self.api("PATCH", "/members/1", {"organiser": False}, expect=409)
        self.api("DELETE", "/members/1", expect=409)
        self.api("GET", "/log", who="Ann", expect=403)
        for _ in range(5):
            self.assertEqual(self.server.call("POST", "/login/request",
                                              {"email": "bob@example.org"}), (200, {}))
        self.assertEqual(len(self.server.mail("bob@example.org", "login")), 3)
        trip = self.trip()
        self.act(trip, "signup", "Ann")
        self.act(trip, "signup", "Bob")
        self.api("DELETE", f"/members/{self.ids['Ann']}")
        self.api("GET", "/trips", who="Ann", expect=401)
        self.assertEqual(self.kinds("Ann"), ["signup"])
        self.assertIn("promoted", self.kinds("Bob"))
        entry = self.api("GET", "/log")["log"][-1]
        self.assertEqual((entry["action"], entry["by"], entry["member"]),
                         ("moved_up", None, "bob@example.org"))

    def test_export_then_import(self):
        self.members("Ann", "Bob")
        trip = self.trip()
        self.act(trip, "signup", "Ann")
        self.act(trip, "signup", "Bob")
        data = self.api("GET", "/export")
        self.assertNotIn("token=", json.dumps(data))
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / "export.json").write_text(json.dumps(data))
        self.server.stop()
        env = {"IMPORT_FILE": str(folder / "export.json")}
        self.server = Server(folder / "data", **env)
        self.server.stop()
        self.server = Server(folder / "data", **env)  # restarting with it set is fine
        self.boss = self.server.log_in(BOSS)
        copy = self.api("GET", "/export")
        for key in ("members", "trips", "bookings", "log"):
            self.assertEqual(copy[key], data[key])
        self.server.stop()
        with self.assertRaises(RuntimeError):
            Server(self.server.data, IMPORT_FILE=str(ROOT / "README.md"))


class MailDown(Case):
    def test_action_succeeds_failure_is_listed_and_retried(self):
        self.server.stop()
        plugins = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, plugins, True)
        (plugins / "flaky.py").write_text(
            "import os\nfrom club import outbox\n"
            "def send(message):\n"
            "    if message['kind'] == 'signup' and os.path.exists(os.environ['DATA_DIR']+'/down'):\n"
            "        raise OSError('mail service down')\n"
            "    outbox.send(message)\n")
        self.server = Server(self.server.data, MAIL_SENDER="flaky", PYTHONPATH=str(plugins))
        self.members("Ann")
        (self.server.data / "down").touch()
        self.assertEqual(self.act(self.trip(), "signup", "Ann"), {"status": "going"})
        [failure] = self.api("GET", "/mail/failures")["failures"]
        self.assertEqual((failure["to"], failure["retrying"]), ("ann@example.org", True))
        (self.server.data / "down").unlink()
        self.server.clock("2027-05-01T08:05:00Z")
        self.wait_for(lambda: self.kinds("Ann") == ["signup"])
        self.assertEqual(self.api("GET", "/mail/failures")["failures"], [])


class Templates(unittest.TestCase):
    def test_shipped_files_are_complete_and_used(self):
        for kind, standard in wording.STANDARD.items():
            text = (wording.FOLDER / f"{kind}.txt").read_text(encoding="utf-8")
            values = dict.fromkeys(wording.EXTRA[kind] | {"name", "trip_title", "trip_time"}, "x")
            wording._fill(kind, text, values)
            wording._fill(kind, standard, values)


if __name__ == "__main__":
    unittest.main()
