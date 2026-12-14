"""End-to-end tests of the service: HTTP requests, the background threads, the outbox.

    python3 -m unittest discover tests

Requests go to the real request handler over an in-process socket pair, so no network port is needed.
"""
import http.client
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from club import api, templates  # noqa: E402
from club.app import App  # noqa: E402

BOSS = "boss@club.example"


class ServiceTest(unittest.TestCase):
    config = {}

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.data = os.path.join(self.tmp, "data")
        os.makedirs(self.data)
        if self.config:
            self.write("config.json", json.dumps(self.config))
        self.clock("2027-04-01T12:00:00Z")
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.login(BOSS)

    def write(self, name, text):
        with open(os.path.join(self.data, name), "w") as f:
            f.write(text)

    def clock(self, when):
        self.write("now.txt.new", when)
        os.replace(os.path.join(self.data, "now.txt.new"), os.path.join(self.data, "now.txt"))

    def start(self, sender=""):
        self.app = App(self.data, sender)
        self.app.add_first_organiser(BOSS)
        api.Handler.app = self.app
        self.stopping = self.app.start_background()

    def stop(self):
        self.stopping.set()
        for thread in self.app.threads:
            thread.join()
        self.app.db.conn.close()

    def call(self, method, path, body=None, session=None):
        client, server = socket.socketpair()
        handler = threading.Thread(target=lambda: (api.Handler(server, ("test", 0), None), server.close()))
        handler.start()
        connection = http.client.HTTPConnection("test")
        connection.sock = client
        headers = {"Authorization": f"Bearer {session}"} if session else {}
        connection.request(method, path, None if body is None else json.dumps(body), headers)
        response = connection.getresponse()
        result = response.status, json.loads(response.read())
        handler.join()
        client.close()
        return result

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session or getattr(self, "boss", None))
        self.assertIn(status, (200, 201), reply)
        return reply

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        messages = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name)) as f:
                messages.append(json.load(f))
        return [m for m in messages if kind in (None, m["kind"]) and to in (None, m["to"])]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = re.search(r"token=(\S+)", self.mail("login", email)[-1]["body"]).group(1)
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def member(self, name, phone="0700"):
        email = name.split()[0].lower() + "@x.example"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "phone": phone})["id"]
        return member_id, self.login(email), email

    def trip(self, places, starts="2027-05-01T08:00:00Z"):
        return self.ok("POST", "/trips", {"title": "Hill walk", "starts_at": starts, "places": places})["id"]

    def signup(self, trip, who, **body):
        return self.ok("POST", f"/trips/{trip}/signup", body, who[1])

    def view(self, trip, session=None):
        return self.ok("GET", f"/trips/{trip}", session=session)


class Bookings(ServiceTest):
    def test_waiting_pair_is_passed_over_then_moves_up(self):
        a, b, c, d = (self.member(n) for n in ("Ann Able", "Bob Best", "Cat Cole", "Dan Dune"))
        trip = self.trip(2)
        self.signup(trip, a)
        self.signup(trip, b)
        self.assertEqual({"status": "waiting", "position": 1}, self.signup(trip, c, guest_name="Gus"))
        self.signup(trip, d)
        self.ok("POST", f"/trips/{trip}/dropout", {}, a[1])
        self.assertEqual("going", self.view(trip, d[1])["me"]["status"])
        self.assertEqual({"status": "waiting", "position": 1}, self.view(trip, c[1])["me"])
        self.assertEqual({"status": "none"}, self.ok("POST", f"/trips/{trip}/dropout", {}, a[1]))
        self.assertNotIn("going", self.view(trip, a[1]))
        self.assertEqual([{"name": "Bob B."}, {"name": "Dan D."}], self.view(trip, b[1])["going"])
        self.ok("PATCH", f"/trips/{trip}", {"places": 4})
        self.assertEqual(4, self.view(trip)["places_taken"])
        self.assertIn({"name": "Cat C. + guest"}, self.view(trip, b[1])["going"])

    def test_late_window_offers_and_pair_accepts_alone(self):
        a, b, c = (self.member(n) for n in ("Ann Able", "Bob Best", "Cat Cole"))
        trip = self.trip(1)
        self.signup(trip, a)
        self.signup(trip, b, guest_name="Gus")
        self.signup(trip, c)
        self.clock("2027-04-30T10:00:00Z")
        self.ok("POST", f"/trips/{trip}/dropout", {}, a[1])
        self.assertEqual(2, len(self.mail("offer")))
        self.assertEqual(1, len(self.mail("late_dropout", BOSS)))
        self.assertEqual({"status": "offered"}, self.view(trip, b[1])["me"])
        self.assertEqual({"status": "going"}, self.ok("POST", f"/trips/{trip}/accept", {}, b[1]))
        self.assertIsNone(self.view(trip, b[1])["my_guest_name"])
        status, reply = self.call("POST", f"/trips/{trip}/accept", {}, c[1])
        self.assertEqual((409, "no_place_free"), (status, reply["error"]))
        actions = [e["action"] for e in self.ok("GET", "/log")["log"]]
        self.assertIn("accepted", actions)

    def test_reminders_once_even_across_restart_and_again_after_a_move(self):
        a = self.member("Ann Able")
        trip = self.trip(3)
        self.signup(trip, a)
        self.stop()
        self.clock("2027-04-29T08:00:00Z")  # 09:00 in London
        self.start()
        time.sleep(1)
        self.stop()
        self.start()
        time.sleep(1)
        self.assertEqual(1, len(self.mail("reminder", a[2])))
        self.assertIn("Saturday 1 May 2027 at 09:00", self.mail("reminder")[0]["body"])
        self.assertEqual([BOSS], self.mail("reminder")[0]["reply_to"])
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-08T08:00:00Z"})
        self.clock("2027-05-06T08:00:00Z")
        time.sleep(1)
        self.assertEqual(2, len(self.mail("reminder", a[2])))
        self.clock("2027-05-08T08:00:00Z")
        status, reply = self.call("POST", f"/trips/{trip}/dropout", {}, a[1])
        self.assertEqual("trip_started", reply["error"])

    def test_cancel(self):
        a = self.member("Ann Able")
        trip = self.trip(3)
        self.signup(trip, a)
        self.ok("POST", f"/trips/{trip}/cancel")
        self.ok("POST", f"/trips/{trip}/cancel")
        self.assertEqual(1, len(self.mail("cancelled")))
        self.assertTrue(self.ok("GET", "/trips")["trips"][0]["cancelled"])


class Members(ServiceTest):
    def test_removal_reactivation_and_last_organiser(self):
        a, b = self.member("Ann Able"), self.member("Bob Best")
        trip = self.trip(1)
        self.signup(trip, a)
        self.signup(trip, b)
        before = len(self.mail(to=a[2]))
        self.ok("DELETE", f"/members/{a[0]}")
        self.assertEqual(before, len(self.mail(to=a[2])))
        self.assertEqual(401, self.call("GET", "/trips", session=a[1])[0])
        self.assertEqual("going", self.view(trip, b[1])["me"]["status"])
        again = self.ok("POST", "/members", {"email": " ANN@x.example ", "name": "Ann A"})["id"]
        self.assertEqual(a[0], again)
        self.assertEqual(409, self.call("POST", "/members", {"email": a[2], "name": "A"}, self.boss)[0])
        self.assertEqual(409, self.call("DELETE", "/members/1", session=self.boss)[0])
        self.assertEqual(403, self.call("GET", "/log", session=b[1])[0])
        self.assertEqual(403, self.call("POST", f"/trips/{trip}/dropout", {"member_id": 1}, b[1])[0])

    def test_login_links_are_limited_and_reply_is_the_same(self):
        for _ in range(5):
            self.assertEqual((200, {}), self.call("POST", "/login/request", {"email": BOSS}))
        self.assertEqual((200, {}), self.call("POST", "/login/request", {"email": "who@x.example"}))
        self.assertEqual(3, len(self.mail("login")))

    def test_every_template_is_valid(self):
        for kind in templates.PLACEHOLDERS:
            templates._read(templates.CLUB_DIR, kind)
            templates._read(templates.ORIGINAL_DIR, kind)

    def test_broken_template_falls_back(self):
        with open(os.path.join(self.tmp, "login.txt"), "w") as f:
            f.write("Subject: Hi\n\nThe link has been deleted.\n")
        with mock.patch.object(templates, "CLUB_DIR", self.tmp), self.assertLogs(level="WARNING"):
            self.login(BOSS)


class BrokenMail(ServiceTest):
    def test_failures_are_listed_and_retried(self):
        with open(os.path.join(self.tmp, "bad_mail.py"), "w") as f:
            f.write("def send(message):\n    raise OSError('down')\n")
        self.stop()
        with mock.patch.object(sys, "path", [self.tmp] + sys.path), self.assertLogs(level="ERROR"):
            self.start("bad_mail")
            self.ok("POST", "/members", {"email": "y@x.example", "name": "Y"})
            time.sleep(0.5)
            failure = self.ok("GET", "/mail/failures")["failures"][0]
            self.assertEqual(("y@x.example", 1, True),
                             (failure["to"], failure["attempts"], failure["retrying"]))
            self.clock("2027-04-02T13:00:00Z")
            time.sleep(1)
            self.assertFalse(self.ok("GET", "/mail/failures")["failures"][0]["retrying"])


if __name__ == "__main__":
    unittest.main()
