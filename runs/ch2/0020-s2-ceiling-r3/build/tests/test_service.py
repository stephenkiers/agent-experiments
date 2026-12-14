"""End-to-end tests: each starts the real server and talks to it over HTTP.

    python3 -m unittest discover tests
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORGANISER = "org@example.org"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ServiceTest(unittest.TestCase):
    config = {}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        with open(os.path.join(self.dir, "config.json"), "w") as f:
            json.dump(self.config, f)
        self.clock("2027-04-01T08:00:00Z")
        self.start()
        self.addCleanup(self.stop)
        self.org = self.login(ORGANISER)

    # ---- helpers ----

    def start(self, **env):
        self.port = free_port()
        self.process = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, stderr=subprocess.DEVNULL,
            env={**os.environ, "PORT": str(self.port), "DATA_DIR": self.dir,
                 "ORGANISER_EMAIL": ORGANISER, **env})
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        self.process.kill()
        self.process.wait()

    def clock(self, now):
        with open(os.path.join(self.dir, "now.txt"), "w") as f:
            f.write(now)

    def call(self, method, path, body=None, who=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {who}"} if who else {})
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.dir, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as f:
                    found.append(json.load(f))
        return [m for m in found if kind in (None, m["kind"]) and to in (None, m["to"])]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mail("login", email)[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def member(self, name):
        email = f"{name}@example.org"
        status, _ = self.call("POST", "/members", {
            "email": email, "name": f"{name.title()} Smith", "phone": "1"}, self.org)
        self.assertEqual(status, 201)
        return self.login(email)

    def trip(self, places, starts_at="2027-05-01T08:00:00Z"):
        return self.call("POST", "/trips", {
            "title": "Hill", "starts_at": starts_at, "places": places}, self.org)[1]["id"]

    def act(self, who, trip, action="signup", **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, who)

    def me(self, who, trip):
        return self.call("GET", f"/trips/{trip}", who=who)[1]["me"]["status"]

    def wait_for(self, kind, count):
        deadline = time.time() + 2
        while len(self.mail(kind)) < count and time.time() < deadline:
            time.sleep(0.05)
        time.sleep(0.7)  # one more tick, to catch anything sent twice
        self.assertEqual(len(self.mail(kind)), count)


class Places(ServiceTest):
    def test_single_overtakes_pair_and_repeat_clicks_are_harmless(self):
        ann, bob, cat = self.member("ann"), self.member("bob"), self.member("cat")
        trip = self.trip(1)
        self.assertEqual(self.act(ann, trip)[1], {"status": "going"})
        self.assertEqual(self.act(ann, trip)[1], {"status": "going"})
        self.act(bob, trip, guest_name="Gus")
        self.act(cat, trip)
        self.act(ann, trip, "dropout")
        self.assertEqual(self.me(cat, trip), "going")
        self.assertEqual(self.me(bob, trip), "waiting")

    def test_one_place_is_held_for_pairs_in_turn(self):
        ann, bob, cat = self.member("ann"), self.member("bob"), self.member("cat")
        trip = self.trip(1)
        self.act(ann, trip)
        self.act(bob, trip, guest_name="Gus")
        self.act(cat, trip, guest_name="Gil")
        self.act(ann, trip, "dropout")
        self.assertEqual(len(self.mail("claim_offer")), 1)
        self.assertEqual(self.act(cat, trip, "accept")[0], 409)
        self.clock("2027-04-02T09:00:00Z")
        self.wait_for("claim_offer", 2)
        self.assertEqual(self.act(cat, trip, "accept")[1], {"status": "going"})
        self.assertEqual(self.act(cat, trip, "accept")[0], 200)
        self.assertEqual([m["to"] for m in self.mail("place_taken")], ["bob@example.org"])
        view = self.call("GET", f"/trips/{trip}", who=self.org)[1]
        self.assertEqual(view["places_taken"], 1)
        self.assertNotIn("guest_name", view["going"][0])

    def test_late_places_go_to_the_first_to_accept_and_organisers_are_warned(self):
        ann, bob, cat = self.member("ann"), self.member("bob"), self.member("cat")
        trip = self.trip(1)
        for who in (ann, bob, cat):
            self.act(who, trip)
        self.clock("2027-04-30T08:00:00Z")  # exactly 24 hours before
        self.act(ann, trip, "dropout")
        self.assertEqual(len(self.mail("open_offer")), 2)
        self.assertEqual(self.me(bob, trip), "offered")
        self.clock("2027-05-01T02:00:00Z")
        self.wait_for("empty_place", 1)
        self.assertEqual(self.act(cat, trip, "accept")[0], 200)
        self.assertEqual(self.act(bob, trip, "accept")[0], 409)
        self.clock("2027-05-01T08:00:00Z")
        self.assertEqual(self.act(cat, trip, "dropout")[0], 409)

    def test_twenty_at_once_and_a_kill(self):
        people = [self.member(f"p{n}") for n in range(20)]
        trip = self.trip(1)
        threads = [threading.Thread(target=self.act, args=(p, trip)) for p in people]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.stop()
        self.start()
        view = self.call("GET", f"/trips/{trip}", who=self.org)[1]
        self.assertEqual((len(view["going"]), len(view["waiting"])), (1, 19))


class TimeAndRecords(ServiceTest):
    def test_reminder_is_sent_once_and_at_once_to_late_joiners(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip(5)
        self.act(ann, trip)
        self.clock("2027-04-29T07:59:00Z")  # 08:59 in London
        self.wait_for("reminder", 0)
        self.clock("2027-04-29T08:00:00Z")
        self.wait_for("reminder", 1)
        self.stop()
        self.start()
        self.act(bob, trip)
        self.wait_for("reminder", 2)

    def test_export_starts_an_identical_server(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip(1)
        self.act(ann, trip)
        self.act(bob, trip)
        document = self.call("GET", "/export", who=self.org)[1]
        path = os.path.join(self.dir, "export.json")
        with open(path, "w") as f:
            json.dump(document, f)
        self.stop()
        self.dir = os.path.join(self.dir, "new")
        self.start(IMPORT_FILE=path)
        self.clock("2027-04-01T08:00:00Z")
        again = self.call("GET", "/export", who=self.login(ORGANISER))[1]
        self.assertEqual(again, document)

    def test_strangers_learn_nothing_and_links_are_limited(self):
        before = len(self.mail())
        stranger = self.call("POST", "/login/request", {"email": "who@example.org"})
        replies = [self.call("POST", "/login/request", {"email": " ORG@example.org"})
                   for _ in range(4)]
        self.assertEqual(replies, [stranger] * 4)
        self.assertEqual(len(self.mail()) - before, 2)  # one was used to set up


if __name__ == "__main__":
    unittest.main()
