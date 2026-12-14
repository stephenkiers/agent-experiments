"""End-to-end tests: a real server, a temporary DATA_DIR and a clock we control.

    python3 -m unittest discover tests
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
START = "2027-05-10T08:00:00Z"   # Monday, 09:00 in London
EARLY = "2027-05-01T08:00:00Z"
REMINDER = "2027-05-08T08:00:00Z"  # two days before, 09:00 London
LATE = "2027-05-09T12:00:00Z"
ALERT = "2027-05-10T02:00:00Z"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "data"
        self.data.mkdir()
        self.clock(EARLY)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data), ORGANISER_EMAIL=BOSS)
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
        self.addCleanup(server.wait)
        self.addCleanup(server.kill)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                break
            except OSError:
                time.sleep(0.05)
        self.boss = self.log_in(BOSS)

    # helpers

    def clock(self, when):
        partial = self.data / "now.partial"
        partial.write_text(when)
        partial.replace(self.data / "now.txt")

    def call(self, method, path, body=None, who=None, expect=None):
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method)
        if who:
            request.add_header("Authorization", f"Bearer {who['session']}")
        data = None if body is None else json.dumps(body).encode()
        try:
            with urllib.request.urlopen(request, data, timeout=5) as reply:
                status, result = reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            status, result = error.code, json.load(error)
        if expect is None:
            self.assertLess(status, 300, result)
        else:
            self.assertEqual(status, expect, result)
        return result

    def mail(self, kind=None, to=None):
        files = sorted((self.data / "outbox").glob("*.json"))
        messages = [json.loads(f.read_text()) for f in files]
        return [m for m in messages
                if kind in (None, m["kind"]) and to in (None, m["to"])]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        link = self.mail("login", email)[-1]["body"]
        return self.call("POST", "/login", {"token": re.search(r"token=(\S+)", link)[1]})

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        self.call("POST", "/members", {"email": email, "name": name, "phone": "0700"}, self.boss)
        return dict(self.log_in(email), email=email)

    def trip(self, places):
        body = {"title": "Ridge walk", "starts_at": START, "places": places}
        return f"/trips/{self.call('POST', '/trips', body, self.boss)['id']}"

    def signup(self, trip, who, expect=None, **body):
        return self.call("POST", trip + "/signup", body, who, expect)

    def settle(self):
        time.sleep(1.2)

    # tests

    def test_queue_guests_and_automatic_move_up(self):
        a, b, c, d = map(self.member, ["Ann Ash", "Bob Birch", "Cat Cole", "Dan Dunn"])
        trip = self.trip(2)
        self.assertEqual(self.signup(trip, a), {"status": "going"})
        self.signup(trip, b)
        self.assertEqual(self.signup(trip, c, guest_name="Gil Gorse"),
                         {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, d)["position"], 2)
        self.signup(trip, a, 409)
        self.signup(trip, a, 409, guest_name="Pat")
        self.call("POST", trip + "/dropout", {}, a)
        # One place: the pair is passed over but stays first.
        self.assertEqual(len(self.mail("promoted", d["email"])), 1)
        seen = self.call("GET", trip, who=self.boss)
        self.assertEqual([w["name"] for w in seen["waiting"]], ["Cat Cole"])
        self.assertEqual(seen["places_taken"], 2)
        self.call("PATCH", trip, {"places": 4}, self.boss)
        self.assertEqual(len(self.mail("promoted", c["email"])), 1)
        view = self.call("GET", trip, who=b)
        self.assertIn({"name": "Cat C.", "guest_name": "Gil G."}, view["going"])
        self.assertNotIn("0700", json.dumps(view))
        self.assertNotIn("going", self.call("GET", trip, who=a))
        # Over-full trips keep everyone.
        self.call("PATCH", trip, {"places": 1}, self.boss)
        self.assertEqual(self.call("GET", trip, who=a)["places_taken"], 4)

    def test_late_window_first_to_accept(self):
        a, b, c, d = map(self.member, ["Ann Ash", "Bob Birch", "Cat Cole", "Dan Dunn"])
        trip = self.trip(1)
        for who in (a, b, c):
            self.signup(trip, who)
        self.clock(LATE)
        self.call("POST", trip + "/dropout", {}, a)
        self.assertEqual(len(self.mail("offer")), 2)
        self.assertEqual(self.mail("promoted"), [])
        self.assertEqual(self.signup(trip, d), {"status": "waiting", "position": 3})
        self.assertEqual(len(self.mail("offer", d["email"])), 1)
        self.assertEqual(self.call("POST", trip + "/accept", {}, c), {"status": "going"})
        self.call("POST", trip + "/accept", {}, b, expect=409)

    def test_late_window_emails_everyone_waiting(self):
        a, b, c = map(self.member, ["Ann Ash", "Bob Birch", "Cat Cole"])
        trip = self.trip(1)
        self.signup(trip, a)
        self.signup(trip, b, guest_name="Gil Gorse")
        self.signup(trip, c)
        self.clock(LATE)
        self.call("POST", trip + "/dropout", {}, a)
        self.assertEqual({m["to"] for m in self.mail("offer")}, {b["email"], c["email"]})
        self.call("POST", trip + "/accept", {}, b, expect=409)
        self.call("POST", trip + "/accept", {}, c)

    def test_reminders(self):
        a, b, c = map(self.member, ["Ann Ash", "Bob Birch", "Cat Cole"])
        trip = self.trip(2)
        self.signup(trip, a)
        self.clock("2027-05-08T07:59:00Z")
        self.settle()
        self.assertEqual(self.mail("reminder"), [])
        self.clock(REMINDER)
        self.settle()
        self.assertEqual([m["to"] for m in self.mail("reminder")], [a["email"]])
        self.assertIn("at 09:00", self.mail("reminder")[0]["body"])
        self.signup(trip, b)
        self.signup(trip, c)
        self.settle()
        self.call("POST", trip + "/dropout", {}, b)
        self.settle()
        self.signup(trip, b)
        self.settle()
        for who in (a, b, c):
            self.assertEqual(len(self.mail("reminder", who["email"])), 1)
        self.call("PATCH", trip, {"starts_at": "2027-05-20T08:00:00Z"}, self.boss)
        self.clock("2027-05-18T08:00:00Z")
        self.settle()
        self.assertEqual(len(self.mail("reminder", a["email"])), 2)

    def test_empty_place_alert_once_to_contacts(self):
        a = self.member("Ann Ash")
        trip = self.trip(2)
        self.signup(trip, a)
        self.clock(ALERT)
        self.settle()
        self.call("POST", trip + "/dropout", {}, a)
        self.settle()
        self.assertEqual([m["to"] for m in self.mail("empty_place")], [BOSS])

    def test_removal_cancellation_and_permissions(self):
        a, b = map(self.member, ["Ann Ash", "Bob Birch"])
        trip = self.trip(1)
        self.signup(trip, a, 403, member_id=b["member_id"])
        self.signup(trip, self.boss, member_id=a["member_id"])
        self.signup(trip, b)
        self.call("DELETE", f"/members/{a['member_id']}", who=self.boss)
        self.call("GET", "/trips", who=a, expect=401)
        self.assertEqual(len(self.mail("promoted", b["email"])), 1)
        self.call("POST", trip + "/cancel", {}, b, expect=403)
        self.call("POST", trip + "/cancel", {}, self.boss)
        self.assertEqual(len(self.mail("cancelled", b["email"])), 1)
        self.signup(trip, b, 409)
        self.assertTrue(self.call("GET", "/trips", who=b)["trips"][0]["cancelled"])
        self.clock("2027-05-11T00:00:00Z")
        self.assertEqual(self.call("GET", "/trips", who=b)["trips"], [])
        self.assertEqual(len(self.call("GET", "/trips?include_past=true", who=b)["trips"]), 1)
        # A removed member can be added again and keeps the same record.
        again = self.member("Ann Ash")
        self.assertEqual(again["member_id"], a["member_id"])

    def test_bad_requests(self):
        self.call("GET", "/trips", expect=401)
        self.call("GET", "/nowhere", expect=404)
        self.call("POST", "/trips", {"title": "x", "starts_at": "soon", "places": 1},
                  self.boss, expect=400)
        self.call("POST", "/trips", [1], self.boss, expect=400)
        self.call("POST", "/login", {"token": "nope"}, expect=401)
        self.call("POST", "/login/request", {"email": "stranger@example.org"})
        self.assertEqual(self.mail(to="stranger@example.org"), [])


if __name__ == "__main__":
    unittest.main()
