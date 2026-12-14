"""End-to-end tests: a real server, driven over HTTP, with a moved clock."""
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@example.org"
TRIP_TIME = "2027-05-10T10:00:00Z"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Server:
    def __init__(self, data_dir, **env):
        self.data = data_dir
        self.port = free_port()
        environment = {**os.environ, "DATA_DIR": data_dir, "PORT": str(self.port),
                       "ORGANISER_EMAIL": BOSS, "PYTHONDONTWRITEBYTECODE": "1", **env}
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT,
                                        env=environment, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("server did not start")

    def stop(self):
        self.process.terminate()
        self.process.wait(10)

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
            return error.code, json.load(error)

    def clock(self, text):
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(text)

    def mail(self, kind=None, to=None):
        outbox = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(outbox)) if os.path.isdir(outbox) else []:
            with open(os.path.join(outbox, name), encoding="utf-8") as handle:
                message = json.load(handle)
            if kind in (None, message["kind"]) and to in (None, message["to"]):
                found.append(message)
        return found

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        body = self.mail("login", email)[-1]["body"]
        token = body.split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})[1]["session"]


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.data = os.path.join(self.folder, "data")
        os.makedirs(self.data)
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write("2027-05-01T08:00:00Z")
        self.server = self.start(self.data)
        self.boss = self.server.login(BOSS)

    def start(self, data, **env):
        server = Server(data, **env)
        self.addCleanup(server.stop)
        return server

    def ok(self, method, path, body=None, session=None, status=200):
        code, reply = self.server.call(method, path, body, session or self.boss)
        self.assertEqual(code, status, reply)
        return reply

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        made = self.ok("POST", "/members", {"email": email, "name": name, "phone": "0700"},
                       status=201)
        return made["id"], self.server.login(email), email

    def trip(self, places):
        return self.ok("POST", "/trips", {"title": "Ridge walk", "starts_at": TRIP_TIME,
                                          "places": places}, status=201)["id"]

    def signup(self, trip, who, **body):
        return self.ok("POST", f"/trips/{trip}/signup", body, who[1])

    def status(self, trip, who):
        return self.ok("GET", f"/trips/{trip}", session=who[1])["your_booking"]["status"]

    def test_waiting_list_passes_over_a_pair_then_promotes_it(self):
        trip = self.trip(2)
        ann, bob, cat, dan = [self.member(n) for n in
                              ("Ann Ash", "Bob Birch", "Cat Cole", "Dan Dale")]
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.assertEqual(self.signup(trip, cat, guest_name="Guy")["position"], 1)
        self.assertEqual(self.signup(trip, dan)["position"], 2)
        self.ok("POST", f"/trips/{trip}/dropout", {}, ann[1])
        self.assertEqual(self.status(trip, dan), "going")
        self.assertEqual(self.status(trip, cat), "waiting")
        self.ok("POST", f"/trips/{trip}/dropout", {}, bob[1])
        self.ok("POST", f"/trips/{trip}/dropout", {}, dan[1])
        self.assertEqual(self.status(trip, cat), "going")
        # a second click is not an error
        self.ok("POST", f"/trips/{trip}/dropout", {}, dan[1])

    def test_late_places_are_offered_and_first_to_accept_wins(self):
        trip = self.trip(1)
        ann, bob, cat = [self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole")]
        for who in (ann, bob, cat):
            self.signup(trip, who)
        self.server.clock("2027-05-09T12:00:00Z")
        self.ok("POST", f"/trips/{trip}/dropout", {}, ann[1])
        self.assertEqual(len(self.server.mail("place_offer")), 2)
        self.assertEqual(self.status(trip, bob), "waiting")
        self.ok("POST", f"/trips/{trip}/accept", {}, cat[1])
        self.ok("POST", f"/trips/{trip}/accept", {}, bob[1], status=409)
        self.assertTrue(self.server.mail("organiser_notice", BOSS))

    def test_guest_cannot_be_added_to_a_full_trip_and_limit_is_not_exceeded(self):
        trip = self.trip(1)
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        self.signup(trip, ann)
        self.ok("POST", f"/trips/{trip}/signup", {"guest_name": "Guy"}, ann[1], status=409)
        reply = self.ok("POST", f"/trips/{trip}/signup", {"member_id": bob[0]})
        self.assertEqual(reply["status"], "waiting")
        self.ok("PATCH", f"/trips/{trip}", {"places": 2})
        self.assertEqual(self.status(trip, bob), "going")

    def test_who_sees_what(self):
        trip = self.trip(2)
        ann, bob = self.member("Mary Ann Ash"), self.member("Bob Birch")
        cat = self.member("Cat Cole")
        self.signup(trip, ann, guest_name="Secret Guest")
        self.signup(trip, bob)
        seen = self.ok("GET", f"/trips/{trip}", session=ann[1])
        self.assertEqual(seen["going"], [])
        self.assertNotIn("going", self.ok("GET", f"/trips/{trip}", session=cat[1]))
        self.ok("PATCH", f"/trips/{trip}", {"places": 3})
        seen = self.ok("GET", f"/trips/{trip}", session=bob[1])
        self.assertEqual(seen["going"], ["Mary A. + guest"])
        full = self.ok("GET", f"/trips/{trip}")
        self.assertEqual(full["going"][0]["phone"], "0700")
        self.assertEqual(full["places_taken"], 3)

    def test_reminder_once_across_restart_and_again_after_a_move(self):
        trip = self.trip(5)
        ann = self.member("Ann Ash")
        self.signup(trip, ann)
        self.server.stop()
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write("2027-05-08T09:00:00Z")
        self.server = self.start(self.data)
        time.sleep(1)
        self.assertEqual(len(self.server.mail("reminder")), 1)
        self.server.stop()
        self.server = self.start(self.data)
        time.sleep(1)
        self.assertEqual(len(self.server.mail("reminder")), 1)
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-09T10:00:00Z"})
        self.assertEqual(len(self.server.mail("reminder")), 2)

    def test_reminder_is_sent_on_time_without_a_request(self):
        trip = self.trip(5)
        self.signup(trip, self.member("Ann Ash"))
        self.server.clock("2027-05-08T07:59:00Z")   # 08:59 in London
        time.sleep(0.8)
        self.assertEqual(self.server.mail("reminder"), [])
        self.server.clock("2027-05-08T08:00:00Z")
        time.sleep(1.5)
        self.assertEqual(len(self.server.mail("reminder")), 1)
        self.assertIn("11:00", self.server.mail("reminder")[0]["body"])
        self.assertEqual(self.server.mail("reminder")[0]["reply_to"], [BOSS])

    def test_login_links_are_limited_and_reveal_nothing(self):
        replies = [self.server.call("POST", "/login/request", {"email": " BOSS@example.org"})
                   for _ in range(5)]
        replies.append(self.server.call("POST", "/login/request", {"email": "no@example.org"}))
        self.assertEqual(len({json.dumps(r) for r in replies}), 1)
        self.assertEqual(len(self.server.mail("login")), 3)  # one was used in setUp

    def test_removal_frees_places_and_erasure_wipes_details(self):
        trip = self.trip(1)
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.ok("DELETE", f"/members/{ann[0]}")
        self.ok("GET", "/trips", session=ann[1], status=401)
        self.assertEqual(self.status(trip, bob), "going")
        self.ok("POST", f"/members/{ann[0]}/erase")
        everything = json.dumps([self.ok("GET", "/export"), self.ok("GET", "/log")])
        self.assertNotIn("Ann Ash", everything)
        self.assertNotIn(ann[2], everything)

    def test_last_organiser_is_protected(self):
        me = self.ok("GET", "/me")["id"]
        self.ok("DELETE", f"/members/{me}", status=409)
        self.ok("PATCH", f"/members/{me}", {"organiser": False}, status=409)

    def test_mail_outage_keeps_the_signup_and_retries(self):
        trip = self.trip(2)
        ann = self.member("Ann Ash")
        outbox = os.path.join(self.data, "outbox")
        shutil.rmtree(outbox)
        open(outbox, "w").close()  # sending now fails
        self.assertEqual(self.signup(trip, ann)["status"], "going")
        failures = self.ok("GET", "/mail/failures")["failures"]
        self.assertEqual([f["kind"] for f in failures], ["signup_going"])
        os.remove(outbox)
        self.server.clock("2027-05-01T09:00:00Z")
        time.sleep(1)
        self.assertEqual(len(self.server.mail("signup_going")), 1)
        self.assertEqual(self.ok("GET", "/mail/failures")["failures"], [])

    def test_broken_wording_falls_back_and_import_restores_everything(self):
        trip = self.trip(1)
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        self.signup(trip, ann)
        self.signup(trip, bob)
        before = self.ok("GET", f"/trips/{trip}")
        override = os.path.join(self.data, "templates")
        os.makedirs(override)
        with open(os.path.join(override, "welcome.txt"), "w") as handle:
            handle.write("Subject: Ahoy\n\nHello $name, reworded.\n")
        with open(os.path.join(override, "dropped_out.txt"), "w") as handle:
            handle.write("Subject: Bye\n\n$nonsense\n")
        export_path = os.path.join(self.folder, "export.json")
        with open(export_path, "w") as handle:
            json.dump(self.ok("GET", "/export"), handle)

        moved = os.path.join(self.folder, "moved")
        self.server = self.start(moved, IMPORT_FILE=export_path)
        self.server.clock("2027-05-01T08:00:00Z")
        self.boss = self.server.login(BOSS)
        self.assertEqual(self.ok("GET", f"/trips/{trip}"), before)
        self.member("Cat Cole")
        self.assertEqual(self.server.mail("welcome")[-1]["subject"], "Ahoy")
        self.ok("POST", f"/trips/{trip}/dropout", {"member_id": ann[0]})
        self.assertIn("no longer signed up", self.server.mail("dropped_out")[0]["body"])
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["going"][0]["member_id"], bob[0])


if __name__ == "__main__":
    unittest.main()
