"""Run with: python3 -m unittest discover -s tests

Starts the real server on a spare port with a clock we control.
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
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from club.wording import STANDARD  # noqa: E402

BOSS = "boss@example.org"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.data, True)
        self.clock("2027-04-01T08:00:00Z")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.login(BOSS)

    # -- helpers ------------------------------------------------------------------------------

    def start(self):
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data),
               "ORGANISER_EMAIL": BOSS}
        env.pop("MAIL_SENDER", None)
        self.server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                       stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        self.server.terminate()
        self.server.wait(5)

    def clock(self, text):
        (self.data / "now.txt").write_text(text)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session or self.boss)
        self.assertIn(status, (200, 201), reply)
        return reply

    def mail(self, kind=None, to=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = re.search(r"token=(\S+)", self.mail("login", email)[-1]["body"]).group(1)
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        made = self.ok("POST", "/members", {"email": email, "name": name, "phone": "0700 1"})
        return made["id"], self.login(email), email

    def trip(self, places=1, starts="2027-05-01T08:00:00Z"):
        return self.ok("POST", "/trips",
                       {"title": "Ridge walk", "starts_at": starts, "places": places})["id"]

    def book(self, who, trip, action="signup", **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, who[1])

    # -- tests --------------------------------------------------------------------------------

    def test_waiting_list_moves_up_and_double_dropout_is_fine(self):
        a, b, trip = self.member("Ann Able"), self.member("Bob Best"), self.trip()
        self.assertEqual(self.book(a, trip)[1], {"status": "going"})
        self.assertEqual(self.book(b, trip)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.book(a, trip, "dropout")[0], 200)
        self.assertEqual(self.book(a, trip, "dropout")[0], 200)
        self.assertEqual(self.book(b, trip)[1], {"status": "going"})
        self.assertEqual(len(self.mail("promoted", b[2])), 1)

    def test_pair_is_passed_over_but_stays_first(self):
        a, b, c = self.member("Ann Able"), self.member("Bob Best"), self.member("Cat Cole")
        trip = self.trip(places=2)
        self.book(a, trip, guest_name="Al")
        self.book(b, trip, guest_name="Bea")
        self.book(c, trip)
        self.book(a, trip, guest_name="")  # frees one place
        self.assertEqual(self.book(c, trip)[1], {"status": "going"})
        self.assertEqual(self.book(b, trip)[1]["position"], 1)

    def test_late_window_offers_and_pair_may_accept_alone(self):
        a, b, trip = self.member("Ann Able"), self.member("Bob Best"), self.trip()
        self.book(a, trip)
        self.book(b, trip, guest_name="Bea")
        self.clock("2027-04-30T12:00:00Z")
        self.book(a, trip, "dropout")
        self.assertEqual(len(self.mail("offer", b[2])), 1)
        self.assertTrue(self.mail("contact_offer", BOSS))
        self.assertEqual(self.book(a, trip)[1]["status"], "waiting")  # held for the queue
        self.assertEqual(self.book(b, trip, "accept")[1], {"status": "going"})
        self.assertEqual(self.book(a, trip, "accept")[0], 409)

    def test_reminder_once_across_restart_and_at_once_for_latecomers(self):
        a, b, trip = self.member("Ann Able"), self.member("Bob Best"), self.trip(places=5)
        self.book(a, trip)
        self.stop()
        self.clock("2027-04-29T08:00:00Z")  # 09:00 in London, two days before
        self.start()
        time.sleep(1)
        self.stop()
        self.start()
        time.sleep(1)
        self.assertEqual(len(self.mail("reminder", a[2])), 1)
        self.book(b, trip)
        self.assertEqual(len(self.mail("reminder", b[2])), 1)
        self.assertIn("09:00", self.mail("reminder", b[2])[0]["subject"])

    def test_members_see_short_names_and_never_phones(self):
        a, b, trip = self.member("Ann Able"), self.member("Mary Jane Oliver"), self.trip(places=5)
        self.book(b, trip, guest_name="Gus")
        seen = self.ok("GET", f"/trips/{trip}", session=a[1])
        self.assertNotIn("going", seen)
        self.book(a, trip)
        seen = self.ok("GET", f"/trips/{trip}", session=a[1])
        self.assertEqual(seen["going"], ["Mary O. + guest"])
        self.assertNotIn("0700", json.dumps(seen))
        self.assertEqual(seen["places_taken"], 3)

    def test_removal_organisers_and_login_limit(self):
        a, b, trip = self.member("Ann Able"), self.member("Bob Best"), self.trip()
        self.book(a, trip)
        self.book(b, trip)
        self.ok("DELETE", f"/members/{a[0]}")
        self.assertEqual(self.call("GET", "/trips", session=a[1])[0], 401)
        self.assertEqual(self.book(b, trip)[1], {"status": "going"})
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)
        for _ in range(5):
            self.assertEqual(self.call("POST", "/login/request", {"email": b[2]})[0], 200)
        self.assertEqual(len(self.mail("login", b[2])), 3)
        actions = [e["action"] for e in self.ok("GET", "/log")["entries"]]
        self.assertIn("place_released", actions)

    def test_failed_mail_keeps_the_signup_and_is_retried(self):
        a, trip = self.member("Ann Able"), self.trip()
        outbox = self.data / "outbox"
        outbox.rename(self.data / "kept")
        outbox.write_text("in the way")
        self.assertEqual(self.book(a, trip)[1], {"status": "going"})
        self.assertEqual(self.ok("GET", "/mail/failures")["failures"][0]["to"], a[2])
        outbox.unlink()
        self.clock("2027-04-01T08:05:00Z")
        time.sleep(1)
        self.assertEqual(len(self.mail("going", a[2])), 1)
        self.assertEqual(self.ok("GET", "/mail/failures")["failures"], [])

    def test_move_and_cancel(self):
        a, trip = self.member("Ann Able"), self.trip()
        self.book(a, trip)
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-08T08:00:00Z"})
        self.assertEqual(len(self.mail("moved", a[2])), 1)
        self.ok("POST", f"/trips/{trip}/cancel", {"reason": "Floods"})
        self.assertIn("Floods", self.mail("cancelled", a[2])[0]["body"])
        self.assertTrue(self.ok("GET", "/trips")["trips"][0]["cancelled"])
        self.assertEqual(self.book(a, trip, "dropout")[0], 409)


class WordingTest(unittest.TestCase):
    def test_template_files_start_as_the_standard_wording(self):
        for kind, text in STANDARD.items():
            self.assertEqual((ROOT / "templates" / f"{kind}.txt").read_text(), text, kind)


if __name__ == "__main__":
    unittest.main()
