"""End-to-end tests: each starts the real server. Run `python3 -m unittest -v`."""
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@example.org"
# A trip in British Summer Time, so 09:00 club time is 08:00 UTC.
START = datetime(2027, 5, 10, 10, 0, tzinfo=timezone.utc)


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = os.path.join(folder.name, "data")
        os.makedirs(self.data)
        self.clock(START - timedelta(days=30))
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.log_in(BOSS)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data, ORGANISER_EMAIL=BOSS)
        self.server = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                return self.call("GET", "/health")
            except URLError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        self.server.terminate()
        self.server.wait()

    def clock(self, moment):
        with open(os.path.join(self.data, "now.txt.new"), "w") as file:
            file.write(stamp(moment))
        os.replace(file.name, os.path.join(self.data, "now.txt"))

    def call(self, method, path, body=None, session=None, expect=None):
        headers = {"Authorization": f"Bearer {session}"} if session else {}
        data = None if body is None else json.dumps(body).encode()
        request = Request(f"http://127.0.0.1:{self.port}{path}", data, headers, method=method)
        try:
            with urlopen(request, timeout=5) as reply:
                status, result = reply.status, json.load(reply)
        except HTTPError as error:
            status, result = error.code, json.load(error)
        if expect:
            self.assertEqual(status, expect, result)
        else:
            self.assertLess(status, 300, result)
        return result

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        messages = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name)) as file:
                messages.append(json.load(file))
        return [m for m in messages
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def wait_for_mail(self, count, kind, to=None):
        deadline = time.time() + 2
        while len(self.mail(kind, to)) < count and time.time() < deadline:
            time.sleep(0.05)
        time.sleep(0.6)  # long enough for a wrongly repeated one to show
        self.assertEqual(len(self.mail(kind, to)), count)

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        body = self.mail("login", email)[-1]["body"]
        token = re.search(r"https://club\.example/login\?token=(\S+)", body)[1]
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, name):
        """Add a member and log them in. Returns (id, session, email)."""
        email = f"{name.split()[0].lower()}@example.org"
        new = self.call("POST", "/members", {"email": email, "name": name, "phone": "0700"},
                        self.boss, expect=201)
        return new["id"], self.log_in(email), email

    def trip(self, places=1, starts_at=START):
        return self.call("POST", "/trips", {"title": "Ridge", "starts_at": stamp(starts_at),
                                            "places": places}, self.boss, expect=201)["id"]

    def act(self, action, trip, member, expect=None, **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, member[1], expect)

    def see(self, trip, member):
        return self.call("GET", f"/trips/{trip}", session=member[1])

    def test_waiting_list_moves_up_and_dropout_twice_is_fine(self):
        a, b, c = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        trip = self.trip()
        self.assertEqual(self.act("signup", trip, a), {"status": "going"})
        self.assertEqual(self.act("signup", trip, b), {"status": "waiting", "position": 1})
        self.assertEqual(self.act("signup", trip, c), {"status": "waiting", "position": 2})
        self.act("dropout", trip, a)
        self.act("dropout", trip, a)
        self.assertEqual(self.see(trip, b)["me"], {"status": "going"})
        self.assertEqual(len(self.mail("dropout", a[2])), 1)
        self.assertEqual(len(self.mail("place", b[2])), 1)

    def test_pair_is_skipped_but_stays_first(self):
        a, b, c = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        trip = self.trip()
        self.act("signup", trip, a)
        self.act("signup", trip, b, guest_name="Gil Green")
        self.act("signup", trip, c)
        self.act("dropout", trip, a)
        self.assertEqual(self.see(trip, c)["me"]["status"], "going")
        self.assertEqual(self.see(trip, b)["me"]["position"], 1)

    def test_guest_needs_room_and_names_are_private(self):
        a, b = self.member("Ann Archer"), self.member("Bob Brown")
        trip = self.trip(places=2)
        self.act("signup", trip, a)
        self.assertNotIn("going", self.see(trip, b))
        self.act("signup", trip, b)
        self.act("signup", trip, a, expect=409, guest_name="Gil Green")
        self.assertEqual(self.see(trip, a)["going"], [{"name": "Bob B."}])
        self.assertNotIn("waiting", self.see(trip, a))

    def test_late_window_offers_to_all_and_first_to_accept_wins(self):
        a, b, c = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        trip = self.trip()
        for member in (a, b, c):
            self.act("signup", trip, member)
        self.clock(START - timedelta(hours=12))
        self.act("dropout", trip, a)
        self.assertEqual(len(self.mail("offer")), 2)
        self.assertEqual(len(self.mail("late_dropout", BOSS)), 1)
        self.assertEqual(self.see(trip, c)["me"], {"status": "offered"})
        self.assertEqual(self.act("accept", trip, c), {"status": "going"})
        self.act("accept", trip, b, expect=409)
        self.assertEqual(self.see(trip, b)["me"], {"status": "waiting", "position": 1})

    def test_late_newcomer_queues_and_organiser_can_act_for_them(self):
        a, b, c = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        trip = self.trip(places=2)
        self.act("signup", trip, a, guest_name="Gil Green")
        self.act("signup", trip, b)
        self.clock(START - timedelta(hours=12))
        self.act("signup", trip, a, guest_name="")  # frees one place
        self.assertEqual(self.act("signup", trip, c), {"status": "waiting", "position": 2})
        self.assertEqual(len(self.mail("offer", c[2])), 1)
        self.call("POST", f"/trips/{trip}/accept", {"member_id": c[0]}, self.boss)
        seen = self.call("GET", f"/trips/{trip}", session=self.boss)
        self.assertEqual([p["member_id"] for p in seen["going"]], [a[0], c[0]])
        self.assertEqual([p["member_id"] for p in seen["waiting"]], [b[0]])
        self.assertEqual(seen["places_taken"], 2)

    def test_reminder_at_nine_club_time_once_per_start_time(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.clock(datetime(2027, 5, 8, 7, 59, 59, tzinfo=timezone.utc))
        time.sleep(1)
        self.assertEqual(self.mail("reminder"), [])
        self.clock(datetime(2027, 5, 8, 8, 0, tzinfo=timezone.utc))
        self.wait_for_mail(1, "reminder", a[2])
        self.assertEqual(self.mail("reminder", b[2]), [])
        self.act("dropout", trip, a)  # b moves up after the reminder time
        self.wait_for_mail(1, "reminder", b[2])
        self.call("PATCH", f"/trips/{trip}", {"starts_at": stamp(START + timedelta(hours=1))},
                  self.boss)
        self.wait_for_mail(2, "reminder", b[2])

    def test_empty_place_email_once_and_nothing_resent_after_restart(self):
        trip = self.trip()
        self.stop()
        self.clock(START - timedelta(hours=5))
        self.start()
        self.wait_for_mail(1, "empty_place", BOSS)
        self.stop()
        self.start()
        self.wait_for_mail(1, "empty_place", BOSS)
        self.clock(START)
        self.call("POST", f"/trips/{trip}/signup", {}, self.boss, expect=409)

    def test_removing_a_member(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        before = len(self.mail(to=a[2]))
        self.call("DELETE", f"/members/{a[0]}", session=self.boss)
        self.assertEqual(len(self.mail(to=a[2])), before)
        self.call("GET", "/trips", session=a[1], expect=401)
        self.assertEqual(self.see(trip, b)["me"]["status"], "going")
        again = self.call("POST", "/members", {"email": a[2].upper(), "name": "Ann", "phone": "1"},
                          self.boss, expect=201)
        self.assertEqual(again["id"], a[0])

    def test_refusals(self):
        a = self.member("Ann A")
        self.call("GET", "/trips", expect=401)
        self.call("POST", "/trips", {}, a[1], expect=403)
        self.call("POST", "/trips", {"title": "x", "starts_at": stamp(START), "places": 0},
                  self.boss, expect=400)
        self.call("POST", "/trips", [1], self.boss, expect=400)
        self.call("DELETE", "/members/1", session=self.boss, expect=409)
        trip = self.trip()
        self.act("signup", trip, a, expect=403, member_id=1)
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss)
        self.act("signup", trip, a, expect=409)
        self.assertTrue(self.call("GET", "/trips", session=a[1])["trips"][0]["cancelled"])


if __name__ == "__main__":
    unittest.main()
