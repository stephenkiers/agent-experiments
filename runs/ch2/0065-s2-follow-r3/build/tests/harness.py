"""Drives the service in-process: real HTTP bytes through the real handler, no port needed."""

import io
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from club import members, scheduler, web
from club.app import App
from club.clock import format_time, parse_time
from club.config import load_config

ROOT = Path(__file__).parent.parent
BOSS = "boss@example.org"


class _Socket:
    def __init__(self, data):
        self.incoming, self.sent = io.BytesIO(data), b""

    def makefile(self, *args, **kwargs):
        return self.incoming

    def sendall(self, data):
        self.sent += bytes(data)

    def settimeout(self, seconds):
        pass


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.clock("2027-05-01T08:00:00Z")
        self.app = App(self.data, load_config(ROOT, self.data, BOSS))
        self.addCleanup(self.app._db.close)
        self.app.run(lambda ctx: members.ensure_first_organiser(ctx, BOSS))
        self.handler = type("H", (web.Handler,), {"app": self.app})
        self.seen = set()
        self.boss = self.login(BOSS)

    # -- the clock and timed work
    def clock(self, text):
        (self.data / "now.txt").write_text(text)

    def later(self, **delta):
        now = parse_time((self.data / "now.txt").read_text())
        self.clock(format_time(now + timedelta(**delta)))
        self.tick()

    def tick(self):
        scheduler.tick(self.app)

    # -- requests
    def raw(self, request):
        sock = _Socket(request)
        self.handler(sock, ("127.0.0.1", 0), None)
        head, _, body = sock.sent.partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(body)

    def call(self, method, path, body=None, session=None, expect=None):
        data = b"" if body is None else json.dumps(body).encode()
        auth = f"Authorization: Bearer {session}\r\n" if session else ""
        status, reply = self.raw(
            f"{method} {path} HTTP/1.1\r\n{auth}Content-Length: {len(data)}\r\n\r\n".encode() + data)
        if expect is None:
            self.assertLess(status, 300, reply)
        else:
            self.assertEqual(status, expect, reply)
        return reply

    # -- mail
    def mail(self):
        """Mail written since the last time this was called."""
        new = sorted(p for p in (self.data / "outbox").glob("*.json") if p.name not in self.seen)
        self.seen.update(p.name for p in new)
        return [json.loads(p.read_text()) for p in new]

    def kinds(self, to=None):
        return sorted((m["to"].split("@")[0], m["kind"]) for m in self.mail()
                      if to is None or m["to"] == to)

    # -- shortcuts
    def login(self, email):
        self.mail()
        self.call("POST", "/login/request", {"email": email})
        (message,) = self.mail()
        token = message["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, who, name=None, organiser=False):
        email = f"{who}@example.org"
        made = self.call("POST", "/members", {
            "email": email, "name": name or f"{who.title()} Jones", "phone": "07700 900000",
            "organiser": organiser}, self.boss, expect=201)
        session = self.login(email)
        return type("Member", (), {"id": made["id"], "s": session, "email": email})

    def trip(self, places=1, starts_at="2027-05-20T10:00:00Z"):
        return self.call("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                            "places": places}, self.boss, expect=201)["id"]

    def signup(self, trip, member, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, member.s)

    def dropout(self, trip, member):
        return self.call("POST", f"/trips/{trip}/dropout", {}, member.s)

    def view(self, trip, member=None):
        return self.call("GET", f"/trips/{trip}", session=member.s if member else self.boss)
