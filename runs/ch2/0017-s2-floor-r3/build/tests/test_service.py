"""End-to-end tests: each starts the real server. Run: python3 -m unittest -v"""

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


class ServiceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name) / "data"
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.start()
        self.set_time("2027-04-01T08:00:00Z")
        self.boss = self.log_in(BOSS)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data), ORGANISER_EMAIL=BOSS)
        self.process = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        self.addCleanup(self.stop, self.process)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self, process):
        process.terminate()
        process.wait()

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
        if expect:
            self.assertEqual(expect, status, reply)
        return reply

    def set_time(self, text):
        (self.data / "now.txt").write_text(text)

    def mail(self, kind=None, to=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found if kind in (None, m["kind"]) and to in (None, m["to"])]

    def token(self, email):
        self.call("POST", "/login/request", {"email": email}, expect=200)
        return re.search(r"token=(\S+)", self.mail("login", email)[-1]["body"]).group(1)

    def log_in(self, email):
        return self.call("POST", "/login", {"token": self.token(email)}, expect=200)["session"]

    def member(self, name):
        email = f"{name}@example.org"
        body = {"email": email, "name": name, "phone": "0123"}
        member_id = self.call("POST", "/members", body, self.boss, expect=201)["id"]
        return member_id, self.log_in(email)

    def trip(self, places=1, starts_at="2027-05-01T08:00:00Z"):
        body = {"title": "Ridge walk", "starts_at": starts_at, "places": places}
        return self.call("POST", "/trips", body, self.boss, expect=201)["id"]

    def join(self, trip, session, expect=200):
        return self.call("POST", f"/trips/{trip}/signup", {}, session, expect)

    def leave(self, trip, session, expect=200):
        return self.call("POST", f"/trips/{trip}/dropout", {}, session, expect)

    def show(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", session=session or self.boss, expect=200)

    def names(self, trip, key):
        return [person["name"] for person in self.show(trip)[key]]

    def wait_for_mail(self, kind, count):
        deadline = time.time() + 2
        while len(self.mail(kind)) < count and time.time() < deadline:
            time.sleep(0.05)
        time.sleep(0.6)  # long enough for an unwanted repeat to show up
        return sorted(m["to"].split("@")[0] for m in self.mail(kind))

    # Login and permissions

    def test_login_link_works_once_and_expires(self):
        token = self.token(BOSS)
        self.call("POST", "/login", {"token": token}, expect=200)
        self.call("POST", "/login", {"token": token}, expect=401)
        token = self.token(BOSS)
        self.set_time("2027-04-01T09:00:00Z")
        self.call("POST", "/login", {"token": token}, expect=401)

    def test_unknown_address_gets_no_mail(self):
        before = len(self.mail())
        self.call("POST", "/login/request", {"email": "who@example.org"}, expect=200)
        self.assertEqual(before, len(self.mail()))

    def test_unused_login_links_are_capped(self):
        self.member("ann")  # uses up one link
        for _ in range(15):
            self.call("POST", "/login/request", {"email": "ann@example.org"}, expect=200)
        self.assertEqual(11, len(self.mail("login", "ann@example.org")))

    def test_logging_out_or_changing_email_ends_access(self):
        member_id, ann = self.member("ann")
        self.call("PATCH", f"/members/{member_id}", {"email": "new@example.org"},
                  self.boss, expect=200)
        self.call("GET", "/trips", session=ann, expect=401)
        ann = self.log_in("new@example.org")
        self.call("POST", "/logout", {}, ann, expect=200)
        self.call("GET", "/trips", session=ann, expect=401)

    def test_members_cannot_organise_or_see_contact_details(self):
        _, ann = self.member("ann")
        trip = self.trip()
        self.call("POST", f"/trips/{trip}/cancel", {}, ann, expect=403)
        self.call("GET", "/members", session=ann, expect=403)
        self.call("GET", "/trips", expect=401)
        self.assertNotIn("going", self.show(trip, ann))

    def test_bad_requests_are_refused(self):
        for body in (
            {"title": "", "starts_at": "2027-05-01T08:00:00Z", "places": 3},
            {"title": "x", "starts_at": "soon", "places": 3},
            {"title": "x", "starts_at": "2020-01-01T00:00:00Z", "places": 3},
            {"title": "x", "starts_at": "2027-05-01T08:00:00Z", "places": True},
            ["not an object"],
        ):
            self.call("POST", "/trips", body, self.boss, expect=400)
        self.call("GET", "/trips/999", session=self.boss, expect=404)
        self.call("PUT", "/trips", {}, self.boss, expect=405)

    # Sign-ups

    def test_waiting_list_promotes_in_order(self):
        (_, ann), (_, bob), (_, cat) = self.member("ann"), self.member("bob"), self.member("cat")
        trip = self.trip()
        self.assertEqual({"status": "going"}, self.join(trip, ann))
        self.assertEqual({"status": "waiting", "position": 1}, self.join(trip, bob))
        self.assertEqual({"status": "waiting", "position": 2}, self.join(trip, cat))
        self.join(trip, ann, expect=409)
        self.leave(trip, ann)
        self.leave(trip, ann, expect=409)
        self.assertEqual(["bob"], self.names(trip, "going"))
        self.assertEqual(["cat"], self.names(trip, "waiting"))
        self.assertEqual(["bob@example.org"], [m["to"] for m in self.mail("promoted")])

    def test_changing_places_moves_people_and_tells_them(self):
        (_, ann), (_, bob) = self.member("ann"), self.member("bob")
        trip = self.trip(places=2)
        self.join(trip, ann)
        self.join(trip, bob)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss, expect=200)
        self.assertEqual(["bob"], self.names(trip, "waiting"))
        self.assertEqual(["bob@example.org"], [m["to"] for m in self.mail("demoted")])
        self.call("PATCH", f"/trips/{trip}", {"places": 2}, self.boss, expect=200)
        self.assertEqual(["ann", "bob"], self.names(trip, "going"))
        self.assertEqual(1, len(self.mail("promoted")))

    def test_simultaneous_signups_never_overfill(self):
        sessions = [self.member(f"m{n}")[1] for n in range(12)]
        trip = self.trip(places=3)
        with ThreadPoolExecutor(12) as pool:
            replies = list(pool.map(lambda s: self.join(trip, s), sessions))
        self.assertEqual(3, sum(r["status"] == "going" for r in replies))
        self.assertEqual(list(range(1, 10)), sorted(r["position"] for r in replies if "position" in r))

    def test_cancelled_and_started_trips_are_closed(self):
        _, ann = self.member("ann")
        cancelled, started = self.trip(), self.trip()
        self.join(cancelled, ann)
        self.call("POST", f"/trips/{cancelled}/cancel", {}, self.boss, expect=200)
        self.assertEqual(1, len(self.mail("cancelled", "ann@example.org")))
        self.join(cancelled, self.boss, expect=409)
        self.set_time("2027-05-01T08:00:00Z")
        self.join(started, ann, expect=409)

    def test_removing_a_member_frees_future_places_but_keeps_history(self):
        (ann_id, ann), (_, bob) = self.member("ann"), self.member("bob")
        past, future = self.trip(starts_at="2027-04-02T08:00:00Z"), self.trip()
        for trip in (past, future):
            self.join(trip, ann)
            self.join(trip, bob)
        self.set_time("2027-04-03T08:00:00Z")
        self.call("DELETE", f"/members/{ann_id}", session=self.boss, expect=200)
        self.assertEqual(["ann"], self.names(past, "going"))
        self.assertEqual(["bob"], self.names(future, "going"))
        self.call("GET", "/trips", session=ann, expect=401)
        self.member("ann")  # the address can be used again

    def test_last_organiser_cannot_be_removed(self):
        me = self.call("GET", "/members", session=self.boss)["members"][0]["id"]
        self.call("DELETE", f"/members/{me}", session=self.boss, expect=409)
        self.call("PATCH", f"/members/{me}", {"organiser": False}, self.boss, expect=409)

    # Timed work

    def test_reminders_go_once_to_those_going(self):
        (_, ann), (_, bob) = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.join(trip, ann)
        self.join(trip, bob)
        self.set_time("2027-04-30T07:59:00Z")
        self.assertEqual([], self.wait_for_mail("reminder", 0))
        self.set_time("2027-04-30T08:00:00Z")
        self.assertEqual(["ann"], self.wait_for_mail("reminder", 1))
        self.leave(trip, ann)  # bob gets the place, and a reminder of their own
        self.assertEqual(["ann", "bob"], self.wait_for_mail("reminder", 2))

    def test_moving_a_trip_tells_people_and_reminds_again(self):
        _, ann = self.member("ann")
        trip = self.trip()
        self.join(trip, ann)
        self.set_time("2027-04-30T09:00:00Z")
        self.wait_for_mail("reminder", 1)
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-06-01T08:00:00Z"},
                  self.boss, expect=200)
        self.assertEqual(1, len(self.mail("changed")))
        self.set_time("2027-05-31T09:00:00Z")
        self.assertEqual(["ann", "ann"], self.wait_for_mail("reminder", 2))

    def test_everything_survives_a_restart(self):
        _, ann = self.member("ann")
        trip = self.trip()
        self.join(trip, ann)
        self.stop(self.process)
        self.start()
        self.assertEqual("going", self.show(trip, ann)["my_status"])


if __name__ == "__main__":
    unittest.main()
