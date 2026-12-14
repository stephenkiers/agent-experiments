"""End-to-end tests: start the server and talk to it over HTTP.

Run with: python3 -m unittest discover tests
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
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@club.test"
START = "2027-06-12T09:00:00Z"          # 10:00 in London; reminder 10 June 08:00Z
EARLY = "2027-06-01T12:00:00Z"
LATE = "2027-06-11T12:00:00Z"


class Service(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.data.mkdir()
        self.clock(EARLY)
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.log_in(BOSS)
        self.seen = len(self.mail())

    def start(self):
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data),
               "ORGANISER_EMAIL": BOSS}
        self.server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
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

    def clock(self, value):
        partial = self.data / "now.partial"
        partial.write_text(value)
        partial.replace(self.data / "now.txt")

    def call(self, method, path, body=None, who=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if who:
            request.add_header("Authorization", f"Bearer {who['session']}")
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def ok(self, *args, **kwargs):
        status, reply = self.call(*args, **kwargs)
        self.assertLess(status, 300, reply)
        return reply

    def mail(self):
        return [json.loads(p.read_text())
                for p in sorted((self.data / "outbox").glob("*.json"))]

    def new_mail(self):
        """(recipient, kind) of everything sent since the last look."""
        mail = self.mail()
        fresh, self.seen = mail[self.seen:], len(mail)
        return [(m["to"], m["kind"]) for m in fresh]

    def log_in(self, email):
        self.ok("POST", "/login/request", {"email": email})
        body = [m for m in self.mail() if m["to"] == email and m["kind"] == "login"][-1]["body"]
        token = body.split("token=")[1].split()[0]
        return self.ok("POST", "/login", {"token": token})

    def member(self, name):
        email = f"{name.split()[0].lower()}@club.test"
        self.ok("POST", "/members", {"email": email, "name": name, "phone": "07700 1"},
                who=self.boss)
        return {**self.log_in(email), "email": email}

    def trip(self, places=1, **extra):
        body = {"title": "Ridge walk", "starts_at": START, "places": places, **extra}
        return self.ok("POST", "/trips", body, who=self.boss)["id"]

    def signup(self, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, who)[1]

    def dropout(self, trip, who, **body):
        return self.ok("POST", f"/trips/{trip}/dropout", body, who)

    def view(self, trip, who):
        return self.ok("GET", f"/trips/{trip}", who=who)

    def people(self, *names):
        members = [self.member(n) for n in names]
        self.new_mail()
        return members

    def test_access(self):
        self.ok("POST", "/login/request", {"email": "stranger@club.test"})
        self.assertEqual([], self.new_mail())
        ann, = self.people("Ann Archer")
        self.assertEqual(401, self.call("GET", "/trips")[0])
        self.assertEqual(403, self.call("POST", "/trips", {}, ann)[0])
        self.assertEqual(403, self.call("POST", f"/trips/{self.trip()}/signup",
                                        {"member_id": self.boss["member_id"]}, ann)[0])
        self.assertEqual(409, self.call("DELETE", f"/members/{self.boss['member_id']}",
                                        who=self.boss)[0])
        self.assertEqual(400, self.call("POST", "/trips", {"title": "x"}, self.boss)[0])

    def test_waiting_list_promotes_and_hides_details(self):
        ann, bob, cat = self.people("Ann Archer", "Bob Brown", "Cat Cole")
        trip = self.trip(places=2)
        self.assertEqual({"status": "going"}, self.signup(trip, ann))
        self.assertEqual({"status": "going"}, self.signup(trip, bob))
        self.assertEqual({"status": "waiting", "position": 1}, self.signup(trip, cat))
        self.assertEqual([{"name": "Bob B."}], self.view(trip, ann)["going"])
        self.assertNotIn("going", self.view(trip, cat))
        self.assertEqual("07700 1", self.view(trip, self.boss)["waiting"][0]["phone"])
        self.new_mail()
        self.dropout(trip, ann)
        self.assertIn((cat["email"], "place"), self.new_mail())
        self.assertEqual({"status": "going"}, self.view(trip, cat)["me"])
        self.assertEqual([BOSS], self.mail()[-1]["reply_to"])

    def test_pair_is_passed_over_but_stays_first(self):
        ann, bob, cat, dan = self.people("Ann", "Bob", "Cat", "Dan")
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.signup(trip, cat, guest_name="Gil")
        self.signup(trip, dan)
        self.dropout(trip, ann)
        self.assertEqual("going", self.view(trip, dan)["me"]["status"])
        self.assertEqual(1, self.view(trip, cat)["me"]["position"])
        self.assertEqual("Gil", self.view(trip, self.boss)["waiting"][0]["guest_name"])

    def test_guest_refused_when_full_and_places_reduced(self):
        ann, bob = self.people("Ann", "Bob")
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.assertIn("error", self.signup(trip, ann, guest_name="Gil"))
        self.ok("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(2, self.view(trip, ann)["places_taken"])
        self.assertEqual("going", self.view(trip, bob)["me"]["status"])

    def test_late_window_offers_to_everyone_waiting(self):
        ann, bob, cat, dan = self.people("Ann", "Bob", "Cat", "Dan")
        trip = self.trip()
        for who in (ann, bob, cat):
            self.signup(trip, who)
        self.clock(LATE)
        time.sleep(1)
        self.new_mail()
        self.dropout(trip, ann)
        sent = self.new_mail()
        for expected in ((bob["email"], "offer"), (cat["email"], "offer"),
                         (BOSS, "late-dropout")):
            self.assertIn(expected, sent)
        self.assertEqual("offered", self.view(trip, cat)["me"]["status"])
        # A newcomer joins the list rather than taking the place on offer.
        self.assertEqual("waiting", self.signup(trip, dan)["status"])
        self.assertEqual(409, self.call("POST", f"/trips/{trip}/accept", {}, dan)[0])
        self.assertEqual({"status": "going"},
                         self.ok("POST", f"/trips/{trip}/accept", {}, cat))
        self.assertEqual(409, self.call("POST", f"/trips/{trip}/accept", {}, bob)[0])
        self.assertEqual(1, self.view(trip, bob)["me"]["position"])

    def test_offer_reaches_newcomer_once_nobody_else_holds_one(self):
        ann, bob, cat = self.people("Ann", "Bob", "Cat")
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.clock(LATE)
        self.dropout(trip, ann)
        self.signup(trip, cat)
        self.dropout(trip, bob)
        self.assertEqual("offered", self.view(trip, cat)["me"]["status"])

    def test_reminders_go_once_even_across_restarts(self):
        ann, bob = self.people("Ann", "Bob")
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.new_mail()
        self.clock("2027-06-10T07:59:00Z")
        time.sleep(1)
        self.assertEqual([], self.new_mail())
        self.stop()
        self.clock("2027-06-10T08:00:00Z")
        self.start()
        time.sleep(1.5)
        self.assertEqual([(ann["email"], "reminder")], self.new_mail())
        self.dropout(trip, ann)
        self.assertIn((bob["email"], "reminder"), self.new_mail())
        self.stop()
        self.start()
        time.sleep(1)
        self.assertEqual([], self.new_mail())

    def test_cancel_and_list(self):
        ann, = self.people("Ann")
        trip = self.trip()
        sooner = self.trip(starts_at="2027-06-05T09:00:00Z")
        self.signup(trip, ann)
        self.new_mail()
        self.ok("POST", f"/trips/{trip}/cancel", {}, self.boss)
        self.assertEqual([(ann["email"], "cancelled")], self.new_mail())
        listed = self.ok("GET", "/trips", who=ann)["trips"]
        self.assertEqual([sooner, trip], [t["id"] for t in listed])
        self.assertTrue(listed[1]["cancelled"])
        self.clock("2027-06-06T00:00:00Z")
        self.assertEqual(1, len(self.ok("GET", "/trips", who=ann)["trips"]))
        self.assertEqual(2, len(self.ok("GET", "/trips?past=true", who=ann)["trips"]))

    def test_removed_member_frees_place_and_can_rejoin(self):
        ann, bob = self.people("Ann", "Bob")
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.new_mail()
        self.ok("DELETE", f"/members/{ann['member_id']}", who=self.boss)
        self.assertEqual([(bob["email"], "place")], self.new_mail())
        self.assertEqual(401, self.call("GET", "/trips", who=ann)[0])
        again = self.ok("POST", "/members", {"email": ann["email"], "name": "Ann"},
                        who=self.boss)
        self.assertEqual(ann["member_id"], again["id"])


if __name__ == "__main__":
    unittest.main()
