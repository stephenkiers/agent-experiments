"""Runs the real server and talks to it over HTTP: python3 -m unittest discover tests"""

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
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        self.data.mkdir()
        self.at("2027-04-01T12:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.server = None
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.login(BOSS)

    # helpers

    def start(self, **env):
        self.server = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data),
                 "ORGANISER_EMAIL": BOSS, **env})
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("the server did not start")

    def stop(self):
        self.server.terminate()
        self.server.wait()

    def at(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, body=None, session=None):
        headers = {"Authorization": f"Bearer {session}"} if session else {}
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method, headers=headers,
            data=None if body is None else json.dumps(body).encode())
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session)
        self.assertLess(status, 300, reply)
        return reply

    def mail(self, kind=None, to=None):
        found = [json.loads(p.read_text()) for p in sorted(self.data.glob("outbox/*.json"))]
        return [m for m in found
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        token = self.mail("login", email)[-1]["body"].split("?token=")[1].split()[0]
        return self.ok("POST", "/login", {"token": token})["session"]

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "phone": "0123"},
                            self.boss)["id"]
        return {"id": member_id, "email": email, "session": self.login(email)}

    def trip(self, places=1, starts_at="2027-05-01T08:00:00Z"):
        return self.ok("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                          "places": places}, self.boss)["id"]

    def act(self, who, trip, action="signup", **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, who["session"])

    def show(self, session, trip):
        return self.ok("GET", f"/trips/{trip}", session=session)


class Places(ServiceTest):
    def test_freed_place_goes_to_first_waiting_and_skips_a_pair(self):
        ann, bob, cat, dan = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D"))
        trip = self.trip(places=2)
        self.act(ann, trip)
        self.act(bob, trip)
        self.assertEqual(self.act(cat, trip, guest_name="Gus")[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.act(dan, trip)[1], {"status": "waiting", "position": 2})
        self.act(ann, trip, "dropout")
        self.assertEqual(self.show(dan["session"], trip)["my_status"], "going")
        self.assertEqual(self.show(cat["session"], trip)["my_position"], 1)
        self.act(bob, trip, "dropout")
        self.act(dan, trip, "dropout")
        self.assertEqual(self.show(cat["session"], trip)["my_status"], "going")
        self.assertEqual(self.show(self.boss, trip)["places_taken"], 2)
        self.assertEqual(len(self.mail("promoted")), 2)

    def test_late_window_needs_accepting(self):
        ann, bob, cat = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        trip = self.trip()
        self.act(ann, trip)
        self.act(bob, trip)
        self.at("2027-04-30T10:00:00Z")
        self.act(ann, trip, "dropout")
        self.assertEqual(self.show(bob["session"], trip)["my_status"], "waiting")
        self.assertEqual(len(self.mail("offer", bob["email"])), 1)
        self.assertEqual(self.act(cat, trip)[1]["status"], "waiting")
        self.assertEqual(self.act(cat, trip, "accept")[1], {"status": "going"})
        self.assertEqual(self.act(bob, trip, "accept")[0], 409)

    def test_refused_guest_and_over_full_trip(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=2)
        self.act(ann, trip)
        self.act(bob, trip)
        self.assertEqual(self.act(ann, trip, guest_name="Gus")[0], 409)
        self.ok("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.show(self.boss, trip)["places_taken"], 2)

    def test_started_trip_is_closed(self):
        ann = self.member("Ann A")
        trip = self.trip()
        self.act(ann, trip)
        self.at("2027-05-01T08:00:00Z")
        status, reply = self.act(ann, trip, "dropout")
        self.assertEqual(status, 409)
        self.assertIn("started", reply["error"])
        self.assertEqual(self.ok("GET", "/trips", session=self.boss)["trips"], [])


class Privacy(ServiceTest):
    def test_what_members_can_see(self):
        ann, mary, bob = (self.member(n) for n in ("Ann Archer", "Mary Oldfield", "Bob B"))
        trip = self.trip(places=3)
        self.act(ann, trip)
        self.act(mary, trip, guest_name="Gus Guest")
        self.assertEqual(self.show(ann["session"], trip)["going"], [{"name": "Mary O. + guest"}])
        outsider = self.show(bob["session"], trip)
        self.assertNotIn("going", outsider)
        self.assertEqual(outsider["going_count"], 3)
        self.assertEqual(self.call("GET", "/log", session=bob["session"])[0], 403)
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {"member_id": ann["id"]},
                                   bob["session"])[0], 403)

    def test_login_is_limited_and_does_not_reveal_members(self):
        replies = [self.ok("POST", "/login/request", {"email": e})
                   for e in ["nobody@example.org"] + [" BOSS@example.org "] * 4]
        self.assertEqual(len({json.dumps(r) for r in replies}), 1)
        self.assertEqual(len(self.mail("login")), 3)  # one in setUp and two more

    def test_removed_member(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.act(ann, trip)
        self.act(bob, trip)
        before = len(self.mail(to=ann["email"]))
        self.ok("DELETE", f"/members/{ann['id']}", session=self.boss)
        self.assertEqual(self.call("GET", "/trips", session=ann["session"])[0], 401)
        self.assertEqual(self.show(bob["session"], trip)["my_status"], "going")
        self.assertEqual(len(self.mail(to=ann["email"])), before)
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)


class Reminders(ServiceTest):
    def test_sent_once_at_nine_club_time_and_after_a_restart(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=2)
        self.act(ann, trip)
        self.at("2027-04-29T07:59:00Z")  # 08:59 in London
        time.sleep(1.2)
        self.assertEqual(self.mail("reminder"), [])
        self.stop()
        self.at("2027-04-29T08:00:00Z")
        self.start()
        time.sleep(1.5)
        self.assertEqual(len(self.mail("reminder", ann["email"])), 1)
        self.act(bob, trip)  # late sign-up: reminded straight away
        self.assertEqual(len(self.mail("reminder", bob["email"])), 1)
        self.stop()
        self.start()
        time.sleep(1.2)
        self.assertEqual(len(self.mail("reminder")), 2)

    def test_new_date_means_a_new_reminder(self):
        ann = self.member("Ann A")
        trip = self.trip()
        self.act(ann, trip)
        self.at("2027-04-29T09:00:00Z")
        time.sleep(1.2)
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-06-01T08:00:00Z"}, self.boss)
        self.at("2027-05-30T09:00:00Z")
        time.sleep(1.2)
        reminders = self.mail("reminder")
        self.assertEqual(len(reminders), 2)
        self.assertIn("09:00", reminders[-1]["body"])
        self.assertEqual(reminders[-1]["reply_to"], [BOSS])


class Failures(ServiceTest):
    def test_broken_mail_does_not_lose_a_sign_up(self):
        ann = self.member("Ann A")
        trip = self.trip()
        outbox = self.data / "outbox"
        outbox.rename(self.data / "sent-so-far")
        outbox.write_text("not a folder")
        self.assertEqual(self.act(ann, trip)[1], {"status": "going"})
        failures = self.ok("GET", "/mail/failures", session=self.boss)["failures"]
        self.assertEqual([f["to"] for f in failures], [ann["email"]])
        outbox.unlink()
        self.at("2027-04-01T12:05:00Z")
        time.sleep(1.2)
        self.assertEqual(len(self.mail("signup")), 1)
        self.assertEqual(self.ok("GET", "/mail/failures", session=self.boss)["failures"], [])


if __name__ == "__main__":
    unittest.main()
