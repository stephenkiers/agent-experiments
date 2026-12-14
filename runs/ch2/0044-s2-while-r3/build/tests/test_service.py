"""Starts the real server and talks to it, moving the clock with now.txt."""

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
        self.clock("2027-04-01T12:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data),
                   ORGANISER_EMAIL=BOSS)
        server = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                break
            except urllib.error.URLError:
                time.sleep(0.05)
        self.boss = self.log_in(BOSS)

    # helpers

    def clock(self, value):
        (self.data / "now.txt").write_text(value)

    def call(self, method, path, body=None, session=None, expect=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
        )
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                status, reply = response.status, json.load(response)
        except urllib.error.HTTPError as error:
            status, reply = error.code, json.load(error)
            error.close()
        if expect is None:
            self.assertLess(status, 300, reply)
        else:
            self.assertEqual(status, expect, reply)
        return reply

    def mail(self, kind, to=None):
        found = [json.loads(p.read_text()) for p in sorted(self.data.glob("outbox/*.json"))]
        return [m for m in found if m["kind"] == kind and to in (None, m["to"])]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mail("login", email)[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        member_id = self.call(
            "POST", "/members", {"email": email, "name": name, "phone": "1"}, self.boss
        )["id"]
        return {"id": member_id, "email": email, "session": self.log_in(email)}

    def trip(self, places, starts_at="2027-05-01T08:00:00Z"):
        body = {"title": "Ridge", "starts_at": starts_at, "places": places}
        return self.call("POST", "/trips", body, self.boss)["id"]

    def act(self, action, trip, member, body=None, expect=None):
        return self.call(
            "POST", f"/trips/{trip}/{action}", body or {}, member["session"], expect
        )

    def view(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", session=session or self.boss)

    # tests

    def test_waiting_list_moves_up_and_singles_pass_pairs(self):
        a, b, c, d = (self.member(n) for n in ("Ann Ash", "Bo Birch", "Cy Cole", "Di Dunn"))
        trip = self.trip(2)
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        pair = self.act("signup", trip, c, {"guest_name": "Gus Green"})
        self.assertEqual(pair, {"status": "waiting", "position": 1})
        self.assertEqual(self.act("signup", trip, d)["position"], 2)
        self.act("dropout", trip, a)
        going = [p["member_id"] for p in self.view(trip)["going"]]
        self.assertEqual(going, [b["id"], d["id"]])
        self.assertEqual(self.view(trip)["waiting"][0]["member_id"], c["id"])
        self.assertEqual(len(self.mail("promoted", d["email"])), 1)

    def test_last_day_offers_the_place_to_everyone_waiting(self):
        a, b, c, d = (self.member(n) for n in ("Ann Ash", "Bo Birch", "Cy Cole", "Di Dunn"))
        trip = self.trip(1)
        for person in (a, b, c):
            self.act("signup", trip, person)
        self.clock("2027-04-30T09:00:00Z")
        self.act("dropout", trip, a)
        self.assertEqual(self.view(trip)["places_taken"], 0)
        self.assertEqual(len(self.mail("offer")), 2)
        self.assertEqual(self.act("signup", trip, d)["status"], "waiting")
        self.act("accept", trip, c)
        self.act("accept", trip, b, expect=409)
        self.assertEqual(self.view(trip)["going"][0]["member_id"], c["id"])

    def test_reminder_timing(self):
        a, b = self.member("Ann Ash"), self.member("Bo Birch")
        trip = self.trip(3)
        self.act("signup", trip, a)
        self.clock("2027-04-29T07:59:00Z")  # 08:59 in London
        time.sleep(0.8)
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-04-29T08:00:00Z")
        time.sleep(1.5)
        self.assertEqual(len(self.mail("reminder", a["email"])), 1)
        self.act("signup", trip, b)  # late joiners are reminded at once
        self.assertEqual(len(self.mail("reminder", b["email"])), 1)
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-08T08:00:00Z"}, self.boss)
        self.clock("2027-05-06T08:00:00Z")
        time.sleep(1.5)
        self.assertEqual(len(self.mail("reminder", a["email"])), 2)

    def test_guests_and_what_members_see(self):
        a, b, c = (self.member(n) for n in ("Ann Ash", "Bo Birch", "Cy Cole"))
        trip = self.trip(3)
        self.act("signup", trip, a, {"guest_name": "Gus Green"})
        self.act("signup", trip, b)
        self.act("signup", trip, b, {"guest_name": "Hal"}, expect=409)
        self.assertNotIn("going", self.view(trip, c["session"]))
        self.assertEqual(
            self.view(trip, b["session"])["going"], [{"name": "Ann A.", "guest_name": "Gus G."}]
        )
        self.act("signup", trip, c)
        self.act("signup", trip, a, {"guest_name": None})
        self.assertEqual(self.view(trip)["places_taken"], 3)  # c moved up

    def test_fewer_places_removes_nobody(self):
        a, b = self.member("Ann Ash"), self.member("Bo Birch")
        trip = self.trip(2)
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.view(trip)["places_taken"], 2)

    def test_organiser_acts_for_member_and_removal_frees_the_place(self):
        a, b = self.member("Ann Ash"), self.member("Bo Birch")
        trip = self.trip(1)
        path = f"/trips/{trip}/signup"
        self.call("POST", path, {"member_id": a["id"]}, self.boss)
        self.act("signup", trip, b, {"member_id": a["id"]}, expect=403)
        self.act("signup", trip, b)
        self.call("DELETE", f"/members/{a['id']}", session=self.boss)
        self.assertEqual(self.view(trip)["going"][0]["member_id"], b["id"])
        self.call("GET", "/trips", session=a["session"], expect=401)

    def test_refusals_and_listing(self):
        a = self.member("Ann Ash")
        trip = self.trip(1)
        self.call("POST", "/login/request", {"email": "stranger@example.org"})
        self.assertEqual(self.mail("login", "stranger@example.org"), [])
        self.call("POST", "/trips", {}, a["session"], expect=403)
        self.call("POST", "/trips", {"title": "x"}, self.boss, expect=400)
        self.call("GET", "/trips/999", session=self.boss, expect=404)
        self.clock("2027-05-01T08:00:00Z")
        self.act("signup", trip, a, expect=409)
        self.assertEqual(self.call("GET", "/trips", session=self.boss)["trips"], [])
        self.assertEqual(len(self.call("GET", "/trips?past=true", session=self.boss)["trips"]), 1)


if __name__ == "__main__":
    unittest.main()
