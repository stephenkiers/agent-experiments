"""Drives the whole application in-process: the same routing, storage, mail and
timer as the real server, without needing a network port.
"""
import json
import re
import shutil
import tempfile
import threading
import unittest
from pathlib import Path

from club.app import App
from club.errors import Refused
from club.web import dispatch

CHAIR = "chair@example.org"
START = "2027-05-01T08:00:00Z"          # Saturday 1 May
WALK = "2027-05-15T09:00:00Z"           # Saturday 15 May, 10:00 in London
LATE = "2027-05-14T14:00:00Z"           # Friday 15:00, inside the last 24 hours


class ServerTest(unittest.TestCase):
    config = None

    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        self.clock(START)
        if self.config:
            (self.data / "config.json").write_text(json.dumps(self.config))
        self.app = None
        self.start()
        self.addCleanup(shutil.rmtree, self.data)
        self.addCleanup(self.stop)
        self.chair = self.log_in(CHAIR)

    def start(self):
        self.app = App(self.data, CHAIR)
        self.timer = threading.Thread(target=self.app.run_timer, daemon=True)
        self.timer.start()

    def stop(self):
        self.app.stop()
        self.timer.join(5)
        self.app.db.close()

    def clock(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, body=None, session=None):
        headers = {"Authorization": f"Bearer {session}"} if session else {}
        raw = b"" if body is None else json.dumps(body).encode()
        try:
            return dispatch(self.app, method, path, headers, raw)
        except Refused as refusal:
            return refusal.status, {"error": str(refusal)}

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session)
        self.assertLess(status, 300, reply)
        return reply

    def mails(self, to=None, kind=None):
        found = [json.loads(p.read_text())
                 for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found
                if (to is None or m["to"] == to) and (kind is None or m["kind"] == kind)]

    def kinds(self, to):
        return [m["kind"] for m in self.mails(to)]

    def clear_mail(self):
        shutil.rmtree(self.data / "outbox", ignore_errors=True)

    def log_in(self, email):
        self.ok("POST", "/login/request", {"email": email})
        body = self.mails(email, "login")[-1]["body"]
        token = re.search(r"token=([\w-]+)", body).group(1)
        return self.ok("POST", "/login", {"token": token})["session"]

    def member(self, name):
        """Add a member and log them in; returns (id, email, session)."""
        email = f"{name.split()[0].lower()}@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": name,
                                                 "phone": "0700"}, self.chair)["id"]
        return member_id, email, self.log_in(email)

    def trip(self, places=1, starts_at=WALK):
        return self.ok("POST", "/trips", {"title": "Ridge Walk", "starts_at": starts_at,
                                          "places": places}, self.chair)["id"]

    def signup(self, trip, who, **body):
        return self.ok("POST", f"/trips/{trip}/signup", body, who[2])

    def dropout(self, trip, who):
        self.ok("POST", f"/trips/{trip}/dropout", {}, who[2])

    def accept(self, trip, who):
        return self.call("POST", f"/trips/{trip}/accept", {}, who[2])

    def see(self, trip, who=None):
        return self.ok("GET", f"/trips/{trip}", session=who[2] if who else self.chair)

    def going(self, trip):
        return [p["member_id"] for p in self.see(trip)["going"]]
