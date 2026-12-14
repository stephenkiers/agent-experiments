"""End-to-end tests: they start the real server and move its clock.

Run with:  python3 -m unittest discover tests
"""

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
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@club.example"
START = datetime(2027, 5, 10, 8, 0, tzinfo=timezone.utc)  # 09:00 in London


def iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "data"
        self.data.mkdir()
        self.clock(START - timedelta(days=20))
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data), ORGANISER_EMAIL=BOSS)
        server = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        self.addCleanup(self.stop, server)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    break
            except OSError:
                time.sleep(0.05)
        self.boss = self.login(BOSS)
        self.boss_id = self.boss["member_id"]

    def stop(self, server):
        server.terminate()
        _, log = server.communicate()
        self.assertNotIn(b"Traceback", log, log.decode())

    # helpers

    def clock(self, moment):
        temp = self.data / "now.tmp"
        temp.write_text(iso(moment))
        os.replace(temp, self.data / "now.txt")

    def call(self, method, path, body=None, who=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
        )
        if who:
            request.add_header("Authorization", f"Bearer {who['session']}")
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def ok(self, method, path, body=None, who=None):
        status, reply = self.call(method, path, body, who)
        self.assertIn(status, (200, 201), reply)
        return reply

    def mail(self, kind=None, to=None):
        files = sorted((self.data / "outbox").glob("*.json"))
        messages = [json.loads(f.read_text()) for f in files]
        return [m for m in messages if kind in (None, m["kind"]) and to in (None, m["to"])]

    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        body = self.mail("login", email)[-1]["body"]
        token = body.split("?token=")[1].split()[0]
        return self.ok("POST", "/login", {"token": token})

    def member(self, name, organiser=False):
        email = f"{name.split()[0].lower()}@x.example"
        self.ok("POST", "/members",
                {"email": email, "name": name, "phone": "07700", "organiser": organiser}, self.boss)
        return dict(self.login(email), email=email)

    def trip(self, places, start=START):
        body = {"title": "Ridge walk", "starts_at": iso(start), "places": places}
        return self.ok("POST", "/trips", body, self.boss)["id"]

    def signup(self, trip, who, guest=None):
        body = {"guest_name": guest} if guest else {}
        return self.ok("POST", f"/trips/{trip}/signup", body, who)

    def act(self, trip, action, who, body=None):
        return self.call("POST", f"/trips/{trip}/{action}", body or {}, who)

    def view(self, trip, who=None):
        return self.ok("GET", f"/trips/{trip}", who=who or self.boss)

    def going(self, trip):
        return [p["name"].split()[0] for p in self.view(trip)["going"]]

    # tests

    def test_queue_moves_up_and_pair_is_passed_over(self):
        ann, bob, cat, dan = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D"))
        trip = self.trip(2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.assertEqual(self.signup(trip, cat, "Gus Green"), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, dan), {"status": "waiting", "position": 2})
        self.assertEqual(self.act(trip, "dropout", ann)[0], 200)
        self.assertEqual(self.going(trip), ["Bob", "Dan"])
        self.assertEqual(len(self.mail("promoted", dan["email"])), 1)
        self.ok("PATCH", f"/trips/{trip}", {"places": 4}, self.boss)
        self.assertEqual(self.view(trip)["places_taken"], 4)

    def test_offer_to_pair_holds_the_place_then_lapses(self):
        ann, bob, cat, dan = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D"))
        trip = self.trip(2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.signup(trip, cat, "Gus Green")
        self.act(trip, "dropout", ann)
        self.assertEqual(len(self.mail("offer", cat["email"])), 1)
        self.assertEqual(self.signup(trip, dan)["status"], "waiting")
        self.assertEqual(self.act(trip, "accept", dan)[0], 409)
        self.clock(START - timedelta(days=19) + timedelta(minutes=1))
        self.assertEqual(self.going(trip), ["Bob", "Dan"])
        self.assertEqual(self.view(trip)["waiting"][0]["guest_name"], "Gus Green")

    def test_pair_accepts_offer_without_guest(self):
        ann, cat = self.member("Ann A"), self.member("Cat C")
        trip = self.trip(1)
        self.signup(trip, cat, "Gus")
        self.assertEqual(self.act(trip, "accept", cat), (200, {"status": "going"}))
        self.assertEqual(self.view(trip)["places_taken"], 1)
        self.assertIsNone(self.view(trip)["going"][0]["guest_name"])

    def test_last_day_first_to_accept_wins(self):
        ann, bob, cat, dan = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D"))
        trip = self.trip(1)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.signup(trip, cat)
        self.clock(START - timedelta(hours=10))
        self.act(trip, "dropout", ann)
        self.assertEqual(self.going(trip), [])
        self.assertEqual(len(self.mail("place_free")), 2)
        self.assertEqual(self.signup(trip, dan)["status"], "waiting")
        self.assertEqual(self.act(trip, "accept", cat)[0], 200)
        self.assertEqual(self.act(trip, "accept", bob)[0], 409)
        self.assertEqual(self.going(trip), ["Cat"])

    def test_timed_mail_happens_without_requests(self):
        ann = self.member("Ann A")
        trip = self.trip(2)
        self.signup(trip, ann)
        self.clock(datetime(2027, 5, 8, 8, 0, tzinfo=timezone.utc))  # 09:00 BST, two days before
        time.sleep(1.5)
        self.assertEqual(len(self.mail("reminder", ann["email"])), 1)
        self.assertEqual(self.mail("empty_place"), [])
        self.clock(START - timedelta(hours=6))
        time.sleep(1.5)
        self.assertEqual([m["to"] for m in self.mail("empty_place")], [BOSS])
        time.sleep(0.6)
        self.assertEqual(len(self.mail("empty_place")), 1)
        self.assertEqual(len(self.mail("reminder")), 1)

    def test_late_signup_is_reminded_at_once_and_only_once(self):
        ann = self.member("Ann A")
        trip = self.trip(2)
        self.clock(START - timedelta(hours=30))
        self.signup(trip, ann)
        self.act(trip, "dropout", ann)
        self.signup(trip, ann)
        self.assertEqual(len(self.mail("reminder", ann["email"])), 1)

    def test_privacy_and_permissions(self):
        ann, bob = self.member("Ann Able"), self.member("Bob Brown")
        trip = self.trip(5)
        self.signup(trip, ann, "Gus Green")
        self.assertNotIn("going", self.view(trip, bob))
        self.signup(trip, bob)
        seen = self.view(trip, bob)
        self.assertEqual(seen["going"], [{"name": "Ann A.", "guest_name": "Gus G."}])
        self.assertNotIn("07700", json.dumps(seen))
        self.assertEqual(self.act(trip, "dropout", bob, {"member_id": ann["member_id"]})[0], 403)
        self.assertEqual(self.call("GET", "/members", who=bob)[0], 403)
        self.assertEqual(self.call("GET", "/trips")[0], 401)

    def test_removed_member_and_return(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(1)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.ok("DELETE", f"/members/{ann['member_id']}", who=self.boss)
        self.assertEqual(self.going(trip), ["Bob"])
        self.assertEqual(self.call("GET", "/trips", who=ann)[0], 401)
        again = self.ok("POST", "/members", {"email": ann["email"], "name": "Ann A"}, self.boss)
        self.assertEqual(again["id"], ann["member_id"])
        self.assertEqual(self.call("DELETE", f"/members/{self.boss_id}", who=self.boss)[0], 409)

    def test_cancel_and_refusals(self):
        ann = self.member("Ann A")
        trip = self.trip(1)
        self.signup(trip, ann)
        self.ok("POST", f"/trips/{trip}/cancel", who=self.boss)
        self.assertEqual(len(self.mail("cancelled", ann["email"])), 1)
        self.assertTrue(self.ok("GET", "/trips", who=ann)["trips"][0]["cancelled"])
        self.assertEqual(self.act(trip, "signup", ann)[0], 409)
        bad = {"title": "x", "starts_at": "soon", "places": 1}
        self.assertEqual(self.call("POST", "/trips", bad, self.boss)[0], 400)


if __name__ == "__main__":
    unittest.main()
