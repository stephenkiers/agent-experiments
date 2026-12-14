"""End to end: a real server, talked to over HTTP, with the clock in now.txt.

Run with:  python3 -m unittest discover -s tests
"""
import json
import os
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
BOSS = "boss@example.org"
START = "2027-05-10T08:00:00Z"


class Server:
    def __init__(self, data=None, organiser=BOSS, config=None, **env):
        self.data = data or tempfile.mkdtemp()
        if config is not None:
            self.write("config.json", json.dumps(config))
        if not os.path.exists(os.path.join(self.data, "now.txt")):
            self.at("2027-05-01T12:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        self.process = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, stderr=subprocess.PIPE, text=True,
            env=dict(os.environ, PORT=str(port), DATA_DIR=self.data,
                     ORGANISER_EMAIL=organiser, **env))
        for _ in range(200):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                if self.process.poll() is not None:
                    break
                time.sleep(0.05)
        self.process.kill()
        raise RuntimeError("server did not start: " + self.process.communicate()[1])

    def stop(self):
        self.process.kill()
        self.process.communicate()

    def write(self, name, text):
        with open(os.path.join(self.data, name), "w") as handle:
            handle.write(text)

    def at(self, when):
        self.write("now.txt", when)

    def call(self, method, path, body=None, session=None):
        headers = {"Authorization": f"Bearer {session}"} if session else {}
        request = urllib.request.Request(
            self.url + path, method=method, headers=headers,
            data=None if body is None else json.dumps(body).encode())
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def mail(self, to=None, kind=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as handle:
                    message = json.load(handle)
                if to in (None, message["to"]) and kind in (None, message["kind"]):
                    found.append(message)
        return found

    def login(self, email):
        before = len(self.mail(email, "login"))
        self.call("POST", "/login/request", {"email": email})
        links = self.mail(email, "login")
        assert len(links) == before + 1, "no login mail"
        # Outbox names are in sending order.
        token = links[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})[1]["session"]


class Case(unittest.TestCase):
    config = None

    def setUp(self):
        self.server = Server(config=self.config)
        self.addCleanup(lambda: shutil.rmtree(self.server.data, ignore_errors=True))
        self.addCleanup(lambda: self.server.stop())
        self.boss = self.server.login(BOSS)
        self.ids, self.sessions = {}, {}

    def ok(self, method, path, body=None, who=None):
        status, reply = self.server.call(method, path, body, self.sessions.get(who, self.boss))
        self.assertIn(status, (200, 201), reply)
        return reply

    def refused(self, method, path, body=None, who=None):
        status, reply = self.server.call(method, path, body, self.sessions.get(who, self.boss))
        self.assertTrue(400 <= status < 500, (status, reply))
        return reply["error"]

    def members(self, *names):
        for name in names:
            email = f"{name}@example.org"
            self.ids[name] = self.ok("POST", "/members", {
                "email": email, "name": f"{name.title()} Smith", "phone": f"07-{name}"})["id"]
            self.sessions[name] = self.server.login(email)

    def trip(self, places, starts_at=START):
        return self.ok("POST", "/trips",
                       {"title": "Ridge", "starts_at": starts_at, "places": places})["id"]

    def signup(self, trip, who, **body):
        return self.ok("POST", f"/trips/{trip}/signup", body, who)

    def view(self, trip, who=None):
        return self.ok("GET", f"/trips/{trip}", who=who)

    def names(self, trip, status):
        return [p["name"].split()[0].lower() for p in self.view(trip)[status]]

    def kinds(self, name):
        return [m["kind"] for m in self.server.mail(f"{name}@example.org")]

    def wait_for(self, check):
        for _ in range(60):
            if check():
                return
            time.sleep(0.05)
        self.fail("timed out")


class Bookings(Case):
    def test_waiting_list_guests_and_promotion(self):
        self.members("ann", "bob", "cat", "dan")
        trip = self.trip(2)
        self.signup(trip, "ann")
        self.signup(trip, "bob")
        self.assertEqual(self.signup(trip, "cat", guest_name="Gus"),
                         {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, "dan"), {"status": "waiting", "position": 2})
        self.ok("POST", f"/trips/{trip}/dropout", {}, "ann")
        # Cat and Gus do not fit in one place, so Dan goes and Cat keeps first turn.
        self.assertEqual(self.names(trip, "going"), ["bob", "dan"])
        self.assertEqual(self.names(trip, "waiting"), ["cat"])
        self.assertIn("promoted", self.kinds("dan"))
        self.ok("PATCH", f"/trips/{trip}", {"places": 4})
        self.assertEqual(self.view(trip)["places_taken"], 4)
        self.assertEqual(self.view(trip, "bob")["going"], ["Cat S. + guest", "Dan S."])
        self.ok("PATCH", f"/trips/{trip}", {"places": 1})
        self.assertEqual(self.view(trip)["places_taken"], 4)

    def test_what_members_may_see_and_do(self):
        self.members("ann", "bob")
        trip = self.trip(1)
        self.signup(trip, "ann")
        self.signup(trip, "bob")
        view = self.view(trip, "bob")
        self.assertNotIn("going", view)
        self.assertNotIn("07-", json.dumps(view))
        self.refused("POST", f"/trips/{trip}/dropout", {"member_id": self.ids["ann"]}, "bob")
        self.refused("GET", "/log", who="bob")
        self.refused("POST", "/members", {"email": " ANN@Example.org ", "name": "x"})
        self.ok("POST", f"/trips/{trip}/dropout", {"member_id": self.ids["ann"]})
        self.assertIn("an organiser", self.server.mail("ann@example.org")[-1]["body"])
        self.assertIn("dropped_out", [e["action"] for e in self.ok("GET", "/log")["log"]])

    def test_guest_refused_on_full_trip_and_removed(self):
        self.members("ann", "bob")
        trip = self.trip(2)
        self.signup(trip, "ann")
        self.signup(trip, "bob")
        self.refused("POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, "ann")
        self.assertEqual(self.names(trip, "going"), ["ann", "bob"])
        self.ok("POST", f"/trips/{trip}/dropout", {}, "bob")
        self.signup(trip, "ann", guest_name="Gus")
        self.refused("POST", f"/trips/{trip}/signup", {"guest_name": "Hal"}, "ann")
        self.signup(trip, "bob")
        self.ok("POST", f"/trips/{trip}/remove-guest", {}, "ann")
        self.assertEqual(self.names(trip, "going"), ["ann", "bob"])

    def test_last_day_offers_and_organiser_notices(self):
        self.members("ann", "bob", "cat", "dan")
        trip = self.trip(1)
        for name in ("ann", "bob", "cat"):
            self.signup(trip, name)
        self.server.at("2027-05-09T09:00:00Z")
        self.ok("POST", f"/trips/{trip}/dropout", {}, "ann")
        self.assertEqual(self.names(trip, "going"), [])
        self.assertIn("place_free", self.kinds("bob"))
        self.assertIn("place_free", self.kinds("cat"))
        self.assertIn("07-bob", self.server.mail(BOSS, "organiser_dropout")[-1]["body"])
        self.assertEqual(self.signup(trip, "dan"), {"status": "waiting", "position": 3})
        self.ok("POST", f"/trips/{trip}/accept", {}, "cat")
        self.assertIn("gone", self.refused("POST", f"/trips/{trip}/accept", {}, "bob"))
        self.assertEqual(self.names(trip, "waiting"), ["bob", "dan"])

    def test_started_cancelled_and_removed(self):
        self.members("ann", "bob")
        trip, other = self.trip(1), self.trip(1, "2027-06-01T08:00:00Z")
        for t in (trip, other):
            self.signup(t, "ann")
            self.signup(t, "bob")
        self.server.at(START)
        self.assertIn("started", self.refused("POST", f"/trips/{trip}/dropout", {}, "ann"))
        self.refused("PATCH", f"/trips/{trip}", {"places": 5})
        self.ok("DELETE", f"/members/{self.ids['ann']}")
        self.assertEqual(self.names(trip, "going"), ["ann"])
        self.assertEqual(self.names(other, "going"), ["bob"])
        self.assertEqual(self.server.call("GET", "/trips", None, self.sessions["ann"])[0], 401)
        self.ok("POST", f"/trips/{other}/cancel", {"reason": "Snow"})
        self.assertIn("Snow", self.server.mail("bob@example.org", "cancelled")[0]["body"])
        self.assertEqual([t["cancelled"] for t in self.ok("GET", "/trips")["trips"]], [True])
        self.assertEqual(len(self.ok("GET", "/trips?past=true")["trips"]), 2)


class TimedAndOutside(Case):
    def test_reminder_once_at_club_time_and_again_after_a_move(self):
        self.members("ann", "bob")
        trip = self.trip(1)
        self.signup(trip, "ann")
        self.signup(trip, "bob")
        self.server.at("2027-05-08T07:59:00Z")  # 08:59 in London
        time.sleep(0.8)
        self.assertEqual(self.server.mail(kind="reminder"), [])
        self.server.at("2027-05-08T08:00:00Z")
        self.wait_for(lambda: self.server.mail(kind="reminder"))
        self.server.stop()
        self.server = Server(data=self.server.data)
        time.sleep(0.8)
        self.assertEqual(len(self.server.mail(kind="reminder")), 1)
        self.boss = self.server.login(BOSS)
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-09T08:00:00Z"})
        self.wait_for(lambda: len(self.server.mail("ann@example.org", "reminder")) == 2)
        self.assertEqual(self.server.mail("bob@example.org", "reminder"), [])

    def test_login_limit_and_same_reply(self):
        for _ in range(5):
            replies = [self.server.call("POST", "/login/request", {"email": e})
                       for e in (BOSS, "nobody@example.org")]
            self.assertEqual(replies[0], replies[1])
        self.assertEqual(len(self.server.mail(BOSS, "login")), 3)  # one was in setUp

    def test_mail_down_then_export_and_import(self):
        self.members("ann", "bob")
        trip = self.trip(1)
        outbox = os.path.join(self.server.data, "outbox")
        shutil.rmtree(outbox)
        open(outbox, "w").close()  # a file where the folder should be
        self.signup(trip, "ann")
        self.signup(trip, "bob")
        failures = self.ok("GET", "/mail/failures")["failures"]
        self.assertEqual(len(failures), 2)
        dump = self.ok("GET", "/export")
        path = os.path.join(self.server.data, "export.json")
        self.server.write("export.json", json.dumps(dump))
        moved = Server(IMPORT_FILE=path)
        self.addCleanup(lambda: shutil.rmtree(moved.data, ignore_errors=True))
        self.addCleanup(moved.stop)
        moved.at("2027-05-01T12:16:00Z")  # unsent mail keeps its retry time
        self.wait_for(lambda: len(moved.mail()) == 2)
        session = moved.login(BOSS)
        view = moved.call("GET", f"/trips/{trip}", None, session)[1]
        self.assertEqual([p["name"] for p in view["waiting"]], ["Bob Smith"])
        os.remove(outbox)
        self.server.at("2027-05-01T12:16:00Z")
        self.wait_for(lambda: not self.ok("GET", "/mail/failures")["failures"])

    def test_organisers_and_recovery(self):
        status, _ = self.server.call("DELETE", "/members/1", None, self.boss)
        self.assertEqual(status, 409)
        self.server.stop()
        self.server = Server(data=self.server.data, organiser="new@example.org")
        session = self.server.login("new@example.org")
        self.assertEqual(self.server.call("DELETE", "/members/1", None, session)[0], 200)
        self.server.stop()
        self.server = Server(data=self.server.data, organiser="new@example.org")
        self.server.call("POST", "/login/request", {"email": BOSS})
        self.assertEqual(len(self.server.mail(BOSS)), 1)  # still removed


class Settings(unittest.TestCase):
    def test_nonsense_setting_stops_the_server(self):
        with self.assertRaisesRegex(RuntimeError, "late_window_hours"):
            Server(config={"late_window_hours": "soon"})


if __name__ == "__main__":
    unittest.main()
