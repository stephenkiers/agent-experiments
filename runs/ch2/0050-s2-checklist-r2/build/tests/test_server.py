"""Start the real `server.py` and check that it serves HTTP and runs timed work."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ServerTest(unittest.TestCase):
    def test_starts_answers_and_writes_mail(self):
        try:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
        except PermissionError:
            self.skipTest("this environment does not allow listening on a port")
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder) / "not" / "there" / "yet"
            env = dict(os.environ, PORT=str(port), DATA_DIR=str(data),
                       ORGANISER_EMAIL="boss@example.org")
            server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                      stderr=subprocess.DEVNULL)
            try:
                url = f"http://127.0.0.1:{port}"
                for attempt in range(100):
                    try:
                        urllib.request.urlopen(url + "/health", timeout=1).close()
                        break
                    except OSError:
                        time.sleep(0.05)
                request = urllib.request.Request(
                    url + "/login/request", method="POST",
                    data=json.dumps({"email": "boss@example.org"}).encode())
                with urllib.request.urlopen(request, timeout=5) as response:
                    self.assertEqual(response.status, 200)
                self.assertEqual(len(list((data / "outbox").glob("*.json"))), 1)
            finally:
                server.kill()
                server.wait()


if __name__ == "__main__":
    unittest.main()
