"""End-to-end tests against a real server: `python3 -m unittest discover tests`."""
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@example.org"
sys.path.insert(0, ROOT)
from club.db import MIGRATIONS  # noqa: E402


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = os.path.join(temp.name, "data")
        os.makedirs(self.data)
        self.clock("2027-04-01T08:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.start()
        self.boss = self.login(BOSS)

    def start(self, organiser=BOSS):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data, ORGANISER_EMAIL=organiser)
        self.server = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env, stderr=subprocess.DEVNULL
        )
        self.addCleanup(self.stop, self.server)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self, server):
        server.kill()
        server.wait()

    def clock(self, when):
        path = os.path.join(self.data, "now.txt")
        with open(path + ".tmp", "w") as file:
            file.write(when)
        os.replace(path + ".tmp", path)

    def call(self, method, path, body=None, session=None, raw=None):
        data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data, method=method)
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def config(self, **values):
        with open(os.path.join(self.data, "config.json"), "w") as file:
            json.dump(values, file)

    def command(self, *arguments):
        done = subprocess.run(
            [sys.executable, "server.py", *arguments], cwd=ROOT, capture_output=True, text=True,
            env=dict(os.environ, DATA_DIR=self.data),
        )
        self.assertEqual(done.returncode, 0, done.stderr)

    def mail(self, to=None, kind=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as file:
                    message = json.load(file)
                if (to in (None, message["to"])) and (kind in (None, message["kind"])):
                    found.append(message)
        return found

    def token(self, email):
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        return self.mail(email, "login")[-1]["body"].split("?token=")[1].split()[0]

    def login(self, email):
        status, reply = self.call("POST", "/login", {"token": self.token(email)})
        self.assertEqual(status, 200)
        return reply["session"]

    def member(self, name):
        email = f"{name}@example.org"
        status, reply = self.call(
            "POST", "/members", {"email": email, "name": name, "phone": "123"}, self.boss
        )
        self.assertEqual(status, 201, reply)
        return reply["id"], email, self.login(email)

    def trip(self, places=1, starts="2027-05-01T08:00:00Z"):
        status, reply = self.call(
            "POST", "/trips", {"title": "Ridge", "starts_at": starts, "places": places}, self.boss
        )
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def signup(self, trip, who):
        return self.call("POST", f"/trips/{trip}/signup", {}, who)[1]

    def get(self, trip, who=None):
        return self.call("GET", f"/trips/{trip}", session=who or self.boss)[1]

    def wait_for_mail(self, to, kind, count):
        deadline = time.time() + 2
        while len(self.mail(to, kind)) < count and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.mail(to, kind)), count)

    def settle(self):
        time.sleep(1.2)  # more than two reminder checks

    def test_login_links(self):
        token = self.token(BOSS)
        for _ in range(2):  # a link can be used more than once
            self.assertEqual(self.call("POST", "/login", {"token": token})[0], 200)
        self.clock("2027-04-08T08:00:00Z")
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)
        for _ in range(5):
            self.assertEqual(self.call("POST", "/login/request", {"email": BOSS})[0], 200)
        self.assertEqual(len(self.mail(BOSS, "login")), 2 + 3)
        boss = self.login_again()
        for _ in range(3):  # requests before joining count too
            self.call("POST", "/login/request", {"email": "new@example.org"})
        self.call("POST", "/members",
                  {"email": "new@example.org", "name": "N", "phone": "1"}, boss)
        self.call("POST", "/login/request", {"email": "new@example.org"})
        self.assertEqual(self.mail("new@example.org", "login"), [])
        self.assertEqual(len(self.mail("new@example.org", "welcome")), 1)

    def login_again(self):
        self.clock("2027-04-08T10:00:00Z")
        return self.login(BOSS)

    def test_sessions_last_90_days(self):
        self.clock("2027-06-30T07:59:59Z")
        self.assertEqual(self.call("GET", "/me", session=self.boss)[0], 200)
        self.clock("2027-06-30T08:00:00Z")
        self.assertEqual(self.call("GET", "/me", session=self.boss)[0], 401)

    def test_permissions_and_bad_input(self):
        a, _, ann = self.member("ann")
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertEqual(self.call("POST", "/trips", {}, ann)[0], 403)
        for body in (
            {"title": "", "starts_at": "2027-05-01T08:00:00Z", "places": 1},
            {"title": "x", "starts_at": "2027-05-01", "places": 1},
            {"title": "x", "starts_at": "2027-01-01T08:00:00Z", "places": 1},
            {"title": "x", "starts_at": "2027-05-01T08:00:00Z", "places": 0},
            {"title": "x", "starts_at": "2027-05-01T08:00:00Z", "places": True},
        ):
            self.assertEqual(self.call("POST", "/trips", body, self.boss)[0], 400, body)
        self.assertEqual(self.call("POST", "/trips", session=self.boss, raw=b"{")[0], 400)
        self.assertEqual(self.call("GET", "/trips/99", session=ann)[0], 404)
        self.assertEqual(self.call("GET", "/history", session=ann)[0], 403)
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)
        self.assertEqual(
            self.call("PATCH", "/members/1", {"organiser": False}, self.boss)[0], 409)
        self.assertEqual(self.call("PATCH", "/members/1", {"name": "x"}, ann)[0], 403)
        self.assertEqual(
            self.call("PATCH", f"/members/{a}", {"organiser": True}, ann)[0], 403)
        self.assertEqual(self.call("PATCH", f"/members/{a}", {"phone": "9"}, ann)[0], 200)

    def test_editing_roles_and_signing_out(self):
        a, a_mail, ann = self.member("ann")
        trip = self.trip()
        self.signup(trip, ann)
        self.call("PATCH", f"/members/{a}", {"organiser": True}, self.boss)
        self.assertEqual(self.call("GET", "/members", session=ann)[0], 200)
        self.call("PATCH", f"/members/{a}", {"organiser": False}, self.boss)
        self.assertEqual(self.call("GET", "/members", session=ann)[0], 403)
        token = self.token(a_mail)
        self.call("PATCH", f"/members/{a}", {"email": "ann2@example.org"}, self.boss)
        self.assertEqual(self.call("GET", "/me", session=ann)[0], 401)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)
        ann = self.login("ann2@example.org")
        self.assertEqual(self.get(trip, ann)["you"], {"status": "going"})
        self.assertEqual(
            self.call("POST", f"/members/{a}/signout", session=ann)[0], 200)
        self.assertEqual(self.call("GET", "/me", session=ann)[0], 401)
        actions = [h["action"] for h in self.call("GET", "/history", session=self.boss)[1]["history"]]
        self.assertIn("signed out everywhere", actions)

    def test_waiting_list_and_organiser_add_and_remove(self):
        (a, a_mail, ann), (b, b_mail, bob), (c, _, cat) = map(self.member, ("ann", "bob", "cat"))
        trip = self.trip()
        self.assertEqual(self.signup(trip, ann), {"status": "going"})
        self.assertEqual(self.signup(trip, bob), {"status": "waiting", "position": 1})
        self.assertEqual(
            self.call("POST", f"/trips/{trip}/members/{c}", session=self.boss)[1],
            {"status": "waiting", "position": 2})
        self.assertEqual(
            self.call("DELETE", f"/trips/{trip}/members/{a}", session=self.boss)[0], 200)
        self.assertEqual(len(self.mail(b_mail, "promoted")), 1)
        seen = self.get(trip)
        self.assertEqual([p["member_id"] for p in seen["going"]], [b])
        self.assertEqual([p["member_id"] for p in seen["waiting"]], [c])
        self.assertEqual(seen["going"][0]["email"], b_mail)

    def test_cutting_places_removes_nobody(self):
        (_, _, ann), (_, _, bob), (c, _, cat) = map(self.member, ("ann", "bob", "cat"))
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.get(trip)["places_taken"], 2)
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, cat)[0], 409)
        self.call("POST", f"/trips/{trip}/dropout", {}, ann)
        self.assertEqual(self.signup(trip, cat), {"status": "waiting", "position": 1})

    def test_last_24_hours(self):
        (_, _, ann), (_, b_mail, bob), (_, c_mail, cat) = map(self.member, ("ann", "bob", "cat"))
        trip = self.trip()
        for who in (ann, bob, cat):
            self.signup(trip, who)
        self.clock("2027-04-30T09:00:00Z")
        self.call("POST", f"/trips/{trip}/dropout", {}, ann)
        self.assertEqual(self.get(trip)["places_taken"], 0)
        self.assertEqual(len(self.mail(b_mail, "offer")), 1)
        self.assertEqual(len(self.mail(c_mail, "offer")), 1)
        self.assertEqual(len(self.mail(BOSS, "late-change")), 1)
        self.assertEqual(
            self.call("POST", f"/trips/{trip}/accept", session=cat), (200, {"status": "going"}))
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", session=bob)[0], 409)
        self.assertEqual(len(self.mail(BOSS, "late-change")), 2)

    def test_reminders_two_days_before_in_local_time(self):
        (_, a_mail, ann), (_, b_mail, bob) = map(self.member, ("ann", "bob"))
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.clock("2027-04-29T07:59:59Z")  # 08:59:59 in London
        self.settle()
        self.assertEqual(self.mail(kind="reminder"), [])
        self.clock("2027-04-29T08:00:00Z")
        self.wait_for_mail(a_mail, "reminder", 1)
        self.wait_for_mail(b_mail, "no-place", 1)
        self.wait_for_mail(BOSS, "roster", 1)
        self.assertIn("09:00 BST", self.mail(a_mail, "reminder")[0]["body"])
        self.stop(self.server)
        self.start()
        self.settle()
        self.assertEqual(len(self.mail(kind="reminder")), 1)
        self.assertEqual(len(self.mail(kind="roster")), 1)

    def test_details_messages_wording_and_lists(self):
        self.config(club_name="Hill Folk", login_url="https://walks.example/in",
                    wording={"changed": {"subject": "News: {title}"}})
        _, a_mail, ann = self.member("ann")
        trip, other = self.trip(), self.trip(starts="2027-04-02T08:00:00Z")
        self.assertIn("https://walks.example/in?token=", self.mail(a_mail, "login")[0]["body"])
        self.signup(trip, ann)
        self.call("PATCH", f"/trips/{trip}",
                  {"meeting_point": "North car park", "message": "Road works."}, self.boss)
        news = self.mail(a_mail, "change")[0]
        self.assertEqual(news["subject"], "News: Ridge")
        for words in ("North car park", "Road works.", "Hill Folk"):
            self.assertIn(words, news["body"])
        self.call("POST", f"/trips/{trip}/cancel", {"message": "Storm."}, self.boss)
        self.assertIn("Storm.", self.mail(a_mail, "cancelled")[0]["body"])
        self.clock("2027-04-03T08:00:00Z")

        def ids(query):
            return [t["id"] for t in self.call("GET", "/trips" + query, session=ann)[1]["trips"]]

        self.assertEqual((ids(""), ids("?when=past")), ([trip], [other]))

    def test_import(self):
        text = "Email,Name,Phone\nA@x.org,A,1\nbad,B,2\nc@x.org,C,\n"
        reply = self.call("POST", "/members/import", {"csv": text}, self.boss)[1]
        self.assertEqual([r["row"] for r in reply["added"]], [1])
        self.assertEqual([r["row"] for r in reply["failed"]], [2, 3])

    def test_backup_restore_and_recovery(self):
        _, a_mail, ann = self.member("ann")
        trip = self.trip()
        self.signup(trip, ann)
        self.clock("2027-04-29T09:00:00Z")
        self.wait_for_mail(a_mail, "reminder", 1)
        self.clock("2027-04-30T09:00:00Z")  # a new day, so a new backup
        backup = os.path.join(self.data, "backups", "club-2027-04-30.db")
        deadline = time.time() + 2
        while not os.path.exists(backup) and time.time() < deadline:
            time.sleep(0.05)
        self.stop(self.server)
        sent = len(self.mail())
        self.command("restore", backup)
        self.start()
        self.settle()
        self.assertEqual(len(self.mail()), sent)

        self.stop(self.server)
        self.command("recover-organiser", "new@example.org", "--revoke-others")
        self.start()
        self.assertTrue(self.call("GET", "/me", session=self.login("new@example.org"))[1]["organiser"])
        self.assertFalse(self.call("GET", "/me", session=self.login(BOSS))[1]["organiser"])

    def test_corrected_organiser_email(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.stop(self.server)
        self.data = temp.name
        self.clock("2027-04-01T08:00:00Z")
        self.start("tpyo@example.org")
        self.stop(self.server)
        self.start("typo@example.org")
        self.assertEqual(self.call("GET", "/me", session=self.login("typo@example.org"))[1]["id"], 1)

    def test_health_reports_stuck_mail(self):
        self.assertEqual(self.call("GET", "/health")[0], 200)
        outbox = os.path.join(self.data, "outbox")
        os.rename(outbox, outbox + ".kept")
        open(outbox, "w").close()
        self.call("POST", "/login/request", {"email": BOSS})
        self.assertEqual(self.call("GET", "/health")[0], 503)
        os.remove(outbox)
        os.rename(outbox + ".kept", outbox)
        self.wait_for_mail(BOSS, "login", 2)
        self.assertEqual(self.call("GET", "/health")[0], 200)

    def test_upgrade_from_first_release(self):
        self.stop(self.server)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = temp.name
        self.clock("2027-04-01T08:00:00Z")
        old = sqlite3.connect(os.path.join(self.data, "club.db"))
        old.executescript(MIGRATIONS[0])
        old.executescript(f"""
            INSERT INTO members VALUES (1, '{BOSS}', 'Organiser', '', 1, 0);
            INSERT INTO members VALUES (2, 'b@x.org', 'B', '2', 0, 0);
            INSERT INTO trips VALUES (1, 'Old', 1900000000, 1, 0);
            INSERT INTO signups VALUES (1, 1, 1, NULL);
            INSERT INTO signups VALUES (2, 1, 2, NULL);
        """)
        old.close()
        self.start()
        seen = self.get(1, self.login(BOSS))
        self.assertEqual([p["member_id"] for p in seen["going"]], [1])
        self.assertEqual([p["member_id"] for p in seen["waiting"]], [2])
        self.assertTrue(os.path.exists(os.path.join(self.data, "backups", "before-upgrade-from-0.db")))

    def test_cancelled_and_started_trips(self):
        _, a_mail, ann = self.member("ann")
        cancelled, started = self.trip(), self.trip()
        self.signup(cancelled, ann)
        self.assertEqual(
            self.call("POST", f"/trips/{cancelled}/cancel", session=self.boss)[0], 200
        )
        self.assertEqual(len(self.mail(a_mail, "cancelled")), 1)
        self.assertEqual(self.call("POST", f"/trips/{cancelled}/signup", {}, ann)[0], 409)
        self.clock("2027-05-01T08:00:00Z")
        self.assertEqual(self.call("POST", f"/trips/{started}/signup", {}, ann)[0], 409)
        self.settle()
        self.assertEqual(self.mail(kind="reminder"), [])

    def test_simultaneous_signups_never_overfill(self):
        sessions = [self.member(f"m{i}")[2] for i in range(20)]
        trip = self.trip(places=5)
        with ThreadPoolExecutor(20) as pool:
            replies = list(pool.map(lambda s: self.signup(trip, s), sessions))
        self.assertEqual(sum(r["status"] == "going" for r in replies), 5)
        self.assertEqual(sorted(r["position"] for r in replies if "position" in r),
                         list(range(1, 16)))


if __name__ == "__main__":
    unittest.main()
