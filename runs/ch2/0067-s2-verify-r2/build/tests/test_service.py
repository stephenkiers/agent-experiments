"""End-to-end tests: a real server, driven over HTTP, with the clock moved by hand.

    python3 -m unittest discover -s tests
"""
import json
import os
import re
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
# A Saturday in British Summer Time: 10:00 UTC is 11:00 in London.
START = "2027-05-08T10:00:00Z"
EARLY = "2027-05-01T12:00:00Z"
LATE = "2027-05-07T12:00:00Z"  # 22 hours before the start


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        self.data.mkdir()
        self.clock(EARLY)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data),
                   ORGANISER_EMAIL=BOSS)
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        for _ in range(200):
            try:
                if self.call("GET", "/health")[0] == 200:
                    break
            except OSError:
                time.sleep(0.02)
        self.boss = self.login(BOSS)
        self.people = 0

    # -- helpers

    def clock(self, text):
        (self.data / "now.txt").write_text(text)

    def call(self, method, path, session=None, body=None):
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

    def mail(self, kind=None, to=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def login(self, email):
        self.call("POST", "/login/request", body={"email": email})
        token = re.search(r"token=(\S+)", self.mail("login", email)[-1]["body"])[1]
        return self.call("POST", "/login", body={"token": token})[1]["session"]

    def member(self, name="Mary Olsen", organiser=False):
        self.people += 1
        email = f"m{self.people}@example.org"
        status, reply = self.call("POST", "/members", self.boss, {
            "email": email, "name": name, "phone": f"0700{self.people}",
            "organiser": organiser})
        self.assertEqual(status, 201, reply)
        return {"id": reply["id"], "email": email, "session": self.login(email)}

    def trip(self, places=1, starts_at=START):
        status, reply = self.call("POST", "/trips", self.boss, {
            "title": "Ridge walk", "starts_at": starts_at, "places": places})
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def act(self, action, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/{action}", who["session"], body)

    def view(self, trip, session):
        return self.call("GET", f"/trips/{trip}", session)[1]

    def wait_for(self, kind, to, count=1):
        deadline = time.time() + 2
        while len(self.mail(kind, to)) < count and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.mail(kind, to)), count, f"{kind} mail to {to}")

    # -- tests

    def test_waiting_list_moves_up_in_order(self):
        trip, a, b, c = self.trip(), self.member(), self.member(), self.member()
        self.assertEqual(self.act("signup", trip, a)[1], {"status": "going"})
        self.assertEqual(self.act("signup", trip, b)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.act("signup", trip, c)[1], {"status": "waiting", "position": 2})
        self.act("dropout", trip, a)
        self.assertEqual(len(self.mail("promoted", b["email"])), 1)
        self.assertEqual(self.view(trip, b["session"])["my_status"], "going")
        self.assertEqual(self.view(trip, c["session"])["my_position"], 1)

    def test_pair_is_passed_over_but_stays_first(self):
        trip = self.trip(places=2)
        a, b, pair, solo = [self.member() for _ in range(4)]
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.act("signup", trip, pair, guest_name="Tom Brown")
        self.act("signup", trip, solo)
        self.act("dropout", trip, a)
        self.assertEqual(self.view(trip, solo["session"])["my_status"], "going")
        self.assertEqual(self.view(trip, pair["session"])["my_position"], 1)

    def test_guest_refused_when_full_and_booking_unchanged(self):
        trip, a = self.trip(), self.member()
        self.act("signup", trip, a)
        self.assertEqual(self.act("signup", trip, a, guest_name="Tom")[0], 409)
        self.assertEqual(self.view(trip, a["session"])["places_taken"], 1)

    def test_late_window_offers_instead_of_moving_up(self):
        trip, a, b, c, d = self.trip(), *[self.member() for _ in range(4)]
        for person in (a, b, c):
            self.act("signup", trip, person)
        self.clock(LATE)
        self.act("dropout", trip, a)
        self.assertEqual(self.view(trip, self.boss)["places_taken"], 0)
        self.assertEqual(len(self.mail("offer", b["email"])), 1)
        self.assertEqual(len(self.mail("offer", c["email"])), 1)
        # A newcomer doesn't get ahead of the people who were offered it.
        self.assertEqual(self.act("signup", trip, d)[1]["status"], "waiting")
        self.assertEqual(self.act("accept", trip, c)[1], {"status": "going"})
        self.assertEqual(self.act("accept", trip, b)[0], 409)

    def test_late_offer_reaches_everyone_waiting(self):
        trip = self.trip(places=1)
        a, pair, solo = self.member(), self.member(), self.member()
        self.act("signup", trip, a)
        self.act("signup", trip, pair, guest_name="Tom")
        self.act("signup", trip, solo)
        self.clock(LATE)
        self.act("dropout", trip, a)
        self.assertEqual(len(self.mail("offer", pair["email"])), 1)
        self.assertEqual(len(self.mail("offer", solo["email"])), 1)
        self.assertEqual(self.act("accept", trip, pair)[0], 409)
        self.assertEqual(self.act("accept", trip, solo)[0], 200)

    def test_reminder_goes_at_nine_club_time_once(self):
        trip, a, waiting, b = self.trip(), self.member(), self.member(), self.member()
        self.act("signup", trip, a)
        self.act("signup", trip, waiting)
        self.clock("2027-05-06T07:59:59Z")  # 08:59:59 in London
        time.sleep(0.6)
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-05-06T08:00:00Z")
        self.wait_for("reminder", a["email"])
        self.act("dropout", trip, a)  # the person promoted is reminded at once
        self.assertEqual(len(self.mail("reminder", waiting["email"])), 1)
        self.act("signup", trip, a)
        time.sleep(0.6)
        self.assertEqual(len(self.mail("reminder", a["email"])), 1)

    def test_empty_place_alert_once(self):
        other = self.member("Olive Organiser", organiser=True)
        trip = self.trip()
        self.call("PATCH", f"/trips/{trip}", self.boss, {"contacts": [other["id"]]})
        self.clock("2027-05-08T04:00:00Z")
        self.wait_for("empty_place", other["email"])
        time.sleep(0.6)
        self.assertEqual(len(self.mail("empty_place")), 1)

    def test_who_sees_what(self):
        trip = self.trip(places=3)
        a, b = self.member("Ann Archer"), self.member("Mary Jane Olsen")
        outsider = self.member()
        self.act("signup", trip, a)
        self.act("signup", trip, b, guest_name="Tom Brown")
        self.assertEqual(self.view(trip, a["session"])["going"],
                         [{"name": "Mary O.", "guest_name": "Tom B."}])
        self.assertNotIn("going", self.view(trip, outsider["session"]))
        self.assertEqual(self.view(trip, self.boss)["going"][0]["phone"], "07001")
        self.assertEqual(self.call("GET", "/members", a["session"])[0], 403)
        self.assertEqual(self.act("dropout", trip, a, member_id=b["id"])[0], 403)
        self.assertEqual(self.call("GET", "/trips")[0], 401)

    def test_removed_member_is_logged_out_and_history_kept(self):
        past = self.trip(starts_at="2027-05-02T10:00:00Z")
        future, a, b = self.trip(), self.member(), self.member()
        self.act("signup", past, a)
        self.act("signup", future, a)
        self.act("signup", future, b)
        self.clock("2027-05-03T12:00:00Z")
        self.assertEqual(self.call("DELETE", f"/members/{a['id']}", self.boss)[0], 200)
        self.assertEqual(self.call("GET", "/trips", a["session"])[0], 401)
        self.assertEqual(self.view(past, self.boss)["going"][0]["member_id"], a["id"])
        self.assertEqual(self.view(future, self.boss)["going"][0]["member_id"], b["id"])
        listed = [t["id"] for t in self.call("GET", "/trips", b["session"])[1]["trips"]]
        self.assertEqual(listed, [future])

    def test_email_case_is_kept_but_not_significant(self):
        body = {"email": "Jo.Bloggs@Example.org", "name": "Jo"}
        self.assertEqual(self.call("POST", "/members", self.boss, body)[0], 201)
        body["email"] = body["email"].lower()
        self.assertEqual(self.call("POST", "/members", self.boss, body)[0], 409)
        self.call("POST", "/login/request", body={"email": body["email"]})
        self.assertEqual(len(self.mail("login", "Jo.Bloggs@Example.org")), 1)

    def test_cancel_tells_everyone_and_bad_input_is_refused(self):
        trip, a, b = self.trip(), self.member(), self.member()
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.call("POST", f"/trips/{trip}/cancel", self.boss)
        self.assertEqual(len(self.mail("cancelled")), 2)
        self.assertTrue(self.view(trip, a["session"])["cancelled"])
        self.assertEqual(self.act("signup", trip, a)[0], 409)
        for body in ({"title": "x"}, {"title": "x", "starts_at": "soon", "places": 1},
                     {"title": "x", "starts_at": START, "places": True}, []):
            self.assertEqual(self.call("POST", "/trips", self.boss, body)[0], 400, body)
        self.assertEqual(self.call("GET", "/trips/999999999999999999999", self.boss)[0], 404)


if __name__ == "__main__":
    unittest.main()
