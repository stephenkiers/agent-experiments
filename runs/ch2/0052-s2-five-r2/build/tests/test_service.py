"""End-to-end tests: start the real server and talk to it.

    python3 -m unittest -v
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
BOSS = "boss@example.org"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "data"
        self.data.mkdir()
        self.clock("2027-04-01T12:00:00Z")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        env = dict(os.environ, PORT=str(port), DATA_DIR=str(self.data), ORGANISER_EMAIL=BOSS)
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                  stderr=subprocess.DEVNULL)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                break
            except OSError:
                time.sleep(0.05)
        self.boss = self.log_in(BOSS)

    # --- helpers ---

    def clock(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, body=None, who=None, expect=None):
        headers = {"Authorization": f"Bearer {who['session']}"} if who else {}
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.url + path, data, headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                status, reply = response.status, json.load(response)
        except urllib.error.HTTPError as error:
            status, reply = error.code, json.load(error)
        if expect is None:
            self.assertLess(status, 300, reply)
        else:
            self.assertEqual(status, expect, reply)
        return reply

    def mail(self, to=None, kind=None):
        messages = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in messages
                if (to is None or m["to"] == to) and (kind is None or m["kind"] == kind)]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mail(email, "login")[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})

    def member(self, name):
        email = f"{name.lower()}@example.org"
        self.call("POST", "/members", {"email": email, "name": f"{name} Smith", "phone": "07",
                                       "organiser": False}, self.boss)
        return dict(self.log_in(email), email=email)

    def trip(self, places=1, starts_at="2027-05-01T08:00:00Z"):
        return self.call("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                            "places": places}, self.boss)["id"]

    def post(self, trip, action, who, body=None, expect=None):
        return self.call("POST", f"/trips/{trip}/{action}", body or {}, who, expect)

    def show(self, trip, who):
        return self.call("GET", f"/trips/{trip}", who=who)

    # --- tests ---

    def test_waiting_member_moves_up_and_is_told(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        trip = self.trip()
        self.assertEqual(self.post(trip, "signup", ann), {"status": "going"})
        self.assertEqual(self.post(trip, "signup", bob), {"status": "waiting", "position": 1})
        self.post(trip, "dropout", ann)
        self.assertEqual(self.show(trip, bob)["your_status"], "going")
        self.assertEqual(len(self.mail(bob["email"], "promoted")), 1)

    def test_late_place_is_offered_to_those_already_waiting(self):
        ann, bob, cat, dan = map(self.member, ("Ann", "Bob", "Cat", "Dan"))
        trip = self.trip()
        for who in (ann, bob, cat):
            self.post(trip, "signup", who)
        self.clock("2027-04-30T12:00:00Z")
        self.post(trip, "dropout", ann)
        self.assertEqual(self.show(trip, self.boss)["places_taken"], 0)
        self.assertEqual(len(self.mail(kind="offer")), 2)
        self.assertEqual(self.post(trip, "signup", dan)["status"], "waiting")
        self.post(trip, "accept", dan, expect=409)
        self.assertEqual(self.post(trip, "accept", cat), {"status": "going"})
        self.post(trip, "accept", bob, expect=409)

    def test_late_place_passes_on_when_nobody_offered_it_is_left(self):
        ann, bob, cat = map(self.member, ("Ann", "Bob", "Cat"))
        trip = self.trip()
        self.post(trip, "signup", ann)
        self.post(trip, "signup", bob)
        self.clock("2027-04-30T12:00:00Z")
        self.post(trip, "dropout", ann)
        self.post(trip, "signup", cat)
        self.post(trip, "dropout", bob)
        self.assertEqual(self.post(trip, "accept", cat), {"status": "going"})

    def test_guest_takes_a_place_and_a_single_may_overtake_a_pair(self):
        ann, bob, cat = map(self.member, ("Ann", "Bob", "Cat"))
        trip = self.trip(places=2)
        self.post(trip, "signup", ann, {"guest_name": "Gus"})
        self.assertEqual(self.show(trip, ann)["places_taken"], 2)
        self.post(trip, "signup", bob, {"guest_name": "Gil"})
        self.post(trip, "signup", cat)
        self.post(trip, "signup", ann, {"guest_name": None})
        self.assertEqual(self.show(trip, cat)["your_status"], "going")
        self.assertEqual(self.show(trip, bob)["your_position"], 1)
        self.post(trip, "signup", ann, {"guest_name": "Gus"}, expect=409)

    def test_who_sees_what(self):
        ann, bob, cat = map(self.member, ("Ann", "Bob", "Cat"))
        trip = self.trip(places=3)
        self.post(trip, "signup", ann)
        self.post(trip, "signup", bob, {"guest_name": "Gil Jones"})
        self.assertEqual(self.show(trip, ann)["going"],
                         [{"name": "Bob S."}, {"name": "guest of Bob S."}])
        self.assertNotIn("going", self.show(trip, cat))
        self.assertEqual(self.show(trip, self.boss)["going"][0]["phone"], "07")
        self.post(trip, "signup", cat, {"member_id": ann["member_id"]}, expect=403)

    def test_reminder_at_nine_club_time_without_a_request_and_once_for_latecomers(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        trip = self.trip(places=2)
        self.post(trip, "signup", ann)
        self.clock("2027-04-29T07:59:00Z")  # 08:59 in London
        time.sleep(1)
        self.assertEqual(self.mail(kind="reminder"), [])
        self.clock("2027-04-29T08:00:00Z")
        time.sleep(1.5)
        self.assertEqual(len(self.mail(ann["email"], "reminder")), 1)
        self.post(trip, "signup", bob)
        self.assertEqual(len(self.mail(bob["email"], "reminder")), 1)
        self.assertEqual(len(self.mail(kind="reminder")), 2)

    def test_empty_place_alert_once(self):
        self.trip()
        self.clock("2027-05-01T02:00:00Z")
        time.sleep(1.5)
        self.assertEqual(len(self.mail(BOSS, "empty_place")), 1)

    def test_nothing_changes_once_the_trip_has_started(self):
        ann = self.member("Ann")
        trip = self.trip()
        self.post(trip, "signup", ann)
        self.clock("2027-05-01T08:00:00Z")
        reply = self.post(trip, "dropout", ann, expect=409)
        self.assertIn("started", reply["error"])
        self.assertEqual(self.show(trip, ann)["your_status"], "going")
        self.assertEqual(self.call("GET", "/trips", who=ann)["trips"], [])

    def test_removed_member_is_logged_out_and_their_place_passed_on(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        trip = self.trip()
        self.post(trip, "signup", ann)
        self.post(trip, "signup", bob)
        before = len(self.mail(ann["email"]))
        self.call("DELETE", f"/members/{ann['member_id']}", who=self.boss)
        self.call("GET", "/trips", who=ann, expect=401)
        self.assertEqual(self.show(trip, bob)["your_status"], "going")
        self.assertEqual(len(self.mail(ann["email"])), before)

    def test_cancelling_tells_everyone_and_keeps_the_trip_listed(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        trip = self.trip()
        self.post(trip, "signup", ann)
        self.post(trip, "signup", bob)
        self.post(trip, "cancel", self.boss)
        self.assertEqual(len(self.mail(kind="cancelled")), 2)
        self.assertTrue(self.call("GET", "/trips", who=ann)["trips"][0]["cancelled"])

    def test_addresses_are_unique_ignoring_case_and_spaces(self):
        self.member("Ann")
        self.call("POST", "/members", {"email": " ANN@example.org ", "name": "Other",
                                       "phone": ""}, self.boss, expect=409)


if __name__ == "__main__":
    unittest.main()
