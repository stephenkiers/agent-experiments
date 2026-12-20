"""`python3 server.py` really starts, answers over HTTP and does timed work."""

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
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ServerTest(unittest.TestCase):
    def test_start_login_and_timed_reminder(self):
        with tempfile.TemporaryDirectory() as folder, socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", 0))
            except PermissionError:
                self.skipTest("this environment does not allow listening on a port")
            port = probe.getsockname()[1]
            probe.close()
            data = Path(folder) / "data"
            env = {**os.environ, "PORT": str(port), "DATA_DIR": str(data),
                   "ORGANISER_EMAIL": "boss@club.example"}
            env.pop("MAIL_SENDER", None)
            server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
            self.addCleanup(server.wait)
            self.addCleanup(server.terminate)
            base = f"http://127.0.0.1:{port}"

            def call(method, path, body=None, session=None):
                request = urllib.request.Request(
                    base + path, method=method,
                    data=None if body is None else json.dumps(body).encode())
                if session:
                    request.add_header("Authorization", f"Bearer {session}")
                with urllib.request.urlopen(request, timeout=5) as response:
                    return json.load(response)

            for _ in range(100):
                try:
                    call("GET", "/health")
                    break
                except urllib.error.URLError:
                    time.sleep(0.05)

            def mail(kind):
                found = [json.loads(p.read_text()) for p in (data / "outbox").glob("*.json")]
                return [m for m in found if m["kind"] == kind]

            (data / "now.txt").write_text("2027-05-01T12:00:00Z")
            call("POST", "/login/request", {"email": "boss@club.example"})
            token = mail("login")[0]["body"].split("token=")[1].split()[0]
            session = call("POST", "/login", {"token": token})["session"]
            trip = call("POST", "/trips", {"title": "Walk", "places": 3,
                                           "starts_at": "2027-05-10T09:00:00Z"}, session)["id"]
            call("POST", f"/trips/{trip}/signup", {}, session)
            with self.assertRaises(urllib.error.HTTPError) as caught:
                call("GET", "/trips")
            self.assertEqual(caught.exception.code, 401)
            caught.exception.close()

            (data / "now.txt").write_text("2027-05-08T08:00:00Z")
            deadline = time.time() + 2
            while not mail("reminder") and time.time() < deadline:
                time.sleep(0.05)
            self.assertEqual(len(mail("reminder")), 1)


if __name__ == "__main__":
    unittest.main()
