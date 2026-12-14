"""End-to-end tests: start the real server and talk to it over HTTP.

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
START = "2027-05-08T08:00:00Z"  # a Saturday; 09:00 in London


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        self.data.mkdir()
        self.clock("2027-05-01T08:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data), ORGANISER_EMAIL=BOSS)
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                break
            except OSError:
                time.sleep(0.05)
        self.boss = self.log_in(BOSS)

    # helpers

    def clock(self, now):
        (self.data / "now.txt").write_text(now)

    def call(self, method, path, body=None, session=None, expect=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
        )
        if session:
            request.add_header("Authorization", f"Bearer {session}")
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

    def mail(self, kind, to=None):
        messages = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in messages if m["kind"] == kind and (to is None or m["to"] == to)]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = re.search(r"token=([\w-]+)", self.mail("login", email)[-1]["body"]).group(1)
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        new = self.call("POST", "/members", {"email": email, "name": name, "phone": "0700"}, self.boss)
        return new["id"], self.log_in(email), email

    def trip(self, places, starts_at=START):
        body = {"title": "Ridge walk", "starts_at": starts_at, "places": places}
        return self.call("POST", "/trips", body, self.boss)["id"]

    def signup(self, trip, session, body=None, **kwargs):
        return self.call("POST", f"/trips/{trip}/signup", body or {}, session, **kwargs)

    def dropout(self, trip, session):
        return self.call("POST", f"/trips/{trip}/dropout", {}, session)

    def show(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", session=session or self.boss)

    def wait_for(self, check):
        deadline = time.time() + 2
        while not check() and time.time() < deadline:
            time.sleep(0.05)
        self.assertTrue(check())

    # tests

    def test_waiting_list_moves_up_and_a_pair_is_skipped_but_keeps_its_turn(self):
        trip = self.trip(2)
        _, ann, _ = self.member("Ann Able")
        _, bob, _ = self.member("Bob Best")
        _, cat, cat_email = self.member("Cat Cole")
        _, dan, dan_email = self.member("Dan Dale")
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.assertEqual(self.signup(trip, cat, {"guest_name": "Gus Green"})["position"], 1)
        self.assertEqual(self.signup(trip, dan)["position"], 2)
        self.dropout(trip, ann)
        self.assertEqual(len(self.mail("promoted", dan_email)), 1)
        self.assertEqual(self.mail("promoted", cat_email), [])
        self.assertEqual(self.show(trip, cat)["my_booking"]["position"], 1)

    def test_in_the_last_day_places_are_offered_not_given(self):
        trip = self.trip(1)
        _, ann, _ = self.member("Ann Able")
        _, bob, bob_email = self.member("Bob Best")
        _, cat, _ = self.member("Cat Cole")
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.clock("2027-05-07T09:00:00Z")
        self.dropout(trip, ann)
        self.assertEqual(len(self.mail("offer", bob_email)), 1)
        self.assertEqual(self.show(trip)["going"], [])
        self.assertEqual(self.signup(trip, cat)["status"], "waiting")  # no jumping the queue
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, cat)["status"], "going")
        self.call("POST", f"/trips/{trip}/accept", {}, bob, expect=409)

    def test_everyone_waiting_hears_of_a_late_place_even_a_pair_that_cannot_take_it(self):
        trip = self.trip(1)
        _, ann, _ = self.member("Ann Able")
        _, bob, bob_email = self.member("Bob Best")
        _, cat, cat_email = self.member("Cat Cole")
        self.signup(trip, ann)
        self.signup(trip, bob, {"guest_name": "Gus Green"})
        self.signup(trip, cat)
        self.clock("2027-05-07T09:00:00Z")
        self.dropout(trip, ann)
        self.assertIn("remove your guest", self.mail("offer", bob_email)[0]["body"])
        self.assertNotIn("remove your guest", self.mail("offer", cat_email)[0]["body"])
        self.call("POST", f"/trips/{trip}/accept", {}, bob, expect=409)
        self.signup(trip, bob, {"guest_name": None})
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, bob)["status"], "going")

    def test_the_empty_place_alert_is_sent_once_even_if_the_trip_moves(self):
        trip = self.trip(1)
        self.clock("2027-05-08T03:00:00Z")
        self.wait_for(lambda: self.mail("empty_place", BOSS))
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-09T08:00:00Z"}, self.boss)
        self.clock("2027-05-09T03:00:00Z")
        time.sleep(0.6)
        self.assertEqual(len(self.mail("empty_place")), 1)

    def test_reminders_and_empty_place_alert_happen_on_time(self):
        trip = self.trip(3)
        _, ann, ann_email = self.member("Ann Able")
        _, bob, bob_email = self.member("Bob Best")
        self.signup(trip, ann)
        self.clock("2027-05-06T07:59:00Z")  # a minute before 09:00 London, two days ahead
        time.sleep(0.6)
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-05-06T08:00:00Z")
        self.wait_for(lambda: self.mail("reminder", ann_email))
        self.signup(trip, bob)  # too late for the scheduled one, so sent at once
        self.assertEqual(len(self.mail("reminder", bob_email)), 1)
        self.clock("2027-05-08T02:00:00Z")
        self.wait_for(lambda: self.mail("empty_place", BOSS))
        time.sleep(0.6)
        self.assertEqual(len(self.mail("empty_place")), 1)
        self.assertEqual(len(self.mail("reminder")), 2)
        self.assertIn("09:00", self.mail("reminder")[0]["body"])

    def test_what_members_can_see_and_do(self):
        trip = self.trip(3)
        ann_id, ann, _ = self.member("Ann Able")
        _, bob, _ = self.member("Bob Best")
        self.signup(trip, ann, {"guest_name": "Gus Green"})
        self.assertNotIn("going", self.show(trip, bob))
        self.assertEqual(self.show(trip, bob)["places_taken"], 2)
        self.signup(trip, bob)
        seen = self.show(trip, bob)["going"]
        self.assertEqual(seen[0], {"name": "Ann A.", "guest_name": "Gus G."})
        self.assertNotIn("0700", json.dumps(seen))
        self.signup(trip, bob, {"member_id": ann_id}, expect=403)
        self.call("POST", "/trips", {}, bob, expect=403)
        self.signup(trip, bob, {"guest_name": "Hal"}, expect=409)
        self.assertEqual(self.show(trip, bob)["my_booking"], {"status": "going"})

    def test_removing_a_member_frees_future_places_and_logs_them_out(self):
        past = self.trip(1, "2027-05-02T08:00:00Z")
        future = self.trip(1)
        ann_id, ann, _ = self.member("Ann Able")
        _, bob, _ = self.member("Bob Best")
        self.signup(past, ann)
        self.signup(future, ann)
        self.signup(future, bob)
        self.clock("2027-05-03T08:00:00Z")
        self.call("DELETE", f"/members/{ann_id}", session=self.boss)
        self.call("GET", "/trips", session=ann, expect=401)
        self.assertEqual(self.show(future, bob)["my_booking"], {"status": "going"})
        self.assertEqual(self.show(past)["going"][0]["name"], "Ann Able")
        self.assertEqual([t["id"] for t in self.call("GET", "/trips", session=bob)["trips"]], [future])

    def test_changes_to_a_trip(self):
        trip = self.trip(2)
        _, ann, ann_email = self.member("Ann Able")
        _, bob, _ = self.member("Bob Best")
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.show(trip)["places_taken"], 2)  # over-full, nobody removed
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss)
        self.assertEqual(len(self.mail("cancelled", ann_email)), 1)
        self.assertTrue(self.call("GET", "/trips", session=ann)["trips"][0]["cancelled"])


if __name__ == "__main__":
    unittest.main()
