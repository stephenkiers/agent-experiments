"""Start the server, call it over HTTP, read the outbox."""
from __future__ import annotations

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
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"
DEADLINE_SECONDS = 15.0

Json = dict[str, Any]


class ServiceTestCase(unittest.TestCase):
    """A fresh server for each test, with mail that can be switched off."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        self.data.mkdir()
        self.clock("2027-05-01T08:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.server: subprocess.Popen[bytes] | None = None
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.login(BOSS)

    # --- the server -------------------------------------------------------------

    def environment(self) -> dict[str, str]:
        return {"PORT": str(self.port), "DATA_DIR": str(self.data), "ORGANISER_EMAIL": BOSS,
                "MAIL_SENDER": "failing_sender:send"}

    def start(self) -> None:
        env = dict(os.environ, PYTHONPATH=str(ROOT / "tests"), **self.environment())
        self.server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                       stderr=subprocess.DEVNULL)

        def healthy() -> bool:
            try:
                return self.call("GET", "/health")[0] == 200
            except OSError:
                return False

        self.wait_for(healthy)

    def stop(self) -> None:
        if self.server is not None:
            self.server.terminate()
            self.server.wait()

    def call(self, method: str, path: str, body: Json | None = None,
             session: str | None = None) -> tuple[int, Json]:
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", "Bearer " + session)
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    # --- helpers ----------------------------------------------------------------

    def ok(self, method: str, path: str, body: Json | None = None,
           session: str | None = None) -> Json:
        status, reply = self.call(method, path, body, session or self.boss)
        self.assertLess(status, 300, reply)
        return reply

    def wait_for(self, condition: Callable[[], bool]) -> None:
        deadline = time.monotonic() + DEADLINE_SECONDS
        while not condition():
            if time.monotonic() > deadline:
                self.fail("gave up waiting")
            time.sleep(0.05)

    def clock(self, text: str) -> None:
        partial = self.data / "now.tmp"
        partial.write_text(text)
        partial.replace(self.data / "now.txt")

    def mail_down(self, down: bool = True) -> None:
        flag = self.data / "mail_down"
        if down:
            flag.touch()
        else:
            flag.unlink()

    def mails(self, kind: str | None = None, to: str | None = None) -> list[Json]:
        found = [json.loads(p.read_text())
                 for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def login(self, email: str) -> str:
        before = len(self.mails("login", email))
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        self.wait_for(lambda: len(self.mails("login", email)) > before)
        link = self.mails("login", email)[-1]["body"]
        found = re.search(r"https://club\.example/login\?token=(\S+)", link)
        assert found is not None
        status, reply = self.call("POST", "/login", {"token": found.group(1)})
        self.assertEqual(status, 200)
        return str(reply["session"])

    def member(self, name: str, organiser: bool = False) -> Member:
        email = name.split()[0].lower() + "@example.org"
        member_id = self.ok("POST", "/members", {
            "email": email, "name": name, "phone": "0700", "organiser": organiser})["id"]
        return Member(member_id, email, self.login(email))

    def members(self, *names: str) -> list[Member]:
        return [self.member(name) for name in names]

    def trip(self, places: int = 1, starts: str = "2027-05-20T08:00:00Z") -> int:
        body = {"title": "Ridge walk", "starts_at": starts, "places": places}
        return int(self.ok("POST", "/trips", body)["id"])

    def act(self, trip: int, action: str, who: Member,
            **body: object) -> tuple[int, Json]:
        return self.call("POST", f"/trips/{trip}/{action}", body, who.session)

    def show(self, trip: int, session: str | None = None) -> Json:
        return self.ok("GET", f"/trips/{trip}", session=session)

    def going(self, trip: int) -> list[int]:
        return [p["member_id"] for p in self.show(trip)["going"]]

    def waiting(self, trip: int) -> list[int]:
        return [p["member_id"] for p in self.show(trip)["waiting"]]


class Member:
    def __init__(self, member_id: int, email: str, session: str) -> None:
        self.id = member_id
        self.email = email
        self.session = session
