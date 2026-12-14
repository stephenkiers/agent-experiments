"""Starts a real server for each test and talks to it over HTTP."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@example.org"
START = "2027-05-10T08:00:00Z"  # 09:00 British Summer Time


class Person(NamedTuple):
    id: int
    email: str
    session: str


class ServiceCase(unittest.TestCase):
    server: subprocess.Popen[bytes]

    def setUp(self) -> None:
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data, ignore_errors=True)
        self.clock("2027-05-01T08:00:00Z")
        self.start()
        self.boss = self.login(BOSS)

    def environment(self, port: int) -> Dict[str, str]:
        return dict(os.environ, PORT=str(port), DATA_DIR=self.data, ORGANISER_EMAIL=BOSS)

    def start(self) -> None:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        self.server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=self.environment(port),
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self) -> None:
        self.server.terminate()
        self.server.wait()

    def path(self, name: str) -> str:
        return os.path.join(self.data, name)

    def write(self, name: str, text: str) -> None:
        with open(self.path(name), "w", encoding="utf-8") as handle:
            handle.write(text)

    def clock(self, now: str) -> None:
        self.write("now.txt", now)

    def settle(self) -> None:
        """Give the timer time to act."""
        time.sleep(1.2)

    def call(self, method: str, path: str, body: Optional[Dict[str, Any]] = None,
             session: Optional[str] = None) -> Tuple[int, Any]:
        request = urllib.request.Request(
            self.url + path, method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def mail(self, kind: Optional[str] = None, to: Optional[str] = None) -> List[Dict[str, Any]]:
        folder = self.path("outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                with open(os.path.join(folder, name), encoding="utf-8") as handle:
                    message = json.load(handle)
                if kind in (None, message["kind"]) and to in (None, message["to"]):
                    found.append(message)
        return found

    def login(self, email: str) -> str:
        self.call("POST", "/login/request", {"email": email})
        token = self.mail("login", email)[-1]["body"].split("token=")[1].split()[0]
        return str(self.call("POST", "/login", {"token": token})[1]["session"])

    def member(self, first: str) -> Person:
        email = f"{first}@example.org"
        status, body = self.call(
            "POST", "/members", {"email": email, "name": f"{first.title()} Oak", "phone": "0700"}, self.boss)
        self.assertEqual(status, 201, body)
        return Person(body["id"], email, self.login(email))

    def trip(self, places: int = 1, starts_at: str = START) -> int:
        status, body = self.call(
            "POST", "/trips", {"title": "Fells", "starts_at": starts_at, "places": places}, self.boss)
        self.assertEqual(status, 201, body)
        return int(body["id"])

    def signup(self, trip: int, session: str, **body: object) -> Tuple[int, Any]:
        return self.call("POST", f"/trips/{trip}/signup", body, session)

    def drop(self, trip: int, session: str, **body: object) -> Tuple[int, Any]:
        return self.call("POST", f"/trips/{trip}/dropout", body, session)

    def change(self, trip: int, **body: object) -> Tuple[int, Any]:
        return self.call("PATCH", f"/trips/{trip}", body, self.boss)

    def view(self, trip: int, session: str) -> Any:
        return self.call("GET", f"/trips/{trip}", session=session)[1]
