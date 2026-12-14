"""End-to-end tests: start the real server and talk to it over HTTP.

Run with:  python3 -m unittest discover tests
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
NOW = "2027-05-01T08:00:00Z"
START = "2027-05-20T08:00:00Z"
LATE = "2027-05-19T12:00:00Z"  # inside the last 24 hours


class ServiceTest(unittest.TestCase):
    config = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name)
        self.set_time(NOW)
        if self.config:
            (self.data / "config.json").write_text(json.dumps(self.config))
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.log_in(BOSS)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data),
                   ORGANISER_EMAIL=BOSS)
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

    def set_time(self, text):
        (self.data / "now.txt").write_text(text)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {session}"} if session else {})
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session)
        self.assertLess(status, 300, reply)
        return reply

    def mail(self, to=None, kind=None):
        messages = [json.loads(p.read_text()) for p in sorted(self.data.glob("outbox/*.json"))]
        return [m for m in messages
                if (to is None or m["to"] == to) and (kind is None or m["kind"] == kind)]

    def log_in(self, email):
        self.ok("POST", "/login/request", {"email": email})
        body = self.mail(email, "login")[-1]["body"]
        token = re.search(r"login\?token=([\w-]+)", body).group(1)
        return self.ok("POST", "/login", {"token": token})["session"]

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        new = self.ok("POST", "/members", {"email": email, "name": name, "phone": "07700",
                                           "organiser": False}, self.boss)
        return {"id": new["id"], "email": email, "session": self.log_in(email)}

    def trip(self, places=1, starts_at=START):
        return self.ok("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                          "places": places}, self.boss)["id"]

    def act(self, trip, action, who, **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, who["session"])

    def view(self, trip, who):
        return self.ok("GET", f"/trips/{trip}", session=who["session"])

    def status(self, trip, who):
        return self.view(trip, who)["me"]["status"]

    def wait_for(self, predicate):
        deadline = time.time() + 2
        while not predicate():
            self.assertLess(time.time(), deadline, "timed out")
            time.sleep(0.05)


class WaitingList(ServiceTest):
    def test_freed_place_passes_on_automatically(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip()
        self.assertEqual(self.act(trip, "signup", ann)[1], {"status": "going"})
        self.assertEqual(self.act(trip, "signup", bob)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.act(trip, "dropout", ann)[0], 200)
        self.assertEqual(self.status(trip, bob), "going")
        self.assertEqual(len(self.mail(bob["email"], "promoted")), 1)

    def test_late_place_is_offered_and_first_to_accept_gets_it(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole"))
        trip = self.trip()
        for who in (ann, bob, cat):
            self.act(trip, "signup", who)
        self.set_time(LATE)
        self.act(trip, "dropout", ann)
        self.assertEqual(self.status(trip, bob), "offered")
        self.assertEqual(len(self.mail(cat["email"], "offer")), 1)
        self.assertEqual(len(self.mail(BOSS, "organiser_notice")), 1)
        self.assertEqual(self.act(trip, "accept", cat)[1], {"status": "going"})
        self.assertEqual(self.act(trip, "accept", bob)[0], 409)

    def test_newcomer_cannot_take_an_offered_place(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole"))
        trip = self.trip()
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.set_time(LATE)
        self.act(trip, "dropout", ann)
        self.assertEqual(self.act(trip, "signup", cat)[1]["status"], "waiting")

    def test_pair_is_skipped_but_stays_first(self):
        ann, bob, cat, dee = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dee D"))
        trip = self.trip(places=2)
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.act(trip, "signup", cat, guest_name="Gus")
        self.act(trip, "signup", dee)
        self.act(trip, "dropout", ann)
        self.assertEqual(self.status(trip, dee), "going")
        self.assertEqual(self.view(trip, cat)["me"],
                         {"status": "waiting", "position": 1, "guest_name": "Gus"})

    def test_guest_refused_when_full_and_booking_kept(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.act(trip, "signup", ann)
        self.assertEqual(self.act(trip, "signup", ann, guest_name="Gus")[0], 409)
        self.assertEqual(self.view(trip, ann)["me"], {"status": "going"})

    def test_reducing_places_removes_nobody_and_removal_frees_places(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole"))
        trip = self.trip(places=2)
        for who in (ann, bob, cat):
            self.act(trip, "signup", who)
        self.ok("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.view(trip, ann)["places_taken"], 2)
        self.ok("DELETE", f"/members/{ann['id']}", session=self.boss)
        self.assertEqual(self.status(trip, cat), "waiting")
        self.ok("DELETE", f"/members/{bob['id']}", session=self.boss)
        self.assertEqual(self.status(trip, cat), "going")
        self.assertEqual(self.call("GET", "/trips", session=ann["session"])[0], 401)


class Reminders(ServiceTest):
    def test_sent_once_at_nine_club_time_even_across_a_restart(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.act(trip, "signup", ann)
        self.set_time("2027-05-18T07:59:00Z")  # 08:59 British Summer Time
        time.sleep(1)
        self.assertEqual(self.mail(kind="reminder"), [])
        self.set_time("2027-05-18T08:00:00Z")
        self.wait_for(lambda: self.mail(ann["email"], "reminder"))
        self.stop()
        self.start()
        time.sleep(1)
        self.assertEqual(len(self.mail(kind="reminder")), 1)

    def test_late_signup_is_reminded_at_once(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.set_time(LATE)
        self.act(trip, "signup", ann)
        self.assertEqual(len(self.mail(ann["email"], "reminder")), 1)

    def test_new_date_means_a_new_reminder(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.act(trip, "signup", ann)
        self.set_time("2027-05-18T09:00:00Z")
        self.wait_for(lambda: self.mail(kind="reminder"))
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-06-20T08:00:00Z"}, self.boss)
        self.set_time("2027-06-18T09:00:00Z")
        self.wait_for(lambda: len(self.mail(kind="reminder")) == 2)


class Privacy(ServiceTest):
    def test_who_sees_what(self):
        ann, mary = self.member("Ann Ash"), self.member("Mary Olsen")
        outsider = self.member("Olive Oak")
        trip = self.trip(places=2)
        self.act(trip, "signup", ann)
        self.act(trip, "signup", mary)
        self.assertEqual(self.view(trip, ann)["going"], ["Mary O."])
        self.assertNotIn("going", self.view(trip, outsider))
        self.assertNotIn("waiting", self.view(trip, ann))
        full = self.ok("GET", f"/trips/{trip}", session=self.boss)
        self.assertEqual(full["going"][1]["phone"], "07700")

    def test_unknown_address_gets_the_same_reply_and_no_mail(self):
        before = len(self.mail())
        self.assertEqual(self.call("POST", "/login/request", {"email": "no@example.org"}),
                         (200, {}))
        self.assertEqual(len(self.mail()), before)

    def test_members_cannot_do_organisers_work(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip()
        self.assertEqual(self.act(trip, "cancel", ann)[0], 403)
        self.assertEqual(self.act(trip, "signup", ann, member_id=bob["id"])[0], 403)
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)


class Trips(ServiceTest):
    config = {"club_contact": "hello@club.example"}

    def test_list_cancel_and_reply_to(self):
        ann = self.member("Ann Ash")
        later = self.trip(starts_at="2027-07-01T08:00:00Z")
        sooner = self.trip()
        self.act(sooner, "signup", ann)
        self.assertEqual(self.mail(ann["email"], "signup")[0]["reply_to"], [BOSS])
        self.ok("PATCH", f"/trips/{sooner}", {"contacts": []}, self.boss)
        self.ok("POST", f"/trips/{sooner}/cancel", session=self.boss)
        self.assertEqual(self.mail(ann["email"], "cancelled")[0]["reply_to"],
                         ["hello@club.example"])
        listed = self.ok("GET", "/trips", session=ann["session"])["trips"]
        self.assertEqual([(t["id"], t["cancelled"]) for t in listed],
                         [(sooner, True), (later, False)])
        self.set_time("2027-06-01T00:00:00Z")
        listed = self.ok("GET", "/trips", session=ann["session"])["trips"]
        self.assertEqual([t["id"] for t in listed], [later])
        listed = self.ok("GET", "/trips?past=true", session=ann["session"])["trips"]
        self.assertEqual(len(listed), 2)
        self.assertEqual(self.act(sooner, "signup", ann)[0], 409)

    def test_bad_input_is_refused(self):
        for body in ({}, {"title": "x", "starts_at": "soon", "places": 1},
                     {"title": "x", "starts_at": START, "places": True}):
            self.assertEqual(self.call("POST", "/trips", body, self.boss)[0], 400, body)


if __name__ == "__main__":
    unittest.main()
