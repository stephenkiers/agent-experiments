"""End-to-end tests: a real server, a temporary data folder and a moved clock.

    python3 -m unittest discover tests
"""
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@example.org"
START = "2027-05-10T08:00:00Z"


class Service(unittest.TestCase):
    config = None

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = os.path.join(folder.name, "data")
        os.makedirs(self.data)
        if self.config:
            with open(os.path.join(self.data, "config.json"), "w") as handle:
                json.dump(self.config, handle)
        self.clock("2027-05-01T08:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.start_server()
        self.boss = self.log_in(BOSS)

    def start_server(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data, ORGANISER_EMAIL=BOSS)
        self.server = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL
        )
        self.addCleanup(self.stop_server, self.server)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop_server(self, server):
        server.terminate()
        server.wait()

    def clock(self, text):
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(text)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            None if body is None else json.dumps(body).encode(),
            {"Authorization": f"Bearer {session}"} if session else {},
            method=method,
        )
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

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as handle:
                    message = json.load(handle)
                if kind in (None, message["kind"]) and to in (None, message["to"]):
                    found.append(message)
        return found

    def log_in(self, email):
        self.ok("POST", "/login/request", {"email": email})
        token = self.mail("login", email)[-1]["body"].split("token=")[1].split()[0]
        return self.ok("POST", "/login", {"token": token})["session"]

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        body = {"email": email, "name": name, "phone": "0700 " + name}
        member_id = self.ok("POST", "/members", body, self.boss)["id"]
        return {"id": member_id, "email": email, "session": self.log_in(email)}

    def trip(self, places=1, starts_at=START):
        body = {"title": "Ridge walk", "starts_at": starts_at, "places": places}
        return self.ok("POST", "/trips", body, self.boss)["id"]

    def act(self, member, trip, action="signup", **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, member["session"])


class Rules(Service):
    def test_waiting_list_moves_up_automatically_and_skips_a_pair_that_does_not_fit(self):
        a, b, c = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        trip = self.trip(places=1)
        self.assertEqual(self.act(a, trip)[1], {"status": "going"})
        self.assertEqual(self.act(b, trip, guest_name="Pat P")[1]["position"], 1)
        self.assertEqual(self.act(c, trip)[1]["position"], 2)
        self.act(a, trip, "dropout")
        self.assertEqual(len(self.mail("promoted", c["email"])), 1)
        self.assertEqual(self.act(b, trip)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.act(a, trip, "dropout"), (200, {"status": "none"}))

    def test_last_day_places_are_offered_and_first_to_accept_wins(self):
        a, b, c = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        trip = self.trip(places=1)
        for member in (a, b, c):
            self.act(member, trip)
        self.clock("2027-05-09T12:00:00Z")
        self.act(a, trip, "dropout")
        self.assertEqual(self.mail("promoted"), [])
        self.assertEqual(len(self.mail("offer")), 2)
        self.assertEqual(len(self.mail("late_dropout", BOSS)), 1)
        self.assertEqual(self.act(c, trip, "accept"), (200, {"status": "going"}))
        self.assertEqual(self.act(c, trip, "accept"), (200, {"status": "going"}))
        self.assertEqual(self.act(b, trip, "accept")[0], 409)

    def test_reminders_and_empty_place_alert_happen_on_time(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=2)
        self.act(a, trip)
        self.clock("2027-05-08T07:59:00Z")  # 08:59 in London
        time.sleep(1)
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-05-08T08:00:00Z")
        time.sleep(1.5)
        self.assertEqual([m["to"] for m in self.mail("reminder")], [a["email"]])
        self.act(b, trip)  # joins late, so reminded at once
        self.assertEqual(len(self.mail("reminder", b["email"])), 1)
        self.act(b, trip, "dropout")
        self.act(b, trip)
        self.assertEqual(len(self.mail("reminder", b["email"])), 1)
        self.act(b, trip, "dropout")
        self.clock("2027-05-10T02:00:00Z")
        time.sleep(1.5)
        self.assertEqual(len(self.mail("empty_place", BOSS)), 1)

    def test_who_sees_what(self):
        a, b = self.member("Ann Archer"), self.member("Bob Brown")
        trip = self.trip(places=2)
        self.act(a, trip, guest_name="Gail Green")
        self.act(b, trip)
        seen = self.ok("GET", f"/trips/{trip}", session=a["session"])
        self.assertEqual(seen["going"], [{"name": "Ann A."}, {"name": "Gail G."}])
        outside = self.ok("GET", f"/trips/{trip}", session=b["session"])
        self.assertNotIn("going", outside)
        self.assertNotIn("0700", json.dumps([seen, outside]))
        full = self.ok("GET", f"/trips/{trip}", session=self.boss)
        self.assertEqual(full["going"][0]["guest_name"], "Gail Green")
        self.assertEqual(full["waiting"][0]["phone"], "0700 Bob Brown")

    def test_login_links_are_limited_and_reveal_nothing(self):
        replies = [self.call("POST", "/login/request", {"email": "BOSS@example.org"})
                   for _ in range(4)]
        self.assertEqual(len(set(map(str, replies))), 1)
        self.assertEqual(len(self.mail("login", BOSS)), 3)  # one was used in setUp
        stranger = self.call("POST", "/login/request", {"email": "who@example.org"})
        self.assertEqual(stranger, replies[0])
        self.assertEqual(self.mail(to="who@example.org"), [])

    def test_removed_member_is_logged_out_and_place_passed_on(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=1)
        self.act(a, trip)
        self.act(b, trip)
        self.ok("DELETE", f"/members/{a['id']}", session=self.boss)
        self.assertEqual(self.call("GET", "/trips", session=a["session"])[0], 401)
        self.assertEqual(len(self.mail("promoted", b["email"])), 1)
        boss_id = self.ok("GET", "/members", session=self.boss)["members"]
        boss_id = next(m["id"] for m in boss_id if m["organiser"])
        self.assertEqual(self.call("DELETE", f"/members/{boss_id}", session=self.boss)[0], 409)

    def test_changes_cancellation_and_restart(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.act(a, trip)
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-11T08:00:00Z"}, self.boss)
        self.assertEqual(len(self.mail("changed", a["email"])), 1)
        self.ok("POST", f"/trips/{trip}/cancel", {}, self.boss)
        self.ok("POST", f"/trips/{trip}/cancel", {}, self.boss)
        self.assertEqual(len(self.mail("cancelled", a["email"])), 1)
        self.assertEqual(self.act(a, trip, "dropout")[0], 409)
        self.stop_server(self.server)
        self.start_server()
        self.assertTrue(self.ok("GET", "/trips", session=a["session"])["trips"][0]["cancelled"])
        self.clock("2027-06-01T00:00:00Z")
        self.assertEqual(self.ok("GET", "/trips", session=self.boss)["trips"], [])
        self.assertEqual(len(self.ok("GET", "/trips?past=true", session=self.boss)["trips"]), 1)

    def test_bad_input_is_refused_in_words(self):
        for body in ({}, {"title": "x", "starts_at": "soon", "places": 1},
                     {"title": "x", "starts_at": START, "places": 0},
                     {"title": "x", "starts_at": "2020-01-01T00:00:00Z", "places": 1}):
            status, reply = self.call("POST", "/trips", body, self.boss)
            self.assertEqual(status, 400, body)
            self.assertTrue(reply["error"])
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        a = self.member("Ann A")
        self.assertEqual(self.call("POST", "/trips", {}, a["session"])[0], 403)


class Configured(Service):
    config = {"guest_limit": 2, "claim_hours": 2, "club_name": "Hill Club"}

    def test_guest_limit_claim_hours_and_club_name(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=3)
        self.assertEqual(self.act(a, trip, guest_names=["G", "H"])[0], 200)
        self.assertEqual(self.act(b, trip, guest_names=["I"])[1]["status"], "waiting")
        self.clock("2027-05-09T12:00:00Z")
        self.act(a, trip, "dropout")
        self.clock("2027-05-09T14:00:00Z")
        self.assertEqual(self.act(b, trip, "accept")[0], 409)
        self.assertTrue(self.mail("offer")[0]["subject"].startswith("Hill Club: "))


if __name__ == "__main__":
    unittest.main()
