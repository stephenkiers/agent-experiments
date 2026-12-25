"""Shared fixture: a club in a temporary folder, driven through the real HTTP request handler.

No port is opened: the handler class built by `make_server` is fed requests from memory.
The clock is moved by writing `now.txt`, and mail is read back from the outbox folder.
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from club import web
from club.startup import open_club

HOME = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"

NOW = "2027-04-01T12:00:00Z"
START = "2027-05-01T08:00:00Z"          # a Saturday; the club is in London (BST)
MEALS_LOCK = "2027-04-29T08:00:00Z"     # 48 hours before
REMINDER = "2027-04-29T08:00:00Z"       # two days before, 09:00 club time
LATE = "2027-04-30T09:00:00Z"           # inside the last 24 hours
ALERT = "2027-05-01T03:00:00Z"          # inside the last 6 hours
AFTER = "2027-05-02T08:00:00Z"


class _FakeServer:
    """Stands in for ThreadingHTTPServer so that nothing is bound."""

    def __init__(self, address, handler):
        self.handler = handler


class _FakeSocket:
    def __init__(self, request: bytes):
        self.request = request
        self.reply = bytearray()

    def makefile(self, *args, **kwargs):
        return io.BytesIO(self.request)

    def sendall(self, data):
        self.reply.extend(data)


class ClubTest(unittest.TestCase):
    config: dict = {}
    environ: dict = {"AUTH": "header"}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.set_time(NOW)
        if self.config:
            (self.data / "config.json").write_text(json.dumps(self.config))
        self._emails = {1: BOSS}
        self.open()

    def open(self, **extra):
        """Start (or restart) the club on this test's data folder."""
        environ = {"DATA_DIR": str(self.data), "ORGANISER_EMAIL": BOSS, **self.environ, **extra}
        self.office, _ = open_club(environ, HOME)
        with mock.patch.object(web, "ThreadingHTTPServer", _FakeServer):
            self.handler = web.make_server(self.office, 0).handler

    def set_time(self, text):
        (self.data / "now.txt").write_text(text)

    def at(self, text):
        """Move the clock and do what has fallen due."""
        self.set_time(text)
        self.office.tick()

    # ----- requests ------------------------------------------------------------------------------

    stand_in = None  # when set, calls made as member 1 (the boss) are made as this member instead

    def call(self, method, path, body=None, who=1, headers=None, raw=None):
        """(status, reply). `who` is a member id, an address, or None for nobody."""
        if who == 1 and self.stand_in is not None:
            who = self.stand_in
        data = raw if raw is not None else (b"" if body is None else json.dumps(body).encode())
        lines = [f"{method} {path} HTTP/1.1", "Host: club", "Connection: close",
                 f"Content-Length: {len(data)}"]
        if who is not None:
            lines.append(f"X-Member-Email: {self._emails.get(who, who)}")
        lines += [f"{name}: {value}" for name, value in (headers or {}).items()]
        socket = _FakeSocket(("\r\n".join(lines) + "\r\n\r\n").encode() + data)
        self.handler(socket, ("127.0.0.1", 1), None)
        head, _, payload = bytes(socket.reply).partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(payload)

    def ok(self, method, path, body=None, who=1, **kwargs):
        status, reply = self.call(method, path, body, who, **kwargs)
        self.assertIn(status, (200, 201), f"{method} {path} -> {status} {reply}")
        return reply

    def refused(self, status, method, path, body=None, who=1, **kwargs):
        got, reply = self.call(method, path, body, who, **kwargs)
        self.assertEqual(got, status, f"{method} {path} -> {got} {reply}")
        return reply["message"]

    # ----- shorthand -----------------------------------------------------------------------------

    def member(self, name, organiser=False, phone="0700"):
        email = name.split()[0].lower() + "@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "phone": phone,
                                                 "organiser": organiser})["id"]
        self._emails[member_id] = email
        return member_id

    def members(self, *names):
        return [self.member(name) for name in names]

    def trip(self, places=10, starts_at=START, title="Peak walk"):
        return self.ok("POST", "/trips", {"title": title, "starts_at": starts_at, "places": places},
                       who=BOSS)["id"]

    def join(self, trip, member, guest=None):
        return self.ok("POST", f"/trips/{trip}/signup", {"guest_name": guest} if guest else {}, who=member)

    def leave(self, trip, member):
        return self.ok("POST", f"/trips/{trip}/dropout", {}, who=member)

    def standing(self, trip, member):
        return self.ok("GET", f"/trips/{trip}", who=member)["me"]

    # ----- mail ----------------------------------------------------------------------------------

    def mails(self, kind=None):
        messages = [json.loads(path.read_text()) for path in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in messages if kind in (None, m["kind"])]

    def mailed(self, kind):
        """Who has had a mail of this kind, in order, by first name."""
        return [m["to"].split("@")[0] for m in self.mails(kind)]
