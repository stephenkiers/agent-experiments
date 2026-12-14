"""End-to-end tests over HTTP: python3 -m unittest discover tests"""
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
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp()) / "data"
        self.data.mkdir()
        self.clock("2027-04-01T12:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.server = None
        self.start()
        self.boss = self.login(BOSS)

    def tearDown(self):
        self.stop()
        shutil.rmtree(self.data.parent)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data), ORGANISER_EMAIL=BOSS)
        self.server = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env,
                                       stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        self.server.terminate()
        self.server.wait()

    def clock(self, now):
        (self.data / "now.txt").write_text(now)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", "Bearer " + session)
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def mails(self, kind=None, to=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mails("login", email)[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def member(self, first):
        email = f"{first.lower()}@example.org"
        status, reply = self.call("POST", "/members", {
            "email": email, "name": f"{first} Smith", "phone": "07700 " + first}, self.boss)
        self.assertEqual(status, 201)
        return {"id": reply["id"], "email": email, "session": self.login(email)}

    def trip(self, places, starts_at="2027-05-01T08:00:00Z"):
        return self.call("POST", "/trips", {
            "title": "Hills", "starts_at": starts_at, "places": places}, self.boss)[1]["id"]

    def act(self, verb, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/{verb}", body, who["session"])

    def show(self, trip, session):
        return self.call("GET", f"/trips/{trip}", session=session)[1]

    def test_waiting_list_moves_up_and_passes_over_pairs(self):
        a, b, c = self.member("Ann"), self.member("Bob"), self.member("Cat")
        trip = self.trip(1)
        self.assertEqual(self.act("signup", trip, a)[1], {"status": "going"})
        self.assertEqual(self.act("signup", trip, b, guest_name="Gil")[1]["position"], 1)
        self.assertEqual(self.act("signup", trip, c)[1]["position"], 2)
        self.act("dropout", trip, a)
        self.assertEqual(self.show(trip, c["session"])["you"]["status"], "going")
        self.assertEqual(self.show(trip, b["session"])["you"]["position"], 1)
        promoted = self.mails("promoted", c["email"])
        self.assertEqual(len(promoted), 1)
        self.assertNotIn("organiser", promoted[0]["body"])  # nobody did it for them
        entries = self.call("GET", "/log", session=self.boss)[1]["entries"]
        self.assertEqual([e["actor_name"] for e in entries if e["action"] == "promoted"],
                         ["system"])

    def test_late_window_needs_accepting(self):
        a, b, c = self.member("Ann"), self.member("Bob"), self.member("Cat")
        trip = self.trip(1)
        for who in (a, b, c):
            self.act("signup", trip, who)
        self.clock("2027-04-30T12:00:00Z")
        self.act("dropout", trip, a)
        self.assertEqual(self.show(trip, self.boss)["places_taken"], 0)
        self.assertEqual(len(self.mails("place_free")), 2)
        self.assertEqual(self.act("accept", trip, c)[0], 200)
        self.assertEqual(self.act("accept", trip, b)[0], 409)

    def test_guests_and_privacy(self):
        a, b = self.member("Ann"), self.member("Bob")
        trip = self.trip(2)
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.assertEqual(self.act("signup", trip, a, guest_name="Gil")[0], 409)
        seen = self.show(trip, a["session"])
        self.assertEqual(seen["going"], [{"name": "Bob S.", "plus_guests": 0}])
        self.assertNotIn("07700", json.dumps(seen))
        self.act("dropout", trip, a)
        self.assertNotIn("going", self.show(trip, a["session"]))

    def test_reminder_once_across_restart_in_club_time(self):
        a, b = self.member("Ann"), self.member("Bob")
        trip = self.trip(5)
        self.act("signup", trip, a)
        self.stop()
        self.clock("2027-04-29T08:00:00Z")  # 09:00 British Summer Time
        self.start()
        time.sleep(1.5)
        self.assertEqual(len(self.mails("reminder")), 1)
        self.assertIn("09:00", self.mails("reminder")[0]["body"])
        self.act("signup", trip, b)
        self.assertEqual(len(self.mails("reminder", b["email"])), 1)
        self.stop()
        self.start()
        time.sleep(1.5)
        self.assertEqual(len(self.mails("reminder")), 2)

    def test_removal_and_last_organiser(self):
        a, b = self.member("Ann"), self.member("Bob")
        trip = self.trip(1)
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        before = len(self.mails(to=a["email"]))
        self.assertEqual(self.call("DELETE", f"/members/{a['id']}", session=self.boss)[0], 200)
        self.assertEqual(self.call("GET", "/trips", session=a["session"])[0], 401)
        self.assertEqual(self.show(trip, b["session"])["you"]["status"], "going")
        self.assertEqual(len(self.mails(to=a["email"])), before)
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)

    def test_login_limit_and_duplicate_address(self):
        replies = [self.call("POST", "/login/request", {"email": "no@example.org"})
                   for _ in range(4)]
        self.assertEqual(len({json.dumps(r) for r in replies}), 1)
        for _ in range(4):
            self.call("POST", "/login/request", {"email": BOSS})
        self.assertEqual(len(self.mails("login", BOSS)), 3)
        status, _ = self.call("POST", "/members", {
            "email": " Boss@Example.org ", "name": "Twin", "phone": ""}, self.boss)
        self.assertEqual(status, 409)

    def test_cancel_log_and_started(self):
        a = self.member("Ann")
        trip = self.trip(3)
        self.act("signup", trip, {"session": self.boss}, member_id=a["id"])
        self.call("POST", f"/trips/{trip}/cancel", {"reason": "Flood"}, self.boss)
        self.assertIn("Flood", self.mails("cancelled", a["email"])[0]["body"])
        self.assertTrue(self.call("GET", "/trips", session=a["session"])[1]["trips"][0]["cancelled"])
        actions = [e["action"] for e in self.call("GET", "/log", session=self.boss)[1]["entries"]]
        self.assertIn("signed_up", actions)
        self.assertIn("trip_cancelled", actions)
        other = self.trip(3)
        self.clock("2027-05-01T09:00:00Z")
        status, reply = self.act("signup", other, a)
        self.assertEqual(status, 409)
        self.assertIn("started", reply["error"])

    def test_failed_mail_keeps_the_signup(self):
        a = self.member("Ann")
        trip = self.trip(3)
        shutil.rmtree(self.data / "outbox")
        (self.data / "outbox").write_text("not a folder")
        self.assertEqual(self.act("signup", trip, a)[0], 200)
        failures = self.call("GET", "/mail/failures", session=self.boss)[1]["failures"]
        self.assertEqual(failures[0]["to"], a["email"])
        (self.data / "outbox").unlink()
        self.clock("2027-04-01T13:00:00Z")
        time.sleep(1.5)
        self.assertEqual(len(self.mails("signup", a["email"])), 1)


if __name__ == "__main__":
    unittest.main()
