"""End-to-end tests: a real server, a temporary DATA_DIR and a clock we move by hand.

Run with:  python3 -m unittest discover tests
"""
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"


class Service(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.data, True)
        self.clock("2027-04-01T08:00:00Z")
        self.server = None
        self.addCleanup(self.stop)
        self.start()
        self.boss = self.login(BOSS)

    # --- helpers
    def start(self, **env):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data),
               "ORGANISER_EMAIL": BOSS, **env}
        self.server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                       stdout=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        if self.server:
            self.server.kill()
            self.server.wait()

    def clock(self, when):
        (self.data / "now.txt").write_text(when)

    def call(self, method, path, body=None, session=None, headers=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(), headers=headers or {})
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session or self.boss)
        self.assertLess(status, 300, reply)
        return reply

    def mail(self, to=None, kind=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found if to in (None, m["to"]) and kind in (None, m["kind"])]

    def login(self, email):
        self.assertEqual(200, self.call("POST", "/login/request", {"email": email})[0])
        token = re.search(r"token=(\S+)", self.mail(email, "login")[-1]["body"]).group(1)
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def member(self, name):
        email = name.split()[0].lower() + "@example.org"
        made = self.ok("POST", "/members", {"email": email, "name": name, "phone": "0700 " + name})
        return made["id"], self.login(email), email

    def trip(self, places, starts="2027-05-01T08:00:00Z"):
        return self.ok("POST", "/trips",
                       {"title": "Ridge", "starts_at": starts, "places": places})["id"]

    def join(self, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, who[1])[1]

    def drop(self, trip, who):
        self.assertEqual(200, self.call("POST", f"/trips/{trip}/dropout", {}, who[1])[0])

    def wait_for(self, check):
        for _ in range(40):
            if check():
                return
            time.sleep(0.05)
        self.assertTrue(check())

    # --- tests
    def test_waiting_list_passes_over_a_pair_and_keeps_their_turn(self):
        a, b, c, d = (self.member(n) for n in ("Ann Ash", "Bob Box", "Cat Cox", "Dan Day"))
        trip = self.trip(2)
        self.join(trip, a)
        self.join(trip, b)
        self.assertEqual(1, self.join(trip, c, guest_name="Gus")["position"])
        self.assertEqual(2, self.join(trip, d)["position"])
        self.drop(trip, a)
        self.assertEqual({"status": "going"}, self.join(trip, d))
        self.assertEqual(1, self.join(trip, c)["position"])
        seen = self.ok("GET", f"/trips/{trip}", session=d[1])
        self.assertEqual(["Bob B."], seen["going"])
        self.assertNotIn("going", self.ok("GET", f"/trips/{trip}", session=c[1]))
        for message in self.mail():
            self.assertNotIn("$", message["body"])

    def test_late_window_offers_to_all_and_first_accept_wins(self):
        a, b, c = (self.member(n) for n in ("Ann Ash", "Bob Box", "Cat Cox"))
        trip = self.trip(1)
        self.join(trip, a)
        self.join(trip, b, guest_name="Gus")
        self.join(trip, c)
        self.clock("2027-04-30T09:00:00Z")
        self.drop(trip, a)
        self.assertEqual(1, len(self.mail(b[2], "free_place")))
        self.assertEqual(1, len(self.mail(c[2], "free_place")))
        self.assertEqual(1, len(self.mail(BOSS, "late_dropout")))
        self.assertEqual(200, self.call("POST", f"/trips/{trip}/accept", {}, b[1])[0])
        self.assertEqual(409, self.call("POST", f"/trips/{trip}/accept", {}, c[1])[0])
        self.assertEqual(1, self.ok("GET", f"/trips/{trip}")["places_taken"])

    def test_reminder_at_nine_club_time_once_even_after_restart(self):
        a = self.member("Ann Ash")
        trip = self.trip(3)
        self.join(trip, a)
        self.clock("2027-04-29T07:59:59Z")  # 08:59:59 in British summer time
        time.sleep(1)
        self.assertEqual([], self.mail(kind="reminder"))
        self.stop()
        self.clock("2027-04-29T08:00:00Z")
        self.start()
        self.wait_for(lambda: self.mail(a[2], "reminder"))
        self.stop()
        self.start()
        time.sleep(1)
        self.assertEqual(1, len(self.mail(a[2], "reminder")))
        self.assertIn("drop out", self.mail(a[2], "reminder")[0]["body"])

    def test_rush_for_the_last_place(self):
        people = [self.member(f"P{i} Person") for i in range(12)]
        trip = self.trip(1)
        with ThreadPoolExecutor(12) as pool:
            replies = list(pool.map(lambda p: self.join(trip, p), people))
        self.assertEqual(1, sum(r["status"] == "going" for r in replies))
        self.assertEqual(list(range(1, 12)), sorted(r["position"] for r in replies if "position" in r))

    def test_failed_mail_is_kept_retried_and_hides_login_links(self):
        a = self.member("Ann Ash")
        trip = self.trip(3)
        shutil.move(self.data / "outbox", self.data / "aside")
        (self.data / "outbox").write_text("in the way")
        self.assertEqual({"status": "going"}, self.join(trip, a))
        self.call("POST", "/login/request", {"email": a[2]})
        failed = self.ok("GET", "/mail/failures")["failures"]
        self.assertEqual(["signed_up", "login"], [f["kind"] for f in failed])
        self.assertNotIn("token=", json.dumps(failed))
        self.assertNotIn("token=", json.dumps(self.ok("GET", "/export")))
        (self.data / "outbox").unlink()
        self.clock("2027-04-01T08:05:00Z")
        self.wait_for(lambda: len(self.mail(a[2])) == 2)
        self.assertEqual([], self.ok("GET", "/mail/failures")["failures"])

    def test_export_moves_to_a_new_server(self):
        a, b = self.member("Ann Ash"), self.member("Bob Box")
        trip = self.trip(1)
        self.join(trip, a)
        self.join(trip, b)
        before = self.ok("GET", f"/trips/{trip}")
        exported = self.data / "export.json"
        exported.write_text(json.dumps(self.ok("GET", "/export")))
        self.stop()
        old, self.data = self.data, Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.data, True)
        self.clock("2027-04-02T08:00:00Z")
        self.start(IMPORT_FILE=str(old / "export.json"), ORGANISER_EMAIL="")
        self.boss = self.login(BOSS)
        self.assertEqual(before, self.ok("GET", f"/trips/{trip}"))

    def test_header_login_and_rules(self):
        self.member("Ann Ash")
        for _ in range(5):
            self.call("POST", "/login/request", {"email": "Ann @Example.org"})
        self.assertEqual(3, len(self.mail("ann@example.org", "login")))
        self.assertEqual(409, self.call("POST", "/members", {"email": " ANN@example.org",
                         "name": "x", "phone": ""}, self.boss)[0])
        boss_id = self.ok("GET", "/me")["id"]
        self.assertEqual(409, self.call("DELETE", f"/members/{boss_id}", None, self.boss)[0])
        self.stop()
        self.start(AUTH="header")
        status, me = self.call("GET", "/me", headers={"X-Member-Email": "ann@example.org"})
        self.assertEqual((200, "Ann Ash"), (status, me["name"]))
        self.assertEqual(401, self.call("GET", "/me", headers={"X-Member-Email": "no@x.org"})[0])
        self.assertEqual(401, self.call("GET", "/me", session=self.boss)[0])


if __name__ == "__main__":
    unittest.main()
