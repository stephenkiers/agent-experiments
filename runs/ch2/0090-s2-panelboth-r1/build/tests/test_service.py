"""End-to-end tests: each starts the real server and talks to it over HTTP.

Run with `python3 -m unittest discover -s tests`.
"""
import glob
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from urllib import error, request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from club import wording  # noqa: E402

BOSS = "boss@example.org"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Service(unittest.TestCase):
    extra_env = {}

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.data = os.path.join(self.folder, "data")
        os.makedirs(self.data)
        self.clock("2027-05-01T08:00:00Z")
        self.seen = set()
        self.process = None
        self.addCleanup(self.stop)
        self.start(**self.extra_env)
        self.boss = self.log_in(BOSS)

    # -- helpers
    def start(self, data=None, **env):
        port = free_port()
        self.base = "http://127.0.0.1:%d" % port
        environ = dict(os.environ, PORT=str(port), DATA_DIR=data or self.data,
                       ORGANISER_EMAIL=BOSS, **env)
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=environ,
                                        stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except error.URLError:
                time.sleep(0.05)
        self.fail("the server did not start")

    def stop(self):
        if self.process:
            self.process.kill()
            self.process.wait()

    def clock(self, moment):
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(moment)

    def call(self, method, path, body=None, session=None, headers=None):
        headers = dict(headers or {})
        if session:
            headers["Authorization"] = "Bearer " + session
        data = None if body is None else json.dumps(body).encode()
        try:
            with request.urlopen(request.Request(self.base + path, data, headers,
                                                 method=method), timeout=10) as reply:
                return reply.status, json.load(reply)
        except error.HTTPError as refused:
            return refused.code, json.load(refused)

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session)
        self.assertLess(status, 300, reply)
        return reply

    def mail(self, to=None, kind=None):
        """Mail not returned by an earlier call."""
        found = []
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            with open(path) as handle:
                message = json.load(handle)
            if path not in self.seen and to in (None, message["to"]) \
                    and kind in (None, message["kind"]):
                self.seen.add(path)
                found.append(message)
        return found

    def log_in(self, email):
        self.ok("POST", "/login/request", {"email": email})
        token = self.mail(email, "login")[-1]["body"].split("token=")[1].split()[0]
        return self.ok("POST", "/login", {"token": token})["session"]

    def member(self, name):
        email = name.split()[0].lower() + "@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "phone": "07700"},
                            self.boss)["id"]
        return {"id": member_id, "email": email, "session": self.log_in(email)}

    def trip(self, places=1, starts_at="2027-05-10T09:00:00Z"):
        return self.ok("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                          "places": places}, self.boss)["id"]

    def act(self, who, trip, action, body=None):
        return self.call("POST", "/trips/%d/%s" % (trip, action), body or {}, who["session"])

    def view(self, who, trip):
        return self.ok("GET", "/trips/%d" % trip, session=who["session"])


class Bookings(Service):
    def test_waiting_list_passes_over_a_pair_without_losing_their_place(self):
        ann, bob, cat = self.member("Ann Ash"), self.member("Bob Bell"), self.member("Cat Coe")
        trip = self.trip(places=1)
        self.act(ann, trip, "signup")
        self.assertEqual(self.act(bob, trip, "signup", {"guest_name": "Bea"})[1],
                         {"status": "waiting", "position": 1})
        self.act(cat, trip, "signup")
        self.act(ann, trip, "dropout")
        self.assertEqual(self.view(cat, trip)["me"], {"status": "going"})
        self.assertEqual(self.view(bob, trip)["me"], {"status": "waiting", "position": 1})
        self.assertTrue(self.mail(cat["email"], "promoted"))
        self.assertEqual(self.act(ann, trip, "dropout"), (200, {"status": "none"}))

    def test_late_window_offers_to_the_first_who_accepts(self):
        ann, bob, cat, dan = [self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D")]
        trip = self.trip(places=1)
        for who in (ann, bob, cat):
            self.act(who, trip, "signup")
        self.clock("2027-05-09T10:00:00Z")
        self.act(ann, trip, "dropout")
        self.assertEqual(self.view(bob, trip)["me"], {"status": "offered"})
        self.assertEqual(len(self.mail(kind="offer")), 2)
        self.assertTrue(self.mail(BOSS, "contact_notice"))
        self.assertEqual(self.act(dan, trip, "signup")[1], {"status": "waiting", "position": 3})
        self.assertEqual(self.act(cat, trip, "accept")[1], {"status": "going"})
        self.assertEqual(self.act(bob, trip, "accept")[1]["error"], "place_gone")
        self.clock("2027-05-10T09:00:00Z")
        self.assertEqual(self.act(cat, trip, "dropout")[1]["error"], "trip_started")

    def test_fewer_places_removes_nobody_and_guests_need_room(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Bell")
        trip = self.trip(places=2)
        self.act(ann, trip, "signup")
        self.act(bob, trip, "signup")
        self.assertEqual(self.act(ann, trip, "signup", {"guest_name": "Gil"})[1]["error"],
                         "trip_full")
        self.ok("PATCH", "/trips/%d" % trip, {"places": 1}, self.boss)
        shown = self.view(ann, trip)
        self.assertEqual((shown["places_taken"], shown["going"]), (2, [{"name": "Bob B."}]))
        self.assertNotIn("waiting_count", shown)

    def test_a_rush_for_the_last_place_has_one_winner(self):
        people = [self.member("P%d Q" % n) for n in range(8)]
        trip = self.trip(places=1)
        replies = []
        threads = [threading.Thread(target=lambda p=p: replies.append(
            self.act(p, trip, "signup")[1])) for p in people]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sum(r["status"] == "going" for r in replies), 1)
        self.assertEqual(sorted(r.get("position", 0) for r in replies), list(range(8)))


class Timed(Service):
    def test_one_reminder_across_a_restart_and_a_fresh_one_for_a_new_time(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.act(ann, trip, "signup")
        self.stop()
        self.clock("2027-05-08T08:00:00Z")  # 09:00 in London, two days before
        self.start()
        time.sleep(1)
        reminders = self.mail(ann["email"], "reminder")
        self.assertEqual(len(reminders), 1)
        self.assertIn("10 May 2027 at 10:00", reminders[0]["body"])
        self.assertEqual(reminders[0]["reply_to"], [BOSS])
        self.stop()
        self.start()
        time.sleep(1)
        self.assertEqual(self.mail(kind="reminder"), [])
        self.ok("PATCH", "/trips/%d" % trip, {"starts_at": "2027-05-09T09:00:00Z"}, self.boss)
        self.assertEqual(len(self.mail(ann["email"], "reminder")), 1)

    def test_at_most_three_links_an_hour_and_the_same_reply(self):
        for address in [BOSS] * 4 + ["stranger@example.org"]:
            self.assertEqual(self.call("POST", "/login/request", {"email": address}), (200, {}))
        self.assertEqual(len(self.mail(kind="login")), 2)  # one was used to log in


class MembersAndData(Service):
    def test_removal_history_erasure_and_moving_server(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Bell")
        trip = self.trip()
        self.act(ann, trip, "signup")
        self.act(bob, trip, "signup")
        self.ok("DELETE", "/members/%d" % ann["id"], session=self.boss)
        self.assertEqual(self.call("GET", "/trips", session=ann["session"])[0], 401)
        self.assertEqual(self.view(bob, trip)["me"], {"status": "going"})
        entry = self.ok("GET", "/log", session=self.boss)["log"][-1]
        self.assertEqual((entry["by"], entry["member"]), (BOSS, ann["email"]))
        self.ok("POST", "/members/%d/erase" % ann["id"], session=self.boss)
        exported = self.ok("GET", "/export", session=self.boss)
        self.assertNotIn(ann["email"], json.dumps(exported))
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[1]["error"],
                         "last_organiser")

        path = os.path.join(self.folder, "export.json")
        with open(path, "w") as handle:
            json.dump(exported, handle)
        self.stop()
        self.data = os.path.join(self.folder, "new")
        os.makedirs(self.data)
        self.clock("2027-05-01T08:00:00Z")
        self.seen = set()
        self.start(IMPORT_FILE=path)
        again = self.ok("GET", "/export", session=self.log_in(BOSS))
        for key in ("members", "trips", "log", "mail_failures"):
            self.assertEqual(again[key], exported[key], key)


class FailingMail(Service):
    def setUp(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        # Delivers login links, fails everything else.
        with open(os.path.join(folder, "flaky.py"), "w") as handle:
            handle.write(
                "import json, os, uuid\n"
                "def send(message):\n"
                "    if message['kind'] != 'login':\n"
                "        raise OSError('mail is down')\n"
                "    folder = os.path.join(os.environ['DATA_DIR'], 'outbox')\n"
                "    os.makedirs(folder, exist_ok=True)\n"
                "    path = os.path.join(folder, uuid.uuid4().hex)\n"
                "    with open(path + '.part', 'w') as out:\n"
                "        json.dump(message, out)\n"
                "    os.rename(path + '.part', path + '.json')\n")
        self.extra_env = {"MAIL_SENDER": "flaky", "PYTHONPATH": folder}
        super().setUp()

    def log_in(self, email):
        self.ok("POST", "/login/request", {"email": email})
        for _ in range(100):
            sent = self.mail(email, "login")
            if sent:
                token = sent[-1]["body"].split("token=")[1].split()[0]
                return self.ok("POST", "/login", {"token": token})["session"]
            time.sleep(0.05)
        self.fail("no login mail")

    def test_the_booking_stands_and_the_failure_is_listed(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.assertEqual(self.act(ann, trip, "signup"), (200, {"status": "going"}))
        (failure,) = self.ok("GET", "/mail/failures", session=self.boss)["failures"]
        self.assertEqual((failure["to"], failure["gave_up"]), (ann["email"], False))
        self.clock("2027-05-02T09:00:00Z")
        time.sleep(1)
        (failure,) = self.ok("GET", "/mail/failures", session=self.boss)["failures"]
        self.assertTrue(failure["gave_up"])


class Wording(unittest.TestCase):
    def test_shipped_templates_match_the_standard_wording(self):
        for kind in wording.STANDARD:
            with open(os.path.join(ROOT, "templates", kind + ".txt")) as handle:
                self.assertEqual(handle.read(), wording.as_file(kind), kind)


if __name__ == "__main__":
    unittest.main()
