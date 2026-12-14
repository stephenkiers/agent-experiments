"""End-to-end tests against a real server. Run: python3 -m unittest discover tests"""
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
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.data, True)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.clock("2027-05-01T08:00:00Z")
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.login(BOSS)

    # --- helpers

    def start(self):
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data),
               "ORGANISER_EMAIL": BOSS}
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
        self.server.wait()

    def clock(self, now):
        (self.data / "now.txt").write_text(now)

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
            with error:
                return error.code, json.load(error)

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session)
        self.assertLess(status, 300, reply)
        return reply

    def mails(self, kind=None, to=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def clear_mail(self):
        for path in (self.data / "outbox").glob("*.json"):
            path.unlink()

    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        body = self.mails("login", email)[-1]["body"]
        token = body.split("login?token=")[1].split()[0]
        return self.ok("POST", "/login", {"token": token})["session"]

    def member(self, name, organiser=False):
        email = name.split()[0].lower() + "@example.org"
        member_id = self.ok("POST", "/members", {
            "email": email, "name": name, "phone": "0700 " + name, "organiser": organiser},
            self.boss)["id"]
        return member_id, self.login(email), email

    def trip(self, places=1, starts_at="2027-05-10T10:00:00Z"):
        return self.ok("POST", "/trips", {"title": "Ridge", "starts_at": starts_at,
                                          "places": places}, self.boss)["id"]

    def signup(self, trip, session, **body):
        return self.ok("POST", f"/trips/{trip}/signup", body, session)

    def view(self, trip, session):
        return self.ok("GET", f"/trips/{trip}", session=session)

    def wait_for(self, check):
        deadline = time.time() + 2
        while not check():
            self.assertLess(time.time(), deadline, "timed out")
            time.sleep(0.05)

    # --- tests

    def test_login_is_private_and_limited(self):
        self.clear_mail()
        replies = [self.call("POST", "/login/request", {"email": e})
                   for e in (BOSS, "nobody@example.org")]
        self.assertEqual(replies[0], replies[1])
        for _ in range(5):
            self.ok("POST", "/login/request", {"email": " Boss@Example.org "})
        self.assertEqual(len(self.mails("login")), 2)  # one already used in setUp
        self.clock("2027-05-01T09:00:01Z")
        self.ok("POST", "/login/request", {"email": BOSS})
        self.assertEqual(len(self.mails("login")), 3)

    def test_waiting_list_skips_a_pair_that_does_not_fit(self):
        _, ann, _ = self.member("Ann Ash")
        _, bob, _ = self.member("Bob Birch")
        cat_id, cat, cat_mail = self.member("Cat Cole")
        trip = self.trip(places=1)
        self.assertEqual(self.signup(trip, ann), {"status": "going"})
        self.assertEqual(self.signup(trip, bob, guest_name="Bea"),
                         {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, cat), {"status": "waiting", "position": 2})
        self.ok("POST", f"/trips/{trip}/dropout", {}, ann)
        self.assertEqual(self.view(trip, cat)["status"], "going")
        self.assertEqual(self.view(trip, bob)["position"], 1)
        self.assertEqual(len(self.mails("promoted", cat_mail)), 1)
        self.assertEqual(self.mails("promoted")[0]["reply_to"], [BOSS])

    def test_privacy_and_guests(self):
        _, ann, _ = self.member("Ann Ash")
        _, bob, _ = self.member("Bob Birch")
        trip = self.trip(places=3)
        self.signup(trip, ann)
        self.signup(trip, bob, guest_name="Secret Guest")
        seen = self.view(trip, ann)
        self.assertEqual(seen["going"], ["Bob B. + guest"])
        self.assertNotIn("0700", json.dumps(seen))
        self.assertNotIn("Secret", json.dumps(seen))
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup",
                                   {"guest_name": "Gus"}, ann)[0], 409)
        self.assertEqual(self.view(trip, self.boss)["places_taken"], 3)
        self.ok("POST", f"/trips/{trip}/dropout", {"guest_only": True}, bob)
        self.signup(trip, ann, guest_name="Gus")
        self.assertEqual(self.view(trip, self.boss)["places_taken"], 3)

    def test_late_window_first_to_accept(self):
        _, ann, _ = self.member("Ann Ash")
        _, bob, bob_mail = self.member("Bob Birch")
        _, cat, cat_mail = self.member("Cat Cole")
        _, dan, _ = self.member("Dan Dale")
        trip = self.trip(places=1)
        self.signup(trip, ann)
        self.signup(trip, bob, guest_name="Bea")
        self.signup(trip, cat)
        self.clock("2027-05-09T12:00:00Z")
        self.ok("POST", f"/trips/{trip}/dropout", {}, ann)
        self.assertEqual({m["to"] for m in self.mails("place_free")}, {bob_mail, cat_mail})
        self.assertEqual(len(self.mails("contact_dropout", BOSS)), 1)
        self.assertEqual(self.signup(trip, dan)["status"], "waiting")
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, bob)[0], 409)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", {}, cat), {"status": "going"})
        self.assertEqual(len(self.mails("reminder", cat_mail)), 1)
        self.ok("PATCH", f"/trips/{trip}", {"places": 4}, self.boss)
        self.assertEqual(len(self.mails("contact_place_free", BOSS)), 1)

    def test_reminder_timing_restart_and_time_change(self):
        _, ann, ann_mail = self.member("Ann Ash")
        trip = self.trip()
        self.signup(trip, ann)
        self.clock("2027-05-08T07:59:59Z")          # 09:00 in London is 08:00 UTC
        time.sleep(1)
        self.assertEqual(self.mails("reminder"), [])
        self.clock("2027-05-08T08:00:00Z")
        self.wait_for(lambda: self.mails("reminder", ann_mail))
        self.stop()
        self.start()
        time.sleep(1)
        self.assertEqual(len(self.mails("reminder")), 1)
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-09T10:00:00Z"}, self.boss)
        self.assertEqual(len(self.mails("reminder")), 2)
        self.assertIn("11:00", self.mails("time_changed")[0]["body"])

    def test_failed_mail_keeps_the_signup_and_is_retried(self):
        _, ann, ann_mail = self.member("Ann Ash")
        trip = self.trip()
        shutil.rmtree(self.data / "outbox")
        (self.data / "outbox").write_text("in the way")
        self.assertEqual(self.signup(trip, ann), {"status": "going"})
        failures = self.ok("GET", "/mail/failures", session=self.boss)["failures"]
        self.assertEqual([f["to"] for f in failures], [ann_mail])
        (self.data / "outbox").unlink()
        self.clock("2027-05-01T08:01:00Z")
        self.wait_for(lambda: self.mails("signed_up", ann_mail))
        self.wait_for(lambda: not self.ok("GET", "/mail/failures", session=self.boss)["failures"])

    def test_removing_erasing_and_the_last_organiser(self):
        ann_id, ann, ann_mail = self.member("Ann Ash")
        _, bob, _ = self.member("Bob Birch")
        trip = self.trip()
        self.signup(trip, ann, guest_name=None)
        self.signup(trip, bob)
        self.clear_mail()
        self.ok("DELETE", f"/members/{ann_id}", session=self.boss)
        self.assertEqual(self.mails(to=ann_mail), [])
        self.assertEqual(self.view(trip, bob)["status"], "going")
        self.assertEqual(self.call("GET", "/trips", session=ann)[0], 401)
        self.ok("POST", f"/members/{ann_id}/erase", {}, self.boss)
        self.assertNotIn("Ann", json.dumps(self.ok("GET", "/log", session=self.boss)))
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)
        self.assertEqual(self.call("GET", "/log", session=bob)[0], 403)

    def test_organiser_limits_cancel_and_started_trips(self):
        ann_id, ann, _ = self.member("Ann Ash")
        bob_id, bob, _ = self.member("Bob Birch")
        trip = self.trip(places=1)
        self.signup(trip, self.boss, member_id=ann_id)
        self.assertEqual(self.signup(trip, self.boss, member_id=bob_id)["status"], "waiting")
        self.signup(trip, self.boss, member_id=bob_id, over_limit=True)
        self.assertEqual(self.view(trip, self.boss)["places_taken"], 2)
        self.ok("POST", f"/trips/{trip}/cancel", {"reason": "Flood"}, self.boss)
        self.assertEqual(len(self.mails("cancelled")), 2)
        self.assertTrue(self.ok("GET", "/trips", session=ann)["trips"][0]["cancelled"])
        other = self.trip()
        self.clock("2027-05-10T10:00:00Z")
        status, reply = self.call("POST", f"/trips/{other}/signup", {}, ann)
        self.assertEqual(status, 409)
        self.assertIn("started", reply["error"])

    def test_bad_requests_are_refused_with_json(self):
        for method, path, body in (
                ("POST", "/trips", {"title": "x", "starts_at": "soon", "places": 1}),
                ("POST", "/trips", {"title": "x", "starts_at": "2027-06-01T10:00:00Z",
                                    "places": True}),
                ("POST", "/members", {"email": "nope", "name": "x"}),
                ("POST", "/members", {"email": "B OSS@example.org", "name": "x"}),
                ("POST", "/members", []),
                ("GET", "/trips/999", None),
                ("PUT", "/trips", None)):
            status, reply = self.call(method, path, body, self.boss)
            self.assertTrue(400 <= status < 500, (method, path, body, status))
            self.assertIn("error", reply)


if __name__ == "__main__":
    unittest.main()
