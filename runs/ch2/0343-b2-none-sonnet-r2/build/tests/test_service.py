"""End-to-end tests: start `server.py` and talk to it as CONTRACT.md describes.

Run with `python3 -m unittest`.
"""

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
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"
START = "2027-05-01T08:00:00Z"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "data"
        self.data.mkdir()
        self.clock("2027-01-01T00:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.start()
        self.boss = self.log_in(BOSS)["session"]

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data),
                   ORGANISER_EMAIL=BOSS)
        self.process = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        self.addCleanup(self.stop, self.process)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self, process):
        process.terminate()
        process.wait(10)

    # Helpers

    def clock(self, when):
        (self.data / "now.txt").write_text(when)

    def call(self, method, path, body=None, session=None, raw=None):
        if body is not None:
            raw = json.dumps(body).encode()
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=raw, method=method
        )
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def ok(self, method, path, body=None, session=None, status=200):
        got, reply = self.call(method, path, body, session)
        self.assertEqual(got, status, reply)
        return reply

    def mail(self, to=None, kind=None):
        files = sorted((self.data / "outbox").glob("*.json"))
        messages = [json.loads(f.read_text()) for f in files]
        return [m for m in messages
                if to in (None, m["to"]) and kind in (None, m["kind"])]

    def token(self, address):
        self.ok("POST", "/login/request", {"email": address})
        body = self.mail(address, "login")[-1]["body"]
        return re.search(r"https://club\.example/login\?token=([\w-]+)", body)[1]

    def log_in(self, address):
        return self.ok("POST", "/login", {"token": self.token(address)})

    def member(self, name, organiser=False):
        address = f"{name}@example.org"
        new = {"email": address, "name": name, "phone": "0700", "organiser": organiser}
        member_id = self.ok("POST", "/members", new, self.boss, 201)["id"]
        return member_id, self.log_in(address)["session"], address

    def trip(self, places=1, starts_at=START):
        new = {"title": "Ridge walk", "starts_at": starts_at, "places": places}
        return f"/trips/{self.ok('POST', '/trips', new, self.boss, 201)['id']}"

    def join(self, trip, session):
        return self.ok("POST", trip + "/signup", {}, session)

    def names(self, trip, key):
        return [p["name"] for p in self.ok("GET", trip, session=self.boss)[key]]

    def wait_for(self, count, kind):
        deadline = time.monotonic() + 2
        while len(self.mail(kind=kind)) < count and time.monotonic() < deadline:
            time.sleep(0.05)
        time.sleep(1.2)  # long enough to catch a duplicate
        self.assertEqual(len(self.mail(kind=kind)), count)

    # Logging in and permissions

    def test_login_link_works_once_and_expires(self):
        token = self.token(BOSS)
        self.assertTrue(self.ok("POST", "/login", {"token": token})["organiser"])
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)
        token = self.token(BOSS)
        self.clock("2027-01-01T02:00:00Z")
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)

    def test_strangers_get_no_mail_and_no_hint(self):
        before = len(self.mail())
        self.ok("POST", "/login/request", {"email": "who@example.org"})
        self.assertEqual(len(self.mail()), before)

    def test_permissions_and_logout(self):
        _, ann, _ = self.member("ann")
        trip = self.trip()
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertEqual(self.call("POST", "/trips", {}, ann)[0], 403)
        self.assertEqual(self.call("POST", trip + "/cancel", {}, ann)[0], 403)
        self.assertNotIn("going", self.ok("GET", trip, session=ann))
        self.ok("POST", "/logout", {}, ann)
        self.assertEqual(self.call("GET", "/trips", session=ann)[0], 401)

    def test_bad_requests(self):
        trip = self.trip()
        good = {"title": "T", "starts_at": START, "places": 3}
        for field, value in [("places", 0), ("places", True), ("places", "3"),
                             ("title", ""), ("title", "a\nb"), ("starts_at", "soon"),
                             ("starts_at", "2026-01-01T00:00:00Z")]:
            with self.subTest(field=field, value=value):
                body = dict(good, **{field: value})
                self.assertEqual(self.call("POST", "/trips", body, self.boss)[0], 400)
        for raw in (b"{", b"[]"):
            self.assertEqual(
                self.call("POST", "/trips", session=self.boss, raw=raw)[0], 400)
        self.assertEqual(self.call("GET", "/nothing")[0], 404)
        self.assertEqual(self.call("GET", "/trips/999", session=self.boss)[0], 404)
        self.assertEqual(self.call("PUT", trip, {}, self.boss)[0], 405)
        self.assertEqual(self.call("OPTIONS", trip)[0], 501)

    # Sign-ups

    def test_waiting_list_and_promotion(self):
        _, ann, _ = self.member("ann")
        _, bob, bob_mail = self.member("bob")
        _, cat, _ = self.member("cat")
        trip = self.trip()
        self.assertEqual(self.join(trip, ann), {"status": "going"})
        self.assertEqual(self.join(trip, bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.join(trip, cat), {"status": "waiting", "position": 2})
        self.assertEqual(self.call("POST", trip + "/signup", {}, ann)[0], 409)
        self.ok("POST", trip + "/dropout", {}, ann)
        self.assertEqual(self.names(trip, "going"), ["bob"])
        self.assertEqual(self.names(trip, "waiting"), ["cat"])
        self.assertEqual(len(self.mail(bob_mail, "promoted")), 1)
        self.assertEqual(self.ok("GET", trip, session=cat)["my_position"], 1)
        self.assertEqual(self.join(trip, ann), {"status": "waiting", "position": 2})

    def test_changing_places_and_time(self):
        _, ann, ann_mail = self.member("ann")
        _, bob, bob_mail = self.member("bob")
        trip = self.trip(places=2)
        self.join(trip, ann)
        self.join(trip, bob)
        self.ok("PATCH", trip, {"places": 1}, self.boss)
        self.assertEqual(self.names(trip, "waiting"), ["bob"])
        self.assertEqual(len(self.mail(bob_mail, "demoted")), 1)
        self.assertEqual(self.mail(ann_mail, "changed"), [])
        self.ok("PATCH", trip, {"places": 2, "starts_at": "2027-05-02T08:00:00Z"},
                self.boss)
        self.assertEqual(len(self.mail(ann_mail, "changed")), 1)
        self.assertIn("2 May 2027", self.mail(bob_mail, "promoted")[0]["body"])

    def test_cancel(self):
        _, ann, _ = self.member("ann")
        _, bob, _ = self.member("bob")
        trip = self.trip()
        self.join(trip, ann)
        self.join(trip, bob)
        self.ok("POST", trip + "/cancel", {}, self.boss)
        self.assertEqual(len(self.mail(kind="cancelled")), 2)
        self.assertEqual(self.call("POST", trip + "/dropout", {}, ann)[0], 409)
        self.clock("2027-04-30T12:00:00Z")
        self.wait_for(0, "reminder")

    def test_removing_a_member_keeps_history(self):
        ann_id, ann, _ = self.member("ann")
        _, bob, _ = self.member("bob")
        past = self.trip(starts_at="2027-02-01T08:00:00Z")
        future = self.trip()
        for trip in (past, future):
            self.join(trip, ann)
            self.join(trip, bob)
        self.clock("2027-03-01T00:00:00Z")
        self.ok("DELETE", f"/members/{ann_id}", session=self.boss)
        self.assertEqual(self.names(past, "going"), ["ann"])
        self.assertEqual(self.names(future, "going"), ["bob"])
        self.assertEqual(self.call("GET", "/trips", session=ann)[0], 401)
        self.member("ann")  # the address can be used again

    def test_last_organiser_cannot_be_removed(self):
        me = self.log_in(BOSS)["member_id"]
        self.assertEqual(
            self.call("DELETE", f"/members/{me}", session=self.boss)[0], 409)

    # Reminders

    def test_reminders(self):
        _, ann, ann_mail = self.member("ann")
        _, bob, _ = self.member("bob")
        trip = self.trip()
        self.join(trip, ann)
        self.join(trip, bob)
        self.clock("2027-04-30T07:59:00Z")
        self.wait_for(0, "reminder")
        self.clock("2027-04-30T08:00:00Z")
        self.wait_for(1, "reminder")
        self.assertEqual(self.mail(kind="reminder")[0]["to"], ann_mail)
        self.ok("POST", trip + "/dropout", {}, ann)
        self.wait_for(2, "reminder")  # bob moved up
        self.ok("PATCH", trip, {"starts_at": "2027-06-01T08:00:00Z"}, self.boss)
        self.clock("2027-05-31T09:00:00Z")
        self.wait_for(3, "reminder")

    def test_data_survives_a_restart(self):
        _, ann, _ = self.member("ann")
        trip = self.trip()
        self.join(trip, ann)
        self.stop(self.process)
        self.start()
        self.assertEqual(self.ok("GET", trip, session=ann)["my_status"], "going")
        self.assertEqual(len(self.ok("GET", "/members", session=self.boss)["members"]), 2)


if __name__ == "__main__":
    unittest.main()
