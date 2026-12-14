"""End-to-end tests: python3 -m unittest discover tests

They start server.py on a free port. Where listening is not permitted (some
sandboxes), they run the same app and HTTP handler in this process instead.
"""

import datetime as dt
import glob
import http.client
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from club import api  # noqa: E402


def can_listen():
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
        return True
    except PermissionError:
        return False


LISTEN = can_listen()


class PairConnection(http.client.HTTPConnection):
    """Talks to the real request handler over a socket pair."""

    def __init__(self, handler):
        super().__init__("in-process", timeout=5)
        self.handler = handler

    def connect(self):
        self.sock, far = socket.socketpair()

        def serve():
            with far:
                self.handler(far, ("127.0.0.1", 0), None)

        threading.Thread(target=serve, daemon=True).start()

BOSS = "boss@example.org"
START = dt.datetime(2027, 5, 1, 8, 0)


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp()
        if LISTEN:
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                self.port = s.getsockname()[1]
        self.seen = set()
        self.clock(START - dt.timedelta(days=30))
        self.start()
        self.boss = self.login(BOSS)

    def tearDown(self):
        self.stop()
        shutil.rmtree(self.data)

    # --- helpers ---
    def start(self):
        if not LISTEN:
            app = self.app = api.build_app(self.data, BOSS)
            self.handler = api.make_handler(app)
            self.halt = threading.Event()
            self.threads = [threading.Thread(target=f, args=a, daemon=True) for f, a in (
                (api.timed_loop, (app, self.halt)), (app.mailer.run_forever, (self.halt,)))]
            for thread in self.threads:
                thread.start()
            return
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": self.data,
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
        if not LISTEN:
            self.halt.set()
            for thread in self.threads:
                thread.join()
            self.app.db.close()
            return
        self.server.terminate()
        self.server.wait()

    def clock(self, moment):
        with open(os.path.join(self.data, "now.txt"), "w") as f:
            f.write(moment.strftime("%Y-%m-%dT%H:%M:%SZ"))

    def call(self, method, path, body=None, who=None):
        if LISTEN:
            connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        else:
            connection = PairConnection(self.handler)
        try:
            connection.request(method, path, None if body is None else json.dumps(body),
                               {"Authorization": f"Bearer {who}"} if who else {})
            reply = connection.getresponse()
            return reply.status, json.load(reply)
        finally:
            connection.close()

    def ok(self, method, path, body=None, who=None):
        status, reply = self.call(method, path, body, who)
        self.assertLess(status, 300, reply)
        return reply

    def mail(self):
        """Emails written since the last look, as (to, kind) -> message."""
        found = {}
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            if path not in self.seen:
                self.seen.add(path)
                with open(path) as f:
                    message = json.load(f)
                found[message["to"], message["kind"]] = message
        return found

    def login(self, email):
        self.mail()
        self.ok("POST", "/login/request", {"email": email})
        body = self.mail()[email, "login"]["body"]
        token = body.split("https://club.example/login?token=")[1].split()[0]
        return self.ok("POST", "/login", {"token": token})["session"]

    def member(self, name):
        email = f"{name.lower()}@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": f"{name} Smith",
                                                 "phone": "0123"}, self.boss)["id"]
        return {"id": member_id, "email": email, "session": self.login(email)}

    def trip(self, places):
        return self.ok("POST", "/trips", {"title": "Ridge walk", "places": places,
                                          "starts_at": START.isoformat() + "Z"}, self.boss)["id"]

    def act(self, trip, action, person, **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, person["session"])

    def show(self, trip, session=None):
        return self.ok("GET", f"/trips/{trip}", who=session or self.boss)

    # --- tests ---
    def test_waiting_list_and_privacy(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        trip = self.trip(1)
        self.assertEqual(self.act(trip, "signup", ann)[1], {"status": "going"})
        self.assertEqual(self.act(trip, "signup", bob)[1], {"status": "waiting", "position": 1})
        self.assertNotIn("going", self.show(trip, bob["session"]))
        self.mail()
        self.assertEqual(self.act(trip, "dropout", ann)[0], 200)
        self.assertEqual(self.act(trip, "dropout", ann), (200, {"status": "none"}))
        message = self.mail()[bob["email"], "promoted"]
        self.assertEqual(message["reply_to"], [BOSS])
        self.assertIn("09:00", message["body"])  # 08:00 UTC is 09:00 in London in May
        self.assertEqual(self.show(trip)["going"][0]["phone"], "0123")

    def test_single_place_is_offered_to_pairs_in_turn(self):
        ann, bob, cat, dan = (self.member(n) for n in ("Ann", "Bob", "Cat", "Dan"))
        trip = self.trip(2)
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.act(trip, "signup", cat, guest_name="Cy")
        self.act(trip, "signup", dan, guest_name="Di")
        self.mail()
        self.act(trip, "dropout", ann)
        self.assertIn((cat["email"], "offer"), self.mail())
        eve = self.member("Eve")
        self.assertEqual(self.act(trip, "signup", eve)[1]["status"], "waiting")
        self.act(trip, "dropout", eve)
        self.clock(START - dt.timedelta(days=30) + dt.timedelta(hours=25))
        time.sleep(1.2)
        self.assertIn((dan["email"], "offer"), self.mail())
        self.assertEqual(self.act(trip, "accept", cat)[0], 409)
        self.assertEqual(self.act(trip, "accept", dan), (200, {"status": "going"}))
        self.assertEqual(self.show(trip)["places_taken"], 2)

    def test_pair_is_passed_over_but_keeps_first_place_in_line(self):
        ann, bob, cat, dan = (self.member(n) for n in ("Ann", "Bob", "Cat", "Dan"))
        trip = self.trip(2)
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.act(trip, "signup", cat, guest_name="Cy")
        self.act(trip, "signup", dan)
        self.act(trip, "dropout", ann)
        going = [p["member_id"] for p in self.show(trip)["going"]]
        self.assertEqual(going, [bob["id"], dan["id"]])
        self.assertEqual(self.show(trip)["waiting"][0]["member_id"], cat["id"])

    def test_last_day_is_first_to_accept(self):
        ann, bob, cat = (self.member(n) for n in ("Ann", "Bob", "Cat"))
        trip = self.trip(1)
        for person in (ann, bob, cat):
            self.act(trip, "signup", person)
        self.clock(START - dt.timedelta(hours=10))
        self.mail()
        self.act(trip, "dropout", ann)
        sent = self.mail()
        self.assertIn((bob["email"], "place_free"), sent)
        self.assertIn((cat["email"], "place_free"), sent)
        self.assertIn((BOSS, "contact_dropout"), sent)
        self.assertEqual(self.act(trip, "accept", cat), (200, {"status": "going"}))
        self.assertIn((cat["email"], "reminder"), self.mail())
        self.assertEqual(self.act(trip, "accept", bob)[0], 409)
        self.clock(START)
        self.assertEqual(self.act(trip, "dropout", cat)[0], 409)

    def test_reminder_sent_once_on_time_even_across_restart(self):
        ann = self.member("Ann")
        trip = self.trip(5)
        self.act(trip, "signup", ann)
        self.clock(dt.datetime(2027, 4, 29, 7, 59))
        time.sleep(1.2)
        self.assertNotIn((ann["email"], "reminder"), self.mail())
        self.clock(dt.datetime(2027, 4, 29, 8, 0))  # 09:00 in London
        time.sleep(1.5)
        self.assertIn((ann["email"], "reminder"), self.mail())
        self.stop()
        self.start()
        time.sleep(1.2)
        self.assertNotIn((ann["email"], "reminder"), self.mail())

    def test_failed_mail_is_listed_and_retried(self):
        ann = self.member("Ann")
        trip = self.trip(5)
        outbox = os.path.join(self.data, "outbox")
        shutil.rmtree(outbox)
        open(outbox, "w").close()  # the mail service is "down"
        self.assertEqual(self.act(trip, "signup", ann), (200, {"status": "going"}))
        failures = self.ok("GET", "/mail/failures", who=self.boss)["failures"]
        self.assertEqual([f["to"] for f in failures], [ann["email"]])
        os.remove(outbox)
        self.clock(START - dt.timedelta(days=30) + dt.timedelta(minutes=6))
        time.sleep(1.2)
        self.assertIn((ann["email"], "signed_up"), self.mail())
        self.assertEqual(self.ok("GET", "/mail/failures", who=self.boss)["failures"], [])

    def test_members_and_guests(self):
        ann = self.member("Ann")
        status, _ = self.call("POST", "/members",
                              {"email": " ANN@example.org ", "name": "A"}, self.boss)
        self.assertEqual(status, 409)
        trip = self.trip(1)
        self.act(trip, "signup", ann)
        self.assertEqual(self.act(trip, "signup", ann, guest_name="Gil")[0], 409)
        self.assertEqual(self.call("GET", "/log", who=ann["session"])[0], 403)
        self.ok("DELETE", f"/members/{ann['id']}", who=self.boss)
        self.assertEqual(self.call("GET", "/trips", who=ann["session"])[0], 401)
        self.assertEqual(self.show(trip)["places_taken"], 0)


if __name__ == "__main__":
    unittest.main()
