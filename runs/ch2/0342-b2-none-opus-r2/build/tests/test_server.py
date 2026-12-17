"""End-to-end tests: start `server.py` and talk to it over HTTP, as a client would.

    python3 -m unittest discover tests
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
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from clubtrips.api import App, start_scheduler  # noqa: E402
from clubtrips.clock import Clock  # noqa: E402
from clubtrips.service import ensure_first_organiser  # noqa: E402
from clubtrips.store import Store  # noqa: E402
ORGANISER = "boss@club.example"


def free_port():
    """A free local port, or None where opening ports isn't allowed (some sandboxes)."""
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]
    except PermissionError:
        return None


class InProcessServer:
    """Stands in for `server.py` where ports can't be opened: same App, no sockets."""

    def __init__(self, data_dir):
        clock = Clock(data_dir)
        store = Store(data_dir)
        if store.is_new:
            with store.transaction() as tx:
                ensure_first_organiser(tx, ORGANISER, clock.now())
        self.app = App(store, clock)
        self._stop = start_scheduler(store, clock)

    def call(self, method, path, body, session):
        # Round-trip through JSON so replies look exactly as they would over HTTP.
        status, reply = self.app.request(method, path, session, json.loads(json.dumps(body or {})))
        return status, json.loads(json.dumps(reply))

    def terminate(self):
        self._stop.set()

    def wait(self, timeout):
        pass


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.data_dir = Path(tempfile.mkdtemp())
        self.set_now("2027-04-01T08:00:00Z")
        self.start()
        self.org = self.login(ORGANISER)

    def tearDown(self):
        self.stop()
        shutil.rmtree(self.data_dir, ignore_errors=True)

    # -- helpers ----------------------------------------------------------

    def start(self):
        self.port = free_port()
        if self.port is None:
            self.proc = InProcessServer(self.data_dir)
            return
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data_dir),
                   ORGANISER_EMAIL=ORGANISER)
        self.proc = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                     stdout=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("server did not start")

    def stop(self):
        self.proc.terminate()
        self.proc.wait(5)

    def set_now(self, when):
        (self.data_dir / "now.txt").write_text(when)

    def call(self, method, path, body=None, session=None):
        if isinstance(self.proc, InProcessServer):
            return self.proc.call(method, path, body, session)
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data,
                                     method=method)
        req.add_header("Content-Type", "application/json")
        if session:
            req.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def ok(self, method, path, body=None, session=None, status=200):
        code, reply = self.call(method, path, body, session)
        self.assertEqual(code, status, reply)
        return reply

    def mail(self, to=None, kind=None):
        found = []
        for f in sorted((self.data_dir / "outbox").glob("*.json")):
            m = json.loads(f.read_text())
            if (to is None or m["to"] == to) and (kind is None or m["kind"] == kind):
                found.append(m)
        return found

    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        body = self.mail(email, "login")[-1]["body"]
        token = re.search(r"https://club\.example/login\?token=(\S+)", body).group(1)
        return self.ok("POST", "/login", {"token": token})["session"]

    def add_member(self, name, organiser=False):
        email = f"{name.lower()}@club.example"
        member_id = self.ok("POST", "/members", {"email": email, "name": name,
                                                 "phone": "0123", "organiser": organiser},
                            self.org, status=201)["id"]
        return member_id, self.login(email)

    def add_trip(self, places=2, starts_at="2027-05-01T08:00:00Z"):
        return self.ok("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                          "places": places}, self.org, status=201)["id"]

    def wait_for(self, predicate, timeout=3):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if predicate():
                return True
            time.sleep(0.05)
        return False

    # -- tests ------------------------------------------------------------

    def test_login(self):
        code, reply = self.call("POST", "/login", {"token": "nonsense"})
        self.assertEqual(code, 401)
        self.assertIn("error", reply)
        # Unknown addresses get the same answer but no email.
        self.ok("POST", "/login/request", {"email": "stranger@example.org"})
        self.assertEqual(self.mail("stranger@example.org"), [])
        # A link works once.
        self.ok("POST", "/login/request", {"email": ORGANISER})
        token = re.search(r"token=(\S+)", self.mail(ORGANISER, "login")[-1]["body"]).group(1)
        reply = self.ok("POST", "/login", {"token": token})
        self.assertTrue(reply["organiser"])
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)
        self.assertEqual(self.call("GET", "/trips")[0], 401)

    def test_members_cannot_organise(self):
        _, ann = self.add_member("Ann")
        self.assertEqual(self.call("POST", "/trips", {"title": "x", "starts_at":
                                   "2027-05-01T08:00:00Z", "places": 1}, ann)[0], 403)
        self.assertEqual(self.call("POST", "/members", {"email": "a@b.cd", "name": "x",
                                   "phone": ""}, ann)[0], 403)

    def test_waiting_list_and_promotion(self):
        ann_id, ann = self.add_member("Ann")
        bob_id, bob = self.add_member("Bob")
        cat_id, cat = self.add_member("Cat")
        trip = self.add_trip(places=1)

        self.assertEqual(self.ok("POST", f"/trips/{trip}/signup", {}, ann), {"status": "going"})
        self.assertEqual(self.ok("POST", f"/trips/{trip}/signup", {}, bob),
                         {"status": "waiting", "position": 1})
        self.assertEqual(self.ok("POST", f"/trips/{trip}/signup", {}, cat),
                         {"status": "waiting", "position": 2})

        view = self.ok("GET", f"/trips/{trip}", session=self.org)
        self.assertEqual(view["places_taken"], 1)
        self.assertEqual([p["member_id"] for p in view["going"]], [ann_id])
        self.assertEqual([p["member_id"] for p in view["waiting"]], [bob_id, cat_id])
        self.assertNotIn("going", self.ok("GET", f"/trips/{trip}", session=ann))

        self.ok("POST", f"/trips/{trip}/dropout", {}, ann)
        self.assertEqual(len(self.mail("bob@club.example", "place_offered")), 1)
        view = self.ok("GET", f"/trips/{trip}", session=self.org)
        self.assertEqual([p["member_id"] for p in view["going"]], [bob_id])
        self.assertEqual([p["member_id"] for p in view["waiting"]], [cat_id])

        # Raising places promotes; lowering moves the latest back to the front of the queue.
        self.ok("PATCH", f"/trips/{trip}", {"places": 2}, self.org)
        self.assertEqual(self.ok("GET", f"/trips/{trip}", session=self.org)["places_taken"], 2)
        self.ok("PATCH", f"/trips/{trip}", {"places": 1}, self.org)
        view = self.ok("GET", f"/trips/{trip}", session=self.org)
        self.assertEqual([p["member_id"] for p in view["going"]], [bob_id])
        self.assertEqual([p["member_id"] for p in view["waiting"]], [cat_id])
        self.assertEqual(len(self.mail("cat@club.example", "place_lost")), 1)

    def test_delete_member_frees_place(self):
        ann_id, ann = self.add_member("Ann")
        bob_id, bob = self.add_member("Bob")
        trip = self.add_trip(places=1)
        self.ok("POST", f"/trips/{trip}/signup", {}, ann)
        self.ok("POST", f"/trips/{trip}/signup", {}, bob)
        self.ok("DELETE", f"/members/{ann_id}", session=self.org)
        self.assertEqual(self.call("GET", "/trips", session=ann)[0], 401)
        view = self.ok("GET", f"/trips/{trip}", session=self.org)
        self.assertEqual([p["member_id"] for p in view["going"]], [bob_id])

    def test_cancel_and_change_notify(self):
        _, ann = self.add_member("Ann")
        trip = self.add_trip()
        self.ok("POST", f"/trips/{trip}/signup", {}, ann)
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-02T08:00:00Z"}, self.org)
        self.assertEqual(len(self.mail("ann@club.example", "trip_changed")), 1)
        self.ok("POST", f"/trips/{trip}/cancel", {}, self.org)
        self.assertEqual(len(self.mail("ann@club.example", "trip_cancelled")), 1)
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, ann)[0], 409)

    def test_reminder_sent_when_clock_moves(self):
        _, ann = self.add_member("Ann")
        trip = self.add_trip()
        self.ok("POST", f"/trips/{trip}/signup", {}, ann)
        time.sleep(0.6)
        self.assertEqual(self.mail("ann@club.example", "reminder"), [])
        self.set_now("2027-04-30T09:00:00Z")
        self.assertTrue(self.wait_for(lambda: self.mail("ann@club.example", "reminder")))
        time.sleep(0.6)
        self.assertEqual(len(self.mail("ann@club.example", "reminder")), 1)

    def test_late_signup_is_reminded_at_once(self):
        _, ann = self.add_member("Ann")
        trip = self.add_trip(starts_at="2027-04-01T20:00:00Z")
        self.ok("POST", f"/trips/{trip}/signup", {}, ann)
        self.assertTrue(self.wait_for(lambda: self.mail("ann@club.example", "reminder")))

    def test_no_changes_after_start(self):
        _, ann = self.add_member("Ann")
        trip = self.add_trip()
        self.ok("POST", f"/trips/{trip}/signup", {}, ann)
        self.set_now("2027-05-01T08:00:00Z")
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {}, ann)[0], 409)
        self.assertEqual(self.ok("GET", f"/trips/{trip}", session=ann)["status"], "started")

    def test_data_survives_restart(self):
        _, ann = self.add_member("Ann")
        trip = self.add_trip()
        self.ok("POST", f"/trips/{trip}/signup", {}, ann)
        self.stop()
        self.start()
        self.assertEqual(self.ok("GET", f"/trips/{trip}", session=ann)["places_taken"], 1)

    def test_bad_input(self):
        for body in [{"title": "", "starts_at": "2027-05-01T08:00:00Z", "places": 1},
                     {"title": "x", "starts_at": "soon", "places": 1},
                     {"title": "x", "starts_at": "2020-01-01T08:00:00Z", "places": 1},
                     {"title": "x", "starts_at": "2027-05-01T08:00:00Z", "places": 0}]:
            code, reply = self.call("POST", "/trips", body, self.org)
            self.assertEqual(code, 400, body)
            self.assertIn("error", reply)
        self.assertEqual(self.call("GET", "/trips/999", session=self.org)[0], 404)


if __name__ == "__main__":
    unittest.main()
