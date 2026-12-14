"""End-to-end tests: a real server, spoken to over HTTP.

Run with `python3 -m unittest` from the repository root.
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"
NOW = "2027-04-01T08:00:00Z"
START = "2027-05-01T08:00:00Z"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.server = None
        self.start()
        self.clock(NOW)
        self.boss = self.login(BOSS)

    # --- helpers ---

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data),
                   ORGANISER_EMAIL=BOSS)
        self.server = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop, self.server)
        for _ in range(200):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self, process):
        process.terminate()
        process.wait(timeout=10)

    def clock(self, value):
        (self.data / "now.txt").write_text(value)

    def call(self, method, path, body=None, session=None, raw=None):
        data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=data, method=method)
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def mail(self, kind=None, to=None):
        files = sorted((self.data / "outbox").glob("*.json"))
        messages = [json.loads(f.read_text()) for f in files]
        return [m for m in messages
                if kind in (None, m["kind"]) and to in (None, m["to"])]

    def token(self, email):
        self.call("POST", "/login/request", {"email": email})
        return re.search(r"\?token=([\w-]+)", self.mail("login", email)[-1]["body"])[1]

    def login(self, email):
        status, reply = self.call("POST", "/login", {"token": self.token(email)})
        self.assertEqual(status, 200)
        return reply["session"]

    def member(self, name):
        email = f"{name}@example.org"
        status, reply = self.call(
            "POST", "/members", {"email": email, "name": name, "phone": "07700 900000"},
            self.boss)
        self.assertEqual(status, 201)
        return reply["id"], self.login(email)

    def trip(self, places=1, starts_at=START):
        status, reply = self.call(
            "POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at, "places": places},
            self.boss)
        self.assertEqual(status, 201)
        return reply["id"]

    def signup(self, trip, session):
        return self.call("POST", f"/trips/{trip}/signup", {}, session)

    def show(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", session=session or self.boss)[1]

    def going(self, trip):
        return [m["name"] for m in self.show(trip)["going"]]

    def waiting(self, trip):
        return [m["name"] for m in self.show(trip)["waiting"]]

    def eventually(self, check):
        deadline = time.monotonic() + 2
        while not check() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertTrue(check())

    # --- tests ---

    def test_login_link_works_once_and_expires(self):
        token = self.token(BOSS)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 200)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)
        token = self.token(BOSS)
        self.clock("2027-04-01T09:00:01Z")
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)

    def test_unknown_address_gets_no_email(self):
        before = len(self.mail())
        status, _ = self.call("POST", "/login/request", {"email": "who@example.org"})
        self.assertEqual((status, len(self.mail())), (200, before))

    def test_members_cannot_organise_or_see_phone_numbers(self):
        _, ann = self.member("ann")
        trip = self.trip()
        self.assertEqual(self.call("POST", "/trips", {}, ann)[0], 403)
        self.assertEqual(self.call("GET", "/members", session=ann)[0], 403)
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertNotIn("going", self.show(trip, ann))

    def test_waiting_list_and_promotion(self):
        trip = self.trip(places=1)
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        _, cat = self.member("cat")
        self.assertEqual(self.signup(trip, ann)[1], {"status": "going"})
        self.assertEqual(self.signup(trip, bob)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, cat)[1], {"status": "waiting", "position": 2})
        self.assertEqual(self.signup(trip, cat)[0], 409)

        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {}, ann)[0], 200)
        self.assertEqual((self.going(trip), self.waiting(trip)), (["bob"], ["cat"]))
        self.assertEqual(len(self.mail("promoted", "bob@example.org")), 1)
        self.assertEqual(self.signup(trip, ann)[1], {"status": "waiting", "position": 2})

    def test_changing_places(self):
        trip = self.trip(places=1)
        for name in ("ann", "bob", "cat"):
            self.signup(trip, self.member(name)[1])
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.boss)
        self.assertEqual(self.going(trip), ["ann", "bob", "cat"])
        self.assertEqual(len(self.mail("promoted")), 2)

        self.call("PATCH", f"/trips/{trip}", {"places": 2}, self.boss)
        self.assertEqual((self.going(trip), self.waiting(trip)), (["ann", "bob"], ["cat"]))
        self.assertEqual(len(self.mail("moved-to-waiting", "cat@example.org")), 1)
        self.assertEqual(self.mail("changed"), [])

    def test_removing_a_member_frees_their_place(self):
        trip = self.trip(places=1)
        ann_id, ann = self.member("ann")
        self.signup(trip, ann)
        self.signup(trip, self.member("bob")[1])
        self.assertEqual(self.call("DELETE", f"/members/{ann_id}", session=self.boss)[0], 200)
        self.assertEqual(self.going(trip), ["bob"])
        self.assertEqual(self.call("GET", "/trips", session=ann)[0], 401)

    def test_organiser_cannot_remove_themselves(self):
        me = self.call("GET", "/members", session=self.boss)[1]["members"][0]["id"]
        self.assertEqual(self.call("DELETE", f"/members/{me}", session=self.boss)[0], 409)

    def test_reminders_go_once_to_those_going(self):
        trip = self.trip(places=1)
        self.signup(trip, self.member("ann")[1])
        self.signup(trip, self.member("bob")[1])
        self.clock("2027-04-30T07:59:59Z")
        time.sleep(0.6)
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-04-30T08:00:00Z")
        self.eventually(lambda: self.mail("reminder"))
        time.sleep(0.6)
        self.assertEqual([m["to"] for m in self.mail("reminder")], ["ann@example.org"])

        # A new date means a new reminder.
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-06-01T08:00:00Z"}, self.boss)
        self.clock("2027-05-31T09:00:00Z")
        self.eventually(lambda: len(self.mail("reminder")) == 2)

    def test_cancelled_trip(self):
        trip = self.trip()
        _, ann = self.member("ann")
        self.signup(trip, ann)
        self.assertEqual(self.call("POST", f"/trips/{trip}/cancel", session=self.boss)[0], 200)
        self.assertEqual(len(self.mail("cancelled", "ann@example.org")), 1)
        self.assertEqual(self.signup(trip, ann)[0], 409)
        self.clock("2027-04-30T09:00:00Z")
        time.sleep(0.6)
        self.assertEqual(self.mail("reminder"), [])

    def test_started_trip_is_closed(self):
        trip = self.trip()
        _, ann = self.member("ann")
        self.clock(START)
        self.assertEqual(self.signup(trip, ann)[0], 409)

    def test_bad_input_is_refused(self):
        good = {"title": "Walk", "starts_at": START, "places": 5}
        for change in ({"places": 0}, {"places": True}, {"places": "5"}, {"title": " "},
                       {"title": "a\nb"}, {"title": "\ud800"}, {"starts_at": "soon"},
                       {"starts_at": "2027-05-01T08:00:00"},
                       {"starts_at": "2020-01-01T00:00:00Z"}):
            with self.subTest(change):
                self.assertEqual(
                    self.call("POST", "/trips", {**good, **change}, self.boss)[0], 400)
        for raw in (b"{", b"[]", b"\xff"):
            with self.subTest(raw):
                self.assertEqual(self.call("POST", "/trips", session=self.boss, raw=raw)[0], 400)
        self.assertEqual(self.call("GET", "/trips/999", session=self.boss)[0], 404)
        self.assertEqual(self.call("PUT", "/trips", session=self.boss)[0], 405)
        self.assertEqual(self.call("OPTIONS", "/trips")[0], 501)

    def test_last_place_cannot_be_taken_twice(self):
        trip = self.trip(places=3)
        sessions = [self.member(f"m{n}")[1] for n in range(12)]
        with ThreadPoolExecutor(12) as pool:
            replies = list(pool.map(lambda s: self.signup(trip, s)[1], sessions))
        self.assertEqual(sum(r["status"] == "going" for r in replies), 3)
        self.assertEqual(sorted(r["position"] for r in replies if "position" in r),
                         list(range(1, 10)))

    def test_data_survives_a_restart(self):
        trip = self.trip()
        self.signup(trip, self.member("ann")[1])
        self.stop(self.server)
        self.start()
        self.assertEqual(self.going(trip), ["ann"])


if __name__ == "__main__":
    unittest.main()
