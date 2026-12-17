"""End-to-end tests.

    python3 -m unittest discover -s tests -v

Normally each test starts `server.py` on a spare port and talks HTTP to it.
Where opening a local port is not allowed (some sandboxes), the same request
handler, routes and timed-work thread are run in-process instead, feeding raw
HTTP requests through memory.
"""

import glob
import io
import json
import os
import re
import shutil
import socket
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

from club.api import Handler  # noqa: E402
from server import build_club, run_timed_work_forever  # noqa: E402

ORGANISER = "chair@club.test"


def free_port():
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]
    except PermissionError:
        return None


class InProcessHandler(Handler):
    """Handler that reads a raw request from memory and writes to memory."""

    def __init__(self, club, raw):
        self.club = club
        self.raw = raw
        self.client_address = ("127.0.0.1", 0)
        self.server = None
        self.close_connection = True
        self.rfile = io.BytesIO(raw)
        self.wfile = io.BytesIO()
        self.handle_one_request()

    def log_message(self, fmt, *args):
        pass


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.data_dir = tempfile.mkdtemp()
        self.set_now("2027-04-01T10:00:00Z")
        self.port = free_port()
        if self.port is None:
            self.proc = None
            self.club = build_club(self.data_dir, ORGANISER)
            self.stop = threading.Event()
            threading.Thread(target=run_timed_work_forever, args=(self.club, self.stop),
                             daemon=True).start()
        else:
            env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data_dir,
                       ORGANISER_EMAIL=ORGANISER)
            self.proc = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                         stderr=subprocess.DEVNULL)
            for _ in range(100):
                try:
                    if self.call("GET", "/health")[0] == 200:
                        break
                except OSError:
                    time.sleep(0.05)
        self.seen = set()
        self.org = self.log_in(ORGANISER)

    def tearDown(self):
        if self.proc:
            self.proc.terminate()
            self.proc.wait()
        else:
            self.stop.set()
            time.sleep(0.6)
            self.club.db.close()
        shutil.rmtree(self.data_dir)

    # helpers

    def set_now(self, value):
        with open(os.path.join(self.data_dir, "now.txt"), "w") as f:
            f.write(value)

    def call(self, method, path, body=None, session=None):
        data = json.dumps(body).encode() if body is not None else None
        if self.port is None:
            return self.call_in_process(method, path, data, session)
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if session:
            req.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def call_in_process(self, method, path, data, session):
        head = [f"{method} {path} HTTP/1.1", "Host: test", "Content-Type: application/json",
                f"Content-Length: {len(data or b'')}"]
        if session:
            head.append(f"Authorization: Bearer {session}")
        raw = ("\r\n".join(head) + "\r\n\r\n").encode() + (data or b"")
        response = InProcessHandler(self.club, raw).wfile.getvalue()
        header, _, payload = response.partition(b"\r\n\r\n")
        return int(header.split()[1]), json.loads(payload)

    def mail(self):
        out = []
        for path in sorted(glob.glob(os.path.join(self.data_dir, "outbox", "*.json"))):
            with open(path) as f:
                out.append(json.load(f))
        return out

    def new_mail(self):
        """Emails written since the last call."""
        fresh = []
        for path in sorted(glob.glob(os.path.join(self.data_dir, "outbox", "*.json"))):
            if path not in self.seen:
                self.seen.add(path)
                with open(path) as f:
                    fresh.append(json.load(f))
        return fresh

    def log_in(self, email):
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        login = [m for m in self.mail() if m["to"] == email and m["kind"] == "login"][-1]
        token = re.search(r"https://club\.example/login\?token=(\S+)", login["body"]).group(1)
        status, reply = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200, reply)
        return reply["session"]

    def add_member(self, name, organiser=False):
        email = name.split()[0].lower() + "@club.test"
        status, reply = self.call("POST", "/members", {"email": email, "name": name,
                                                       "phone": "07700 900000",
                                                       "organiser": organiser}, self.org)
        self.assertEqual(status, 201, reply)
        return reply["id"], self.log_in(email), email

    def trip(self, places=2, starts_at="2027-05-01T08:00:00Z"):
        status, reply = self.call("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                                     "places": places}, self.org)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def wait_for(self, predicate, timeout=3):
        end = time.time() + timeout
        while time.time() < end:
            result = predicate()
            if result:
                return result
            time.sleep(0.1)
        self.fail("condition not met in time")

    # tests

    def test_login_and_auth(self):
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertEqual(self.call("POST", "/login", {"token": "nope"})[0], 401)
        self.assertEqual(self.call("POST", "/login/request", {"email": "who@x.test"})[0], 200)
        _, session, _ = self.add_member("Mary O'Brien")
        self.assertEqual(self.call("POST", "/trips", {"title": "x", "starts_at": "2027-05-01T08:00:00Z",
                                                      "places": 1}, session)[0], 403)

    def test_waiting_list_moves_up_automatically(self):
        trip = self.trip(places=1)
        a, sa, ea = self.add_member("Ann Able")
        b, sb, eb = self.add_member("Bob Baker")
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, sa)[1]["status"], "going")
        status, reply = self.call("POST", f"/trips/{trip}/signup", {}, sb)
        self.assertEqual((reply["status"], reply["position"]), ("waiting", 1))
        self.new_mail()
        self.call("POST", f"/trips/{trip}/dropout", {}, sa)
        self.assertEqual([m["kind"] for m in self.new_mail() if m["to"] == eb], ["place_given"])
        detail = self.call("GET", f"/trips/{trip}", session=self.org)[1]
        self.assertEqual([p["member_id"] for p in detail["going"]], [b])
        self.assertEqual(detail["places_taken"], 1)

    def test_late_window_offers_and_accept(self):
        trip = self.trip(places=1)
        _, sa, _ = self.add_member("Ann Able")
        _, sb, eb = self.add_member("Bob Baker")
        _, sc, ec = self.add_member("Cat Cole")
        self.call("POST", f"/trips/{trip}/signup", {}, sa)
        self.call("POST", f"/trips/{trip}/signup", {}, sb)
        self.call("POST", f"/trips/{trip}/signup", {}, sc)
        self.set_now("2027-04-30T12:00:00Z")
        self.new_mail()
        self.call("POST", f"/trips/{trip}/dropout", {}, sa)
        offers = {m["to"] for m in self.new_mail() if m["kind"] == "place_offer"}
        self.assertEqual(offers, {eb, ec})
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, sc)[1]["status"], "going")
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, sb)[0], 409)
        # Reminder time has passed, so the new walker gets one at once.
        self.assertIn(("reminder", ec), {(m["kind"], m["to"]) for m in self.new_mail()})

    def test_reminder_sent_on_time_once(self):
        trip = self.trip(places=2, starts_at="2027-05-01T08:00:00Z")  # 09:00 BST
        _, sa, ea = self.add_member("Ann Able")
        self.call("POST", f"/trips/{trip}/signup", {}, sa)
        self.set_now("2027-04-29T07:59:00Z")  # 08:59 London, two days before
        time.sleep(1)
        self.assertFalse([m for m in self.mail() if m["kind"] == "reminder"])
        self.set_now("2027-04-29T08:00:00Z")
        self.wait_for(lambda: [m for m in self.mail() if m["kind"] == "reminder" and m["to"] == ea])
        time.sleep(1)
        self.assertEqual(len([m for m in self.mail() if m["kind"] == "reminder"]), 1)

    def test_guest_rules(self):
        trip = self.trip(places=2)
        _, sa, _ = self.add_member("Ann Able")
        _, sb, _ = self.add_member("Bob Baker")
        _, sc, _ = self.add_member("Cat Cole")
        self.call("POST", f"/trips/{trip}/signup", {}, sa)
        # Pair waits together when only one place is left.
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Tom T"}, sb)[1]["status"],
                         "waiting")
        # A single behind them takes the one place.
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, sc)[1]["status"], "going")
        # Full: adding a guest is refused and the booking is unchanged.
        status, reply = self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Jo"}, sa)
        self.assertEqual(status, 409)
        self.assertEqual(self.call("GET", f"/trips/{trip}", session=sa)[1]["my_status"], "going")

    def test_member_view_hides_phones(self):
        trip = self.trip(places=2)
        _, sa, _ = self.add_member("Mary O'Brien")
        _, sb, _ = self.add_member("Bob Baker")
        self.assertNotIn("going", self.call("GET", f"/trips/{trip}", session=sa)[1])
        self.call("POST", f"/trips/{trip}/signup", {}, sa)
        view = self.call("GET", f"/trips/{trip}", session=sa)[1]
        self.assertEqual(view["going"], [{"name": "Mary O.", "guest_name": None}])
        self.assertNotIn("phone", json.dumps(view))

    def test_places_reduced_stays_overfull(self):
        trip = self.trip(places=2)
        _, sa, _ = self.add_member("Ann Able")
        _, sb, _ = self.add_member("Bob Baker")
        _, sc, _ = self.add_member("Cat Cole")
        self.call("POST", f"/trips/{trip}/signup", {}, sa)
        self.call("POST", f"/trips/{trip}/signup", {}, sb)
        self.assertEqual(self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.org)[0], 200)
        self.call("POST", f"/trips/{trip}/dropout", {}, sa)
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, sc)[1]["status"], "waiting")
        self.assertEqual(self.call("GET", f"/trips/{trip}", session=sb)[1]["places_taken"], 1)

    def test_cancel_and_remove_member(self):
        trip = self.trip(places=1)
        a, sa, ea = self.add_member("Ann Able")
        _, sb, eb = self.add_member("Bob Baker")
        self.call("POST", f"/trips/{trip}/signup", {}, sa)
        self.call("POST", f"/trips/{trip}/signup", {}, sb)
        self.assertEqual(self.call("DELETE", f"/members/{a}", session=self.org)[0], 200)
        self.assertEqual(self.call("GET", "/trips", session=sa)[0], 401)
        self.assertEqual(self.call("GET", f"/trips/{trip}", session=sb)[1]["my_status"], "going")
        self.new_mail()
        self.call("POST", f"/trips/{trip}/cancel", session=self.org)
        self.assertEqual([m["to"] for m in self.new_mail() if m["kind"] == "cancelled"], [eb])
        trips = self.call("GET", "/trips", session=sb)[1]["trips"]
        self.assertTrue(trips[0]["cancelled"])

    def test_empty_place_alert(self):
        trip = self.trip(places=2)
        self.set_now("2027-05-01T02:00:00Z")
        alerts = self.wait_for(lambda: [m for m in self.mail() if m["kind"] == "empty_place"])
        self.assertEqual([m["to"] for m in alerts], [ORGANISER])

    def test_organiser_signs_up_for_member(self):
        trip = self.trip(places=1)
        a, _, ea = self.add_member("Ann Able")
        self.new_mail()
        reply = self.call("POST", f"/trips/{trip}/signup", {"member_id": a}, self.org)[1]
        self.assertEqual(reply["status"], "going")
        self.assertEqual([m["to"] for m in self.new_mail()], [ea])

    def test_freed_place_skips_pair_that_does_not_fit(self):
        trip = self.trip(places=2)
        _, sa, _ = self.add_member("Ann Able")
        _, sb, _ = self.add_member("Bob Baker")
        _, sc, _ = self.add_member("Cat Cole")
        _, sd, _ = self.add_member("Dan Dee")
        self.call("POST", f"/trips/{trip}/signup", {}, sa)
        self.call("POST", f"/trips/{trip}/signup", {}, sb)
        self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Tom T"}, sc)
        self.call("POST", f"/trips/{trip}/signup", {}, sd)
        self.call("POST", f"/trips/{trip}/dropout", {}, sa)
        self.assertEqual(self.call("GET", f"/trips/{trip}", session=sd)[1]["my_status"], "going")
        view = self.call("GET", f"/trips/{trip}", session=sc)[1]
        self.assertEqual((view["my_status"], view["my_position"]), ("waiting", 1))
        # More places: the pair moves up in order.
        self.call("PATCH", f"/trips/{trip}", {"places": 4}, self.org)
        self.assertEqual(self.call("GET", f"/trips/{trip}", session=sc)[1]["my_status"], "going")
        self.assertEqual(self.call("GET", f"/trips/{trip}", session=sc)[1]["places_taken"], 4)

    def test_removing_guest_frees_place(self):
        trip = self.trip(places=2)
        _, sa, _ = self.add_member("Ann Able")
        _, sb, eb = self.add_member("Bob Baker")
        self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Tom T"}, sa)
        self.call("POST", f"/trips/{trip}/signup", {}, sb)
        self.new_mail()
        reply = self.call("POST", f"/trips/{trip}/signup", {"guest_name": None}, sa)[1]
        self.assertEqual((reply["status"], reply["guest_name"]), ("going", None))
        self.assertEqual([m["kind"] for m in self.new_mail() if m["to"] == eb], ["place_given"])

    def test_rejoin_after_removal_keeps_id(self):
        a, _, ea = self.add_member("Ann Able")
        self.call("DELETE", f"/members/{a}", session=self.org)
        status, reply = self.call("POST", "/members", {"email": ea, "name": "Ann Able", "phone": ""},
                                  self.org)
        self.assertEqual((status, reply["id"]), (201, a))
        self.assertEqual(self.call("POST", "/members", {"email": ea, "name": "Ann", "phone": ""},
                                   self.org)[0], 409)

    def test_moving_trip_resends_reminder_for_new_time(self):
        trip = self.trip(places=2, starts_at="2027-04-03T08:00:00Z")
        _, sa, ea = self.add_member("Ann Able")
        self.call("POST", f"/trips/{trip}/signup", {}, sa)
        # Reminder time already passed when she got her place: sent at once.
        self.assertEqual([m["kind"] for m in self.new_mail() if m["to"] == ea and m["kind"] != "login"], ["reminder"])
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-04-10T08:00:00Z"}, self.org)
        self.assertEqual([m["kind"] for m in self.new_mail() if m["to"] == ea], ["trip_changed"])
        self.set_now("2027-04-08T08:00:00Z")
        self.wait_for(lambda: [m for m in self.new_mail() if m["kind"] == "reminder"])

    def test_bad_requests_get_json_errors(self):
        self.assertEqual(self.call("POST", "/trips", {"title": "x", "starts_at": "soon", "places": 1},
                                   self.org)[0], 400)
        self.assertEqual(self.call("POST", "/trips", {"title": "x", "starts_at": "2027-05-01T08:00:00Z",
                                                      "places": 0}, self.org)[0], 400)
        self.assertEqual(self.call("GET", "/trips/999", session=self.org)[0], 404)
        self.assertEqual(self.call("GET", "/nowhere", session=self.org)[0], 404)

    def test_past_trips_hidden_unless_asked(self):
        trip = self.trip(places=1, starts_at="2027-04-02T08:00:00Z")
        self.set_now("2027-04-03T00:00:00Z")
        self.assertEqual(self.call("GET", "/trips", session=self.org)[1]["trips"], [])
        past = self.call("GET", "/trips?include_past=true", session=self.org)[1]["trips"]
        self.assertEqual([t["id"] for t in past], [trip])


if __name__ == "__main__":
    unittest.main()
