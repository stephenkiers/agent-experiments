"""End-to-end tests: start the real server and talk to it as a client would.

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
BOSS = "boss@club.example"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        self.data.mkdir()
        self.clock("2027-04-01T12:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data),
               "ORGANISER_EMAIL": BOSS}
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                  stdout=subprocess.DEVNULL)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                break
            except OSError:
                time.sleep(0.05)
        self.boss = self.log_in(BOSS)

    # ---- helpers

    def clock(self, moment):
        temporary = self.data / "now.tmp"
        temporary.write_text(moment)
        temporary.replace(self.data / "now.txt")

    def call(self, method, path, body=None, session=None, expect=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {session}"} if session else {})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                status, reply = response.status, json.load(response)
        except urllib.error.HTTPError as error:
            status, reply = error.code, json.load(error)
        if expect:
            self.assertEqual(status, expect, reply)
        else:
            self.assertLess(status, 300, reply)
        return reply

    def mail(self, kind=None, to=None):
        messages = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in messages
                if (not kind or m["kind"] == kind) and (not to or m["to"] == to)]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = re.search(r"token=(\S+)", self.mail("login", email)[-1]["body"]).group(1)
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, name):
        email = name.split()[0].lower() + "@club.example"
        member_id = self.call("POST", "/members", {"email": email, "name": name, "phone": "07700"},
                              self.boss, expect=201)["id"]
        return {"id": member_id, "email": email, "session": self.log_in(email)}

    def trip(self, places, starts_at="2027-05-01T08:00:00Z"):
        return self.call("POST", "/trips", {"title": "Hill walk", "starts_at": starts_at,
                                            "places": places}, self.boss, expect=201)["id"]

    def act(self, member, trip, action="signup", expect=None, **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, member["session"], expect)

    def see(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", session=session or self.boss)

    def names(self, trip, status):
        return [p["name"] for p in self.see(trip)[status]]

    def wait_for_mail(self, kind, count=1):
        deadline = time.time() + 2
        while len(self.mail(kind)) < count and time.time() < deadline:
            time.sleep(0.05)
        return self.mail(kind)

    # ---- tests

    def test_waiting_list_moves_up_automatically(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(1)
        self.assertEqual(self.act(ann, trip), {"status": "going"})
        self.assertEqual(self.act(bob, trip), {"status": "waiting", "position": 1})
        self.act(ann, trip, "dropout")
        self.assertEqual(self.names(trip, "going"), ["Bob Birch"])
        self.assertEqual(len(self.mail("promoted", bob["email"])), 1)

    def test_pair_is_skipped_but_keeps_its_turn(self):
        ann, bob, cat = map(self.member, ["Ann Ash", "Bob Birch", "Cat Cole"])
        trip = self.trip(1)
        self.act(ann, trip)
        self.act(bob, trip, guest_name="Gus Gray")
        self.act(cat, trip)
        self.act(ann, trip, "dropout")
        self.assertEqual(self.names(trip, "going"), ["Cat Cole"])
        self.assertEqual(self.names(trip, "waiting"), ["Bob Birch"])

    def test_guest_refused_on_full_trip_and_booking_unchanged(self):
        ann = self.member("Ann Ash")
        trip = self.trip(1)
        self.act(ann, trip)
        self.act(ann, trip, expect=409, guest_name="Gus Gray")
        self.assertEqual(self.see(trip)["places_taken"], 1)

    def test_late_places_are_offered_and_first_to_accept_wins(self):
        ann, bob, cat, dee = map(self.member, ["Ann Ash", "Bob Birch", "Cat Cole", "Dee Dunn"])
        trip = self.trip(1)
        for person in (ann, bob, cat):
            self.act(person, trip)
        self.clock("2027-04-30T10:00:00Z")
        self.act(ann, trip, "dropout")
        self.assertEqual(self.see(trip)["places_taken"], 0)
        self.assertEqual(sorted(m["to"] for m in self.mail("offer")),
                         [bob["email"], cat["email"]])
        self.assertEqual(self.act(dee, trip)["status"], "waiting")  # no queue jumping
        self.assertEqual(self.act(cat, trip, "accept"), {"status": "going"})
        self.act(bob, trip, "accept", expect=409)

    def test_privacy(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(1)
        self.act(ann, trip)
        self.act(bob, trip)
        self.assertEqual(self.see(trip, ann["session"])["going"], [{"name": "Ann A."}])
        outsider = self.see(trip, bob["session"])
        self.assertNotIn("going", outsider)
        self.assertNotIn("waiting", outsider)
        self.assertNotIn("07700", json.dumps(self.see(trip, ann["session"])))

    def test_reminder_at_nine_club_time_and_once_only(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(2)
        self.act(ann, trip)
        self.clock("2027-04-29T07:59:00Z")  # 08:59 in London (summer time)
        time.sleep(1)
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-04-29T08:00:00Z")
        self.assertEqual(len(self.wait_for_mail("reminder")), 1)
        self.act(bob, trip)  # a late booking is reminded at once
        self.act(bob, trip, "dropout")
        self.act(bob, trip)
        self.assertEqual(len(self.mail("reminder", bob["email"])), 1)

    def test_empty_place_alert_goes_to_contacts_once(self):
        self.trip(2)
        self.clock("2027-05-01T02:00:00Z")
        self.assertEqual([m["to"] for m in self.wait_for_mail("empty_places")], [BOSS])
        time.sleep(1)
        self.assertEqual(len(self.mail("empty_places")), 1)

    def test_fewer_places_leaves_trip_over_full(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(2)
        self.act(ann, trip)
        self.act(bob, trip)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.see(trip)["places_taken"], 2)

    def test_removed_member_is_logged_out_and_replaced(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(1)
        self.act(ann, trip)
        self.act(bob, trip)
        self.call("DELETE", f"/members/{ann['id']}", session=self.boss)
        self.call("GET", "/trips", session=ann["session"], expect=401)
        self.assertEqual(self.names(trip, "going"), ["Bob Birch"])

    def test_cancelled_trip_stays_listed_and_past_trip_does_not(self):
        ann = self.member("Ann Ash")
        trip = self.trip(5)
        self.act(ann, trip)
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss)
        self.assertEqual(len(self.mail("cancelled", ann["email"])), 1)
        self.assertTrue(self.call("GET", "/trips", session=ann["session"])["trips"][0]["cancelled"])
        self.clock("2027-05-02T00:00:00Z")
        self.assertEqual(self.call("GET", "/trips", session=ann["session"])["trips"], [])
        self.assertEqual(len(self.call("GET", "/trips?past=true",
                                       session=ann["session"])["trips"]), 1)

    def test_refusals(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(1)
        self.call("GET", "/trips", expect=401)
        self.call("POST", "/trips", {}, ann["session"], expect=403)
        self.act(ann, trip, expect=403, member_id=bob["id"])
        self.call("POST", "/trips", {"title": "x", "starts_at": "soon", "places": 1},
                  self.boss, expect=400)
        self.clock("2027-05-01T08:00:00Z")
        self.act(ann, trip, expect=409)


if __name__ == "__main__":
    unittest.main()
