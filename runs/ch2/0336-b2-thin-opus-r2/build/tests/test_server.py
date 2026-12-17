"""End-to-end tests: start server.py on a free port and talk HTTP to it.

Where local ports cannot be opened (some sandboxes), the same HTTP handler is
driven in-process over an in-memory socket instead.

Run with:  python3 -m unittest discover tests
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
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ORGANISER = "boss@club.test"

from club.api import make_handler  # noqa: E402
from club.app import build_club, start_scheduler  # noqa: E402


def free_port():
    """A free local port, or None if this environment forbids listening."""
    try:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]
    except PermissionError:
        return None


class _MemorySocket:
    """Just enough of a socket for BaseHTTPRequestHandler."""

    def __init__(self, request_bytes):
        self.rfile = io.BytesIO(request_bytes)
        self.output = io.BytesIO()

    def makefile(self, mode, *args, **kwargs):
        return self.rfile if "r" in mode else self.output

    def sendall(self, data):
        self.output.write(data)


class InProcessServer:
    def __init__(self, env):
        self.club = build_club(env)
        self.handler = make_handler(self.club)
        self.stop = start_scheduler(self.club)

    def request(self, method, path, data, headers):
        lines = [f"{method} {path} HTTP/1.1", "Host: test", "Connection: close"]
        lines += [f"{k}: {v}" for k, v in headers.items()]
        lines.append(f"Content-Length: {len(data or b'')}")
        sock = _MemorySocket(("\r\n".join(lines) + "\r\n\r\n").encode() + (data or b""))
        self.handler(sock, ("127.0.0.1", 0), None)
        head, _, body = sock.output.getvalue().partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(body)

    def terminate(self):
        self.stop.set()


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.data_dir = tempfile.mkdtemp()
        self.set_now("2027-04-01T12:00:00Z")
        self.port = free_port()
        self.start_server()
        self.boss = self.login(ORGANISER)

    def start_server(self):
        env = dict(os.environ, DATA_DIR=self.data_dir, ORGANISER_EMAIL=ORGANISER)
        if self.port is None:
            self.server = InProcessServer(env)
            return
        env["PORT"] = str(self.port)
        self.server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                       stderr=subprocess.DEVNULL)
        self.assertTrue(self.wait_for(self._health_ok, 5), "server did not start")

    def stop_server(self):
        self.server.terminate()
        if isinstance(self.server, subprocess.Popen):
            self.server.wait()

    def tearDown(self):
        self.stop_server()
        shutil.rmtree(self.data_dir)

    # -- helpers

    def _health_ok(self):
        try:
            return self.call("GET", "/health")[0] == 200
        except OSError:
            return False

    def set_now(self, value):
        with open(os.path.join(self.data_dir, "now.txt"), "w") as handle:
            handle.write(value)

    def call(self, method, path, body=None, session=None):
        data = None if body is None else json.dumps(body).encode()
        if self.port is None:
            headers = {"Content-Type": "application/json"}
            if session:
                headers["Authorization"] = f"Bearer {session}"
            return self.server.request(method, path, data, headers)
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                         data=data, method=method)
        request.add_header("Content-Type", "application/json")
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def mail(self, to=None, kind=None):
        found = []
        for path in sorted(glob.glob(os.path.join(self.data_dir, "outbox", "*.json"))):
            with open(path) as handle:
                item = json.load(handle)
            if (to is None or item["to"] == to) and (kind is None or item["kind"] == kind):
                found.append(item)
        return found

    def login(self, email):
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        body = self.mail(email, "login")[-1]["body"]
        token = re.search(r"https://club\.example/login\?token=(\S+)", body).group(1)
        status, reply = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200, reply)
        return reply["session"]

    def member(self, name, email=None):
        email = email or name.split()[0].lower() + "@club.test"
        status, reply = self.call("POST", "/members", {
            "email": email, "name": name, "phone": "0700 " + name[:3], "organiser": False},
            self.boss)
        self.assertEqual(status, 201, reply)
        return reply["id"], self.login(email), email

    def trip(self, places=2, starts_at="2027-05-01T08:00:00Z", **extra):
        status, reply = self.call("POST", "/trips", dict(
            title="Ridge walk", starts_at=starts_at, places=places, **extra), self.boss)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def wait_for(self, predicate, timeout=3):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if predicate():
                return True
            time.sleep(0.1)
        return False

    # -- tests

    def test_login_and_auth(self):
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertEqual(self.call("POST", "/login", {"token": "nope"})[0], 401)
        status, reply = self.call("POST", "/login/request", {"email": "stranger@x.test"})
        self.assertEqual(status, 200)
        self.assertEqual(self.mail("stranger@x.test"), [])
        _, ann, _ = self.member("Ann Smith")
        self.assertEqual(self.call("POST", "/trips", {"title": "x", "starts_at":
                                   "2027-05-01T08:00:00Z", "places": 1}, ann)[0], 403)

    def test_login_link_reusable_for_seven_days(self):
        self.call("POST", "/login/request", {"email": ORGANISER})
        token = re.search(r"token=(\S+)", self.mail(ORGANISER, "login")[-1]["body"]).group(1)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 200)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 200)
        self.set_now("2027-04-08T12:00:01Z")
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)

    def test_signup_waiting_and_auto_move_up(self):
        trip = self.trip(places=1)
        ann_id, ann, ann_mail = self.member("Ann Smith")
        bob_id, bob, bob_mail = self.member("Bob Jones")
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, ann)[1]["status"], "going")
        reply = self.call("POST", f"/trips/{trip}/signup", {}, bob)[1]
        self.assertEqual((reply["status"], reply["position"]), ("waiting", 1))
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {}, ann)[0], 200)
        self.assertEqual(len(self.mail(bob_mail, "moved_up")), 1)
        view = self.call("GET", f"/trips/{trip}", session=self.boss)[1]
        self.assertEqual([p["member_id"] for p in view["going"]], [bob_id])
        self.assertEqual(view["places_taken"], 1)
        # Re-joining goes to the back.
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, ann)[1]["status"], "waiting")

    def test_late_window_offers_to_all_and_first_accept_wins(self):
        trip = self.trip(places=1)
        _, ann, _ = self.member("Ann Smith")
        _, bob, bob_mail = self.member("Bob Jones")
        _, cat, cat_mail = self.member("Cat Brown")
        self.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.call("POST", f"/trips/{trip}/signup", {}, bob)
        self.call("POST", f"/trips/{trip}/signup", {}, cat)
        self.set_now("2027-04-30T12:00:00Z")
        self.call("POST", f"/trips/{trip}/dropout", {}, ann)
        self.assertEqual(self.mail(bob_mail, "moved_up"), [])
        self.assertEqual(len(self.mail(bob_mail, "place_free")), 1)
        self.assertEqual(len(self.mail(cat_mail, "place_free")), 1)
        self.assertEqual(len(self.mail(ORGANISER, "late_dropout")), 1)
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, cat)[1]["status"], "going")
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, bob)[0], 409)

    def test_reminder_timing_and_late_joiner(self):
        trip = self.trip(places=2)  # Saturday 1 May 2027, 09:00 London
        _, ann, ann_mail = self.member("Ann Smith")
        _, bob, bob_mail = self.member("Bob Jones")
        self.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.set_now("2027-04-29T07:59:00Z")  # 08:59 BST two days before
        time.sleep(0.6)
        self.assertEqual(self.mail(ann_mail, "reminder"), [])
        self.set_now("2027-04-29T08:00:00Z")
        self.assertTrue(self.wait_for(lambda: len(self.mail(ann_mail, "reminder")) == 1, 2))
        time.sleep(0.6)
        self.assertEqual(len(self.mail(ann_mail, "reminder")), 1)
        self.call("POST", f"/trips/{trip}/signup", {}, bob)
        self.assertEqual(len(self.mail(bob_mail, "reminder")), 1)

    def test_empty_place_alert_once_to_contacts_or_club(self):
        trip = self.trip(places=2)
        self.set_now("2027-05-01T02:00:00Z")  # six hours before
        self.assertTrue(self.wait_for(lambda: len(self.mail(ORGANISER, "empty_place")) == 1))
        time.sleep(0.6)
        self.assertEqual(len(self.mail(ORGANISER, "empty_place")), 1)

    def test_cancel_emails_everyone_and_stays_listed(self):
        trip = self.trip(places=1)
        _, ann, ann_mail = self.member("Ann Smith")
        _, bob, bob_mail = self.member("Bob Jones")
        self.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.call("POST", f"/trips/{trip}/signup", {}, bob)
        self.assertEqual(self.call("POST", f"/trips/{trip}/cancel", {}, self.boss)[0], 200)
        self.assertEqual(len(self.mail(ann_mail, "trip_cancelled")), 1)
        self.assertEqual(len(self.mail(bob_mail, "trip_cancelled")), 1)
        trips = self.call("GET", "/trips", session=ann)[1]["trips"]
        self.assertTrue(trips[0]["cancelled"])
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, bob)[0], 409)

    def test_reduce_places_keeps_overfull_and_increase_moves_up(self):
        trip = self.trip(places=2)
        _, ann, _ = self.member("Ann Smith")
        _, bob, _ = self.member("Bob Jones")
        _, cat, cat_mail = self.member("Cat Brown")
        for session in (ann, bob):
            self.call("POST", f"/trips/{trip}/signup", {}, session)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        view = self.call("GET", f"/trips/{trip}", session=self.boss)[1]
        self.assertEqual((view["places"], view["places_taken"]), (1, 2))
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, cat)[1]["status"], "waiting")
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.boss)
        self.assertEqual(len(self.mail(cat_mail, "moved_up")), 1)

    def test_guests(self):
        trip = self.trip(places=2)
        _, ann, _ = self.member("Ann Smith")
        _, bob, _ = self.member("Bob Jones")
        _, cat, cat_mail = self.member("Cat Brown")
        self.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.call("POST", f"/trips/{trip}/signup", {}, bob)
        # Full: adding a guest is refused and the booking is unchanged.
        status, reply = self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Tom T"}, ann)
        self.assertEqual(status, 409)
        # A pair waits together; a single behind them gets a single place.
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup",
                                   {"guest_name": "Dan D"}, cat)[1]["status"], "waiting")
        _, eve, eve_mail = self.member("Eve Green")
        self.call("POST", f"/trips/{trip}/signup", {}, eve)
        self.call("POST", f"/trips/{trip}/dropout", {}, bob)
        self.assertEqual(len(self.mail(eve_mail, "moved_up")), 1)
        self.assertEqual(self.mail(cat_mail, "moved_up"), [])
        view = self.call("GET", f"/trips/{trip}", session=cat)[1]
        self.assertEqual(view["me"], {"status": "waiting", "position": 1, "guest_name": "Dan D"})
        self.call("PATCH", f"/trips/{trip}", {"places": 4}, self.boss)
        view = self.call("GET", f"/trips/{trip}", session=self.boss)[1]
        self.assertEqual(view["places_taken"], 4)

    def test_privacy_of_going_list(self):
        trip = self.trip(places=1)
        _, ann, _ = self.member("Mary O'Brien", "mary@club.test")
        _, bob, _ = self.member("Bob Jones")
        self.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.call("POST", f"/trips/{trip}/signup", {}, bob)
        mine = self.call("GET", f"/trips/{trip}", session=ann)[1]
        self.assertEqual(mine["going"], [{"name": "Mary O."}])
        theirs = self.call("GET", f"/trips/{trip}", session=bob)[1]
        self.assertNotIn("going", theirs)
        self.assertNotIn("phone", json.dumps(mine) + json.dumps(theirs))

    def test_organiser_acts_for_member(self):
        trip = self.trip(places=1)
        ann_id, ann, ann_mail = self.member("Ann Smith")
        _, bob, _ = self.member("Bob Jones")
        reply = self.call("POST", f"/trips/{trip}/signup", {"member_id": ann_id}, self.boss)[1]
        self.assertEqual(reply["status"], "going")
        self.assertEqual(len(self.mail(ann_mail, "booking")), 1)
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout",
                                   {"member_id": ann_id}, bob)[0], 403)
        self.call("POST", f"/trips/{trip}/dropout", {"member_id": ann_id}, self.boss)
        self.assertEqual(len(self.mail(ann_mail, "booking")), 2)

    def test_remove_member(self):
        past = self.trip(places=1, starts_at="2027-04-02T08:00:00Z")
        future = self.trip(places=1)
        ann_id, ann, ann_mail = self.member("Ann Smith")
        _, bob, bob_mail = self.member("Bob Jones")
        self.call("POST", f"/trips/{past}/signup", {}, ann)
        self.call("POST", f"/trips/{future}/signup", {}, ann)
        self.call("POST", f"/trips/{future}/signup", {}, bob)
        self.set_now("2027-04-03T12:00:00Z")
        self.assertEqual(self.call("DELETE", f"/members/{ann_id}", session=self.boss)[0], 200)
        self.assertEqual(self.call("GET", "/trips", session=ann)[0], 401)
        self.assertEqual(len(self.mail(bob_mail, "moved_up")), 1)
        history = self.call("GET", f"/trips/{past}", session=self.boss)[1]
        self.assertEqual(history["going"][0]["name"], "Ann Smith")
        listed = self.call("GET", "/trips", session=self.boss)[1]["trips"]
        self.assertEqual([t["id"] for t in listed], [future])
        listed = self.call("GET", "/trips?include_past=true", session=self.boss)[1]["trips"]
        self.assertEqual([t["id"] for t in listed], [past, future])

    def test_contacts_and_club_contact_fallback(self):
        org_id, org, org_mail = self.member("Olga Org")
        self.call("PATCH", f"/members/{org_id}", {"organiser": True}, self.boss)
        trip = self.trip(places=1)
        self.assertEqual(self.call("PATCH", f"/trips/{trip}", {"contacts": [org_id]},
                                   self.boss)[0], 200)
        self.set_now("2027-05-01T03:00:00Z")
        self.assertTrue(self.wait_for(lambda: len(self.mail(org_mail, "empty_place")) == 1))
        self.assertEqual(self.mail(ORGANISER, "empty_place"), [])
        other = self.trip(places=1, starts_at="2027-05-02T08:00:00Z")
        self.call("PATCH", f"/trips/{other}", {"contacts": []}, self.boss)
        self.set_now("2027-05-02T03:00:00Z")
        self.assertTrue(self.wait_for(lambda: len(self.mail(ORGANISER, "empty_place")) == 1))

    def test_moving_start_time_emails_and_reminds_again(self):
        trip = self.trip(places=2)
        _, ann, ann_mail = self.member("Ann Smith")
        self.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.set_now("2027-04-29T08:00:00Z")
        self.assertTrue(self.wait_for(lambda: len(self.mail(ann_mail, "reminder")) == 1))
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-08T08:00:00Z"}, self.boss)
        self.assertEqual(len(self.mail(ann_mail, "trip_changed")), 1)
        self.assertIn("Saturday 8 May 2027, 09:00", self.mail(ann_mail, "trip_changed")[0]["body"])
        self.set_now("2027-05-06T08:00:00Z")
        self.assertTrue(self.wait_for(lambda: len(self.mail(ann_mail, "reminder")) == 2))

    def test_removed_member_can_be_added_back_with_same_id(self):
        ann_id, _, ann_mail = self.member("Ann Smith")
        self.call("DELETE", f"/members/{ann_id}", session=self.boss)
        status, reply = self.call("POST", "/members", {"email": ann_mail, "name": "Ann Smith",
                                                      "phone": "1", "organiser": False}, self.boss)
        self.assertEqual((status, reply["id"]), (201, ann_id))
        self.assertEqual(self.call("POST", "/members", {"email": ann_mail, "name": "A",
                                                       "phone": "1"}, self.boss)[0], 409)

    def test_bulk_import(self):
        status, reply = self.call("POST", "/members/import", {"members": [
            {"email": "x@club.test", "name": "X Y", "phone": "1"},
            {"email": "bad", "name": "Bad"},
            {"email": ORGANISER, "name": "Dup"}]}, self.boss)
        self.assertEqual(status, 200)
        self.assertEqual(len(reply["created"]), 1)
        self.assertEqual([s["row"] for s in reply["skipped"]], [1, 2])

    def test_removing_guest_from_waiting_pair_moves_them_up(self):
        trip = self.trip(places=1)
        _, cat, cat_mail = self.member("Cat Brown")
        self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Dan D"}, cat)
        self.call("POST", f"/trips/{trip}/dropout", {"guest_only": True}, cat)
        self.assertEqual(len(self.mail(cat_mail, "moved_up")), 1)

    def test_state_survives_restart(self):
        trip = self.trip()
        self.stop_server()
        self.start_server()
        self.assertEqual(self.call("GET", f"/trips/{trip}", session=self.boss)[0], 200)


if __name__ == "__main__":
    unittest.main()
