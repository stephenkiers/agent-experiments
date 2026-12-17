"""End-to-end tests: start server.py and talk to it over HTTP.

Run with: python3 -m unittest discover tests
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
ORGANISER = "olive@example.org"
START = "2027-05-01T08:00:00Z"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        self.data.mkdir()
        self.set_time("2027-04-01T12:00:00Z")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.start()
        self.admin = self.login(ORGANISER)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data),
                   ORGANISER_EMAIL=ORGANISER)
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                        stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop, self.process)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self, process):
        process.terminate()
        process.wait(timeout=10)

    def set_time(self, text):
        temporary = self.data / "now.tmp"
        temporary.write_text(text)
        temporary.replace(self.data / "now.txt")

    def call(self, method, path, body=None, session=None, raw=None):
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method)
        request.data = raw if raw is not None else (
            None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def mail(self, kind=None, to=None):
        messages = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").iterdir())]
        return [m for m in messages
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def token(self, email):
        self.call("POST", "/login/request", {"email": email})
        return self.mail("login", email)[-1]["body"].split("?token=")[1].split()[0]

    def login(self, email):
        status, reply = self.call("POST", "/login", {"token": self.token(email)})
        self.assertEqual(status, 200)
        return reply["session"]

    def member(self, name):
        email = f"{name}@example.org"
        status, reply = self.call("POST", "/members", {
            "email": email, "name": name, "phone": "0123", "organiser": False}, self.admin)
        self.assertEqual(status, 201)
        return {"id": reply["id"], "email": email, "session": self.login(email)}

    def trip(self, places=1, starts_at=START):
        status, reply = self.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": starts_at, "places": places}, self.admin)
        self.assertEqual(status, 201)
        return reply["id"]

    def sign_up(self, trip, member):
        return self.call("POST", f"/trips/{trip}/signup", {}, member["session"])

    def names(self, trip):
        reply = self.call("GET", f"/trips/{trip}", session=self.admin)[1]
        return ([p["name"] for p in reply["going"]], [p["name"] for p in reply["waiting"]])

    def wait_for_mail(self, kind, count):
        deadline = time.monotonic() + 2
        while len(self.mail(kind)) < count and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.mail(kind)), count)

    def test_login_links_work_once_and_expire(self):
        token = self.token(ORGANISER)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 200)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)
        token = self.token(ORGANISER)
        self.set_time("2027-04-01T13:00:00Z")
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)

    def test_unknown_address_gets_no_mail_and_links_are_limited(self):
        before = len(self.mail())
        self.assertEqual(self.call("POST", "/login/request", {"email": "x@example.org"})[0], 200)
        self.assertEqual(len(self.mail()), before)
        for _ in range(8):
            self.call("POST", "/login/request", {"email": ORGANISER.upper()})
        self.assertEqual(len(self.mail()), before + 5)

    def test_waiting_list_and_promotion(self):
        ann, bob, cat = self.member("ann"), self.member("bob"), self.member("cat")
        trip = self.trip()
        self.assertEqual(self.sign_up(trip, ann), (200, {"status": "going"}))
        self.assertEqual(self.sign_up(trip, bob), (200, {"status": "waiting", "position": 1}))
        self.assertEqual(self.sign_up(trip, cat), (200, {"status": "waiting", "position": 2}))
        self.assertEqual(self.sign_up(trip, bob), (200, {"status": "waiting", "position": 1}))
        self.assertEqual(len(self.mail("signup")), 3)
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {}, ann["session"])[0], 200)
        self.assertEqual(self.names(trip), (["bob"], ["cat"]))
        self.assertEqual([m["to"] for m in self.mail("promoted")], [bob["email"]])
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {}, ann["session"])[0], 409)

    def test_changing_places_moves_people_and_tells_only_them(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.sign_up(trip, ann)
        self.sign_up(trip, bob)
        self.call("PATCH", f"/trips/{trip}", {"places": 2}, self.admin)
        self.assertEqual(self.names(trip), (["ann", "bob"], []))
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.admin)
        self.assertEqual(self.names(trip), (["ann"], ["bob"]))
        self.assertEqual([m["to"] for m in self.mail("trip-changed")], [bob["email"]] * 2)

    def test_cancelling_tells_everyone_and_closes_the_trip(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.sign_up(trip, ann)
        self.sign_up(trip, bob)
        self.assertEqual(self.call("POST", f"/trips/{trip}/cancel", session=self.admin)[0], 200)
        self.assertEqual(len(self.mail("trip-cancelled")), 2)
        self.assertEqual(self.sign_up(trip, ann)[0], 409)
        self.set_time("2027-04-30T09:00:00Z")
        time.sleep(1.2)
        self.assertEqual(self.mail("reminder"), [])

    def test_reminders(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.sign_up(trip, ann)
        self.sign_up(trip, bob)
        self.set_time("2027-04-30T07:59:59Z")
        time.sleep(1.2)
        self.assertEqual(self.mail("reminder"), [])
        self.set_time("2027-04-30T08:00:00Z")
        self.wait_for_mail("reminder", 1)
        # A restart does not send it again.
        self.stop(self.process)
        self.start()
        time.sleep(1.2)
        self.assertEqual(len(self.mail("reminder")), 1)
        # A late promotion is reminded, and so is everyone after a new time.
        self.call("POST", f"/trips/{trip}/dropout", {}, ann["session"])
        self.wait_for_mail("reminder", 2)
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-04-30T10:00:00Z"}, self.admin)
        self.wait_for_mail("reminder", 3)

    def test_removing_a_member(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.sign_up(trip, ann)
        self.sign_up(trip, bob)
        self.assertEqual(self.call("DELETE", f"/members/{ann['id']}", session=self.admin)[0], 200)
        self.assertEqual(self.names(trip), (["bob"], []))
        self.assertEqual(len(self.mail("promoted")), 1)
        self.assertEqual(self.call("GET", "/trips", session=ann["session"])[0], 401)
        self.assertNotEqual(self.member("ann")["id"], ann["id"])

    def test_last_organiser_cannot_be_removed(self):
        me = self.call("GET", "/members", session=self.admin)[1]["members"][0]["id"]
        self.assertEqual(self.call("DELETE", f"/members/{me}", session=self.admin)[0], 409)

    def test_permissions_and_private_details(self):
        ann = self.member("ann")
        trip = self.trip()
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertEqual(self.call("POST", "/trips", {}, ann["session"])[0], 403)
        self.assertNotIn("going", self.call("GET", f"/trips/{trip}", session=ann["session"])[1])
        self.assertEqual(self.call("POST", "/logout", session=ann["session"])[0], 200)
        self.assertEqual(self.call("GET", "/trips", session=ann["session"])[0], 401)

    def test_bad_requests_are_refused_with_json(self):
        good = {"title": "Walk", "starts_at": START, "places": 3}
        for change in ({"places": 0}, {"places": True}, {"places": "3"}, {"title": " "},
                       {"title": "a\nb"}, {"starts_at": "tomorrow"}, {"starts_at": "2027-05-01"},
                       {"starts_at": "2020-01-01T00:00:00Z"}):
            with self.subTest(change):
                self.assertEqual(self.call("POST", "/trips", {**good, **change}, self.admin)[0], 400)
        for raw in (b"{", b"[]", b"\xff", b"[" * 50000):
            self.assertEqual(self.call("POST", "/trips", session=self.admin, raw=raw)[0], 400)
        self.assertEqual(self.call("GET", "/trips/999", session=self.admin)[0], 404)
        self.assertEqual(self.call("GET", "/trips/" + "9" * 30, session=self.admin)[0], 404)
        self.assertEqual(self.call("PUT", "/trips", session=self.admin)[0], 405)
        self.assertEqual(self.call("OPTIONS", "/trips")[0], 501)

    def test_simultaneous_sign_ups_do_not_overbook(self):
        members = [self.member(f"m{n}") for n in range(12)]
        trip = self.trip(places=5)
        with ThreadPoolExecutor(12) as pool:
            replies = list(pool.map(lambda m: self.sign_up(trip, m)[1], members))
        self.assertEqual(sum(r["status"] == "going" for r in replies), 5)
        self.assertEqual(sorted(r["position"] for r in replies if "position" in r),
                         list(range(1, 8)))


if __name__ == "__main__":
    unittest.main()
