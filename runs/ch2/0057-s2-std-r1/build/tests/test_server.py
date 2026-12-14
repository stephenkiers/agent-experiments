"""``python3 server.py`` as a whole process: starting, refusing to start, timed work."""

import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

SERVER = Path(__file__).resolve().parent.parent / "server.py"


def spare_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: object = probe.getsockname()[1]
    assert isinstance(port, int)
    return port


class ProcessTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "new" / "data"
        self.port = 8000
        self.environment = {
            "PATH": os.environ["PATH"],
            "PORT": str(self.port),
            "DATA_DIR": str(self.data),
            "ORGANISER_EMAIL": "olive@example.org",
        }

    def request(self, method: str, path: str, body: object = None, session: str = "") -> str:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            headers = {"Authorization": f"Bearer {session}"}
            connection.request(method, path, json.dumps(body) if body else None, headers)
            return connection.getresponse().read().decode()
        finally:
            connection.close()

    def mails(self, kind: str) -> list[str]:
        texts = [path.read_text() for path in sorted((self.data / "outbox").glob("*.json"))]
        return [text for text in texts if json.loads(text)["kind"] == kind]

    def wait_for(self, kind: str, seconds: float) -> None:
        deadline = time.monotonic() + seconds
        pause = threading.Event()
        while not self.mails(kind):
            self.assertLess(time.monotonic(), deadline, f"no {kind} email")
            pause.wait(0.05)

    def test_serves_and_sends_a_reminder_without_any_request(self) -> None:
        self.port = spare_port()
        self.environment["PORT"] = str(self.port)
        process = subprocess.Popen(
            [sys.executable, str(SERVER)], env=self.environment, stderr=subprocess.DEVNULL
        )
        self.addCleanup(process.wait, 5)
        self.addCleanup(process.terminate)
        pause = threading.Event()
        for _ in range(100):
            try:
                self.request("GET", "/health")
                break
            except ConnectionError:
                pause.wait(0.05)
        (self.data / "now.txt").write_text("2027-04-01T12:00:00Z")
        self.request("POST", "/login/request", {"email": "olive@example.org"})
        token = json.loads(self.mails("login")[0])["body"].split("?token=")[1].split()[0]
        session = json.loads(self.request("POST", "/login", {"token": token}))["session"]
        trip = {"title": "Ridge walk", "starts_at": "2027-05-01T08:00:00Z", "places": 3}
        self.request("POST", "/trips", trip, session)
        self.request("POST", "/trips/1/signup", session=session)
        (self.data / "now.txt").write_text("2027-04-29T08:00:00Z")
        self.wait_for("reminder", 2)

    def test_bad_settings_stop_the_start(self) -> None:
        for name, value in (("PORT", "http"), ("ORGANISER_EMAIL", "nobody"), ("DATA_DIR", "")):
            with self.subTest(name):
                result = subprocess.run(
                    [sys.executable, str(SERVER)],
                    env={**self.environment, name: value},
                    capture_output=True,
                    timeout=10,
                    check=False,
                )
                self.assertEqual(result.returncode, 1)
                self.assertIn(b"cannot start", result.stderr)
