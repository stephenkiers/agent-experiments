"""End-to-end tests: start server.py and talk to it over HTTP.

Run from the repository root:  python3 -m unittest discover tests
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
TRIP_START = "2027-05-08T08:00:00Z"   # Saturday; 09:00 in London


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "data"
        self.data.mkdir()
        self.clock("2027-05-01T08:00:00Z")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data), ORGANISER_EMAIL=BOSS)
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(server.wait)
        self.addCleanup(server.kill)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                break
            except OSError:
                time.sleep(0.05)
        self.boss = self.log_in(BOSS)

    # Helpers

    def clock(self, value):
        (self.data / "now.txt").write_text(value)

    def call(self, method, path, body=None, who=None, expect=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if who:
            request.add_header("Authorization", f"Bearer {who['session']}")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                status, reply = response.status, json.load(response)
        except urllib.error.HTTPError as error:
            status, reply = error.code, json.load(error)
        if expect:
            self.assertEqual(status, expect, reply)
        elif status >= 400:
            self.fail(f"{method} {path}: {status} {reply}")
        return reply

    def mail(self, to=None, kind=None):
        messages = [json.loads(p.read_text())
                    for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in messages
                if (to is None or m["to"] == to) and (kind is None or m["kind"] == kind)]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = re.search(r"token=(\S+)", self.mail(email, "login")[-1]["body"])[1]
        return self.call("POST", "/login", {"token": token})

    def member(self, name, organiser=False):
        email = f"{name.split()[0].lower()}@example.org"
        self.call("POST", "/members", {"email": email, "name": name, "phone": "0700",
                                       "organiser": organiser}, self.boss, expect=201)
        return dict(self.log_in(email), email=email)

    def trip(self, places, starts_at=TRIP_START):
        return self.call("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                            "places": places}, self.boss)["id"]

    def act(self, trip, action, who, body=None, expect=None):
        return self.call("POST", f"/trips/{trip}/{action}", body or {}, who, expect)

    def show(self, trip, who=None):
        return self.call("GET", f"/trips/{trip}", who=who or self.boss)

    def wait_for_mail(self, to, kind, count=1):
        deadline = time.monotonic() + 2
        while len(self.mail(to, kind)) < count and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.mail(to, kind)), count)

    # Tests

    def test_waiting_list_moves_up_automatically(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(1)
        self.assertEqual(self.act(trip, "signup", ann), {"status": "going"})
        self.assertEqual(self.act(trip, "signup", bob), {"status": "waiting", "position": 1})
        self.act(trip, "dropout", ann)
        self.assertEqual(self.show(trip, bob)["you"]["status"], "going")
        self.assertEqual(len(self.mail(bob["email"], "place")), 1)

    def test_last_day_places_are_accepted_not_given(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole"))
        trip = self.trip(1)
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.clock("2027-05-07T12:00:00Z")
        self.act(trip, "dropout", ann)
        self.assertEqual(self.show(trip, bob)["you"]["status"], "waiting")
        self.assertEqual(len(self.mail(bob["email"], "offer")), 1)
        # A newcomer joins the list rather than walking past Bob.
        self.assertEqual(self.act(trip, "signup", cat)["status"], "waiting")
        self.assertEqual(self.act(trip, "accept", bob), {"status": "going"})
        self.act(trip, "accept", cat, expect=409)

    def test_guests_share_one_booking(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole"))
        trip = self.trip(2)
        self.act(trip, "signup", ann)
        pair = {"guest_name": "Gus Green"}
        self.assertEqual(self.act(trip, "signup", bob, pair)["status"], "waiting")
        # One free place passes over the pair.
        self.assertEqual(self.act(trip, "signup", cat)["status"], "going")
        self.act(trip, "signup", ann, pair, expect=409)
        self.act(trip, "dropout", ann)
        self.assertEqual(self.show(trip, bob)["you"]["status"], "waiting")
        self.act(trip, "dropout", cat)
        self.assertEqual(self.show(trip, bob)["you"]["status"], "going")
        self.assertEqual(self.show(trip)["places_taken"], 2)

    def test_members_see_short_names_and_no_phones(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole"))
        trip = self.trip(3)
        self.act(trip, "signup", ann, {"guest_name": "Gus Green"})
        self.act(trip, "signup", bob)
        self.assertEqual(self.show(trip, bob)["going"],
                         [{"name": "Ann A."}, {"name": "Gus G.", "guest": True}])
        self.assertNotIn("going", self.show(trip, cat))
        self.assertEqual(self.show(trip)["going"][0]["phone"], "0700")

    def test_fewer_places_removes_nobody(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole"))
        trip = self.trip(2)
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.show(trip)["places_taken"], 2)
        self.assertEqual(self.act(trip, "signup", cat)["status"], "waiting")
        self.act(trip, "dropout", ann)
        self.assertEqual(self.show(trip, cat)["you"]["status"], "waiting")

    def test_reminders(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(1)
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.clock("2027-05-06T07:59:00Z")        # 08:59 in London
        time.sleep(1)
        self.assertEqual(self.mail(kind="reminder"), [])
        self.clock("2027-05-06T08:00:00Z")
        self.wait_for_mail(ann["email"], "reminder")
        self.assertIn("at 09:00", self.mail(ann["email"], "reminder")[0]["body"])
        self.assertEqual(self.mail(bob["email"], "reminder"), [])
        self.act(trip, "dropout", ann)             # Bob moves up, reminded at once
        self.assertEqual(len(self.mail(bob["email"], "reminder")), 1)
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-20T08:00:00Z"}, self.boss)
        self.clock("2027-05-18T08:00:00Z")
        self.wait_for_mail(bob["email"], "reminder", 2)

    def test_empty_place_alert_goes_once_to_contacts(self):
        dee = self.member("Dee Dale", organiser=True)
        trip = self.trip(1)
        self.call("PATCH", f"/trips/{trip}", {"contacts": [dee["member_id"]]}, self.boss)
        self.clock("2027-05-08T02:00:00Z")
        self.wait_for_mail(dee["email"], "empty_place")
        time.sleep(1)
        self.assertEqual(len(self.mail(kind="empty_place")), 1)

    def test_cancelled_trip_stays_listed(self):
        ann = self.member("Ann Ash")
        trip = self.trip(1)
        self.act(trip, "signup", ann)
        self.call("POST", f"/trips/{trip}/cancel", who=self.boss)
        self.assertTrue(self.call("GET", "/trips", who=ann)["trips"][0]["cancelled"])
        self.assertEqual(len(self.mail(ann["email"], "cancelled")), 1)
        self.act(trip, "signup", ann, expect=409)

    def test_removed_member_is_logged_out_and_can_return(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(1)
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.call("DELETE", f"/members/{ann['member_id']}", who=self.boss)
        self.call("GET", "/trips", who=ann, expect=401)
        self.assertEqual([p["name"] for p in self.show(trip)["going"]], ["Bob Birch"])
        again = self.member("Ann Ash")
        self.assertEqual(again["member_id"], ann["member_id"])

    def test_refusals(self):
        ann = self.member("Ann Ash")
        trip = self.trip(1)
        self.call("GET", "/trips", expect=401)
        self.call("POST", "/trips", {}, ann, expect=403)
        self.call("POST", "/trips", {"title": "x"}, self.boss, expect=400)
        self.act(trip, "signup", ann, {"member_id": self.boss["member_id"]}, expect=403)
        self.call("DELETE", f"/members/{self.boss['member_id']}", who=self.boss, expect=409)
        self.clock(TRIP_START)
        self.act(trip, "signup", ann, expect=409)
        self.assertEqual(self.call("GET", "/trips", who=ann)["trips"], [])
        self.assertEqual(len(self.call("GET", "/trips?past=true", who=ann)["trips"]), 1)


if __name__ == "__main__":
    unittest.main()
