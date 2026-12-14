"""Drives the real HTTP handler in memory, with the clock in now.txt.

No timer threads run unless a test starts them: `run_timers` does one pass of
the timed work on the spot, so "nothing was sent" means something.
"""
from __future__ import annotations

import io
import json
import logging
import pathlib
import tempfile
import types
import unittest
from typing import Any

from club.api import Handler
from club.app import App

BOSS = "boss@example.org"
START = "2027-05-01T08:00:00Z"  # 09:00 in London

logging.getLogger("club").setLevel(logging.CRITICAL)


class Connection:
    """Stands in for a socket, so the tests need no network access."""

    def __init__(self, request: bytes) -> None:
        self.request, self.reply = io.BytesIO(request), bytearray()

    def settimeout(self, seconds: float) -> None:
        pass

    def makefile(self, *args: object, **kwargs: object) -> io.BytesIO:
        return self.request

    def sendall(self, data: bytes) -> None:
        self.reply += data


class Person:
    def __init__(self, member_id: int, email: str, key: str) -> None:
        self.id, self.email, self.key = member_id, email, key


class ServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = pathlib.Path(folder.name) / "data"
        self.data.mkdir()
        self.clock("2027-04-01T08:00:00Z")
        self.start()
        self.addCleanup(lambda: self.app.stop())
        self.boss = self.login(BOSS)

    def start(self, organiser: str = BOSS) -> None:
        self.app = App(str(self.data), organiser)

    def restart(self, organiser: str = BOSS) -> None:
        self.app.stop()
        self.start(organiser)

    def clock(self, text: str) -> None:
        (self.data / "now.txt").write_text(text)

    def run_timers(self) -> None:
        self.app.tick()
        self.app.postman.deliver_due()

    def call(self, method: str, path: str, body: object = None,
             who: str | None = None) -> tuple[int, Any]:
        payload = b"" if body is None else json.dumps(body).encode()
        head = f"{method} {path} HTTP/1.1\r\nContent-Length: {len(payload)}\r\n"
        if who:
            head += f"Authorization: Bearer {who}\r\n"
        connection = Connection(head.encode() + b"\r\n" + payload)
        Handler(connection, ("127.0.0.1", 0), types.SimpleNamespace(app=self.app))  # type: ignore[arg-type]
        headers, _, reply = bytes(connection.reply).partition(b"\r\n\r\n")
        return int(headers.split()[1]), json.loads(reply)

    def ok(self, method: str, path: str, body: object = None, who: str | None = None) -> Any:
        status, reply = self.call(method, path, body, who)
        self.assertIn(status, (200, 201), reply)
        return reply

    def mail(self, kind: str | None = None, to: str | None = None) -> list[dict[str, Any]]:
        found = [json.loads(p.read_text())
                 for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def token(self, email: str) -> str:
        link: str = self.mail("login", email)[-1]["body"]
        return link.split("https://club.example/login?token=")[1].split()[0]

    def login(self, email: str) -> str:
        self.ok("POST", "/login/request", {"email": email})
        session: str = self.ok("POST", "/login", {"token": self.token(email)})["session"]
        return session

    def member(self, name: str) -> Person:
        email = f"{name.split()[0].lower()}@example.org"
        member_id = self.ok("POST", "/members", {
            "email": email, "name": name, "phone": "0700", "organiser": False}, self.boss)["id"]
        return Person(member_id, email, self.login(email))

    def members(self, *names: str) -> list[Person]:
        return [self.member(f"{name} Smith") for name in names]

    def trip(self, places: int = 1, starts_at: str = START, **extra: object) -> int:
        trip_id: int = self.ok("POST", "/trips", {
            "title": "Ridge walk", "starts_at": starts_at, "places": places, **extra},
            self.boss)["id"]
        return trip_id

    def change(self, trip: int, **changes: object) -> None:
        self.ok("PATCH", f"/trips/{trip}", changes, self.boss)

    def act(self, trip: int, action: str, person: Person,
            **body: object) -> tuple[int, Any]:
        return self.call("POST", f"/trips/{trip}/{action}", body, person.key)

    def show(self, trip: int, who: str | None = None) -> Any:
        return self.ok("GET", f"/trips/{trip}", who=who or self.boss)

    def break_mail(self) -> None:
        outbox = self.data / "outbox"
        outbox.rename(self.data / "saved")
        outbox.write_text("in the way")

    def mend_mail(self) -> None:
        (self.data / "outbox").unlink()
        (self.data / "saved").rename(self.data / "outbox")

    def failures(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = self.ok(
            "GET", "/mail/failures", who=self.boss)["failures"]
        return found
