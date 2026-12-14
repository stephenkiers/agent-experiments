"""Runs the real server in a temporary folder and talks to it over HTTP."""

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
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORGANISER = "olive@club.example"
START = "2027-05-10T08:00:00Z"


@dataclass(frozen=True)
class Answer:
    status: int
    body: dict[str, object]


@dataclass(frozen=True)
class Person:
    id: int
    email: str
    session: str


def wait_for(condition: Callable[[], bool], seconds: float = 3.0) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.05)
    return False


class ServerTest(unittest.TestCase):
    """Each test gets a fresh server, clock set to 1 April 2027, and a logged-in organiser."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        self.data.mkdir()
        self.set_time("2027-04-01T12:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = int(probe.getsockname()[1])
        environment = {
            "PATH": os.environ["PATH"],
            "HOME": folder.name,
            "PORT": str(self.port),
            "DATA_DIR": str(self.data),
            "ORGANISER_EMAIL": ORGANISER,
        }
        self.log = Path(folder.name) / "server.log"
        with self.log.open("wb") as log:
            process = subprocess.Popen(
                [sys.executable, str(ROOT / "server.py")],
                env=environment,
                cwd=folder.name,
                stdout=log,
                stderr=log,
            )
        self.addCleanup(process.wait, 10)
        self.addCleanup(process.terminate)
        if not wait_for(self._ready, 10):
            self.fail(f"server did not start: {self.log.read_text()}")
        self.organiser = self.log_in(ORGANISER)

    def _ready(self) -> bool:
        try:
            return self.call("GET", "/health").status == 200
        except urllib.error.URLError:
            return False

    def set_time(self, moment: str) -> None:
        staged = self.data / "now.tmp"
        staged.write_text(moment)
        staged.replace(self.data / "now.txt")

    def call(
        self,
        method: str,
        path: str,
        body: object = None,
        who: Person | None = None,
        headers: dict[str, str] | None = None,
    ) -> Answer:
        sent = dict(headers or {})
        if who is not None:
            sent["Authorization"] = f"Bearer {who.session}"
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=None if body is None else json.dumps(body).encode(),
            headers=sent,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return Answer(response.status, json.loads(response.read()))
        except urllib.error.HTTPError as error:
            with error:
                return Answer(error.code, json.loads(error.read()))

    def mail(self, kind: str | None = None, to: str | None = None) -> list[dict[str, str]]:
        found: list[dict[str, str]] = []
        for path in sorted((self.data / "outbox").glob("*.json")):
            message: dict[str, str] = json.loads(path.read_text())
            if (kind is None or message["kind"] == kind) and (to is None or message["to"] == to):
                found.append(message)
        return found

    def token_for(self, email: str) -> str:
        self.assertEqual(self.call("POST", "/login/request", {"email": email}).status, 200)
        return self.mail("login", email)[-1]["body"].split("?token=")[1].split()[0]

    def log_in(self, email: str) -> Person:
        answer = self.call("POST", "/login", {"token": self.token_for(email)})
        self.assertEqual(answer.status, 200)
        return Person(int(str(answer.body["member_id"])), email, str(answer.body["session"]))

    def member(self, name: str, organiser: bool = False) -> Person:
        email = f"{name.split()[0].lower()}@club.example"
        body = {"email": email, "name": name, "phone": "07700 900123", "organiser": organiser}
        self.assertEqual(self.call("POST", "/members", body, self.organiser).status, 201)
        return self.log_in(email)

    def trip(self, places: int = 1, starts_at: str = START) -> int:
        body = {"title": "Ridge walk", "starts_at": starts_at, "places": places}
        answer = self.call("POST", "/trips", body, self.organiser)
        self.assertEqual(answer.status, 201, answer.body)
        return int(str(answer.body["id"]))

    def sign_up(self, trip: int, who: Person, **body: object) -> Answer:
        return self.call("POST", f"/trips/{trip}/signup", body, who)

    def drop_out(self, trip: int, who: Person) -> Answer:
        return self.call("POST", f"/trips/{trip}/dropout", {}, who)

    def show(self, trip: int, who: Person) -> dict[str, object]:
        return self.call("GET", f"/trips/{trip}", who=who).body
