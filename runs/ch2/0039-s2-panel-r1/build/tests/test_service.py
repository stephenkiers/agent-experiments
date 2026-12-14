"""End-to-end tests: each starts server.py and talks to it as a client would.

Run with: python3 -m unittest discover tests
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@club.example"
TRIP_AT = "2027-05-10T09:00:00Z"


class ServiceTest(unittest.TestCase):
    env = {}

    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.clock("2027-05-01T08:00:00Z")
        self.process = None
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.login(BOSS)

    def start(self):
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": self.data,
               "ORGANISER_EMAIL": BOSS, **self.env}
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(200):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        self.process.terminate()
        self.process.wait()

    def clock(self, now):
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(now)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session)
        self.assertLess(status, 300, reply)
        return reply

    def mails(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as handle:
                    found.append(json.load(handle))
        return [m for m in found
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        self.wait_for(lambda: self.mails("login", email))
        token = re.search(r"token=(\S+)", self.mails("login", email)[-1]["body"]).group(1)
        return self.ok("POST", "/login", {"token": token})["session"]

    def member(self, name):
        email = f"{name.split()[0].lower()}@club.example"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "phone": "0700"},
                            self.boss)["id"]
        return {"id": member_id, "email": email, "session": self.login(email)}

    def trip(self, places=1, starts_at=TRIP_AT):
        return self.ok("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                          "places": places}, self.boss)["id"]

    def signup(self, trip, member, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, member["session"])

    def drop(self, trip, member, **body):
        return self.call("POST", f"/trips/{trip}/dropout", body, member["session"])

    def show(self, trip, session=None):
        return self.ok("GET", f"/trips/{trip}", session=session or self.boss)

    def wait_for(self, check):
        deadline = time.time() + 2
        while not check():
            self.assertLess(time.time(), deadline, "did not happen within 2 seconds")
            time.sleep(0.05)


class Waiting(ServiceTest):
    def test_first_waiting_is_promoted_and_emailed(self):
        ann, bob, cat = map(self.member, ["Ann A", "Bob B", "Cat C"])
        trip = self.trip(places=1)
        self.assertEqual(self.signup(trip, ann)[1], {"status": "going"})
        self.assertEqual(self.signup(trip, bob)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, cat)[1], {"status": "waiting", "position": 2})
        self.assertEqual(self.drop(trip, ann)[0], 200)
        self.assertEqual([p["member_id"] for p in self.show(trip)["going"]], [bob["id"]])
        promoted = self.mails("promoted")
        self.assertEqual([m["to"] for m in promoted], [bob["email"]])
        self.assertEqual(promoted[0]["reply_to"], [BOSS])

    def test_late_window_offers_to_all_and_first_to_accept_wins(self):
        ann, bob, cat, dan = map(self.member, ["Ann A", "Bob B", "Cat C", "Dan D"])
        trip = self.trip(places=1)
        for person in (ann, bob, cat):
            self.signup(trip, person)
        self.clock("2027-05-09T12:00:00Z")
        self.drop(trip, ann)
        self.assertEqual(self.show(trip)["places_taken"], 0)
        self.assertEqual({m["to"] for m in self.mails("place_offered")},
                         {bob["email"], cat["email"]})
        self.assertEqual(self.signup(trip, dan)[1]["status"], "waiting")
        self.ok("POST", f"/trips/{trip}/accept", {}, cat["session"])
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, bob["session"])[0], 409)
        self.assertTrue(self.mails("organiser_notice", BOSS))

    def test_pair_is_passed_over_and_keeps_their_turn(self):
        ann, bob, cat, dan = map(self.member, ["Ann A", "Bob B", "Cat C", "Dan D"])
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.signup(trip, cat, guest_name="Gus")
        self.signup(trip, dan)
        self.drop(trip, ann)
        view = self.show(trip)
        self.assertEqual([p["member_id"] for p in view["going"]], [bob["id"], dan["id"]])
        self.assertEqual([p["member_id"] for p in view["waiting"]], [cat["id"]])
        self.drop(trip, bob)
        self.drop(trip, dan)
        self.assertEqual(self.show(trip)["places_taken"], 2)

    def test_guest_refused_when_full_and_booking_unchanged(self):
        ann = self.member("Ann A")
        trip = self.trip(places=1)
        self.signup(trip, ann)
        self.assertEqual(self.signup(trip, ann, guest_name="Gus")[0], 409)
        self.assertEqual(self.show(trip)["places_taken"], 1)

    def test_reducing_places_keeps_everyone(self):
        ann, bob = map(self.member, ["Ann A", "Bob B"])
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.ok("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.show(trip)["places_taken"], 2)


class Rules(ServiceTest):
    def test_who_sees_what(self):
        ann, bob, cat = map(self.member, ["Ann Archer", "Mary O'Brien", "Cat C"])
        trip = self.trip(places=5)
        self.signup(trip, ann)
        self.signup(trip, bob, guest_name="Gus")
        self.assertEqual(self.show(trip, ann["session"])["going"], ["Mary O. + guest"])
        outsider = self.show(trip, cat["session"])
        self.assertNotIn("going", outsider)
        self.assertNotIn("0700", json.dumps(outsider))
        self.assertEqual(outsider["places_taken"], 3)

    def test_login_is_private_and_limited(self):
        stranger = self.ok("POST", "/login/request", {"email": "who@else.example"})
        member = self.ok("POST", "/login/request", {"email": BOSS})
        self.assertEqual(stranger, member)
        for _ in range(5):
            self.ok("POST", "/login/request", {"email": " BOSS@club.example "})
        self.assertEqual(len(self.mails("login", BOSS)), 3)
        self.assertEqual(self.mails(to="who@else.example"), [])

    def test_duplicate_address_and_last_organiser(self):
        self.member("Ann A")
        self.assertEqual(self.call("POST", "/members", {
            "email": " ANN@club.example", "name": "Other"}, self.boss)[0], 409)
        me = self.ok("GET", "/me", session=self.boss)["id"]
        self.assertEqual(self.call("DELETE", f"/members/{me}", session=self.boss)[0], 409)

    def test_removed_member_is_logged_out_without_email(self):
        ann, bob = map(self.member, ["Ann A", "Bob B"])
        trip = self.trip(places=1)
        self.signup(trip, ann)
        self.signup(trip, bob)
        before = len(self.mails(to=ann["email"]))
        self.ok("DELETE", f"/members/{ann['id']}", session=self.boss)
        self.assertEqual(self.call("GET", "/trips", session=ann["session"])[0], 401)
        self.assertEqual(len(self.mails(to=ann["email"])), before)
        self.assertEqual(self.show(trip)["going"][0]["member_id"], bob["id"])

    def test_on_behalf_is_emailed_and_logged(self):
        ann = self.member("Ann A")
        trip = self.trip()
        body = {"member_id": ann["id"]}
        self.ok("POST", f"/trips/{trip}/signup", body, self.boss)
        self.ok("POST", f"/trips/{trip}/dropout", body, self.boss)
        self.assertEqual(len(self.mails("signed_up", ann["email"])), 1)
        self.assertEqual(len(self.mails("dropped", ann["email"])), 1)
        actions = [e["action"] for e in self.ok("GET", "/log", session=self.boss)["log"]]
        self.assertIn("dropped_out", actions)

    def test_cancel_and_start(self):
        ann, bob = map(self.member, ["Ann A", "Bob B"])
        cancelled, started = self.trip(), self.trip()
        self.signup(cancelled, ann)
        self.signup(cancelled, bob)
        self.signup(started, ann)
        self.ok("POST", f"/trips/{cancelled}/cancel", {}, self.boss)
        self.assertEqual(len(self.mails("trip_cancelled")), 2)
        listed = self.ok("GET", "/trips", session=ann["session"])["trips"]
        self.assertTrue(listed[0]["cancelled"])
        self.clock(TRIP_AT)
        status, reply = self.drop(started, ann)
        self.assertEqual(status, 409)
        self.assertIn("started", reply["error"])
        self.assertEqual(self.ok("GET", "/trips", session=ann["session"])["trips"], [])


class Reminders(ServiceTest):
    def test_sent_once_at_nine_local_and_to_latecomers(self):
        ann, bob = map(self.member, ["Ann A", "Bob B"])
        trip = self.trip(places=5)
        self.signup(trip, ann)
        self.clock("2027-05-08T07:59:00Z")  # 08:59 in London
        time.sleep(0.6)
        self.assertEqual(self.mails("reminder"), [])
        self.clock("2027-05-08T08:00:00Z")
        self.wait_for(lambda: self.mails("reminder"))
        self.assertIn("at 10:00", self.mails("reminder")[0]["body"])
        self.signup(trip, bob)
        self.assertEqual(len(self.mails("reminder", bob["email"])), 1)
        self.stop()
        self.start()
        time.sleep(0.6)
        self.assertEqual(len(self.mails("reminder")), 2)

    def test_missed_while_down_is_sent_on_restart(self):
        ann = self.member("Ann A")
        self.signup(self.trip(), ann)
        self.stop()
        self.clock("2027-05-09T08:00:00Z")
        self.start()
        self.wait_for(lambda: self.mails("reminder"))

    def test_new_date_gets_a_new_reminder(self):
        ann = self.member("Ann A")
        trip = self.trip()
        self.signup(trip, ann)
        self.clock("2027-05-08T09:00:00Z")
        self.wait_for(lambda: self.mails("reminder"))
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-20T09:00:00Z"}, self.boss)
        self.assertEqual(len(self.mails("trip_changed")), 1)
        self.clock("2027-05-18T09:00:00Z")
        self.wait_for(lambda: len(self.mails("reminder")) == 2)


class BrokenMail(ServiceTest):
    env = {"MAIL_SENDER": "tests.flaky_sender:make", "PYTHONPATH": ROOT}

    def test_action_goes_through_and_failure_is_listed(self):
        ann = self.member("Ann A")
        trip = self.trip()
        open(os.path.join(self.data, "mail-down"), "w").close()
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann["id"]}, self.boss)
        self.assertEqual(self.show(trip)["places_taken"], 1)
        failed = self.ok("GET", "/mail/failures", session=self.boss)["failures"]
        self.assertEqual([f["kind"] for f in failed], ["signed_up"])
        os.remove(os.path.join(self.data, "mail-down"))
        self.clock("2027-05-01T08:05:00Z")
        self.wait_for(lambda: self.mails("signed_up"))
        self.assertEqual(self.ok("GET", "/mail/failures", session=self.boss)["failures"], [])


if __name__ == "__main__":
    unittest.main()
