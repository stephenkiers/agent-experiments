"""End-to-end tests: a real server, a scratch DATA_DIR and a controlled clock.

    python3 -m unittest discover -s tests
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
START = "2027-06-12T09:00:00Z"  # a Saturday; 10:00 in London


class Service(unittest.TestCase):
    config = None

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.data = Path(scratch.name) / "data"
        if self.config:
            self.data.mkdir()
            (self.data / "config.json").write_text(json.dumps(self.config))
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.server = None
        self.addCleanup(self.stop)
        self.start()
        self.clock("2027-05-01T08:00:00Z")
        self.boss = self.log_in(BOSS)
        self.people = {}

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data), ORGANISER_EMAIL=BOSS)
        self.server = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            try:
                self.call("GET", "/health")
                return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        if self.server:
            self.server.terminate()
            self.server.wait(5)
            self.server = None

    def clock(self, moment):
        self.data.mkdir(exist_ok=True)
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, body=None, who=None, expect=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
        )
        if who:
            request.add_header("Authorization", "Bearer " + who["session"])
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

    def mail(self, kind=None, to=None):
        messages = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in messages
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mail("login", email)[-1]["body"].split("login?token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})

    def add(self, *names):
        for name in names:
            email = f"{name.lower()}@example.org"
            self.call("POST", "/members",
                      {"email": email, "name": f"{name} Surname", "phone": "0700"}, self.boss)
            self.people[name] = self.log_in(email)
        return [self.people[n] for n in names]

    def trip(self, places=2, starts_at=START):
        body = {"title": "Ridge walk", "starts_at": starts_at, "places": places}
        return self.call("POST", "/trips", body, self.boss)["id"]

    def act(self, trip, action, name, expect=None, **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, self.people[name], expect)

    def view(self, trip, name=None):
        return self.call("GET", f"/trips/{trip}", who=self.people[name] if name else self.boss)

    def names(self, trip, list_name="going"):
        return [p["name"].split()[0] for p in self.view(trip)[list_name]]

    def wait_for_mail(self, kind, count, to=None):
        deadline = time.time() + 2
        while len(self.mail(kind, to)) < count and time.time() < deadline:
            time.sleep(0.05)
        time.sleep(0.7)  # long enough for an unwanted repeat to show up
        self.assertEqual(len(self.mail(kind, to)), count)


class Bookings(Service):
    def test_queue_and_automatic_promotion(self):
        self.add("Ann", "Bob", "Cat", "Dan")
        trip = self.trip(places=1)
        self.assertEqual(self.act(trip, "signup", "Ann"), {"status": "going"})
        self.assertEqual(self.act(trip, "signup", "Bob"), {"status": "waiting", "position": 1})
        self.assertEqual(self.act(trip, "signup", "Cat")["position"], 2)
        self.act(trip, "dropout", "Ann")
        self.assertEqual(self.names(trip), ["Bob"])
        self.assertEqual(len(self.mail("promoted", "bob@example.org")), 1)
        self.assertEqual(self.act(trip, "signup", "Ann")["position"], 2)  # back of the queue

    def test_pair_is_skipped_but_keeps_its_turn(self):
        self.add("Ann", "Bob", "Cat", "Dan")
        trip = self.trip(places=2)
        self.act(trip, "signup", "Ann")
        self.act(trip, "signup", "Bob")
        self.act(trip, "signup", "Cat", guest_name="Gus")
        self.act(trip, "signup", "Dan")
        self.act(trip, "dropout", "Ann")
        self.assertEqual(self.names(trip), ["Bob", "Dan"])
        self.assertEqual(self.names(trip, "waiting"), ["Cat"])
        self.act(trip, "dropout", "Bob")
        self.act(trip, "dropout", "Dan")
        self.assertEqual(self.view(trip)["places_taken"], 2)

    def test_guests(self):
        self.add("Ann", "Bob")
        trip = self.trip(places=2)
        self.act(trip, "signup", "Ann")
        self.act(trip, "signup", "Ann", guest_name="Gus")
        self.assertEqual(self.view(trip)["places_taken"], 2)
        self.act(trip, "signup", "Bob")
        self.act(trip, "signup", "Bob", expect=409, guest_name="Guy")
        self.act(trip, "signup", "Ann", guest_name=None)
        self.assertEqual(self.names(trip), ["Ann", "Bob"])

    def test_late_places_go_to_first_to_accept(self):
        self.add("Ann", "Bob", "Cat", "Dan")
        trip = self.trip(places=1)
        for name in ("Ann", "Bob", "Cat"):
            self.act(trip, "signup", name)
        self.clock("2027-06-11T12:00:00Z")
        self.act(trip, "dropout", "Ann")
        self.assertEqual(self.view(trip)["places_taken"], 0)
        self.assertEqual(len(self.mail("place_free")), 2)
        # A newcomer joins the list and can't take the place from those told.
        self.assertEqual(self.act(trip, "signup", "Dan")["status"], "waiting")
        self.act(trip, "accept", "Dan", expect=409)
        self.assertEqual(self.act(trip, "accept", "Cat"), {"status": "going"})
        self.act(trip, "accept", "Bob", expect=409)

    def test_late_place_is_offered_on_when_those_told_leave(self):
        self.add("Ann", "Bob", "Cat")
        trip = self.trip(places=1)
        self.act(trip, "signup", "Ann")
        self.act(trip, "signup", "Bob")
        self.clock("2027-06-11T12:00:00Z")
        self.act(trip, "dropout", "Ann")
        self.act(trip, "signup", "Cat")
        self.act(trip, "dropout", "Bob")
        self.assertEqual(self.act(trip, "accept", "Cat"), {"status": "going"})

    def test_places_changes(self):
        self.add("Ann", "Bob", "Cat")
        trip = self.trip(places=2)
        for name in ("Ann", "Bob", "Cat"):
            self.act(trip, "signup", name)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.view(trip)["places_taken"], 2)  # nobody thrown off
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.boss)
        self.assertEqual(self.names(trip), ["Ann", "Bob", "Cat"])

    def test_nothing_changes_after_the_start(self):
        self.add("Ann", "Bob")
        trip = self.trip()
        self.act(trip, "signup", "Ann")
        self.clock(START)
        self.assertIn("started", self.act(trip, "dropout", "Ann", expect=409)["error"])
        self.act(trip, "signup", "Bob", expect=409)
        self.call("POST", f"/trips/{trip}/signup",
                  {"member_id": self.people["Bob"]["member_id"]}, self.boss, 409)
        self.assertEqual(self.names(trip), ["Ann"])
        self.assertEqual(self.call("GET", "/trips", who=self.boss)["trips"], [])
        self.assertEqual(len(self.call("GET", "/trips?past=1", who=self.boss)["trips"]), 1)

    def test_organiser_acts_for_a_member(self):
        self.add("Ann", "Bob")
        trip = self.trip()
        ann = {"member_id": self.people["Ann"]["member_id"]}
        self.call("POST", f"/trips/{trip}/signup", ann, self.boss)
        self.assertIn("organiser", self.mail("signup", "ann@example.org")[0]["body"])
        self.act(trip, "dropout", "Bob", expect=403, **ann)


class Privacy(Service):
    def test_what_each_person_sees(self):
        self.add("Ann", "Bob", "Cat")
        trip = self.trip()
        self.act(trip, "signup", "Ann", guest_name="Gus Guest")
        self.assertNotIn("going", self.view(trip, "Bob"))
        self.assertNotIn("waiting", self.view(trip, "Bob"))
        self.act(trip, "signup", "Ann", guest_name=None)
        self.act(trip, "signup", "Bob", guest_name=None)
        seen = self.view(trip, "Bob")
        self.assertEqual(seen["going"], [{"name": "Ann S."}])
        self.assertNotIn("0700", json.dumps(seen))
        self.assertEqual(self.view(trip)["going"][0]["phone"], "0700")


class Members(Service):
    def test_removal(self):
        ann, bob = self.add("Ann", "Bob")
        trip = self.trip(places=1)
        self.act(trip, "signup", "Ann")
        self.act(trip, "signup", "Bob")
        before = len(self.mail(to="ann@example.org"))
        self.call("DELETE", f"/members/{ann['member_id']}", who=self.boss)
        self.assertEqual(self.names(trip), ["Bob"])
        self.assertEqual(len(self.mail(to="ann@example.org")), before)
        self.call("GET", "/trips", who=ann, expect=401)
        self.add("Ann")  # the address is free again
        self.assertNotIn("your_booking", self.view(trip, "Ann"))

    def test_rules(self):
        (ann,) = self.add("Ann")
        self.call("POST", "/members", {"email": " ANN@Example.org ", "name": "A", "phone": ""},
                  self.boss, 409)
        self.call("POST", "/members", {"email": "x@example.org", "name": "X"}, ann, 403)
        self.call("DELETE", f"/members/{self.boss['member_id']}", who=self.boss, expect=409)
        self.call("PATCH", f"/members/{self.boss['member_id']}", {"organiser": False},
                  self.boss, 409)
        self.call("PATCH", f"/members/{ann['member_id']}", {"organiser": True}, ann, 400)
        self.call("POST", "/login/request", {"email": "stranger@example.org"})
        self.assertEqual(self.mail(to="stranger@example.org"), [])
        self.call("GET", "/trips", expect=401)
        self.call("POST", "/trips", {"title": "T", "starts_at": "soon", "places": 1}, self.boss, 400)

    def test_link_and_session_lifetimes(self):
        token = self.mail("login", BOSS)[0]["body"].split("login?token=")[1].split()[0]
        self.clock("2027-05-08T07:59:00Z")
        self.call("POST", "/login", {"token": token})
        self.clock("2027-05-08T08:00:00Z")
        self.call("POST", "/login", {"token": token}, expect=401)
        self.clock("2027-07-31T08:00:00Z")
        self.call("GET", "/trips", who=self.boss, expect=401)


class TimedMail(Service):
    def test_reminder_once_at_nine_club_time(self):
        self.add("Ann", "Bob", "Cat")
        trip = self.trip(places=2)
        self.act(trip, "signup", "Ann")
        self.clock("2027-06-10T07:59:00Z")
        self.wait_for_mail("reminder", 0)
        self.clock("2027-06-10T08:00:00Z")  # 09:00 in London
        self.wait_for_mail("reminder", 1)
        self.act(trip, "signup", "Bob")  # late joiner is reminded straight away
        self.act(trip, "signup", "Cat")  # waiting: no reminder
        self.wait_for_mail("reminder", 2)
        self.stop()
        self.start()
        self.wait_for_mail("reminder", 2)

    def test_moved_trip_is_announced_and_reminded_again(self):
        self.add("Ann")
        trip = self.trip()
        self.act(trip, "signup", "Ann")
        self.clock("2027-06-10T08:00:00Z")
        self.wait_for_mail("reminder", 1)
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-06-19T09:00:00Z"}, self.boss)
        self.assertIn("19 June 2027 at 10:00", self.mail("trip_changed")[0]["body"])
        self.clock("2027-06-17T08:00:00Z")
        self.wait_for_mail("reminder", 2)

    def test_empty_place_alert_once(self):
        self.add("Ann")
        trip = self.trip(places=2)
        self.act(trip, "signup", "Ann")
        self.clock("2027-06-12T02:59:00Z")
        self.wait_for_mail("empty_place", 0)
        self.clock("2027-06-12T03:00:00Z")
        self.wait_for_mail("empty_place", 1, BOSS)

    def test_cancelled_trip(self):
        self.add("Ann", "Bob")
        trip = self.trip(places=1)
        self.act(trip, "signup", "Ann")
        self.act(trip, "signup", "Bob")
        self.call("POST", f"/trips/{trip}/cancel", who=self.boss)
        self.assertEqual(len(self.mail("cancelled")), 2)
        self.assertTrue(self.call("GET", "/trips", who=self.boss)["trips"][0]["cancelled"])
        self.act(trip, "dropout", "Ann", expect=409)
        self.clock("2027-06-12T04:00:00Z")
        self.wait_for_mail("reminder", 0)
        self.assertEqual(self.mail("empty_place"), [])


class Settings(Service):
    config = {"late_window_hours": 72, "reminder_days": 4, "reminder_hour": 18,
              "timezone": "UTC"}

    def test_config_file_is_used(self):
        self.add("Ann", "Bob")
        trip = self.trip(places=1)
        self.act(trip, "signup", "Ann")
        self.clock("2027-06-08T18:00:00Z")
        self.wait_for_mail("reminder", 1)
        self.assertIn("at 09:00", self.mail("reminder")[0]["body"])
        self.act(trip, "signup", "Bob")
        self.clock("2027-06-10T09:00:00Z")
        self.act(trip, "dropout", "Ann")
        self.assertEqual(len(self.mail("place_free")), 1)


if __name__ == "__main__":
    unittest.main()
