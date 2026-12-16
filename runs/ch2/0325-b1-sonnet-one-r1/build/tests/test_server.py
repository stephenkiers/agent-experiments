"""End-to-end tests: a real server, driven over HTTP, with the clock moved by now.txt.

Run with: python3 -m unittest discover tests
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"
START = "2027-05-10T08:00:00Z"


class ServerCase(unittest.TestCase):
    env = {}
    config = None

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        if self.config is not None:
            (self.dir / "config.json").write_text(json.dumps(self.config))
        self.clock("2027-05-01T10:00:00Z")
        self.start()
        self.boss = self.log_in(BOSS)

    def start(self, data=None, **extra):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(data or self.dir),
               "ORGANISER_EMAIL": BOSS, **self.env, **extra}
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                        stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop, self.process)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except URLError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self, process):
        process.kill()
        process.wait()

    def clock(self, now):
        (self.dir / "now.txt").write_text(now)

    def call(self, method, path, body=None, who=None, headers=None):
        headers = dict(headers or {})
        if who:
            headers["Authorization"] = f"Bearer {who['session']}"
        data = None if body is None else json.dumps(body).encode()
        request = Request(f"http://127.0.0.1:{self.port}{path}", data, headers, method=method)
        try:
            with urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except HTTPError as error:
            return error.code, json.load(error)

    def ok(self, method, path, body=None, who=None):
        status, reply = self.call(method, path, body, who)
        self.assertLess(status, 300, reply)
        return reply

    def mail(self, kind=None, to=None):
        time.sleep(0.8)
        files = sorted((self.dir / "outbox").glob("*.json"))
        messages = [json.loads(f.read_text()) for f in files]
        return [m for m in messages if kind in (None, m["kind"]) and to in (None, m["to"])]

    def log_in(self, email):
        self.ok("POST", "/login/request", {"email": email})
        token = self.mail("login", email)[-1]["body"].split("?token=")[1].split()[0]
        return self.ok("POST", "/login", {"token": token})

    def member(self, name):
        email = name.split()[0].lower() + "@example.org"
        self.ok("POST", "/members", {"email": email, "name": name, "phone": "0700"}, self.boss)
        return self.log_in(email)

    def trip(self, places=1, starts=START):
        return self.ok("POST", "/trips", {"title": "Ridge", "starts_at": starts, "places": places},
                       self.boss)["id"]

    def act(self, trip, action, who, **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, who)[1]


class Bookings(ServerCase):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole"))

    def test_waiting_list_passes_over_a_pair_but_keeps_their_turn(self):
        trip = self.trip(places=2)
        self.act(trip, "signup", self.ann)
        self.act(trip, "signup", self.boss)
        self.assertEqual(self.act(trip, "signup", self.bob, guest_name="Gus")["position"], 1)
        self.assertEqual(self.act(trip, "signup", self.cat)["position"], 2)
        self.act(trip, "dropout", self.ann)
        self.assertEqual(self.act(trip, "signup", self.cat), {"status": "going"})
        self.assertEqual(self.act(trip, "signup", self.bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.act(trip, "dropout", self.ann), {"status": "none"})

    def test_late_window_offers_and_first_to_accept_wins(self):
        trip = self.trip()
        for who in (self.ann, self.bob, self.cat):
            self.act(trip, "signup", who)
        self.clock("2027-05-09T12:00:00Z")
        self.act(trip, "dropout", self.ann)
        self.assertEqual(len(self.mail("offer")), 2)
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=self.cat)["me"],
                         {"status": "offered", "position": 2})
        self.assertEqual(self.act(trip, "accept", self.cat), {"status": "going"})
        self.assertEqual(self.act(trip, "accept", self.bob)["error"], "place_gone")
        self.assertTrue(self.mail("contact_notice", BOSS))
        self.clock(START)
        self.assertEqual(self.act(trip, "dropout", self.cat)["error"], "trip_started")

    def test_what_members_and_organisers_see(self):
        trip = self.trip(places=3)
        self.act(trip, "signup", self.ann)
        self.act(trip, "signup", self.bob, guest_name="Gus")
        seen = self.ok("GET", f"/trips/{trip}", who=self.ann)
        self.assertEqual(seen["going"], [{"name": "Bob B. + guest"}])
        self.assertNotIn("waiting_count", seen)
        outsider = self.ok("GET", f"/trips/{trip}", who=self.cat)
        self.assertNotIn("going", outsider)
        self.assertEqual(outsider["places_taken"], 3)
        full = self.ok("GET", f"/trips/{trip}", who=self.boss)
        self.assertEqual(full["going"][1]["guest_name"], "Gus")
        self.assertEqual(self.call("GET", "/log", who=self.ann)[0], 403)

    def test_reminders_go_once_even_after_a_restart(self):
        trip = self.trip(places=2)
        self.act(trip, "signup", self.ann)
        self.clock("2027-05-08T07:59:00Z")          # 08:59 British Summer Time
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-05-08T08:00:00Z")
        self.assertEqual(len(self.mail("reminder")), 1)
        self.act(trip, "signup", self.bob)          # late sign-up: straight away
        self.stop(self.process)
        self.start()
        self.act(trip, "dropout", self.ann)
        self.act(trip, "signup", self.ann)
        reminders = self.mail("reminder")
        self.assertEqual([m["to"] for m in reminders], ["ann@example.org", "bob@example.org"])
        self.assertIn("Monday 10 May 2027 at 09:00", reminders[0]["body"])
        self.assertEqual(reminders[0]["reply_to"], [BOSS])
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-09T08:00:00Z"}, self.boss)
        self.assertEqual(len(self.mail("reminder")), 4)

    def test_a_rush_for_the_last_place(self):
        trip = self.trip()
        people = [self.ann, self.bob, self.cat, self.boss]
        with ThreadPoolExecutor(4) as pool:
            replies = list(pool.map(lambda who: self.act(trip, "signup", who), people))
        self.assertEqual(sorted(r.get("position", 0) for r in replies), [0, 1, 2, 3])

    def test_switching_off_and_erasing(self):
        trip = self.trip()
        self.act(trip, "signup", self.ann)
        self.act(trip, "signup", self.bob)
        self.ok("DELETE", f"/members/{self.ann['member_id']}", who=self.boss)
        self.assertEqual(self.call("GET", "/trips", who=self.ann)[0], 401)
        self.assertEqual(self.mail("promoted")[0]["to"], "bob@example.org")
        self.ok("POST", f"/members/{self.ann['member_id']}/erase", who=self.boss)
        self.assertNotIn("ann@", json.dumps(self.ok("GET", "/export", who=self.boss)))
        status, reply = self.call("DELETE", f"/members/{self.boss['member_id']}", who=self.boss)
        self.assertEqual((status, reply["error"]), (409, "last_organiser"))

    def test_export_starts_a_new_server_without_resending(self):
        trip = self.trip()
        self.act(trip, "signup", self.ann)
        self.act(trip, "signup", self.bob)
        self.clock("2027-05-08T09:00:00Z")
        self.mail()
        exported = self.ok("GET", "/export", who=self.boss)
        (self.dir / "export.json").write_text(json.dumps(exported))
        self.stop(self.process)
        new = self.dir / "new"
        new.mkdir()
        (new / "now.txt").write_text("2027-05-08T09:00:00Z")
        self.start(new, IMPORT_FILE=str(self.dir / "export.json"))
        self.dir = new
        time.sleep(0.8)
        self.assertEqual(list((new / "outbox").glob("*.json")), [])
        self.assertEqual(self.ok("GET", "/export", who=self.log_in(BOSS)), exported)


class BrokenMail(ServerCase):
    def test_bookings_survive_and_failures_are_listed_then_given_up(self):
        self.stop(self.process)
        (self.dir / "brokenmail.py").write_text("def send(message):\n    raise OSError('mail is down')\n")
        self.start(MAIL_SENDER="brokenmail", PYTHONPATH=str(self.dir))
        self.assertEqual(self.act(self.trip(), "signup", self.boss), {"status": "going"})
        time.sleep(0.8)
        failures = self.ok("GET", "/mail/failures", who=self.boss)["failures"]
        self.assertFalse(failures[0]["gave_up"])
        self.assertNotIn("body", failures[0])
        self.clock("2027-05-02T11:00:00Z")
        time.sleep(0.8)
        self.assertTrue(self.ok("GET", "/mail/failures", who=self.boss)["failures"][0]["gave_up"])


class Login(ServerCase):
    def test_links_are_limited_and_reveal_nothing(self):
        for email in ("nobody@example.org", " BOSS@example.org"):
            for _ in range(5):
                self.assertEqual(self.call("POST", "/login/request", {"email": email}), (200, {}))
        self.assertEqual(len(self.mail("login")), 3)  # one used in setUp, then two more
        self.ok("POST", "/logout/all", who=self.boss)
        self.assertEqual(self.call("GET", "/trips", who=self.boss)[0], 401)


if __name__ == "__main__":
    unittest.main()
