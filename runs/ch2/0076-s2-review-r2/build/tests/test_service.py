"""End-to-end tests: start the real server and talk to it over HTTP.

Run with: python3 -m unittest discover tests
"""
import contextlib
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from club.clock import parse  # noqa: E402
from club.schema import MIGRATIONS  # noqa: E402

ADMIN = "admin@example.org"
START = "2027-05-10T08:00:00Z"  # 09:00 in London; reminder 8 May 08:00 UTC


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, temp)
        self.data = os.path.join(temp, "data")
        os.makedirs(self.data)
        self.clock("2027-05-01T08:00:00Z")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.start()
        self.admin = self.login(ADMIN)

    def start(self, organiser=ADMIN):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data, ORGANISER_EMAIL=organiser)
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                        stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop, self.process)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self, process):
        process.terminate()
        process.wait(5)

    def clock(self, value):
        with open(os.path.join(self.data, "now.txt"), "w") as file:
            file.write(value)

    def call(self, method, path, body=None, session=None):
        data = body if isinstance(body, bytes) else None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data, method=method)
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        messages = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name)) as file:
                messages.append(json.load(file))
        return [m for m in messages
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def ok(self, method, path, body=None, session=None, status=200):
        got, reply = self.call(method, path, body, session or self.admin)
        self.assertEqual(got, status, reply)
        return reply

    def token(self, address):
        self.assertEqual(self.call("POST", "/login/request", {"email": address})[0], 200)
        return re.search(r"token=([\w-]+)", self.mail("login", address)[-1]["body"]).group(1)

    def login(self, address):
        status, reply = self.call("POST", "/login", {"token": self.token(address)})
        self.assertEqual(status, 200)
        return reply["session"]

    def member(self, name):
        """Add a member; return (id, session)."""
        address = f"{name}@example.org"
        status, reply = self.call("POST", "/members",
                                  {"email": address, "name": name, "phone": "0123"}, self.admin)
        self.assertEqual(status, 201)
        return reply["id"], self.login(address)

    def trip(self, places=1, starts_at=START):
        status, reply = self.call("POST", "/trips",
                                  {"title": "Ridge", "starts_at": starts_at, "places": places},
                                  self.admin)
        self.assertEqual(status, 201)
        return reply["id"]

    def signup(self, trip, session):
        return self.call("POST", f"/trips/{trip}/signup", {}, session)

    def names(self, trip, status):
        return [p["name"] for p in self.call("GET", f"/trips/{trip}", session=self.admin)[1][status]]

    def wait_for_mail(self, kind, count):
        deadline = time.time() + 2
        while len(self.mail(kind)) < count and time.time() < deadline:
            time.sleep(0.05)
        time.sleep(0.6)  # a couple more ticks, to catch duplicates
        self.assertEqual(len(self.mail(kind)), count)

    def test_login_links_can_be_reused_for_seven_days(self):
        token = self.token(ADMIN)
        self.ok("POST", "/login", {"token": token})
        self.ok("POST", "/login", {"token": token})
        self.clock("2027-05-08T07:59:59Z")
        self.ok("POST", "/login", {"token": token})
        self.clock("2027-05-08T08:00:00Z")
        self.ok("POST", "/login", {"token": token}, status=401)

    def test_three_login_links_an_hour_for_any_address(self):
        ask = lambda address: self.call("POST", "/login/request", {"email": address})
        for _ in range(4):
            self.assertEqual(ask(" Admin@Example.org "), (200, {}))
        self.assertEqual(len(self.mail("login")), 3)  # one was used in setUp
        for _ in range(3):
            ask("new@example.org")
        self.ok("POST", "/members", {"email": "new@example.org", "name": "New"}, status=201)
        ask("new@example.org")
        self.assertEqual(self.mail("login", "new@example.org"), [])
        self.clock("2027-05-01T09:00:00Z")
        ask("new@example.org")
        self.assertEqual(len(self.mail("login", "new@example.org")), 1)

    def test_logins_last_ninety_days_and_can_all_be_ended(self):
        ann_id, ann = self.member("ann")
        token = self.token("ann@example.org")
        self.ok("POST", "/logout/all", session=ann)
        self.ok("GET", "/me", session=ann, status=401)
        self.ok("POST", "/login", {"token": token}, status=401)
        ann = self.login("ann@example.org")
        self.ok("POST", f"/members/{ann_id}/logout")
        self.ok("GET", "/me", session=ann, status=401)
        self.clock("2027-07-30T07:59:59Z")
        self.ok("GET", "/me")
        self.clock("2027-07-30T08:00:00Z")
        self.ok("GET", "/me", status=401)

    def test_permissions_and_bad_input(self):
        ann_id, ann = self.member("ann")
        trip = self.trip()
        self.ok("GET", "/trips", session="nonsense", status=401)
        for method, path in (("POST", "/trips"), ("GET", "/audit"), ("GET", "/members"),
                             ("POST", f"/trips/{trip}/signups")):
            self.ok(method, path, {} if method == "POST" else None, ann, 403)
        self.assertNotIn("going", self.ok("GET", f"/trips/{trip}", session=ann))
        self.ok("GET", "/trips/99", status=404)
        self.ok("PUT", "/trips", status=405)
        self.ok("POST", "/login", b"[1", status=400)
        for bad in ({"places": 0}, {"places": True}, {"title": "a\nb"}, {"starts_at": "soon"},
                    {"starts_at": "2020-01-01T00:00:00Z"}, {"colour": "red"}):
            self.ok("PATCH", f"/trips/{trip}", bad, status=400)
        again = {"email": " AN N@example.org", "name": "Ann"}
        self.ok("POST", "/members", again, status=409)
        self.ok("PATCH", f"/members/{ann_id}", {"organiser": True}, ann, 403)
        self.ok("PATCH", "/me", {"phone": "999"}, ann)

    def test_editing_members(self):
        (ann_id, ann), (bob_id, _) = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.signup(trip, ann)
        self.ok("PATCH", f"/members/{ann_id}", {"email": "bob@example.org"}, status=409)
        token = self.token("ann@example.org")
        self.ok("PATCH", f"/members/{ann_id}", {"email": "anne@example.org", "organiser": True})
        self.ok("GET", "/me", session=ann, status=401)
        self.ok("POST", "/login", {"token": token}, status=401)
        self.assertEqual(self.names(trip, "going"), ["ann"])
        anne = self.login("anne@example.org")
        self.ok("GET", "/members", session=anne)
        self.ok("PATCH", f"/members/{ann_id}", {"organiser": False})
        self.ok("GET", "/members", session=anne, status=403)
        me = self.ok("GET", "/me")["id"]
        self.ok("PATCH", f"/members/{me}", {"organiser": False}, status=409)
        self.ok("DELETE", f"/members/{me}", status=409)
        actions = [e["action"] for e in self.ok("GET", "/audit")["entries"]]
        self.assertEqual(actions.count("member_changed"), 2)

    def test_waiting_list_and_organiser_sign_ups(self):
        (_, ann), (bob_id, bob), (cat_id, _) = map(self.member, ["ann", "bob", "cat"])
        trip = self.trip()
        self.assertEqual(self.signup(trip, ann)[1], {"status": "going"})
        self.assertEqual(self.signup(trip, bob)[1], {"status": "waiting", "position": 1})
        added = self.ok("POST", f"/trips/{trip}/signups", {"member_id": cat_id})
        self.assertEqual(added, {"status": "waiting", "position": 2})
        self.ok("POST", f"/trips/{trip}/dropout", {}, ann)
        self.ok("POST", f"/trips/{trip}/dropout", {}, ann, 409)
        self.assertEqual(self.names(trip, "going"), ["bob"])
        self.assertEqual(len(self.mail("promoted", "bob@example.org")), 1)
        self.ok("DELETE", f"/trips/{trip}/signups/{bob_id}")
        self.assertEqual(self.names(trip, "going"), ["cat"])
        self.assertEqual(self.mail("late-dropout"), [])

    def test_fewer_places_takes_nobody_off(self):
        sessions = [self.member(name)[1] for name in ["ann", "bob", "cat", "dan"]]
        trip = self.trip(places=3)
        for session in sessions:
            self.signup(trip, session)
        view = self.ok("PATCH", f"/trips/{trip}", {"places": 1})
        self.assertEqual((view["places_taken"], view["over_full"]), (3, True))
        for session in sessions[:2]:
            self.ok("POST", f"/trips/{trip}/dropout", {}, session)
        self.assertEqual(self.names(trip, "going"), ["cat"])
        self.assertEqual(self.names(trip, "waiting"), ["dan"])
        self.ok("POST", f"/trips/{trip}/dropout", {}, sessions[2])
        self.assertEqual(self.names(trip, "going"), ["dan"])

    def test_late_places_go_to_whoever_accepts_first(self):
        (_, ann), (_, bob), (_, cat) = map(self.member, ["ann", "bob", "cat"])
        trip = self.trip()
        for session in (ann, bob, cat):
            self.signup(trip, session)
        self.ok("POST", f"/trips/{trip}/accept", {}, bob, 409)
        self.clock("2027-05-09T08:00:00Z")
        self.wait_for_mail("reminder", 1)
        self.ok("POST", f"/trips/{trip}/dropout", {}, ann)
        self.assertEqual(self.names(trip, "going"), [])
        self.assertEqual([m["to"] for m in self.mail("offer")],
                         ["bob@example.org", "cat@example.org"])
        self.assertIn("first to accept", self.mail("late-dropout", ADMIN)[0]["body"])
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", {}, cat), {"status": "going"})
        self.ok("POST", f"/trips/{trip}/accept", {}, bob, 409)
        self.assertEqual(len(self.mail("late-accept", ADMIN)), 1)
        self.wait_for_mail("reminder", 2)  # cat's too, sent at once

    def test_trip_details_notes_and_local_time(self):
        _, ann = self.member("ann")
        trip = self.ok("POST", "/trips", {
            "title": "Fell", "starts_at": START, "places": 5,
            "meeting_place": "Station", "description": "8 miles.\nBring lunch."}, status=201)["id"]
        self.signup(trip, ann)
        body = self.mail("signup")[0]["body"]
        for text in ("Monday 10 May 2027 at 09:00 BST", "Station", "Bring lunch",
                     "https://club.example"):
            self.assertIn(text, body)
        self.ok("PATCH", f"/trips/{trip}", {"meeting_place": "Car park", "note": "Trains off"})
        body = self.mail("changed")[0]["body"]
        self.assertIn("was Station, now Car park", body)
        self.assertIn("Trains off", body)
        self.ok("POST", f"/trips/{trip}/cancel", {"note": "Weather"})
        self.assertIn("Weather", self.mail("cancelled")[0]["body"])
        self.assertEqual(self.signup(trip, ann)[0], 409)
        self.clock("2027-05-09T09:00:00Z")
        self.wait_for_mail("reminder", 0)

    def test_reminder_is_two_days_before_at_nine_local(self):
        (_, ann), (_, bob) = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.clock("2027-05-08T07:59:59Z")
        self.wait_for_mail("reminder", 0)
        self.clock("2027-05-08T08:00:00Z")
        self.wait_for_mail("reminder", 1)  # only the person with a place
        self.stop(self.process)
        self.start()
        self.wait_for_mail("reminder", 1)  # not repeated after a restart
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-10T10:00:00Z"})
        self.wait_for_mail("reminder", 1)  # the change email is enough
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-20T08:00:00Z"})
        self.clock("2027-05-18T08:00:00Z")
        self.wait_for_mail("reminder", 2)

    def test_past_trips_and_former_members(self):
        ann_id, ann = self.member("ann")
        old, new = self.trip(), self.trip(starts_at="2027-06-10T08:00:00Z")
        self.signup(old, ann)
        self.signup(new, ann)
        self.clock("2027-05-11T08:00:00Z")
        ids = lambda query: [t["id"] for t in self.ok("GET", "/trips" + query)["trips"]]
        self.assertEqual((ids(""), ids("?past=true")), ([new], [old]))
        self.ok("DELETE", f"/members/{ann_id}")
        self.ok("GET", "/me", session=ann, status=401)
        self.assertEqual(self.names(old, "going"), ["ann"])
        self.assertEqual(self.names(new, "going"), [])
        self.assertEqual([m["name"] for m in self.ok("GET", "/members?former=true")["members"]],
                         ["ann"])
        back = self.ok("POST", "/members", {"email": "ann@example.org", "name": "ann"}, status=201)
        self.assertEqual(back["id"], ann_id)

    def test_restart_makes_the_configured_address_an_organiser(self):
        self.stop(self.process)
        self.start("fixed@example.org")
        self.ok("GET", "/members", session=self.login("fixed@example.org"))

    def test_settings_and_daily_backup(self):
        self.stop(self.process)
        with open(os.path.join(self.data, "config.json"), "w") as file:
            json.dump({"site_url": "https://walks.example.net/", "backups_kept": 2}, file)
        self.start()
        self.token(ADMIN)
        self.assertIn("https://walks.example.net/login?token=", self.mail("login")[-1]["body"])
        folder = os.path.join(self.data, "backups")
        for day in ("02", "03", "04"):
            self.clock(f"2027-05-{day}T08:00:00Z")
            deadline = time.time() + 2
            while f"club-2027-05-{day}.db" not in os.listdir(folder) and time.time() < deadline:
                time.sleep(0.05)
        time.sleep(0.6)
        self.assertEqual(sorted(os.listdir(folder)),
                         ["club-2027-05-03.db", "club-2027-05-04.db"])

    def test_first_release_database_is_upgraded_in_place(self):
        self.stop(self.process)
        path = os.path.join(self.data, "club.db")
        os.remove(path)
        with contextlib.closing(sqlite3.connect(path)) as db:
            db.executescript(MIGRATIONS[0])  # the first release did not set a version
            db.execute("INSERT INTO members (email, name) VALUES ('old@example.org', 'Old')")
            db.execute("INSERT INTO trips (title, starts_at, places) VALUES ('Kept', ?, 2)",
                       (parse(START),))
            db.execute("INSERT INTO signups VALUES (1, 1, 'going', 1, 0)")
            db.commit()
        self.start()
        old = self.login("old@example.org")
        self.assertEqual(self.ok("GET", "/trips", session=old)["trips"][0]["my_status"], "going")
        self.assertIn("before-upgrade-from-0.db", os.listdir(os.path.join(self.data, "backups")))

    def test_last_place_is_only_given_once(self):
        sessions = [self.member(f"m{n}")[1] for n in range(12)]
        trip = self.trip(places=3)
        results = []
        threads = [threading.Thread(target=lambda s=s: results.append(self.signup(trip, s)[1]))
                   for s in sessions]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sum(r["status"] == "going" for r in results), 3)
        self.assertEqual(sorted(r["position"] for r in results if "position" in r),
                         list(range(1, 10)))


if __name__ == "__main__":
    unittest.main()
