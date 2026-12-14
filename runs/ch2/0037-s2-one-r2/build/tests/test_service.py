"""End-to-end tests: each one starts the real server and talks to it over HTTP.

    python3 -m unittest discover tests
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
# Saturday 15 May 2027, 10:00 in London (British Summer Time).
START = "2027-05-15T09:00:00Z"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name)
        self.clock("2027-05-01T12:00:00Z")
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
        self.boss = self.login(BOSS)

    # helpers

    def clock(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, body=None, session=None, expect=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                status, reply = response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                status, reply = error.code, json.load(error)
        if expect:
            self.assertEqual(status, expect, reply)
        else:
            self.assertLess(status, 300, reply)
        return reply

    def mail(self, kind=None, to=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mail("login", email)[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        member_id = self.call("POST", "/members", {"email": email, "name": name, "phone": "0700"},
                              self.boss, expect=201)["id"]
        return {"id": member_id, "email": email, "session": self.login(email)}

    def trip(self, places):
        return self.call("POST", "/trips", {"title": "Peaks", "starts_at": START, "places": places},
                         self.boss, expect=201)["id"]

    def act(self, action, trip, who, body=None, expect=None):
        return self.call("POST", f"/trips/{trip}/{action}", body or {}, who["session"], expect)

    def view(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", session=session or self.boss)

    def settle(self):
        time.sleep(1.2)  # longer than the scheduler's interval

    # tests

    def test_first_waiting_is_moved_up(self):
        ann, bob = self.member("Ann Ames"), self.member("Bob Birch")
        trip = self.trip(1)
        self.assertEqual(self.act("signup", trip, ann), {"status": "going"})
        self.assertEqual(self.act("signup", trip, bob), {"status": "waiting", "position": 1})
        self.act("dropout", trip, ann)
        self.assertEqual(self.view(trip)["going"][0]["member_id"], bob["id"])
        self.assertEqual(len(self.mail("promotion", bob["email"])), 1)

    def test_late_place_goes_to_first_to_accept(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ames", "Bob Birch", "Cat Cole"))
        trip = self.trip(1)
        for person in (ann, bob, cat):
            self.act("signup", trip, person)
        self.clock("2027-05-14T10:00:00Z")
        self.act("dropout", trip, ann)
        self.assertEqual(self.view(trip)["places_taken"], 0)
        self.assertEqual({m["to"] for m in self.mail("offer")}, {bob["email"], cat["email"]})
        self.act("accept", trip, cat)
        self.act("accept", trip, bob, expect=409)

    def test_guests_wait_together_and_are_skipped_when_too_big(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ames", "Bob Birch", "Cat Cole"))
        dan = self.member("Dan Dunn")
        trip = self.trip(2)
        self.act("signup", trip, ann)
        self.act("signup", trip, dan)
        self.assertEqual(self.act("signup", trip, bob, {"guest_name": "Gail Birch"})["position"], 1)
        self.act("signup", trip, cat)
        self.act("signup", trip, ann, {"guest_name": "Al Ames"}, expect=409)
        self.act("dropout", trip, ann)
        seen = self.view(trip)
        self.assertEqual([p["member_id"] for p in seen["going"]], [dan["id"], cat["id"]])
        self.assertEqual([p["member_id"] for p in seen["waiting"]], [bob["id"]])

    def test_removing_a_guest_frees_a_place(self):
        ann, bob = self.member("Ann Ames"), self.member("Bob Birch")
        trip = self.trip(2)
        self.act("signup", trip, ann, {"guest_name": "Al Ames"})
        self.act("signup", trip, bob)
        self.act("signup", trip, ann)  # no guest_name: nothing changes
        self.assertEqual(self.view(trip)["places_taken"], 2)
        self.act("signup", trip, ann, {"guest_name": None})
        self.assertEqual(self.act("signup", trip, bob), {"status": "going"})

    def test_who_sees_what(self):
        ann, mary = self.member("Ann Ames"), self.member("Mary Jane O'Brien")
        bob = self.member("Bob Birch")
        trip = self.trip(2)
        self.act("signup", trip, ann)
        self.act("signup", trip, mary, {"guest_name": None})
        self.assertEqual(self.view(trip, ann["session"])["going"], [{"name": "Mary O."}])
        self.assertNotIn("going", self.view(trip, bob["session"]))
        self.assertEqual(self.view(trip)["going"][0]["phone"], "0700")
        self.call("GET", "/members", session=ann["session"], expect=403)

    def test_reminders_at_nine_club_time_once_each(self):
        ann, bob = self.member("Ann Ames"), self.member("Bob Birch")
        trip = self.trip(3)
        self.act("signup", trip, ann)
        self.clock("2027-05-13T07:59:00Z")
        self.settle()
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-05-13T08:00:00Z")
        self.settle()
        self.assertEqual([m["to"] for m in self.mail("reminder")], [ann["email"]])
        self.act("signup", trip, bob)
        self.act("dropout", trip, ann)
        self.act("signup", trip, ann)
        self.settle()
        self.assertEqual(sorted(m["to"] for m in self.mail("reminder")),
                         [ann["email"], bob["email"]])
        self.assertIn("at 10:00", self.mail("reminder")[0]["body"])

    def test_empty_place_email_once_to_contacts(self):
        trip = self.trip(2)
        self.clock("2027-05-15T03:00:00Z")
        self.settle()
        self.settle()
        self.assertEqual([m["to"] for m in self.mail("empty_place")], [BOSS])
        self.call("PATCH", f"/trips/{trip}", {"contacts": []}, self.boss)
        self.assertEqual(self.view(trip)["contacts"], [])

    def test_removed_member_and_cancelled_trip(self):
        ann, bob = self.member("Ann Ames"), self.member("Bob Birch")
        trip = self.trip(1)
        self.act("signup", trip, ann)
        self.act("signup", trip, bob)
        self.call("DELETE", f"/members/{ann['id']}", session=self.boss)
        self.call("GET", "/trips", session=ann["session"], expect=401)
        self.assertEqual(self.view(trip)["going"][0]["member_id"], bob["id"])
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss)
        self.assertEqual(len(self.mail("cancelled", bob["email"])), 1)
        self.assertTrue(self.call("GET", "/trips", session=bob["session"])["trips"][0]["cancelled"])
        self.act("signup", trip, bob, expect=409)

    def test_organiser_acts_for_a_member_and_changes_places(self):
        ann, bob = self.member("Ann Ames"), self.member("Bob Birch")
        trip = self.trip(1)
        for person in (ann, bob):
            self.call("POST", f"/trips/{trip}/signup", {"member_id": person["id"]}, self.boss)
        self.act("dropout", trip, ann, {"member_id": bob["id"]}, expect=403)
        self.call("PATCH", f"/trips/{trip}", {"places": 2}, self.boss)
        self.assertEqual(self.view(trip)["places_taken"], 2)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.view(trip)["places_taken"], 2)

    def test_new_start_time_emails_and_reminds_again(self):
        ann = self.member("Ann Ames")
        trip = self.trip(3)
        self.act("signup", trip, ann)
        self.clock("2027-05-13T08:00:00Z")
        self.settle()
        self.call("PATCH", f"/trips/{trip}", {"starts_at": START, "title": "Fells"}, self.boss)
        self.assertEqual(self.mail("change"), [])
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-22T09:00:00Z"}, self.boss)
        self.assertEqual(len(self.mail("change", ann["email"])), 1)
        self.clock("2027-05-20T08:00:00Z")
        self.settle()
        self.assertEqual(len(self.mail("reminder", ann["email"])), 2)

    def test_bad_requests_are_refused(self):
        self.call("POST", "/login", {"token": "nonsense"}, expect=401)
        self.call("GET", "/trips", expect=401)
        self.call("GET", "/nowhere", expect=404)
        for body in ({"title": "x", "starts_at": "soon", "places": 1},
                     {"title": "x", "starts_at": START, "places": 0},
                     {"title": "x", "starts_at": "2020-01-01T00:00:00Z", "places": 1}):
            self.call("POST", "/trips", body, self.boss, expect=400)


if __name__ == "__main__":
    unittest.main()
