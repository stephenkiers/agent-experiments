"""End-to-end tests: run the real server and talk to it as a client would.

    python3 -m unittest discover tests
"""
import glob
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@example.org"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = os.path.join(temp.name, "data")
        self.port = free_port()
        self.start()
        self.set_time("2027-04-01T00:00:00Z")
        self.boss = self.log_in(BOSS)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data_dir,
                   ORGANISER_EMAIL=BOSS)
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT,
                                        env=env, stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop, self.process)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    @staticmethod
    def stop(process):
        process.terminate()
        process.wait(5)

    # helpers

    def set_time(self, value):
        with open(os.path.join(self.data_dir, "now.txt"), "w") as handle:
            handle.write(value)

    def call(self, method, path, body=None, session=None, raw=None):
        data = raw if raw is not None else (
            None if body is None else json.dumps(body).encode())
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=data, method=method)
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def mail(self, to, kind):
        found = []
        for path in glob.glob(os.path.join(self.data_dir, "outbox", "*.json")):
            with open(path) as handle:
                message = json.load(handle)
            if (message["to"], message["kind"]) == (to, kind):
                found.append(message)
        return found

    def log_in(self, email):
        before = {m["body"] for m in self.mail(email, "login")}
        self.call("POST", "/login/request", {"email": email})
        (new,) = [m for m in self.mail(email, "login") if m["body"] not in before]
        token = new["body"].split("token=")[1].split()[0]
        status, reply = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)
        return reply["session"]

    def member(self, name):
        status, reply = self.call("POST", "/members", {
            "email": f"{name}@example.org", "name": name, "phone": "0123"}, self.boss)
        self.assertEqual(status, 201)
        return reply["id"], self.log_in(f"{name}@example.org")

    def trip(self, places=1, starts_at="2027-05-01T08:00:00Z"):
        status, reply = self.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": starts_at, "places": places}, self.boss)
        self.assertEqual(status, 201)
        return reply["id"]

    def sign_up(self, trip, session):
        return self.call("POST", f"/trips/{trip}/signup", {}, session)[1]

    def names(self, trip):
        reply = self.call("GET", f"/trips/{trip}", session=self.boss)[1]
        return ([p["name"] for p in reply["going"]], [p["name"] for p in reply["waiting"]])

    def wait_for_mail(self, to, kind, count):
        deadline = time.time() + 2
        while len(self.mail(to, kind)) < count and time.time() < deadline:
            time.sleep(0.05)
        time.sleep(0.7)  # long enough for an unwanted duplicate to appear
        self.assertEqual(len(self.mail(to, kind)), count)

    # tests

    def test_waiting_list_and_promotion_on_dropout(self):
        (_, ann), (_, bob), (_, cat) = map(self.member, ["ann", "bob", "cat"])
        trip = self.trip()
        self.assertEqual(self.sign_up(trip, ann), {"status": "going"})
        self.assertEqual(self.sign_up(trip, bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.sign_up(trip, cat), {"status": "waiting", "position": 2})
        self.assertEqual(self.sign_up(trip, cat), {"status": "waiting", "position": 2})
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {}, ann)[0], 200)
        self.assertEqual(self.names(trip), (["bob"], ["cat"]))
        self.assertEqual(len(self.mail("bob@example.org", "going")), 1)
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {}, ann)[0], 409)

    def test_changing_places_moves_people(self):
        (_, ann), (_, bob) = map(self.member, ["ann", "bob"])
        trip = self.trip(places=2)
        self.sign_up(trip, ann)
        self.sign_up(trip, bob)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.names(trip), (["ann"], ["bob"]))
        self.assertEqual(len(self.mail("bob@example.org", "waiting")), 1)
        self.call("PATCH", f"/trips/{trip}", {"places": 2}, self.boss)
        self.assertEqual(self.names(trip), (["ann", "bob"], []))
        self.assertEqual(len(self.mail("bob@example.org", "going")), 2)
        self.assertEqual(self.mail("ann@example.org", "changed"), [])

    def test_removing_a_member_frees_their_place_and_session(self):
        (ann_id, ann), (_, bob) = map(self.member, ["ann", "bob"])
        trip = self.trip()
        self.sign_up(trip, ann)
        self.sign_up(trip, bob)
        self.assertEqual(self.call("DELETE", f"/members/{ann_id}", session=self.boss)[0], 200)
        self.assertEqual(self.names(trip), (["bob"], []))
        self.assertEqual(self.call("GET", "/trips", session=ann)[0], 401)

    def test_last_organiser_cannot_be_removed(self):
        reply = self.call("GET", "/members", session=self.boss)[1]
        boss_id = reply["members"][0]["id"]
        self.assertEqual(self.call("DELETE", f"/members/{boss_id}", session=self.boss)[0], 409)
        self.assertEqual(self.call("GET", "/members", session=self.boss)[0], 200)

    def test_reminders(self):
        (_, ann), (_, bob) = map(self.member, ["ann", "bob"])
        trip = self.trip()
        self.sign_up(trip, ann)
        self.sign_up(trip, bob)
        self.set_time("2027-04-29T08:00:00Z")
        self.wait_for_mail("ann@example.org", "reminder", 0)
        self.set_time("2027-04-30T08:00:00Z")
        self.wait_for_mail("ann@example.org", "reminder", 1)
        self.wait_for_mail("bob@example.org", "reminder", 0)
        self.stop(self.process)
        self.start()  # a restart must not repeat it
        self.wait_for_mail("ann@example.org", "reminder", 1)
        self.call("POST", f"/trips/{trip}/dropout", {}, ann)
        self.wait_for_mail("bob@example.org", "reminder", 1)
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-08T08:00:00Z"}, self.boss)
        self.set_time("2027-05-07T09:00:00Z")
        self.wait_for_mail("bob@example.org", "reminder", 2)

    def test_cancelled_and_started_trips_are_closed(self):
        _, ann = self.member("ann")
        cancelled, started = self.trip(), self.trip()
        self.sign_up(cancelled, ann)
        for _ in range(2):
            self.assertEqual(
                self.call("POST", f"/trips/{cancelled}/cancel", session=self.boss)[0], 200)
        self.assertEqual(len(self.mail("ann@example.org", "cancelled")), 1)
        self.assertEqual(self.call("POST", f"/trips/{cancelled}/signup", {}, ann)[0], 409)
        self.set_time("2027-05-01T08:00:00Z")
        self.assertEqual(self.call("POST", f"/trips/{started}/signup", {}, ann)[0], 409)

    def test_simultaneous_signups_never_overbook(self):
        sessions = [self.member(f"m{n}")[1] for n in range(8)]
        trip = self.trip(places=3)
        with ThreadPoolExecutor(8) as pool:
            replies = list(pool.map(lambda s: self.sign_up(trip, s), sessions))
        self.assertEqual(sum(r["status"] == "going" for r in replies), 3)
        self.assertEqual(sorted(r["position"] for r in replies if "position" in r),
                         [1, 2, 3, 4, 5])

    def test_refusals(self):
        _, ann = self.member("ann")
        good = {"title": "Walk", "starts_at": "2027-05-01T08:00:00Z", "places": 2}
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertEqual(self.call("POST", "/trips", good, ann)[0], 403)
        for change in ({"places": 0}, {"places": True}, {"places": "2"}, {"title": " "},
                       {"title": "a\nb"}, {"starts_at": "soon"},
                       {"starts_at": "2020-01-01T00:00:00Z"}):
            status, _ = self.call("POST", "/trips", dict(good, **change), self.boss)
            self.assertEqual(status, 400, change)
        for raw in (b"{", b"[]", b"\xff"):
            self.assertEqual(self.call("POST", "/trips", session=self.boss, raw=raw)[0], 400)
        self.assertEqual(self.call("GET", "/trips/999", session=ann)[0], 404)
        self.assertEqual(self.call("GET", "/nothing")[0], 404)
        self.assertEqual(self.call("PUT", "/trips")[0], 405)
        self.assertEqual(self.call("OPTIONS", "/trips")[0], 501)
        self.assertEqual(self.call("POST", "/members", {
            "email": "ANN@example.org", "name": "x"}, self.boss)[0], 409)
        self.assertEqual(
            self.call("POST", "/login/request", {"email": "who@example.org"})[0], 200)
        self.assertEqual(self.mail("who@example.org", "login"), [])
        trip = self.call("GET", f"/trips/{self.trip()}", session=ann)[1]
        self.assertNotIn("going", trip)


if __name__ == "__main__":
    unittest.main()
