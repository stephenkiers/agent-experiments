"""Runs the real server and talks to it over HTTP, moving the clock with now.txt.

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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"
# A Saturday in British Summer Time: 10:00 UTC is 11:00 in the club.
START = "2027-05-08T10:00:00Z"
EARLY = "2027-05-01T12:00:00Z"
REMINDER = "2027-05-06T08:00:00Z"  # 09:00 club time, two days before
LATE = "2027-05-07T12:00:00Z"  # 22 hours before


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        self.data.mkdir()
        self.clock(EARLY)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        env = dict(os.environ, PORT=str(port), DATA_DIR=str(self.data), ORGANISER_EMAIL=BOSS)
        server = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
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

    def clock(self, when):
        draft = self.data / "now.tmp"
        draft.write_text(when)
        draft.replace(self.data / "now.txt")

    def call(self, method, path, body=None, session=None, expect=None):
        request = urllib.request.Request(
            self.url + path, method=method,
            data=None if body is None else json.dumps(body).encode(),
        )
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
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
        return [m for m in messages if kind in (None, m["kind"]) and to in (None, m["to"])]

    def settle(self):
        time.sleep(0.8)

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        body = self.mail("login", email)[-1]["body"]
        token = body.split("?token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, first):
        email = f"{first.lower()}@example.org"
        new_id = self.call(
            "POST", "/members", {"email": email, "name": f"{first} Smith", "phone": "07000"},
            self.boss,
        )["id"]
        return {"id": new_id, "email": email, "session": self.log_in(email)}

    def trip(self, places=1, starts_at=START):
        body = {"title": "Ridge walk", "starts_at": starts_at, "places": places}
        return self.call("POST", "/trips", body, self.boss)["id"]

    def act(self, action, trip, who, body=None, expect=None):
        return self.call(
            "POST", f"/trips/{trip}/{action}", body or {}, who["session"], expect
        )

    def show(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", session=session or self.boss)

    # tests

    def test_waiting_list_moves_up_and_guests_wait_together(self):
        ann, bob, cat, dan = map(self.member, ["Ann", "Bob", "Cat", "Dan"])
        trip = self.trip(places=2)
        self.act("signup", trip, ann)
        self.act("signup", trip, bob)
        self.assertEqual(
            self.act("signup", trip, cat, {"guest_name": "Gus Jones"}),
            {"status": "waiting", "position": 1},
        )
        self.assertEqual(self.act("signup", trip, dan)["position"], 2)
        self.act("dropout", trip, ann)  # one place: the pair is skipped, not split
        shown = self.show(trip)
        self.assertEqual([p["member_id"] for p in shown["going"]], [bob["id"], dan["id"]])
        self.assertEqual([p["member_id"] for p in shown["waiting"]], [cat["id"]])
        self.assertEqual(len(self.mail("promoted", dan["email"])), 1)
        self.call("PATCH", f"/trips/{trip}", {"places": 4}, self.boss)
        self.assertEqual(self.show(trip)["places_taken"], 4)
        seen = self.show(trip, bob["session"])
        self.assertEqual([p["name"] for p in seen["going"]], ["Cat S.", "Gus J.", "Dan S."])
        self.assertNotIn("07000", json.dumps(seen))

    def test_members_without_a_place_see_only_numbers(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        trip = self.trip()
        self.act("signup", trip, ann)
        self.act("signup", trip, bob)
        seen = self.show(trip, bob["session"])
        self.assertNotIn("going", seen)
        self.assertNotIn("waiting", seen)
        self.assertEqual(seen["places_taken"], 1)

    def test_last_day_offers_to_everyone_and_first_to_accept_wins(self):
        ann, bob, cat, dan = map(self.member, ["Ann", "Bob", "Cat", "Dan"])
        trip = self.trip()
        for who in (ann, bob, cat):
            self.act("signup", trip, who)
        self.clock(LATE)
        self.act("dropout", trip, ann)
        self.assertEqual(self.show(trip)["places_taken"], 0)
        self.assertEqual(
            sorted(m["to"] for m in self.mail("offer")), [bob["email"], cat["email"]]
        )
        self.assertEqual(self.act("signup", trip, dan)["status"], "waiting")
        self.assertEqual(self.act("accept", trip, cat), {"status": "going"})
        self.act("accept", trip, bob, expect=409)

    def test_reminders(self):
        ann, bob, cat = map(self.member, ["Ann", "Bob", "Cat"])
        trip = self.trip()
        self.act("signup", trip, ann)
        self.act("signup", trip, bob)
        self.clock("2027-05-06T07:59:00Z")
        self.settle()
        self.assertEqual(self.mail("reminder"), [])
        self.clock(REMINDER)
        self.settle()
        self.assertEqual([m["to"] for m in self.mail("reminder")], [ann["email"]])
        self.assertIn("at 11:00", self.mail("reminder")[0]["body"])
        self.act("dropout", trip, ann)  # Bob moves up and is reminded at once
        self.settle()
        self.assertEqual(len(self.mail("reminder", bob["email"])), 1)
        later = "2027-05-15T10:00:00Z"
        self.call("PATCH", f"/trips/{trip}", {"starts_at": later}, self.boss)
        self.settle()
        self.assertEqual(len(self.mail("reminder", bob["email"])), 1)
        self.clock("2027-05-13T08:00:00Z")
        self.settle()
        self.assertEqual(len(self.mail("reminder", bob["email"])), 2)

    def test_empty_places_are_reported_once(self):
        ann = self.member("Ann")
        trip = self.trip(places=2)
        self.act("signup", trip, ann)
        self.clock("2027-05-08T04:00:00Z")
        self.settle()
        self.settle()
        self.assertEqual([m["to"] for m in self.mail("empty_places")], [BOSS])

    def test_removing_and_re_adding_a_member(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        trip = self.trip()
        self.act("signup", trip, ann)
        self.act("signup", trip, bob)
        self.call("DELETE", f"/members/{ann['id']}", session=self.boss)
        self.call("GET", "/trips", session=ann["session"], expect=401)
        self.assertEqual(self.show(trip)["going"][0]["member_id"], bob["id"])
        body = {"email": ann["email"], "name": "Ann Smith", "phone": "1"}
        self.assertEqual(self.call("POST", "/members", body, self.boss)["id"], ann["id"])

    def test_cancelling_and_permissions(self):
        ann = self.member("Ann")
        trip = self.trip()
        self.act("signup", trip, ann)
        self.act("cancel", trip, ann, expect=403)
        self.call("POST", f"/trips/{trip}/cancel", session=self.boss)
        self.assertTrue(self.call("GET", "/trips", session=ann["session"])["trips"][0]["cancelled"])
        self.assertEqual(len(self.mail("cancelled", ann["email"])), 1)
        self.act("signup", trip, ann, expect=409)

    def test_a_rush_never_overfills_a_trip(self):
        people = [self.member(f"M{n}") for n in range(12)]
        trip = self.trip(places=5)
        with ThreadPoolExecutor(12) as pool:
            results = list(pool.map(lambda who: self.act("signup", trip, who), people))
        self.assertEqual(sum(r["status"] == "going" for r in results), 5)
        self.assertEqual(sorted(r.get("position", 0) for r in results)[5:], list(range(1, 8)))


if __name__ == "__main__":
    unittest.main()
