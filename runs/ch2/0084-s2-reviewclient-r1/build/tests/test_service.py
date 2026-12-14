"""End-to-end tests: start the real server and drive it over HTTP.

    ./check.sh          # or just the tests: python3 -m unittest discover tests
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = "2027-05-10T08:00:00Z"   # a Monday; 09:00 in London


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.clock("2027-05-01T12:00:00Z")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.server = None
        self.start()
        self.boss = self.login("boss@example.org")

    def tearDown(self):
        self.stop()
        shutil.rmtree(self.data)

    def start(self, **env):
        self.server = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, stderr=subprocess.DEVNULL,
            env=dict(os.environ, PORT=str(self.port), DATA_DIR=self.data,
                     ORGANISER_EMAIL="boss@example.org", **env))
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

    def clock(self, now):
        with open(os.path.join(self.data, "now.txt"), "w") as f:
            f.write(now)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {session}"} if session else {})
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def ok(self, *args):
        status, reply = self.call(*args)
        self.assertLess(status, 300, reply)
        return reply

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            with open(os.path.join(folder, name)) as f:
                message = json.load(f)
            if (kind is None or message["kind"] == kind) and (to is None or message["to"] == to):
                found.append(message)
        return found

    def login(self, email):
        before = {m["body"] for m in self.mail("login", email)}
        self.ok("POST", "/login/request", {"email": email})
        body, = [m["body"] for m in self.mail("login", email) if m["body"] not in before]
        token = body.split("token=")[1].split()[0]
        return self.ok("POST", "/login", {"token": token})["session"]

    def member(self, name, organiser=False):
        email = name.split()[0].lower() + "@example.org"
        new = self.ok("POST", "/members", {"email": email, "name": name, "phone": "07000 1",
                                           "organiser": organiser}, self.boss)
        session = self.login(email)
        return {"id": new["id"], "email": email, "session": session}

    def trip(self, places=1, starts_at=START):
        return self.ok("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                          "places": places}, self.boss)["id"]

    def act(self, what, trip, member, **body):
        return self.call("POST", f"/trips/{trip}/{what}", body, member["session"])

    def show(self, trip, session=None):
        return self.ok("GET", f"/trips/{trip}", None, session or self.boss)


class Booking(ServiceTest):
    def test_waiting_list_moves_up_and_emails(self):
        a, b = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip()
        self.assertEqual(self.act("signup", trip, a)[1], {"status": "going"})
        self.assertEqual(self.act("signup", trip, b)[1], {"status": "waiting", "position": 1})
        self.act("dropout", trip, a)
        self.assertEqual([p["member_id"] for p in self.show(trip)["going"]], [b["id"]])
        promoted, = self.mail("promoted", b["email"])
        self.assertEqual(promoted["reply_to"], ["boss@example.org"])

    def test_late_window_needs_accept(self):
        a, b, c = self.member("Ann Ash"), self.member("Bob Birch"), self.member("Cat Cole")
        trip = self.trip()
        for who in (a, b):
            self.act("signup", trip, who)
        self.clock("2027-05-09T12:00:00Z")
        self.act("dropout", trip, a)
        self.assertEqual(self.show(trip)["places_taken"], 0)
        self.assertEqual(len(self.mail("place_free", b["email"])), 1)
        self.assertEqual(self.act("signup", trip, c)[1], {"status": "waiting", "position": 2})
        self.assertEqual(self.act("accept", trip, b)[1], {"status": "going"})
        self.assertEqual(self.act("accept", trip, c)[0], 409)

    def test_pair_is_passed_over_but_keeps_its_turn(self):
        a, b, c, d = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D"))
        trip = self.trip(places=2)
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.assertEqual(self.act("signup", trip, c, guest_name="Gus")[1]["position"], 1)
        self.assertEqual(self.act("signup", trip, d)[1]["position"], 2)
        self.assertEqual(self.act("signup", trip, b, guest_name="Hal")[0], 409)
        self.act("dropout", trip, a)
        self.assertEqual([p["name"] for p in self.show(trip)["going"]], ["Bob B", "Dan D"])
        self.assertEqual([p["name"] for p in self.show(trip)["waiting"]], ["Cat C"])

    def test_who_sees_what(self):
        a, b = self.member("Mary Oak"), self.member("Bob Birch")
        trip = self.trip()
        self.act("signup", trip, a)
        self.assertNotIn("going", self.show(trip, b["session"]))
        self.ok("PATCH", f"/trips/{trip}", {"places": 2}, self.boss)
        self.act("signup", trip, b)
        self.assertEqual(self.show(trip, b["session"])["going"], [{"name": "Mary O."}])

    def test_organiser_acts_for_member_and_it_is_logged(self):
        a = self.member("Ann Ash")
        trip = self.trip()
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": a["id"]}, self.boss)
        self.assertIn("organiser", self.mail("signed_up", a["email"])[0]["body"])
        entry = self.ok("GET", f"/log?member_id={a['id']}", None, self.boss)["log"][-1]
        self.assertEqual((entry["action"], entry["actor_name"]), ("signed_up", "Organiser"))

    def test_nothing_after_start(self):
        a = self.member("Ann Ash")
        trip = self.trip()
        self.clock(START)
        status, reply = self.act("signup", trip, a)
        self.assertEqual(status, 409)
        self.assertIn("started", reply["error"])

    def test_removed_member_frees_place_silently(self):
        a, b = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip()
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        count = len(self.mail(to=a["email"]))
        self.ok("DELETE", f"/members/{a['id']}", None, self.boss)
        self.assertEqual([p["member_id"] for p in self.show(trip)["going"]], [b["id"]])
        self.assertEqual(len(self.mail(to=a["email"])), count)
        self.assertEqual(self.call("GET", "/trips", None, a["session"])[0], 401)


class TimeAndMail(ServiceTest):
    def test_reminder_once_on_time_even_across_restart(self):
        a, b = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(places=2)
        self.act("signup", trip, a)
        self.clock("2027-05-08T07:59:00Z")   # 08:59 in London
        time.sleep(1)
        self.assertEqual(self.mail("reminder"), [])
        self.stop()
        self.clock("2027-05-08T08:00:00Z")
        self.start()
        time.sleep(1)
        self.assertEqual(len(self.mail("reminder", a["email"])), 1)
        self.act("signup", trip, b)          # late sign-up: reminded at once
        self.assertEqual(len(self.mail("reminder", b["email"])), 1)
        self.stop()
        self.start()
        time.sleep(1)
        self.assertEqual(len(self.mail("reminder")), 2)
        self.assertIn("09:00", self.mail("reminder")[0]["body"])

    def test_login_links_are_limited_and_private(self):
        replies = [self.call("POST", "/login/request", {"email": " BOSS@example.org"})
                   for _ in range(4)]
        replies.append(self.call("POST", "/login/request", {"email": "who@example.org"}))
        self.assertEqual(len({json.dumps(r) for r in replies}), 1)
        self.assertEqual(len(self.mail("login")), 3)   # one was used in setUp

    def test_failed_mail_does_not_lose_the_sign_up(self):
        a = self.member("Ann Ash")
        trip = self.trip()
        os.rename(os.path.join(self.data, "outbox"), os.path.join(self.data, "old"))
        open(os.path.join(self.data, "outbox"), "w").close()   # outbox cannot be written
        self.assertEqual(self.act("signup", trip, a)[0], 200)
        failures = self.ok("GET", "/mail/failures", None, self.boss)["failures"]
        self.assertEqual(failures[0]["to"], a["email"])
        os.remove(os.path.join(self.data, "outbox"))
        self.clock("2027-05-01T12:05:00Z")
        time.sleep(1)
        self.assertEqual(len(self.mail("signed_up", a["email"])), 1)


if __name__ == "__main__":
    unittest.main()
