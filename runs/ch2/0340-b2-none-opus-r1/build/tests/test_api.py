"""End-to-end tests: start server.py and talk to it over HTTP.

Run with:  python3 -m unittest discover tests
"""

import glob
import json
import os
import re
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
ORGANISER = "chair@example.org"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.data_dir = tempfile.mkdtemp()
        self.set_clock("2027-04-01T09:00:00Z")
        self.start()
        self.org = self.login(ORGANISER)

    def tearDown(self):
        self.stop()
        shutil.rmtree(self.data_dir, ignore_errors=True)

    def start(self):
        self.port = free_port()
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data_dir, ORGANISER_EMAIL=ORGANISER)
        self.proc = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        self.proc.terminate()
        self.proc.wait(5)

    # --- helpers ---

    def set_clock(self, when):
        with open(os.path.join(self.data_dir, "now.txt"), "w") as f:
            f.write(when)

    def call(self, method, path, body=None, session=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if session:
            req.add_header("Authorization", "Bearer " + session)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def mail(self, to=None, kind=None):
        out = []
        for path in sorted(glob.glob(os.path.join(self.data_dir, "outbox", "*.json"))):
            with open(path) as f:
                m = json.load(f)
            if (to is None or m["to"] == to) and (kind is None or m["kind"] == kind):
                out.append(m)
        return out

    def login(self, email):
        status, _ = self.call("POST", "/login/request", {"email": email})
        self.assertEqual(status, 200)
        body = self.mail(email, "login")[-1]["body"]
        token = re.search(r"https://club\.example/login\?token=([\w-]+)", body).group(1)
        status, reply = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200, reply)
        return reply["session"]

    def add_member(self, email, name="Walker", organiser=False):
        status, reply = self.call("POST", "/members", {"email": email, "name": name, "phone": "0123",
                                                      "organiser": organiser}, self.org)
        self.assertEqual(status, 201, reply)
        return reply["id"], self.login(email)

    def new_trip(self, places=2, starts_at="2027-05-01T08:00:00Z"):
        status, reply = self.call("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                                    "places": places}, self.org)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def wait_for(self, check, seconds=3):
        deadline = time.time() + seconds
        while time.time() < deadline:
            if check():
                return True
            time.sleep(0.1)
        return False

    # --- tests ---

    def test_login_link_is_single_use(self):
        self.call("POST", "/login/request", {"email": ORGANISER})
        token = re.search(r"token=([\w-]+)", self.mail(ORGANISER, "login")[-1]["body"]).group(1)
        status, reply = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200)
        self.assertTrue(reply["organiser"])
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)

    def test_unknown_email_gets_no_mail(self):
        self.assertEqual(self.call("POST", "/login/request", {"email": "nobody@example.org"})[0], 200)
        self.assertEqual(self.mail("nobody@example.org"), [])

    def test_auth_required_and_organiser_only(self):
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertEqual(self.call("GET", "/trips", session="nonsense")[0], 401)
        _, member = self.add_member("a@example.org")
        self.assertEqual(self.call("POST", "/trips", {"title": "x", "starts_at": "2027-05-01T08:00:00Z",
                                                    "places": 1}, member)[0], 403)

    def test_signup_waiting_list_and_promotion(self):
        trip = self.new_trip(places=1)
        a_id, a = self.add_member("a@example.org", "Ann")
        b_id, b = self.add_member("b@example.org", "Bob")
        c_id, c = self.add_member("c@example.org", "Cat")
        self.assertEqual(self.call("POST", "/trips/%d/signup" % trip, {}, a)[1], {"status": "going"})
        self.assertEqual(self.call("POST", "/trips/%d/signup" % trip, {}, b)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.call("POST", "/trips/%d/signup" % trip, {}, c)[1], {"status": "waiting", "position": 2})

        status, detail = self.call("GET", "/trips/%d" % trip, session=self.org)
        self.assertEqual(detail["places_taken"], 1)
        self.assertEqual([p["member_id"] for p in detail["going"]], [a_id])
        self.assertEqual([p["member_id"] for p in detail["waiting"]], [b_id, c_id])
        self.assertEqual(detail["going"][0], {"member_id": a_id, "name": "Ann", "phone": "0123"})

        _, plain = self.call("GET", "/trips/%d" % trip, session=a)
        self.assertNotIn("going", plain)

        self.assertEqual(self.call("POST", "/trips/%d/dropout" % trip, {}, a)[0], 200)
        _, detail = self.call("GET", "/trips/%d" % trip, session=self.org)
        self.assertEqual([p["member_id"] for p in detail["going"]], [b_id])
        self.assertEqual([p["member_id"] for p in detail["waiting"]], [c_id])
        self.assertEqual(len(self.mail("b@example.org", "promoted")), 1)

    def test_more_places_promotes_fewer_places_refused(self):
        trip = self.new_trip(places=1)
        _, a = self.add_member("a@example.org")
        b_id, b = self.add_member("b@example.org")
        self.call("POST", "/trips/%d/signup" % trip, {}, a)
        self.call("POST", "/trips/%d/signup" % trip, {}, b)
        self.assertEqual(self.call("PATCH", "/trips/%d" % trip, {"places": 2}, self.org)[0], 200)
        _, detail = self.call("GET", "/trips/%d" % trip, session=self.org)
        self.assertEqual(len(detail["going"]), 2)
        self.assertEqual(self.call("PATCH", "/trips/%d" % trip, {"places": 1}, self.org)[0], 409)

    def test_cancel_notifies_everyone(self):
        trip = self.new_trip(places=1)
        _, a = self.add_member("a@example.org")
        _, b = self.add_member("b@example.org")
        self.call("POST", "/trips/%d/signup" % trip, {}, a)
        self.call("POST", "/trips/%d/signup" % trip, {}, b)
        self.assertEqual(self.call("POST", "/trips/%d/cancel" % trip, {}, self.org)[0], 200)
        self.assertEqual(len(self.mail("a@example.org", "cancelled")), 1)
        self.assertEqual(len(self.mail("b@example.org", "cancelled")), 1)
        self.assertEqual(self.call("POST", "/trips/%d/signup" % trip, {}, a)[0], 409)

    def test_reminder_sent_on_time_without_requests(self):
        trip = self.new_trip(places=1, starts_at="2027-05-01T08:00:00Z")
        _, a = self.add_member("a@example.org")
        _, b = self.add_member("b@example.org")
        self.call("POST", "/trips/%d/signup" % trip, {}, a)
        self.call("POST", "/trips/%d/signup" % trip, {}, b)
        self.set_clock("2027-04-30T07:59:00Z")
        time.sleep(1.2)
        self.assertEqual(self.mail(kind="reminder"), [])
        self.set_clock("2027-04-30T08:00:00Z")
        self.assertTrue(self.wait_for(lambda: self.mail("a@example.org", "reminder"), 2))
        self.assertEqual(self.mail("b@example.org", "reminder"), [])  # waiting, no place
        time.sleep(1)
        self.assertEqual(len(self.mail("a@example.org", "reminder")), 1)

    def test_removed_member_loses_place_and_session(self):
        trip = self.new_trip(places=1)
        a_id, a = self.add_member("a@example.org")
        b_id, b = self.add_member("b@example.org")
        self.call("POST", "/trips/%d/signup" % trip, {}, a)
        self.call("POST", "/trips/%d/signup" % trip, {}, b)
        self.assertEqual(self.call("DELETE", "/members/%d" % a_id, session=self.org)[0], 200)
        self.assertEqual(self.call("GET", "/trips", session=a)[0], 401)
        _, detail = self.call("GET", "/trips/%d" % trip, session=self.org)
        self.assertEqual([p["member_id"] for p in detail["going"]], [b_id])

    def test_last_organiser_cannot_be_removed(self):
        _, me = self.call("GET", "/me", session=self.org)
        self.assertEqual(self.call("DELETE", "/members/%d" % me["id"], session=self.org)[0], 409)

    def test_validation(self):
        self.assertEqual(self.call("POST", "/trips", {"title": "x", "starts_at": "soon", "places": 1}, self.org)[0], 400)
        self.assertEqual(self.call("POST", "/trips", {"title": "x", "starts_at": "2020-01-01T00:00:00Z",
                                                    "places": 1}, self.org)[0], 400)
        self.assertEqual(self.call("POST", "/trips", {"title": "x", "starts_at": "2027-05-01T08:00:00Z",
                                                    "places": 0}, self.org)[0], 400)
        self.add_member("a@example.org")
        self.assertEqual(self.call("POST", "/members", {"email": "A@example.org", "name": "x"}, self.org)[0], 409)
        self.assertEqual(self.call("GET", "/trips/999", session=self.org)[0], 404)

    def test_data_survives_restart(self):
        trip = self.new_trip()
        self.stop()
        self.start()
        status, reply = self.call("GET", "/trips/%d" % trip, session=self.org)
        self.assertEqual(status, 200)
        self.assertEqual(reply["starts_at"], "2027-05-01T08:00:00Z")


if __name__ == "__main__":
    unittest.main()
